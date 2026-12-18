"""Importación del programa anterior (Fase 10): lectura de .DBF, limpieza, modo prueba,
importación real con copia previa, una sola vez, permisos y casos raros.

Los .DBF se generan aquí con datos inventados (nunca datos reales de clientes)."""

from __future__ import annotations

import json
import struct
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import func, select

from gimnasio.db.engine import crear_fabrica_sesiones
from gimnasio.importacion.dbf import leer_dbf
from gimnasio.importacion.programa_anterior import leer_carpeta, separar_nombre
from gimnasio.modelos import (
    Asistencia, Auditoria, Casillero, CasilleroAsignacion, Cliente, Invitado, Membresia, Pago,
)
from gimnasio.servicios.clientes import DatosCliente, Vigencia
from gimnasio.servicios.errores import ErrorPermiso, ErrorValidacion
from gimnasio.servicios.importacion import NOMBRE_PLAN
from tests.conftest import nuevo_cliente

HOY = date(2026, 11, 26)
CLAVE_COPIAS = "copias-Enforma-2026"


# --- escritor mínimo de .DBF (solo para las pruebas) --------------------------------
def escribir_dbf(ruta: Path, campos: list[tuple[str, str, int]], filas: list[dict],
                 borrados: tuple[int, ...] = ()) -> Path:
    largo = 1 + sum(c[2] for c in campos)
    cabecera = 32 + 32 * len(campos) + 1
    datos = bytearray(struct.pack("<BBBBIHH", 3, 126, 11, 26, len(filas), cabecera, largo))
    datos += bytes(20)
    for nombre, tipo, ancho in campos:
        bloque = nombre.encode("ascii").ljust(11, b"\0") + tipo.encode("ascii") + bytes(4)
        bloque += bytes([ancho, 0]) + bytes(14)
        datos += bloque
    datos += b"\r"
    for i, fila in enumerate(filas):
        datos += b"*" if i in borrados else b" "
        for nombre, tipo, ancho in campos:
            valor = str(fila.get(nombre, ""))
            crudo = valor.encode("cp850")[:ancho]
            datos += crudo.rjust(ancho) if tipo == "N" else crudo.ljust(ancho)
    datos += b"\x1a"
    ruta.write_bytes(bytes(datos))
    return ruta


CAMPOS_CLIENTES = [
    ("IDCLIE", "N", 4), ("CLIENTE", "C", 32), ("CC", "C", 10), ("SA", "C", 3), ("SEX", "C", 1),
    ("ACT", "L", 1), ("FCHANAC", "D", 8), ("DIRRES", "C", 30), ("TELRES", "C", 15),
    ("ACUDIENTE", "C", 20), ("TELACU", "C", 15), ("FCHAINI", "D", 8), ("FCHAFIN", "D", 8),
    ("FUMA", "L", 1),
]


@pytest.fixture
def db3(tmp_path) -> Path:
    carpeta = tmp_path / "ENFORMA PROGRAMA" / "DB3"
    carpeta.mkdir(parents=True)
    escribir_dbf(carpeta / "ENCLIE.DBF", CAMPOS_CLIENTES, [
        dict(IDCLIE=1, CLIENTE="PEREZ GOMEZ*ANA MARIA", CC="1053000001", SEX="M", ACT="T",
             FCHANAC="19900515", DIRRES="CALLE 1 # 2-3", TELRES="312 555 0001",
             ACUDIENTE="LUIS PEREZ", TELACU="3125550002", FCHAINI="20261116",
             FCHAFIN="20261215", FUMA="T"),
        dict(IDCLIE=2, CLIENTE="LOPEZ*JUAN", CC="1053000001", SEX="H", ACT="F",
             FCHAINI="20200101", FCHAFIN="20200130"),
        dict(IDCLIE=3, CLIENTE="SINSEPARADOR CARLOS", CC="", SEX="H", ACT="T",
             FCHAINI="30240101", FCHAFIN="30240131"),
        dict(IDCLIE=245, CLIENTE="RUIZ*MARTA", CC="10'289.575", SEX="M", ACT="T",
             FCHANAC="18000101", FCHAINI="20261021", FCHAFIN="20261120"),
        dict(IDCLIE=3, CLIENTE="REPETIDO*CODIGO", CC="99999999", SEX="H", ACT="T"),
        dict(IDCLIE=7, CLIENTE="BORRADO*REGISTRO", CC="77777777", SEX="H", ACT="T"),
    ], borrados=(5,))
    escribir_dbf(carpeta / "ENPAGO.DBF", [
        ("IDCLIE", "N", 4), ("SERV", "C", 20), ("FCHAPAGO", "D", 8), ("FCHAINI", "D", 8),
        ("FCHAFIN", "D", 8), ("PAGO", "N", 6),
    ], [
        dict(IDCLIE=3, SERV="MENSUALIDAD", FCHAPAGO="20261102", FCHAINI="20261102",
             FCHAFIN="20261201", PAGO=1000),
        dict(IDCLIE=1, SERV="CASILLERO", FCHAPAGO="20261102", FCHAINI="20261102",
             FCHAFIN="20270101", PAGO=1000),
    ])
    escribir_dbf(carpeta / "ENASIS.DBF", [("IDCLIE", "N", 4), ("FCHASIS", "D", 8),
                                          ("HORA", "C", 1)], [
        dict(IDCLIE=1, FCHASIS="20261120", HORA="M"),
        dict(IDCLIE=1, FCHASIS="20261121", HORA="N"),
        dict(IDCLIE=999, FCHASIS="20261120", HORA="T"),
        dict(IDCLIE=245, FCHASIS="70261010", HORA="T"),
    ])
    escribir_dbf(carpeta / "ENCASI.DBF", [
        ("NUMCAS", "N", 4), ("SEX", "C", 1), ("IDCLIE", "N", 4), ("FCHAINI", "D", 8),
        ("FCHAFIN", "D", 8), ("DISP", "L", 1),
    ], [
        dict(NUMCAS=1, SEX="H", IDCLIE=3, FCHAINI="20261101", FCHAFIN="20261201", DISP="F"),
        dict(NUMCAS=2, SEX="M", IDCLIE=1, FCHAINI="20261110", FCHAFIN="20261210", DISP="F"),
        dict(NUMCAS=3, SEX="", IDCLIE=0, DISP="T"),
        dict(NUMCAS=4, SEX="M", IDCLIE=1, FCHAINI="20261110", FCHAFIN="20261210", DISP="F"),
    ])
    escribir_dbf(carpeta / "ENHUES.DBF", [
        ("IDHUES", "N", 10), ("HUESPED", "C", 30), ("CLASE", "C", 1), ("VISITAS", "N", 2),
        ("FCHA1AVIS", "D", 8), ("FCHAULVIS", "D", 8),
    ], [
        dict(IDHUES=1020304, HUESPED="DIAZ*PEDRO", CLASE="P", VISITAS=5,
             FCHA1AVIS="20250101", FCHAULVIS="20261101"),
        dict(IDHUES=1, HUESPED="X", CLASE="P", VISITAS=1),
        dict(IDHUES=5556667, HUESPED="ROJAS*LUZ", CLASE="P", VISITAS=1,
             FCHA1AVIS="20261110", FCHAULVIS="20261110"),
    ])
    return carpeta


@pytest.fixture
def fabrica(motor):
    return crear_fabrica_sesiones(motor)


def contar(fabrica, modelo) -> int:
    with fabrica() as s:
        return s.scalar(select(func.count()).select_from(modelo))


def con_copias(servicios, admin):
    servicios.backups.configurar_clave(admin, CLAVE_COPIAS, CLAVE_COPIAS)
    return servicios


# --- lectura y limpieza ------------------------------------------------------------
def test_lector_dbf_salta_borrados_y_limpia(db3):
    tabla = leer_dbf(db3 / "ENCLIE.DBF")
    assert tabla.borrados == 1 and len(tabla.registros) == 5
    assert tabla.registros[0]["CLIENTE"] == "PEREZ GOMEZ*ANA MARIA"
    assert tabla.registros[0]["IDCLIE"] == "1"


def test_separar_nombre():
    assert separar_nombre("PEREZ GOMEZ*ANA MARIA") == ("Ana Maria", "Perez Gomez", True)
    assert separar_nombre("SINSEPARADOR CARLOS") == ("Carlos", "Sinseparador", False)
    assert separar_nombre("SOLO") == ("Solo", "Sin Apellido", False)


def test_leer_carpeta_limpia_los_datos(db3):
    datos = leer_carpeta(db3, HOY)
    clientes = {c.codigo: c for c in datos.clientes}
    assert set(clientes) == {"000001", "000002", "000003", "000245"}
    ana = clientes["000001"]
    assert (ana.nombres, ana.apellidos, ana.sexo) == ("Ana Maria", "Perez Gomez", "F")
    assert ana.documento == "1053000001" and ana.telefono == "3125550001"
    assert (ana.emergencia_nombre, ana.emergencia_telefono) == ("Luis Perez", "3125550002")
    assert ana.fecha_fin == date(2026, 12, 15)
    # Documento repetido: se lo queda el activo; el otro queda «Sin documento».
    assert (clientes["000002"].tipo_documento, clientes["000002"].documento) == ("SD", "SD000002")
    assert clientes["000002"].sexo == "M" and not clientes["000002"].activo
    # Fecha de fin con año mal digitado: se toma la del pago de mensualidad.
    assert clientes["000003"].fecha_fin == date(2026, 12, 1)
    assert clientes["000003"].tipo_documento == "SD"
    marta = clientes["000245"]
    assert marta.documento == "10289575" and marta.fecha_nacimiento is None
    descripciones = " | ".join(p.descripcion for p in datos.problemas)
    assert "Código repetido" in descripciones
    assert "repetido con el código 000001" in descripciones
    assert "Fecha de asistencia inválida" in descripciones
    assert "cliente que no existe" in descripciones
    assert len(datos.asistencias) == 2
    assert [a.hora for a in datos.asistencias] == [7, 19]
    casilleros = {c.numero: c for c in datos.casilleros}
    # La zona sale de la distribución del gimnasio (1-49 mujeres), no del SEX antiguo;
    # el hombre que ya tenía el 001 lo conserva (queda marcado fuera de su zona).
    assert casilleros["001"].zona == "mujeres" and casilleros["001"].codigo_cliente == "000003"
    assert casilleros["003"].zona == "mujeres" and casilleros["003"].codigo_cliente is None
    assert casilleros["004"].codigo_cliente is None  # el cliente ya tenía el 002
    assert [i.documento for i in datos.invitados] == ["1020304", "5556667"]


def test_carpeta_sin_clientes(servicios, admin, tmp_path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    with pytest.raises(ErrorValidacion, match="ENCLIE.DBF"):
        servicios.importacion.importar(admin, vacia)


# --- modo prueba --------------------------------------------------------------------
def test_modo_prueba_no_guarda_nada_ni_toca_el_origen(servicios, admin, fabrica, db3, tmp_path):
    antes = {p.name: p.read_bytes() for p in db3.iterdir()}
    r = servicios.importacion.importar(admin, db3)
    assert not r.guardado
    assert (r.clientes, r.membresias, r.asistencias) == (4, 4, 2)
    assert (r.casilleros_creados, r.casilleros_ocupados, r.invitados) == (4, 2, 2)
    assert r.vigentes == 2 and r.sin_documento == 2
    for modelo in (Cliente, Membresia, Asistencia, Casillero, Invitado):
        assert contar(fabrica, modelo) == 0
    assert {p.name: p.read_bytes() for p in db3.iterdir()} == antes
    # Se leyó una copia, guardada en la carpeta de datos.
    copia = r.ruta_informe.parent / "origen" / "ENCLIE.DBF"
    assert copia.read_bytes() == antes["ENCLIE.DBF"]
    libro = load_workbook(r.ruta_informe)
    assert libro.sheetnames == ["Resumen", "Problemas"]
    assert libro["Problemas"].max_row == len(r.problemas) + 1
    assert servicios.importacion.ya_importado(admin) is None


# --- importación real -------------------------------------------------------------
@pytest.mark.usefixtures("sin_codigos_ausentes")
def test_importar_de_verdad(servicios, admin, fabrica, db3):
    con_copias(servicios, admin)
    r = servicios.importacion.importar(admin, db3, guardar=True)
    assert r.guardado and r.ruta_backup and r.ruta_backup.exists()
    assert r.ruta_informe.name == "informe_importacion.xlsx"
    assert contar(fabrica, Cliente) == 4
    assert contar(fabrica, Pago) == 0  # los valores viejos no entran a la caja

    ana = servicios.clientes.buscar_rapido(admin, "000001")[0]
    ficha = servicios.clientes.obtener_ficha(admin, ana.id)
    assert ficha.vigencia == Vigencia.VIGENTE and ficha.fecha_fin == date(2026, 12, 15)
    assert ficha.plan_actual == NOMBRE_PLAN and ficha.saldo_pendiente == 0
    assert ficha.telefonos == ["3125550001"] and ficha.casillero == "002"
    assert len(ficha.asistencias) == 2
    marta = servicios.clientes.obtener_ficha(
        admin, servicios.clientes.buscar_rapido(admin, "000245")[0].id)
    assert marta.vigencia == Vigencia.VENCIDA
    juan = servicios.clientes.obtener_ficha(
        admin, servicios.clientes.buscar_rapido(admin, "000002")[0].id)
    assert juan.estado == "inactivo" and juan.tipo_documento == "SD"

    with fabrica() as s:
        asignaciones = s.scalars(select(CasilleroAsignacion)).all()
        assert len(asignaciones) == 2
        assert {a.fecha_vencimiento for a in asignaciones} == {date(2026, 12, 1),
                                                                date(2026, 12, 10)}
        estados = dict(s.execute(select(Casillero.numero, Casillero.estado)).all())
        assert estados == {"001": "ocupado", "002": "ocupado", "003": "disponible",
                           "004": "disponible"}
        detalle = json.loads(s.scalar(select(Auditoria.detalle_json).where(
            Auditoria.accion == "importacion_programa_anterior")))
        assert detalle["clientes"] == 4 and "copia_seguridad" in detalle

    pedro = servicios.invitados.por_documento(admin, "1020304")
    assert pedro.total_visitas == 5 and pedro.visitas_anteriores == 3
    assert len(pedro.visitas) == 2 and pedro.visitas_mes == 1  # la del 01/11/2026
    assert "del programa anterior" in pedro.texto_contador

    # Los clientes nuevos siguen después del código más alto.
    assert servicios.clientes.codigo_sugerido(admin) == "000246"
    assert servicios.importacion.ya_importado(admin) is not None
    # Repetir con la misma carpeta no agrega ni cambia nada.
    r2 = servicios.importacion.importar(admin, db3, guardar=True)
    assert r2.actualizacion and r2.clientes == 0 and r2.clientes_existentes == 4
    assert (r2.asistencias, r2.vigencias_extendidas, r2.casilleros_ocupados) == (0, 0, 0)
    assert (r2.invitados, r2.visitas_invitados, r2.diferencias) == (0, 0, 0)
    assert contar(fabrica, Asistencia) == 2 and contar(fabrica, Membresia) == 4
    # Los avisos de lectura de los clientes que ya estaban no se repiten.
    assert r.problemas and any(p.tabla == "ENCLIE.DBF" for p in r.problemas)
    assert r2.avisos_repetidos > 0
    assert not any(p.tabla == "ENCLIE.DBF" and p.referencia in {"000001", "000003", "000245"}
                   for p in r2.problemas)
    # El casillero 4 del cliente 1 se explica con el número que ya tiene.
    assert any("ya tiene el casillero 002" in p.descripcion for p in r2.problemas)


def test_sin_copia_de_seguridad_no_importa(servicios, admin, fabrica, db3):
    with pytest.raises(ErrorValidacion, match="copia de seguridad"):
        servicios.importacion.importar(admin, db3, guardar=True)
    assert contar(fabrica, Cliente) == 0
    assert servicios.importacion.ya_importado(admin) is None


def test_recepcion_no_puede_importar(servicios, recepcion, db3):
    with pytest.raises(ErrorPermiso):
        servicios.importacion.importar(recepcion, db3)


def test_no_pisa_clientes_ni_casilleros_existentes(servicios, admin, fabrica, sesion, db3):
    nuevo_cliente(sesion, 1, documento="1053000001")
    sesion.add(Casillero(numero="2", zona="mujeres"))
    sesion.commit()
    con_copias(servicios, admin)
    r = servicios.importacion.importar(admin, db3, guardar=True)
    # El cliente 1 ya estaba (mismo documento): no se crea otra vez, pero se le suman
    # su vigencia, sus asistencias y su casillero; su nombre distinto solo se anota.
    assert r.clientes == 3 and r.clientes_existentes == 1 and r.vigencias_extendidas == 1
    assert any("Nombre distinto" in p.descripcion for p in r.problemas)
    with fabrica() as s:
        # El casillero «2» que ya existía se reutiliza (no se crea «002»).
        assert s.scalar(select(func.count()).where(Casillero.numero == "002")) == 0
        assert s.scalar(select(func.count()).select_from(CasilleroAsignacion)) == 2
        cliente = s.scalar(select(Cliente).where(Cliente.codigo == "000001"))
        assert cliente.nombres != "Ana Maria"  # no se cambió


def test_codigo_de_otra_persona_no_se_toca(servicios, admin, fabrica, sesion, db3):
    nuevo_cliente(sesion, 1, documento="5555555")
    sesion.commit()
    con_copias(servicios, admin)
    r = servicios.importacion.importar(admin, db3, guardar=True)
    assert r.clientes == 3 and r.clientes_existentes == 0
    assert any("ya es de otra persona" in p.descripcion for p in r.problemas)
    with fabrica() as s:
        cliente = s.scalar(select(Cliente).where(Cliente.codigo == "000001"))
        assert s.scalar(select(func.count()).where(Membresia.cliente_id == cliente.id)) == 0
        assert s.scalar(select(func.count()).where(Asistencia.cliente_id == cliente.id)) == 0


def test_actualizar_suma_solo_lo_nuevo(servicios, admin, fabrica, db3):
    con_copias(servicios, admin)
    servicios.importacion.importar(admin, db3, guardar=True)
    ana = servicios.clientes.buscar_rapido(admin, "000001")[0]
    # En el sistema nuevo cambian el teléfono de Ana; Marta está vencida y la inactivan.
    datos = servicios.clientes.obtener_ficha(admin, ana.id).a_datos()
    datos.telefonos = ["3009998877"]
    servicios.clientes.modificar(admin, ana.id, datos)
    marta = servicios.clientes.buscar_rapido(admin, "000245")[0]
    with fabrica() as s:
        s.get(Cliente, marta.id).estado = "inactivo"
        s.commit()

    # En el programa anterior: Ana pagó otro mes y su casillero, vino otro día, hay un
    # cliente nuevo con casillero libre y un invitado volvió.
    escribir_dbf(db3 / "ENCLIE.DBF", CAMPOS_CLIENTES, [
        dict(IDCLIE=1, CLIENTE="PEREZ GOMEZ*ANA MARIA", CC="1053000001", SEX="M", ACT="T",
             TELRES="312 555 0001", FCHAINI="20261216", FCHAFIN="20270115"),
        dict(IDCLIE=2, CLIENTE="LOPEZ*JUAN", CC="1053000001", SEX="H", ACT="F",
             FCHAINI="20200101", FCHAFIN="20200130"),
        dict(IDCLIE=245, CLIENTE="RUIZ*MARTA", CC="10'289.575", SEX="M", ACT="T",
             FCHAINI="20261121", FCHAFIN="20261220"),  # Marta pagó allá
        dict(IDCLIE=300, CLIENTE="NUEVA*SOFIA", CC="1053000300", SEX="M", ACT="T",
             FCHAINI="20261201", FCHAFIN="20261231"),
    ])
    escribir_dbf(db3 / "ENPAGO.DBF", [
        ("IDCLIE", "N", 4), ("SERV", "C", 20), ("FCHAPAGO", "D", 8), ("FCHAINI", "D", 8),
        ("FCHAFIN", "D", 8), ("PAGO", "N", 6),
    ], [])
    escribir_dbf(db3 / "ENASIS.DBF", [("IDCLIE", "N", 4), ("FCHASIS", "D", 8),
                                      ("HORA", "C", 1)], [
        dict(IDCLIE=1, FCHASIS="20261120", HORA="M"),  # ya estaba
        dict(IDCLIE=1, FCHASIS="20261125", HORA="T"),
        dict(IDCLIE=300, FCHASIS="20261125", HORA="M"),
    ])
    escribir_dbf(db3 / "ENCASI.DBF", [
        ("NUMCAS", "N", 4), ("SEX", "C", 1), ("IDCLIE", "N", 4), ("FCHAINI", "D", 8),
        ("FCHAFIN", "D", 8), ("DISP", "L", 1),
    ], [
        dict(NUMCAS=2, SEX="M", IDCLIE=1, FCHAINI="20261110", FCHAFIN="20270110", DISP="F"),
        dict(NUMCAS=4, SEX="M", IDCLIE=300, FCHAINI="20261201", FCHAFIN="20261231", DISP="F"),
    ])
    escribir_dbf(db3 / "ENHUES.DBF", [
        ("IDHUES", "N", 10), ("HUESPED", "C", 30), ("CLASE", "C", 1), ("VISITAS", "N", 2),
        ("FCHA1AVIS", "D", 8), ("FCHAULVIS", "D", 8),
    ], [
        dict(IDHUES=1020304, HUESPED="DIAZ*PEDRO", CLASE="P", VISITAS=6,
             FCHA1AVIS="20250101", FCHAULVIS="20261124"),
    ])

    prueba = servicios.importacion.importar(admin, db3)
    assert prueba.actualizacion and prueba.clientes == 1
    assert contar(fabrica, Cliente) == 4  # la prueba no guarda

    r = servicios.importacion.importar(admin, db3, guardar=True)
    assert r.ruta_backup and r.ruta_backup.exists()
    assert (r.clientes, r.clientes_existentes) == (1, 3)
    assert (r.vigencias_extendidas, r.asistencias) == (2, 2)
    assert r.clientes_activados == 1  # Marta: pagó allá y estaba inactiva aquí
    assert (r.casilleros_ocupados, r.casilleros_extendidos) == (1, 1)
    assert r.visitas_invitados == 1 and r.invitados == 0
    assert r.diferencias == 1  # el teléfono; no se cambia
    assert any("Teléfono distinto" in p.descripcion for p in r.problemas)

    ficha = servicios.clientes.obtener_ficha(admin, ana.id)
    assert ficha.fecha_fin == date(2027, 1, 15) and ficha.telefonos == ["3009998877"]
    ficha_marta = servicios.clientes.obtener_ficha(admin, marta.id)
    assert ficha_marta.estado == "activo" and ficha_marta.vigencia == Vigencia.VIGENTE
    assert len(ficha.asistencias) == 3 and ficha.casillero == "002"
    sofia = servicios.clientes.obtener_ficha(
        admin, servicios.clientes.buscar_rapido(admin, "000300")[0].id)
    assert sofia.casillero == "004" and sofia.fecha_fin == date(2026, 12, 31)
    with fabrica() as s:
        vence = s.scalar(select(CasilleroAsignacion.fecha_vencimiento).join(Casillero).where(
            Casillero.numero == "002", CasilleroAsignacion.fecha_liberacion.is_(None)))
        assert vence == date(2027, 1, 10)
        # La vigencia nueva empieza después de la que ya tenía (no se pisan).
        inicio = s.scalar(select(Membresia.fecha_inicio).where(
            Membresia.cliente_id == ana.id, Membresia.fecha_fin == date(2027, 1, 15)))
        assert inicio == date(2026, 12, 16)
        assert s.scalar(select(func.count()).where(
            Auditoria.accion == "actualizacion_programa_anterior")) == 1
    assert len(servicios.invitados.por_documento(admin, "1020304").visitas) == 3

    # Si el programa anterior trae un vencimiento más corto, no se acorta.
    otra = servicios.importacion.importar(admin, db3, guardar=True)
    assert (otra.clientes, otra.vigencias_extendidas, otra.asistencias) == (0, 0, 0)
    assert servicios.clientes.obtener_ficha(admin, ana.id).fecha_fin == date(2027, 1, 15)


# --- clientes «Sin documento» ------------------------------------------------------
def test_sin_documento_se_puede_editar_y_no_inscribir(servicios, admin, recepcion, db3):
    con_copias(servicios, admin)
    servicios.importacion.importar(admin, db3, guardar=True)
    juan = servicios.clientes.obtener_ficha(
        admin, servicios.clientes.buscar_rapido(admin, "000002")[0].id)
    datos = juan.a_datos()
    datos.telefonos = ["3001234567"]
    assert servicios.clientes.modificar(recepcion, juan.id, datos) == ["telefonos"]
    datos.tipo_documento, datos.documento = "CC", "1053999999"
    assert "documento" in servicios.clientes.modificar(admin, juan.id, datos)
    with pytest.raises(ErrorValidacion):
        servicios.clientes.registrar(admin, DatosCliente(
            tipo_documento="SD", documento="SD000999", nombres="Nuevo", apellidos="Cliente",
            sexo="M"))


# --- ruta pegada por el usuario ----------------------------------------------------
def test_limpiar_ruta(db3):
    from gimnasio.servicios.importacion import limpiar_ruta

    assert limpiar_ruta(f'  "{db3}"  ') == db3  # «Copiar como ruta» de Windows
    assert limpiar_ruta(f"'{db3}'") == db3
    assert limpiar_ruta(f"“{db3}”") == db3
    assert limpiar_ruta(f'"{db3 / "ENCLIE.DBF"}"') == db3  # ruta de un archivo de la carpeta


def test_importar_acepta_ruta_entre_comillas(servicios, admin, db3):
    r = servicios.importacion.importar(admin, f'"{db3}"')
    assert r.clientes == 4


def test_carpeta_inexistente_explica_que_hacer(servicios, admin, tmp_path):
    with pytest.raises(ErrorValidacion, match="Elegir carpeta"):
        servicios.importacion.importar(admin, f'"{tmp_path / "no_existe"}"')
    with pytest.raises(ErrorValidacion, match="Elija la carpeta"):
        servicios.importacion.importar(admin, '  ""  ')


# --- comparar con el programa anterior (Fase 12) -------------------------------------
def test_comparar_justo_despues_de_importar_coincide(servicios, admin, fabrica, db3):
    con_copias(servicios, admin)
    servicios.importacion.importar(admin, db3, guardar=True)
    antes = contar(fabrica, Cliente)
    r = servicios.importacion.comparar(admin, db3)
    assert contar(fabrica, Cliente) == antes  # no guarda nada
    assert (r.clientes_anterior, r.encontrados, r.faltan, r.solo_en_nuevo) == (4, 4, 0, 0)
    assert r.con_diferencias == 0 and r.coinciden == 4 and r.diferencias == []
    assert r.casilleros_anterior == r.casilleros_nuevo == 2
    assert r.asistencias_nuevo == 2 and r.al_dia_anterior == r.al_dia_nuevo
    libro = load_workbook(r.ruta_informe)
    assert libro.sheetnames == ["Resumen", "Diferencias", "Avisos"]
    assert libro["Diferencias"].max_row == 1 and libro["Avisos"].max_row == 1
    with fabrica() as s:
        detalle = json.loads(s.scalar(select(Auditoria.detalle_json).where(
            Auditoria.accion == "comparacion_programa_anterior")))
    assert detalle == {"carpeta": str(db3), "clientes": 4, "con_diferencias": 0, "faltan": 0}


def test_comparar_muestra_cambios_y_faltantes(servicios, admin, fabrica, sesion, db3):
    con_copias(servicios, admin)
    servicios.importacion.importar(admin, db3, guardar=True)
    with fabrica() as s:
        ana = s.scalar(select(Cliente).where(Cliente.codigo == "000001"))
        marta = s.scalar(select(Cliente).where(Cliente.codigo == "000245"))
        carlos = s.scalar(select(Cliente).where(Cliente.codigo == "000003"))
        # Ana renovó en el sistema nuevo: vence después (aviso, no diferencia).
        membresia = s.scalar(select(Membresia).where(Membresia.cliente_id == ana.id))
        membresia.fecha_fin = date(2027, 1, 15)
        # A Marta le cambiaron el nombre y la inactivaron.
        marta.nombres, marta.estado = "Martha", "inactivo"
        # Carlos dejó el casillero.
        asignacion = s.scalar(select(CasilleroAsignacion).where(
            CasilleroAsignacion.cliente_id == carlos.id))
        asignacion.fecha_liberacion = asignacion.fecha_asignacion
        s.commit()
    nuevo_cliente(sesion, 900, documento="1099000900")  # inscrito solo en el nuevo
    sesion.commit()

    r = servicios.importacion.comparar(admin, db3)
    vistos = {(d.codigo, d.aspecto, d.gravedad) for d in r.diferencias}
    assert ("000001", "Vencimiento", "Aviso") in vistos
    assert ("000245", "Nombre", "Diferencia") in vistos
    assert ("000245", "Estado", "Diferencia") in vistos
    assert ("000003", "Casillero", "Diferencia") in vistos
    casillero = next(d for d in r.diferencias if d.aspecto == "Casillero")
    assert (casillero.programa_anterior, casillero.sistema_nuevo) == ("1", "Sin casillero")
    assert r.con_diferencias == 2 and r.coinciden == 2 and r.solo_en_nuevo == 1
    # Las diferencias van antes que los avisos.
    assert r.diferencias[0].gravedad == "Diferencia" and r.diferencias[-1].gravedad == "Aviso"


def test_comparar_sin_importar_dice_que_faltan(servicios, admin, db3):
    r = servicios.importacion.comparar(admin, db3)
    assert r.faltan == 4 and r.encontrados == 0 and r.con_diferencias == 4
    assert "No están en el sistema nuevo: 4" in r.texto


def test_comparar_permisos_y_carpeta(servicios, admin, recepcion, db3, tmp_path):
    with pytest.raises(ErrorPermiso):
        servicios.importacion.comparar(recepcion, db3)
    with pytest.raises(ErrorValidacion, match="Elegir carpeta"):
        servicios.importacion.comparar(admin, tmp_path / "no_existe")
    original = (db3 / "ENCLIE.DBF").read_bytes()
    servicios.importacion.comparar(admin, f'"{db3}"')
    assert (db3 / "ENCLIE.DBF").read_bytes() == original  # la carpeta original no se toca
