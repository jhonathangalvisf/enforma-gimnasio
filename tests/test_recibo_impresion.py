"""Recibo directo a la impresora (sin abrir el PDF), con Qt en modo offscreen.

En las pruebas la "impresora" es un QPrinter que escribe un PDF, o una imagen."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtPrintSupport import QPrinter  # noqa: E402

from gimnasio.reportes import recibo_impresion  # noqa: E402
from gimnasio.reportes.recibo import ALTO, ANCHO  # noqa: E402
from gimnasio.reportes.recibo_impresion import ErrorImpresion, imagen_recibo  # noqa: E402
from gimnasio.servicios.casilleros import CasilleroEnRecibo  # noqa: E402
from gimnasio.servicios.pagos import DatosPago  # noqa: E402
from gimnasio.ui import pagos as ui_pagos  # noqa: E402
from tests.test_pagos import auditorias, cliente, fabrica, mensual  # noqa: E402,F401


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def pago_id(servicios, recepcion, mensual, cliente):  # noqa: F811
    return servicios.pagos.registrar_membresia(
        recepcion, cliente, mensual.id, pago=DatosPago(120_000)).pago.id


def impresora_pdf(ruta) -> QPrinter:
    impresora = QPrinter(QPrinter.PrinterMode.HighResolution)
    impresora.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    impresora.setOutputFileName(str(ruta))
    return impresora


def tinta(imagen, x0=0.0, x1=1.0, y0=0.0, y1=1.0) -> int:
    """Puntos no blancos dentro de una zona de la imagen (fracciones del ancho y alto)."""
    blanco = QColor("white").rgb()
    total = 0
    for y in range(int(imagen.height() * y0), int(imagen.height() * y1), 3):
        for x in range(int(imagen.width() * x0), int(imagen.width() * x1), 3):
            total += imagen.pixel(x, y) != blanco
    return total


def test_imprimir_en_impresora_registra_auditoria(qapp, servicios, recepcion, pago_id, tmp_path,
                                                  fabrica):
    ruta = tmp_path / "impreso.pdf"
    nombre = servicios.pagos.imprimir_recibo(recepcion, pago_id, impresora_pdf(ruta))
    assert nombre == "PDF"
    assert ruta.read_bytes().startswith(b"%PDF") and ruta.stat().st_size > 1000
    assert auditorias(fabrica, "recibo_impreso") == [{"recibo": "R-000001", "impresora": "PDF"}]


def test_hoja_de_21_5_por_9_5_cm(qapp, servicios, recepcion, pago_id):
    imagen = imagen_recibo(servicios.pagos.datos_recibo(recepcion, pago_id), dpi=72)
    assert (imagen.width(), imagen.height()) == (round(ANCHO), round(ALTO))


def test_dibuja_igual_que_el_pdf(qapp, servicios, recepcion, pago_id):
    """Encabezado azul arriba, nueva vigencia en verde y texto en todo el recibo."""
    imagen = imagen_recibo(servicios.pagos.datos_recibo(recepcion, pago_id), dpi=150)
    azul = QColor("#1f4e79").rgb()
    # El recuadro "RECIBO DE CAJA" está arriba a la derecha (no volteado).
    x = int(imagen.width() * 0.8)
    arriba = [imagen.pixel(x, y) for y in range(imagen.height() // 2)]
    assert azul in arriba
    abajo = [imagen.pixel(x, y) for y in range(imagen.height() // 2, imagen.height())]
    assert azul not in abajo
    assert QColor("#e8f3ec").rgb() in {imagen.pixel(x, y) for x in range(0, imagen.width(), 7)
                                        for y in range(0, imagen.height(), 7)}
    assert tinta(imagen, 0.0, 0.3, 0.3, 0.9) > 50   # etiquetas a la izquierda
    assert tinta(imagen, 0.3, 1.0, 0.3, 0.9) > 50   # valores
    assert tinta(imagen, 0.2, 0.8, 0.93, 1.0) > 10  # pie de página


def test_logo_derecho_arriba_a_la_izquierda(qapp, servicios, admin, recepcion, cliente,  # noqa: F811
                                            tmp_path):
    from PIL import Image

    logo = tmp_path / "origen_logo.png"
    Image.new("RGB", (200, 80), (200, 0, 0)).save(logo)
    servicios.configuracion.guardar_logo(admin, logo)
    p = servicios.pagos.registrar_pago(recepcion, cliente, DatosPago(5_000), concepto="otro")
    imagen = imagen_recibo(servicios.pagos.datos_recibo(recepcion, p.id), dpi=100)
    rojo = [(x, y) for y in range(0, imagen.height(), 2) for x in range(0, imagen.width(), 2)
            if QColor(imagen.pixel(x, y)).red() > 180 and QColor(imagen.pixel(x, y)).green() < 60]
    assert rojo
    assert max(y for _, y in rojo) < imagen.height() * 0.3
    assert max(x for x, _ in rojo) < imagen.width() * 0.5


def test_recibo_con_mensualidad_y_casillero(qapp, servicios, admin, recepcion, mensual,  # noqa: F811
                                            cliente, tmp_path):
    servicios.casilleros.crear_rango(admin, 1, 3, "mujeres")
    libre = servicios.casilleros.libres(admin)[0][0]
    r = servicios.casilleros.mensualidad_con_casillero(
        recepcion, cliente, mensual.id, pago=DatosPago(120_000),
        casillero=CasilleroEnRecibo(monto=20_000, casillero_id=libre, dias=30))
    datos = servicios.pagos.datos_recibo(recepcion, r.pago_id)
    assert len(datos.lineas) == 2
    assert imagen_recibo(datos, dpi=72).height() >= round(ALTO)
    ruta = tmp_path / "doble.pdf"
    servicios.pagos.imprimir_recibo(recepcion, r.pago_id, impresora_pdf(ruta))
    assert ruta.stat().st_size > 1000


def test_sin_impresora_predeterminada(qapp, servicios, recepcion, pago_id, monkeypatch, fabrica):
    monkeypatch.setattr(recibo_impresion, "impresora_predeterminada", lambda: None)
    with pytest.raises(ErrorImpresion, match="impresora predeterminada"):
        servicios.pagos.imprimir_recibo(recepcion, pago_id)
    assert auditorias(fabrica, "recibo_impreso") == []


@pytest.mark.parametrize("nombre", ["Microsoft Print to PDF", "Microsoft XPS Document Writer",
                                    "OneNote (Desktop)", "Fax"])
def test_impresora_virtual_no_se_usa(qapp, servicios, recepcion, pago_id, monkeypatch, fabrica,
                                      nombre):
    """Una impresora que guarda archivos abriría «Guardar resultado de impresión»."""
    monkeypatch.setattr(recibo_impresion, "impresora_predeterminada", lambda: nombre)
    with pytest.raises(recibo_impresion.SinImpresoraDeRecibos, match="no imprime en papel"):
        servicios.pagos.imprimir_recibo(recepcion, pago_id)
    assert auditorias(fabrica, "recibo_impreso") == []
    assert not recibo_impresion.es_impresora_virtual("EPSON TM-T20III")


# --- desde la interfaz -------------------------------------------------------------------

def test_al_guardar_va_directo_a_la_impresora(qapp, servicios, recepcion, pago_id, monkeypatch):
    impresos, abiertos = [], []
    monkeypatch.setattr(servicios.pagos, "imprimir_recibo",
                        lambda actual, pid, impresora=None: impresos.append(pid) or "Epson")
    monkeypatch.setattr(ui_pagos, "abrir_archivo", abiertos.append)
    generados = []
    monkeypatch.setattr(servicios.pagos, "generar_recibo", lambda *a, **k: generados.append(a))
    ruta = ui_pagos.abrir_recibo(None, servicios, recepcion, pago_id, imprimir=True)
    assert impresos == [pago_id] and abiertos == []
    assert ruta is None and generados == []  # no se guarda ningún PDF en el computador


def test_sin_impresora_de_papel_solo_avisa(qapp, servicios, recepcion, pago_id, monkeypatch):
    """Sin impresora (o con «Microsoft Print to PDF»): ni error ni PDF, solo un aviso."""
    avisos, errores, abiertos = [], [], []
    monkeypatch.setattr(recibo_impresion, "impresora_predeterminada",
                        lambda: "Microsoft Print to PDF")
    monkeypatch.setattr(ui_pagos, "informar", lambda _p, t, x: avisos.append(x))
    monkeypatch.setattr(ui_pagos, "mostrar_error", lambda _p, e: errores.append(str(e)))
    monkeypatch.setattr(ui_pagos, "abrir_archivo", abiertos.append)
    assert ui_pagos.abrir_recibo(None, servicios, recepcion, pago_id, imprimir=True) is None
    assert errores == [] and abiertos == []
    assert "Microsoft Print to PDF" in avisos[0] and "quedó guardado" in avisos[0]


def test_si_no_imprime_avisa_y_abre_el_pdf(qapp, servicios, recepcion, pago_id, monkeypatch):
    avisos, abiertos = [], []

    def falla(*_a, **_k):
        raise ErrorImpresion("La impresora no respondió.")

    monkeypatch.setattr(servicios.pagos, "imprimir_recibo", falla)
    monkeypatch.setattr(ui_pagos, "mostrar_error", lambda _p, e: avisos.append(str(e)))
    # abrir_recibo compara con el visor de Windows de este módulo: se reemplaza ese.
    monkeypatch.setattr(ui_pagos, "abrir_archivo", abiertos.append)
    ui_pagos.abrir_recibo(None, servicios, recepcion, pago_id, imprimir=True)
    assert "no respondió" in avisos[0] and "a mano" in avisos[0]
    assert len(abiertos) == 1 and abiertos[0].name == "R-000001.pdf"


def test_ver_recibo_sigue_abriendo_el_pdf(qapp, servicios, recepcion, pago_id, monkeypatch):
    impresos, abiertos = [], []
    monkeypatch.setattr(servicios.pagos, "imprimir_recibo",
                        lambda *a, **k: impresos.append(a))
    ui_pagos.abrir_recibo(None, servicios, recepcion, pago_id, abiertos.append)
    assert impresos == [] and len(abiertos) == 1


def test_dialogo_renovar_imprime_al_guardar(qapp, servicios, recepcion, mensual, cliente,  # noqa: F811
                                            monkeypatch):
    from gimnasio.ui.pagos import DialogoMembresia

    impresos = []
    monkeypatch.setattr(servicios.pagos, "imprimir_recibo",
                        lambda actual, pid, impresora=None: impresos.append(pid) or "Epson")
    d = DialogoMembresia(servicios, recepcion, cliente)
    assert d.abrir_recibo.text() == "Imprimir el recibo al guardar" and d.abrir_recibo.isChecked()
    d.guardar()
    assert d.resultado is not None and impresos == [d.resultado.pago.id]
