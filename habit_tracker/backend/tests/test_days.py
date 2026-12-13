from datetime import date, timezone
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Day
from app.models.users import User


def create_test_user(session):
    user = User(
        username=f"day_test_{uuid4().hex[:8]}",
        password_hash="fake_hash",
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_valid_day_creation_and_schema_boundaries(db_session):
    user = create_test_user(db_session)

    day = Day(
        user_id=user.user_id,
        date=date(2026, 3, 10),
        notes="High focus morning, tired evening",
    )
    db_session.add(day)
    db_session.commit()
    db_session.refresh(day)

    assert day.user_id == user.user_id
    assert day.date == date(2026, 3, 10)
    assert day.notes == "High focus morning, tired evening"
    assert day.created_at is not None

    # Timezone-aware UTC column and default
    assert Day.__table__.c.created_at.type.timezone is True
    generated = Day.__table__.c.created_at.default.arg(None)
    assert generated.tzinfo is timezone.utc

    # Day stores metadata only — no duplicated MVD state
    column_names = set(Day.__table__.columns.keys())
    assert "is_mvd" not in column_names
    assert "mvd_reason" not in column_names
    assert not hasattr(Day, "is_mvd")
    assert not hasattr(Day, "mvd_reason")


def test_nullable_notes_accepted(db_session):
    user = create_test_user(db_session)

    day = Day(
        user_id=user.user_id,
        date=date(2026, 3, 11),
        notes=None,
    )
    db_session.add(day)
    db_session.commit()

    assert day.notes is None


def test_duplicate_user_date_rejected(db_session):
    user = create_test_user(db_session)
    target_date = date(2026, 3, 12)

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="First"))
    db_session.commit()

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="Second"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_different_dates_and_different_users_allowed(db_session):
    user1 = create_test_user(db_session)
    user2 = create_test_user(db_session)

    d1 = Day(user_id=user1.user_id, date=date(2026, 3, 10), notes="U1 D1")
    d2 = Day(user_id=user1.user_id, date=date(2026, 3, 11), notes="U1 D2")
    d3 = Day(user_id=user2.user_id, date=date(2026, 3, 10), notes="U2 D1")

    db_session.add_all([d1, d2, d3])
    db_session.commit()

    assert db_session.get(Day, (user1.user_id, date(2026, 3, 10))) is not None
    assert db_session.get(Day, (user1.user_id, date(2026, 3, 11))) is not None
    assert db_session.get(Day, (user2.user_id, date(2026, 3, 10))) is not None


def test_invalid_user_id_rejected(db_session):
    day = Day(user_id=999999, date=date(2026, 3, 10), notes="Ghost user")
    db_session.add(day)

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_null_user_id_rejected(db_session):
    day = Day(user_id=None, date=date(2026, 3, 10))
    db_session.add(day)

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_null_date_rejected(db_session):
    user = create_test_user(db_session)
    day = Day(user_id=user.user_id, date=None)
    db_session.add(day)

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_day_bidirectional_relationship(db_session):
    user = create_test_user(db_session)

    day1 = Day(user_id=user.user_id, date=date(2026, 3, 10), notes="Day 1")
    day2 = Day(user_id=user.user_id, date=date(2026, 3, 11), notes="Day 2")
    db_session.add_all([day1, day2])
    db_session.commit()

    db_session.refresh(user)
    db_session.refresh(day1)

    assert day1.user.user_id == user.user_id
    assert day1.user.username == user.username
    assert {d.date for d in user.days} == {date(2026, 3, 10), date(2026, 3, 11)}
