from datetime import datetime, timezone
import uuid

from sqlalchemy import CheckConstraint, DateTime, Index, String, UniqueConstraint, Uuid, func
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

    # Legacy local-password hash; NULL for users provisioned via Supabase Auth.
    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    # Supabase Auth identity (JWT ``sub``); the integer user_id stays the PK.
    supabase_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    display_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    domains: Mapped[list["Domain"]] = relationship(
        back_populates="user"
    )

    days: Mapped[list["Day"]] = relationship(
        back_populates="user"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),  # Python-side default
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
        Index(
            "uq_users_username_lower",
            func.lower(func.trim(username)),
            unique=True,
        ),
        UniqueConstraint(
            "supabase_user_id",
            name="uq_users_supabase_user_id"
        ),
        Index(
            "uq_users_email_lower",
            func.lower(func.trim(email)),
            unique=True,
        ),
    )

# https://app.eraser.io/workspace/4mcWkC5JJNwVRZyAizDA?origin=share&diagram=pM6Xobc1dDfDuTv8OE4D database design link