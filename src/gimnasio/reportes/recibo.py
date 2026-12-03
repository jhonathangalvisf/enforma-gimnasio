"""Recibo de pago en PDF (RF-P4): hoja de 21,5 × 9,5 cm (un tercio de hoja carta, para
sacar 3 recibos de cada hoja; pedido del dueño el 03/12/2026), con logo y consecutivo.

No es factura electrónica (fuera de alcance): es un recibo de caja interno.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from gimnasio.formato import fecha, fecha_hora_local, pesos

if TYPE_CHECKING:
    from gimnasio.servicios.pagos import DatosRecibo

ANCHO = 215 * mm            # 21,5 cm de ancho (el ancho de la hoja carta)
ALTO = 95 * mm              # 9,5 cm de alto (un tercio de la hoja carta)
MARGEN = 6 * mm
COLUMNA = 27 * mm           # donde empiezan los valores (columna izquierda)
PASO = 4.3 * mm             # alto de cada renglón
DERECHA = 132 * mm          # donde empieza la columna derecha (vigencia y total)


def crear_recibo_pdf(datos: DatosRecibo, destino: Path) -> Path:
    """Recibo de 21,5 × 9,5 cm. Si un recibo trae muchos conceptos y no cabe, la hoja
    crece lo justo (nunca se corta información)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    alto = alto_recibo(datos)
    c = canvas.Canvas(str(destino), pagesize=(ANCHO, alto))
    c.setTitle(f"Recibo {datos.recibo}")
    c.setAuthor(datos.gimnasio_nombre)
    _dibujar(c, datos, alto)
    c.showPage()
    c.save()
    return destino


def alto_recibo(datos: DatosRecibo) -> float:
    """Alto de la hoja en puntos: 9,5 cm, o lo justo para que quepan todos los conceptos."""
    medida = canvas.Canvas(BytesIO(), pagesize=(ANCHO, 1000 * mm))
    usado = _dibujar(medida, datos, 1000 * mm)
    return max(ALTO, usado + 8 * mm)  # 8 mm para el pie de página


def _dibujar(c: canvas.Canvas, datos: DatosRecibo, alto: float) -> float:
    """Dibuja el recibo y devuelve cuánto alto ocupó el contenido (sin el pie).

    Arriba: logo y datos del gimnasio a la izquierda, «RECIBO DE CAJA» y su número a la
    derecha. Debajo, dos columnas: a la izquierda cliente, conceptos y método; a la
    derecha la nueva vigencia y el valor pagado, grandes.

    `c` es un lienzo de reportlab (PDF) o un `LienzoQt` (impresión directa, ver
    recibo_impresion.py): los dos entienden las mismas órdenes, así el papel impreso
    sale igual al PDF."""
    ancho = ANCHO
    tope = alto - MARGEN
    # Encabezado: solo el logo (sin repetir el nombre). Sin logo, el nombre en texto.
    x_texto = MARGEN
    alto_logo = 13 * mm
    con_logo = False
    if datos.logo:
        try:
            imagen = ImageReader(str(datos.logo))
            iw, ih = imagen.getSize()
            ancho_logo = min(45 * mm, alto_logo * iw / ih)
            c.drawImage(imagen, MARGEN, tope - alto_logo, ancho_logo, alto_logo,
                        preserveAspectRatio=True, mask="auto")
            x_texto = MARGEN + ancho_logo + 5 * mm
            con_logo = True
        except Exception:  # un logo dañado no debe impedir el recibo
            pass
    linea = tope - 4 * mm
    if not con_logo:
        c.setFont("Helvetica-Bold", 13)
        c.drawString(x_texto, linea, datos.gimnasio_nombre)
        linea -= 5 * mm
    c.setFont("Helvetica", 8)
    for texto in (
        f"NIT {datos.gimnasio_nit}" if datos.gimnasio_nit else "",
        datos.gimnasio_direccion,
        f"Tel. {datos.gimnasio_telefono}" if datos.gimnasio_telefono else "",
    ):
        if texto:
            c.drawString(x_texto, linea, texto)
            linea -= 3.6 * mm

    # Título y número, a la derecha del encabezado.
    c.setFillColor(colors.HexColor("#1f4e79"))
    c.rect(DERECHA, tope - 12 * mm, ancho - MARGEN - DERECHA, 12 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(DERECHA + 3 * mm, tope - 5 * mm, "RECIBO DE CAJA")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(DERECHA + 3 * mm, tope - 10 * mm, f"N.º {datos.recibo}")
    c.setFillColor(colors.black)
    inicio = min(linea + 3.6 * mm, tope - (alto_logo if con_logo else 6 * mm),
                 tope - 12 * mm) - 6 * mm

    # --- columna izquierda ---------------------------------------------------------
    y = inicio
    fin_izquierda = DERECHA - 5 * mm

    def fila(etiqueta: str, valor: str, negrita: bool = False, largo: int = 52) -> None:
        nonlocal y
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(MARGEN, y, etiqueta)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold" if negrita else "Helvetica", 8.8)
        partes = _partir(valor, largo)
        for i, parte in enumerate(partes):
            c.drawString(MARGEN + COLUMNA, y - i * 3.8 * mm, parte)
        y -= (len(partes) - 1) * 3.8 * mm + PASO

    fila("Fecha de pago", fecha_hora_local(datos.fecha_hora))
    fila("Cliente", datos.cliente_nombre, negrita=True)
    fila("Código", f"{datos.cliente_codigo}   ·   {datos.cliente_documento}", negrita=False)
    if datos.lineas:
        # Recibo con varios conceptos (mensualidad + casillero): uno por renglón.
        for i, item in enumerate(datos.lineas):
            c.setFont("Helvetica", 8)
            c.setFillColor(colors.HexColor("#555555"))
            c.drawString(MARGEN, y, "Conceptos" if i == 0 else "")
            c.setFillColor(colors.HexColor("#b42318") if item.anulado else colors.black)
            c.setFont("Helvetica", 8.8)
            texto = item.detalle + ("  (ANULADO)" if item.anulado else "")
            partes = _partir(texto, 38)
            for k, parte in enumerate(partes):
                c.drawString(MARGEN + COLUMNA, y - k * 3.8 * mm, parte)
            c.setFont("Helvetica-Bold", 8.8)
            c.drawRightString(fin_izquierda, y, pesos(item.monto))
            c.setFillColor(colors.black)
            y -= (len(partes) - 1) * 3.8 * mm + PASO
    else:
        fila("Concepto", datos.detalle)
    fila("Método de pago", datos.metodo + (f" · Ref. {datos.referencia}" if datos.referencia else ""))
    if datos.vigencia_hasta is None:
        # Pago que no es mensualidad: se aclara hasta cuándo está al día el cliente.
        fila("Vigencia actual",
             f"Hasta el {fecha(datos.vigente_hasta)} (este pago no la cambia)"
             if datos.vigente_hasta else "Sin membresía (este pago no la cambia)")
    fila("Atendido por", datos.usuario)

    # --- columna derecha -----------------------------------------------------------
    ancho_derecha = ancho - MARGEN - DERECHA
    yd = inicio + 3 * mm
    if datos.vigencia_hasta is not None:
        # Recuadro destacado con la nueva vigencia (hasta qué día puede entrar).
        c.setFillColor(colors.HexColor("#e8f3ec"))
        c.setStrokeColor(colors.HexColor("#1e7b45"))
        c.roundRect(DERECHA, yd - 14 * mm, ancho_derecha, 14 * mm, 1.5 * mm, stroke=1, fill=1)
        c.setFillColor(colors.HexColor("#1e7b45"))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(DERECHA + 3 * mm, yd - 4.5 * mm, "NUEVA VIGENCIA")
        c.setFont("Helvetica-Bold", 11)
        c.drawString(DERECHA + 3 * mm, yd - 10.5 * mm,
                     f"Del {fecha(datos.vigencia_desde)} al {fecha(datos.vigencia_hasta)}")
        c.setFillColor(colors.black)
        yd -= 19 * mm
    else:
        yd -= 3 * mm
    c.setStrokeColor(colors.HexColor("#cccccc"))
    c.line(DERECHA, yd + 1.5 * mm, ancho - MARGEN, yd + 1.5 * mm)
    yd -= 3 * mm
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#555555"))
    c.drawString(DERECHA, yd, "TOTAL PAGADO" if datos.lineas else "VALOR PAGADO")
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 16)
    c.drawRightString(ancho - MARGEN, yd - 1 * mm, pesos(datos.monto))
    yd -= 6.5 * mm
    # Debajo del valor: precio y saldo de la membresía.
    if datos.precio_membresia is not None:
        c.setFont("Helvetica", 8)
        c.drawRightString(ancho - MARGEN, yd, f"Valor membresía {pesos(datos.precio_membresia)}")
        yd -= 3.8 * mm
    if datos.saldo_despues is not None:
        c.setFont("Helvetica-Bold" if datos.saldo_despues else "Helvetica", 8)
        c.drawRightString(ancho - MARGEN, yd, "Saldo pendiente " + (
            pesos(datos.saldo_despues) if datos.saldo_despues else "$ 0 (pagado)"))
        yd -= 3.8 * mm
    y = min(y, yd)

    if datos.anulado:
        c.saveState()
        c.setFillColor(colors.HexColor("#b42318"))
        c.setFont("Helvetica-Bold", 44)
        c.translate(ancho / 2, alto / 2)
        c.rotate(12)
        c.setFillAlpha(0.25)
        c.drawCentredString(0, -15, "ANULADO")
        c.restoreState()
        c.setFillColor(colors.HexColor("#b42318"))
        c.setFont("Helvetica-Bold", 8)
        for parte in _partir(f"ANULADO: {datos.motivo_anulacion}", 120):
            c.drawString(MARGEN, y, parte)
            y -= 3.8 * mm
        c.setFillColor(colors.black)

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#777777"))
    c.drawCentredString(ancho / 2, 4 * mm,
                        "Gracias por su pago. Este documento no es una factura electrónica.")
    c.setFillColor(colors.black)
    return alto - y


def _partir(texto: str, ancho: int) -> list[str]:
    """Divide un texto largo en líneas de máximo `ancho` caracteres (por palabras)."""
    lineas, actual = [], ""
    for palabra in (texto or "").split():
        if actual and len(actual) + 1 + len(palabra) > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    if actual:
        lineas.append(actual)
    return lineas or [""]
