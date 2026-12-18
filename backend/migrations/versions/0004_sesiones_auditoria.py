"""índice de expiración de sesiones y auditoría de admin

Revision ID: 0004_sesiones_auditoria
Revises: 0003_admin_y_borrado_logico
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_sesiones_auditoria"
down_revision: Union[str, None] = "0003_admin_y_borrado_logico"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        op.f("ix_sesiones_expira_en"), "sesiones", ["expira_en"], unique=False
    )
    op.create_table(
        "auditoria_admin",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("accion", sa.String(length=20), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=True),
        sa.Column(
            "creado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_auditoria_admin_usuario_id"),
        "auditoria_admin",
        ["usuario_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_auditoria_admin_usuario_id"), table_name="auditoria_admin")
    op.drop_table("auditoria_admin")
    op.drop_index(op.f("ix_sesiones_expira_en"), table_name="sesiones")
