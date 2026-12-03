"""Guía impresa de Recepción (Fase 12): hoja carta con letra grande para el personal.

Pensada para personas mayores: frases cortas, pasos numerados, los colores de la tarjeta
en recuadros de color y las teclas en una tabla. Se imprime desde Ayuda →
«Imprimir guía de Recepción» y se puede pegar al lado del computador.

Usa los parámetros actuales (días para «por vencer» y la regla del segundo ingreso), así
la hoja impresa dice lo mismo que hace el programa.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

MARGEN = 15 * mm
LETRA = 15          # cuerpo del texto, en puntos (grande a propósito)
LETRA_TITULO = 26
LETRA_SECCION = 19

VERDE = colors.HexColor("#1e8e3e")
AMARILLO = colors.HexColor("#f2b400")
ROJO = colors.HexColor("#c62828")
AZUL = colors.HexColor("#1f4e79")
GRIS = colors.HexColor("#eeeeee")


@dataclass(frozen=True)
class DatosGuia:
    gimnasio_nombre: str = "Enforma"
    logo: Path | None = None
    dias_por_vencer: int = 5
    asistencia_duplicada: str = "avisar"  # avisar / bloquear / permitir


def _estilos() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("cuerpo", fontName="Helvetica", fontSize=LETRA, leading=LETRA * 1.35)
    return {
        "cuerpo": base,
        "titulo": ParagraphStyle("titulo", parent=base, fontName="Helvetica-Bold",
                                 fontSize=LETRA_TITULO, leading=LETRA_TITULO * 1.2,
                                 alignment=TA_CENTER, textColor=AZUL),
        "subtitulo": ParagraphStyle("subtitulo", parent=base, alignment=TA_CENTER,
                                    textColor=colors.HexColor("#444444")),
        "seccion": ParagraphStyle("seccion", parent=base, fontName="Helvetica-Bold",
                                  fontSize=LETRA_SECCION, leading=LETRA_SECCION * 1.25,
                                  textColor=AZUL, spaceBefore=4 * mm, spaceAfter=1.5 * mm),
        "paso": ParagraphStyle("paso", parent=base, leftIndent=9 * mm, firstLineIndent=-9 * mm,
                               spaceAfter=1.2 * mm),
        "celda": ParagraphStyle("celda", parent=base, fontSize=LETRA - 1,
                                leading=(LETRA - 1) * 1.3),
        "celda_blanca": ParagraphStyle("celda_blanca", parent=base, fontName="Helvetica-Bold",
                                       fontSize=LETRA, textColor=colors.white),
        "celda_negra": ParagraphStyle("celda_negra", parent=base, fontName="Helvetica-Bold",
                                      fontSize=LETRA, textColor=colors.black),
        "aviso": ParagraphStyle("aviso", parent=base, fontName="Helvetica-Bold",
                                alignment=TA_CENTER, textColor=colors.white,
                                fontSize=LETRA + 1, leading=(LETRA + 1) * 1.35),
    }


def _pasos(textos: list[str], e: dict[str, ParagraphStyle]) -> list[Paragraph]:
    return [Paragraph(f"<b>{i}.</b>&nbsp;&nbsp;{t}", e["paso"]) for i, t in enumerate(textos, 1)]


def _texto_duplicado(regla: str) -> str:
    if regla == "bloquear":
        return ("La tarjeta dice <b>«Ya ingresó hoy a las ...»</b> y el programa <b>no deja</b> "
                "registrar un segundo ingreso el mismo día.")
    if regla == "permitir":
        return ("El programa registra el nuevo ingreso <b>sin preguntar</b>. "
                "Contará como una sola persona en el día.")
    return ("La tarjeta dice <b>«Ya ingresó hoy a las ...»</b>. Presione <b>Enter</b> otra vez "
            "para registrarlo de nuevo, o <b>Esc</b> para cancelar.")


def contenido_guia(datos: DatosGuia) -> list:
    """Los bloques de la guía (separado de la creación del PDF para poder probarlo)."""
    e = _estilos()
    bloques: list = []

    if datos.logo:
        try:
            imagen = Image(str(datos.logo))
            ancho, alto = imagen.imageWidth, imagen.imageHeight
            imagen.drawHeight = 18 * mm
            imagen.drawWidth = min(60 * mm, 18 * mm * ancho / alto)
            bloques.append(imagen)
        except Exception:  # un logo dañado no debe impedir la guía
            pass
    bloques.append(Paragraph("Guía rápida de Recepción", e["titulo"]))
    bloques.append(Paragraph(
        f"{datos.gimnasio_nombre} · Téngala al lado del computador", e["subtitulo"]))
    bloques.append(Spacer(1, 4 * mm))

    bloques.append(Paragraph("Cuando llega un cliente", e["seccion"]))
    bloques += _pasos([
        "Pídale su <b>código</b> (el número que le dio el gimnasio).",
        "Escríbalo y presione <b>Enter</b>. No hace falta hacer clic: el cuadro del código "
        "siempre está listo. Los ceros de la izquierda no hacen falta.",
        "Mire el <b>color</b> de la tarjeta grande (vea el cuadro de abajo).",
        "El cuadro se limpia solo. Ya puede atender al siguiente.",
    ], e)

    bloques.append(Paragraph("Qué significa cada color", e["seccion"]))
    filas = [
        [Paragraph("VERDE", e["celda_blanca"]),
         Paragraph("<b>BIENVENIDO.</b> Está al día. <b>Puede entrar.</b>", e["celda"])],
        [Paragraph("AMARILLO", e["celda_negra"]),
         Paragraph(f"<b>Puede entrar</b>, pero avísele: le quedan {datos.dias_por_vencer} días "
                   "o menos de plan, debe un saldo o se le venció el casillero. "
                   "La tarjeta dice cuál es el caso.", e["celda"])],
        [Paragraph("ROJO<br/>y suena", e["celda_blanca"]),
         Paragraph("<b>No puede entrar todavía:</b> plan vencido, sin plan o cliente inactivo. "
                   "Vea «Cuando sale rojo».", e["celda"])],
    ]
    tabla = Table(filas, colWidths=[38 * mm, None])
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), VERDE),
        ("BACKGROUND", (0, 1), (0, 1), AMARILLO),
        ("BACKGROUND", (0, 2), (0, 2), ROJO),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 1, colors.grey),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
    ]))
    bloques.append(tabla)

    bloques.append(KeepTogether([
        Paragraph("Cuando sale rojo", e["seccion"]),
        *_pasos([
            "<b>Plan vencido o sin plan:</b> si el cliente va a pagar, presione <b>F2 "
            "(Renovar ahora)</b>. Se pide la <b>clave del administrador</b>.",
            "<b>Cliente inactivo:</b> presione <b>F5 (Activar cliente)</b> y luego cobre la "
            "mensualidad con la clave del administrador.",
            "<b>Si paga después:</b> solo un administrador puede dejarlo entrar con "
            "<b>F3 (Ingreso autorizado)</b>, escribiendo su usuario y contraseña.",
        ], e),
    ]))

    bloques.append(KeepTogether([
        Paragraph("Otros casos", e["seccion"]),
        Paragraph("<b>No recuerda su código:</b> presione <b>F6</b>, escriba su cédula, nombre "
                  "o teléfono, elija con las flechas y presione Enter.", e["paso"]),
        Paragraph(f"<b>Ya entró hoy:</b> {_texto_duplicado(datos.asistencia_duplicada)}",
                  e["paso"]),
        Paragraph("<b>Código no encontrado:</b> revise el número con el cliente o búsquelo "
                  "con <b>F6</b>.", e["paso"]),
        Paragraph("<b>Viene un invitado (no es cliente):</b> menú <b>Invitados</b>, escriba "
                  "su documento y presione Enter. Los invitados no pagan.", e["paso"]),
        Paragraph("<b>No se ve bien:</b> <b>Ctrl +</b> agranda la letra y <b>Ctrl -</b> la "
                  "achica.", e["paso"]),
    ]))

    teclas = [
        ("Enter", "Registra el código escrito"),
        ("Esc", "Cancela o borra lo escrito"),
        ("F1", "Abre la ayuda de la pantalla"),
        ("F2", "Renovar ahora (cobrar; pide clave del administrador)"),
        ("F3", "Ingreso autorizado (solo con el administrador)"),
        ("F4", "Abre la ficha del cliente"),
        ("F5", "Activar cliente inactivo"),
        ("F6", "Buscar por cédula, nombre o teléfono"),
        ("F11", "Pantalla completa (otra vez F11 para volver)"),
    ]
    tabla_teclas = Table(
        [[Paragraph(f"<b>{t}</b>", e["celda"]), Paragraph(d, e["celda"])] for t, d in teclas],
        colWidths=[25 * mm, None])
    tabla_teclas.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), GRIS),
        ("BOX", (0, 0), (-1, -1), 1, colors.grey),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5 * mm),
    ]))
    bloques.append(KeepTogether([Paragraph("Teclas", e["seccion"]), tabla_teclas]))

    aviso = Table([[Paragraph(
        "Si algo no funciona o tiene dudas, NO apague el computador: llame al administrador. "
        "Nunca escriba la clave del administrador en un papel.", e["aviso"])]])
    aviso.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AZUL),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
    ]))
    bloques += [Spacer(1, 5 * mm), KeepTogether([aviso])]
    return bloques


def crear_guia_recepcion_pdf(datos: DatosGuia, destino: Path) -> Path:
    """Escribe la guía en `destino` (PDF tamaño carta) y devuelve la ruta."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    documento = SimpleDocTemplate(
        str(destino), pagesize=letter, leftMargin=MARGEN, rightMargin=MARGEN,
        topMargin=MARGEN, bottomMargin=MARGEN,
        title="Guía rápida de Recepción", author=datos.gimnasio_nombre)
    documento.build(contenido_guia(datos), onLaterPages=_numero_pagina,
                    onFirstPage=_numero_pagina)
    return destino


def _numero_pagina(lienzo, documento) -> None:
    lienzo.saveState()
    lienzo.setFont("Helvetica", 10)
    lienzo.setFillColor(colors.grey)
    lienzo.drawRightString(letter[0] - MARGEN, 8 * mm, f"Página {documento.page}")
    lienzo.restoreState()


__all__ = ["DatosGuia", "contenido_guia", "crear_guia_recepcion_pdf"]
