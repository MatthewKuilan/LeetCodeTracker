from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.database import engine


def test_topic_migration_preserves_unique_relationships(migrated_database):
    schema = f"migration_test_{uuid4().hex}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
            connection.execute(text(f"SET LOCAL search_path TO {schema}"))
            config.attributes["connection"] = connection
            command.upgrade(config, "20261217_normalize_user_email")
            connection.execute(
                text("""
                INSERT INTO problems (id, title, difficulty, external_url)
                VALUES (1, 'Two Sum', 'Easy', 'https://leetcode.com/problems/two-sum/')
            """)
            )
            connection.execute(text("INSERT INTO topics (id, name) VALUES (1, 'Array')"))
            connection.execute(
                text("""
                INSERT INTO problem_topics (id, problem_id, topic_id)
                VALUES (1, 1, 1), (2, 1, 1)
            """)
            )
            command.upgrade(config, "head")
            assert connection.scalar(text("SELECT count(*) FROM problem_topics")) == 1
            assert {
                column["name"] for column in inspect(connection).get_columns("problem_topics")
            } == {
                "problem_id",
                "topic_id",
            }
            command.downgrade(config, "20261217_normalize_user_email")
            assert connection.scalar(text("SELECT count(*) FROM problem_topics")) == 1
        finally:
            transaction.rollback()
