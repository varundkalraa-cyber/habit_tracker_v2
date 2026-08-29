from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from database.db import SessionLocal, engine
from database.base import Base

from models.users import User
from models.secondary import Secondary


Base.metadata.create_all(bind=engine)


def create_test_user(session):
    user = User(
        username=f"secondary_test_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def test_valid_secondary():
    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="Reading",
            description="Secondary domain test",
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()
        session.refresh(secondary)

        assert secondary.domain_id is not None
        assert secondary.created_at is not None
        assert secondary.user_id == user.user_id

        print("[PASS] Valid Secondary creation")


def test_null_domain_name():
    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name=None,
            description="Should fail",
            user_id=user.user_id
        )

        session.add(secondary)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL domain_name rejected")
            return

        raise AssertionError(
            "NULL domain_name was accepted"
        )


def test_null_user_id():
    with SessionLocal() as session:

        secondary = Secondary(
            domain_name="No User",
            description="Should fail",
            user_id=None
        )

        session.add(secondary)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] NULL user_id rejected")
            return

        raise AssertionError(
            "NULL user_id was accepted"
        )


def test_invalid_user_id():
    with SessionLocal() as session:

        secondary = Secondary(
            domain_name="Ghost User",
            description="Should fail",
            user_id=999999
        )

        session.add(secondary)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()
            print("[PASS] Nonexistent user_id rejected")
            return

        raise AssertionError(
            "Nonexistent user_id was accepted"
        )


def test_nullable_description():
    with SessionLocal() as session:

        user = create_test_user(session)

        secondary = Secondary(
            domain_name="No Description",
            description=None,
            user_id=user.user_id
        )

        session.add(secondary)
        session.commit()

        assert secondary.description is None

        print("[PASS] NULL description accepted")