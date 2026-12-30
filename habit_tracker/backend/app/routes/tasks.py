from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, get_request_today
from app.models.daily_logs import DailyLog
from app.models.tasks import Task
from app.models.users import User
from app.schemas.task_schemas import TaskResponse, TaskUpdate
from app.schemas.tracking_schemas import DailyLogResponse, DailyLogUpsert
from app.services import domain_service, tracking_service


router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    updates = {field: getattr(payload, field) for field in payload.model_fields_set}
    return domain_service.update_task(
        db,
        user_id=current_user.user_id,
        task_id=task_id,
        **updates,
    )


@router.delete("/{task_id}", response_model=TaskResponse)
def deactivate_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    return domain_service.deactivate_task(
        db,
        user_id=current_user.user_id,
        task_id=task_id,
    )



@router.put("/{task_id}/logs/{target_date}", response_model=DailyLogResponse)
def upsert_daily_log(
    task_id: int,
    target_date: date,
    payload: DailyLogUpsert,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    request_today: date = Depends(get_request_today),
) -> DailyLog:
    return tracking_service.upsert_daily_log(
        db,
        user_id=current_user.user_id,
        task_id=task_id,
        target_date=target_date,
        completed=payload.completed,
        feedback=payload.feedback,
        today=request_today,
    )
