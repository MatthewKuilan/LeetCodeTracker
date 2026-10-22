from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Problem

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