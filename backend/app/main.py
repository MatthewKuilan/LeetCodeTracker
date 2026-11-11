from contextlib import asynccontextmanager
from typing import Annotated

import os
import jwt
import bcrypt
from typing import Literal
from fastapi import Depends, FastAPI, HTTPException, Response, status, Cookie, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from app.database import Base, engine, get_db
from app.models import Problem, User, Topic

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True, 
)
jwt_secret_key = os.environ.get("JWT_SECRET_KEY")

def create_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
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

# might change the subject to id instead of email, but for now, email is fine, add actual secret key to config file or env variable
def get_user_from_token(token: str):
    try:
        payload = jwt.decode(
            token, 
            jwt_secret_key, 
            algorithms=["HS256"]
        )
        email = payload.get("sub")
        if email is None:
            return None
        return email
    except jwt.PyJWTError:
        return None

# might change the subject to id instead of email, but for now, email is fine
def get_current_user(
        access_token: Annotated[str | None, Cookie()] = None,
        db: Session = Depends(get_db)
    ):

    if access_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )
    user = get_user_from_token(access_token)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    return db.scalar(select(User).where(User.email == user))

class Token(BaseModel):
    token: str
    token_type: str

class UserCreate(BaseModel):
    email: str
    password: str

class UserCreationResponse(BaseModel):
    id: int
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class UserLogin(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    message: str

class TopicResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)

class ProblemCreate(BaseModel):
    title: str
    difficulty: str
    external_url: str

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

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}

@app.post("/api/signup", response_model=UserCreationResponse, status_code=201)
def create_user(
    user: UserCreate,
    db: Session = Depends(get_db),
):
    new_user = User(
        email=user.email,
        password_hash=hash_password(user.password),
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user

# might change the subject of the token to id instead of email, but for now, email is fine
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
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not bcrypt.checkpw(user.password.encode('utf-8'), existing_user.password_hash.encode('utf-8')):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    token_expires = timedelta(minutes=30)
    token = create_token(
        data={"sub": existing_user.email}, expires_delta=token_expires
    )

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=1800,
        path="/"
    )

    return {"message": "Login successful"}

@app.post("/api/logout", status_code=200)
def logout_user(response: Response):
    response.delete_cookie(key="access_token", path="/")  

# db.scalars returns an unpacked object, otherwise it would return a tuple we would need to unpack 
@app.get("/api/topics", response_model=list[TopicResponse])
def list_topics(db: Session = Depends(get_db)):
    return db.scalars(select(Topic).order_by(Topic.name)).all()

# replace limit with pagination
@app.get("/api/problems", response_model=ProblemPageResponse)
def list_problems(
    topic: str | None = None,
    difficulty: Literal["Easy", "Medium", "Hard"] | None = None,
    q: str | None = Query(default=None, min_length=1, max_length=100),
    sort_by: Literal["title", "difficulty"] = "title", 
    sort_order: Literal["asc", "desc"] = "asc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db)
):
    filters = []
    
    if topic:
        filters.append(Problem.topics.any(Topic.name == topic))
    if difficulty:
        filters.append(Problem.difficulty == difficulty)
    if q:
        filters.append(Problem.title.ilike(f"%{q}%"))

    total = db.scalar(select(func.count(Problem.id)).where(*filters)) or 0
    sort_column = Problem.title if sort_by == "title" else Problem.difficulty
    ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()
    statement = (
        select(Problem)
        .where(*filters)
        .order_by(ordering, Problem.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": db.scalars(statement).all(),
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/problems/{problem_id}", response_model=ProblemResponse)
def get_problem(problem_id: int, db: Session = Depends(get_db)):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))
    if not problem:
        raise HTTPException(
            status_code=404,
            detail="Problem not found",
        )
    return problem

@app.post(
    "/api/problems",
    response_model=ProblemResponse,
    status_code=201,
)
def create_problem(
    problem:ProblemCreate,
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Problem).where(Problem.title == problem.title)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Problem with this title already exists",
        )

    new_problem = Problem(
        title=problem.title,
        difficulty=problem.difficulty,
        external_url=problem.external_url
    )

    db.add(new_problem)
    db.commit()
    db.refresh(new_problem)

    return new_problem
