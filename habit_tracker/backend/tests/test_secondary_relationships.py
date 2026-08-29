from uuid import uuid4

from database.db import SessionLocal

from models.users import User
from models.secondary import Secondary
from models.secondary_tasks import SecondaryTask


def create_test_user(session):
    user = User(
        username=f"relationship_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def test_user_to_secondary_domains_relationship():

    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="Reading",
            description="Read books",
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()
        session.refresh(user)

        domains = user.secondary_domains

        assert len(domains) == 1
        assert domains[0].domain_id == secondary.domain_id
        assert domains[0].domain_name == "Reading"

        print("[PASS] User -> Secondary relationship works")


def test_secondary_to_user_relationship():

    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="Business",
            description="Business work",
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()
        session.refresh(secondary)

        assert secondary.user.user_id == user.user_id
        assert secondary.user.username == user.username

        print("[PASS] Secondary -> User relationship works")


def test_secondary_to_tasks_relationship():

    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="Reading",
            description="Reading domain",
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()
        session.refresh(secondary)

        task1 = SecondaryTask(
            description="Read 20 pages",
            domain_id=secondary.domain_id,
            user_id=user.user_id,
            is_active=True
        )

        task2 = SecondaryTask(
            description="Write notes",
            domain_id=secondary.domain_id,
            user_id=user.user_id,
            is_active=True
        )

        session.add_all([task1, task2])
        session.commit()
        session.refresh(secondary)

        tasks = secondary.tasks

        assert len(tasks) == 2

        descriptions = {task.description for task in tasks}

        assert "Read 20 pages" in descriptions
        assert "Write notes" in descriptions

        print("[PASS] Secondary -> SecondaryTask relationship works")


def test_task_to_secondary_relationship():

    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="Fitness",
            description="Fitness domain",
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()

        task = SecondaryTask(
            description="Pushups",
            domain_id=secondary.domain_id,
            user_id=user.user_id,
            is_active=True
        )

        session.add(task)
        session.commit()
        session.refresh(task)

        assert task.domain.domain_id == secondary.domain_id
        assert task.domain.domain_name == "Fitness"

        print("[PASS] SecondaryTask -> Secondary relationship works")