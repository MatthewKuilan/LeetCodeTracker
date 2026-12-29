import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app import database


def test_database_slots_wait_without_blocking_and_release(monkeypatch):
    closed = []

    class FakeSession:
        def close(self):
            closed.append(self)

    monkeypatch.setattr(database, "Session_local", FakeSession)

    async def check():
        request = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(db_slots=asyncio.Semaphore(1)))
        )
        first = database.get_db(request)
        second = database.get_db(request)
        await anext(first)
        waiting = asyncio.create_task(anext(second))
        await asyncio.sleep(0.01)
        assert not waiting.done()
        await first.aclose()
        await asyncio.wait_for(waiting, timeout=1)
        await second.aclose()
        assert len(closed) == 2
        assert not request.app.state.db_slots.locked()

    asyncio.run(check())


def test_database_slot_timeout_returns_503(monkeypatch):
    monkeypatch.setattr(database, "DB_ADMISSION_TIMEOUT", 0.01)

    async def check():
        request = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(db_slots=asyncio.Semaphore(0)))
        )
        session = database.get_db(request)
        with pytest.raises(HTTPException) as error:
            await anext(session)
        assert error.value.status_code == 503

    asyncio.run(check())
