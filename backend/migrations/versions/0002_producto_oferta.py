"""agregar campos de oferta a productos

Revision ID: 0002_producto_oferta
Revises: 0001_initial
Create Date: 2026-04-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_producto_oferta"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "productos",
        sa.Column("en_oferta", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "productos",
        sa.Column("precio_oferta", sa.Numeric(precision=10, scale=2), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("productos", "precio_oferta")
    op.drop_column("productos", "en_oferta")
