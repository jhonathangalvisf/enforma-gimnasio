"""Impresión directa del recibo en la impresora predeterminada de Windows.

El recibo se dibuja con el mismo código que el PDF (`recibo._dibujar`), pero sobre un
`LienzoQt`, que traduce las órdenes de reportlab a QPainter. Así no hace falta abrir el
PDF ni depender del programa que Windows use para los PDF: el recibo sale directo.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize,
                           QPainter, QPaintDevice, QPen)
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from gimnasio.reportes.recibo import ANCHO, _dibujar, alto_recibo
from gimnasio.servicios.errores import ErrorNegocio

if TYPE_CHECKING:
    from gimnasio.servicios.pagos import DatosRecibo


class ErrorImpresion(ErrorNegocio):
    """No se pudo imprimir (no hay impresora o la impresora no respondió)."""


class SinImpresoraDeRecibos(ErrorImpresion):
    """No hay impresora de papel predeterminada (ninguna, o una que guarda archivos)."""


# Impresoras de Windows que no imprimen en papel sino que piden dónde guardar un archivo.
# Con ellas el recibo no se "imprime": Windows abriría «Guardar resultado de impresión».
IMPRESORAS_VIRTUALES = ("pdf", "xps", "onenote", "fax", "send to", "enviar a")


def es_impresora_virtual(nombre: str) -> bool:
    nombre = nombre.lower()
    return any(v in nombre for v in IMPRESORAS_VIRTUALES)


def impresora_predeterminada() -> str | None:
    """Nombre de la impresora predeterminada de Windows, o None si no hay ninguna."""
    info = QPrinterInfo.defaultPrinter()
    return None if info.isNull() or not info.printerName() else info.printerName()


def imprimir_recibo(datos: DatosRecibo, impresora: QPrinter | None = None) -> str:
    """Manda el recibo a la impresora (por defecto la predeterminada de Windows).
    Devuelve el nombre de la impresora. Lanza ErrorImpresion si no se pudo."""
    if impresora is None:
        nombre = impresora_predeterminada()
        if nombre is None:
            raise SinImpresoraDeRecibos(
                "Este computador no tiene una impresora predeterminada. Elija una en "
                "Windows (Configuración → Impresoras y escáneres).")
        if es_impresora_virtual(nombre):
            raise SinImpresoraDeRecibos(
                f"La impresora predeterminada de Windows es «{nombre}», que no imprime en "
                "papel sino que guarda un archivo. Conecte la impresora de recibos y "
                "márquela como predeterminada en Windows (Configuración → Impresoras y "
                "escáneres).")
        impresora = QPrinter(QPrinterInfo.defaultPrinter(), QPrinter.PrinterMode.HighResolution)
    alto = alto_recibo(datos)
    impresora.setDocName(f"Recibo {datos.recibo}")
    impresora.setFullPage(True)
    impresora.setPageSize(QPageSize(QSizeF(ANCHO, alto), QPageSize.Unit.Point, "Recibo",
                                    QPageSize.SizeMatchPolicy.ExactMatch))
    impresora.setPageOrientation(QPageLayout.Orientation.Portrait)
    impresora.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Point)
    pintor = QPainter()
    if not pintor.begin(impresora):
        raise ErrorImpresion(
            f"La impresora «{impresora.printerName() or 'predeterminada'}» no respondió. "
            "Revise que esté encendida y conectada.")
    try:
        dibujar_en(pintor, datos, alto)
    finally:
        pintor.end()
    return impresora.printerName() or "PDF"


def dibujar_en(pintor: QPainter, datos: DatosRecibo, alto: float | None = None) -> None:
    """Dibuja el recibo con un QPainter ya iniciado (impresora, imagen, etc.)."""
    alto = alto or alto_recibo(datos)
    _dibujar(LienzoQt(pintor, alto), datos, alto)


def imagen_recibo(datos: DatosRecibo, dpi: int = 150) -> QImage:
    """El recibo como imagen (para pruebas y vista previa)."""
    alto = alto_recibo(datos)
    imagen = QImage(round(ANCHO * dpi / 72), round(alto * dpi / 72), QImage.Format.Format_RGB32)
    imagen.setDotsPerMeterX(round(dpi / 0.0254))
    imagen.setDotsPerMeterY(round(dpi / 0.0254))
    imagen.fill(Qt.GlobalColor.white)
    pintor = QPainter(imagen)
    try:
        dibujar_en(pintor, datos, alto)
    finally:
        pintor.end()
    return imagen


def _color(color) -> QColor:
    return QColor.fromRgbF(color.red, color.green, color.blue)


class LienzoQt:
    """Las órdenes de reportlab que usa el recibo, hechas con QPainter.

    reportlab mide en puntos con el origen abajo a la izquierda; aquí se pone esa misma
    escala en el pintor (y hacia arriba). El texto se dibuja en píxeles del dispositivo
    para que la letra tenga el tamaño exacto en el papel."""

    def __init__(self, pintor: QPainter, alto: float):
        self._p = pintor
        dispositivo: QPaintDevice = pintor.device()
        self._k = dispositivo.logicalDpiX() / 72.0
        self._ky = dispositivo.logicalDpiY() / 72.0
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        pintor.translate(0, alto * self._ky)
        pintor.scale(self._k, -self._ky)
        self._relleno = QColor(Qt.GlobalColor.black)
        self._trazo = QColor(Qt.GlobalColor.black)
        self._fuente = QFont("Arial")
        self._fuente.setPointSizeF(10)
        self._pila: list[tuple[QColor, QColor, QFont]] = []

    # --- estado ------------------------------------------------------------------------
    def setFont(self, nombre: str, tamano: float) -> None:
        fuente = QFont("Arial")
        fuente.setBold("Bold" in nombre)
        fuente.setPointSizeF(tamano)
        fuente.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        self._fuente = fuente

    def setFillColor(self, color) -> None:
        self._relleno = _color(color)

    def setStrokeColor(self, color) -> None:
        self._trazo = _color(color)

    def setFillAlpha(self, alfa: float) -> None:
        self._p.setOpacity(alfa)

    def saveState(self) -> None:
        self._p.save()
        self._pila.append((QColor(self._relleno), QColor(self._trazo), QFont(self._fuente)))

    def restoreState(self) -> None:
        self._p.restore()
        self._relleno, self._trazo, self._fuente = self._pila.pop()

    def translate(self, x: float, y: float) -> None:
        self._p.translate(x, y)

    def rotate(self, grados: float) -> None:
        self._p.rotate(grados)

    # --- texto -------------------------------------------------------------------------
    def _ancho(self, texto: str) -> float:
        """Ancho del texto en puntos."""
        return QFontMetricsF(self._fuente, self._p.device()).horizontalAdvance(texto) / self._k

    def drawString(self, x: float, y: float, texto: str) -> None:
        self._p.save()
        self._p.translate(x, y)
        self._p.scale(1 / self._k, -1 / self._ky)  # de vuelta a píxeles, y hacia abajo
        self._p.setFont(self._fuente)
        self._p.setPen(self._relleno)
        self._p.drawText(QPointF(0, 0), texto)
        self._p.restore()

    def drawRightString(self, x: float, y: float, texto: str) -> None:
        self.drawString(x - self._ancho(texto), y, texto)

    def drawCentredString(self, x: float, y: float, texto: str) -> None:
        self.drawString(x - self._ancho(texto) / 2, y, texto)

    # --- figuras -----------------------------------------------------------------------
    def _pincel(self, stroke: int, fill: int) -> None:
        self._p.setPen(QPen(self._trazo, 1.0) if stroke else Qt.PenStyle.NoPen)
        self._p.setBrush(self._relleno if fill else Qt.BrushStyle.NoBrush)

    def rect(self, x: float, y: float, ancho: float, alto: float, stroke: int = 1,
             fill: int = 0) -> None:
        self._pincel(stroke, fill)
        self._p.drawRect(QRectF(x, y, ancho, alto))

    def roundRect(self, x: float, y: float, ancho: float, alto: float, radio: float,
                  stroke: int = 1, fill: int = 0) -> None:
        self._pincel(stroke, fill)
        self._p.drawRoundedRect(QRectF(x, y, ancho, alto), radio, radio)

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self._p.setPen(QPen(self._trazo, 1.0))
        self._p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def drawImage(self, imagen, x: float, y: float, ancho: float, alto: float,
                  preserveAspectRatio: bool = False, mask=None) -> None:
        archivo = getattr(imagen, "fileName", None) or str(imagen)
        qimagen = QImage(str(archivo))
        if qimagen.isNull():
            return
        if preserveAspectRatio:  # como reportlab: centrada dentro del recuadro
            escala = min(ancho / qimagen.width(), alto / qimagen.height())
            w, h = qimagen.width() * escala, qimagen.height() * escala
            x, y, ancho, alto = x + (ancho - w) / 2, y + (alto - h) / 2, w, h
        self._p.save()
        self._p.translate(x, y + alto)
        self._p.scale(1, -1)  # la imagen va derecha, no volteada
        self._p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self._p.drawImage(QRectF(0, 0, ancho, alto), qimagen)
        self._p.restore()
