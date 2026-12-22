from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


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

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    minimum: Mapped[int] = mapped_column(
        Integer,
        nullable=False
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

    __table_args__ = (
        CheckConstraint(
            "minimum >= 0 AND (NOT is_primary OR minimum >= 1)",
            name="ck_domain_minimum_valid"
        ),
        CheckConstraint(
            "length(trim(domain_name)) > 0",
            name="ck_domain_name_not_empty"
        ),
        Index(
            "uq_active_domain_name_per_user",
            "user_id",
            func.lower(domain_name),
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active = true"),
        ),
    )
