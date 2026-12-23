from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_today
from app.logic.compute_streak import streak
from app.logic.mvd import check_mvd_limit
from app.logic.warning import warn
from app.models.daily_logs import DailyLog
from app.models.days import Day
from app.models.domain_results import DomainResult
from app.models.domains import Domain
from app.models.tasks import Task
from app.schemas.analytics_schemas import (
    DashboardDomainItem,
    DashboardResponse,
    DayDetailResponse,
    DayDomainView,
    DayTaskView,
    DomainAnalyticsResponse,
)
from app.schemas.tracking_schemas import DomainResultResponse
from app.services.domain_service import get_domain, task_applies_to_date
from app.services.exceptions import DomainValidationError


def _compute_analytics_from_results(
    domain_id: int,
    results: Sequence[DomainResult],
    ref_today: date,
) -> DomainAnalyticsResponse:
    graded_today = any(r.date == ref_today for r in results)
    evaluation_cutoff = ref_today if graded_today else (ref_today - timedelta(days=1))

    if not results:
        return DomainAnalyticsResponse(
            domain_id=domain_id,
            current_streak=0,
            misses=0,
            misses_in_week=0,
            mvd_in_week=0,
            weekly_misses=0,
            weekly_mvd=0,
            window_reset=False,
            consecutive_mvd_warning=False,
            remaining_mvd_this_week=2,
            graded_today=False,
            evaluation_cutoff=evaluation_cutoff,
        )

    dated_history = [{"date": r.date, "status": r.status} for r in results]
    streak_metrics = streak(dated_history, end_date=evaluation_cutoff)
    warning_metrics = warn(dated_history, end_date=evaluation_cutoff)
    remaining_mvd = check_mvd_limit(dated_history, today=ref_today)

    return DomainAnalyticsResponse(
        domain_id=domain_id,
        current_streak=streak_metrics["current_streak"],
        misses=streak_metrics["misses"],
        misses_in_week=streak_metrics["misses_in_week"],
        mvd_in_week=streak_metrics["mvd_in_week"],
        weekly_misses=warning_metrics["weekly_misses"],
        weekly_mvd=warning_metrics["weekly_mvd"],
        window_reset=warning_metrics["window_reset"],
        consecutive_mvd_warning=warning_metrics["consecutive_mvd_warning"],
        remaining_mvd_this_week=remaining_mvd,
        graded_today=graded_today,
        evaluation_cutoff=evaluation_cutoff,
    )


def get_domain_analytics(
    session: Session,
    user_id: int,
    domain_id: int,
    *,
    today: date | None = None,
) -> DomainAnalyticsResponse:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    ref_today = get_today() if today is None else today

    results = list(
        session.scalars(
            select(DomainResult)
            .where(
                DomainResult.domain_id == domain.domain_id,
                DomainResult.user_id == user_id,
                DomainResult.date <= ref_today,
            )
            .order_by(DomainResult.date.asc())
        ).all()
    )

    return _compute_analytics_from_results(domain.domain_id, results, ref_today)


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise DomainValidationError(
            "INVALID_DATE_RANGE",
            "start_date must be less than or equal to end_date.",
        )


def list_domain_results(
    session: Session,
    user_id: int,
    domain_id: int,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[DomainResult]:
    domain = get_domain(session, user_id=user_id, domain_id=domain_id)
    _validate_date_range(start_date, end_date)

    stmt = select(DomainResult).where(
        DomainResult.domain_id == domain.domain_id,
        DomainResult.user_id == user_id,
    )
    if start_date is not None:
        stmt = stmt.where(DomainResult.date >= start_date)
    if end_date is not None:
        stmt = stmt.where(DomainResult.date <= end_date)

    stmt = stmt.order_by(DomainResult.date.asc())
    return list(session.scalars(stmt).all())


def list_days(
    session: Session,
    user_id: int,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[Day]:
    _validate_date_range(start_date, end_date)

    stmt = select(Day).where(Day.user_id == user_id)
    if start_date is not None:
        stmt = stmt.where(Day.date >= start_date)
    if end_date is not None:
        stmt = stmt.where(Day.date <= end_date)

    stmt = stmt.order_by(Day.date.asc())
    return list(session.scalars(stmt).all())


def get_day_view(
    session: Session,
    user_id: int,
    target_date: date,
) -> DayDetailResponse:
    day = session.get(Day, (user_id, target_date))
    notes = day.notes if day is not None else None

    domains = list(
        session.scalars(
            select(Domain)
            .where(Domain.user_id == user_id)
            .order_by(Domain.is_primary.desc(), Domain.domain_id.asc())
        ).all()
    )
    tasks = list(
        session.scalars(
            select(Task)
            .where(Task.user_id == user_id)
            .order_by(Task.task_id.asc())
        ).all()
    )
    domain_results = list(
        session.scalars(
            select(DomainResult).where(
                DomainResult.user_id == user_id,
                DomainResult.date == target_date,
            )
        ).all()
    )
    daily_logs = list(
        session.scalars(
            select(DailyLog).where(
                DailyLog.user_id == user_id,
                DailyLog.date == target_date,
            )
        ).all()
    )

    tasks_by_domain_id: dict[int, list[Task]] = defaultdict(list)
    for task in tasks:
        tasks_by_domain_id[task.domain_id].append(task)

    results_by_domain_id: dict[int, DomainResult] = {
        res.domain_id: res for res in domain_results
    }
    logs_by_task_id: dict[int, DailyLog] = {
        log.task_id: log for log in daily_logs
    }

    domain_views: list[DayDomainView] = []
    for domain in domains:
        domain_tasks = tasks_by_domain_id.get(domain.domain_id, [])
        domain_result = results_by_domain_id.get(domain.domain_id)
        has_task_log = any(t.task_id in logs_by_task_id for t in domain_tasks)

        if not (domain.is_active or domain_result is not None or has_task_log):
            continue

        task_views: list[DayTaskView] = []
        for task in domain_tasks:
            log = logs_by_task_id.get(task.task_id)
            if not (
                log is not None
                or (task.is_active and task_applies_to_date(task, target_date))
            ):
                continue
            task_views.append(
                DayTaskView(
                    task_id=task.task_id,
                    description=task.description,
                    is_mvd=task.is_mvd,
                    is_active=task.is_active,
                    is_recurring=task.is_recurring,
                    completed=log.completed if log is not None else None,
                    feedback=log.feedback if log is not None else None,
                )
            )

        domain_views.append(
            DayDomainView(
                domain_id=domain.domain_id,
                domain_name=domain.domain_name,
                description=domain.description,
                is_primary=domain.is_primary,
                minimum=domain.minimum,
                is_active=domain.is_active,
                result=(
                    DomainResultResponse.model_validate(domain_result)
                    if domain_result is not None
                    else None
                ),
                tasks=task_views,
            )
        )

    return DayDetailResponse(
        date=target_date,
        notes=notes,
        domains=domain_views,
    )


def get_dashboard(
    session: Session,
    user_id: int,
    *,
    today: date | None = None,
) -> DashboardResponse:
    ref_today = get_today() if today is None else today

    active_domains = list(
        session.scalars(
            select(Domain)
            .where(
                Domain.user_id == user_id,
                Domain.is_active.is_(True),
            )
            .order_by(Domain.domain_id.asc())
        ).all()
    )

    active_domain_ids = [d.domain_id for d in active_domains]
    results_by_domain_id: dict[int, list[DomainResult]] = defaultdict(list)
    if active_domain_ids:
        all_results = session.scalars(
            select(DomainResult)
            .where(
                DomainResult.user_id == user_id,
                DomainResult.domain_id.in_(active_domain_ids),
                DomainResult.date <= ref_today,
            )
            .order_by(DomainResult.domain_id.asc(), DomainResult.date.asc())
        ).all()
        for res in all_results:
            results_by_domain_id[res.domain_id].append(res)

    primary_domains: list[DashboardDomainItem] = []
    secondary_domains: list[DashboardDomainItem] = []

    for domain in active_domains:
        domain_results = results_by_domain_id.get(domain.domain_id, [])
        analytics = _compute_analytics_from_results(
            domain.domain_id, domain_results, ref_today
        )
        today_res = next(
            (r for r in reversed(domain_results) if r.date == ref_today),
            None,
        )
        item = DashboardDomainItem(
            domain_id=domain.domain_id,
            domain_name=domain.domain_name,
            description=domain.description,
            is_primary=domain.is_primary,
            minimum=domain.minimum,
            graded_today=today_res is not None,
            today_status=today_res.status if today_res is not None else None,
            today_mvd_reason=today_res.mvd_reason if today_res is not None else None,
            analytics=analytics,
        )
        if domain.is_primary:
            primary_domains.append(item)
        else:
            secondary_domains.append(item)

    return DashboardResponse(
        as_of=ref_today,
        primary_domains=primary_domains,
        secondary_domains=secondary_domains,
    )
