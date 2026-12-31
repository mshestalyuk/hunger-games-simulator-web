"""game ai provider

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-31 15:31:18.186551
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('games', sa.Column('ai_provider', sa.String(length=20), server_default='claude', nullable=False))


def downgrade() -> None:
    op.drop_column('games', 'ai_provider')
