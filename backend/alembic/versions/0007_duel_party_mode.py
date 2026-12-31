"""party mode becomes duels: duel games, drink rules, arena events; drop the AI Gamemaker

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-31 20:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0007'
down_revision: str | None = '0006'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql')


def _common(*columns: sa.Column) -> list[sa.Column]:
    return [
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=80), nullable=False),
        sa.Column('lang', sa.String(length=5), server_default='uk', nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        *columns,
        sa.Column('min_day', sa.Integer(), nullable=False),
        sa.Column('weight', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('custom', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    ]


def upgrade() -> None:
    # Old-style party games (fates, escapes, AI Gamemaker) can't continue as duels: close them.
    op.execute("UPDATE choices SET status = 'void' WHERE status = 'pending' AND game_id IN "
               "(SELECT id FROM games WHERE mode = 'party' AND status <> 'finished')")
    op.execute("UPDATE games SET status = 'finished' WHERE mode = 'party' AND status <> 'finished'")

    op.drop_table('event_templates')
    op.drop_table('party_tasks')
    op.drop_column('games', 'ai_provider')
    op.drop_column('games', 'language')
    op.drop_column('games', 'target_days')
    op.add_column('games', sa.Column('stage', JSON, nullable=True))
    op.add_column('games', sa.Column('plan', JSON, server_default=sa.text("'{}'"), nullable=False))

    op.create_table('duel_games', *_common(
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('win_text', sa.Text(), nullable=True),
        sa.Column('stat', sa.String(length=20), nullable=True),
        sa.Column('skills', JSON, nullable=False),
        sa.Column('terrains', JSON, nullable=False),
        sa.Column('both_sips', sa.Integer(), nullable=False),
    ), sa.UniqueConstraint('key', 'lang', name='uq_duel_games_key_lang'))
    op.create_table('drink_rules', *_common(
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('loser_sips', sa.Integer(), nullable=False),
        sa.Column('loser_shots', sa.Integer(), nullable=False),
        sa.Column('winner_sips', sa.Integer(), nullable=False),
        sa.Column('others_sips', sa.Integer(), nullable=False),
        sa.Column('give_sips', sa.Integer(), nullable=False),
    ), sa.UniqueConstraint('key', 'lang', name='uq_drink_rules_key_lang'))
    op.create_table('arena_events', *_common(
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('phase', sa.String(length=10), nullable=False),
        sa.Column('target', sa.String(length=20), nullable=False),
        sa.Column('sips', sa.Integer(), nullable=False),
        sa.Column('shots', sa.Integer(), nullable=False),
        sa.Column('hp', sa.Integer(), nullable=False),
        sa.Column('others_sips', sa.Integer(), nullable=False),
        sa.Column('needs_fallen', sa.Boolean(), nullable=False),
        sa.Column('terrains', JSON, nullable=False),
    ), sa.UniqueConstraint('key', 'lang', name='uq_arena_events_key_lang'))


def downgrade() -> None:
    # Duel games can't continue under the old engine either.
    op.execute("UPDATE choices SET status = 'void' WHERE status = 'pending' AND game_id IN "
               "(SELECT id FROM games WHERE mode = 'party' AND status <> 'finished')")
    op.execute("UPDATE games SET status = 'finished' WHERE mode = 'party' AND status <> 'finished'")
    op.drop_table('arena_events')
    op.drop_table('drink_rules')
    op.drop_table('duel_games')
    op.drop_column('games', 'plan')
    op.drop_column('games', 'stage')
    op.add_column('games', sa.Column('target_days', sa.Integer(), server_default='5', nullable=False))
    op.add_column('games', sa.Column('language', sa.String(length=40), server_default='English', nullable=False))
    op.add_column('games', sa.Column('ai_provider', sa.String(length=20), server_default='builtin', nullable=False))
    # The old content tables come back empty; `python -m app.seed` from that version refills them.
    op.create_table('party_tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('lang', sa.String(length=5), server_default='en', nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('needs_opponent', sa.Boolean(), nullable=False),
        sa.Column('sips', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('custom', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_table('event_templates',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=80), nullable=False),
        sa.Column('lang', sa.String(length=5), server_default='en', nullable=False),
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('phase', sa.String(length=10), nullable=False),
        sa.Column('terrains', JSON, nullable=False),
        sa.Column('other', sa.String(length=10), nullable=False),
        sa.Column('requires', JSON, nullable=False),
        sa.Column('prompt', sa.Text(), nullable=False),
        sa.Column('options', JSON, nullable=False),
        sa.Column('weight', sa.Integer(), nullable=False),
        sa.Column('deadliness', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('custom', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key', 'lang', name='uq_event_templates_key_lang'))
