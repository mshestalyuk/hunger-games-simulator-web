"""game locale and content languages

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-31 16:34:58.405961
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0006'
down_revision: str | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('event_templates', sa.Column('lang', sa.String(length=5), server_default='en', nullable=False))
    op.drop_constraint(op.f('event_templates_key_key'), 'event_templates', type_='unique')
    op.create_unique_constraint('uq_event_templates_key_lang', 'event_templates', ['key', 'lang'])
    op.add_column('games', sa.Column('locale', sa.String(length=5), server_default='en', nullable=False))
    op.add_column('party_tasks', sa.Column('lang', sa.String(length=5), server_default='en', nullable=False))


def downgrade() -> None:
    # Only one language fits the old one-key-one-row rule: drop the non-English content first.
    op.execute("DELETE FROM event_templates WHERE lang <> 'en'")
    op.execute("DELETE FROM party_tasks WHERE lang <> 'en'")
    op.drop_column('party_tasks', 'lang')
    op.drop_column('games', 'locale')
    op.drop_constraint('uq_event_templates_key_lang', 'event_templates', type_='unique')
    op.create_unique_constraint(op.f('event_templates_key_key'), 'event_templates', ['key'])
    op.drop_column('event_templates', 'lang')
