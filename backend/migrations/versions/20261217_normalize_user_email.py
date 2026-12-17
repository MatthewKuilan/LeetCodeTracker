"""Normalize stored email addresses and enforce case-insensitive uniqueness.

Revision ID: 20261217_normalize_user_email
Revises: 20261216_remove_problem_solved
"""

from alembic import op
import sqlalchemy as sa


revision = "20261217_normalize_user_email"
down_revision = "20261216_remove_problem_solved"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text(
            "SELECT lower(trim(email)) FROM users "
            "GROUP BY lower(trim(email)) HAVING count(*) > 1 LIMIT 1"
        )
    ).first()
    if duplicates:
        raise RuntimeError(
            "Cannot normalize user emails: case-insensitive duplicates exist. "
            "Resolve the duplicate accounts and retry the migration."
        )
    op.execute(sa.text("UPDATE users SET email = lower(trim(email))"))
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)


def downgrade() -> None:
    op.drop_index("uq_users_email_lower", table_name="users")
