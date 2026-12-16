"""Comparar los clientes del sistema nuevo con el programa anterior (Fase 12).

Sirve para revisar, durante las semanas en que los dos programas funcionan en paralelo,
que lo importado coincide con el programa en dBase. Se puede repetir las veces que se
quiera con una copia nueva de la carpeta DB3: nunca guarda nada en la base (solo una
línea de auditoría) y nunca toca la carpeta original (lee una copia).

Por cada código del programa anterior revisa: que exista en el sistema nuevo, el nombre,
el documento, si está activo, la fecha de vencimiento de la mensualidad y el casillero.

- **Diferencia:** algo que no coincide y conviene revisar (falta el cliente, vence antes
  en el sistema nuevo, otro casillero, etc.).
- **Aviso:** cambios normales del día a día, por ejemplo un cliente que renovó en el
  sistema nuevo y por eso vence después. Se listan aparte para no confundir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gimnasio.formato import fecha as formato_fecha, fecha_hora_local
from gimnasio.importacion import programa_anterior as pa
from gimnasio.modelos import Asistencia, Casillero, CasilleroAsignacion, Cliente, Membresia
from gimnasio.servicios.clientes import TIPO_SIN_DOCUMENTO
from gimnasio.texto import normalizar

DIFERENCIA = "Diferencia"
AVISO = "Aviso"


@dataclass(frozen=True)
class Diferencia:
    codigo: str
    nombre: str
    aspecto: str             # Cliente, Nombre, Documento, Estado, Vencimiento, Casillero
    programa_anterior: str
    sistema_nuevo: str
    gravedad: str            # DIFERENCIA o AVISO
    nota: str = ""


@dataclass
class ResultadoComparacion:
    clientes_anterior: int = 0
    clientes_nuevo: int = 0          # todos los clientes del sistema nuevo
    encontrados: int = 0             # códigos del programa anterior que están en el nuevo
    coinciden: int = 0               # encontrados sin ninguna diferencia
    faltan: int = 0
    solo_en_nuevo: int = 0           # inscritos en el sistema nuevo (no están en el anterior)
    al_dia_anterior: int = 0
    al_dia_nuevo: int = 0            # de los mismos códigos
    casilleros_anterior: int = 0     # ocupados
    casilleros_nuevo: int = 0        # ocupados en el sistema nuevo
    asistencias_anterior: int = 0
    asistencias_nuevo: int = 0       # hasta la última fecha del programa anterior
    ultima_asistencia_anterior: date | None = None
    diferencias: list[Diferencia] = field(default_factory=list)
    ruta_informe: Path | None = None

    @property
    def con_diferencias(self) -> int:
        return len({d.codigo for d in self.diferencias if d.gravedad == DIFERENCIA})

    @property
    def avisos(self) -> int:
        return sum(d.gravedad == AVISO for d in self.diferencias)

    def lineas_resumen(self) -> list[tuple[str, str]]:
        n = lambda v: f"{v:,}".replace(",", ".")  # noqa: E731
        hasta = (f" (hasta el {formato_fecha(self.ultima_asistencia_anterior)})"
                 if self.ultima_asistencia_anterior else "")
        return [
            ("Clientes en el programa anterior", n(self.clientes_anterior)),
            ("Encontrados en el sistema nuevo", n(self.encontrados)),
            ("Coinciden en todo", n(self.coinciden)),
            ("Clientes con diferencias para revisar", n(self.con_diferencias)),
            ("No están en el sistema nuevo", n(self.faltan)),
            ("Inscritos solo en el sistema nuevo", n(self.solo_en_nuevo)),
            ("Al día hoy: programa anterior / sistema nuevo",
             f"{n(self.al_dia_anterior)} / {n(self.al_dia_nuevo)}"),
            ("Casilleros ocupados: programa anterior / sistema nuevo",
             f"{n(self.casilleros_anterior)} / {n(self.casilleros_nuevo)}"),
            (f"Asistencias{hasta}: programa anterior / sistema nuevo",
             f"{n(self.asistencias_anterior)} / {n(self.asistencias_nuevo)}"),
            ("Avisos (cambios normales, por ejemplo renovaciones)", n(self.avisos)),
        ]

    @property
    def texto(self) -> str:
        return "\n".join(f"{a}: {b}" for a, b in self.lineas_resumen())


def _f(dia: date | None) -> str:
    return formato_fecha(dia) if dia else "Sin mensualidad"


def _numero(texto: str | None) -> str:
    """Número de casillero sin ceros a la izquierda ("007" = "7")."""
    limpio = (texto or "").strip().lstrip("0")
    return limpio or ("0" if texto and texto.strip() else "")


def nombre_normalizado(texto: str) -> str:
    """Nombre sin tildes, mayúsculas, asteriscos ni espacios de más (para comparar)."""
    return " ".join(normalizar(texto).replace("*", " ").split())


def comparar(sesion: Session, datos: pa.DatosAntiguos, hoy: date) -> ResultadoComparacion:
    """Compara los datos leídos del programa anterior con la base (sin modificarla)."""
    r = ResultadoComparacion()
    r.clientes_anterior = len(datos.clientes)
    r.clientes_nuevo = sesion.scalar(select(func.count(Cliente.id))) or 0

    clientes = {
        c.codigo: c for c in sesion.scalars(select(Cliente))
    }
    fin_nuevo = dict(sesion.execute(
        select(Membresia.cliente_id, func.max(Membresia.fecha_fin))
        .where(Membresia.estado != "anulada").group_by(Membresia.cliente_id)).all())
    casillero_nuevo = dict(sesion.execute(
        select(CasilleroAsignacion.cliente_id, Casillero.numero)
        .join(Casillero, Casillero.id == CasilleroAsignacion.casillero_id)
        .where(CasilleroAsignacion.fecha_liberacion.is_(None))).all())
    r.casilleros_nuevo = len(casillero_nuevo)

    casillero_anterior: dict[str, str] = {}
    for c in datos.casilleros:
        if c.codigo_cliente:
            casillero_anterior.setdefault(c.codigo_cliente, _numero(c.numero))
    r.casilleros_anterior = len(casillero_anterior)

    codigos_anterior = set()
    for viejo in datos.clientes:
        codigos_anterior.add(viejo.codigo)
        r.al_dia_anterior += bool(viejo.fecha_fin and viejo.fecha_fin >= hoy)
        nombre_viejo = f"{viejo.nombres} {viejo.apellidos}".strip()
        nuevo = clientes.get(viejo.codigo)
        if nuevo is None:
            r.faltan += 1
            r.diferencias.append(Diferencia(
                viejo.codigo, nombre_viejo, "Cliente", "Existe", "No existe", DIFERENCIA,
                "Revise el informe de la importación (hoja «Problemas»)."))
            continue
        r.encontrados += 1
        nombre_nuevo = f"{nuevo.nombres} {nuevo.apellidos}".strip()
        propias: list[Diferencia] = []

        def anotar(aspecto: str, antes: str, ahora: str, gravedad: str = DIFERENCIA,
                   nota: str = "") -> None:
            propias.append(Diferencia(viejo.codigo, nombre_nuevo, aspecto, antes, ahora,
                                      gravedad, nota))

        if nombre_normalizado(nombre_viejo) != nombre_normalizado(nombre_nuevo):
            anotar("Nombre", nombre_viejo, nombre_nuevo)

        if nuevo.documento != viejo.documento:
            if nuevo.tipo_documento == TIPO_SIN_DOCUMENTO:
                anotar("Documento", viejo.documento, "Sin documento", AVISO,
                       "Quedó «Sin documento» al importar; complételo en la ficha.")
            elif viejo.tipo_documento == TIPO_SIN_DOCUMENTO:
                anotar("Documento", "Sin documento", nuevo.documento, AVISO,
                       "Se completó en el sistema nuevo.")
            else:
                anotar("Documento", viejo.documento, nuevo.documento)

        activo_nuevo = nuevo.estado == "activo"
        if activo_nuevo != viejo.activo:
            anotar("Estado", "Activo" if viejo.activo else "Inactivo",
                   "Activo" if activo_nuevo else "Inactivo")

        fin = fin_nuevo.get(nuevo.id)
        r.al_dia_nuevo += bool(fin and fin >= hoy)
        if fin != viejo.fecha_fin:
            if fin and (viejo.fecha_fin is None or fin > viejo.fecha_fin):
                anotar("Vencimiento", _f(viejo.fecha_fin), _f(fin), AVISO,
                       "Vence después en el sistema nuevo (pagó allí, o falta registrar el "
                       "pago en el programa anterior).")
            else:
                anotar("Vencimiento", _f(viejo.fecha_fin), _f(fin), DIFERENCIA,
                       "Vence antes en el sistema nuevo: revise sus pagos.")

        antes = casillero_anterior.get(viejo.codigo, "")
        ahora = _numero(casillero_nuevo.get(nuevo.id))
        if antes != ahora:
            anotar("Casillero", antes or "Sin casillero", ahora or "Sin casillero")

        r.diferencias += propias
        r.coinciden += not any(d.gravedad == DIFERENCIA for d in propias)

    r.solo_en_nuevo = sum(1 for codigo in clientes if codigo not in codigos_anterior)

    r.asistencias_anterior = len(datos.asistencias)
    if datos.asistencias:
        r.ultima_asistencia_anterior = max(a.fecha for a in datos.asistencias)
        ids = {c.id for codigo, c in clientes.items() if codigo in codigos_anterior}
        por_cliente = sesion.execute(
            select(Asistencia.cliente_id, func.count(Asistencia.id)).where(
                Asistencia.eliminada.is_(False), Asistencia.resultado == "permitido",
                Asistencia.fecha <= r.ultima_asistencia_anterior,
            ).group_by(Asistencia.cliente_id)).all()
        r.asistencias_nuevo = sum(n for cliente_id, n in por_cliente if cliente_id in ids)

    orden = {DIFERENCIA: 0, AVISO: 1}
    r.diferencias.sort(key=lambda d: (orden[d.gravedad], d.aspecto, d.codigo))
    return r


def informe_excel(r: ResultadoComparacion, destino: Path, carpeta: Path | str,
                  ahora: datetime) -> Path:
    """Excel con el resumen, las diferencias y los avisos (una hoja cada uno)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resumen"
    hoja.append(["Comparación con el programa anterior"])
    hoja["A1"].font = Font(bold=True, size=13)
    hoja.append([f"Generado el {fecha_hora_local(ahora)} · carpeta {carpeta}"])
    hoja.append([])
    for etiqueta, valor in r.lineas_resumen():
        hoja.append([etiqueta, valor])
    hoja.column_dimensions["A"].width = 58
    hoja.column_dimensions["B"].width = 24

    for titulo, gravedad in (("Diferencias", DIFERENCIA), ("Avisos", AVISO)):
        h = libro.create_sheet(titulo)
        h.append(["Código", "Cliente", "Qué se compara", "Programa anterior", "Sistema nuevo",
                  "Nota"])
        for celda in h[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="1F4E79")
        for d in r.diferencias:
            if d.gravedad == gravedad:
                h.append([d.codigo, d.nombre, d.aspecto, d.programa_anterior, d.sistema_nuevo,
                          d.nota])
        for columna, ancho in zip("ABCDEF", (10, 34, 16, 22, 22, 60)):
            h.column_dimensions[columna].width = ancho
        h.freeze_panes = "A2"
        h.auto_filter.ref = h.dimensions

    destino.parent.mkdir(parents=True, exist_ok=True)
    libro.save(destino)
    return destino


__all__ = ["AVISO", "DIFERENCIA", "Diferencia", "ResultadoComparacion", "comparar",
           "informe_excel"]
