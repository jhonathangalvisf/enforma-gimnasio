"""Rol Colaborador: solo registra asistencias y consulta clientes (22/12/2026)."""

from __future__ import annotations

import os

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from gimnasio.db.migraciones import configuracion_alembic
from gimnasio.servicios.asistencia import REGISTRADO, FiltrosAsistencia
from gimnasio.servicios.autorizaciones import PARA_PAGO
from gimnasio.servicios.casilleros import FiltrosCasilleros
from gimnasio.servicios.clientes import DatosCliente
from gimnasio.servicios.errores import ErrorPermiso
from gimnasio.servicios.invitados import DatosInvitado
from gimnasio.servicios.pagos import DatosPago
from gimnasio.servicios.permisos import PERMISOS_POR_ROL, ROL_COLABORADOR, Permiso
from tests.conftest import CLAVE_PRUEBA

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def plan(servicios, admin):
    return servicios.planes.crear(admin, "Mensual", 30, 120_000)


@pytest.fixture
def cliente(servicios, admin, plan):
    c = servicios.clientes.registrar(admin, DatosCliente(
        tipo_documento="CC", documento="50607080", nombres="Carlos", apellidos="Pérez",
        sexo="M", telefonos=["3100000001"]))
    servicios.pagos.registrar_membresia(admin, c.id, plan.id, pago=DatosPago(120_000, "efectivo"))
    return c


def test_permisos_del_rol():
    assert PERMISOS_POR_ROL[ROL_COLABORADOR] == {
        Permiso.REGISTRAR_ASISTENCIA, Permiso.VER_CLIENTES, Permiso.AYUDA,
        Permiso.VER_CASILLEROS, Permiso.REGISTRAR_INVITADOS}


def test_registra_asistencia_y_consulta(servicios, colaborador, cliente):
    r = servicios.asistencia.registrar_ingreso(colaborador, cliente.codigo)
    assert r.estado == REGISTRADO
    assert [f.id for f in servicios.clientes.buscar_rapido(colaborador, "carlos")] == [cliente.id]
    pagina = servicios.asistencia.consultar(
        colaborador, FiltrosAsistencia(cliente_id=cliente.id))
    assert pagina.total == 1
    with pytest.raises(ErrorPermiso):
        servicios.asistencia.eliminar(colaborador, r.asistencia_id, "Prueba")


def test_la_ficha_no_trae_dinero(servicios, colaborador, recepcion, cliente):
    ficha = servicios.clientes.obtener_ficha(colaborador, cliente.id)
    assert ficha.pagos == [] and ficha.saldo_pendiente == 0
    assert [(m.plan, m.precio_pactado, m.pagado) for m in ficha.membresias] == [("Mensual", 0, 0)]
    normal = servicios.clientes.obtener_ficha(recepcion, cliente.id)
    assert ficha.fecha_fin == normal.fecha_fin and ficha.vigencia == normal.vigencia
    assert normal.pagos and normal.membresias[0].pagado == 120_000
    with pytest.raises(ErrorPermiso):
        servicios.pagos.saldo_cliente(colaborador, cliente.id)


@pytest.mark.clave_admin_real
def test_ni_con_la_clave_del_admin_puede_cobrar(servicios, admin, colaborador, cliente, plan):
    permiso = servicios.autorizaciones.autorizar(colaborador, "admin", CLAVE_PRUEBA, PARA_PAGO)
    with pytest.raises(ErrorPermiso, match="No tiene permiso"):
        servicios.pagos.registrar_membresia(
            colaborador, cliente.id, plan.id, pago=DatosPago(120_000, "efectivo"),
            autorizacion=permiso)
    assert len(servicios.clientes.obtener_ficha(admin, cliente.id).pagos) == 1


def test_no_puede_lo_demas(servicios, admin, colaborador, cliente):
    s = servicios
    datos = s.clientes.obtener_ficha(admin, cliente.id).a_datos()
    [pago] = s.clientes.obtener_ficha(admin, cliente.id).pagos
    s.clientes.inactivar(admin, cliente.id, "Prueba")
    for accion in (
        lambda: s.clientes.activar(colaborador, cliente.id),
        lambda: s.clientes.registrar(colaborador, datos),
        lambda: s.clientes.modificar(colaborador, cliente.id, datos),
        lambda: s.pagos.cierre_caja(colaborador),
        lambda: s.pagos.datos_recibo(colaborador, pago.id),
        lambda: s.pagos.anular_pago(colaborador, pago.id, "Prueba"),
        lambda: s.alertas.crear(colaborador, cliente.id, "Hola", "info"),
        lambda: s.reportes.disponibles(colaborador),
        lambda: s.casilleros.listado(colaborador, "estado"),
        lambda: s.casilleros.movimientos(colaborador, s.casilleros.hoy()),
        lambda: s.usuarios.listar(colaborador),
        lambda: s.configuracion.guardar(colaborador, {"dias_por_vencer": 3}),
    ):
        with pytest.raises(ErrorPermiso):
            accion()


def test_consulta_casilleros_sin_manejarlos(servicios, admin, colaborador, cliente):
    s = servicios.casilleros
    [libre, ocupado] = [s.crear(admin, n, "mixto") for n in ("901", "902")]
    s.asignar(admin, ocupado, cliente.id, pago=DatosPago(10_000, "efectivo"))
    [fila] = s.listar(colaborador, FiltrosCasilleros(texto="902"))
    assert fila.ocupado and fila.codigo == cliente.codigo
    assert not fila.telefono and s.por_numero(admin, "902").telefono == "3100000001"
    assert len(s.historial(colaborador, ocupado)) == 1
    for accion in (
        lambda: s.asignar(colaborador, libre, cliente.id),
        lambda: s.renovar(colaborador, fila.asignacion_id),
        lambda: s.cambiar(colaborador, fila.asignacion_id, libre),
        lambda: s.liberar(colaborador, fila.asignacion_id, "Prueba"),
    ):
        with pytest.raises(ErrorPermiso):
            accion()
    assert s.por_numero(admin, "902").ocupado


def test_registra_invitados_sin_corregirlos(servicios, colaborador, cliente):
    s = servicios.invitados
    datos = DatosInvitado("Iván Invitado", "778899", "")
    ficha, nuevo = s.registrar(colaborador, datos)
    r = s.registrar_visita(colaborador, ficha.id, cliente.id)
    assert nuevo and r.registrada and r.ficha.total_visitas == 1
    with pytest.raises(ErrorPermiso):
        s.modificar(colaborador, ficha.id, datos)
    with pytest.raises(ErrorPermiso):
        s.eliminar_visita(colaborador, r.ficha.visitas[0].id, "Prueba")


# --- migración 0014 -------------------------------------------------------------------

def test_migracion_0014_en_base_en_uso(servicios, admin, colaborador, cliente, motor, url_bd):
    motor.dispose()
    cfg = configuracion_alembic(url_bd)
    command.downgrade(cfg, "0013")
    with motor.begin() as c:
        # Sin el rol, el colaborador queda desactivado (no como Recepción activa).
        assert c.execute(text("SELECT rol, activo FROM usuarios WHERE usuario = 'coco'")
                         ).one() == ("recepcion", 0)
        with pytest.raises(IntegrityError):
            c.execute(text("UPDATE usuarios SET rol = 'colaborador' WHERE usuario = 'coco'"))
    motor.dispose()
    command.upgrade(cfg, "head")
    with motor.begin() as c:
        c.execute(text("UPDATE usuarios SET rol = 'colaborador' WHERE usuario = 'coco'"))
        assert c.execute(text("SELECT count(*) FROM pagos")).scalar_one() == 1
        assert c.execute(text("PRAGMA foreign_key_check")).all() == []
        assert c.execute(text("PRAGMA integrity_check")).scalar_one() == "ok"
        with pytest.raises(IntegrityError):
            c.execute(text("UPDATE usuarios SET rol = 'jefe' WHERE usuario = 'coco'"))


# --- pantallas --------------------------------------------------------------------------

@pytest.fixture
def ventana(servicios, colaborador, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    import gimnasio.ui.autorizacion as ui_autorizacion
    from gimnasio.ui.ventana_principal import VentanaPrincipal

    def no_pedir(*_args):
        raise AssertionError("Al colaborador no se le pide la clave")

    monkeypatch.setattr(ui_autorizacion, "PEDIR", no_pedir)
    v = VentanaPrincipal(servicios, colaborador)
    v.show()
    app.processEvents()
    yield v
    v.close()


def test_modulos_visibles(ventana):
    assert ventana.modulos_visibles() == [
        "recepcion", "clientes", "asistencia", "casilleros", "invitados", "ayuda"]
    pestanas = ventana.pantalla_asistencia.pestanas
    assert [pestanas.tabText(i) for i in range(pestanas.count())] == [
        "Registrar ingreso", "Historial del cliente"]
    assert ventana.pantalla_asistencia.registros.boton_eliminar.isHidden()


def test_pantallas_casilleros_e_invitados(ventana, servicios, admin, colaborador, cliente):
    from gimnasio.ui.invitados import DialogoFichaInvitado

    cid = servicios.casilleros.crear(admin, "902", "mixto")
    servicios.casilleros.asignar(admin, cid, cliente.id, pago=DatosPago(10_000, "efectivo"))
    ventana.ir_a("casilleros")
    pantalla = ventana.pantalla_casilleros
    p = pantalla.casilleros
    p.actualizar()
    assert pantalla.pestanas.count() == 1 and p.boton_historial.isVisible()
    for b in (p.boton_por_codigo, p.boton_cambiar_codigo, p.boton_asignar, p.boton_renovar,
              p.boton_cambiar, p.boton_liberar, p.boton_excel):
        assert b.isHidden()
    abiertas = []
    pantalla.abrir_ficha.disconnect()
    pantalla.abrir_ficha.connect(abiertas.append)
    p.seleccionar("902")
    p.accion_principal()  # doble clic: ficha, no renovar
    assert abiertas == [cliente.id]
    ventana.ir_a("invitados")
    inv = ventana.pantalla_invitados.invitados
    inv.documento.setText("778899")
    inv.nombre.setText("Iván Invitado")
    r = inv.registrar()
    assert r.registrada
    d = DialogoFichaInvitado(servicios, colaborador, r.ficha.id)
    assert d.boton_editar.isHidden() and d.boton_eliminar.isHidden()


def test_recepcion_sin_renovar(ventana, cliente):
    p = ventana.pantalla_recepcion
    p.sonar = lambda: None
    p.campo.setText(cliente.codigo)
    p.procesar()
    assert p.tarjeta.color == "verde"
    assert p.tarjeta.boton_renovar.isHidden() and not p.tarjeta.boton_ficha.isHidden()
    p.renovar()  # F2
    assert "no puede renovar" in p.tarjeta.aviso.text()


def test_consultar_no_registra_ingreso(ventana, servicios, admin, cliente, monkeypatch):
    abiertas = []
    monkeypatch.setattr(ventana, "abrir_ficha", abiertas.append)
    ventana.ir_a("clientes")
    pantalla = ventana.pantallas.currentWidget()
    pantalla.abrir_ficha.disconnect()
    pantalla.abrir_ficha.connect(abiertas.append)
    pantalla.campo_busqueda.setText("carlos")
    assert pantalla.buscar() == 1
    pantalla.ver_ficha()
    ventana.busqueda.setText(cliente.codigo)
    ventana.buscar()  # Ctrl+K, tampoco pide clave
    assert abiertas == [cliente.id, cliente.id]
    assert servicios.asistencia.resumen_del_dia(admin).asistentes == 0
    ventana.ir_a("recepcion")
    assert pantalla.tabla.rowCount() == 0 and pantalla.campo_busqueda.text() == ""


def test_ficha_de_solo_lectura(ventana, servicios, colaborador, cliente):
    from gimnasio.ui.cliente_ficha import DialogoFicha

    d = DialogoFicha(servicios, colaborador, cliente.id)
    titulos = [d.pestanas.tabText(i) for i in range(d.pestanas.count())]
    assert not any(t.startswith("Pagos") for t in titulos)
    for b in (d.boton_modificar, d.boton_foto, d.boton_alerta, d.boton_resolver,
              d.boton_asignar_casillero, d.boton_liberar_casillero):
        assert b.isHidden()
    assert d.boton_renovar is None and d.boton_estado is None
    d.renovar()  # Ctrl+R no hace nada
    assert d.tabla_membresias.columnCount() == 4


def test_crear_usuario_colaborador_desde_configuracion(ventana, servicios, admin):
    from gimnasio.ui.configuracion import DialogoUsuario

    d = DialogoUsuario(servicios, admin)
    d.campo_rol.setCurrentIndex(d.campo_rol.findData("colaborador"))
    assert "Solo registra asistencias" in d.descripcion_rol.text()
    d.campo_nombre.setText("Pepe Entrena")
    d.campo_usuario.setText("pepe")
    d.campo_clave.setText(CLAVE_PRUEBA)
    d.campo_confirmar.setText(CLAVE_PRUEBA)
    d.guardar()
    assert servicios.sesion.iniciar_sesion("pepe", CLAVE_PRUEBA).rol == "colaborador"
