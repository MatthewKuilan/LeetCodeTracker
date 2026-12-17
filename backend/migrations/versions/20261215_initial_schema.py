"""Create the original application schema before later data migrations.

Revision ID: 20261215_initial_schema
Revises:
"""

from alembic import op
import sqlalchemy as sa


revision = "20261215_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    if not sa.inspect(bind).has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(200), nullable=False, unique=True),
            sa.Column("password_hash", sa.String(200), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not sa.inspect(bind).has_table("topics"):
        op.create_table(
            "topics",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(200), nullable=False, unique=True),
        )
        op.create_index("ix_topics_name", "topics", ["name"], unique=False)
    if not sa.inspect(bind).has_table("problems"):
        op.create_table(
            "problems",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(200), nullable=False, unique=True),
            sa.Column("difficulty", sa.String(20), nullable=False),
            sa.Column("external_url", sa.String(200), nullable=False),
            sa.Column("is_solved", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if not sa.inspect(bind).has_table("problem_topics"):
        op.create_table(
            "problem_topics",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("problem_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(["problem_id"], ["problems.id"]),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"]),
            sa.PrimaryKeyConstraint("id", "problem_id", "topic_id"),
        )
    if not sa.inspect(bind).has_table("notes"):
        op.create_table(
            "notes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("content", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("problem_id", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["problem_id"], ["problems.id"]),
            sa.UniqueConstraint("user_id", "problem_id", name="uq_user_problem_note"),
        )


def downgrade() -> None:
    # This idempotent baseline may adopt tables that predate Alembic. Dropping
    # them here could destroy an existing installation during a downgrade.
    pass
