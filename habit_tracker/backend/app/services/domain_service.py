from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_today
from app.models.domains import Domain
from app.models.tasks import Task
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)


_MAX_DOMAIN_NAME_LENGTH = 100
_MAX_DOMAIN_DESCRIPTION_LENGTH = 255
_MAX_TASK_DESCRIPTION_LENGTH = 255
_MAX_ACTIVE_PRIMARY_DOMAINS = 3
_UNSET: Any = object()


def _validate_domain_name(domain_name: str | None) -> str:
    if not isinstance(domain_name, str):
        raise DomainValidationError(
            "INVALID_DOMAIN_NAME",
            f"Domain name must be between 1 and {_MAX_DOMAIN_NAME_LENGTH} characters.",
        )
    trimmed = domain_name.strip()
    if not trimmed or len(trimmed) > _MAX_DOMAIN_NAME_LENGTH:
        raise DomainValidationError(
            "INVALID_DOMAIN_NAME",
            f"Domain name must be between 1 and {_MAX_DOMAIN_NAME_LENGTH} characters.",
        )
    return trimmed


def _validate_domain_description(description: str | None) -> str | None:
    if description is None:
        return None
    if len(description) > _MAX_DOMAIN_DESCRIPTION_LENGTH:
        raise DomainValidationError(
            "INVALID_DOMAIN_DESCRIPTION",
            f"Domain description must be at most {_MAX_DOMAIN_DESCRIPTION_LENGTH} characters.",
        )
    return description


def _validate_minimum(minimum: int | None, *, is_primary: bool = False) -> int:
    min_allowed = 1 if is_primary else 0
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < min_allowed:
        if is_primary:
            raise DomainValidationError(
                "INVALID_MINIMUM",
                "Primary Domain minimum must be an integer greater than or equal to 1.",
            )
        raise DomainValidationError(
            "INVALID_MINIMUM",
            "Secondary Domain minimum must be an integer greater than or equal to 0.",
        )
    return minimum


def _ensure_no_active_domain_name_conflict(
    session: Session,
    user_id: int,
    trimmed_name: str,
    *,
    exclude_domain_id: int | None = None,
) -> None:
    stmt = select(Domain).where(
        Domain.user_id == user_id,
        Domain.is_active.is_(True),
        func.lower(func.trim(Domain.domain_name)) == trimmed_name.lower(),
    )
    if exclude_domain_id is not None:
        stmt = stmt.where(Domain.domain_id != exclude_domain_id)
    if session.scalar(stmt) is not None:
        raise ConflictError(
            "DOMAIN_NAME_ALREADY_EXISTS",
            "An active domain with this name already exists.",
        )


def _ensure_primary_domain_limit(
    session: Session,
    user_id: int,
    *,
    exclude_domain_id: int | None = None,
) -> None:
    stmt = select(func.count(Domain.domain_id)).where(
        Domain.user_id == user_id,
        Domain.is_active.is_(True),
        Domain.is_primary.is_(True),
    )
    if exclude_domain_id is not None:
        stmt = stmt.where(Domain.domain_id != exclude_domain_id)
    active_primary_count = session.scalar(stmt) or 0
    if active_primary_count >= _MAX_ACTIVE_PRIMARY_DOMAINS:
        raise ConflictError(
            "PRIMARY_DOMAIN_LIMIT_REACHED",
            "You can have at most 3 active Primary Domains. Archive or demote an existing Primary Domain first.",
        )


def create_domain(
    session: Session,
    user_id: int,
    domain_name: str,
    minimum: int,
    description: str | None = None,
    is_primary: bool = False,
) -> Domain:
    trimmed_name = _validate_domain_name(domain_name)
    validated_minimum = _validate_minimum(minimum, is_primary=is_primary)
    validated_description = _validate_domain_description(description)

    _ensure_no_active_domain_name_conflict(session, user_id, trimmed_name)
    if is_primary:
        _ensure_primary_domain_limit(session, user_id)

    domain = Domain(
        user_id=user_id,
        domain_name=trimmed_name,
        description=validated_description,
        is_primary=is_primary,
        is_active=True,
        minimum=validated_minimum,
    )
    session.add(domain)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "DOMAIN_NAME_ALREADY_EXISTS",
            "An active domain with this name already exists.",
        ) from exc

    session.refresh(domain)
    return domain


def list_domains(
    session: Session,
    user_id: int,
    include_archived: bool = False,
) -> list[Domain]:
    stmt = select(Domain).where(Domain.user_id == user_id)
    if not include_archived:
        stmt = stmt.where(Domain.is_active.is_(True))
    stmt = stmt.order_by(Domain.domain_id.asc())
    return list(session.scalars(stmt).all())


def get_domain(
    session: Session,
    user_id: int,
    domain_id: int,
) -> Domain:
    domain = session.scalar(
        select(Domain).where(
            Domain.domain_id == domain_id,
            Domain.user_id == user_id,
        )
    )
    if domain is None:
        raise NotFoundError("DOMAIN_NOT_FOUND", "Domain not found.")
    return domain


def update_domain(
    session: Session,
    user_id: int,
    domain_id: int,
    *,
    domain_name: Any = _UNSET,
    description: Any = _UNSET,
    is_primary: Any = _UNSET,
    minimum: Any = _UNSET,
) -> Domain:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    if not domain.is_active:
        raise ConflictError(
            "DOMAIN_ARCHIVED",
            "Cannot modify an archived domain.",
        )

    if domain_name is not _UNSET:
        trimmed_name = _validate_domain_name(domain_name)
        _ensure_no_active_domain_name_conflict(
            session,
            user_id,
            trimmed_name,
            exclude_domain_id=domain.domain_id,
        )
        domain.domain_name = trimmed_name

    if description is not _UNSET:
        domain.description = _validate_domain_description(description)

    if is_primary is not _UNSET:
        if not isinstance(is_primary, bool):
            raise DomainValidationError(
                "INVALID_IS_PRIMARY",
                "is_primary must be a boolean.",
            )
        if is_primary and not domain.is_primary:
            _ensure_primary_domain_limit(
                session,
                user_id,
                exclude_domain_id=domain.domain_id,
            )
        domain.is_primary = is_primary

    if minimum is not _UNSET:
        domain.minimum = _validate_minimum(minimum, is_primary=domain.is_primary)
    elif is_primary is True:
        _validate_minimum(domain.minimum, is_primary=True)

    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "DOMAIN_NAME_ALREADY_EXISTS",
            "An active domain with this name already exists.",
        ) from exc

    session.refresh(domain)
    return domain


def archive_domain(
    session: Session,
    user_id: int,
    domain_id: int,
) -> Domain:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    domain.is_active = False
    session.commit()
    session.refresh(domain)
    return domain


def reactivate_domain(
    session: Session,
    user_id: int,
    domain_id: int,
) -> Domain:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    trimmed_name = _validate_domain_name(domain.domain_name)
    _ensure_no_active_domain_name_conflict(
        session,
        user_id,
        trimmed_name,
        exclude_domain_id=domain.domain_id,
    )
    if domain.is_primary:
        _ensure_primary_domain_limit(
            session,
            user_id,
            exclude_domain_id=domain.domain_id,
        )
    domain.domain_name = trimmed_name
    domain.is_active = True
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "DOMAIN_NAME_ALREADY_EXISTS",
            "An active domain with this name already exists.",
        ) from exc

    session.refresh(domain)
    return domain


def _validate_task_description(description: str | None) -> str:
    if not isinstance(description, str):
        raise DomainValidationError(
            "INVALID_TASK_DESCRIPTION",
            f"Task description must be between 1 and {_MAX_TASK_DESCRIPTION_LENGTH} characters.",
        )
    trimmed = description.strip()
    if not trimmed or len(trimmed) > _MAX_TASK_DESCRIPTION_LENGTH:
        raise DomainValidationError(
            "INVALID_TASK_DESCRIPTION",
            f"Task description must be between 1 and {_MAX_TASK_DESCRIPTION_LENGTH} characters.",
        )
    return trimmed


def task_effective_date(task: Task) -> date:
    return task.active_from if task.active_from is not None else task.created_at.date()


def task_applies_to_date(task: Task, target_date: date) -> bool:
    effective_date = task_effective_date(task)
    if task.is_recurring:
        return effective_date <= target_date
    return effective_date == target_date


def create_task(
    session: Session,
    user_id: int,
    domain_id: int,
    description: str,
    is_mvd: bool = False,
    is_recurring: bool = True,
    active_from: date | None = None,
    *,
    today: date | None = None,
) -> Task:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    if not domain.is_active:
        raise ConflictError(
            "DOMAIN_ARCHIVED",
            "Cannot create tasks under an archived domain.",
        )

    trimmed_description = _validate_task_description(description)

    ref_today = today if today is not None else get_today()
    if active_from is not None and active_from > ref_today:
        raise DomainValidationError(
            "FUTURE_DATE_NOT_ALLOWED",
            "Task active_from date cannot be in the future.",
        )
    effective_active_from = active_from if active_from is not None else ref_today

    task = Task(
        domain_id=domain.domain_id,
        user_id=user_id,
        description=trimmed_description,
        is_mvd=is_mvd,
        is_active=True,
        is_recurring=is_recurring,
        active_from=effective_active_from,
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def list_tasks(
    session: Session,
    user_id: int,
    domain_id: int,
    include_archived: bool = False,
    today: date | None = None,
) -> list[Task]:
    get_domain(session, user_id=user_id, domain_id=domain_id)
    stmt = select(Task).where(
        Task.domain_id == domain_id,
        Task.user_id == user_id,
    )
    if not include_archived:
        stmt = stmt.where(Task.is_active.is_(True))
    stmt = stmt.order_by(Task.task_id.asc())
    tasks = list(session.scalars(stmt).all())
    if not include_archived:
        effective_today = today if today is not None else get_today()
        tasks = [t for t in tasks if t.is_recurring or task_effective_date(t) >= effective_today]
    return tasks


def get_task(
    session: Session,
    user_id: int,
    task_id: int,
) -> Task:
    task = session.scalar(
        select(Task).where(
            Task.task_id == task_id,
            Task.user_id == user_id,
        )
    )
    if task is None:
        raise NotFoundError("TASK_NOT_FOUND", "Task not found.")
    return task


def _raise_one_off_cannot_be_deactivated() -> None:
    raise ConflictError(
        "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED",
        "One-off tasks cannot be deactivated because they only apply to a single day.",
    )


def update_task(
    session: Session,
    user_id: int,
    task_id: int,
    *,
    description: Any = _UNSET,
    is_mvd: Any = _UNSET,
    is_active: Any = _UNSET,
    is_recurring: Any = _UNSET,
) -> Task:
    task = get_task(session, user_id=user_id, task_id=task_id)
    domain = get_domain(session, user_id=user_id, domain_id=task.domain_id)
    if not domain.is_active:
        raise ConflictError(
            "DOMAIN_ARCHIVED",
            "Cannot modify tasks under an archived domain.",
        )

    next_description = (
        _validate_task_description(description)
        if description is not _UNSET
        else task.description
    )

    next_is_mvd = task.is_mvd
    if is_mvd is not _UNSET:
        if not isinstance(is_mvd, bool):
            raise DomainValidationError(
                "INVALID_IS_MVD",
                "is_mvd must be a boolean.",
            )
        next_is_mvd = is_mvd

    next_is_active = task.is_active
    if is_active is not _UNSET:
        if not isinstance(is_active, bool):
            raise DomainValidationError(
                "INVALID_IS_ACTIVE",
                "is_active must be a boolean.",
            )
        next_is_active = is_active

    next_is_recurring = task.is_recurring
    if is_recurring is not _UNSET:
        if not isinstance(is_recurring, bool):
            raise DomainValidationError(
                "INVALID_IS_RECURRING",
                "is_recurring must be a boolean.",
            )
        next_is_recurring = is_recurring

    if not next_is_recurring and not next_is_active:
        _raise_one_off_cannot_be_deactivated()

    task.description = next_description
    task.is_mvd = next_is_mvd
    task.is_active = next_is_active
    task.is_recurring = next_is_recurring

    session.commit()
    session.refresh(task)
    return task


def deactivate_task(
    session: Session,
    user_id: int,
    task_id: int,
) -> Task:
    task = get_task(session, user_id=user_id, task_id=task_id)
    domain = get_domain(session, user_id=user_id, domain_id=task.domain_id)
    if not domain.is_active:
        raise ConflictError(
            "DOMAIN_ARCHIVED",
            "Cannot deactivate tasks under an archived domain.",
        )

    if not task.is_recurring:
        _raise_one_off_cannot_be_deactivated()

    task.is_active = False
    session.commit()
    session.refresh(task)
    return task
