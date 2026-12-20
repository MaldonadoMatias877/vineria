"""stock de productos y pedidos de WhatsApp

Revision ID: 0005_stock_y_pedidos
Revises: 0004_sesiones_auditoria
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_stock_y_pedidos"
down_revision: Union[str, None] = "0004_sesiones_auditoria"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "productos",
        sa.Column("stock", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.create_check_constraint(
        "ck_productos_stock_no_negativo", "productos", "stock >= 0"
    )
    op.alter_column("productos", "stock", server_default=None)

    op.create_table(
        "pedidos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column(
            "creado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("total", sa.Numeric(10, 2), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("whatsapp_texto", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo"),
    )
    op.create_index(op.f("ix_pedidos_codigo"), "pedidos", ["codigo"], unique=True)
    op.create_table(
        "pedido_detalles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("pedido_id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(10, 2), nullable=False),
        sa.Column("subtotal", sa.Numeric(10, 2), nullable=False),
        sa.ForeignKeyConstraint(["pedido_id"], ["pedidos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pedido_detalles_pedido_id"),
        "pedido_detalles",
        ["pedido_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_pedido_detalles_pedido_id"), table_name="pedido_detalles")
    op.drop_table("pedido_detalles")
    op.drop_index(op.f("ix_pedidos_codigo"), table_name="pedidos")
    op.drop_table("pedidos")
    op.drop_constraint("ck_productos_stock_no_negativo", "productos", type_="check")
    op.drop_column("productos", "stock")
