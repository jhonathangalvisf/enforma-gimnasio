"""datos: vigencias asignadas con el plan Año por defecto pasan a Mensual

Revisión: 0012
Anterior: 0011
Creada: 2026-12-02

Solo cambia datos, no tablas. En la ventana «Cambiar vigencia» la lista de planes
estaba en orden alfabético y quedaba escogido «Año» si no se tocaba. El gimnasio decidió
(02/12/2026) que el plan por defecto es Mensual y que otro plan solo se elige a mano.

Se cambian a Mensual las membresías que cumplen TODO esto:
- plan «Año» (o «Anual»),
- creadas por «Cambiar vigencia» (precio $0 y la nota «Vigencia asignada por el
  administrador»),
- sin ningún pago.
Las fechas no cambian. Las membresías pagadas no se tocan. Queda una línea en la
auditoría con los códigos de los clientes cambiados. La copia de seguridad automática
se hace al cerrar la versión anterior antes de instalar.
"""
import json
import unicodedata
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0012'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOMBRES_ANIO = ("ano", "anual")
NOMBRES_MENSUAL = ("mensual", "mes", "mensualidad")
NOTA_VIGENCIA = "Vigencia asignada por el administrador%"

planes = sa.table('planes', sa.column('id', sa.Integer), sa.column('nombre', sa.String),
                  sa.column('duracion_dias', sa.Integer), sa.column('activo', sa.Boolean))
membresias = sa.table(
    'membresias', sa.column('id', sa.Integer), sa.column('cliente_id', sa.Integer),
    sa.column('plan_id', sa.Integer), sa.column('precio_pactado', sa.Integer),
    sa.column('motivo_descuento', sa.String),
)
pagos = sa.table('pagos', sa.column('membresia_id', sa.Integer))
clientes = sa.table('clientes', sa.column('id', sa.Integer), sa.column('codigo', sa.String))
auditoria = sa.table(
    'auditoria',
    sa.column('fecha_hora', sa.DateTime), sa.column('accion', sa.String),
    sa.column('entidad', sa.String), sa.column('detalle_json', sa.Text),
)


def _normalizar(texto: str | None) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).lower().strip()


def upgrade() -> None:
    conexion = op.get_bind()
    filas = conexion.execute(
        sa.select(planes.c.id, planes.c.nombre, planes.c.duracion_dias, planes.c.activo)
        .order_by(planes.c.id)
    ).all()
    anio = [f.id for f in filas if _normalizar(f.nombre) in NOMBRES_ANIO]
    activos = [f for f in filas if f.activo]
    mensual = next((f.id for f in activos if _normalizar(f.nombre) in NOMBRES_MENSUAL), None)
    if mensual is None:
        mensual = next((f.id for f in activos if f.duracion_dias == 30
                        and _normalizar(f.nombre) != "programa anterior"), None)
    if not anio or mensual is None:
        return
    con_pago = sa.select(pagos.c.membresia_id).where(pagos.c.membresia_id.is_not(None))
    candidatas = conexion.execute(
        sa.select(membresias.c.id, clientes.c.codigo)
        .join(clientes, clientes.c.id == membresias.c.cliente_id)
        .where(
            membresias.c.plan_id.in_(anio),
            membresias.c.precio_pactado == 0,
            membresias.c.motivo_descuento.like(NOTA_VIGENCIA),
            membresias.c.id.not_in(con_pago),
        )
        .order_by(membresias.c.id)
    ).all()
    if not candidatas:
        return
    conexion.execute(
        membresias.update()
        .where(membresias.c.id.in_([c.id for c in candidatas]))
        .values(plan_id=mensual)
    )
    conexion.execute(auditoria.insert().values(
        fecha_hora=datetime.now(timezone.utc).replace(tzinfo=None),
        accion="plan_por_defecto_corregido", entidad="membresias",
        detalle_json=json.dumps({
            "plan": {"antes": "Año", "despues": "Mensual"},
            "membresias": len(candidatas),
            "clientes": [c.codigo for c in candidatas],
        }, ensure_ascii=False),
    ))


def downgrade() -> None:
    # Solo datos: no se deshace (la auditoría guarda qué clientes cambiaron).
    pass
