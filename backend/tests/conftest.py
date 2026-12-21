import os

import pytest
from sqlalchemy.engine import make_url

database_url = os.environ.get("TEST_DATABASE_URL")
if not database_url or not (make_url(database_url).database or "").endswith("_test"):
    pytest.exit("Set TEST_DATABASE_URL to an isolated PostgreSQL database ending in _test.")
if make_url(database_url).get_backend_name() != "postgresql":
    pytest.exit("Integration tests require PostgreSQL.")

os.environ["DATABASE_URL"] = database_url
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-01234567890123456789"
os.environ["APP_ENV"] = "development"
os.environ["COOKIE_SAMESITE"] = "lax"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import engine, get_db, run_migrations  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    run_migrations()


@pytest.fixture
def db(migrated_database):
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def catalog(db):
    from app.models import Problem, ProblemTopics, Topic

    topic = Topic(name="Array")
    first = Problem(
        title="Two Sum", difficulty="Easy", external_url="https://leetcode.com/problems/two-sum/"
    )
    second = Problem(
        title="Three Sum", difficulty="Medium", external_url="https://leetcode.com/problems/3sum/"
    )
    db.add_all([topic, first, second])
    db.flush()
    db.add_all(
        [
            ProblemTopics(problem_id=first.id, topic_id=topic.id),
            ProblemTopics(problem_id=second.id, topic_id=topic.id),
        ]
    )
    db.commit()
    return first.id, second.id
