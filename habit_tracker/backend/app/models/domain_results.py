from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class DomainResult(Base):
    __tablename__ = "domain_results"

    domain_id: Mapped[int] = mapped_column(
        ForeignKey("domains.domain_id"),
        primary_key=True,
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        primary_key=True,
        nullable=False
    )

    date: Mapped[date] = mapped_column(
        Date,
        primary_key=True,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    mvd_reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('WIN', 'LOSS', 'MVD')",
            name="valid_domain_result_status"
        ),
        CheckConstraint(
            "status != 'MVD' OR (mvd_reason IS NOT NULL AND length(trim(mvd_reason)) > 0)",
            name="ck_mvd_reason_required"
        ),
    )

    domain: Mapped["Domain"] = relationship(
        back_populates="results"
    )
