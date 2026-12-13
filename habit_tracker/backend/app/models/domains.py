from datetime import date, timezone, datetime

from sqlalchemy import String, Date, ForeignKey, CheckConstraint, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from sqlalchemy.orm import relationship
class Domain(Base):
    __tablename__ = "domains"

    domain_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    domain_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    user: Mapped["User"] = relationship(
        back_populates="domains"
    )

    results: Mapped[list["DomainResult"]] = relationship(
        back_populates="domain"
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="domain"
    )