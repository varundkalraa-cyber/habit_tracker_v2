from datetime import date, datetime, timezone

from sqlalchemy import String, Boolean, Date, DateTime, ForeignKey, CheckConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Task(Base):
    __tablename__ = "tasks"

    task_id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    description: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    is_mvd: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    is_recurring: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False
    )

    active_from: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    domain_id: Mapped[int] = mapped_column(
        ForeignKey("domains.domain_id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    daily_logs: Mapped[list["DailyLog"]] = relationship(
        back_populates="task"
    )

    domain: Mapped["Domain"] = relationship(
        back_populates="tasks"
    )

    __table_args__ = (
        CheckConstraint(
            "length(trim(description)) > 0",
            name="description_not_blank"
        ),
    )