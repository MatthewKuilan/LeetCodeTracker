from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Problem, ProgressEvent, Topic, User, UserProblemProgress
from app.observability import logger
from app.schemas.problems import (
    ProblemPageResponse,
    ProblemProgressResponse,
    ProblemProgressUpdate,
    ProblemResponse,
    TopicResponse,
)
from app.services.auth import get_current_user

router = APIRouter()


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


@router.get("/api/topics", response_model=list[TopicResponse])
def list_topics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Topic).order_by(Topic.name)).all()


@router.get("/api/problems", response_model=ProblemPageResponse)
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
        filters.append(
            or_(
                Problem.title.icontains(q, autoescape=True),
                Problem.topics.any(Topic.name.icontains(q, autoescape=True)),
            )
        )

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


@router.get("/api/problems/{problem_id}", response_model=ProblemResponse)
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
    is_solved = (
        db.scalar(
            select(UserProblemProgress.is_solved).where(
                UserProblemProgress.problem_id == problem_id,
                UserProblemProgress.user_id == current_user.id,
            )
        )
        or False
    )
    return problem_response(problem, is_solved)


@router.put(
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

    progress = db.scalar(
        select(UserProblemProgress)
        .where(
            UserProblemProgress.user_id == current_user.id,
            UserProblemProgress.problem_id == problem_id,
        )
        .with_for_update()
    )
    changed = (progress.is_solved if progress is not None else False) != progress_data.is_solved
    if progress is None:
        progress = UserProblemProgress(
            user_id=current_user.id,
            problem_id=problem_id,
            is_solved=progress_data.is_solved,
        )
        db.add(progress)
    else:
        progress.is_solved = progress_data.is_solved

    if changed:
        db.add(
            ProgressEvent(
                user_id=current_user.id,
                problem_id=problem_id,
                is_solved=progress_data.is_solved,
            )
        )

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
