from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_today
from app.logic.compute_day_result import compute_domain
from app.logic.mvd import check_mvd_limit
from app.models.daily_logs import DailyLog
from app.models.days import Day
from app.models.domain_results import DomainResult
from app.models.domains import Domain
from app.models.tasks import Task
from app.services.domain_service import task_effective_date
from app.services.exceptions import (
    AppError,
    ConflictError,
    DomainValidationError,
    NotFoundError,
)

_MAX_FEEDBACK_LENGTH = 200
_MAX_MVD_REASON_LENGTH = 255


def _dialect_insert(session: Session, model: type[Any]):
    bind = session.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "sqlite"
    if dialect_name == "postgresql":
        return pg_insert(model)
    return sqlite_insert(model)


def _reject_future_date(target_date: date, today: date | None) -> date:
    ref_today = today if today is not None else get_today()
    if target_date > ref_today:
        raise DomainValidationError(
            "FUTURE_DATE_NOT_ALLOWED",
            "Cannot record or grade data for a future date.",
        )
    return ref_today


def upsert_day_notes(
    session: Session,
    user_id: int,
    target_date: date,
    notes: str | None,
    *,
    today: date | None = None,
) -> Day:
    _reject_future_date(target_date, today)

    stmt = (
        _dialect_insert(session, Day)
        .values(
            user_id=user_id,
            date=target_date,
            notes=notes,
            created_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_update(
            index_elements=["user_id", "date"],
            set_={"notes": notes},
        )
    )
    session.execute(stmt)
    session.commit()

    day = session.get(Day, (user_id, target_date), populate_existing=True)
    assert day is not None
    return day


def _validate_feedback(feedback: str | None) -> str | None:
    if feedback is None:
        return None
    if len(feedback) > _MAX_FEEDBACK_LENGTH:
        raise DomainValidationError(
            "INVALID_FEEDBACK",
            f"Feedback must be at most {_MAX_FEEDBACK_LENGTH} characters.",
        )
    return feedback


def _upsert_daily_log_row(
    session: Session,
    *,
    task_id: int,
    user_id: int,
    target_date: date,
    completed: bool,
    feedback: str | None,
) -> None:
    stmt = (
        _dialect_insert(session, DailyLog)
        .values(
            task_id=task_id,
            user_id=user_id,
            date=target_date,
            completed=completed,
            feedback=feedback,
        )
        .on_conflict_do_update(
            index_elements=["task_id", "user_id", "date"],
            set_={
                "completed": completed,
                "feedback": feedback,
            },
        )
    )
    session.execute(stmt)


def upsert_daily_log(
    session: Session,
    user_id: int,
    task_id: int,
    target_date: date,
    completed: bool,
    feedback: str | None = None,
    *,
    today: date | None = None,
) -> DailyLog:
    _reject_future_date(target_date, today)

    task = session.scalar(
        select(Task).where(
            Task.task_id == task_id,
            Task.user_id == user_id,
        )
    )
    if task is None:
        raise NotFoundError("TASK_NOT_FOUND", "Task not found.")

    domain = session.scalar(
        select(Domain).where(
            Domain.domain_id == task.domain_id,
            Domain.user_id == user_id,
        )
    )
    if domain is None or not domain.is_active:
        raise ConflictError(
            "DOMAIN_ARCHIVED",
            "Cannot log tasks under an archived domain.",
        )

    if not task.is_active:
        raise ConflictError(
            "TASK_INACTIVE",
            "Cannot log an inactive task.",
        )

    validated_feedback = _validate_feedback(feedback)

    _upsert_daily_log_row(
        session,
        task_id=task_id,
        user_id=user_id,
        target_date=target_date,
        completed=completed,
        feedback=validated_feedback,
    )
    session.commit()

    log = session.get(DailyLog, (task_id, user_id, target_date), populate_existing=True)
    assert log is not None
    return log


def _extract_inline_task(item: Any) -> tuple[int, bool, str | None]:
    if isinstance(item, Mapping):
        task_id = item["task_id"]
        completed = item["completed"]
        feedback = item.get("feedback")
    else:
        task_id = item.task_id
        completed = item.completed
        feedback = item.feedback
    return task_id, completed, feedback


def grade_domain_day(
    session: Session,
    user_id: int,
    domain_id: int,
    target_date: date,
    *,
    mvd_status: bool = False,
    mvd_reason: str | None = None,
    tasks: Sequence[Any] | None = None,
    today: date | None = None,
) -> DomainResult:
    _reject_future_date(target_date, today)

    bind = session.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "sqlite"

    if dialect_name == "sqlite":
        if (
            session.in_transaction()
            and not session.new
            and not session.dirty
            and not session.deleted
        ):
            session.rollback()
        if not session.in_transaction():
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")

    try:
        if dialect_name == "postgresql":
            domain = session.scalar(
                select(Domain)
                .where(Domain.domain_id == domain_id, Domain.user_id == user_id)
                .with_for_update()
            )
        else:
            domain = session.scalar(
                select(Domain).where(
                    Domain.domain_id == domain_id,
                    Domain.user_id == user_id,
                )
            )

        if domain is None:
            raise NotFoundError("DOMAIN_NOT_FOUND", "Domain not found.")

        if not domain.is_active:
            raise ConflictError(
                "DOMAIN_ARCHIVED",
                "Cannot grade an archived domain.",
            )

        all_active_tasks = list(
            session.scalars(
                select(Task).where(
                    Task.domain_id == domain_id,
                    Task.user_id == user_id,
                    Task.is_active.is_(True),
                )
            ).all()
        )
        all_active_task_ids = {t.task_id for t in all_active_tasks}

        if tasks is not None:
            seen_task_ids: set[int] = set()
            normalized_items: list[tuple[int, bool, str | None]] = []
            for item in tasks:
                t_id, completed, feedback = _extract_inline_task(item)
                if t_id in seen_task_ids or t_id not in all_active_task_ids:
                    raise DomainValidationError(
                        "INVALID_TASK_FOR_DOMAIN",
                        "Inline tasks must be unique active tasks belonging to this domain.",
                    )
                seen_task_ids.add(t_id)
                validated_feedback = _validate_feedback(feedback)
                normalized_items.append((t_id, completed, validated_feedback))

            for t_id, completed, validated_feedback in normalized_items:
                _upsert_daily_log_row(
                    session,
                    task_id=t_id,
                    user_id=user_id,
                    target_date=target_date,
                    completed=completed,
                    feedback=validated_feedback,
                )

        if all_active_task_ids:
            daily_logs = session.scalars(
                select(DailyLog).where(
                    DailyLog.user_id == user_id,
                    DailyLog.date == target_date,
                    DailyLog.task_id.in_(all_active_task_ids),
                )
            ).all()
            log_map = {log.task_id: bool(log.completed) for log in daily_logs}
        else:
            log_map = {}

        active_tasks = [
            t
            for t in all_active_tasks
            if task_effective_date(t) <= target_date or t.task_id in log_map
        ]

        trimmed_reason: str | None = None
        if mvd_status:
            if mvd_reason is None or not mvd_reason.strip():
                raise DomainValidationError(
                    "MVD_REASON_REQUIRED",
                    "A non-empty mvd_reason is required when mvd_status is True.",
                )
            trimmed_reason = mvd_reason.strip()
            if len(trimmed_reason) > _MAX_MVD_REASON_LENGTH:
                raise DomainValidationError(
                    "INVALID_MVD_REASON",
                    f"MVD reason must be at most {_MAX_MVD_REASON_LENGTH} characters.",
                )

            active_mvd_tasks = [t for t in active_tasks if t.is_mvd]
            if not active_mvd_tasks:
                raise DomainValidationError(
                    "NO_ACTIVE_MVD_TASKS",
                    "Cannot grade as MVD because this domain has no active MVD tasks.",
                )

            monday = target_date - timedelta(days=target_date.weekday())
            sunday = monday + timedelta(days=6)
            week_rows = session.scalars(
                select(DomainResult).where(
                    DomainResult.domain_id == domain_id,
                    DomainResult.user_id == user_id,
                    DomainResult.date >= monday,
                    DomainResult.date <= sunday,
                    DomainResult.date != target_date,
                )
            ).all()
            remaining = check_mvd_limit(
                [{"date": row.date, "status": row.status} for row in week_rows],
                today=sunday,
            )
            if remaining == 0:
                raise DomainValidationError(
                    "MVD_WEEKLY_LIMIT_EXHAUSTED",
                    "Weekly MVD limit (2 per Monday-Sunday week) has been exhausted for this domain.",
                )

        task_dicts = [{"done": log_map.get(t.task_id, False)} for t in active_tasks]
        mvd_task_dicts = [
            {"done": log_map.get(t.task_id, False)} for t in active_tasks if t.is_mvd
        ]

        computed_status = compute_domain(
            tasks=task_dicts,
            minimum=domain.minimum,
            mvd_tasks=mvd_task_dicts,
            mvd_status=mvd_status,
        )
        stored_reason = trimmed_reason if computed_status == "MVD" else None

        result_stmt = (
            _dialect_insert(session, DomainResult)
            .values(
                domain_id=domain_id,
                user_id=user_id,
                date=target_date,
                status=computed_status,
                mvd_reason=stored_reason,
            )
            .on_conflict_do_update(
                index_elements=["domain_id", "user_id", "date"],
                set_={
                    "status": computed_status,
                    "mvd_reason": stored_reason,
                },
            )
        )
        session.execute(result_stmt)
        session.commit()
    except AppError:
        session.rollback()
        raise
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "CONCURRENT_MODIFICATION",
            "Concurrent modification detected while grading domain.",
        ) from exc

    result = session.get(
        DomainResult, (domain_id, user_id, target_date), populate_existing=True
    )
    assert result is not None
    return result
