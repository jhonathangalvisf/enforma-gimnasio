"""usuarios: rol colaborador

Revisión: 0014
Anterior: 0013
Creada: 2026-12-22

`usuarios.rol` acepta además "colaborador" (solo registra asistencias y consulta clientes).

SQLite no cambia un CHECK con ALTER TABLE, y volver a crear `usuarios` (modo por lotes)
falla en una base en uso, porque casi todas las tablas apuntan a ella (foreign_keys=ON).
Se corrige la definición guardada en `sqlite_master`, el procedimiento que documenta SQLite
para cambios que no tocan los datos (https://www.sqlite.org/lang_altertable.html, sección 7).
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = '0014'
down_revision: Union[str, Sequence[str], None] = '0013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ANTES = ("rol VARCHAR(10) NOT NULL", "rol IN ('admin','recepcion')")
_DESPUES = ("rol VARCHAR(20) NOT NULL", "rol IN ('admin','recepcion','colaborador')")


def _cambiar_definicion(viejos: tuple[str, ...], nuevos: tuple[str, ...]) -> None:
    conexion = op.get_bind()
    leer = text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'usuarios'")
    sql = conexion.execute(leer).scalar_one()
    if all(n in sql for n in nuevos):
        return  # ya está así
    for viejo, nuevo in zip(viejos, nuevos):
        if sql.count(viejo) != 1:
            raise RuntimeError(f"La tabla usuarios no tiene la definición esperada: {viejo}")
        sql = sql.replace(viejo, nuevo)
    version = conexion.execute(text("PRAGMA schema_version")).scalar_one()
    conexion.execute(text("PRAGMA writable_schema=ON"))
    try:
        conexion.execute(
            text("UPDATE sqlite_master SET sql = :sql WHERE type = 'table' AND name = 'usuarios'"),
            {"sql": sql})
        # Avisa a todas las conexiones que deben volver a leer el esquema.
        conexion.execute(text(f"PRAGMA schema_version={version + 1}"))
    finally:
        conexion.execute(text("PRAGMA writable_schema=OFF"))
    if conexion.execute(leer).scalar_one() != sql:
        raise RuntimeError("No se pudo actualizar la tabla usuarios.")


def upgrade() -> None:
    _cambiar_definicion(_ANTES, _DESPUES)


def downgrade() -> None:
    # Sin ese rol, el usuario queda desactivado: pasarlo a recepción le daría más permisos.
    op.execute("UPDATE usuarios SET rol = 'recepcion', activo = 0 WHERE rol = 'colaborador'")
    _cambiar_definicion(_DESPUES, _ANTES)
