from datetime import date

from sqlalchemy.exc import IntegrityError

from database.db import SessionLocal, engine
from database.base import Base

from uuid import uuid4

from models.users import User
from models.domains import Domain
from models.tasks import Task
from models.daily_logs import DailyLog


Base.metadata.create_all(bind=engine)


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


def test_valid_daily_log():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        log = DailyLog(
            user_id=user.user_id,
            task_id=task.task_id,
            date=date.today(),
            completed=True,
            feedback="Completed successfully"
        )

        session.add(log)
        session.commit()

        assert log.task_id == task.task_id
        assert log.date == date.today()
        assert log.completed is True
        assert log.feedback == "Completed successfully"

        print("[PASS] Valid DailyLog creation")


def test_null_task_id():
    with SessionLocal() as session:

        log = DailyLog(
            task_id=None,
            date=date.today(),
            completed=True
        )

        session.add(log)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL task_id rejected")
            return

        raise AssertionError("NULL task_id was accepted")


def test_null_date():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        log = DailyLog(
            task_id=task.task_id,
            date=None,
            completed=True
        )

        session.add(log)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL date rejected")
            return

        raise AssertionError("NULL date was accepted")


def test_null_completed():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        log = DailyLog(
            task_id=task.task_id,
            date=date.today(),
            completed=None
        )

        session.add(log)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL completed rejected")
            return

        raise AssertionError("NULL completed was accepted")


def test_nullable_feedback():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        log = DailyLog(
            user_id=user.user_id,
            task_id=task.task_id,
            date=date.today(),
            completed=False,
            feedback=None
        )

        session.add(log)
        session.commit()

        assert log.feedback is None

        print("[PASS] NULL feedback accepted")


def test_invalid_task_id():
    with SessionLocal() as session:

        log = DailyLog(
            task_id=999999,
            date=date.today(),
            completed=True
        )

        session.add(log)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] Nonexistent task_id rejected")
            return

        raise AssertionError(
            "Nonexistent task_id was accepted"
        )


def test_duplicate_daily_log():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        today = date.today()

        first_log = DailyLog(
            user_id=user.user_id,
            task_id=task.task_id,
            date=today,
            completed=True
        )

        session.add(first_log)
        session.commit()

        second_log = DailyLog(
            task_id=task.task_id,
            date=today,
            completed=False
        )

        session.add(second_log)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] Duplicate task/date DailyLog rejected")
            return

        raise AssertionError(
            "Duplicate task/date DailyLog was accepted"
        )


def test_different_dates_allowed():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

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

        session.add_all([log1, log2])
        session.commit()

        print("[PASS] Same task allowed on different dates")


def test_daily_log_task_relationship():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

        log = DailyLog(
            user_id=user.user_id,
            task_id=task.task_id,
            date=date.today(),
            completed=True
        )

        session.add(log)
        session.commit()

        session.refresh(log)

        assert log.task.task_id == task.task_id

        print("[PASS] DailyLog -> Task relationship works")


def test_task_daily_logs_relationship():
    with SessionLocal() as session:

        user = create_test_user(session)
        task = create_test_task(session, user)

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

        session.add_all([log1, log2])
        session.commit()

        session.refresh(task)

        dates = {log.date for log in task.daily_logs}

        assert date(2026, 8, 25) in dates
        assert date(2026, 8, 26) in dates

        print("[PASS] Task -> DailyLogs relationship works")