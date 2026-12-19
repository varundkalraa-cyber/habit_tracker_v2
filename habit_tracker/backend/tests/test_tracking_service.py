from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import threading

import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.database.db import enable_sqlite_foreign_keys
from app.models.daily_logs import DailyLog
from app.models.domain_results import DomainResult
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User
from app.services.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.services.tracking_service import grade_domain_day, upsert_daily_log, upsert_day_notes


def _create_user(db_session, username: str = "alice") -> User:
    user = User(username=username, password_hash="hashed-password")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _create_domain(
    db_session,
    user_id: int,
    name: str = "Coding",
    minimum: int = 2,
    *,
    is_active: bool = True,
) -> Domain:
    domain = Domain(
        user_id=user_id,
        domain_name=name,
        minimum=minimum,
        is_primary=True,
        is_active=is_active,
    )
    db_session.add(domain)
    db_session.commit()
    db_session.refresh(domain)
    return domain


def _create_task(
    db_session,
    user_id: int,
    domain_id: int,
    description: str = "Solve problem",
    *,
    is_mvd: bool = False,
    is_active: bool = True,
    active_from: date | None = None,
) -> Task:
    task = Task(
        user_id=user_id,
        domain_id=domain_id,
        description=description,
        is_mvd=is_mvd,
        is_active=is_active,
        active_from=active_from,
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    return task


def test_sqlite_connection_sets_busy_timeout_5000(db_session):
    timeout = db_session.execute(text("PRAGMA busy_timeout")).scalar()
    assert timeout == 5000


def test_upsert_day_notes_creates_and_updates_preserving_created_at(db_session):
    user = _create_user(db_session)
    today = date(2026, 5, 10)

    created = upsert_day_notes(
        db_session,
        user_id=user.user_id,
        target_date=today,
        notes="Initial reflection",
        today=today,
    )
    assert created.user_id == user.user_id
    assert created.date == today
    assert created.notes == "Initial reflection"
    assert created.created_at is not None
    original_created_at = created.created_at

    updated = upsert_day_notes(
        db_session,
        user_id=user.user_id,
        target_date=today,
        notes="Updated reflection",
        today=today,
    )
    assert updated.user_id == user.user_id
    assert updated.date == today
    assert updated.notes == "Updated reflection"
    assert updated.created_at == original_created_at

    cleared = upsert_day_notes(
        db_session,
        user_id=user.user_id,
        target_date=today,
        notes=None,
        today=today,
    )
    assert cleared.notes is None
    assert cleared.created_at == original_created_at


def test_upsert_day_notes_rejects_future_date(db_session):
    user = _create_user(db_session)
    today = date(2026, 5, 10)

    with pytest.raises(DomainValidationError) as exc_info:
        upsert_day_notes(
            db_session,
            user_id=user.user_id,
            target_date=today + timedelta(days=1),
            notes="Tomorrow",
            today=today,
        )

    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "FUTURE_DATE_NOT_ALLOWED"


def test_upsert_daily_log_creates_and_updates_draft_without_creating_domain_result(db_session):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, minimum=2)
    task = _create_task(db_session, user.user_id, domain.domain_id)
    today = date(2026, 5, 10)

    created = upsert_daily_log(
        db_session,
        user_id=user.user_id,
        task_id=task.task_id,
        target_date=today,
        completed=True,
        feedback="Finished first set",
        today=today,
    )
    assert created.task_id == task.task_id
    assert created.user_id == user.user_id
    assert created.date == today
    assert created.completed is True
    assert created.feedback == "Finished first set"

    updated = upsert_daily_log(
        db_session,
        user_id=user.user_id,
        task_id=task.task_id,
        target_date=today,
        completed=False,
        feedback=None,
        today=today,
    )
    assert updated.completed is False
    assert updated.feedback is None

    results = db_session.scalars(select(DomainResult)).all()
    assert results == []


def test_upsert_daily_log_error_guardrails(db_session):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    domain = _create_domain(db_session, alice.user_id)
    active_task = _create_task(db_session, alice.user_id, domain.domain_id, "Active")
    inactive_task = _create_task(
        db_session, alice.user_id, domain.domain_id, "Inactive", is_active=False
    )
    archived_domain = _create_domain(
        db_session, alice.user_id, name="Archived", is_active=False
    )
    task_in_archived_domain = _create_task(
        db_session, alice.user_id, archived_domain.domain_id, "In archived"
    )
    today = date(2026, 5, 10)

    # Future date -> 422 FUTURE_DATE_NOT_ALLOWED
    with pytest.raises(DomainValidationError) as exc_future:
        upsert_daily_log(
            db_session,
            user_id=alice.user_id,
            task_id=active_task.task_id,
            target_date=today + timedelta(days=1),
            completed=True,
            today=today,
        )
    assert exc_future.value.status_code == 422
    assert exc_future.value.code == "FUTURE_DATE_NOT_ALLOWED"

    # Missing task -> 404 TASK_NOT_FOUND
    with pytest.raises(NotFoundError) as exc_missing:
        upsert_daily_log(
            db_session,
            user_id=alice.user_id,
            task_id=999999,
            target_date=today,
            completed=True,
            today=today,
        )
    assert exc_missing.value.status_code == 404
    assert exc_missing.value.code == "TASK_NOT_FOUND"

    # Foreign user task -> 404 TASK_NOT_FOUND
    with pytest.raises(NotFoundError) as exc_foreign:
        upsert_daily_log(
            db_session,
            user_id=bob.user_id,
            task_id=active_task.task_id,
            target_date=today,
            completed=True,
            today=today,
        )
    assert exc_foreign.value.status_code == 404
    assert exc_foreign.value.code == "TASK_NOT_FOUND"

    # Archived parent domain -> 409 DOMAIN_ARCHIVED
    with pytest.raises(ConflictError) as exc_archived:
        upsert_daily_log(
            db_session,
            user_id=alice.user_id,
            task_id=task_in_archived_domain.task_id,
            target_date=today,
            completed=True,
            today=today,
        )
    assert exc_archived.value.status_code == 409
    assert exc_archived.value.code == "DOMAIN_ARCHIVED"

    # Inactive task -> 409 TASK_INACTIVE
    with pytest.raises(ConflictError) as exc_inactive:
        upsert_daily_log(
            db_session,
            user_id=alice.user_id,
            task_id=inactive_task.task_id,
            target_date=today,
            completed=True,
            today=today,
        )
    assert exc_inactive.value.status_code == 409
    assert exc_inactive.value.code == "TASK_INACTIVE"

    # Feedback > 200 chars -> 422
    with pytest.raises(DomainValidationError) as exc_feedback:
        upsert_daily_log(
            db_session,
            user_id=alice.user_id,
            task_id=active_task.task_id,
            target_date=today,
            completed=True,
            feedback="x" * 201,
            today=today,
        )
    assert exc_feedback.value.status_code == 422


def test_grade_domain_day_from_saved_drafts_ignores_inactive_and_defaults_missing_to_false(
    db_session,
):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, minimum=2)
    t1 = _create_task(db_session, user.user_id, domain.domain_id, "Task 1")
    t2 = _create_task(db_session, user.user_id, domain.domain_id, "Task 2")
    t_inactive = _create_task(
        db_session, user.user_id, domain.domain_id, "Old task", is_active=False
    )
    today = date(2026, 5, 10)

    # Save a completed log for t1 and a historical completed log for inactive task.
    # t2 has no DailyLog -> must count as False, so total active done = 1 < minimum (2) -> LOSS.
    upsert_daily_log(
        db_session,
        user_id=user.user_id,
        task_id=t1.task_id,
        target_date=today,
        completed=True,
        today=today,
    )
    db_session.add(
        DailyLog(
            task_id=t_inactive.task_id,
            user_id=user.user_id,
            date=today,
            completed=True,
        )
    )
    db_session.commit()

    loss_result = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=today,
        today=today,
    )
    assert loss_result.status == "LOSS"
    assert loss_result.mvd_reason is None

    # Complete t2 -> re-grade -> WIN
    upsert_daily_log(
        db_session,
        user_id=user.user_id,
        task_id=t2.task_id,
        target_date=today,
        completed=True,
        today=today,
    )
    win_result = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=today,
        today=today,
    )
    assert win_result.status == "WIN"
    assert win_result.mvd_reason is None


def test_grade_domain_day_basic_guardrails(db_session):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    active_domain = _create_domain(db_session, alice.user_id, name="Coding")
    archived_domain = _create_domain(
        db_session, alice.user_id, name="Archived", is_active=False
    )
    today = date(2026, 5, 10)

    # Future date -> 422
    with pytest.raises(DomainValidationError) as exc_future:
        grade_domain_day(
            db_session,
            user_id=alice.user_id,
            domain_id=active_domain.domain_id,
            target_date=today + timedelta(days=1),
            today=today,
        )
    assert exc_future.value.status_code == 422
    assert exc_future.value.code == "FUTURE_DATE_NOT_ALLOWED"

    # Missing domain -> 404
    with pytest.raises(NotFoundError) as exc_missing:
        grade_domain_day(
            db_session,
            user_id=alice.user_id,
            domain_id=999999,
            target_date=today,
            today=today,
        )
    assert exc_missing.value.status_code == 404
    assert exc_missing.value.code == "DOMAIN_NOT_FOUND"

    # Foreign domain -> 404
    with pytest.raises(NotFoundError) as exc_foreign:
        grade_domain_day(
            db_session,
            user_id=bob.user_id,
            domain_id=active_domain.domain_id,
            target_date=today,
            today=today,
        )
    assert exc_foreign.value.status_code == 404
    assert exc_foreign.value.code == "DOMAIN_NOT_FOUND"

    # Archived domain -> 409
    with pytest.raises(ConflictError) as exc_archived:
        grade_domain_day(
            db_session,
            user_id=alice.user_id,
            domain_id=archived_domain.domain_id,
            target_date=today,
            today=today,
        )
    assert exc_archived.value.status_code == 409
    assert exc_archived.value.code == "DOMAIN_ARCHIVED"


def test_grade_domain_day_atomic_inline_logs_commit_and_rollback_on_mvd_error(db_session):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, minimum=2)
    t1 = _create_task(db_session, user.user_id, domain.domain_id, "Task 1", is_mvd=True)
    t2 = _create_task(db_session, user.user_id, domain.domain_id, "Task 2")
    today = date(2026, 5, 10)

    # Atomic failure: inline task logs MUST roll back when MVD reason is missing
    with pytest.raises(DomainValidationError) as exc_info:
        grade_domain_day(
            db_session,
            user_id=user.user_id,
            domain_id=domain.domain_id,
            target_date=today,
            mvd_status=True,
            mvd_reason="   ",
            tasks=[
                {"task_id": t1.task_id, "completed": True, "feedback": "Should rollback"},
                {"task_id": t2.task_id, "completed": False, "feedback": None},
            ],
            today=today,
        )
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "MVD_REASON_REQUIRED"

    assert db_session.scalars(select(DailyLog)).all() == []
    assert db_session.scalars(select(DomainResult)).all() == []

    # Atomic success: inline logs and DomainResult committed together
    result = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=today,
        mvd_status=False,
        tasks=[
            {"task_id": t1.task_id, "completed": True, "feedback": "Great"},
            {"task_id": t2.task_id, "completed": True, "feedback": "Done"},
        ],
        today=today,
    )
    assert result.status == "WIN"
    assert result.mvd_reason is None

    logs = db_session.scalars(
        select(DailyLog).where(DailyLog.user_id == user.user_id, DailyLog.date == today)
    ).all()
    assert len(logs) == 2
    assert {log.task_id: (log.completed, log.feedback) for log in logs} == {
        t1.task_id: (True, "Great"),
        t2.task_id: (True, "Done"),
    }


def test_grade_domain_day_rejects_invalid_inline_task_ids_and_long_feedback(db_session):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    d1 = _create_domain(db_session, alice.user_id, name="Coding", minimum=1)
    d2 = _create_domain(db_session, alice.user_id, name="Fitness", minimum=1)
    bob_domain = _create_domain(db_session, bob.user_id, name="BobDomain", minimum=1)

    active_t = _create_task(db_session, alice.user_id, d1.domain_id, "Active")
    inactive_t = _create_task(
        db_session, alice.user_id, d1.domain_id, "Inactive", is_active=False
    )
    other_domain_t = _create_task(db_session, alice.user_id, d2.domain_id, "Other domain")
    bob_t = _create_task(db_session, bob.user_id, bob_domain.domain_id, "Bob task")
    today = date(2026, 5, 10)

    invalid_payloads = [
        [{"task_id": 999999, "completed": True}],
        [{"task_id": inactive_t.task_id, "completed": True}],
        [{"task_id": other_domain_t.task_id, "completed": True}],
        [{"task_id": bob_t.task_id, "completed": True}],
        [
            {"task_id": active_t.task_id, "completed": True},
            {"task_id": active_t.task_id, "completed": False},
        ],
    ]
    for bad_tasks in invalid_payloads:
        with pytest.raises(DomainValidationError) as exc_info:
            grade_domain_day(
                db_session,
                user_id=alice.user_id,
                domain_id=d1.domain_id,
                target_date=today,
                tasks=bad_tasks,
                today=today,
            )
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "INVALID_TASK_FOR_DOMAIN"

    # Feedback > 200 chars -> 422
    with pytest.raises(DomainValidationError) as exc_fb:
        grade_domain_day(
            db_session,
            user_id=alice.user_id,
            domain_id=d1.domain_id,
            target_date=today,
            tasks=[{"task_id": active_t.task_id, "completed": True, "feedback": "x" * 201}],
            today=today,
        )
    assert exc_fb.value.status_code == 422


def test_grade_domain_day_mvd_strict_422_errors_and_weekly_cap_backfill(db_session):
    user = _create_user(db_session)
    domain_no_mvd = _create_domain(db_session, user.user_id, name="NoMVD", minimum=1)
    _create_task(db_session, user.user_id, domain_no_mvd.domain_id, "Regular", is_mvd=False)

    domain = _create_domain(db_session, user.user_id, name="Coding", minimum=2)
    mvd_task = _create_task(db_session, user.user_id, domain.domain_id, "MVD task", is_mvd=True)
    today = date(2026, 5, 10)  # Sunday (Mon is 2026-05-04)

    # 1. MVD_REASON_REQUIRED (None and whitespace)
    for bad_reason in (None, "", "   "):
        with pytest.raises(DomainValidationError) as exc_reason:
            grade_domain_day(
                db_session,
                user_id=user.user_id,
                domain_id=domain.domain_id,
                target_date=today,
                mvd_status=True,
                mvd_reason=bad_reason,
                today=today,
            )
        assert exc_reason.value.status_code == 422
        assert exc_reason.value.code == "MVD_REASON_REQUIRED"

    # 2. NO_ACTIVE_MVD_TASKS
    with pytest.raises(DomainValidationError) as exc_no_mvd:
        grade_domain_day(
            db_session,
            user_id=user.user_id,
            domain_id=domain_no_mvd.domain_id,
            target_date=today,
            mvd_status=True,
            mvd_reason="Sick day",
            today=today,
        )
    assert exc_no_mvd.value.status_code == 422
    assert exc_no_mvd.value.code == "NO_ACTIVE_MVD_TASKS"

    # 3. MVD_WEEKLY_LIMIT_EXHAUSTED including backfilling earlier in the week
    # Use 2 MVDs later in the week: Thursday 2026-05-07 and Saturday 2026-05-09
    thu = date(2026, 5, 7)
    sat = date(2026, 5, 9)
    tue = date(2026, 5, 5)

    r_thu = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=thu,
        mvd_status=True,
        mvd_reason="  Travel day  ",
        tasks=[{"task_id": mvd_task.task_id, "completed": True}],
        today=today,
    )
    assert r_thu.status == "MVD"
    assert r_thu.mvd_reason == "Travel day"

    r_sat = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=sat,
        mvd_status=True,
        mvd_reason="Migraine",
        tasks=[{"task_id": mvd_task.task_id, "completed": True}],
        today=today,
    )
    assert r_sat.status == "MVD"

    # Backfilling Tuesday (earlier in the same Mon-Sun week) as MVD must fail with 422!
    with pytest.raises(DomainValidationError) as exc_cap:
        grade_domain_day(
            db_session,
            user_id=user.user_id,
            domain_id=domain.domain_id,
            target_date=tue,
            mvd_status=True,
            mvd_reason="Backfill attempt",
            tasks=[{"task_id": mvd_task.task_id, "completed": True}],
            today=today,
        )
    assert exc_cap.value.status_code == 422
    assert exc_cap.value.code == "MVD_WEEKLY_LIMIT_EXHAUSTED"
    # Verify inline log for Tuesday rolled back
    assert db_session.get(DailyLog, (mvd_task.task_id, user.user_id, tue)) is None


def test_grade_domain_day_regrading_self_exclusion_and_clearing_mvd_reason(db_session):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, minimum=2)
    t1 = _create_task(db_session, user.user_id, domain.domain_id, "MVD task", is_mvd=True)
    t2 = _create_task(db_session, user.user_id, domain.domain_id, "Regular task", is_mvd=False)
    today = date(2026, 5, 10)  # Sunday
    mon = date(2026, 5, 4)
    wed = date(2026, 5, 6)

    # Use both weekly MVDs on Mon and Wed
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=mon,
        mvd_status=True,
        mvd_reason="Sick",
        tasks=[{"task_id": t1.task_id, "completed": True}],
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=wed,
        mvd_status=True,
        mvd_reason="Travel",
        tasks=[{"task_id": t1.task_id, "completed": True}],
        today=today,
    )

    # Re-grading Wed as MVD again is allowed (self-exclusion on weekly cap)
    regraded_mvd = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=wed,
        mvd_status=True,
        mvd_reason="Updated travel reason",
        tasks=[{"task_id": t1.task_id, "completed": True}],
        today=today,
    )
    assert regraded_mvd.status == "MVD"
    assert regraded_mvd.mvd_reason == "Updated travel reason"

    # Re-grading Wed with mvd_status=True but missed MVD task -> LOSS and mvd_reason cleared!
    mvd_loss = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=wed,
        mvd_status=True,
        mvd_reason="Still tried",
        tasks=[{"task_id": t1.task_id, "completed": False}],
        today=today,
    )
    assert mvd_loss.status == "LOSS"
    assert mvd_loss.mvd_reason is None

    # Re-grading Mon from MVD -> WIN clears mvd_reason = None
    regraded_win = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=mon,
        mvd_status=False,
        mvd_reason="Ignored reason",
        tasks=[
            {"task_id": t1.task_id, "completed": True},
            {"task_id": t2.task_id, "completed": True},
        ],
        today=today,
    )
    assert regraded_win.status == "WIN"
    assert regraded_win.mvd_reason is None


def _make_file_sqlite_sessionmaker(tmp_path):
    db_file = tmp_path / "concurrent_tracking.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, session_factory


def test_concurrent_grading_same_domain_and_date_both_succeed(tmp_path):
    engine, session_factory = _make_file_sqlite_sessionmaker(tmp_path)
    try:
        with session_factory() as setup_session:
            user = _create_user(setup_session, "alice")
            domain = _create_domain(setup_session, user.user_id, name="Coding", minimum=1)
            task = _create_task(setup_session, user.user_id, domain.domain_id, "Code")
            user_id = user.user_id
            domain_id = domain.domain_id
            task_id = task.task_id

        today = date(2026, 5, 10)
        barrier = threading.Barrier(2)

        def worker():
            with session_factory() as session:
                barrier.wait()
                return grade_domain_day(
                    session,
                    user_id=user_id,
                    domain_id=domain_id,
                    target_date=today,
                    tasks=[{"task_id": task_id, "completed": True, "feedback": "concurrent"}],
                    today=today,
                ).status

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker)
            f2 = pool.submit(worker)
            statuses = [f1.result(), f2.result()]

        assert statuses == ["WIN", "WIN"]

        with session_factory() as verify_session:
            rows = verify_session.scalars(
                select(DomainResult).where(
                    DomainResult.domain_id == domain_id,
                    DomainResult.user_id == user_id,
                    DomainResult.date == today,
                )
            ).all()
            assert len(rows) == 1
            assert rows[0].status == "WIN"
    finally:
        engine.dispose()


def test_concurrent_mvd_grading_serializes_weekly_cap_exactly_one_succeeds(tmp_path):
    engine, session_factory = _make_file_sqlite_sessionmaker(tmp_path)
    try:
        today = date(2026, 5, 10)  # Sunday
        mon = date(2026, 5, 4)
        tue = date(2026, 5, 5)
        wed = date(2026, 5, 6)

        with session_factory() as setup_session:
            user = _create_user(setup_session, "alice")
            domain = _create_domain(setup_session, user.user_id, name="Coding", minimum=2)
            mvd_task = _create_task(
                setup_session, user.user_id, domain.domain_id, "MVD task", is_mvd=True
            )
            # Use 1 MVD already on Monday -> only 1 MVD remaining in Mon-Sun week
            grade_domain_day(
                setup_session,
                user_id=user.user_id,
                domain_id=domain.domain_id,
                target_date=mon,
                mvd_status=True,
                mvd_reason="First MVD",
                tasks=[{"task_id": mvd_task.task_id, "completed": True}],
                today=today,
            )
            user_id = user.user_id
            domain_id = domain.domain_id
            mvd_task_id = mvd_task.task_id

        barrier = threading.Barrier(2)

        def worker(target_day: date):
            with session_factory() as session:
                barrier.wait()
                try:
                    res = grade_domain_day(
                        session,
                        user_id=user_id,
                        domain_id=domain_id,
                        target_date=target_day,
                        mvd_status=True,
                        mvd_reason=f"MVD on {target_day.isoformat()}",
                        tasks=[{"task_id": mvd_task_id, "completed": True}],
                        today=today,
                    )
                    return ("OK", res.status)
                except DomainValidationError as exc:
                    return ("ERR", exc.code)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker, tue)
            f2 = pool.submit(worker, wed)
            outcomes = [f1.result(), f2.result()]

        assert sorted(outcomes) == [
            ("ERR", "MVD_WEEKLY_LIMIT_EXHAUSTED"),
            ("OK", "MVD"),
        ]

        with session_factory() as verify_session:
            mvd_rows = verify_session.scalars(
                select(DomainResult).where(
                    DomainResult.domain_id == domain_id,
                    DomainResult.user_id == user_id,
                    DomainResult.status == "MVD",
                )
            ).all()
            assert len(mvd_rows) == 2
    finally:
        engine.dispose()


def test_concurrent_grading_with_prior_shared_read_lock_serializes_cleanly(tmp_path):
    engine, session_factory = _make_file_sqlite_sessionmaker(tmp_path)
    try:
        today = date(2026, 5, 10)  # Sunday
        mon = date(2026, 5, 4)
        tue = date(2026, 5, 5)
        wed = date(2026, 5, 6)

        with session_factory() as setup_session:
            user = _create_user(setup_session, "alice")
            domain = _create_domain(setup_session, user.user_id, name="Coding", minimum=2)
            mvd_task = _create_task(
                setup_session, user.user_id, domain.domain_id, "MVD task", is_mvd=True
            )
            grade_domain_day(
                setup_session,
                user_id=user.user_id,
                domain_id=domain.domain_id,
                target_date=mon,
                mvd_status=True,
                mvd_reason="First MVD",
                tasks=[{"task_id": mvd_task.task_id, "completed": True}],
                today=today,
            )
            user_id = user.user_id
            domain_id = domain.domain_id
            mvd_task_id = mvd_task.task_id

        barrier = threading.Barrier(2)

        def worker(target_day: date):
            with session_factory() as session:
                # Simulate get_current_user holding a SHARED read lock on the session
                loaded_user = session.get(User, user_id)
                assert loaded_user is not None
                barrier.wait()
                try:
                    res = grade_domain_day(
                        session,
                        user_id=user_id,
                        domain_id=domain_id,
                        target_date=target_day,
                        mvd_status=True,
                        mvd_reason=f"MVD on {target_day.isoformat()}",
                        tasks=[{"task_id": mvd_task_id, "completed": True}],
                        today=today,
                    )
                    return ("OK", res.status)
                except DomainValidationError as exc:
                    return ("ERR", exc.code)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker, tue)
            f2 = pool.submit(worker, wed)
            outcomes = [f1.result(), f2.result()]

        assert sorted(outcomes) == [
            ("ERR", "MVD_WEEKLY_LIMIT_EXHAUSTED"),
            ("OK", "MVD"),
        ]
    finally:
        engine.dispose()


def test_grade_domain_day_maps_residual_integrity_error_to_concurrent_modification(
    db_session, monkeypatch
):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, name="Coding", minimum=1)
    task = _create_task(db_session, user.user_id, domain.domain_id, "Solve problem")
    today = date(2026, 5, 10)

    # 1. IntegrityError during inline DailyLog upsert -> 409 CONCURRENT_MODIFICATION
    real_execute = db_session.execute

    def fail_on_daily_log_insert(statement, *args, **kwargs):
        if (
            getattr(statement, "is_insert", False)
            and getattr(statement.table, "name", None) == DailyLog.__tablename__
        ):
            raise IntegrityError("INSERT INTO daily_logs", {}, Exception("simulated race"))
        return real_execute(statement, *args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(db_session, "execute", fail_on_daily_log_insert)
        with pytest.raises(ConflictError) as exc_inline:
            grade_domain_day(
                db_session,
                user_id=user.user_id,
                domain_id=domain.domain_id,
                target_date=today,
                tasks=[{"task_id": task.task_id, "completed": True, "feedback": "race"}],
                today=today,
            )

    assert exc_inline.value.status_code == 409
    assert exc_inline.value.code == "CONCURRENT_MODIFICATION"
    assert db_session.scalars(select(DailyLog)).all() == []
    assert db_session.scalars(select(DomainResult)).all() == []

    # 2. IntegrityError during DomainResult commit -> 409 CONCURRENT_MODIFICATION
    def fail_on_commit():
        raise IntegrityError("INSERT INTO domain_results", {}, Exception("simulated race"))

    with monkeypatch.context() as mp:
        mp.setattr(db_session, "commit", fail_on_commit)
        with pytest.raises(ConflictError) as exc_commit:
            grade_domain_day(
                db_session,
                user_id=user.user_id,
                domain_id=domain.domain_id,
                target_date=today,
                tasks=[{"task_id": task.task_id, "completed": True, "feedback": "race"}],
                today=today,
            )

    assert exc_commit.value.status_code == 409
    assert exc_commit.value.code == "CONCURRENT_MODIFICATION"
    assert db_session.scalars(select(DailyLog)).all() == []
    assert db_session.scalars(select(DomainResult)).all() == []


def test_grade_domain_day_ignores_later_active_from_tasks_on_past_date(db_session):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, minimum=2)
    yesterday = date(2026, 12, 18)
    today = date(2026, 12, 19)

    # MVD task active from yesterday
    t_past = _create_task(
        db_session,
        user.user_id,
        domain.domain_id,
        "Existing MVD task",
        is_mvd=True,
        active_from=yesterday,
    )
    # New MVD task added today (must NOT skew yesterday's MVD grading!)
    _create_task(
        db_session,
        user.user_id,
        domain.domain_id,
        "New MVD task added today",
        is_mvd=True,
        active_from=today,
    )

    # Complete only t_past on yesterday and grade MVD -> should succeed as MVD!
    upsert_daily_log(
        db_session,
        user_id=user.user_id,
        task_id=t_past.task_id,
        target_date=yesterday,
        completed=True,
        today=today,
    )
    result = grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=yesterday,
        mvd_status=True,
        mvd_reason="Recovery day",
        today=today,
    )
    assert result.status == "MVD"
    assert result.mvd_reason == "Recovery day"
