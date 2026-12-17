"""Remove the catalog-wide solved flag and ensure per-user progress exists.

Revision ID: 20261216_remove_problem_solved
Revises: 20261215_initial_schema
"""

from alembic import op
import sqlalchemy as sa


revision = "20261216_remove_problem_solved"
down_revision = "20261215_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "user_problem_progress" not in tables:
        op.create_table(
            "user_problem_progress",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("problem_id", sa.Integer(), nullable=False),
            sa.Column("is_solved", sa.Boolean(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["problem_id"], ["problems.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("user_id", "problem_id"),
        )

    if "problems" in tables:
        problem_columns = {
            column["name"] for column in inspector.get_columns("problems")
        }
        if "is_solved" in problem_columns:
            if "users" in tables and sa.inspect(bind).has_table("user_problem_progress"):
                # The old catalog flag had no owner, so keep each solved value
                # visible to existing accounts when converting to user state.
                op.execute(
                    sa.text(
                        """
                        INSERT INTO user_problem_progress (user_id, problem_id, is_solved, updated_at)
                        SELECT users.id, problems.id, TRUE, CURRENT_TIMESTAMP
                        FROM users CROSS JOIN problems
                        WHERE problems.is_solved IS TRUE
                        ON CONFLICT (user_id, problem_id) DO NOTHING
                        """
                    )
                )
            op.drop_column("problems", "is_solved")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "problems" in tables:
        problem_columns = {
            column["name"] for column in inspector.get_columns("problems")
        }
        if "is_solved" not in problem_columns:
            op.add_column(
                "problems",
                sa.Column(
                    "is_solved",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.false(),
                ),
            )
            op.alter_column("problems", "is_solved", server_default=None)

    if "user_problem_progress" in tables:
        op.execute(
            sa.text(
                """
                UPDATE problems
                SET is_solved = EXISTS (
                    SELECT 1 FROM user_problem_progress
                    WHERE user_problem_progress.problem_id = problems.id
                      AND user_problem_progress.is_solved IS TRUE
                )
                """
            )
        )
        op.drop_table("user_problem_progress")
