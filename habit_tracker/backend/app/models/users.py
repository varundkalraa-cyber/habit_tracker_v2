from datetime import datetime

from sqlalchemy import String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from database.base import Base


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

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),  # Python-side default
    )

# https://app.eraser.io/workspace/4mcWkC5JJNwVRZyAizDA?origin=share&diagram=pM6Xobc1dDfDuTv8OE4D database design link