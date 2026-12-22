"""Renovar pide la clave de un administrador cada vez, antes de abrir la ventana
(decisión del dueño, 02/12/2026): en Recepción (F2), en la lista de Clientes y en la
ficha, también si quien trabaja es administrador. Excepción (18/12/2026): dentro del
módulo de Clientes, ya abierto con la clave, no se vuelve a pedir."""

from __future__ import annotations

from datetime import timedelta

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

import gimnasio.ui.autorizacion as ua  # noqa: E402
from gimnasio.servicios.autorizaciones import PARA_PAGO  # noqa: E402
from gimnasio.servicios.pagos import DatosPago  # noqa: E402
from gimnasio.ui.cliente_ficha import DialogoFicha  # noqa: E402
from gimnasio.ui.clientes import PantallaClientes  # noqa: E402
from gimnasio.ui.pagos import DialogoMembresia  # noqa: E402
from tests.conftest import CLAVE_PRUEBA  # noqa: E402
from tests.test_ui_recepcion import HOY, lector, nuevo_cliente, pantalla, qapp  # noqa: E402,F401

pytestmark = pytest.mark.clave_admin_real


@pytest.fixture
def plan(servicios, admin):
    return servicios.planes.crear(admin, "Mensual", 30, 120_000)


class Clave:
    """Simula la ventana de la clave: cuenta las veces y puede cancelar."""

    def __init__(self, aceptar: bool = True):
        self.aceptar = aceptar
        self.pedidas: list[str] = []

    def __call__(self, _padre, servicios, actual, para):
        self.pedidas.append(para)
        if not self.aceptar:
            return False, None
        return True, servicios.autorizaciones.autorizar(actual, "admin", CLAVE_PRUEBA, para)


@pytest.fixture
def abiertos(monkeypatch):
    """Registra las ventanas de renovar que se abren y las guarda sin mostrarlas."""
    vistos: list[DialogoMembresia] = []

    def ejecutar(dialogo):
        vistos.append(dialogo)
        dialogo.abrir = lambda _r: None
        dialogo.guardar()
        return dialogo.result()

    monkeypatch.setattr(DialogoMembresia, "exec", ejecutar)
    return vistos


def vencido(servicios, admin, plan, n=1):
    c = nuevo_cliente(servicios, admin, n)
    servicios.pagos.registrar_membresia(admin, c.id, plan.id, fecha_inicio=HOY - timedelta(40),
                                        pago=DatosPago(120_000, "efectivo"))
    return c


def test_recepcion_f2_pide_la_clave_antes_de_abrir(qapp, pantalla, servicios, admin, plan,
                                                    abiertos, monkeypatch):
    clave = Clave(aceptar=False)
    monkeypatch.setattr(ua, "PEDIR", clave)
    c = vencido(servicios, admin, plan)
    lector(qapp, pantalla, c.codigo)
    assert not pantalla.tarjeta.boton_renovar.isHidden()  # el botón sigue a la vista
    QTest.keyClick(pantalla.campo, Qt.Key.Key_F2)
    assert clave.pedidas == [PARA_PAGO] and abiertos == []  # canceló: no se abrió nada
    assert pantalla.tarjeta.color == "rojo"

    clave.aceptar = True
    pantalla.tarjeta.boton_renovar.click()
    # Una sola clave: la misma sirve para el cobro (no se pide otra vez al guardar).
    assert clave.pedidas == [PARA_PAGO, PARA_PAGO] and len(abiertos) == 1
    assert abiertos[0].resultado is not None and pantalla.tarjeta.color == "verde"
    assert pantalla.campo.hasFocus()


def test_admin_tambien_escribe_la_clave(qapp, servicios, admin, plan, abiertos, monkeypatch):
    from gimnasio.ui.recepcion import PantallaRecepcion
    from tests.test_ui_recepcion import Sonido

    clave = Clave(aceptar=False)
    monkeypatch.setattr(ua, "PEDIR", clave)
    p = PantallaRecepcion(servicios, admin)
    p.sonar = Sonido()
    p.show()
    qapp.processEvents()
    c = vencido(servicios, admin, plan)
    lector(qapp, p, c.codigo)
    QTest.keyClick(p.campo, Qt.Key.Key_F2)
    assert clave.pedidas == [PARA_PAGO] and abiertos == []


def test_clave_cancelada_no_queda_sirviendo(qapp, pantalla, servicios, recepcion, admin, plan,
                                            monkeypatch):
    """Si abre la ventana con clave y luego cancela, esa clave ya no sirve para cobrar."""
    clave = Clave()
    monkeypatch.setattr(ua, "PEDIR", clave)
    usadas = []

    def cancelar(dialogo):
        usadas.append(dialogo._autorizacion)
        return 0

    monkeypatch.setattr(DialogoMembresia, "exec", cancelar)
    c = vencido(servicios, admin, plan)
    lector(qapp, pantalla, c.codigo)
    QTest.keyClick(pantalla.campo, Qt.Key.Key_F2)
    assert len(usadas) == 1 and usadas[0] is not None
    from gimnasio.servicios.autorizaciones import ErrorAutorizacion

    with pytest.raises(ErrorAutorizacion):
        servicios.autorizaciones.verificar(recepcion, usadas[0], PARA_PAGO)


def test_activar_es_libre_y_cobrar_pide_la_clave(qapp, pantalla, servicios, admin, plan,
                                                 abiertos, monkeypatch):
    """Reactivar no pide clave (decisión del 02/12/2026); el cobro que sigue sí."""
    clave = Clave(aceptar=False)
    monkeypatch.setattr(ua, "PEDIR", clave)
    c = nuevo_cliente(servicios, admin)
    servicios.clientes.inactivar(admin, c.id, "Se retiró")
    lector(qapp, pantalla, c.codigo)
    pantalla.tarjeta.boton_activar.click()
    assert servicios.clientes.obtener_ficha(admin, c.id).activo  # activado sin clave
    assert clave.pedidas == [PARA_PAGO] and abiertos == []  # el cobro pidió la clave
    assert not pantalla.tarjeta.boton_renovar.isHidden()


def test_asistencia_renovar_pide_la_clave(qapp, servicios, recepcion, admin, plan, abiertos,
                                          monkeypatch):
    from gimnasio.ui.asistencia import PestanaIngreso
    from tests.test_ui_recepcion import Sonido

    clave = Clave(aceptar=False)
    monkeypatch.setattr(ua, "PEDIR", clave)
    p = PestanaIngreso(servicios, recepcion)
    p.sonar = Sonido()
    p.show()
    qapp.processEvents()
    c = vencido(servicios, admin, plan)
    lector(qapp, p, c.codigo)
    assert not p.tarjeta.boton_renovar.isHidden()
    QTest.keyClick(p.campo, Qt.Key.Key_F2)
    assert clave.pedidas == [PARA_PAGO] and abiertos == []
    clave.aceptar = True
    p.tarjeta.boton_renovar.click()
    assert len(abiertos) == 1 and abiertos[0].resultado is not None
    assert p.tarjeta.color == "verde"


def test_recepcion_reactiva_desde_la_ficha(qapp, servicios, recepcion, admin):
    c = nuevo_cliente(servicios, admin)
    servicios.clientes.inactivar(admin, c.id, "Se retiró")
    f = DialogoFicha(servicios, recepcion, c.id)
    assert f.boton_estado is not None and f.boton_estado.text() == "Activar cliente"
    f.cambiar_estado()
    assert servicios.clientes.obtener_ficha(admin, c.id).activo
    activo = DialogoFicha(servicios, recepcion, c.id)
    assert activo.boton_estado is None  # inactivar sigue siendo solo del administrador


def test_lista_de_clientes_tiene_renovar_con_clave(qapp, servicios, admin, plan, abiertos,
                                                   monkeypatch):
    clave = Clave()
    monkeypatch.setattr(ua, "PEDIR", clave)
    c = vencido(servicios, admin, plan)
    p = PantallaClientes(servicios, admin)
    p.show()
    assert p.desbloquear()  # el módulo pide su clave al entrar
    assert clave.pedidas == ["modulo_clientes"]
    assert p.boton_renovar.isVisibleTo(p)
    import gimnasio.ui.clientes as ui_clientes

    avisos = []
    monkeypatch.setattr(ui_clientes, "mostrar_error", lambda _p, e: avisos.append(str(e)))
    p.campo_busqueda.setText(c.codigo)
    p.actualizar()
    p.tabla.clearSelection()
    assert not p.renovar() and abiertos == []  # sin cliente seleccionado no hace nada
    assert "seleccione un cliente" in avisos[0] and clave.pedidas == ["modulo_clientes"]
    p.tabla.selectRow(0)
    # Dentro del módulo ya abierto con la clave no se vuelve a pedir (pedido del 18/12).
    assert p.renovar()
    assert clave.pedidas == ["modulo_clientes"] and len(abiertos) == 1
    assert abiertos[0]._cliente_id == c.id and abiertos[0].resultado is not None


def test_recepcion_en_clientes_renueva_sin_volver_a_pedir_la_clave(
        qapp, servicios, recepcion, admin, plan, abiertos, monkeypatch):
    clave = Clave()
    monkeypatch.setattr(ua, "PEDIR", clave)
    c = vencido(servicios, admin, plan)
    otro = vencido(servicios, admin, plan, 2)
    p = PantallaClientes(servicios, recepcion)
    assert p.desbloquear() and clave.pedidas == ["modulo_clientes"]
    p.campo_busqueda.setText(c.codigo)
    p.actualizar()
    p.tabla.selectRow(0)
    assert p.renovar() and abiertos[-1].resultado is not None
    # La ficha abierta desde Clientes tampoco la pide.
    f = DialogoFicha(servicios, recepcion, otro.id)
    f.abrir = lambda _r: None
    f.autorizacion_clientes = p.autorizacion
    f.renovar()
    assert abiertos[-1]._cliente_id == otro.id and abiertos[-1].resultado is not None
    assert clave.pedidas == ["modulo_clientes"]
    # Al salir del módulo la autorización se olvida: se vuelve a pedir.
    p.bloquear()
    f.renovar()
    assert clave.pedidas == ["modulo_clientes", PARA_PAGO]
    # Y la del módulo no sirve para otra cosa que renovar.
    with pytest.raises(Exception):
        servicios.autorizaciones.derivar(recepcion, abiertos[0]._autorizacion, PARA_PAGO)


def test_ficha_renovar_pide_la_clave(qapp, servicios, admin, plan, abiertos, monkeypatch):
    clave = Clave(aceptar=False)
    monkeypatch.setattr(ua, "PEDIR", clave)
    c = vencido(servicios, admin, plan)
    f = DialogoFicha(servicios, admin, c.id)
    f.abrir = lambda _r: None
    f.renovar()
    assert clave.pedidas == [PARA_PAGO] and abiertos == []
    clave.aceptar = True
    f.renovar()
    assert len(abiertos) == 1 and abiertos[0].resultado is not None
