"""bio based profiles

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20 16:12:22.290149
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0002'
down_revision: str | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Stats now come from the bio. Existing tributes keep their old hand-entered stats
    # (profile_source stays NULL) until POST /api/tributes/{id}/regenerate is called.
    op.add_column('tributes', sa.Column('profile_source', sa.String(length=20), nullable=True))
    op.add_column('tributes', sa.Column(
        'profile_notes', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'),
        nullable=False, server_default=sa.text("'[]'")))
    op.alter_column('tributes', 'profile_notes', server_default=None)
    op.execute("UPDATE tributes SET bio = '' WHERE bio IS NULL")
    op.alter_column('tributes', 'bio', existing_type=sa.TEXT(), nullable=False)
    op.drop_column('tributes', 'district')


def downgrade() -> None:
    op.add_column('tributes', sa.Column('district', sa.INTEGER(), autoincrement=False, nullable=True))
    op.alter_column('tributes', 'bio',
               existing_type=sa.TEXT(),
               nullable=True)
    op.drop_column('tributes', 'profile_notes')
    op.drop_column('tributes', 'profile_source')
