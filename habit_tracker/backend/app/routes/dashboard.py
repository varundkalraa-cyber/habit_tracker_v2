from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, get_request_today
from app.models.users import User
from app.schemas.analytics_schemas import DashboardResponse
from app.services import analytics_service


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse)
def get_dashboard(
    as_of: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    request_today: date = Depends(get_request_today),
) -> DashboardResponse:
    return analytics_service.get_dashboard(
        db,
        user_id=current_user.user_id,
        today=as_of if as_of is not None else request_today,
    )
