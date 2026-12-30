"""Record future changes to solved state.

Revision ID: 20261220_progress_events
Revises: 20261219_index_topic_links
"""

import sqlalchemy as sa
from alembic import op

revision = "20261220_progress_events"
down_revision = "20261219_index_topic_links"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "progress_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("problem_id", sa.Integer(), sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("is_solved", sa.Boolean(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_progress_events_user_occurred", "progress_events", ["user_id", "occurred_at"]
    )


def downgrade() -> None:
    op.drop_table("progress_events")
