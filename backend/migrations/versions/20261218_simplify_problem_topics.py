"""Use the problem and topic pair as the association key.

Revision ID: 20261218_simplify_problem_topics
Revises: 20261217_normalize_user_email
"""

import sqlalchemy as sa
from alembic import op

revision = "20261218_simplify_problem_topics"
down_revision = "20261217_normalize_user_email"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("problems")}
    if "external_url" not in columns:
        op.add_column(
            "problems", sa.Column("external_url", sa.String(200), nullable=False, server_default="")
        )
        op.alter_column("problems", "external_url", server_default=None)

    topic_columns = {column["name"] for column in inspector.get_columns("problem_topics")}
    if "id" not in topic_columns:
        return

    # Keep one row for each relationship before replacing the primary key.
    op.execute(
        sa.text("""
        DELETE FROM problem_topics AS duplicate
        USING problem_topics AS kept
        WHERE duplicate.problem_id = kept.problem_id
          AND duplicate.topic_id = kept.topic_id
          AND duplicate.id > kept.id
    """)
    )
    primary_key = sa.inspect(bind).get_pk_constraint("problem_topics")["name"]
    op.drop_constraint(primary_key, "problem_topics", type_="primary")
    op.drop_column("problem_topics", "id")
    op.create_primary_key("pk_problem_topics", "problem_topics", ["problem_id", "topic_id"])


def downgrade() -> None:
    op.drop_constraint("pk_problem_topics", "problem_topics", type_="primary")
    op.add_column("problem_topics", sa.Column("id", sa.Integer(), nullable=True))
    op.execute(
        sa.text("""
        WITH numbered AS (
            SELECT problem_id, topic_id,
                   row_number() OVER (ORDER BY problem_id, topic_id) AS id
            FROM problem_topics
        )
        UPDATE problem_topics
        SET id = numbered.id
        FROM numbered
        WHERE problem_topics.problem_id = numbered.problem_id
          AND problem_topics.topic_id = numbered.topic_id
    """)
    )
    op.alter_column("problem_topics", "id", nullable=False)
    op.create_primary_key("problem_topics_pkey", "problem_topics", ["id", "problem_id", "topic_id"])
