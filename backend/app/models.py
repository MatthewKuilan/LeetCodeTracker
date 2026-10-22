from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), unique=True)
    difficulty: Mapped[str] = mapped_column(String(20))
    is_solved: Mapped[bool] = mapped_column(Boolean, default=False)