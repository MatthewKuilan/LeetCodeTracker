from datetime import datetime, timezone

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)

    problems: Mapped[list["Problem"]] = relationship(
        secondary="problem_topics",
        back_populates="topics",
    )


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), unique=True)
    difficulty: Mapped[str] = mapped_column(String(20))
    external_url: Mapped[str] = mapped_column(String(200))
    is_solved: Mapped[bool] = mapped_column(Boolean, default=False)

    topics: Mapped[list[Topic]] = relationship(
        secondary="problem_topics",
        back_populates="problems",
    )


class ProblemTopics(Base):
    __tablename__ = "problem_topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id"),
        primary_key=True,
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id"),
        primary_key=True,
    )
