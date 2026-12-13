from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.models.users import User
from app.models.domains import Domain


def create_test_user(session):
    user = User(
        username=f"domain_test_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def test_valid_domain(db_session):
    session = db_session

    user = create_test_user(session)

    domain = Domain(
        domain_name="Test Coding",
        description="Domain created for testing",
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    assert domain.domain_id is not None
    assert domain.created_at is not None
    assert domain.is_primary is False
    assert domain.user_id == user.user_id

    print("[PASS] Valid domain creation")


def test_null_domain_name(db_session):
    session = db_session

    user = create_test_user(session)

    domain = Domain(
        domain_name=None,
        description="Should fail",
        user_id=user.user_id
    )

    session.add(domain)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL domain_name rejected")
        return

    raise AssertionError(
        "NULL domain_name was accepted"
    )


def test_null_user_id(db_session):
    session = db_session

    domain = Domain(
        domain_name="Invalid User Domain",
        description="Should fail",
        user_id=None
    )

    session.add(domain)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL user_id rejected")
        return

    raise AssertionError(
        "NULL user_id was accepted"
    )


def test_invalid_user_id(db_session):
    session = db_session

    domain = Domain(
        domain_name="Ghost Domain",
        description="Should fail",
        user_id=999999
    )

    session.add(domain)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] Nonexistent user_id rejected")
        return

    raise AssertionError(
        "Nonexistent user_id was accepted"
    )


def test_nullable_description(db_session):
    session = db_session

    user = create_test_user(session)

    domain = Domain(
        domain_name="No Description",
        description=None,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()

    assert domain.domain_id is not None

    print("[PASS] NULL description accepted")


def test_domain_user_relationship(db_session):
    session = db_session

    user = create_test_user(session)

    domain = Domain(
        domain_name="Relationship Test",
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()

    assert domain.user.user_id == user.user_id
    assert domain.user.username == user.username

    print("[PASS] Domain -> User relationship works")