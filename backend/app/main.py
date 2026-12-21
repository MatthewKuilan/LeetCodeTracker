from typing import Annotated

import os
import time
import traceback
from uuid import uuid4
import jwt
import bcrypt
from typing import Literal
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status, Cookie, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import and_, case, func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload
from datetime import datetime, timedelta, timezone

from app.database import get_db
from app.models import Problem, User, Topic, Note, UserProblemProgress
from app.observability import configure_logging, logger, request_id

configure_logging()

app = FastAPI()
app_environment = os.environ.get("APP_ENV", "development").lower()
if app_environment not in {"development", "production"}:
    raise RuntimeError("APP_ENV must be 'development' or 'production'.")
cookie_samesite = os.environ.get("COOKIE_SAMESITE", "lax").lower()
if cookie_samesite not in {"lax", "strict", "none"}:
    raise RuntimeError("COOKIE_SAMESITE must be 'lax', 'strict', or 'none'.")
cookie_secure = app_environment == "production" or cookie_samesite == "none"
frontend_origins = [
    origin.strip()
    for origin in os.environ.get("FRONTEND_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
frontend_origins = [origin.rstrip("/") for origin in frontend_origins]
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
    allow_credentials=True,
)
jwt_secret_key = os.environ.get("JWT_SECRET_KEY")
if not jwt_secret_key or len(jwt_secret_key.encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes of random secret data.")
dummy_password_hash = bcrypt.hashpw(os.urandom(32), bcrypt.gensalt())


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
            logger.error("request_failed", extra={
                "error_type": type(exc).__name__,
                "stack": [f"{frame.filename}:{frame.lineno}:{frame.name}" for frame in frames],
            })
            response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
        route = request.scope.get("route")
        response.headers["X-Request-ID"] = identifier
        logger.info("request_completed", extra={
            "method": request.method,
            "route": getattr(route, "path", "unmatched"),
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
        })
        return response
    finally:
        request_id.reset(token)

def create_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    
    if expires_delta is not None:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
                    to_encode,
                    jwt_secret_key, 
                    algorithm="HS256"
                )
    return encoded_jwt

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def validate_bcrypt_password_length(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be no longer than 72 UTF-8 bytes.")
    return password

# The JWT subject is a string; this helper validates it and returns the database ID.
def get_user_from_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token, 
            jwt_secret_key, 
            algorithms=["HS256"]
        )
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject.isdecimal():
            return None
        return int(subject)
    except (jwt.PyJWTError, ValueError):
        return None

# pydantic shcemas: python classes that define the shape and validation rules for the data sent to and returned 
#                   from the FastAPI endpoints, not DB tables, the sqlAlchemy models define the tables
class Token(BaseModel):
    token: str
    token_type: str

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_length(cls, value: str) -> str:
        return validate_bcrypt_password_length(value)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_length(cls, value: str) -> str:
        return validate_bcrypt_password_length(value)

class UserResponse(BaseModel):
    id: int
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class NoteCreate(BaseModel):
    content: str = Field(max_length=10000)

class NoteResponse(BaseModel):
    id: int
    content: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class LoginResponse(BaseModel):
    message: str

class TopicResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)

class ProblemResponse(BaseModel):
    id: int
    title: str
    difficulty: str
    is_solved: bool
    external_url: str
    topics: list[TopicResponse]

    # serialize from SQLAlchemy model attributes
    model_config = ConfigDict(from_attributes=True)

class ProblemPageResponse(BaseModel):
    items: list[ProblemResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)

class NoteUpdate(BaseModel):
    content: str = Field(max_length=10000)

class ProblemProgressUpdate(BaseModel):
    is_solved: bool

class ProblemProgressResponse(BaseModel):
    problem_id: int
    is_solved: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


def problem_response(problem: Problem, is_solved: bool) -> dict:
    """Build the API representation with the requesting user's solved state."""
    return {
        "id": problem.id,
        "title": problem.title,
        "difficulty": problem.difficulty,
        "is_solved": is_solved,
        "external_url": problem.external_url,
        "topics": problem.topics,
    }

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}

@app.post("/api/signup", response_model=UserResponse, status_code=201)
def create_user(
    user: UserCreate,
    db: Session = Depends(get_db),
):
    
    new_user = User(
        email=user.email,
        password_hash=hash_password(user.password),
    )

    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
        return new_user
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, 
            detail="A user with this email already exists"
            )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail="Database error occured"
            )

@app.post("/api/login", response_model=LoginResponse)
def login_user(
    user: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    existing_user = db.scalar(
        select(User).where(User.email == user.email)
    )

    if not existing_user:
        bcrypt.checkpw(user.password.encode("utf-8"), dummy_password_hash)
        logger.warning("authentication_failed")
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not bcrypt.checkpw(user.password.encode('utf-8'), existing_user.password_hash.encode('utf-8')):
        logger.warning("authentication_failed")
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    token_expires = timedelta(minutes=30)
    token = create_token(
        data={"sub": str(existing_user.id)}, expires_delta=token_expires
    )

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_samesite,
        max_age=1800,
        path="/"
    )

    return {"message": "Login successful"}

# Reusable dependency: validate the cookie and load the corresponding database user.
def get_current_user(
        access_token: Annotated[str | None, Cookie()] = None,
        db: Session = Depends(get_db)
    ) -> User:

    if access_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )
    user_id = get_user_from_token(access_token)

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    
    current_user = db.scalar(select(User).where(User.id == user_id))
    
    if current_user is None:
        raise HTTPException(status_code=401, detail="User ID not found")
   
    return current_user

# Return the authenticated user's public profile for frontend session checks.
@app.get("/api/me", response_model=UserResponse)
def verify_session(current_user: User = Depends(get_current_user)):
    return current_user

@app.post("/api/logout", status_code=200)
def logout_user(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_samesite,
    )
    return {"message": "Logged out"}

# db.scalars returns an unpacked object, otherwise it would return a tuple we would need to unpack 
# used by topicBar component
@app.get("/api/topics", response_model=list[TopicResponse])
def list_topics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Topic).order_by(Topic.name)).all()

@app.get("/api/problems", response_model=ProblemPageResponse)
def list_problems(
    topic: str | None = None,
    difficulty: Literal["Easy", "Medium", "Hard"] | None = None,
    q: str | None = Query(default=None, min_length=1, max_length=100),
    sort_by: Literal["title", "difficulty"] = "title", 
    sort_order: Literal["asc", "desc"] = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filters = []
    
    if topic:
        filters.append(Problem.topics.any(Topic.name == topic))
    if difficulty:
        filters.append(Problem.difficulty == difficulty)
    if q:
        filters.append(Problem.title.icontains(q, autoescape=True))

    total = db.scalar(select(func.count(Problem.id)).where(*filters)) or 0
    if (page - 1) * page_size >= total:
        return {"items": [], "total": total, "page": page, "page_size": page_size}
    sort_column = Problem.title if sort_by == "title" else Problem.difficulty
    if sort_by == "difficulty":
        difficulty_order = {"Easy": 1, "Medium": 2, "Hard": 3}
        ordering = (
            case(difficulty_order, value=Problem.difficulty)
            if sort_order == "asc"
            else case(difficulty_order, value=Problem.difficulty).desc()
        )
    else:
        ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()
    statement = (
        select(
            Problem,
            func.coalesce(UserProblemProgress.is_solved, False).label("is_solved"),
        )
        .outerjoin(
            UserProblemProgress,
            and_(
                UserProblemProgress.problem_id == Problem.id,
                UserProblemProgress.user_id == current_user.id,
            ),
        )
        .where(*filters)
        .options(selectinload(Problem.topics))
        .order_by(ordering, Problem.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.execute(statement).all()
    return {
        "items": [problem_response(problem, is_solved) for problem, is_solved in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/problems/{problem_id}", response_model=ProblemResponse)
def get_problem(
    problem_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))
    if not problem:
        raise HTTPException(
            status_code=404,
            detail="Problem not found",
        )
    is_solved = db.scalar(
        select(UserProblemProgress.is_solved).where(
            UserProblemProgress.problem_id == problem_id,
            UserProblemProgress.user_id == current_user.id,
        )
    ) or False
    return problem_response(problem, is_solved)


@app.put(
    "/api/problems/{problem_id}/progress",
    response_model=ProblemProgressResponse,
)
def update_problem_progress(
    problem_id: int,
    progress_data: ProblemProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    progress = db.get(UserProblemProgress, (current_user.id, problem_id))
    if progress is None:
        progress = UserProblemProgress(
            user_id=current_user.id,
            problem_id=problem_id,
            is_solved=progress_data.is_solved,
        )
        db.add(progress)
    else:
        progress.is_solved = progress_data.is_solved

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Progress changed concurrently; retry the update.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(status_code=500, detail="Database error") from exc

    db.refresh(progress)
    return progress

# should just return a single note if it exists
@app.get(
    "/api/problems/{problem_id}/notes", 
    response_model=NoteResponse | None,
)
def get_notes(
    problem_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Note | None:
    problem = db.scalar(
        select(Problem).where(Problem.id == problem_id)
    )

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )

    return note

# needs to verify the problem exists
@app.post(
    "/api/problems/{problem_id}/notes", 
    response_model=NoteResponse,
    status_code=201
)
def create_problem_note(
    problem_id: int,
    note_data: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    problem = db.scalar(
        select(Problem).where(Problem.id == problem_id)
    )

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    existing_note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )
    if existing_note is not None:
        raise HTTPException(status_code=409, detail="A note already exists for this problem")

    note = Note(
        content=note_data.content,
        user_id=current_user.id,
        problem_id=problem_id,
    )
    db.add(note)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A note already exists for this problem",
        ) from exc
    db.refresh(note)

    return note

@app.put(
    "/api/problems/{problem_id}/notes",
    response_model=NoteResponse
)
def update_problem_note(
    problem_id: int,
    note_content: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    problem = db.scalar(
        select(Problem).where(Problem.id == problem_id)
    )

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem does not exist")

    note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id
        )
    )

    if note is None:
        raise HTTPException(status_code=404, detail="Note does not exist")

    if "content" in note_content.model_dump():
        note.content = note_content.content

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(
            status_code=500, 
            detail="Internal server error"
            ) from exc
    db.refresh(note)

    return note

# needs to verify the problem exists
@app.delete(
    "/api/problems/{problem_id}/notes",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_problem_note(
    problem_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    problem = db.scalar(
        select(Problem).where(Problem.id == problem_id)
    )

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem does not exist")

    note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")

    db.delete(note)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
            ) from exc
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)
