"""Plan Mensual por defecto (decisión del gimnasio, 02/12/2026; desde el 03/12 para todos
los clientes, aunque su último plan fuera otro): otro plan solo se elige a mano. La migración 0012
pasa a Mensual las vigencias que quedaron con «Año» por el orden alfabético."""

from __future__ import annotations

import json
import os
from datetime import date

import pytest
from alembic import command
from sqlalchemy import select, text

from gimnasio.db.engine import crear_fabrica_sesiones
from gimnasio.db.migraciones import configuracion_alembic
from gimnasio.modelos import Auditoria, Membresia, Plan
from gimnasio.servicios.clientes import DatosCliente
from gimnasio.servicios.pagos import DatosPago
from gimnasio.servicios.planes import PLAN_PROGRAMA_ANTERIOR

HOY = date(2026, 11, 26)


@pytest.fixture
def planes(servicios, admin):
    servicios.planes.crear_planes_ejemplo()
    return {p.nombre: p.id for p in servicios.planes.listar(admin)}


def _cliente(servicios, admin, documento="1020304050"):
    return servicios.clientes.registrar(admin, DatosCliente(
        tipo_documento="CC", documento=documento, nombres="Laura", apellidos="Ríos",
        sexo="F", telefonos=["3001234567"],
    )).id


def _membresia(fabrica, cliente_id, plan_id, *, precio=0, nota=None):
    with fabrica() as s:
        m = Membresia(cliente_id=cliente_id, plan_id=plan_id, fecha_inicio=HOY,
                      fecha_fin=date(2027, 1, 31), precio_pactado=precio, estado="activa",
                      motivo_descuento=nota)
        s.add(m)
        s.commit()
        return m.id


def test_cliente_nuevo_propone_mensual(servicios, admin, planes):
    propuesta = servicios.pagos.proponer_membresia(admin, _cliente(servicios, admin))
    assert propuesta.plan_id == planes["Mensual"]


def test_siempre_propone_mensual_aunque_el_ultimo_plan_fuera_otro(servicios, admin, planes,
                                                                  reloj):
    """03/12/2026: Mensual sugerido para todos (al día, vencidos e inactivos), aunque
    hayan pagado otro plan antes. Otro plan solo se elige a mano."""
    al_dia, vencido, inactivo = (_cliente(servicios, admin, d) for d in ("11111", "22222", "33333"))
    for c in (vencido, inactivo):
        servicios.pagos.registrar_membresia(admin, c, planes["Año"], pago=DatosPago(1))
    servicios.clientes.inactivar(admin, inactivo, "Retiro voluntario")
    reloj.avanzar(days=400)  # el plan Año ya venció
    servicios.pagos.registrar_membresia(admin, al_dia, planes["Trimestre"], pago=DatosPago(1))
    for c in (al_dia, vencido, inactivo):
        assert servicios.pagos.proponer_membresia(admin, c).plan_id == planes["Mensual"]
    # Elegido a mano se respeta.
    elegido = servicios.pagos.proponer_membresia(admin, vencido, planes["Trimestre"])
    assert elegido.plan_id == planes["Trimestre"]


def test_importado_del_programa_anterior_propone_mensual(servicios, admin, planes, motor):
    fabrica = crear_fabrica_sesiones(motor)
    with fabrica() as s:
        viejo = Plan(nombre=PLAN_PROGRAMA_ANTERIOR, duracion_dias=30, precio=0, activo=False)
        s.add(viejo)
        s.commit()
        viejo_id = viejo.id
    c = _cliente(servicios, admin)
    _membresia(fabrica, c, viejo_id)
    assert servicios.pagos.proponer_membresia(admin, c).plan_id == planes["Mensual"]


def test_sin_plan_mensual_usa_uno_de_30_dias(servicios, admin):
    plan = servicios.planes.crear(admin, "Mes completo", 30, 50_000)
    servicios.planes.crear(admin, "Año", 365, 500_000)
    assert servicios.pagos.proponer_membresia(admin, _cliente(servicios, admin)).plan_id == plan.id
    assert servicios.clientes.plan_predeterminado(admin) == plan.id


def test_cambiar_vigencia_sin_membresia_escoge_mensual(servicios, admin, planes):
    if not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication

    from gimnasio.ui.cliente_ficha import DialogoVigencia

    _ = QApplication.instance() or QApplication([])
    c = _cliente(servicios, admin)
    d = DialogoVigencia(servicios, admin, servicios.clientes.obtener_ficha(admin, c))
    assert d.campo_plan.currentData() == planes["Mensual"]
    # Se puede cambiar a mano.
    d.campo_plan.setCurrentIndex(d.campo_plan.findData(planes["Año"]))
    d.campo_fecha.setText("31/12/2026")
    d.campo_motivo.setText("Cliente antiguo")
    d.guardar()
    ficha = servicios.clientes.obtener_ficha(admin, c)
    assert ficha.membresias[0].plan == "Año"


# --- migración 0012 -------------------------------------------------------------------

def _volver_a_0011(motor):
    with motor.begin() as c:
        c.execute(text("ALTER TABLE membresias DROP COLUMN pagado_borrado"))  # de la 0013
        c.execute(text("UPDATE alembic_version SET version_num = '0011'"))


def test_migracion_pasa_a_mensual_solo_las_vigencias_por_defecto(
        servicios, admin, planes, motor, url_bd):
    fabrica = crear_fabrica_sesiones(motor)
    nota = "Vigencia asignada por el administrador: cliente antiguo"
    c1, c2, c3 = (_cliente(servicios, admin, d) for d in ("11111", "22222", "33333"))
    por_defecto = _membresia(fabrica, c1, planes["Año"], nota=nota)
    otro_plan = _membresia(fabrica, c2, planes["Trimestre"], nota=nota)
    pagada = servicios.pagos.registrar_membresia(
        admin, c3, planes["Año"], pago=DatosPago(1)).id
    _volver_a_0011(motor)

    command.upgrade(configuracion_alembic(url_bd), "head")

    with fabrica() as s:
        plan_de = {m.id: m.plan_id for m in s.scalars(select(Membresia))}
        assert plan_de[por_defecto] == planes["Mensual"]
        assert plan_de[otro_plan] == planes["Trimestre"]
        assert plan_de[pagada] == planes["Año"]
        fin = s.get(Membresia, por_defecto).fecha_fin
        registro = s.scalars(select(Auditoria).where(
            Auditoria.accion == "plan_por_defecto_corregido")).one()
    assert fin == date(2027, 1, 31)  # las fechas no cambian
    detalle = json.loads(registro.detalle_json)
    assert detalle["membresias"] == 1 and len(detalle["clientes"]) == 1


def test_migracion_sin_casos_no_registra_nada(servicios, admin, planes, motor, url_bd):
    _volver_a_0011(motor)
    command.upgrade(configuracion_alembic(url_bd), "head")
    with crear_fabrica_sesiones(motor)() as s:
        assert s.scalar(select(Auditoria).where(
            Auditoria.accion == "plan_por_defecto_corregido")) is None
