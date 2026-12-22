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


def test_zero_minimum_rejected_for_primary_and_allowed_for_secondary(db_session):
    user = create_test_user(db_session)

    secondary = Domain(
        domain_name="Secondary Zero Minimum",
        is_primary=False,
        minimum=0,
        user_id=user.user_id,
    )
    db_session.add(secondary)
    db_session.commit()
    assert secondary.minimum == 0

    primary = Domain(
        domain_name="Primary Zero Minimum",
        is_primary=True,
        minimum=0,
        user_id=user.user_id,
    )
    db_session.add(primary)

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


def test_domain_is_active_defaults_to_true(db_session):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name="Active By Default",
        minimum=1,
        user_id=user.user_id,
    )

    db_session.add(domain)
    db_session.commit()
    db_session.refresh(domain)

    assert domain.is_active is True


@pytest.mark.parametrize("blank_name", ["", "   "])
def test_blank_domain_name_rejected(db_session, blank_name):
    user = create_test_user(db_session)

    domain = Domain(
        domain_name=blank_name,
        minimum=1,
        user_id=user.user_id,
    )

    db_session.add(domain)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_duplicate_active_domain_name_case_insensitive_rejected(db_session):
    user = create_test_user(db_session)

    first = Domain(
        domain_name="Coding",
        minimum=2,
        user_id=user.user_id,
    )
    db_session.add(first)
    db_session.commit()

    duplicate = Domain(
        domain_name="coding",
        minimum=1,
        user_id=user.user_id,
    )
    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_archived_domain_name_reusable_by_new_active_domain(db_session):
    user = create_test_user(db_session)

    archived = Domain(
        domain_name="Fitness",
        minimum=2,
        is_active=False,
        user_id=user.user_id,
    )
    db_session.add(archived)
    db_session.commit()

    recreated = Domain(
        domain_name="fitness",
        minimum=3,
        is_active=True,
        user_id=user.user_id,
    )
    db_session.add(recreated)
    db_session.commit()
    db_session.refresh(recreated)

    assert recreated.domain_id != archived.domain_id
    assert recreated.is_active is True


def test_same_active_domain_name_allowed_for_different_users(db_session):
    user_one = create_test_user(db_session)
    user_two = create_test_user(db_session)

    d1 = Domain(domain_name="Coding", minimum=2, user_id=user_one.user_id)
    d2 = Domain(domain_name="coding", minimum=1, user_id=user_two.user_id)

    db_session.add_all([d1, d2])
    db_session.commit()

    assert d1.domain_id != d2.domain_id

