from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User
from app.schemas.domain_schemas import DomainCreate, DomainResponse, DomainUpdate
from app.schemas.task_schemas import TaskCreate, TaskResponse
from app.services import domain_service


router = APIRouter(prefix="/domains", tags=["domains"])


@router.post("", response_model=DomainResponse, status_code=status.HTTP_201_CREATED)
def create_domain(
    payload: DomainCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Domain:
    return domain_service.create_domain(
        db,
        user_id=current_user.user_id,
        domain_name=payload.domain_name,
        minimum=payload.minimum,
        description=payload.description,
        is_primary=payload.is_primary,
    )


@router.get("", response_model=list[DomainResponse])
def list_domains(
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Domain]:
    return domain_service.list_domains(
        db,
        user_id=current_user.user_id,
        include_archived=include_archived,
    )


@router.get("/{domain_id}", response_model=DomainResponse)
def get_domain(
    domain_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Domain:
    return domain_service.get_domain(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
    )


@router.patch("/{domain_id}", response_model=DomainResponse)
def update_domain(
    domain_id: int,
    payload: DomainUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Domain:
    updates = {field: getattr(payload, field) for field in payload.model_fields_set}
    return domain_service.update_domain(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
        **updates,
    )


@router.delete("/{domain_id}", response_model=DomainResponse)
def archive_domain(
    domain_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Domain:
    return domain_service.archive_domain(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
    )


@router.post("/{domain_id}/reactivate", response_model=DomainResponse)
def reactivate_domain(
    domain_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Domain:
    return domain_service.reactivate_domain(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
    )


@router.post(
    "/{domain_id}/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    domain_id: int,
    payload: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    return domain_service.create_task(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
        description=payload.description,
        is_mvd=payload.is_mvd,
    )


@router.get("/{domain_id}/tasks", response_model=list[TaskResponse])
def list_tasks(
    domain_id: int,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Task]:
    return domain_service.list_tasks(
        db,
        user_id=current_user.user_id,
        domain_id=domain_id,
        include_archived=include_archived,
    )
