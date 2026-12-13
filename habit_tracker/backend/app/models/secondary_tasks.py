from datetime import datetime, timezone

from sqlalchemy import String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class SecondaryTask(Base):
    __tablename__ = "secondary_task"

    task_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    domain_id: Mapped[int] = mapped_column(
        ForeignKey("secondary_domains.domain_id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    domain: Mapped["Secondary"] = relationship(
        back_populates="tasks"
    )