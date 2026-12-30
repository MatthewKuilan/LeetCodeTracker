import asyncio
import time
import traceback
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import app_environment, frontend_origins
from app.database import DB_MAX_OVERFLOW, DB_POOL_SIZE, get_db
from app.observability import configure_logging, logger, request_id
from app.routers import auth, dashboard, notes, problems

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db_slots = asyncio.Semaphore(DB_POOL_SIZE + DB_MAX_OVERFLOW)
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
    allow_credentials=True,
)


@app.middleware("http")
async def validate_request_origin(request: Request, call_next):
    if app_environment == "production" and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if origin not in frontend_origins:
            return JSONResponse(status_code=403, content={"detail": "Untrusted request origin."})
    return await call_next(request)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    identifier = uuid4().hex
    token = request_id.set(identifier)
    start = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception as exc:
            # Exception messages and SQL parameters can contain private data.
            frames = traceback.extract_tb(exc.__traceback__)
            logger.error(
                "request_failed",
                extra={
                    "error_type": type(exc).__name__,
                    "stack": [f"{frame.filename}:{frame.lineno}:{frame.name}" for frame in frames],
                },
            )
            response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
        route = request.scope.get("route")
        response.headers["X-Request-ID"] = identifier
        logger.info(
            "request_completed",
            extra={
                "method": request.method,
                "route": getattr(route, "path", "unmatched"),
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            },
        )
        return response
    finally:
        request_id.reset(token)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}


app.include_router(auth.router)
app.include_router(problems.router)
app.include_router(notes.router)
app.include_router(dashboard.router)
