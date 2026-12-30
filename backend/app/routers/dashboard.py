from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Problem, ProblemTopics, ProgressEvent, Topic, User, UserProblemProgress
from app.schemas.dashboard import (
    CommunityDashboard,
    DailyActivity,
    DifficultyCounts,
    PersonalDashboard,
    PopularProblem,
    RecentSolve,
    TopicCount,
)
from app.services.auth import get_current_user

router = APIRouter(prefix="/api/dashboard")


def topic_counts(db: Session, user_id: int | None, limit: int) -> list[TopicCount]:
    count = func.count(UserProblemProgress.problem_id)
    statement = (
        select(Topic.name, count)
        .select_from(UserProblemProgress)
        .join(ProblemTopics, ProblemTopics.problem_id == UserProblemProgress.problem_id)
        .join(Topic, Topic.id == ProblemTopics.topic_id)
        .where(UserProblemProgress.is_solved.is_(True))
        .group_by(Topic.id, Topic.name)
        .order_by(count.desc(), Topic.name.asc())
        .limit(limit)
    )
    if user_id is not None:
        statement = statement.where(UserProblemProgress.user_id == user_id)
    return [TopicCount(name=name, solved=solved) for name, solved in db.execute(statement)]


@router.get("/me", response_model=PersonalDashboard)
def personal_dashboard(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.execute(
        select(Problem.difficulty, func.count())
        .select_from(UserProblemProgress)
        .join(Problem, Problem.id == UserProblemProgress.problem_id)
        .where(
            UserProblemProgress.user_id == current_user.id, UserProblemProgress.is_solved.is_(True)
        )
        .group_by(Problem.difficulty)
    ).all()
    counts = dict(rows)
    recent = db.execute(
        select(Problem.id, Problem.title, UserProblemProgress.updated_at)
        .join(UserProblemProgress, UserProblemProgress.problem_id == Problem.id)
        .where(
            UserProblemProgress.user_id == current_user.id, UserProblemProgress.is_solved.is_(True)
        )
        .order_by(UserProblemProgress.updated_at.desc(), Problem.id.asc())
        .limit(5)
    ).all()
    start_day = datetime.now(timezone.utc).date() - timedelta(days=364)
    start = datetime.combine(start_day, time.min, tzinfo=timezone.utc)
    day = cast(func.timezone("UTC", ProgressEvent.occurred_at), Date)
    activity = db.execute(
        select(day, func.count())
        .where(
            ProgressEvent.user_id == current_user.id,
            ProgressEvent.is_solved.is_(True),
            ProgressEvent.occurred_at >= start,
        )
        .group_by(day)
        .order_by(day)
    ).all()
    return PersonalDashboard(
        total_solved=sum(counts.values()),
        by_difficulty=DifficultyCounts(**counts),
        by_topic=topic_counts(db, current_user.id, 8),
        recent_solves=[
            RecentSolve(problem_id=id_, title=title, solved_at=updated)
            for id_, title, updated in recent
        ],
        activity=[DailyActivity(day=day_, solves=count) for day_, count in activity],
    )


@router.get("/community", response_model=CommunityDashboard)
def community_dashboard(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    totals = db.execute(
        select(
            func.count(),
            func.count(func.distinct(UserProblemProgress.problem_id)),
        )
        .select_from(UserProblemProgress)
        .where(UserProblemProgress.is_solved.is_(True))
    ).one()
    solvers = func.count(UserProblemProgress.user_id)
    popular = db.execute(
        select(Problem.id, Problem.title, solvers)
        .join(UserProblemProgress, UserProblemProgress.problem_id == Problem.id)
        .where(UserProblemProgress.is_solved.is_(True))
        .group_by(Problem.id, Problem.title)
        .order_by(solvers.desc(), Problem.title.asc(), Problem.id.asc())
        .limit(5)
    ).all()
    return CommunityDashboard(
        total_users=db.scalar(select(func.count()).select_from(User)) or 0,
        total_solves=totals[0],
        unique_problems_solved=totals[1],
        popular_problems=[
            PopularProblem(problem_id=id_, title=title, solvers=count)
            for id_, title, count in popular
        ],
        popular_topics=topic_counts(db, None, 5),
    )
