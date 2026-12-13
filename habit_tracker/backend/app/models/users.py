from datetime import datetime, timezone

from sqlalchemy import String, DateTime, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    username: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        unique=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    domains: Mapped[list["Domain"]] = relationship(
        back_populates="user"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),  # Python-side default
    )

    secondary_domains: Mapped[list["Secondary"]] = relationship(
        back_populates="user"
    )

    __table_args__ = (
        CheckConstraint(
            "length(trim(username)) > 0",
            name="ck_username_not_empty"
        ),
        CheckConstraint(
            "length(trim(password_hash)) > 0",
            name="ck_password_hash_not_empty"
        ),
    )

# https://app.eraser.io/workspace/4mcWkC5JJNwVRZyAizDA?origin=share&diagram=pM6Xobc1dDfDuTv8OE4D database design link