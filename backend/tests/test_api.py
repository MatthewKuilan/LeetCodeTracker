import logging
from datetime import timedelta
from io import StringIO

from fastapi.testclient import TestClient
from sqlalchemy import event

from app import main
from app.database import engine
from app.models import Problem, Topic
from app.observability import JsonFormatter, logger
from app.services.auth import create_token

PASSWORD = "a-long-test-password"


def sign_in(client, email):
    credentials = {"email": email, "password": PASSWORD}
    assert client.post("/api/signup", json=credentials).status_code == 201
    assert client.post("/api/login", json=credentials).status_code == 200


def test_authentication_and_expiration(client):
    credentials = {"email": "Alice@example.com", "password": PASSWORD}
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/signup", json=credentials).status_code == 201
    assert (
        client.post("/api/signup", json={**credentials, "email": "alice@example.com"}).status_code
        == 409
    )
    assert (
        client.post("/api/login", json={**credentials, "password": "incorrect"}).status_code == 401
    )
    assert client.post("/api/login", json=credentials).status_code == 200
    user = client.get("/api/me").json()
    assert user["email"] == "alice@example.com"
    expired = create_token({"sub": str(user["id"])}, timedelta(seconds=-1))
    client.cookies.clear()
    client.cookies.set("access_token", expired)
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/logout").status_code == 200


def test_notes_and_progress_are_owned_by_user(client, catalog):
    problem_id, _ = catalog
    sign_in(client, "alice@example.com")
    notes = f"/api/problems/{problem_id}/notes"
    progress = f"/api/problems/{problem_id}/progress"
    assert client.post(notes, json={"content": "Private note"}).status_code == 201
    assert client.put(progress, json={"is_solved": True}).status_code == 200

    with TestClient(main.app) as other:
        sign_in(other, "bob@example.com")
        assert other.get(notes).json() is None
        assert other.put(notes, json={"content": "Overwrite"}).status_code == 404
        assert other.delete(notes).status_code == 404
        assert other.get(f"/api/problems/{problem_id}").json()["is_solved"] is False

    assert client.get(notes).json()["content"] == "Private note"
    assert client.put(notes, json={"content": "Updated"}).status_code == 200
    assert client.put(notes, json={"content": "x" * 10001}).status_code == 422
    assert client.delete(notes).status_code == 204
    assert client.get(notes).json() is None


def test_catalog_filter_sort_and_pagination(client, catalog):
    sign_in(client, "alice@example.com")
    result = client.get(
        "/api/problems", params={"topic": "Array", "sort_by": "difficulty", "page_size": 1}
    )
    assert result.status_code == 200
    assert result.json()["total"] == 2
    assert result.json()["items"][0]["title"] == "Two Sum"
    second = client.get("/api/problems", params={"page": 2, "page_size": 1}).json()
    assert second["items"][0]["title"] == "Two Sum"
    filtered = client.get("/api/problems", params={"difficulty": "Medium", "q": "Three"}).json()
    assert [item["title"] for item in filtered["items"]] == ["Three Sum"]
    assert client.get("/api/problems", params={"q": "%"}).json()["total"] == 0
    assert client.get("/api/problems", params={"page": 10**20}).json()["items"] == []


def test_catalog_search_matches_titles_and_topics(client, catalog, db):
    first_id, _ = catalog
    greedy = Topic(name="Greedy")
    first = db.get(Problem, first_id)
    first.topics.append(greedy)
    both = Problem(
        title="Greedy Schedule",
        difficulty="Hard",
        external_url="https://leetcode.com/problems/greedy-schedule/",
        topics=[greedy],
    )
    title_only = Problem(
        title="Greedy Choices",
        difficulty="Medium",
        external_url="https://leetcode.com/problems/greedy-choices/",
    )
    db.add_all([both, title_only])
    db.commit()
    sign_in(client, "alice@example.com")

    result = client.get("/api/problems", params={"q": "gReEd"}).json()
    assert result["total"] == 3
    assert {item["title"] for item in result["items"]} == {
        "Two Sum",
        "Greedy Schedule",
        "Greedy Choices",
    }
    filtered = client.get(
        "/api/problems", params={"q": "greedy", "topic": "Array", "difficulty": "Easy"}
    ).json()
    assert [item["id"] for item in filtered["items"]] == [first_id]
    assert client.get("/api/problems", params={"q": "%"}).json()["total"] == 0


def test_catalog_loads_topics_in_a_bounded_number_of_queries(client, catalog):
    sign_in(client, "alice@example.com")
    selects = []

    def count_selects(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            selects.append(statement)

    event.listen(engine, "before_cursor_execute", count_selects)
    try:
        assert client.get("/api/problems").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", count_selects)
    # Authentication, count, page, and one query for all topics.
    assert len(selects) <= 4


def test_production_rejects_untrusted_write_origins(client, monkeypatch):
    monkeypatch.setattr(main, "app_environment", "production")
    monkeypatch.setattr(main, "frontend_origins", ["https://app.example"])
    credentials = {"email": "alice@example.com", "password": PASSWORD}
    assert client.post("/api/signup", json=credentials).status_code == 403
    assert (
        client.post(
            "/api/signup", json=credentials, headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/signup", json=credentials, headers={"Origin": "https://app.example"}
        ).status_code
        == 201
    )


def test_request_logging_omits_credentials(client):
    output = StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    try:
        response = client.post(
            "/api/login", json={"email": "private@example.com", "password": "secret-password"}
        )
    finally:
        logger.removeHandler(handler)
    assert response.status_code == 401
    assert len(response.headers["X-Request-ID"]) == 32
    assert "authentication_failed" in output.getvalue()
    assert response.headers["X-Request-ID"] in output.getvalue()
    assert "private@example.com" not in output.getvalue()
    assert "secret-password" not in output.getvalue()
