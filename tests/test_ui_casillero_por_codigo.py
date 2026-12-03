"""Asignar casillero por código del cliente desde la pantalla de Casilleros: busca por
código, avisa la zona, cobra el casillero con recibo sin exigir la mensualidad."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from sqlalchemy import select  # noqa: E402

from gimnasio.modelos import Pago  # noqa: E402
from gimnasio.servicios.clientes import DatosCliente  # noqa: E402
from gimnasio.ui.casilleros import DialogoAsignarPorCodigo, PantallaCasilleros  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class Abridor:
    def __init__(self):
        self.rutas = []

    def __call__(self, ruta):
        self.rutas.append(ruta)


def nuevo_cliente(servicios, admin, n, sexo):
    return servicios.clientes.registrar(admin, DatosCliente(
        tipo_documento="CC", documento=f"9080700{n:03d}",
        nombres="Carlos" if sexo == "M" else "Marta", apellidos=f"Ruiz {n}", sexo=sexo,
        telefonos=[f"31512345{n:02d}"]))


@pytest.fixture
def catalogo(servicios, admin):
    servicios.casilleros.crear_rango(admin, 1, 2, "hombres")
    servicios.casilleros.crear_rango(admin, 3, 4, "mujeres")
    servicios.casilleros.crear_rango(admin, 5, 5, "mixto")
    servicios.casilleros.poner_en_mantenimiento(
        admin, servicios.casilleros.por_numero(admin, "5").casillero_id, "puerta dañada")


def test_por_numero_acepta_sin_ceros(servicios, admin, catalogo):
    assert servicios.casilleros.por_numero(admin, "3").numero == "003"
    assert servicios.casilleros.por_numero(admin, "003").zona == "mujeres"
    assert servicios.casilleros.por_numero(admin, "99") is None


def test_asigna_por_codigo_cobra_y_genera_recibo_sin_mensualidad(
        qapp, servicios, recepcion, admin, catalogo, motor):
    marta = nuevo_cliente(servicios, admin, 1, "F")  # sin membresía
    p = PantallaCasilleros(servicios, recepcion).casilleros
    p.abrir = abridor = Abridor()
    p.actualizar()
    assert p.boton_por_codigo.isEnabled()  # sin seleccionar nada en la lista

    def ejecutar(d):
        assert isinstance(d, DialogoAsignarPorCodigo)
        assert d.periodo.cobrar.isChecked() and d.periodo.pago.monto.value() == 1
        assert d.abrir_recibo.isChecked()
        d.campo_codigo.setText(marta.codigo.lstrip("0"))
        d._enter_en_codigo()
        assert d.cliente.id == marta.id and "003" in d.libres_zona.text()
        d.campo_numero.setText("1")
        assert "Fuera de zona" in d.dato_casillero.text()
        d.guardar()
        assert d.resultado is None and "Fuera de zona" in d.error.text()
        d.campo_numero.setText("4")
        assert "libre" in d.dato_casillero.text()
        d.guardar()
        return d.result() == QtWidgets.QDialog.DialogCode.Accepted

    p.ejecutar = ejecutar
    assert p.asignar_por_codigo()
    f = p.seleccionado()
    assert f.numero == "004" and f.cliente_id == marta.id
    assert abridor.rutas and abridor.rutas[0].suffix == ".pdf"  # recibo como cualquier pago
    from sqlalchemy.orm import Session
    with Session(motor) as s:
        pagos = s.scalars(select(Pago).where(Pago.cliente_id == marta.id)).all()
    assert len(pagos) == 1 and pagos[0].monto == 1


def test_avisa_ocupado_mantenimiento_inexistente_y_ya_tiene(
        qapp, servicios, recepcion, admin, catalogo):
    carlos = nuevo_cliente(servicios, admin, 2, "M")
    otro = nuevo_cliente(servicios, admin, 3, "M")
    servicios.casilleros.asignar(
        admin, servicios.casilleros.por_numero(admin, "1").casillero_id, otro.id, dias=30)
    d = DialogoAsignarPorCodigo(servicios, recepcion)
    d.abrir = Abridor()
    d.guardar()
    assert "código del cliente" in d.error.text()
    d.campo_codigo.setText(carlos.codigo)
    d._enter_en_codigo()
    for numero, aviso in (("1", "ocupado"), ("5", "mantenimiento"), ("77", "No existe")):
        d.campo_numero.setText(numero)
        assert aviso in d.dato_casillero.text()
    d.campo_codigo.setText(otro.codigo)
    d._enter_en_codigo()
    assert "Ya tiene el casillero 001" in d.dato_cliente.text()
    d.campo_codigo.setText("123456789")
    assert d.buscar_cliente() is None and "No se encontró" in d.error.text()


def test_casillero_seleccionado_viene_escrito(qapp, servicios, recepcion, admin, catalogo):
    p = PantallaCasilleros(servicios, recepcion).casilleros
    p.actualizar()
    p.seleccionar("002")
    vistos = []
    p.ejecutar = lambda d: vistos.append(d.campo_numero.text()) and False
    p.asignar_por_codigo()
    assert vistos == ["002"]
