from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.daily_logs import DailyLog
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User


def create_test_user(session):
    user = User(
        username=f"dailylog_test_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def create_test_task(session, user):
    domain = Domain(
        domain_name=f"dailylog_domain_{uuid4().hex[:8]}",
        description="DailyLog test domain",
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    task = Task(
        description="DailyLog test task",
        domain_id=domain.domain_id,
        user_id=user.user_id
    )

    session.add(task)
    session.commit()
    session.refresh(task)

    return task


def test_valid_daily_log(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date.today(),
        completed=True,
        feedback="Completed successfully"
    )

    db_session.add(log)
    db_session.commit()

    assert log.task_id == task.task_id
    assert log.date == date.today()
    assert log.completed is True
    assert log.feedback == "Completed successfully"


def test_null_task_id(db_session):
    user = create_test_user(db_session)

    log = DailyLog(
        user_id=user.user_id,
        task_id=None,
        date=date.today(),
        completed=True
    )

    db_session.add(log)

    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()

    db_session.rollback()
    assert "daily_logs.task_id" in str(exc_info.value)


def test_null_date(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=None,
        completed=True
    )

    db_session.add(log)

    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()

    db_session.rollback()
    assert "daily_logs.date" in str(exc_info.value)


def test_null_completed(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date.today(),
        completed=None
    )

    db_session.add(log)

    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()

    db_session.rollback()
    assert "daily_logs.completed" in str(exc_info.value)


def test_nullable_feedback(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date.today(),
        completed=False,
        feedback=None
    )

    db_session.add(log)
    db_session.commit()

    assert log.feedback is None


def test_invalid_task_id(db_session):
    user = create_test_user(db_session)

    log = DailyLog(
        user_id=user.user_id,
        task_id=999999,
        date=date.today(),
        completed=True
    )

    db_session.add(log)

    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()

    db_session.rollback()
    assert "FOREIGN KEY constraint failed" in str(exc_info.value)


def test_duplicate_daily_log(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    today = date.today()

    first_log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=today,
        completed=True
    )

    db_session.add(first_log)
    db_session.commit()

    second_log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=today,
        completed=False
    )

    db_session.add(second_log)

    with pytest.raises(IntegrityError) as exc_info:
        db_session.commit()

    db_session.rollback()
    assert "UNIQUE constraint failed: daily_logs.task_id, daily_logs.user_id, daily_logs.date" in str(exc_info.value)


def test_different_dates_allowed(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log1 = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date(2026, 8, 25),
        completed=True
    )

    log2 = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date(2026, 8, 26),
        completed=False
    )

    db_session.add_all([log1, log2])
    db_session.commit()


def test_daily_log_task_relationship(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log = DailyLog(
        user_id=user.user_id,
        task_id=task.task_id,
        date=date.today(),
        completed=True
    )

    db_session.add(log)
    db_session.commit()

    db_session.refresh(log)

    assert log.task.task_id == task.task_id


def test_task_daily_logs_relationship(db_session):
    user = create_test_user(db_session)
    task = create_test_task(db_session, user)

    log1 = DailyLog(
        task_id=task.task_id,
        user_id=user.user_id,
        date=date(2026, 8, 25),
        completed=True
    )

    log2 = DailyLog(
        task_id=task.task_id,
        user_id=user.user_id,
        date=date(2026, 8, 26),
        completed=False
    )

    db_session.add_all([log1, log2])
    db_session.commit()

    db_session.refresh(task)

    dates = {log.date for log in task.daily_logs}

    assert date(2026, 8, 25) in dates
    assert date(2026, 8, 26) in dates
