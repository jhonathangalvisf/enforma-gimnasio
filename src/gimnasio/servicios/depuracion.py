"""Depuración de pagos antiguos: borra los pagos hasta una fecha que elige el dueño.

Es la única excepción a RN-07 ("nada financiero se borra") y la pidió el dueño del
gimnasio para aligerar el historial. Por eso lleva varias protecciones:

- Solo el administrador, y además una **clave de seguridad propia** (distinta de su
  contraseña) guardada con argon2. Solo quien conoce esa clave entra al apartado.
- La fecha de corte debe ser anterior a hoy: nunca se borra la caja del día.
- Antes de borrar se hace **siempre** una copia de seguridad cifrada y un Excel con
  todo lo que se va a quitar. Si cualquiera de los dos falla, no se borra nada.
- La vigencia no cambia (decisión del dueño, 22/12/2026): se borran todos los pagos hasta
  el corte, pero se conservan la última membresía de cada cliente y las que terminan
  después del corte. El valor borrado queda en `Membresia.pagado_borrado` para que no
  aparezca un saldo pendiente falso. Las membresías más antiguas, ya terminadas, se
  borran junto con sus pagos.
- La secuencia de recibos no se reutiliza nunca: el siguiente número sigue después
  del mayor que haya existido.
- Queda en la auditoría: fecha de corte, cantidades, valor total y archivos creados.

También se pueden borrar los pagos de **un solo cliente** (por su código), eligiendo
cuáles, con la misma clave, la misma copia de seguridad y el mismo Excel antes. Decisión
del dueño (03/12/2026): si se borra un pago de una membresía, se borra esa membresía con
todos sus pagos, y el vencimiento del cliente vuelve al de su membresía anterior (o queda
sin membresía). Los pagos de hoy no se borran: se anulan.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from gimnasio import config as cfg
from gimnasio.formato import fecha as formato_fecha
from gimnasio.formato import fecha_hora_local, pesos
from gimnasio.modelos import Cliente, Config, Membresia, Pago, Plan, Usuario, ahora_utc
from gimnasio.servicios import auditoria, claves
from gimnasio.servicios.auditoria import inicio_dia_utc
from gimnasio.servicios.configuracion import ServicioConfiguracion
from gimnasio.servicios.errores import ErrorPermiso, ErrorValidacion
from gimnasio.servicios.pagos import CONCEPTOS, METODOS, numero_recibo
from gimnasio.servicios.permisos import Permiso, UsuarioActual, exigir
from gimnasio.servicios.sesion import Reloj, usuario_vigente

CLAVE_CONFIG = "depuracion_clave_hash"
INTENTOS_MAXIMOS = 5
MINUTOS_BLOQUEO = 15


@dataclass(frozen=True)
class VistaPrevia:
    corte: date
    pagos: int
    monto_validos: int
    anulados: int
    membresias: int
    membresias_conservadas: int  # se borran sus pagos, pero la membresía y su fecha siguen
    primer_pago: datetime | None
    ultimo_pago: datetime | None


@dataclass(frozen=True)
class _Seleccion:
    """Lo que se borra con un corte y lo que hay que anotar en lo que se conserva."""

    vista: VistaPrevia
    pagos_ids: list[int]
    membresias_ids: list[int]
    pagado_borrado: dict[int, int]  # membresía conservada -> valor válido que se borra


@dataclass(frozen=True)
class PagoDeCliente:
    id: int
    fecha_hora: datetime
    recibo: str
    concepto: str
    detalle: str
    metodo: str
    monto: int
    anulado: bool
    membresia_id: int | None
    borrable: bool  # los de hoy no se borran (se anulan)


@dataclass(frozen=True)
class PagosCliente:
    cliente_id: int
    codigo: str
    nombre: str
    pagos: list[PagoDeCliente]


@dataclass(frozen=True)
class VistaPreviaCliente:
    cliente_id: int
    codigo: str
    nombre: str
    pagos_ids: list[int]  # incluye los demás pagos de las membresías que se borran
    agregados: int  # pagos que se suman solos por ser de la misma membresía
    monto_validos: int
    anulados: int
    membresias_ids: list[int]
    vence_antes: date | None
    vence_despues: date | None

    @property
    def pagos(self) -> int:
        return len(self.pagos_ids)

    @property
    def membresias(self) -> int:
        return len(self.membresias_ids)


@dataclass(frozen=True)
class ResultadoBorradoCliente:
    vista: VistaPreviaCliente
    excel: Path
    copia_seguridad: str


@dataclass(frozen=True)
class ResultadoDepuracion:
    vista: VistaPrevia
    excel: Path
    copia_seguridad: str  # dónde quedó la copia (para mostrarlo)


class ServicioDepuracion:
    def __init__(
        self,
        fabrica: sessionmaker[Session],
        configuracion: ServicioConfiguracion,
        respaldar: Callable[[UsuarioActual], object],
        carpeta_datos: Path | None = None,
        reloj: Reloj = ahora_utc,
    ):
        """`respaldar(actual)` hace la copia de seguridad y devuelve un resultado con
        `exitoso`, `error` y `escrituras` (el de ServicioBackups.hacer_backup)."""
        self._fabrica = fabrica
        self._configuracion = configuracion
        self._respaldar = respaldar
        self._carpeta = carpeta_datos
        self._reloj = reloj
        self._fallidos: list[datetime] = []

    def hoy(self) -> date:
        return self._reloj().astimezone(cfg.ZONA_HORARIA).date()

    # --- clave de seguridad -----------------------------------------------------------
    def tiene_clave(self, actual: UsuarioActual) -> bool:
        exigir(actual, Permiso.DEPURAR_PAGOS)
        with self._fabrica() as sesion:
            fila = sesion.get(Config, CLAVE_CONFIG)
            return bool(fila and fila.valor)

    def configurar_clave(
        self, actual: UsuarioActual, clave_autorizacion: str, nueva: str, confirmar: str
    ) -> None:
        """La primera vez se autoriza con la contraseña del administrador; para cambiarla
        hace falta la clave de seguridad actual."""
        exigir(actual, Permiso.DEPURAR_PAGOS)
        if nueva != confirmar:
            raise ErrorValidacion("Las claves no coinciden.")
        claves.validar_clave(nueva)
        with self._fabrica() as sesion:
            usuario = usuario_vigente(sesion, actual)
            fila = sesion.get(Config, CLAVE_CONFIG)
            if fila and fila.valor:
                self._verificar(sesion, actual, fila.valor, clave_autorizacion,
                                "La clave de seguridad actual no es correcta.")
            elif not claves.verificar(usuario.hash_clave, clave_autorizacion):
                raise ErrorPermiso("La contraseña del administrador no es correcta.")
            if claves.verificar(usuario.hash_clave, nueva):
                raise ErrorValidacion(
                    "Use una clave de seguridad distinta de su contraseña de inicio de sesión.")
            sesion.merge(Config(clave=CLAVE_CONFIG, valor=claves.generar_hash(nueva)))
            auditoria.registrar(sesion, "clave_depuracion_configurada", "config",
                                usuario_id=actual.id, momento=self._reloj())
            sesion.commit()

    def comprobar_clave(self, actual: UsuarioActual, clave: str) -> None:
        """Para abrir el apartado. Lanza ErrorPermiso si la clave no es correcta."""
        exigir(actual, Permiso.DEPURAR_PAGOS)
        with self._fabrica() as sesion:
            usuario_vigente(sesion, actual)
            fila = sesion.get(Config, CLAVE_CONFIG)
            if not (fila and fila.valor):
                raise ErrorValidacion("Primero configure la clave de seguridad.")
            self._verificar(sesion, actual, fila.valor, clave,
                            "La clave de seguridad no es correcta.")

    # --- depuración -------------------------------------------------------------------
    def vista_previa(self, actual: UsuarioActual, clave: str, corte: date) -> VistaPrevia:
        self.comprobar_clave(actual, clave)
        self._validar_corte(corte)
        with self._fabrica() as sesion:
            return self._vista(sesion, corte).vista

    def depurar(self, actual: UsuarioActual, clave: str, corte: date,
                motivo: str) -> ResultadoDepuracion:
        self.comprobar_clave(actual, clave)
        self._validar_corte(corte)
        motivo = " ".join((motivo or "").split())
        if len(motivo) < 3:
            raise ErrorValidacion("Escriba el motivo de la depuración.")
        with self._fabrica() as sesion:
            seleccion = self._vista(sesion, corte)
        vista, pagos_ids = seleccion.vista, seleccion.pagos_ids
        membresias_ids = seleccion.membresias_ids
        if not pagos_ids:
            raise ErrorValidacion(f"No hay pagos para borrar hasta el {formato_fecha(corte)}.")

        # 1. Excel con todo lo que se va a quitar (si falla, no se borra nada).
        excel = self._exportar(
            f"pagos_borrados_hasta_{corte:%Y%m%d}", "Pagos borrados por depuración",
            f"Pagos hasta el {formato_fecha(corte)}", pagos_ids, membresias_ids)
        # 2. Copia de seguridad cifrada completa (si falla, no se borra nada).
        rutas = self._copia_seguridad(actual)
        # 3. Borrado en una sola transacción.
        self._borrar(actual, pagos_ids, membresias_ids, "pagos_depurados", {
            "corte": formato_fecha(corte), "motivo": motivo,
            "pagos_borrados": vista.pagos, "valor_validos": vista.monto_validos,
            "anulados_borrados": vista.anulados,
            "membresias_borradas": vista.membresias,
            "membresias_conservadas": vista.membresias_conservadas,
            "excel": excel.name, "copia_seguridad": rutas[0] if rutas else "",
        }, pagado_borrado=seleccion.pagado_borrado)
        return ResultadoDepuracion(vista=vista, excel=excel,
                                   copia_seguridad=rutas[0] if rutas else "")

    # --- pagos de un solo cliente ----------------------------------------------------
    def pagos_cliente(self, actual: UsuarioActual, clave: str, codigo: str) -> PagosCliente:
        """Todos los pagos del cliente con ese código, del más reciente al más antiguo."""
        self.comprobar_clave(actual, clave)
        texto = (codigo or "").strip()
        if not texto:
            raise ErrorValidacion("Escriba el código del cliente.")
        hoy = self.hoy()
        with self._fabrica() as sesion:
            cliente = None
            if texto.isdigit() and len(texto) <= 6:
                cliente = sesion.scalar(select(Cliente).where(Cliente.codigo == texto.zfill(6)))
            if cliente is None:
                raise ErrorValidacion(
                    f"No se encontró ningún cliente con el código «{texto[:30]}».")
            prefijo = self._configuracion.obtener("recibo_prefijo", sesion)
            pagos = []
            for p, plan, inicio, fin in sesion.execute(
                select(Pago, Plan.nombre, Membresia.fecha_inicio, Membresia.fecha_fin)
                .outerjoin(Membresia, Membresia.id == Pago.membresia_id)
                .outerjoin(Plan, Plan.id == Membresia.plan_id)
                .where(Pago.cliente_id == cliente.id)
                .order_by(Pago.fecha_hora.desc(), Pago.id.desc())
            ):
                pagos.append(PagoDeCliente(
                    id=p.id, fecha_hora=p.fecha_hora,
                    recibo=numero_recibo(prefijo, p.consecutivo),
                    concepto=CONCEPTOS[p.concepto],
                    detalle=(f"{plan}: {formato_fecha(inicio)} al {formato_fecha(fin)}"
                             if plan else ""),
                    metodo=METODOS[p.metodo], monto=p.monto, anulado=p.anulado,
                    membresia_id=p.membresia_id,
                    borrable=p.fecha_hora.astimezone(cfg.ZONA_HORARIA).date() < hoy,
                ))
            return PagosCliente(cliente.id, cliente.codigo,
                                f"{cliente.nombres} {cliente.apellidos}", pagos)

    def vista_previa_cliente(self, actual: UsuarioActual, clave: str, cliente_id: int,
                             pagos_ids: list[int]) -> VistaPreviaCliente:
        self.comprobar_clave(actual, clave)
        with self._fabrica() as sesion:
            return self._vista_cliente(sesion, cliente_id, pagos_ids)

    def borrar_pagos_cliente(self, actual: UsuarioActual, clave: str, cliente_id: int,
                             pagos_ids: list[int], motivo: str) -> ResultadoBorradoCliente:
        self.comprobar_clave(actual, clave)
        motivo = " ".join((motivo or "").split())
        if len(motivo) < 3:
            raise ErrorValidacion("Escriba el motivo para borrar los pagos.")
        with self._fabrica() as sesion:
            vista = self._vista_cliente(sesion, cliente_id, pagos_ids)
        excel = self._exportar(
            f"pagos_borrados_cliente_{vista.codigo}",
            f"Pagos borrados del cliente {vista.codigo}",
            f"{vista.nombre} (código {vista.codigo})", vista.pagos_ids, vista.membresias_ids)
        rutas = self._copia_seguridad(actual)
        self._borrar(actual, vista.pagos_ids, vista.membresias_ids, "pagos_cliente_borrados", {
            "cliente": vista.codigo, "motivo": motivo,
            "pagos_borrados": vista.pagos, "valor_validos": vista.monto_validos,
            "anulados_borrados": vista.anulados, "membresias_borradas": vista.membresias,
            "vence_antes": formato_fecha(vista.vence_antes) if vista.vence_antes else "",
            "vence_despues": formato_fecha(vista.vence_despues) if vista.vence_despues else "",
            "excel": excel.name, "copia_seguridad": rutas[0] if rutas else "",
        }, entidad_id=cliente_id)
        return ResultadoBorradoCliente(vista=vista, excel=excel,
                                       copia_seguridad=rutas[0] if rutas else "")

    def _vista_cliente(self, sesion: Session, cliente_id: int,
                       pagos_ids: list[int]) -> VistaPreviaCliente:
        cliente = sesion.get(Cliente, cliente_id)
        if cliente is None:
            raise ErrorValidacion("El cliente no existe.")
        elegidos = set(pagos_ids or [])
        if not elegidos:
            raise ErrorValidacion("Marque los pagos que quiere borrar.")
        todos = sesion.execute(
            select(Pago.id, Pago.membresia_id, Pago.monto, Pago.anulado, Pago.fecha_hora)
            .where(Pago.cliente_id == cliente_id)
        ).all()
        if elegidos - {f.id for f in todos}:
            raise ErrorValidacion("Algunos pagos marcados no son de este cliente.")
        # Si se borra un pago de una membresía, se borra la membresía con todos sus pagos.
        membresias = {f.membresia_id for f in todos
                      if f.id in elegidos and f.membresia_id is not None}
        borrar = [f for f in todos if f.id in elegidos or f.membresia_id in membresias]
        hoy = self.hoy()
        if any(f.fecha_hora.astimezone(cfg.ZONA_HORARIA).date() >= hoy for f in borrar):
            raise ErrorValidacion(
                "Los pagos de hoy no se borran: anúlelos desde la ficha del cliente. "
                "Si marcó un pago de una mensualidad que también tiene un pago de hoy, "
                "anule primero ese pago.")
        fines = dict(sesion.execute(
            select(Membresia.id, Membresia.fecha_fin)
            .where(Membresia.cliente_id == cliente_id, Membresia.estado == "activa")
        ).all())
        antes = max(fines.values(), default=None)
        despues = max((f for m, f in fines.items() if m not in membresias), default=None)
        return VistaPreviaCliente(
            cliente_id=cliente_id, codigo=cliente.codigo,
            nombre=f"{cliente.nombres} {cliente.apellidos}",
            pagos_ids=sorted(f.id for f in borrar),
            agregados=len(borrar) - len(elegidos),
            monto_validos=sum(f.monto for f in borrar if not f.anulado),
            anulados=sum(1 for f in borrar if f.anulado),
            membresias_ids=sorted(membresias), vence_antes=antes, vence_despues=despues,
        )

    # --- apoyo ------------------------------------------------------------------------
    def _copia_seguridad(self, actual: UsuarioActual) -> list[str]:
        """Copia cifrada completa antes de borrar. Si falla, no se borra nada."""
        copia = self._respaldar(actual)
        if not getattr(copia, "exitoso", False):
            raise ErrorValidacion(
                "No se pudo hacer la copia de seguridad, así que no se borró nada. "
                f"{getattr(copia, 'error', '')}".strip())
        return [str(getattr(e, "ruta", "")) for e in getattr(copia, "escrituras", [])
                if getattr(e, "exitoso", False)]

    def _borrar(self, actual: UsuarioActual, pagos_ids: list[int], membresias_ids: list[int],
                accion: str, detalle: dict, entidad_id: int | None = None,
                pagado_borrado: dict[int, int] | None = None) -> None:
        """Borra en una sola transacción y deja la auditoría. La numeración de recibos
        sigue después del mayor que haya existido. `pagado_borrado`: valor que se suma
        como ya pagado a las membresías que se conservan."""
        with self._fabrica() as sesion:
            usuario_vigente(sesion, actual)
            maximo = sesion.scalar(select(func.max(Pago.consecutivo))) or 0
            siguiente = max(int(self._configuracion.obtener("recibo_siguiente", sesion)),
                            maximo + 1)
            sesion.merge(Config(clave="recibo_siguiente", valor=str(siguiente)))
            for bloque in _bloques(pagos_ids):
                sesion.execute(delete(Pago).where(Pago.id.in_(bloque)))
            for membresia_id, valor in (pagado_borrado or {}).items():
                if valor:
                    sesion.execute(
                        update(Membresia).where(Membresia.id == membresia_id)
                        .values(pagado_borrado=Membresia.pagado_borrado + valor))
            for bloque in _bloques(membresias_ids):
                sesion.execute(delete(Membresia).where(Membresia.id.in_(bloque)))
            auditoria.registrar(
                sesion, accion, "clientes" if entidad_id else "pagos", entidad_id=entidad_id,
                usuario_id=actual.id, momento=self._reloj(),
                detalle={**detalle, "siguiente_recibo": siguiente})
            sesion.commit()

    def _verificar(self, sesion: Session, actual: UsuarioActual, hash_guardado: str,
                   clave: str, mensaje: str) -> None:
        ahora = self._reloj()
        self._fallidos = [f for f in self._fallidos if ahora - f < timedelta(minutes=MINUTOS_BLOQUEO)]
        if len(self._fallidos) >= INTENTOS_MAXIMOS:
            raise ErrorPermiso(
                f"Demasiados intentos con la clave de seguridad. Espere {MINUTOS_BLOQUEO} minutos.")
        if claves.verificar(hash_guardado, clave or ""):
            self._fallidos.clear()
            return
        self._fallidos.append(ahora)
        auditoria.registrar(sesion, "depuracion_clave_incorrecta", "config",
                            usuario_id=actual.id, momento=ahora)
        sesion.commit()
        raise ErrorPermiso(mensaje)

    def _validar_corte(self, corte: date) -> None:
        if corte is None:
            raise ErrorValidacion("Elija la fecha hasta la que se borran los pagos.")
        if corte >= self.hoy():
            raise ErrorValidacion(
                "La fecha de corte debe ser anterior a hoy: los pagos de hoy no se borran.")

    def _vista(self, sesion: Session, corte: date) -> _Seleccion:
        """Qué se borraría con ese corte (incluido el día de corte)."""
        limite = inicio_dia_utc(corte + timedelta(days=1))
        # Última membresía activa de cada cliente: nunca se borra.
        ultimas = self._ultimas_membresias(sesion)
        # Membresías que se borran con sus pagos: terminaron hasta el corte, no son la
        # última del cliente, tienen pagos y todos son de hasta el corte. Las demás se
        # conservan aunque se borren sus pagos: así la vigencia no cambia.
        con_pagos_recientes = select(Pago.membresia_id).where(
            Pago.membresia_id.is_not(None), Pago.fecha_hora >= limite)
        con_pagos = select(Pago.membresia_id).where(Pago.membresia_id.is_not(None))
        candidatas = set(sesion.scalars(
            select(Membresia.id).where(Membresia.fecha_fin <= corte,
                                       Membresia.id.in_(con_pagos),
                                       Membresia.id.not_in(con_pagos_recientes))
        )) - ultimas
        filas = sesion.execute(
            select(Pago.id, Pago.membresia_id, Pago.monto, Pago.anulado, Pago.fecha_hora)
            .where(Pago.fecha_hora < limite)
        ).all()
        pagado: dict[int, int] = {}  # membresías que se conservan: valor válido borrado
        for f in filas:
            if f.membresia_id is not None and f.membresia_id not in candidatas:
                pagado[f.membresia_id] = (
                    pagado.get(f.membresia_id, 0) + (0 if f.anulado else f.monto))
        fechas = [f.fecha_hora for f in filas]
        vista = VistaPrevia(
            corte=corte, pagos=len(filas),
            monto_validos=sum(f.monto for f in filas if not f.anulado),
            anulados=sum(1 for f in filas if f.anulado),
            membresias=len(candidatas), membresias_conservadas=len(pagado),
            primer_pago=min(fechas, default=None), ultimo_pago=max(fechas, default=None),
        )
        return _Seleccion(vista, [f.id for f in filas], sorted(candidatas), pagado)

    @staticmethod
    def _ultimas_membresias(sesion: Session) -> set[int]:
        """Id de la última membresía activa (mayor fecha de fin) de cada cliente."""
        ultimas: dict[int, tuple] = {}
        for mid, cliente_id, fin in sesion.execute(
            select(Membresia.id, Membresia.cliente_id, Membresia.fecha_fin)
            .where(Membresia.estado == "activa")
        ):
            actual = ultimas.get(cliente_id)
            if actual is None or (fin, mid) > actual:
                ultimas[cliente_id] = (fin, mid)
        return {mid for _, mid in ultimas.values()}

    def _exportar(self, nombre: str, titulo: str, descripcion: str, pagos_ids: list[int],
                  membresias_ids: list[int]) -> Path:
        from gimnasio.reportes import exportar as exp

        carpeta = (self._carpeta or cfg.carpeta_datos()) / "depuraciones"
        carpeta.mkdir(parents=True, exist_ok=True)
        marca = self._reloj().astimezone(cfg.ZONA_HORARIA).strftime("%Y%m%d_%H%M%S")
        ruta = carpeta / f"{nombre}_{marca}.xlsx"
        with self._fabrica() as sesion:
            prefijo = self._configuracion.obtener("recibo_prefijo", sesion)
            filas = []
            for bloque in _bloques(pagos_ids):
                for p, codigo, nombres, apellidos, usuario, plan, inicio, fin in sesion.execute(
                    select(Pago, Cliente.codigo, Cliente.nombres, Cliente.apellidos,
                           Usuario.usuario, Plan.nombre, Membresia.fecha_inicio,
                           Membresia.fecha_fin)
                    .join(Cliente, Cliente.id == Pago.cliente_id)
                    .join(Usuario, Usuario.id == Pago.usuario_id)
                    .outerjoin(Membresia, Membresia.id == Pago.membresia_id)
                    .outerjoin(Plan, Plan.id == Membresia.plan_id)
                    .where(Pago.id.in_(bloque))
                ):
                    filas.append((
                        p.fecha_hora, fecha_hora_local(p.fecha_hora),
                        numero_recibo(prefijo, p.consecutivo), codigo, f"{nombres} {apellidos}",
                        CONCEPTOS[p.concepto],
                        f"{plan}: {formato_fecha(inicio)} al {formato_fecha(fin)}" if plan else "",
                        METODOS[p.metodo], p.referencia or "", usuario,
                        f"Anulado: {p.motivo_anulacion}" if p.anulado else "Válido",
                        0 if p.anulado else p.monto,
                    ))
            filas.sort(key=lambda f: f[0])
            filas = [f[1:] for f in filas]
        total = sum(f[-1] for f in filas)
        subtitulo = (f"{descripcion} · {len(filas)} pagos · valor válido {pesos(total)} · "
                     f"{len(membresias_ids)} membresías borradas con ellos")
        return exp.exportar_excel(
            ruta, titulo,
            ("Fecha y hora", "Recibo", "Código", "Cliente", "Concepto", "Membresía", "Método",
             "Referencia", "Registró", "Estado", "Monto"),
            filas, totales=("Total", *[""] * 9, total), dinero={10}, subtitulo=subtitulo,
        )


def _bloques(ids: list[int], tamano: int = 900):
    """SQLite limita los parámetros por consulta: se procesa por partes."""
    for i in range(0, len(ids), tamano):
        yield ids[i:i + tamano]
