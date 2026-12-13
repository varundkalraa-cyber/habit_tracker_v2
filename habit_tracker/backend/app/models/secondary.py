from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base

class Secondary(Base):
    __tablename__ = "secondary_domains"

    domain_id: Mapped[int] = mapped_column(primary_key=True)
    domain_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )
    user: Mapped["User"] = relationship(
        back_populates="secondary_domains"
    )

    tasks: Mapped[list["SecondaryTask"]] = relationship(
        back_populates="domain"
    )
