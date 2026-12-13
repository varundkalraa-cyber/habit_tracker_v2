from datetime import date
from uuid import uuid4

import pytest

from app.logic.compute_day_result import compute_domain
from app.models.daily_logs import DailyLog
from app.models.days import Day
from app.models.domain_results import DomainResult
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User


def _create_user_and_domain(session, prefix: str, minimum: int = 2, is_primary: bool = True):
    user = User(
        username=f"{prefix}_{uuid4().hex[:8]}",
        password_hash="fake_hash",
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    domain = Domain(
        domain_name=f"{prefix}_domain_{uuid4().hex[:8]}",
        description=f"{prefix} workflow test domain",
        is_primary=is_primary,
        minimum=minimum,
        user_id=user.user_id,
    )
    session.add(domain)
    session.commit()
    session.refresh(domain)

    return user, domain


def test_coding_domain_win_workflow(db_session):
    user, domain = _create_user_and_domain(db_session, "workflow_win", minimum=2, is_primary=True)
    target_date = date(2026, 3, 2)

    day = Day(user_id=user.user_id, date=target_date, notes="Focused coding session")
    db_session.add(day)

    task1 = Task(description="Solve LeetCode problem", domain_id=domain.domain_id, user_id=user.user_id)
    task2 = Task(description="Build habit tracker", domain_id=domain.domain_id, user_id=user.user_id)
    task3 = Task(description="Read documentation", domain_id=domain.domain_id, user_id=user.user_id)
    db_session.add_all([task1, task2, task3])
    db_session.commit()

    logs = [
        DailyLog(task_id=task1.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=task2.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=task3.task_id, user_id=user.user_id, date=target_date, completed=False),
    ]
    db_session.add_all(logs)
    db_session.commit()

    result = compute_domain(
        tasks=[{"done": log.completed} for log in logs],
        minimum=domain.minimum,
        mvd_tasks=[],
        mvd_status=False,
    )
    assert result == "WIN"

    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=result,
        )
    )
    db_session.commit()

    saved_day = db_session.get(Day, (user.user_id, target_date))
    saved_result = db_session.get(DomainResult, (domain.domain_id, user.user_id, target_date))

    assert saved_day is not None
    assert saved_day.notes == "Focused coding session"
    assert saved_result is not None
    assert saved_result.status == "WIN"
    assert saved_result.mvd_reason is None


def test_coding_domain_loss_workflow(db_session):
    user, domain = _create_user_and_domain(db_session, "workflow_loss", minimum=2, is_primary=False)
    target_date = date(2026, 3, 3)

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="Fell short on tasks"))

    task1 = Task(description="Solve LeetCode problem", domain_id=domain.domain_id, user_id=user.user_id)
    task2 = Task(description="Build habit tracker", domain_id=domain.domain_id, user_id=user.user_id)
    task3 = Task(description="Read documentation", domain_id=domain.domain_id, user_id=user.user_id)
    db_session.add_all([task1, task2, task3])
    db_session.commit()

    logs = [
        DailyLog(task_id=task1.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=task2.task_id, user_id=user.user_id, date=target_date, completed=False),
        DailyLog(task_id=task3.task_id, user_id=user.user_id, date=target_date, completed=False),
    ]
    db_session.add_all(logs)
    db_session.commit()

    result = compute_domain(
        tasks=[{"done": log.completed} for log in logs],
        minimum=domain.minimum,
        mvd_tasks=[],
        mvd_status=False,
    )
    assert result == "LOSS"

    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=result,
        )
    )
    db_session.commit()

    saved_result = db_session.get(DomainResult, (domain.domain_id, user.user_id, target_date))
    assert saved_result is not None
    assert saved_result.status == "LOSS"
    assert saved_result.mvd_reason is None


def test_mvd_workflow(db_session):
    user, domain = _create_user_and_domain(db_session, "workflow_mvd", minimum=3, is_primary=True)
    target_date = date(2026, 3, 4)

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="Travel day, low energy"))

    task1 = Task(description="MVD task 1", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=True)
    task2 = Task(description="MVD task 2", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=True)
    task3 = Task(description="Normal task", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=False)
    db_session.add_all([task1, task2, task3])
    db_session.commit()

    log1 = DailyLog(task_id=task1.task_id, user_id=user.user_id, date=target_date, completed=True)
    log2 = DailyLog(task_id=task2.task_id, user_id=user.user_id, date=target_date, completed=True)
    log3 = DailyLog(task_id=task3.task_id, user_id=user.user_id, date=target_date, completed=False)
    db_session.add_all([log1, log2, log3])
    db_session.commit()

    result = compute_domain(
        tasks=[{"done": log1.completed}, {"done": log2.completed}, {"done": log3.completed}],
        minimum=domain.minimum,
        mvd_tasks=[{"done": log1.completed}, {"done": log2.completed}],
        mvd_status=True,
    )
    assert result == "MVD"

    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=result,
            mvd_reason="Low energy recovery day",
        )
    )
    db_session.commit()

    saved_result = db_session.get(DomainResult, (domain.domain_id, user.user_id, target_date))
    assert saved_result is not None
    assert saved_result.status == "MVD"
    assert saved_result.mvd_reason == "Low energy recovery day"


def test_mvd_failure_workflow():
    result = compute_domain(
        tasks=[],
        minimum=2,
        mvd_tasks=[{"done": True}, {"done": False}],
        mvd_status=True,
    )
    assert result == "LOSS"


def test_mvd_without_mvd_tasks():
    with pytest.raises(ValueError):
        compute_domain(
            tasks=[],
            minimum=2,
            mvd_tasks=[],
            mvd_status=True,
        )
