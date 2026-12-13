"""plural targets and learning posts

A group can now run several targets, of two kinds: training (Strava activities, as before)
and learning (learning posts). The existing one-per-group target keeps every value and
becomes the group's first training target, with an id of its own.

Reports are keyed per target rather than per group, so two targets sharing a window each
get their own report.

Revision ID: b7c1e5a2d9f4
Revises: 4dae49e380ca
Create Date: 2026-12-13 19:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import sqlmodel
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b7c1e5a2d9f4'
down_revision: Union[str, Sequence[str], None] = '4dae49e380ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ── group_targets: own id, kind, name; group_id no longer the key ─────────────
    # SERIAL fills the existing rows as the column is added.
    op.execute("ALTER TABLE group_targets ADD COLUMN id SERIAL")
    op.drop_constraint('group_targets_pkey', 'group_targets', type_='primary')
    op.create_primary_key('group_targets_pkey', 'group_targets', ['id'])
    op.create_index(op.f('ix_group_targets_group_id'), 'group_targets', ['group_id'], unique=False)
    op.add_column(
        'group_targets',
        sa.Column('kind', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='training'),
    )
    op.add_column('group_targets', sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=True))

    # ── target_reports: keyed per target ──────────────────────────────────────────
    op.add_column('target_reports', sa.Column('target_id', sa.Integer(), nullable=True))
    op.add_column(
        'target_reports',
        sa.Column('kind', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='training'),
    )
    op.add_column('target_reports', sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    # Any report made before this was for the group's only target.
    op.execute(
        """
        UPDATE target_reports r SET target_id = t.id
        FROM group_targets t
        WHERE t.group_id = r.group_id AND t.starts_at = r.starts_at AND t.until = r.until
        """
    )
    op.create_foreign_key(
        'target_reports_target_id_fkey', 'target_reports', 'group_targets',
        ['target_id'], ['id'], ondelete='SET NULL',
    )
    op.create_index(op.f('ix_target_reports_target_id'), 'target_reports', ['target_id'], unique=False)
    op.drop_constraint('target_reports_group_id_starts_at_until_key', 'target_reports', type_='unique')
    op.create_unique_constraint(
        'target_reports_target_id_starts_at_until_key', 'target_reports', ['target_id', 'starts_at', 'until']
    )

    # ── learning_posts ────────────────────────────────────────────────────────────
    op.create_table(
        'learning_posts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('group_id', sa.Integer(), nullable=False),
        sa.Column('athlete_id', sa.BigInteger(), nullable=False),
        sa.Column('topic', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('points', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('local_at', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['athlete_id'], ['athletes.athlete_id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['group_id'], ['groups.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_learning_posts_athlete_id'), 'learning_posts', ['athlete_id'], unique=False)
    op.create_index(op.f('ix_learning_posts_group_id'), 'learning_posts', ['group_id'], unique=False)
    op.create_index('ix_learning_posts_group_created', 'learning_posts', ['group_id', 'created_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema.

    Lossy by nature: a group with several targets can only keep one, so every target but
    the oldest per group is dropped, along with all learning posts.
    """
    op.drop_index('ix_learning_posts_group_created', table_name='learning_posts')
    op.drop_index(op.f('ix_learning_posts_group_id'), table_name='learning_posts')
    op.drop_index(op.f('ix_learning_posts_athlete_id'), table_name='learning_posts')
    op.drop_table('learning_posts')

    op.drop_constraint('target_reports_target_id_starts_at_until_key', 'target_reports', type_='unique')
    op.execute(
        """
        DELETE FROM target_reports a USING target_reports b
        WHERE a.group_id = b.group_id AND a.starts_at = b.starts_at AND a.until = b.until AND a.id > b.id
        """
    )
    op.create_unique_constraint(
        'target_reports_group_id_starts_at_until_key', 'target_reports', ['group_id', 'starts_at', 'until']
    )
    op.drop_index(op.f('ix_target_reports_target_id'), table_name='target_reports')
    op.drop_constraint('target_reports_target_id_fkey', 'target_reports', type_='foreignkey')
    op.drop_column('target_reports', 'name')
    op.drop_column('target_reports', 'kind')
    op.drop_column('target_reports', 'target_id')

    op.execute(
        """
        DELETE FROM group_targets a USING group_targets b
        WHERE a.group_id = b.group_id AND a.id > b.id
        """
    )
    op.drop_column('group_targets', 'name')
    op.drop_column('group_targets', 'kind')
    op.drop_index(op.f('ix_group_targets_group_id'), table_name='group_targets')
    op.drop_constraint('group_targets_pkey', 'group_targets', type_='primary')
    op.create_primary_key('group_targets_pkey', 'group_targets', ['group_id'])
    op.drop_column('group_targets', 'id')
