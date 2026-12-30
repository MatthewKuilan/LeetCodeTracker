from sqlalchemy import func, inspect, select

from app.models import ProgressEvent


def sign_in(client, email):
    credentials = {"email": email, "password": "a-long-test-password"}
    assert client.post("/api/signup", json=credentials).status_code == 201
    assert client.post("/api/login", json=credentials).status_code == 200


def test_dashboard_counts_and_activity_are_scoped(client, catalog, db):
    first, second = catalog
    sign_in(client, "alice@example.com")
    assert client.get("/api/dashboard/me").json()["total_solved"] == 0
    for solved in (True, True, False, True):
        assert (
            client.put(f"/api/problems/{first}/progress", json={"is_solved": solved}).status_code
            == 200
        )
    assert db.scalar(select(func.count()).select_from(ProgressEvent)) == 3
    personal = client.get("/api/dashboard/me").json()
    assert personal["total_solved"] == 1
    assert personal["by_difficulty"] == {"Easy": 1, "Medium": 0, "Hard": 0}
    assert personal["by_topic"] == [{"name": "Array", "solved": 1}]
    assert personal["recent_solves"][0]["problem_id"] == first
    assert sum(day["solves"] for day in personal["activity"]) == 2

    sign_in(client, "bob@example.com")
    assert client.get("/api/dashboard/me").json()["total_solved"] == 0
    for problem_id in (first, second):
        assert (
            client.put(f"/api/problems/{problem_id}/progress", json={"is_solved": True}).status_code
            == 200
        )
    community = client.get("/api/dashboard/community").json()
    assert community["total_users"] == 2
    assert community["total_solves"] == 3
    assert community["unique_problems_solved"] == 2
    assert community["popular_problems"][0]["problem_id"] == first
    assert community["popular_problems"][0]["solvers"] == 2
    assert community["popular_topics"] == [{"name": "Array", "solved": 3}]


def test_progress_event_table_exists_after_migrations(db):
    assert "progress_events" in inspect(db.connection()).get_table_names()
