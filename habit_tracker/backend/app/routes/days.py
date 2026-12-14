from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models.days import Day
from app.models.domain_results import DomainResult
from app.models.users import User
from app.schemas.tracking_schemas import (
    DayNotesUpsert,
    DayResponse,
    DomainGradeRequest,
    DomainResultResponse,
)
from app.services import tracking_service


router = APIRouter(prefix="/days", tags=["days"])


@router.put("/{target_date}", response_model=DayResponse)
def upsert_day_notes(
    target_date: date,
    payload: DayNotesUpsert,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Day:
    return tracking_service.upsert_day_notes(
        db,
        user_id=current_user.user_id,
        target_date=target_date,
        notes=payload.notes,
    )


@router.put(
    "/{target_date}/domains/{domain_id}/result",
    response_model=DomainResultResponse,
)
def grade_domain_day(
    target_date: date,
    domain_id: int,
    payload: DomainGradeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DomainResult:
    return tracking_service.grade_domain_day(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
        target_date=target_date,
        mvd_status=payload.mvd_status,
        mvd_reason=payload.mvd_reason,
        tasks=payload.tasks,
    )
