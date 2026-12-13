from uuid import uuid4
from datetime import date

from sqlalchemy.exc import IntegrityError

from app.models.users import User
from app.models.domains import Domain
from app.models.domain_results import DomainResult


def create_test_user(session):
    user = User(
        username=f"result_test_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user


def create_test_domain(session, user):
    domain = Domain(
        domain_name=f"result_domain_{uuid4().hex[:8]}",
        description="DomainResult test domain",
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    return domain


def test_valid_domain_result(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="WIN"
    )

    session.add(result)
    session.commit()

    assert result.domain_id == domain.domain_id
    assert result.user_id == user.user_id
    assert result.status == "WIN"

    print("[PASS] Valid DomainResult creation")


def test_all_valid_statuses(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    results = [
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=date(2026, 8, 25),
            status="WIN"
        ),
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=date(2026, 8, 26),
            status="LOSS"
        ),
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=date(2026, 8, 27),
            status="MVD",
            mvd_reason="Sick day recovery"
        )
    ]

    session.add_all(results)
    session.commit()

    assert results[0].mvd_reason is None
    assert results[1].mvd_reason is None
    assert results[2].mvd_reason == "Sick day recovery"

    print("[PASS] WIN / LOSS / MVD accepted")


def test_mvd_with_null_reason_rejected(db_session):
    user = create_test_user(db_session)
    domain = create_test_domain(db_session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 27),
        status="MVD",
        mvd_reason=None,
    )
    db_session.add(result)

    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return

    raise AssertionError("MVD with NULL mvd_reason was accepted")


def test_mvd_with_blank_reason_rejected(db_session):
    user = create_test_user(db_session)
    domain = create_test_domain(db_session, user)

    for blank in ("", "   "):
        result = DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=date(2026, 8, 27),
            status="MVD",
            mvd_reason=blank,
        )
        db_session.add(result)

        try:
            db_session.commit()
        except IntegrityError:
            db_session.rollback()
        else:
            raise AssertionError(f"MVD with blank mvd_reason {blank!r} was accepted")


def test_invalid_status(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="PAUSED"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] Invalid status rejected")
        return

    raise AssertionError(
        "Invalid status was accepted"
    )


def test_null_status(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status=None
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL status rejected")
        return

    raise AssertionError(
        "NULL status was accepted"
    )


def test_null_domain_id(db_session):
    session = db_session

    user = create_test_user(session)

    result = DomainResult(
        domain_id=None,
        user_id=user.user_id,
        date=date.today(),
        status="WIN"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL domain_id rejected")
        return

    raise AssertionError(
        "NULL domain_id was accepted"
    )


def test_null_user_id(db_session):
    session = db_session

    domain_user = create_test_user(session)
    domain = create_test_domain(session, domain_user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=None,
        date=date.today(),
        status="WIN"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL user_id rejected")
        return

    raise AssertionError(
        "NULL user_id was accepted"
    )


def test_null_date(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=None,
        status="WIN"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] NULL date rejected")
        return

    raise AssertionError(
        "NULL date was accepted"
    )


def test_invalid_domain_id(db_session):
    session = db_session

    user = create_test_user(session)

    result = DomainResult(
        domain_id=999999,
        user_id=user.user_id,
        date=date.today(),
        status="WIN"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] Nonexistent domain_id rejected")
        return

    raise AssertionError(
        "Nonexistent domain_id was accepted"
    )


def test_invalid_user_id(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=999999,
        date=date.today(),
        status="WIN"
    )

    session.add(result)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] Nonexistent user_id rejected")
        return

    raise AssertionError(
        "Nonexistent user_id was accepted"
    )


def test_duplicate_domain_result(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result1 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="WIN"
    )

    session.add(result1)
    session.commit()

    result2 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="LOSS"
    )

    session.add(result2)

    try:
        session.commit()

    except IntegrityError:
        session.rollback()
        print("[PASS] Duplicate domain/user/date rejected")
        return

    raise AssertionError(
        "Duplicate domain/user/date was accepted"
    )


def test_different_dates_allowed(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result1 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 25),
        status="WIN"
    )

    result2 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 26),
        status="LOSS"
    )

    session.add_all([result1, result2])
    session.commit()

    print("[PASS] Same domain/user allowed on different dates")


def test_domain_result_relationship(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="WIN"
    )

    session.add(result)
    session.commit()

    session.refresh(result)

    assert result.domain.domain_id == domain.domain_id
    assert result.domain.domain_name == domain.domain_name

    print("[PASS] DomainResult -> Domain relationship works")


def test_domain_results_relationship(db_session):
    session = db_session

    user = create_test_user(session)
    domain = create_test_domain(session, user)

    result1 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 25),
        status="WIN"
    )

    result2 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 26),
        status="MVD",
        mvd_reason="Travel schedule"
    )

    session.add_all([result1, result2])
    session.commit()

    session.refresh(domain)

    dates = {result.date for result in domain.results}

    assert date(2026, 8, 25) in dates
    assert date(2026, 8, 26) in dates

    print("[PASS] Domain -> DomainResults relationship works")