"""Guía impresa de Recepción (Fase 12): PDF con letra grande y los parámetros actuales."""

from __future__ import annotations

from reportlab.platypus import Paragraph

from gimnasio.reportes.guia_recepcion import DatosGuia, contenido_guia, crear_guia_recepcion_pdf


def _texto(datos: DatosGuia) -> str:
    partes = []

    def recorrer(bloque):
        if isinstance(bloque, Paragraph):
            partes.append(bloque.getPlainText())
        for hijo in getattr(bloque, "_content", []) or []:
            recorrer(hijo)
        for fila in getattr(bloque, "_cellvalues", []) or []:
            for celda in fila:
                recorrer(celda)

    for b in contenido_guia(datos):
        recorrer(b)
    return "\n".join(partes)


def test_la_guia_usa_los_parametros_actuales():
    texto = _texto(DatosGuia(dias_por_vencer=3, asistencia_duplicada="bloquear"))
    assert "quedan 3 días" in texto and "no deja" in texto
    assert "Enter otra vez" in _texto(DatosGuia())
    assert "sin preguntar" in _texto(DatosGuia(asistencia_duplicada="permitir"))
    for tecla in ("F2", "F3", "F5", "F6", "clave del administrador", "llame al administrador"):
        assert tecla in texto


def test_crear_pdf_carta_con_y_sin_logo(tmp_path):
    destino = crear_guia_recepcion_pdf(DatosGuia(), tmp_path / "guias" / "guia.pdf")
    assert destino.read_bytes().startswith(b"%PDF")
    logo_danado = tmp_path / "logo.png"
    logo_danado.write_bytes(b"no es una imagen")
    assert crear_guia_recepcion_pdf(DatosGuia(logo=logo_danado), tmp_path / "g2.pdf").exists()


def test_servicio_crea_la_guia_con_la_configuracion(servicios, admin, recepcion):
    servicios.configuracion.guardar(admin, {"dias_por_vencer": 4, "gimnasio_nombre": "Enforma"})
    ruta = servicios.reportes.guia_recepcion(recepcion)
    assert ruta.name == "guia_recepcion.pdf" and ruta.exists()
