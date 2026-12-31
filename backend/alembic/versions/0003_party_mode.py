"""party mode

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-31 14:50:04.584714
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('drinks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('game_id', sa.Integer(), nullable=False),
    sa.Column('participant_id', sa.Integer(), nullable=False),
    sa.Column('turn', sa.Integer(), nullable=False),
    sa.Column('sips', sa.Integer(), nullable=False),
    sa.Column('shots', sa.Integer(), nullable=False),
    sa.Column('non_alcoholic', sa.Boolean(), nullable=False),
    sa.Column('reason', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['game_id'], ['games.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_drinks_game_id'), 'drinks', ['game_id'], unique=False)
    op.create_index(op.f('ix_drinks_participant_id'), 'drinks', ['participant_id'], unique=False)
    op.add_column('choices', sa.Column('kind', sa.String(length=20), server_default='event', nullable=False))
    op.add_column('games', sa.Column('mode', sa.String(length=20), server_default='classic', nullable=False))
    op.add_column('games', sa.Column('language', sa.String(length=40), server_default='English', nullable=False))
    op.add_column('games', sa.Column('target_days', sa.Integer(), server_default='5', nullable=False))
    op.add_column('games', sa.Column('max_shots', sa.Integer(), server_default='3', nullable=False))
    op.add_column('games', sa.Column('max_sips', sa.Integer(), server_default='30', nullable=False))
    op.add_column('participants', sa.Column('sober', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    op.drop_column('participants', 'sober')
    op.drop_column('games', 'max_sips')
    op.drop_column('games', 'max_shots')
    op.drop_column('games', 'target_days')
    op.drop_column('games', 'language')
    op.drop_column('games', 'mode')
    op.drop_column('choices', 'kind')
    op.drop_index(op.f('ix_drinks_participant_id'), table_name='drinks')
    op.drop_index(op.f('ix_drinks_game_id'), table_name='drinks')
    op.drop_table('drinks')
