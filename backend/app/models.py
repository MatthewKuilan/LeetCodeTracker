from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index("uq_users_email_lower", text("lower(email)"), unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

    notes: Mapped[list["Note"]] = relationship(back_populates="user", cascade="all, delete-orphan")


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

    topics: Mapped[list[Topic]] = relationship(
        secondary="problem_topics",
        back_populates="problems",
    )

    notes: Mapped[list["Note"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan"
    )


class ProblemTopics(Base):
    __tablename__ = "problem_topics"

    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id"),
        primary_key=True,
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id"),
        primary_key=True,
        index=True,
    )


"""
CLASS AND TABLE
ORM (Object Relational Mapping) interact with relational DB using standard object oriented code instead of raw sql
class Note(Base) defines a sqlalchemy model. (a model is a python class that maps directly to a table in a relational DB, enabling CRUD operations using standard python objects instead of writing raw sql)
Base is the shared base class from which sqlalchemy learns which python classes map to database tables
__tablename__ = 'notes' sets the name of the db table

TABLE CONSTRAINT
__table_args__ holds table level settings and constraints
uniqueconstraint() prevents the same user from having more than one note for the same problem
the constraint applies to the pair of values. different users can still each have a note for the same problem

DATABASE COLUMNS
in Mapped[type] = mapped_column(...), Mapped[type] tells sqlalchemy the python type of the mapped attribute
mapped_column(...) defines the corresponding database column and its settings

id: Mapped[int] is an integer attribute. primary_key=True makes it the unique row identifier; the DB generates its value
content: Mapped[str | None] is the note text. Text is a DB type intended for longer text; existing rows may have SQL NULL,
         so NoteResponse allows null. The notes API itself accepts text when creating or updating a note.
created_at: Mapped[datetime] records when the note was created 
updated_at: largely the same as created_at except onupdate=.. this refreshes it when sqlqlchemy updates the row
user_id: Mapped[int] stores the owning user's ID. ForeignKey("users.id") links it to the id column in the users table
         nullable=False requires every note to have an owner
problem_id: Mapped[int] stores which problem the note belongs to. ForeignKey("problems.id") links it to the id column in
            the problems table. nullable=False requires every note to belong to a problem

ORM RELATIONSHIPS
user and problem ARE NOT DB COLUMNS. They are sqlalchemy relationships that let python code navigate from a note to its related objects
user: Mapped:["User] = relationship(...) lets you access the owning user as note.user
                       back_populates="notes" pairs it with the notes relationship on the User Model
problem: Mapped["Problem"] = relationship(...) lets you access the associated problem as note.problem 
                             back_populates="notes" pairs it with Problem.notes
the user_id and problem_id columns hold the actual DB links; the relationships provide convenient python access to the linked objects
"""


# needs access control
class Note(Base):
    __tablename__ = "notes"

    # 1 note per user per problem at db level
    __table_args__ = (UniqueConstraint("user_id", "problem_id", name="uq_user_problem_note"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), nullable=False)

    # bidirectionally links back to parents
    user: Mapped["User"] = relationship(back_populates="notes")
    problem: Mapped["Problem"] = relationship(back_populates="notes")


class UserProblemProgress(Base):
    """A signed-in user's solved state for one problem."""

    __tablename__ = "user_problem_progress"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True,
    )
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id"),
        primary_key=True,
    )
    is_solved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class ProgressEvent(Base):
    """A change to a user's solved state, recorded after tracking begins."""

    __tablename__ = "progress_events"
    __table_args__ = (Index("ix_progress_events_user_occurred", "user_id", "occurred_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), nullable=False)
    is_solved: Mapped[bool] = mapped_column(Boolean, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
