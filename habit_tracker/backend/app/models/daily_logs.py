from datetime import date

from sqlalchemy import Boolean, String, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class DailyLog(Base):
    __tablename__ = "daily_logs"

    task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.task_id"),
        primary_key=True,
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        primary_key=True,
        nullable=False
    )

    date: Mapped[date] = mapped_column(
        Date,
        primary_key=True
    )

    completed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    feedback: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True
    )

    task: Mapped["Task"] = relationship(
        back_populates="daily_logs"
    )