from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from database.db import SessionLocal, engine
from database.base import Base

from models.users import User
from models.domains import Domain
from models.tasks import Task


Base.metadata.create_all(bind=engine)


def create_test_user(session):
    user = User(
        username=f"task_test_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def create_test_domain(session, user_id):
    domain = Domain(
        domain_name=f"domain_{uuid4().hex[:8]}",
        description="Task test domain",
        user_id=user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    return domain


def test_valid_task():
    with SessionLocal() as session:

        user = create_test_user(session)
        domain = create_test_domain(session, user.user_id)

        task = Task(
            user_id=user.user_id,
            description="Complete SQLAlchemy testing",
            domain_id=domain.domain_id
        )

        session.add(task)
        session.commit()
        session.refresh(task)

        assert task.task_id is not None
        assert task.created_at is not None
        assert task.is_mvd is False
        assert task.is_active is True
        assert task.domain_id == domain.domain_id

        print("[PASS] Valid task creation")


def test_null_description():
    with SessionLocal() as session:

        user = create_test_user(session)
        domain = create_test_domain(session, user.user_id)

        task = Task(
            user_id=user.user_id,
            description=None,
            domain_id=domain.domain_id
        )

        session.add(task)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL description rejected")
            return

        raise AssertionError(
            "NULL description was accepted"
        )


def test_blank_description():
    with SessionLocal() as session:

        user = create_test_user(session)
        domain = create_test_domain(session, user.user_id)

        task = Task(
            user_id=user.user_id,
            description="   ",
            domain_id=domain.domain_id
        )

        session.add(task)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] Blank description rejected")
            return

        raise AssertionError(
            "Blank description was accepted"
        )


def test_null_domain_id():
    with SessionLocal() as session:

        user = create_test_user(session)

        task = Task(
            user_id=user.user_id,
            description="Invalid domain test",
            domain_id=None
        )

        session.add(task)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL domain_id rejected")
            return

        raise AssertionError(
            "NULL domain_id was accepted"
        )


def test_invalid_domain_id():
    with SessionLocal() as session:

        user = create_test_user(session)

        task = Task(
            user_id=user.user_id,
            description="Ghost domain test",
            domain_id=999999
        )

        session.add(task)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] Nonexistent domain_id rejected")
            return

        raise AssertionError(
            "Nonexistent domain_id was accepted"
        )


def test_task_domain_relationship():
    with SessionLocal() as session:

        user = create_test_user(session)
        domain = create_test_domain(session, user.user_id)

        task = Task(
            user_id=user.user_id,
            description="Relationship test",
            domain_id=domain.domain_id
        )

        session.add(task)
        session.commit()
        session.refresh(task)

        assert task.domain.domain_id == domain.domain_id
        assert task.domain.domain_name == domain.domain_name

        print("[PASS] Task -> Domain relationship works")


def test_domain_tasks_relationship():
    with SessionLocal() as session:

        user = create_test_user(session)
        domain = create_test_domain(session, user.user_id)

        task1 = Task(
            user_id=user.user_id,
            description="First task",
            domain_id=domain.domain_id
        )

        task2 = Task(
            user_id=user.user_id,
            description="Second task",
            domain_id=domain.domain_id
        )

        session.add_all([task1, task2])
        session.commit()

        session.refresh(domain)

        task_ids = {task.task_id for task in domain.tasks}

        assert task1.task_id in task_ids
        assert task2.task_id in task_ids

        print("[PASS] Domain -> Tasks relationship works")