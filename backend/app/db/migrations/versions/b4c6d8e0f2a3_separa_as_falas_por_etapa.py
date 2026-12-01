"""separa as falas da anamnese das do retorno (NS-050)

Revision ID: b4c6d8e0f2a3
Revises: a3e5c7d9f1b2
Create Date: 2026-11-30 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4c6d8e0f2a3"
down_revision: str | Sequence[str] | None = "a3e5c7d9f1b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """as falas que ja existem sao todas da anamnese."""
    op.add_column(
        "mensagens",
        sa.Column("etapa", sa.String(), nullable=False, server_default="anamnese"),
    )


def downgrade() -> None:
    """remove a coluna."""
    op.drop_column("mensagens", "etapa")
