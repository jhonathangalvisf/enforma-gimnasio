"""Ficha del cliente con pestañas: Datos, Contactos, Membresías, Pagos, Asistencias,
Casillero y Alertas. Desde aquí se modifica, se cambia la foto y (solo el admin)
se activa o inactiva."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QMessageBox, QStackedLayout, QTabWidget, QVBoxLayout, QWidget,
)

from gimnasio.formato import fecha, fecha_hora_local, pesos
from gimnasio.servicios.clientes import (
    ESTADOS, SEXOS, TIPOS_DOCUMENTO, ErrorCasilleroAsignado, FichaCliente,
)
from gimnasio.servicios.contenedor import Servicios
from gimnasio.servicios.errores import ErrorNegocio, ErrorValidacion
from gimnasio.servicios.pagos import CONCEPTOS, METODOS, numero_recibo
from gimnasio.servicios.permisos import Permiso, UsuarioActual, puede_reactivar
from gimnasio.ui.clientes import COLOR_VIGENCIA, texto_vigencia
from gimnasio.ui.comunes import boton, celda, etiqueta, informar, mostrar_error, tabla
from gimnasio.ui.dialogos import _DialogoBase

RESULTADOS = {
    "permitido": "Permitido", "por_vencer": "Por vencer", "vencido": "Vencido",
    "inactivo": "Inactivo", "autorizado": "Autorizado por admin",
}
NIVELES = {"info": "Información", "advertencia": "Advertencia", "critica": "Crítica"}
ZONAS = {"hombres": "Hombres", "mujeres": "Mujeres", "mixto": "Mixto"}

PESTANA_MEMBRESIAS, PESTANA_PAGOS, PESTANA_CASILLERO, PESTANA_ALERTAS = 2, 3, 5, 6

# Decisión al inactivar un cliente con casillero.
LIBERAR, CONSERVAR, CANCELAR = "liberar", "conservar", "cancelar"


def _pedir_motivo(padre: QWidget, ficha_nombre: str) -> str | None:
    texto, ok = QInputDialog.getText(
        padre, "Inactivar cliente",
        f"Motivo para inactivar a {ficha_nombre} (queda en la auditoría):",
    )
    return texto if ok else None


def _preguntar_casillero(padre: QWidget, numero: str) -> str:
    caja = QMessageBox(padre)
    caja.setWindowTitle("El cliente tiene casillero")
    caja.setText(f"El cliente tiene asignado el casillero {numero}.\n"
                 "¿Desea liberarlo al inactivarlo?")
    liberar = caja.addButton("Liberar e inactivar", QMessageBox.ButtonRole.AcceptRole)
    conservar = caja.addButton("Inactivar sin liberar", QMessageBox.ButtonRole.DestructiveRole)
    caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    caja.setDefaultButton(liberar)
    caja.exec()
    if caja.clickedButton() is liberar:
        return LIBERAR
    if caja.clickedButton() is conservar:
        return CONSERVAR
    return CANCELAR


def cambiar_estado(
    padre: QWidget, servicios: Servicios, actual: UsuarioActual, cliente_id: int,
    pedir_motivo: Callable[[QWidget, str], str | None] = _pedir_motivo,
    preguntar_casillero: Callable[[QWidget, str], str] = _preguntar_casillero,
) -> bool:
    """Activa o inactiva (pidiendo motivo y qué hacer con el casillero). True si cambió."""
    try:
        ficha = servicios.clientes.obtener_ficha(actual, cliente_id)
        if not ficha.activo:
            servicios.clientes.activar(actual, cliente_id)
            return True
        motivo = pedir_motivo(padre, ficha.nombre_completo)
        if motivo is None:
            return False
        try:
            servicios.clientes.inactivar(actual, cliente_id, motivo)
        except ErrorCasilleroAsignado as e:
            decision = preguntar_casillero(padre, e.numero)
            if decision == CANCELAR:
                return False
            servicios.clientes.inactivar(
                actual, cliente_id, motivo, liberar_casillero=decision == LIBERAR
            )
    except ErrorNegocio as e:
        mostrar_error(padre, e)
        return False
    return True


def _formulario(filas: list[tuple[str, str]]) -> QWidget:
    contenedor = QWidget()
    capa = QFormLayout(contenedor)
    capa.setContentsMargins(16, 16, 16, 16)
    capa.setSpacing(8)
    for nombre, valor in filas:
        texto = QLabel(valor or "—")
        texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        texto.setWordWrap(True)
        capa.addRow(f"{nombre}:", texto)
    return contenedor


def _tabla_con(columnas: list[str], filas: list[list], vacio: str,
               datos: list | None = None, botones: QHBoxLayout | None = None) -> QWidget:
    """Tabla de solo lectura. `datos` guarda un identificador por fila (columna 0)."""
    contenedor = QWidget()
    capa = QVBoxLayout(contenedor)
    capa.setContentsMargins(8, 8, 8, 8)
    if botones is not None:
        capa.addLayout(botones)
    if not filas:
        capa.addWidget(etiqueta(vacio, "textoSuave"))
        capa.addStretch()
        return contenedor
    t = tabla(columnas)
    contenedor.tabla = t
    t.setSortingEnabled(False)
    t.setRowCount(len(filas))
    for i, fila in enumerate(filas):
        for j, valor in enumerate(fila):
            item = valor if not isinstance(valor, str) else celda(valor)
            if j == 0 and datos is not None:
                item.setData(Qt.ItemDataRole.UserRole, datos[i])
            t.setItem(i, j, item)
    # Se conserva el orden del servicio (lo más reciente primero) hasta que el
    # usuario haga clic en una columna.
    t.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    t.setSortingEnabled(True)
    capa.addWidget(t)
    return contenedor


class DialogoFicha(QDialog):
    def __init__(self, servicios: Servicios, actual: UsuarioActual, cliente_id: int,
                 padre: QWidget | None = None):
        super().__init__(padre)
        self._servicios = servicios
        self._actual = actual
        self._cliente_id = cliente_id
        self.cambio = False  # True si se modificó algo (para refrescar la lista)
        # Se pueden reemplazar en las pruebas para no abrir ventanas del sistema.
        from gimnasio.ui.pagos import abrir_archivo, pedir_motivo

        self.abrir = abrir_archivo
        self.pedir_motivo = pedir_motivo
        self.ejecutar = lambda d: bool(d.exec())  # diálogos de casillero
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.renovar)
        self.setMinimumSize(900, 640)
        self._capa = QVBoxLayout(self)
        self._capa.setContentsMargins(24, 20, 24, 20)
        self._contenido: QWidget | None = None
        # La pestaña Pagos se ve solo tras la clave de un administrador (una vez por ficha).
        self.pagos_desbloqueados = False
        # Autorización del módulo de Clientes cuando la ficha se abre desde ahí (ya con la
        # clave): renovar no la vuelve a pedir. Desde Recepción queda en None.
        self.autorizacion_clientes = None
        self.cargar()

    def cargar(self) -> None:
        self.ficha = self._servicios.clientes.obtener_ficha(self._actual, self._cliente_id)
        f = self.ficha
        self.setWindowTitle(f"Cliente {f.codigo} — {f.nombre_completo}")
        if self._contenido is not None:
            self._capa.removeWidget(self._contenido)
            self._contenido.deleteLater()
        self._contenido = QWidget()
        capa = QVBoxLayout(self._contenido)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.addLayout(self._cabecera(f))
        self.pestanas = QTabWidget()
        self._agregar_pestanas(f)
        capa.addWidget(self.pestanas, 1)
        capa.addLayout(self._botones(f))
        self._capa.addWidget(self._contenido)

    # --- construcción ---------------------------------------------------------
    def _cabecera(self, f: FichaCliente) -> QHBoxLayout:
        cabecera = QHBoxLayout()
        self.foto = QLabel()
        self.foto.setFixedSize(110, 135)
        self.foto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.foto.setStyleSheet("background: white; border: 1px solid #cfd6de;")
        imagen = QPixmap(str(f.foto)) if f.foto else QPixmap()
        if imagen.isNull():
            self.foto.setText("Sin foto")
        else:
            self.foto.setPixmap(imagen.scaled(
                self.foto.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
        cabecera.addWidget(self.foto)
        datos = QVBoxLayout()
        datos.addWidget(etiqueta(f.nombre_completo, "tituloPantalla"))
        datos.addWidget(etiqueta(f"Código {f.codigo}   ·   {f.tipo_documento} {f.documento}"))
        self.etiqueta_vigencia = etiqueta(self._texto_vigencia(f))
        self.etiqueta_vigencia.setStyleSheet(
            f"color: {COLOR_VIGENCIA[f.vigencia]}; font-weight: 600; font-size: 12pt;"
        )
        datos.addWidget(self.etiqueta_vigencia)
        estado = "Activo" if f.activo else "✖ INACTIVO: no puede ingresar"
        self.etiqueta_estado = etiqueta(f"Estado: {estado}")
        if not f.activo:
            self.etiqueta_estado.setStyleSheet("color: #b42318; font-weight: 600;")
        datos.addWidget(self.etiqueta_estado)
        if f.saldo_pendiente:
            self.etiqueta_saldo = etiqueta(f"⚠ Saldo pendiente: {pesos(f.saldo_pendiente)}")
            self.etiqueta_saldo.setStyleSheet("color: #b54708; font-weight: 600;")
            datos.addWidget(self.etiqueta_saldo)
        extra = [f"Casillero: {f.casillero}" if f.casillero else "Sin casillero"]
        if f.cumple_hoy:
            extra.append("🎂 ¡Hoy cumple años!")
        datos.addWidget(etiqueta("   ·   ".join(extra), "textoSuave"))
        datos.addStretch()
        cabecera.addLayout(datos, 1)
        return cabecera

    @staticmethod
    def _texto_vigencia(f: FichaCliente) -> str:
        texto = texto_vigencia(f.vigencia, f.dias_restantes)
        if f.fecha_fin:
            texto += f"   ·   {f.plan_actual}, vence el {fecha(f.fecha_fin)}"
        return texto

    def _agregar_pestanas(self, f: FichaCliente) -> None:
        self.pestanas.addTab(_formulario([
            ("Código", f.codigo),
            ("Documento", f"{TIPOS_DOCUMENTO.get(f.tipo_documento, f.tipo_documento)} {f.documento}"),
            ("Nombres", f.nombres),
            ("Apellidos", f.apellidos),
            ("Sexo", SEXOS.get(f.sexo, f.sexo)),
            ("Fecha de nacimiento", fecha(f.fecha_nacimiento) if f.fecha_nacimiento else ""),
            ("Dirección", f.direccion),
            ("Notas", f.notas),
            ("Estado", ESTADOS.get(f.estado, f.estado)),
            ("Autorización de datos",
             fecha_hora_local(f.autoriza_datos_en) if f.autoriza_datos_en else "No registrada"),
            ("Registrado", f"{fecha_hora_local(f.creado_en)} por {f.creado_por}"),
            ("Última modificación", fecha_hora_local(f.actualizado_en)),
        ]), "Datos")
        self.pestanas.addTab(_formulario([
            ("Teléfono principal", f.telefonos[0] if f.telefonos else ""),
            ("Otros teléfonos", ", ".join(f.telefonos[1:])),
            ("Correo principal", f.correos[0] if f.correos else ""),
            ("Otros correos", ", ".join(f.correos[1:])),
            *[(f"Emergencia {i}", f"{e.nombre} — {e.telefono}")
              for i, e in enumerate(f.emergencias, start=1)],
        ]), "Contactos")
        self.pestanas.addTab(self._pestana_membresias(f), f"Membresías ({len(f.membresias)})")
        if self._actual.puede(Permiso.REGISTRAR_PAGOS):
            self.pestanas.addTab(self._pestana_pagos(f), f"Pagos ({len(f.pagos)})")
        self.pestanas.addTab(_tabla_con(
            ["Fecha y hora", "Resultado", "Casillero", "Registró"],
            [[celda(fecha_hora_local(a.fecha_hora), orden=a.fecha_hora),
              RESULTADOS.get(a.resultado, a.resultado), a.casillero_numero or "", a.usuario]
             for a in f.asistencias],
            "No tiene asistencias registradas.",
        ), f"Asistencias ({len(f.asistencias)})")
        self.pestanas.addTab(self._pestana_casillero(f), "Casillero")
        activas = sum(1 for a in f.alertas if a.activa)
        barra = QHBoxLayout()
        self.boton_alerta = boton("Nueva alerta…")
        self.boton_resolver = boton("Marcar como resuelta")
        puede = self._actual.puede(Permiso.GESTIONAR_ALERTAS)
        for b in (self.boton_alerta, self.boton_resolver):
            b.setEnabled(puede)
            b.setVisible(puede)
            barra.addWidget(b)
        barra.addStretch()
        self.boton_alerta.clicked.connect(self.nueva_alerta)
        self.boton_resolver.clicked.connect(self.resolver_alerta)
        pestana = _tabla_con(
            ["Mensaje", "Nivel", "Desde", "Hasta", "Estado"],
            [[a.mensaje, NIVELES.get(a.nivel, a.nivel),
              celda(fecha(a.fecha_inicio), orden=a.fecha_inicio),
              fecha(a.fecha_fin) if a.fecha_fin else "", "Activa" if a.activa else "Resuelta"]
             for a in f.alertas],
            "No tiene alertas. Una alerta aparece en Recepción cada vez que el cliente "
            "ingresa, hasta que se marque como resuelta.",
            datos=[a.id for a in f.alertas], botones=barra,
        )
        self.tabla_alertas = getattr(pestana, "tabla", None)
        self.pestanas.addTab(pestana, f"Alertas ({activas})")

    def _pestana_casillero(self, f: FichaCliente) -> QWidget:
        info = f.casillero_actual
        barra = QHBoxLayout()
        self.boton_asignar_casillero = boton("Asignar casillero…", principal=info is None)
        self.boton_renovar_casillero = boton("Renovar casillero…", principal=info is not None)
        self.boton_cambiar_casillero = boton("Cambiar de casillero…")
        self.boton_liberar_casillero = boton("Liberar casillero…")
        puede_asignar = self._actual.puede(Permiso.ASIGNAR_CASILLERO)
        self.boton_asignar_casillero.setEnabled(puede_asignar and info is None and f.activo)
        if not f.activo:
            self.boton_asignar_casillero.setToolTip("El cliente está inactivo.")
        self.boton_renovar_casillero.setEnabled(puede_asignar and info is not None)
        self.boton_cambiar_casillero.setEnabled(puede_asignar and info is not None)
        self.boton_liberar_casillero.setEnabled(
            self._actual.puede(Permiso.LIBERAR_CASILLERO) and info is not None)
        for b in (self.boton_asignar_casillero, self.boton_renovar_casillero,
                  self.boton_cambiar_casillero, self.boton_liberar_casillero):
            b.setVisible(puede_asignar)
            barra.addWidget(b)
        barra.addStretch()
        self.boton_asignar_casillero.clicked.connect(self.asignar_casillero)
        self.boton_renovar_casillero.clicked.connect(self.renovar_casillero)
        self.boton_cambiar_casillero.clicked.connect(self.cambiar_casillero)
        self.boton_liberar_casillero.clicked.connect(self.liberar_casillero)
        pestana = _tabla_con(
            ["Casillero", "Zona", "Asignado", "Pagado hasta", "Liberado", "Liberó",
             "Motivo de liberación"],
            [[h.numero, ZONAS.get(h.zona, h.zona),
              celda(fecha_hora_local(h.fecha_asignacion), orden=h.fecha_asignacion),
              celda(fecha(h.vence) if h.vence else "", orden=h.vence),
              fecha_hora_local(h.fecha_liberacion) if h.fecha_liberacion else "En uso",
              h.liberado_por, h.motivo_liberacion or ""]
             for h in f.historial_casilleros],
            "Sin historial de casilleros.", botones=barra,
        )
        texto = info.aviso if info else "No tiene casillero asignado."
        self.etiqueta_casillero = etiqueta(("⚠ " if info and info.sugerir_liberar else "") + texto)
        self.etiqueta_casillero.setStyleSheet("font-weight: 600; font-size: 11pt;")
        pestana.layout().insertWidget(1, self.etiqueta_casillero)
        return pestana

    def _pestana_membresias_consulta(self, f: FichaCliente) -> QWidget:
        """Para quien solo consulta (colaborador): planes y fechas, sin valores ni botones."""
        pestana = _tabla_con(
            ["Plan", "Inicio", "Fin", "Estado"],
            [[m.plan, celda(fecha(m.fecha_inicio), orden=m.fecha_inicio),
              celda(fecha(m.fecha_fin), orden=m.fecha_fin),
              "Anulada" if m.estado == "anulada" else "Activa"] for m in f.membresias],
            "No tiene membresías registradas.", datos=[m.id for m in f.membresias],
        )
        self.tabla_membresias = getattr(pestana, "tabla", None)
        return pestana

    def _pestana_membresias(self, f: FichaCliente) -> QWidget:
        self.boton_renovar = None
        if not self._actual.puede(Permiso.REGISTRAR_PAGOS):
            return self._pestana_membresias_consulta(f)
        barra = QHBoxLayout()
        self.boton_renovar = boton("Renovar membresía (Ctrl+R)", principal=True)
        # Sin abonos: solo se ofrece pagar (completo) un saldo que quedó de antes.
        self.boton_abono = boton("Pagar saldo pendiente…")
        self.boton_abono.setVisible(any(m.saldo > 0 for m in f.membresias))
        barra.addWidget(self.boton_renovar)
        barra.addWidget(self.boton_abono)
        self.boton_anular_membresia = None
        if self._actual.puede(Permiso.ANULAR_PAGOS):
            self.boton_anular_membresia = boton("Anular membresía…")
            self.boton_anular_membresia.clicked.connect(self.anular_membresia)
            barra.addWidget(self.boton_anular_membresia)
        barra.addStretch()
        self.boton_renovar.clicked.connect(self.renovar)
        self.boton_abono.clicked.connect(self.registrar_abono)
        self.boton_renovar.setEnabled(self._actual.puede(Permiso.REGISTRAR_PAGOS) and f.activo)
        self.boton_renovar.setToolTip("Pide la clave de un administrador antes de renovar."
                                      if f.activo else "El cliente está inactivo.")
        pestana = _tabla_con(
            ["Plan", "Inicio", "Fin", "Precio pactado", "Pagado", "Saldo", "Estado", "Observación"],
            [[m.plan, celda(fecha(m.fecha_inicio), orden=m.fecha_inicio),
              celda(fecha(m.fecha_fin), orden=m.fecha_fin),
              celda(pesos(m.precio_pactado), orden=m.precio_pactado),
              celda(pesos(m.pagado), orden=m.pagado), celda(pesos(m.saldo), orden=m.saldo),
              "Anulada" if m.estado == "anulada" else "Activa",
              (f"Anulada: {m.motivo_anulacion}" if m.estado == "anulada"
               else f"Descuento: {m.motivo_descuento}" if m.motivo_descuento else "")]
             for m in f.membresias],
            "No tiene membresías registradas. Use «Renovar membresía» para registrar la primera.",
            datos=[m.id for m in f.membresias], botones=barra,
        )
        self.tabla_membresias = getattr(pestana, "tabla", None)
        return pestana

    def _pestana_pagos(self, f: FichaCliente) -> QWidget:
        barra = QHBoxLayout()
        # La mensualidad se cobra renovando la membresía: así corre la vigencia.
        self.boton_mensualidad = boton("Pagar mensualidad…", principal=True)
        self.boton_mensualidad.setToolTip(
            "Registra la nueva membresía y su pago: la vigencia se actualiza y sale en el recibo.")
        self.boton_mensualidad.setEnabled(
            self._actual.puede(Permiso.REGISTRAR_PAGOS) and f.activo)
        self.boton_mensualidad.clicked.connect(self.renovar)
        self.boton_pago = boton("Otro concepto (no es mensualidad)…")
        self.boton_pago.setToolTip("Pagos que no cambian la vigencia. El casillero se cobra en "
                                   "la pestaña Casillero, al asignarlo o renovarlo.")
        self.boton_recibo = boton("Ver / imprimir recibo")
        barra.addWidget(self.boton_mensualidad)
        barra.addWidget(self.boton_pago)
        barra.addWidget(self.boton_recibo)
        self.boton_anular_pago = None
        if self._actual.puede(Permiso.ANULAR_PAGOS):
            self.boton_anular_pago = boton("Anular pago…")
            self.boton_anular_pago.clicked.connect(self.anular_pago)
            barra.addWidget(self.boton_anular_pago)
        barra.addStretch()
        self.boton_pago.clicked.connect(self.registrar_pago)
        self.boton_recibo.clicked.connect(self.ver_recibo)
        prefijo = self._servicios.configuracion.obtener("recibo_prefijo")
        pestana = _tabla_con(
            ["Recibo", "Fecha", "Concepto", "Monto", "Método", "Referencia", "Usuario", "Estado"],
            [[celda(numero_recibo(prefijo, p.consecutivo), orden=p.consecutivo),
              celda(fecha_hora_local(p.fecha_hora), orden=p.fecha_hora),
              CONCEPTOS.get(p.concepto, p.concepto), celda(pesos(p.monto), orden=p.monto),
              METODOS.get(p.metodo, p.metodo), p.referencia or "", p.usuario,
              f"Anulado: {p.motivo_anulacion}" if p.anulado else "Válido"]
             for p in f.pagos],
            "No tiene pagos registrados.",
            datos=[p.id for p in f.pagos], botones=barra,
        )
        self.tabla_pagos = getattr(pestana, "tabla", None)
        # Bloqueo: los pagos no quedan a la vista de cualquiera.
        candado = QWidget()
        capa = QVBoxLayout(candado)
        capa.addStretch()
        capa.addWidget(etiqueta("🔒 Los pagos del cliente se ven con la clave de un "
                                "administrador.", "textoSuave"), 0, Qt.AlignmentFlag.AlignCenter)
        self.boton_ver_pagos = boton("Ver pagos con clave de administrador…", principal=True)
        self.boton_ver_pagos.clicked.connect(self.desbloquear_pagos)
        capa.addWidget(self.boton_ver_pagos, 0, Qt.AlignmentFlag.AlignCenter)
        capa.addStretch()
        contenedor = QWidget()
        self._pila_pagos = QStackedLayout(contenedor)
        self._pila_pagos.addWidget(candado)
        self._pila_pagos.addWidget(pestana)
        self._pestana_pagos_real = pestana
        if self.pagos_desbloqueados:
            self._pila_pagos.setCurrentWidget(pestana)
        return contenedor

    def desbloquear_pagos(self) -> bool:
        if not self.pagos_desbloqueados:
            from gimnasio.servicios.autorizaciones import PARA_MODULO_PAGOS
            from gimnasio.ui.autorizacion import pedir_clave_siempre

            ok, autorizacion = pedir_clave_siempre(self, self._servicios, self._actual,
                                                   PARA_MODULO_PAGOS)
            # Solo sirve para mostrar la pestaña: cobrar pide su propia autorización.
            self._servicios.autorizaciones.revocar(autorizacion)
            if not ok:
                return False
            self.pagos_desbloqueados = True
        self._pila_pagos.setCurrentWidget(self._pestana_pagos_real)
        return True

    @staticmethod
    def _id_seleccionado(t) -> int | None:
        if t is None:
            return None
        filas = t.selectionModel().selectedRows()
        if not filas:
            return None
        return t.item(filas[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def membresia_seleccionada(self):
        mid = self._id_seleccionado(self.tabla_membresias)
        return next((m for m in self.ficha.membresias if m.id == mid), None)

    def _botones(self, f: FichaCliente) -> QHBoxLayout:
        fila = QHBoxLayout()
        self.boton_modificar = boton("Modificar datos", principal=True)
        self.boton_foto = boton("Cambiar foto…")
        fila.addWidget(self.boton_modificar)
        fila.addWidget(self.boton_foto)
        for b in (self.boton_modificar, self.boton_foto):
            b.setVisible(self._actual.puede(Permiso.MODIFICAR_CONTACTO_CLIENTE))
        self.boton_vigencia = None
        if self._actual.puede(Permiso.MODIFICAR_CLIENTE_COMPLETO):
            self.boton_vigencia = boton("Cambiar vigencia…")
            self.boton_vigencia.setToolTip(
                "Solo el administrador: fija a mano hasta qué día está al día el cliente."
            )
            self.boton_vigencia.clicked.connect(self.cambiar_vigencia)
            fila.addWidget(self.boton_vigencia)
        self.boton_estado = None
        # Inactivar: solo el administrador. Activar (reactivar): libre, también Recepción.
        if (self._actual.puede(Permiso.ACTIVAR_CLIENTES)
                or (not f.activo and puede_reactivar(self._actual))):
            self.boton_estado = boton("Inactivar cliente…" if f.activo else "Activar cliente")
            self.boton_estado.clicked.connect(self.cambiar_estado)
            fila.addWidget(self.boton_estado)
        fila.addStretch()
        cerrar = boton("Cerrar")
        cerrar.clicked.connect(self.accept)
        fila.addWidget(cerrar)
        self.boton_modificar.clicked.connect(self.modificar)
        self.boton_foto.clicked.connect(self.cambiar_foto)
        return fila

    # --- acciones -------------------------------------------------------------
    def modificar(self) -> None:
        from gimnasio.ui.cliente_formulario import DialogoCliente

        if DialogoCliente(self._servicios, self._actual, self.ficha, padre=self).exec():
            self.cambio = True
            self.cargar()

    def cambiar_foto(self, ruta: str | None = None) -> None:
        if not ruta:
            ruta, _ = QFileDialog.getOpenFileName(
                self, "Elegir foto del cliente", "", "Imágenes (*.png *.jpg *.jpeg)"
            )
            if not ruta:
                return
        try:
            self._servicios.clientes.cambiar_foto(self._actual, self._cliente_id, ruta)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        self.cambio = True
        self.cargar()

    def cambiar_estado(self) -> None:
        if cambiar_estado(self, self._servicios, self._actual, self._cliente_id):
            self.cambio = True
            self.cargar()

    def cambiar_vigencia(self) -> None:
        if DialogoVigencia(self._servicios, self._actual, self.ficha, padre=self).exec():
            self.cambio = True
            self.cargar()

    # --- membresías y pagos ---------------------------------------------------
    def _recargar_en(self, indice: int) -> None:
        self.cambio = True
        self.cargar()
        self.pestanas.setCurrentIndex(indice)

    def renovar(self) -> None:
        if self.boton_renovar is None or not self.boton_renovar.isEnabled():
            return
        from gimnasio.ui.pagos import renovar_con_clave

        # Con la clave de un administrador, salvo si se abrió desde Clientes ya con la clave.
        if renovar_con_clave(self, self._servicios, self._actual, self._cliente_id,
                             self.ficha.nombre_completo, abrir=self.abrir,
                             autorizacion_clientes=self.autorizacion_clientes):
            self._recargar_en(PESTANA_MEMBRESIAS)

    def registrar_abono(self) -> None:
        from gimnasio.ui.pagos import DialogoPago

        m = self.membresia_seleccionada()
        if m is None:
            m = next((x for x in self.ficha.membresias if x.saldo > 0), None)
        if m is None or m.saldo <= 0:
            mostrar_error(self, ErrorValidacion(
                "Seleccione una membresía activa con saldo pendiente."))
            return
        dialogo = DialogoPago(self._servicios, self._actual, self._cliente_id, m,
                              self.ficha.nombre_completo, padre=self)
        dialogo.abrir = self.abrir
        if dialogo.exec():
            self._recargar_en(PESTANA_MEMBRESIAS)

    def registrar_pago(self) -> None:
        from gimnasio.ui.pagos import DialogoPago

        dialogo = DialogoPago(self._servicios, self._actual, self._cliente_id,
                              nombre_cliente=self.ficha.nombre_completo, padre=self)
        dialogo.abrir = self.abrir
        if dialogo.exec():
            self._recargar_en(PESTANA_PAGOS)

    def ver_recibo(self) -> None:
        from gimnasio.ui.pagos import abrir_recibo

        pago_id = self._id_seleccionado(self.tabla_pagos)
        if pago_id is None:
            mostrar_error(self, ErrorValidacion("Seleccione un pago de la lista."))
            return
        abrir_recibo(self, self._servicios, self._actual, pago_id, self.abrir)

    def anular_pago(self) -> None:
        pago_id = self._id_seleccionado(self.tabla_pagos)
        pago = next((p for p in self.ficha.pagos if p.id == pago_id), None)
        if pago is None:
            mostrar_error(self, ErrorValidacion("Seleccione un pago de la lista."))
            return
        motivo = self.pedir_motivo(self, "Anular pago",
                                   f"Motivo para anular el pago de {pesos(pago.monto)} "
                                   "(queda en la auditoría).\nSi es el pago de una renovación, "
                                   "la vigencia vuelve a la fecha anterior:")
        if motivo is None:
            return
        try:
            anulado = self._servicios.pagos.anular_pago(self._actual, pago.id, motivo)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        self._recargar_en(PESTANA_PAGOS)
        informar(self, "Pago anulado", anulado.mensaje)

    def anular_membresia(self) -> None:
        m = self.membresia_seleccionada()
        if m is None:
            mostrar_error(self, ErrorValidacion("Seleccione una membresía de la lista."))
            return
        motivo = self.pedir_motivo(
            self, "Anular membresía",
            f"Motivo para anular la membresía {m.plan} del {fecha(m.fecha_inicio)} al "
            f"{fecha(m.fecha_fin)}. También se anulan sus pagos ({pesos(m.pagado)}):")
        if motivo is None:
            return
        try:
            self._servicios.pagos.anular_membresia(self._actual, m.id, motivo)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        self._recargar_en(PESTANA_MEMBRESIAS)

    # --- casillero ------------------------------------------------------------
    def _dialogo_casillero(self, dialogo) -> bool:
        if hasattr(dialogo, "abrir"):
            dialogo.abrir = self.abrir
        if self.ejecutar(dialogo):
            self._recargar_en(PESTANA_CASILLERO)
            return True
        return False

    def asignar_casillero(self) -> bool:
        from gimnasio.ui.casilleros import DialogoAsignarCasillero

        f = self.ficha
        return self._dialogo_casillero(DialogoAsignarCasillero(
            self._servicios, self._actual, cliente_id=f.id, nombre_cliente=f.nombre_completo,
            sexo=f.sexo, padre=self))

    def renovar_casillero(self) -> bool:
        from gimnasio.ui.casilleros import DialogoRenovarCasillero

        info = self.ficha.casillero_actual
        if info is None:
            return False
        try:
            dialogo = DialogoRenovarCasillero(self._servicios, self._actual, info.asignacion_id,
                                              info.numero, self.ficha.nombre_completo, padre=self)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return False
        return self._dialogo_casillero(dialogo)

    def cambiar_casillero(self) -> bool:
        from gimnasio.ui.casilleros import DialogoCambiarCasillero

        info = self.ficha.casillero_actual
        if info is None:
            return False
        return self._dialogo_casillero(DialogoCambiarCasillero(
            self._servicios, self._actual, info.asignacion_id, info.numero,
            self.ficha.nombre_completo, self.ficha.sexo, padre=self))

    def liberar_casillero(self) -> bool:
        from gimnasio.ui.casilleros import DialogoLiberarCasillero

        info = self.ficha.casillero_actual
        if info is None:
            return False
        motivo = ("Vencido" if info.vigencia.value == "vencido"
                  else "Cliente inactivo" if not self.ficha.activo else "")
        return self._dialogo_casillero(DialogoLiberarCasillero(
            self._servicios, self._actual, info.asignacion_id, info.numero,
            self.ficha.nombre_completo, motivo, padre=self))

    # --- alertas --------------------------------------------------------------
    def nueva_alerta(self) -> None:
        dialogo = DialogoAlerta(self._servicios, self._actual, self._cliente_id,
                                self.ficha.nombre_completo, padre=self)
        if dialogo.exec():
            self._recargar_en(PESTANA_ALERTAS)

    def resolver_alerta(self) -> None:
        alerta_id = self._id_seleccionado(self.tabla_alertas)
        if alerta_id is None:
            alerta_id = next((a.id for a in self.ficha.alertas if a.activa), None)
        if alerta_id is None:
            mostrar_error(self, ErrorValidacion("No hay alertas activas para resolver."))
            return
        try:
            self._servicios.alertas.resolver(self._actual, alerta_id)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        self._recargar_en(PESTANA_ALERTAS)


class DialogoAlerta(_DialogoBase):
    """Nueva alerta manual: mensaje, nivel y (opcional) hasta qué fecha aplica."""

    def __init__(self, servicios: Servicios, actual: UsuarioActual, cliente_id: int,
                 nombre_cliente: str, padre: QWidget | None = None):
        super().__init__("Nueva alerta", f"{nombre_cliente}: se mostrará en Recepción "
                         "cada vez que ingrese, hasta que se resuelva.", padre)
        self.setMinimumWidth(480)
        self._servicios, self._actual, self._cliente_id = servicios, actual, cliente_id
        self.alerta_id: int | None = None
        self.campo_mensaje = QLineEdit()
        self.campo_mensaje.setMaxLength(300)
        self.campo_mensaje.setPlaceholderText("Ej.: falta copia del documento")
        self.campo_nivel = QComboBox()
        for valor, texto in NIVELES.items():
            self.campo_nivel.addItem(texto, valor)
        self.campo_hasta = QCheckBox("Solo hasta una fecha")
        from gimnasio.ui.pagos import campo_fecha

        self.fecha_hasta = campo_fecha(servicios.alertas.hoy())
        self.fecha_hasta.setEnabled(False)
        self.campo_hasta.toggled.connect(self.fecha_hasta.setEnabled)
        self.formulario.addRow("Mensaje", self.campo_mensaje)
        self.formulario.addRow("Nivel", self.campo_nivel)
        self.formulario.addRow(self.campo_hasta, self.fecha_hasta)
        cancelar = boton("Cancelar")
        self.boton_guardar = boton("Guardar alerta", principal=True)
        self._botones.addWidget(cancelar)
        self._botones.addWidget(self.boton_guardar)
        cancelar.clicked.connect(self.reject)
        self.boton_guardar.clicked.connect(self.guardar)
        self.campo_mensaje.returnPressed.connect(self.guardar)

    def guardar(self) -> None:
        from gimnasio.ui.pagos import leer_fecha

        try:
            self.alerta_id = self._servicios.alertas.crear(
                self._actual, self._cliente_id, self.campo_mensaje.text(),
                self.campo_nivel.currentData(),
                fecha_fin=leer_fecha(self.fecha_hasta) if self.campo_hasta.isChecked() else None,
            )
        except ErrorNegocio as e:
            self.mostrar_error(str(e))
            return
        self.accept()


class DialogoVigencia(_DialogoBase):
    """Solo admin: asigna a mano la fecha hasta la que el cliente está al día."""

    def __init__(self, servicios: Servicios, actual: UsuarioActual, ficha: FichaCliente,
                 padre: QWidget | None = None):
        actual_texto = (f"Hoy vence el {fecha(ficha.fecha_fin)} ({ficha.plan_actual})."
                        if ficha.fecha_fin else "El cliente no tiene membresías.")
        super().__init__(
            "Cambiar vigencia",
            f"{ficha.nombre_completo} · código {ficha.codigo}. {actual_texto} "
            "Se ajusta la fecha de fin de su última membresía y queda en la auditoría.",
            padre,
        )
        self._servicios, self._actual, self._ficha = servicios, actual, ficha
        self.campo_fecha = QLineEdit(fecha(ficha.fecha_fin) if ficha.fecha_fin else "")
        self.campo_fecha.setPlaceholderText("dd/mm/aaaa")
        self.campo_fecha.setMaximumWidth(140)
        self.formulario.addRow("Al día hasta *", self.campo_fecha)
        self.campo_plan = None
        if not any(m.estado == "activa" for m in ficha.membresias):
            self.campo_plan = QComboBox()
            for plan_id, nombre in servicios.clientes.planes(actual):
                self.campo_plan.addItem(nombre, plan_id)
            # Mensual queda escogido; otro plan se elige a mano.
            indice = self.campo_plan.findData(servicios.clientes.plan_predeterminado(actual))
            if indice >= 0:
                self.campo_plan.setCurrentIndex(indice)
            self.formulario.addRow("Plan *", self.campo_plan)
        self.campo_motivo = QLineEdit()
        self.campo_motivo.setMaxLength(150)
        self.campo_motivo.setPlaceholderText("Por ejemplo: cliente antiguo, compensación, error")
        self.formulario.addRow("Motivo *", self.campo_motivo)
        guardar = boton("Guardar", principal=True)
        cancelar = boton("Cancelar")
        self._botones.addWidget(cancelar)
        self._botones.addWidget(guardar)
        cancelar.clicked.connect(self.reject)
        guardar.clicked.connect(self.guardar)
        self.campo_motivo.returnPressed.connect(self.guardar)
        self.campo_fecha.setFocus()
        self.campo_fecha.selectAll()

    def guardar(self) -> None:
        from gimnasio.formato import leer_fecha

        try:
            nueva = leer_fecha(self.campo_fecha.text())
            if nueva is None:
                raise ErrorValidacion("Escriba la nueva fecha de vencimiento (dd/mm/aaaa).")
            self._servicios.clientes.cambiar_vigencia(
                self._actual, self._ficha.id, nueva, self.campo_motivo.text(),
                plan_id=self.campo_plan.currentData() if self.campo_plan else None,
            )
        except (ErrorNegocio, ValueError) as e:
            self.mostrar_error(str(e))
            return
        self.accept()
