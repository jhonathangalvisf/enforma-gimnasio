"""Consultas de pagos por cliente y fecha, y depuración (borrado) de pagos antiguos."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from alembic import command
from openpyxl import load_workbook
from sqlalchemy import func, select, text

from gimnasio.db.engine import crear_fabrica_sesiones
from gimnasio.db.migraciones import configuracion_alembic
from gimnasio.modelos import Auditoria, Membresia, Pago
from gimnasio.servicios.clientes import DatosCliente, Vigencia
from gimnasio.servicios.errores import ErrorPermiso, ErrorValidacion
from gimnasio.servicios.pagos import DatosPago, FiltrosPagos, calcular_fecha_fin
from gimnasio.servicios.reportes import ParametrosReportes

HOY = date(2026, 11, 26)
CLAVE_COPIAS = "copias-Enforma-2026"
CLAVE_SEGURIDAD = "SoloJhonathan99"


@pytest.fixture
def fabrica(motor):
    return crear_fabrica_sesiones(motor)


@pytest.fixture
def mensual(servicios, admin):
    return servicios.planes.crear(admin, "Mensual", 30, 100_000)


def nuevo(servicios, admin, documento, nombres):
    return servicios.clientes.registrar(admin, DatosCliente(
        tipo_documento="CC", documento=documento, nombres=nombres, apellidos="Prueba",
        sexo="F")).id


@pytest.fixture
def historial(servicios, admin, recepcion, mensual, reloj):
    """Dos clientes que pagan cada mes desde hace 90 días (reloj vuelve a hoy)."""
    a = nuevo(servicios, admin, "11111111", "Ana")
    b = nuevo(servicios, admin, "22222222", "Beto")
    inicio = reloj.ahora
    reloj.avanzar(days=-90)
    for _ in range(3):
        servicios.pagos.registrar_membresia(recepcion, a, mensual.id, fecha_inicio=servicios.pagos.hoy(),
                                            pago=DatosPago(100_000))
        servicios.pagos.registrar_membresia(recepcion, b, mensual.id, fecha_inicio=servicios.pagos.hoy(),
                                            pago=DatosPago(100_000, "tarjeta", "T1"))
        hoy = servicios.pagos.hoy()  # el mes siguiente empieza el día después del vencimiento
        reloj.avanzar(days=(calcular_fecha_fin(hoy, 30) - hoy).days + 1)
    reloj.ahora = inicio
    return a, b


# --- consultas -----------------------------------------------------------------------

def test_consulta_por_cliente_y_por_fecha(servicios, admin, recepcion, historial):
    a, b = historial
    todo = servicios.pagos.consultar_pagos(admin, FiltrosPagos())
    assert todo.cantidad == 6 and todo.total == 600_000
    assert todo.filas[0].fecha_hora >= todo.filas[-1].fecha_hora  # más reciente primero
    de_a = servicios.pagos.consultar_pagos(recepcion, FiltrosPagos(cliente_id=a))
    assert de_a.cantidad == 3 and {f.cliente_codigo for f in de_a.filas} == {"000001"}
    assert "Mensual:" in de_a.filas[0].detalle
    ultimo_mes = servicios.pagos.consultar_pagos(
        admin, FiltrosPagos(desde=HOY - timedelta(days=31), hasta=HOY))
    assert ultimo_mes.cantidad == 2
    tarjeta = servicios.pagos.consultar_pagos(admin, FiltrosPagos(metodo="tarjeta"))
    assert tarjeta.cantidad == 3


def test_recepcion_solo_consulta_un_cliente(servicios, recepcion, historial):
    with pytest.raises(ErrorPermiso):
        servicios.pagos.consultar_pagos(recepcion, FiltrosPagos(desde=HOY, hasta=HOY))


def test_consulta_valida_fechas(servicios, admin):
    with pytest.raises(ErrorValidacion):
        servicios.pagos.consultar_pagos(admin, FiltrosPagos(desde=HOY, hasta=HOY - timedelta(days=1)))


def test_consulta_muestra_anulados_sin_sumarlos(servicios, admin, historial):
    primero = servicios.pagos.consultar_pagos(admin, FiltrosPagos()).filas[0]
    servicios.pagos.anular_pago(admin, primero.pago_id, "Error")
    c = servicios.pagos.consultar_pagos(admin, FiltrosPagos())
    assert c.cantidad == 5 and c.total == 500_000 and c.anulados_cantidad == 1
    assert len(c.filas) == 6
    assert len(servicios.pagos.consultar_pagos(admin, FiltrosPagos(incluir_anulados=False)).filas) == 5


def test_consulta_limite(servicios, admin, historial):
    c = servicios.pagos.consultar_pagos(admin, FiltrosPagos(), limite=4)
    assert len(c.filas) == 4 and c.truncada and c.cantidad == 6


def test_exportar_consulta(servicios, admin, recepcion, historial, tmp_path, fabrica):
    a, _ = historial
    ruta = servicios.pagos.exportar_consulta(recepcion, FiltrosPagos(cliente_id=a),
                                             tmp_path / "pagos.xlsx", "xlsx")
    hoja = load_workbook(ruta).active
    textos = [c for fila in hoja.iter_rows(values_only=True) for c in fila if c]
    assert "Consulta de pagos" in textos and 300_000 in textos
    pdf = servicios.pagos.exportar_consulta(admin, FiltrosPagos(), tmp_path / "p.pdf", "pdf")
    assert pdf.read_bytes().startswith(b"%PDF")
    with fabrica() as s:
        assert s.scalar(select(func.count(Auditoria.id)).where(
            Auditoria.accion == "pagos_exportados")) == 2


# --- clave de seguridad ------------------------------------------------------------------

def test_clave_de_seguridad(servicios, admin, recepcion, fabrica):
    d = servicios.depuracion
    assert not d.tiene_clave(admin)
    with pytest.raises(ErrorPermiso):
        d.tiene_clave(recepcion)
    with pytest.raises(ErrorPermiso, match="contraseña del administrador"):
        d.configurar_clave(admin, "mala", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    with pytest.raises(ErrorValidacion, match="distinta"):
        d.configurar_clave(admin, "ClaveSegura1", "ClaveSegura1", "ClaveSegura1")
    with pytest.raises(ErrorValidacion, match="coinciden"):
        d.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, "otra")
    d.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    assert d.tiene_clave(admin)
    d.comprobar_clave(admin, CLAVE_SEGURIDAD)
    with pytest.raises(ErrorPermiso):
        d.comprobar_clave(admin, "ClaveSegura1")  # la contraseña de login no sirve
    # Para cambiarla hace falta la clave de seguridad actual, no la contraseña.
    with pytest.raises(ErrorPermiso):
        d.configurar_clave(admin, "ClaveSegura1", "NuevaClave123", "NuevaClave123")
    d.configurar_clave(admin, CLAVE_SEGURIDAD, "NuevaClave123", "NuevaClave123")
    with fabrica() as s:
        detalle = [a.detalle_json or "" for a in s.scalars(select(Auditoria))]
    assert not any(CLAVE_SEGURIDAD in x or "NuevaClave123" in x for x in detalle)


def test_bloqueo_por_intentos(servicios, admin, reloj):
    d = servicios.depuracion
    d.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    for _ in range(5):
        with pytest.raises(ErrorPermiso):
            d.comprobar_clave(admin, "mala")
    with pytest.raises(ErrorPermiso, match="Demasiados intentos"):
        d.comprobar_clave(admin, CLAVE_SEGURIDAD)
    reloj.avanzar(minutes=16)
    d.comprobar_clave(admin, CLAVE_SEGURIDAD)


# --- depuración --------------------------------------------------------------------------

@pytest.fixture
def listo(servicios, admin, historial):
    servicios.backups.configurar_clave(admin, CLAVE_COPIAS, CLAVE_COPIAS)
    servicios.depuracion.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    return historial


def test_depurar_borra_hasta_la_fecha_elegida(servicios, admin, listo, fabrica, tmp_path):
    a, b = listo
    corte = HOY - timedelta(days=45)  # cubre los dos primeros pagos de cada uno
    vista = servicios.depuracion.vista_previa(admin, CLAVE_SEGURIDAD, corte)
    assert (vista.pagos, vista.membresias, vista.monto_validos) == (4, 2, 400_000)
    antes = servicios.clientes.obtener_ficha(admin, a)

    r = servicios.depuracion.depurar(admin, CLAVE_SEGURIDAD, corte, "Aligerar historial")
    assert r.excel.exists() and r.excel.parent == tmp_path / "depuraciones"
    assert r.copia_seguridad  # se hizo la copia cifrada antes
    hoja = load_workbook(r.excel).active
    assert sum(1 for fila in hoja.iter_rows(values_only=True) if fila[1] and str(fila[1]).startswith("R-")) == 4

    with fabrica() as s:
        assert s.scalar(select(func.count(Pago.id))) == 2
        assert s.scalar(select(func.count(Membresia.id))) == 4
        detalle = json.loads(s.scalar(select(Auditoria.detalle_json).where(
            Auditoria.accion == "pagos_depurados")))
    assert detalle["pagos_borrados"] == 4 and detalle["corte"] == "12/10/2026"
    # La vigencia y el saldo del cliente no cambian.
    despues = servicios.clientes.obtener_ficha(admin, a)
    assert (despues.vigencia, despues.fecha_fin, despues.saldo_pendiente) == (
        antes.vigencia, antes.fecha_fin, antes.saldo_pendiente)
    # La secuencia de recibos sigue sin repetir números.
    nuevo_pago = servicios.pagos.registrar_pago(admin, a, DatosPago(1000), concepto="otro")
    assert nuevo_pago.consecutivo == 7


def test_borra_los_pagos_vigentes_y_conserva_la_vigencia(
        servicios, admin, listo, fabrica, reloj):
    # Un corte de ayer borra todos los pagos, pero cada cliente conserva su vencimiento.
    antes = {cid: servicios.clientes.obtener_ficha(admin, cid) for cid in listo}
    ayer = HOY - timedelta(days=1)
    vista = servicios.depuracion.vista_previa(admin, CLAVE_SEGURIDAD, ayer)
    assert (vista.pagos, vista.membresias, vista.membresias_conservadas) == (6, 4, 2)
    servicios.depuracion.depurar(admin, CLAVE_SEGURIDAD, ayer, "Limpieza")
    for cid in listo:
        ficha = servicios.clientes.obtener_ficha(admin, cid)
        assert ficha.pagos == [] and len(ficha.membresias) == 1
        assert (ficha.vigencia, ficha.fecha_fin) == (antes[cid].vigencia, antes[cid].fecha_fin)
        assert ficha.saldo_pendiente == 0 and ficha.membresias[0].saldo == 0
    # Tampoco salen como morosos.
    morosos = servicios.reportes.generar(admin, "clientes_morosos", ParametrosReportes())
    assert morosos.filas == []
    # Repetirlo no encuentra nada más.
    assert servicios.depuracion.vista_previa(admin, CLAVE_SEGURIDAD, ayer).pagos == 0


def test_borrar_un_abono_antiguo_no_cambia_el_saldo(servicios, admin, listo, fabrica):
    # Membresía con un pago viejo y saldo real: después de borrar sigue debiendo lo mismo.
    a, _ = listo
    with fabrica() as s:
        ultima = s.scalar(select(Membresia).where(Membresia.cliente_id == a)
                          .order_by(Membresia.fecha_fin.desc()))
        ultima.precio_pactado = 150_000
        ultima_id = ultima.id
        s.commit()
    servicios.depuracion.depurar(admin, CLAVE_SEGURIDAD, HOY - timedelta(days=1), "Limpieza")
    ficha = servicios.clientes.obtener_ficha(admin, a)
    assert ficha.saldo_pendiente == 50_000
    pago = servicios.pagos.registrar_pago(admin, a, DatosPago(50_000), membresia_id=ultima_id)
    assert servicios.clientes.obtener_ficha(admin, a).saldo_pendiente == 0
    # Anular ese pago no quita la vigencia: la membresía tenía otro pago válido.
    assert not servicios.pagos.anular_pago(admin, pago.id, "Error").membresia_anulada
    assert servicios.clientes.obtener_ficha(admin, a).fecha_fin == ficha.fecha_fin


def test_migracion_0013_con_pagos_existentes(historial, motor, url_bd):
    # Actualiza una base en uso (con pagos que apuntan a membresías) sin perder nada.
    motor.dispose()
    cfg = configuracion_alembic(url_bd)
    command.downgrade(cfg, "0012")
    command.upgrade(cfg, "head")
    with motor.connect() as c:
        assert c.execute(text(
            "SELECT count(*), sum(pagado_borrado) FROM membresias")).one() == (6, 0)
        assert c.execute(text("SELECT count(*) FROM pagos")).scalar_one() == 6
        assert c.execute(text("PRAGMA foreign_key_check")).all() == []


def test_depurar_exige_admin_clave_y_fecha_pasada(servicios, admin, recepcion, listo):
    d = servicios.depuracion
    with pytest.raises(ErrorPermiso):
        d.depurar(recepcion, CLAVE_SEGURIDAD, HOY - timedelta(days=60), "x" * 5)
    with pytest.raises(ErrorPermiso):
        d.depurar(admin, "ClaveSegura1", HOY - timedelta(days=60), "Motivo")
    with pytest.raises(ErrorValidacion, match="anterior a hoy"):
        d.depurar(admin, CLAVE_SEGURIDAD, HOY, "Motivo")
    with pytest.raises(ErrorValidacion, match="motivo"):
        d.depurar(admin, CLAVE_SEGURIDAD, HOY - timedelta(days=60), "")
    with pytest.raises(ErrorValidacion, match="No hay pagos"):
        d.depurar(admin, CLAVE_SEGURIDAD, HOY - timedelta(days=200), "Motivo")


def test_si_falla_la_copia_no_se_borra_nada(servicios, admin, historial, fabrica):
    # Sin contraseña de copias de seguridad la copia falla.
    servicios.depuracion.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    with pytest.raises(Exception, match="contraseña de las copias|copia de seguridad"):
        servicios.depuracion.depurar(admin, CLAVE_SEGURIDAD, HOY - timedelta(days=45), "Motivo")
    with fabrica() as s:
        assert s.scalar(select(func.count(Pago.id))) == 6


# --- borrar pagos de un solo cliente -----------------------------------------------------

def _codigo(servicios, admin, cliente_id):
    return servicios.clientes.obtener_ficha(admin, cliente_id).codigo


def test_lista_los_pagos_del_cliente_por_codigo(servicios, admin, listo):
    a, b = listo
    servicios.pagos.registrar_pago(admin, a, DatosPago(5_000), concepto="otro")  # hoy
    codigo = _codigo(servicios, admin, a)
    lista = servicios.depuracion.pagos_cliente(admin, CLAVE_SEGURIDAD, codigo.lstrip("0"))
    assert lista.cliente_id == a and lista.nombre == "Ana Prueba"
    assert len(lista.pagos) == 4  # 3 mensualidades + el de hoy, del más reciente al más antiguo
    assert [p.borrable for p in lista.pagos] == [False, True, True, True]
    assert lista.pagos[1].detalle.startswith("Mensual:")
    with pytest.raises(ErrorValidacion, match="No se encontró"):
        servicios.depuracion.pagos_cliente(admin, CLAVE_SEGURIDAD, "999999")
    with pytest.raises(ErrorPermiso):
        servicios.depuracion.pagos_cliente(admin, "ClaveSegura1", codigo)


def test_borrar_pago_de_la_ultima_mensualidad_devuelve_el_vencimiento(
        servicios, admin, listo, fabrica, tmp_path):
    a, b = listo
    d = servicios.depuracion
    lista = d.pagos_cliente(admin, CLAVE_SEGURIDAD, _codigo(servicios, admin, a))
    ultima, anterior = lista.pagos[0], lista.pagos[1]
    ficha_b = servicios.clientes.obtener_ficha(admin, b)

    vista = d.vista_previa_cliente(admin, CLAVE_SEGURIDAD, a, [ultima.id])
    assert (vista.pagos, vista.membresias, vista.monto_validos) == (1, 1, 100_000)
    assert vista.vence_despues < vista.vence_antes

    r = d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [ultima.id], "Pago repetido")
    assert r.excel.exists() and r.excel.parent == tmp_path / "depuraciones"
    assert r.excel.name.startswith(f"pagos_borrados_cliente_{lista.codigo}_")
    assert r.copia_seguridad
    ficha = servicios.clientes.obtener_ficha(admin, a)
    assert len(ficha.pagos) == 2 and len(ficha.membresias) == 2
    assert ficha.fecha_fin == vista.vence_despues and ficha.saldo_pendiente == 0
    # El otro cliente no cambia.
    despues_b = servicios.clientes.obtener_ficha(admin, b)
    assert (len(despues_b.pagos), despues_b.fecha_fin) == (3, ficha_b.fecha_fin)
    with fabrica() as s:
        fila = s.execute(select(Auditoria.entidad_id, Auditoria.detalle_json).where(
            Auditoria.accion == "pagos_cliente_borrados")).one()
    detalle = json.loads(fila.detalle_json)
    assert fila.entidad_id == a and detalle["pagos_borrados"] == 1
    assert detalle["motivo"] == "Pago repetido" and detalle["cliente"] == lista.codigo
    # La numeración de recibos no se reutiliza.
    assert servicios.pagos.registrar_pago(admin, a, DatosPago(1000), concepto="otro"
                                          ).consecutivo == 7
    assert anterior.id in {p.id for p in d.pagos_cliente(
        admin, CLAVE_SEGURIDAD, lista.codigo).pagos}


def test_borrar_todos_los_pagos_deja_sin_membresia(servicios, admin, listo):
    a, _ = listo
    d = servicios.depuracion
    ids = [p.id for p in d.pagos_cliente(admin, CLAVE_SEGURIDAD,
                                         _codigo(servicios, admin, a)).pagos]
    d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, ids, "Cliente de prueba")
    ficha = servicios.clientes.obtener_ficha(admin, a)
    assert ficha.vigencia == Vigencia.SIN_MEMBRESIA and not ficha.pagos


def test_borrar_un_pago_arrastra_los_demas_de_su_membresia(servicios, admin, listo, fabrica):
    a, _ = listo
    d = servicios.depuracion
    pagos = d.pagos_cliente(admin, CLAVE_SEGURIDAD, _codigo(servicios, admin, a)).pagos
    # Un segundo pago (de antes, cuando había abonos) en la misma membresía que el primero.
    with fabrica.begin() as s:
        original = s.get(Pago, pagos[-1].id)
        s.add(Pago(cliente_id=a, membresia_id=original.membresia_id, monto=1,
                   metodo="efectivo", concepto="membresia", usuario_id=admin.id,
                   fecha_hora=original.fecha_hora, consecutivo=99))
    vista = d.vista_previa_cliente(admin, CLAVE_SEGURIDAD, a, [pagos[-1].id])
    assert (vista.pagos, vista.agregados, vista.membresias) == (2, 1, 1)


def test_borrar_pagos_cliente_protecciones(servicios, admin, recepcion, listo, fabrica):
    a, b = listo
    d = servicios.depuracion
    hoy = servicios.pagos.registrar_pago(admin, a, DatosPago(5_000), concepto="otro")
    pago_b = d.pagos_cliente(admin, CLAVE_SEGURIDAD, _codigo(servicios, admin, b)).pagos[0]
    with pytest.raises(ErrorValidacion, match="de hoy"):
        d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [hoy.id], "Motivo")
    with pytest.raises(ErrorValidacion, match="no son de este cliente"):
        d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [pago_b.id], "Motivo")
    with pytest.raises(ErrorValidacion, match="Marque"):
        d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [], "Motivo")
    with pytest.raises(ErrorValidacion, match="motivo"):
        d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [pago_b.id], "")
    with pytest.raises(ErrorPermiso):
        d.borrar_pagos_cliente(recepcion, CLAVE_SEGURIDAD, b, [pago_b.id], "Motivo")
    with pytest.raises(ErrorPermiso):
        d.borrar_pagos_cliente(admin, "otra-clave-x", b, [pago_b.id], "Motivo")
    with fabrica() as s:
        assert s.scalar(select(func.count(Pago.id))) == 7


def test_borrar_pagos_cliente_si_falla_la_copia_no_borra(servicios, admin, historial, fabrica):
    a, _ = historial
    d = servicios.depuracion
    d.configurar_clave(admin, "ClaveSegura1", CLAVE_SEGURIDAD, CLAVE_SEGURIDAD)
    pago = d.pagos_cliente(admin, CLAVE_SEGURIDAD, _codigo(servicios, admin, a)).pagos[0]
    with pytest.raises(Exception, match="copias de seguridad|copia de seguridad"):
        d.borrar_pagos_cliente(admin, CLAVE_SEGURIDAD, a, [pago.id], "Motivo")
    with fabrica() as s:
        assert s.scalar(select(func.count(Pago.id))) == 6
