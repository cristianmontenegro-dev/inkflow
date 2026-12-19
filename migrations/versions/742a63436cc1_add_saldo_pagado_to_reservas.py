"""add saldo_pagado to reservas

Revision ID: 742a63436cc1
Revises: 4d3746d69924
Create Date: 2026-12-18 19:55:58.665438

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '742a63436cc1'
down_revision = '4d3746d69924'
branch_labels = None
depends_on = None


def upgrade():
    # Agrega la columna saldo_pagado con valor por defecto false
    # para que las reservas existentes no fallen
    op.add_column(
        'reservas',
        sa.Column('saldo_pagado', sa.Boolean(), nullable=False, server_default=sa.false())
    )


def downgrade():
    # Elimina la columna si se revierte la migración
    with op.batch_alter_table('reservas', schema=None) as batch_op:
        batch_op.drop_column('saldo_pagado')