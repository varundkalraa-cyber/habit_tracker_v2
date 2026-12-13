from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.database.base import Base
from app.models.domains import Domain
from app.models.users import User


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
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Test Coding",
        description="Domain created for testing",
        minimum=2,
        user_id=user.user_id
    )

    db_session.add(domain)
    db_session.commit()
    db_session.refresh(domain)

    assert domain.domain_id is not None
    assert domain.created_at is not None
    assert domain.is_primary is False
    assert domain.minimum == 2
    assert domain.user_id == user.user_id


def test_primary_and_secondary_flag_domains_share_model(db_session):
    user = create_test_user(db_session)

    primary = Domain(
        domain_name="Coding",
        minimum=3,
        is_primary=True,
        user_id=user.user_id,
    )
    secondary = Domain(
        domain_name="Reading",
        minimum=1,
        is_primary=False,
        user_id=user.user_id,
    )

    db_session.add_all([primary, secondary])
    db_session.commit()

    assert primary.is_primary is True
    assert secondary.is_primary is False
    assert "secondary_domains" not in Base.metadata.tables
    assert "secondary_task" not in Base.metadata.tables
    assert not hasattr(User, "secondary_domains")


def test_null_minimum_rejected(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Missing Minimum",
        minimum=None,
        user_id=user.user_id,
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_zero_minimum_rejected(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Zero Minimum",
        minimum=0,
        user_id=user.user_id,
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_negative_minimum_rejected(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Negative Minimum",
        minimum=-2,
        user_id=user.user_id,
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_null_domain_name(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name=None,
        description="Should fail",
        minimum=1,
        user_id=user.user_id
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_null_user_id(db_session):
    domain = Domain(
        domain_name="Invalid User Domain",
        description="Should fail",
        minimum=1,
        user_id=None
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_user_id(db_session):
    domain = Domain(
        domain_name="Ghost Domain",
        description="Should fail",
        minimum=1,
        user_id=999999
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_nullable_description(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="No Description",
        description=None,
        minimum=1,
        user_id=user.user_id
    )

    db_session.add(domain)
    db_session.commit()

    assert domain.domain_id is not None


def test_domain_user_relationship(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Relationship Test",
        minimum=2,
        user_id=user.user_id
    )

    db_session.add(domain)
    db_session.commit()

    assert domain.user.user_id == user.user_id
    assert domain.user.username == user.username
