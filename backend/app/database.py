import asyncio
import os
from pathlib import Path

from anyio import CancelScope
from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is not set.")

DB_POOL_SIZE = 5
DB_MAX_OVERFLOW = 10
DB_ADMISSION_TIMEOUT = 30

engine = create_engine(
    DATABASE_URL,
    hide_parameters=True,
    pool_pre_ping=True,
    pool_size=DB_POOL_SIZE,
    max_overflow=DB_MAX_OVERFLOW,
)

Session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def run_migrations() -> None:
    """Apply the Alembic schema revisions explicitly (for deploy or seed commands)."""
    from alembic import command
    from alembic.config import Config

    config = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"].replace("%", "%%"))
    command.upgrade(config, "head")


async def get_db(request: Request):
    # Wait asynchronously before entering a synchronous endpoint or dependency.
    # This prevents thread-pool workers from all waiting for DB connections
    # while requests holding those connections still need a worker to finish.
    slots = request.app.state.db_slots
    try:
        await asyncio.wait_for(slots.acquire(), timeout=DB_ADMISSION_TIMEOUT)
    except TimeoutError as exc:
        raise HTTPException(
            status_code=503, detail="Database capacity temporarily unavailable"
        ) from exc
    try:
        db = Session_local()
        try:
            yield db
        finally:
            with CancelScope(shield=True):
                await run_in_threadpool(db.close)
    finally:
        slots.release()
