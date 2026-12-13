import pytest
from datetime import date, timedelta
from uuid import uuid4

from app.models.users import User
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.daily_logs import DailyLog
from app.models.domain_results import DomainResult

from app.logic.compute_day_result import compute_domain
from app.logic.compute_streak import streak
from app.logic.warning import warn
from app.logic.mvd import check_mvd_limit


def test_full_habit_workflow(db_session):
    session = db_session

    # ============================================================
    # 1. CREATE USER
    # ============================================================

    user = User(
        username=f"integration_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    # ============================================================
    # 2. CREATE DOMAIN
    # ============================================================

    domain = Domain(
        domain_name=f"Coding_{uuid4().hex[:8]}",
        description="Integration test domain",
        is_primary=True,
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    # ============================================================
    # 3. CREATE TASKS
    # ============================================================

    task1 = Task(
        description="Solve LeetCode",
        domain_id=domain.domain_id,
        user_id=user.user_id,
        is_mvd=True,
        is_active=True
    )

    task2 = Task(
        description="Work on habit tracker",
        domain_id=domain.domain_id,
        user_id=user.user_id,
        is_mvd=True,
        is_active=True
    )

    task3 = Task(
        description="Read documentation",
        domain_id=domain.domain_id,
        user_id=user.user_id,
        is_mvd=False,
        is_active=True
    )

    session.add_all([task1, task2, task3])
    session.commit()

    # ============================================================
    # 4. CREATE TODAY'S DAILY LOGS
    # ============================================================

    today = date.today()

    log1 = DailyLog(
        task_id=task1.task_id,
        user_id=user.user_id,
        date=today,
        completed=True
    )

    log2 = DailyLog(
        task_id=task2.task_id,
        user_id=user.user_id,
        date=today,
        completed=True
    )

    log3 = DailyLog(
        task_id=task3.task_id,
        user_id=user.user_id,
        date=today,
        completed=True
    )

    session.add_all([log1, log2, log3])
    session.commit()

    # ============================================================
    # 5. PREPARE DATA FOR DOMAIN LOGIC
    # ============================================================

    tasks = [
        {"done": log1.completed},
        {"done": log2.completed},
        {"done": log3.completed}
    ]

    minimum = 2

    mvd_tasks = [
        {"done": log1.completed},
        {"done": log2.completed}
    ]

    mvd_status = False

    # ============================================================
    # 6. COMPUTE DOMAIN RESULT
    # ============================================================

    result = compute_domain(
        tasks=tasks,
        minimum=minimum,
        mvd_tasks=mvd_tasks,
        mvd_status=mvd_status
    )

    assert result == "WIN"

    # ============================================================
    # 7. SAVE DOMAIN RESULT
    # ============================================================

    domain_result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=today,
        status=result
    )

    session.add(domain_result)
    session.commit()

    # ============================================================
    # 8. READ DOMAIN RESULT BACK
    # ============================================================

    saved_result = session.get(
        DomainResult,
        (domain.domain_id, user.user_id, today)
    )

    assert saved_result is not None
    assert saved_result.status == "WIN"

    # ============================================================
    # 9. BUILD HISTORY FROM DATABASE
    # ============================================================

    results = (
        session.query(DomainResult)
        .filter(
            DomainResult.domain_id == domain.domain_id,
            DomainResult.user_id == user.user_id
        )
        .order_by(DomainResult.date)
        .all()
    )

    history = [r.status for r in results]
    dated_history = [{"date": r.date, "status": r.status} for r in results]

    assert history == ["WIN"]

    # ============================================================
    # 10. CALCULATE STREAK
    # ============================================================

    streak_result = streak(dated_history)

    assert streak_result["current_streak"] == 1
    assert streak_result["misses"] == 0
    assert streak_result["misses_in_week"] == 0
    assert streak_result["mvd_in_week"] == 0
    assert streak_result["window_reset"] is False
    assert streak_result["consecutive_mvd_warning"] is False

    # ============================================================
    # 11. CALCULATE WARNINGS
    # ============================================================

    warning_result = warn(dated_history)

    assert warning_result["weekly_misses"] == 0
    assert warning_result["weekly_mvd"] == 0
    assert warning_result["window_reset"] is False
    assert warning_result["consecutive_mvd_warning"] is False

    # ============================================================
    # 12. CHECK MVD LIMIT
    # ============================================================

    remaining_mvd = check_mvd_limit(dated_history, today=today)

    assert remaining_mvd == 2

    print("[PASS] Full habit workflow integration")


def test_multi_day_domain_history(db_session):
    session = db_session
    # ============================================================
    # 1. CREATE USER
    # ============================================================

    user = User(
        username=f"multi_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    # ============================================================
    # 2. CREATE DOMAIN
    # ============================================================

    domain = Domain(
        domain_name=f"Coding_{uuid4().hex[:8]}",
        description="Multi-day integration test",
        is_primary=True,
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    # ============================================================
    # 3. CREATE TASKS
    # ============================================================

    task1 = Task(
        description="Coding task",
        domain_id=domain.domain_id,
        user_id=user.user_id,
        is_mvd=True,
        is_active=True
    )

    task2 = Task(
        description="Study documentation",
        domain_id=domain.domain_id,
        user_id=user.user_id,
        is_mvd=False,
        is_active=True
    )

    session.add_all([task1, task2])
    session.commit()

    # ============================================================
    # 4. CREATE 7 DAYS OF RESULTS
    #
    # Day 1 → WIN
    # Day 2 → WIN
    # Day 3 → LOSS
    # Day 4 → WIN
    # Day 5 → MVD
    # Day 6 → WIN
    # Day 7 → WIN
    # ============================================================

    statuses = [
        "WIN",
        "WIN",
        "LOSS",
        "WIN",
        "MVD",
        "WIN",
        "WIN"
    ]

    start_date = date(2026, 3, 2)  # Monday
    end_date = start_date + timedelta(days=6)  # Sunday

    for i, status in enumerate(statuses):
        result = DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=start_date + timedelta(days=i),
            status=status,
            mvd_reason="Recovery day" if status == "MVD" else None
        )

        session.add(result)

    session.commit()

    # ============================================================
    # 5. READ HISTORY FROM DATABASE
    # ============================================================

    results = (
        session.query(DomainResult)
        .filter(
            DomainResult.domain_id == domain.domain_id,
            DomainResult.user_id == user.user_id
        )
        .order_by(DomainResult.date)
        .all()
    )

    history = [result.status for result in results]
    dated_history = [{"date": result.date, "status": result.status} for result in results]

    assert history == statuses

    # ============================================================
    # 6. CALCULATE STREAK
    # ============================================================

    streak_result = streak(dated_history)

    # Single LOSS + single MVD pause without resetting: all 5 WINs count
    assert streak_result["current_streak"] == 5

    # One LOSS in the 7-day history
    assert streak_result["misses"] == 1
    assert streak_result["misses_in_week"] == 1

    # One MVD in the 7-day history
    assert streak_result["mvd_in_week"] == 1
    assert streak_result["window_reset"] is False
    assert streak_result["consecutive_mvd_warning"] is False

    # ============================================================
    # 7. CALCULATE WARNINGS
    # ============================================================

    warning_result = warn(dated_history)

    assert warning_result["weekly_misses"] == 1
    assert warning_result["weekly_mvd"] == 1

    # No two LOSS within the last 4 days
    assert warning_result["window_reset"] is False

    # Not 2 consecutive MVDs ending on latest day
    assert warning_result["consecutive_mvd_warning"] is False

    # ============================================================
    # 8. CHECK MVD LIMIT
    # ============================================================

    remaining_mvd = check_mvd_limit(dated_history, today=end_date)

    assert remaining_mvd == 1

    print("[PASS] Multi-day domain history integration")

def test_same_domain_three_consecutive_mvds_break_streak():

    history = [
        {"date": date(2026, 3, 7), "status": "WIN"},
        {"date": date(2026, 3, 8), "status": "MVD"},
        {"date": date(2026, 3, 9), "status": "MVD"},
        {"date": date(2026, 3, 10), "status": "MVD"},
    ]

    result = streak(history)

    assert result["current_streak"] == 0

    print("[PASS] Three consecutive MVDs in same domain break streak")


def test_different_domains_mvd_are_independent():

    coding_history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "MVD"},
        {"date": date(2026, 3, 4), "status": "WIN"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    fitness_history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "WIN"},
        {"date": date(2026, 3, 4), "status": "MVD"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    coding_result = streak(coding_history)
    fitness_result = streak(fitness_history)

    assert coding_result["current_streak"] == 3
    assert fitness_result["current_streak"] == 3

    print("[PASS] MVDs from different domains remain independent")

def test_two_mvds_exhaust_weekly_limit():

    start = date(2026, 3, 2)  # Monday
    statuses = ["WIN", "MVD", "WIN", "WIN", "MVD", "WIN", "WIN"]
    history = [
        {"date": start + timedelta(days=i), "status": s}
        for i, s in enumerate(statuses)
    ]

    remaining = check_mvd_limit(history, today=date(2026, 3, 8))

    assert remaining == 0

    print("[PASS] Two MVDs exhaust weekly allowance")


def test_one_mvd_leaves_one_available():

    start = date(2026, 3, 2)  # Monday
    statuses = ["WIN", "WIN", "MVD", "WIN", "WIN", "WIN", "WIN"]
    history = [
        {"date": start + timedelta(days=i), "status": s}
        for i, s in enumerate(statuses)
    ]

    remaining = check_mvd_limit(history, today=date(2026, 3, 8))

    assert remaining == 1

    print("[PASS] One MVD leaves one available")


def test_mvd_limit_only_uses_current_week_window():

    start = date(2026, 3, 1)  # Sunday (prior week)
    statuses = ["MVD", "WIN", "WIN", "WIN", "WIN", "WIN", "WIN", "WIN"]
    history = [
        {"date": start + timedelta(days=i), "status": s}
        for i, s in enumerate(statuses)
    ]

    remaining = check_mvd_limit(history, today=date(2026, 3, 8))

    assert remaining == 2

    print("[PASS] MVD outside current week does not count")


def test_duplicate_domain_result_fails(db_session):
    session = db_session

    user = User(
        username=f"dup_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    domain = Domain(
        domain_name=f"Coding_{uuid4().hex[:8]}",
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    today = date.today()

    result1 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=today,
        status="WIN"
    )

    result2 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=today,
        status="LOSS"
    )

    session.add(result1)
    session.commit()

    session.add(result2)

    with pytest.raises(Exception):
        session.commit()

    session.rollback()

    print("[PASS] Duplicate domain result rejected")

def test_same_domain_different_dates_allowed(db_session):
    session = db_session

    user = User(
        username=f"dates_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    domain = Domain(
        domain_name=f"Coding_{uuid4().hex[:8]}",
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    result1 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 28),
        status="WIN"
    )

    result2 = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date(2026, 8, 29),
        status="LOSS"
    )

    session.add_all([result1, result2])
    session.commit()

    saved = (
        session.query(DomainResult)
        .filter_by(
            domain_id=domain.domain_id,
            user_id=user.user_id
        )
        .all()
    )

    assert len(saved) == 2

    print("[PASS] Same domain/user on different dates allowed")

def test_invalid_domain_result_status_fails(db_session):
    session = db_session

    user = User(
        username=f"status_{uuid4().hex[:8]}",
        password_hash="fake_hash"
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    domain = Domain(
        domain_name=f"Coding_{uuid4().hex[:8]}",
        minimum=2,
        user_id=user.user_id
    )

    session.add(domain)
    session.commit()
    session.refresh(domain)

    result = DomainResult(
        domain_id=domain.domain_id,
        user_id=user.user_id,
        date=date.today(),
        status="PAUSED"
    )

    session.add(result)

    with pytest.raises(Exception):
        session.commit()

    session.rollback()

    print("[PASS] Invalid DomainResult status rejected")


