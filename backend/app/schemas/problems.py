from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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


class ProblemProgressUpdate(BaseModel):
    is_solved: bool


class ProblemProgressResponse(BaseModel):
    problem_id: int
    is_solved: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
