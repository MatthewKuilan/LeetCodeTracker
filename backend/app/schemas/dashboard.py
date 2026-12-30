from datetime import date, datetime

from pydantic import BaseModel


class DifficultyCounts(BaseModel):
    Easy: int = 0
    Medium: int = 0
    Hard: int = 0


class TopicCount(BaseModel):
    name: str
    solved: int


class RecentSolve(BaseModel):
    problem_id: int
    title: str
    solved_at: datetime


class DailyActivity(BaseModel):
    day: date
    solves: int


class PersonalDashboard(BaseModel):
    total_solved: int
    by_difficulty: DifficultyCounts
    by_topic: list[TopicCount]
    recent_solves: list[RecentSolve]
    activity: list[DailyActivity]


class PopularProblem(BaseModel):
    problem_id: int
    title: str
    solvers: int


class CommunityDashboard(BaseModel):
    total_users: int
    total_solves: int
    unique_problems_solved: int
    popular_problems: list[PopularProblem]
    popular_topics: list[TopicCount]
