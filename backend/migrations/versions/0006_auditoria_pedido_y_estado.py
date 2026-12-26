"""pedido_id en auditoría y estados válidos de pedidos

Revision ID: 0006_auditoria_pedido_y_estado
Revises: 0005_stock_y_pedidos

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_auditoria_pedido_y_estado"
down_revision: Union[str, None] = "0005_stock_y_pedidos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("auditoria_admin", sa.Column("pedido_id", sa.Integer(), nullable=True))
    op.create_index(
        op.f("ix_auditoria_admin_pedido_id"), "auditoria_admin", ["pedido_id"], unique=False
    )
    op.alter_column("pedidos", "estado", server_default="pendiente")
    op.create_check_constraint(
        "ck_pedidos_estado",
        "pedidos",
        "estado IN ('pendiente', 'confirmado', 'cancelado', 'expirado')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_pedidos_estado", "pedidos", type_="check")
    op.alter_column("pedidos", "estado", server_default=None)
    op.drop_index(op.f("ix_auditoria_admin_pedido_id"), table_name="auditoria_admin")
    op.drop_column("auditoria_admin", "pedido_id")
