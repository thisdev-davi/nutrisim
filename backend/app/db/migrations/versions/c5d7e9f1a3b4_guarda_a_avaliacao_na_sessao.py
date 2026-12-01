"""guarda a avaliacao da rubrica na sessao (NS-051)

Revision ID: c5d7e9f1a3b4
Revises: b4c6d8e0f2a3
Create Date: 2026-12-01 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c5d7e9f1a3b4"
down_revision: str | Sequence[str] | None = "b4c6d8e0f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """coluna opcional: so as sessoes concluidas preenchem."""
    op.add_column(
        "sessoes",
        sa.Column("avaliacao", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    """remove a coluna."""
    op.drop_column("sessoes", "avaliacao")
