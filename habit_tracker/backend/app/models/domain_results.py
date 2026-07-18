from sqlalchemy import Boolean, String, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from database.base import Base

from datetime import datetime

class DomainResult(Base):
    __tablename__ = "domain_results"

    domain_id: Mapped[int]= mapped_column(
        ForeignKey("domains.domain_id"),
        primary_key=True
    )

    date: Mapped[Date] = mapped_column(
        Date,
        primary_key=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        primary_key=True
    )

    status: Mapped[str]= mapped_column(String(30),nullable=False)