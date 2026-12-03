"""Cambiar de casillero por código del cliente desde la pantalla de Casilleros: el
cliente que ya tiene casillero pasa a otro libre, conserva la fecha de vencimiento, no
se cobra y el anterior queda libre."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from gimnasio.modelos import Pago  # noqa: E402
from gimnasio.servicios.clientes import DatosCliente  # noqa: E402
from gimnasio.ui.casilleros import DialogoCambiarPorCodigo, PantallaCasilleros  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def nuevo_cliente(servicios, admin, n, sexo):
    return servicios.clientes.registrar(admin, DatosCliente(
        tipo_documento="CC", documento=f"9080600{n:03d}",
        nombres="Carlos" if sexo == "M" else "Marta", apellidos=f"Ruiz {n}", sexo=sexo,
        telefonos=[f"31612345{n:02d}"]))


@pytest.fixture
def catalogo(servicios, admin):
    servicios.casilleros.crear_rango(admin, 1, 3, "mujeres")
    servicios.casilleros.crear_rango(admin, 4, 5, "hombres")
    servicios.casilleros.crear_rango(admin, 6, 6, "mixto")
    servicios.casilleros.poner_en_mantenimiento(
        admin, servicios.casilleros.por_numero(admin, "6").casillero_id, "puerta dañada")


def asignar(servicios, admin, numero, cliente):
    return servicios.casilleros.asignar(
        admin, servicios.casilleros.por_numero(admin, numero).casillero_id, cliente.id,
        dias=30)


def test_cambia_por_codigo_conserva_vencimiento_y_no_cobra(
        qapp, servicios, recepcion, admin, catalogo, motor):
    marta = nuevo_cliente(servicios, admin, 1, "F")
    antes = asignar(servicios, admin, "1", marta)
    with Session(motor) as s:
        pagos_antes = len(s.scalars(select(Pago).where(Pago.cliente_id == marta.id)).all())
    p = PantallaCasilleros(servicios, recepcion).casilleros
    p.actualizar()
    assert p.boton_cambiar_codigo.isEnabled()  # sin seleccionar nada en la lista

    def ejecutar(d):
        assert isinstance(d, DialogoCambiarPorCodigo)
        d.campo_codigo.setText(marta.codigo.lstrip("0"))
        d._enter_en_codigo()
        assert d.cliente.id == marta.id
        assert "Tiene ahora el casillero <b>001</b>" in d.dato_cliente.text()
        assert "002" in d.libres_zona.text() and "001" not in d.libres_zona.text()
        d.campo_numero.setText("1")
        assert "ya tiene" in d.dato_casillero.text()
        d.campo_numero.setText("4")
        assert "Fuera de zona" in d.dato_casillero.text()
        d.guardar()
        assert d.resultado is None and "Fuera de zona" in d.error.text()
        d.campo_numero.setText("3")
        assert "libre" in d.dato_casillero.text()
        d.guardar()
        assert d.anterior == "001"
        return d.result() == QtWidgets.QDialog.DialogCode.Accepted

    p.ejecutar = ejecutar
    assert p.cambiar_por_codigo()
    f = p.seleccionado()
    assert f.numero == "003" and f.cliente_id == marta.id
    ahora = servicios.casilleros.de_cliente(admin, marta.id)
    assert ahora.numero == "003" and ahora.vence == antes.vence
    assert not servicios.casilleros.por_numero(admin, "1").ocupado  # quedó libre
    with Session(motor) as s:
        pagos = s.scalars(select(Pago).where(Pago.cliente_id == marta.id)).all()
    assert len(pagos) == pagos_antes  # no se cobró nada


def test_avisa_sin_casillero_ocupado_mantenimiento_e_inexistente(
        qapp, servicios, recepcion, admin, catalogo):
    marta = nuevo_cliente(servicios, admin, 2, "F")
    otra = nuevo_cliente(servicios, admin, 3, "F")
    sin_casillero = nuevo_cliente(servicios, admin, 4, "F")
    asignar(servicios, admin, "1", marta)
    asignar(servicios, admin, "2", otra)
    d = DialogoCambiarPorCodigo(servicios, recepcion)
    d.guardar()
    assert "código del cliente" in d.error.text()
    d.campo_codigo.setText(sin_casillero.codigo)
    d._enter_en_codigo()
    assert "No tiene casillero" in d.dato_cliente.text()
    d.campo_numero.setText("3")
    d.guardar()
    assert d.resultado is None and "no tiene casillero" in d.error.text()
    d.campo_codigo.setText(marta.codigo)
    d._enter_en_codigo()
    for numero, aviso in (("2", "ocupado"), ("6", "mantenimiento"), ("77", "No existe")):
        d.campo_numero.setText(numero)
        assert aviso in d.dato_casillero.text()
    d.campo_codigo.setText("123456789")
    assert d.buscar_cliente() is None and "No se encontró" in d.error.text()


def test_casillero_ocupado_seleccionado_trae_su_cliente(
        qapp, servicios, recepcion, admin, catalogo):
    carlos = nuevo_cliente(servicios, admin, 5, "M")
    asignar(servicios, admin, "4", carlos)
    p = PantallaCasilleros(servicios, recepcion).casilleros
    p.actualizar()
    p.seleccionar("004")
    vistos = []
    p.ejecutar = lambda d: vistos.append((d.cliente.id if d.cliente else None,
                                          d.campo_numero.text())) and False
    p.cambiar_por_codigo()
    p.seleccionar("005")
    p.cambiar_por_codigo()
    assert vistos == [(carlos.id, ""), (None, "005")]

