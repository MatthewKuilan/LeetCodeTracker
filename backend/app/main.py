from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyCookie, OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import jwt
import bcrypt

from app.database import Base, engine, get_db
from app.models import Problem, User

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
)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, "your_secret_key", algorithm="HS256")
    return encoded_jwt

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

class Token(BaseModel):
    access_token: str
    token_type: str

class UserCreate(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ProblemCreate(BaseModel):
    title: str
    difficulty: str

class ProblemResponse(BaseModel):
    id: int
    is_solved: bool

    model_config = ConfigDict(from_attributes=True)

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}

@app.post("/api/users", response_model=UserResponse, status_code=201)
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

@app.post("/api/login", response_model=Token)
def login_user(
    user: UserCreate,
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

    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(
        data={"sub": existing_user.email}, expires_delta=access_token_expires
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=1800,
        path="/"
    )

    return {"login": "success", "access_token": access_token, "token_type": "bearer"}

@app.post("/api/logout", status_code=200)
def logout_user(response: Response):
    response.delete_cookie(key="access_token", path="/")  



@app.get("/api/problems", response_model=list[ProblemResponse])
def list_problems(db: Session = Depends(get_db)):
    return db.scalars(select(Problem).order_by(Problem.id)).all()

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
    )

    db.add(new_problem)
    db.commit()
    db.refresh(new_problem)

    return new_problem