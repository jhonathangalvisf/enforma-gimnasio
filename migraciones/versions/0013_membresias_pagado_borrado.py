"""membresías: valor de los pagos antiguos borrados

Revisión: 0013
Anterior: 0012
Creada: 2026-12-22

Al borrar pagos hasta una fecha, la membresía se conserva para que la vigencia no
cambie. `pagado_borrado` guarda cuánto sumaban los pagos válidos que se borraron, para
que esa membresía no aparezca con un saldo pendiente falso.

Se usa ALTER TABLE directo: el modo por lotes vuelve a crear la tabla y falla cuando ya
hay pagos que apuntan a las membresías (foreign_keys=ON).
"""
from typing import Sequence, Union

from alembic import op

revision: str = '0013'
down_revision: Union[str, Sequence[str], None] = '0012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE membresias ADD COLUMN pagado_borrado INTEGER DEFAULT '0' NOT NULL "
        "CONSTRAINT ck_membresias_pagado_borrado_no_negativo CHECK (pagado_borrado >= 0)")


def downgrade() -> None:
    op.execute("ALTER TABLE membresias DROP COLUMN pagado_borrado")
