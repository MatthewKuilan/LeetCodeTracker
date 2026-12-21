"""Index topic links for filtering problems by topic.

Revision ID: 20261219_index_topic_links
Revises: 20261218_simplify_problem_topics
"""

from alembic import op

revision = "20261219_index_topic_links"
down_revision = "20261218_simplify_problem_topics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_problem_topics_topic_id", "problem_topics", ["topic_id"])


def downgrade() -> None:
    op.drop_index("ix_problem_topics_topic_id", table_name="problem_topics")
