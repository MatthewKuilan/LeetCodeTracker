from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, timezone

from app.database import Base

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), unique=True)
    difficulty: Mapped[str] = mapped_column(String(20))
    is_solved: Mapped[bool] = mapped_column(Boolean, default=False)
