from sqlalchemy import Boolean, String, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from database.base import Base

class DailyLog(Base):
    __tablename__ = "daily_logs"

    task_id:Mapped[int] = mapped_column(
        ForeignKey("tasks.task_id"),
        primary_key=True,
        nullable=False
    )

    date: Mapped[Date] = mapped_column(Date, primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        primary_key=True,
        nullable=False
    )

    completed: Mapped[bool]= mapped_column(nullable=False)
    feedback: Mapped[str] = mapped_column(String(200), nullable=True)