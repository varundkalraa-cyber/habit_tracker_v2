from datetime import date, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.logic.compute_day_result import compute_domain
from app.logic.compute_streak import streak
from app.logic.mvd import check_mvd_limit
from app.logic.warning import warn
from app.models.daily_logs import DailyLog
from app.models.days import Day
from app.models.domain_results import DomainResult
from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User


def _create_user(session, prefix: str) -> User:
    user = User(
        username=f"{prefix}_{uuid4().hex[:8]}",
        password_hash="fake_hash",
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _create_domain(
    session,
    user: User,
    name: str,
    minimum: int = 2,
    is_primary: bool = True,
) -> Domain:
    domain = Domain(
        domain_name=name,
        description=f"{name} integration domain",
        is_primary=is_primary,
        minimum=minimum,
        user_id=user.user_id,
    )
    session.add(domain)
    session.commit()
    session.refresh(domain)
    return domain


def _load_dated_history(session, domain: Domain, user: User) -> list[dict]:
    results = (
        session.query(DomainResult)
        .filter(
            DomainResult.domain_id == domain.domain_id,
            DomainResult.user_id == user.user_id,
        )
        .order_by(DomainResult.date)
        .all()
    )
    return [{"date": r.date, "status": r.status} for r in results]


def test_full_habit_workflow(db_session):
    user = _create_user(db_session, "integration")
    domain = _create_domain(db_session, user, "Coding", minimum=2, is_primary=True)
    target_date = date(2026, 3, 2)  # Monday

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="Strong start to the week"))

    task1 = Task(description="Solve LeetCode", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=True)
    task2 = Task(description="Work on habit tracker", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=True)
    task3 = Task(description="Read documentation", domain_id=domain.domain_id, user_id=user.user_id, is_mvd=False)
    db_session.add_all([task1, task2, task3])
    db_session.commit()

    logs = [
        DailyLog(task_id=task1.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=task2.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=task3.task_id, user_id=user.user_id, date=target_date, completed=True),
    ]
    db_session.add_all(logs)
    db_session.commit()

    result = compute_domain(
        tasks=[{"done": log.completed} for log in logs],
        minimum=domain.minimum,
        mvd_tasks=[{"done": logs[0].completed}, {"done": logs[1].completed}],
        mvd_status=False,
    )
    assert result == "WIN"

    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=result,
        )
    )
    db_session.commit()

    saved_day = db_session.get(Day, (user.user_id, target_date))
    assert saved_day is not None
    assert saved_day.notes == "Strong start to the week"

    dated_history = _load_dated_history(db_session, domain, user)
    assert dated_history == [{"date": target_date, "status": "WIN"}]

    streak_result = streak(dated_history)
    assert streak_result == {
        "current_streak": 1,
        "misses": 0,
        "misses_in_week": 0,
        "mvd_in_week": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }

    warning_result = warn(dated_history)
    assert warning_result == {
        "weekly_misses": 0,
        "weekly_mvd": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }

    assert check_mvd_limit(dated_history, today=target_date) == 2


def test_independent_same_day_domain_outcomes_with_day_metadata(db_session):
    user = _create_user(db_session, "same_day")
    coding = _create_domain(db_session, user, "Coding", minimum=2, is_primary=True)
    studying = _create_domain(db_session, user, "Studying", minimum=2, is_primary=False)
    target_date = date(2026, 3, 4)

    db_session.add(Day(user_id=user.user_id, date=target_date, notes="Busy exam week"))

    coding_mvd_task = Task(description="LeetCode", domain_id=coding.domain_id, user_id=user.user_id, is_mvd=True)
    coding_regular_task = Task(description="Backend work", domain_id=coding.domain_id, user_id=user.user_id, is_mvd=False)
    studying_mvd_task = Task(description="Flashcards", domain_id=studying.domain_id, user_id=user.user_id, is_mvd=True)
    studying_regular_task = Task(description="Chapter exercises", domain_id=studying.domain_id, user_id=user.user_id, is_mvd=False)
    db_session.add_all([coding_mvd_task, coding_regular_task, studying_mvd_task, studying_regular_task])
    db_session.commit()

    coding_logs = [
        DailyLog(task_id=coding_mvd_task.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=coding_regular_task.task_id, user_id=user.user_id, date=target_date, completed=True),
    ]
    studying_logs = [
        DailyLog(task_id=studying_mvd_task.task_id, user_id=user.user_id, date=target_date, completed=True),
        DailyLog(task_id=studying_regular_task.task_id, user_id=user.user_id, date=target_date, completed=False),
    ]
    db_session.add_all(coding_logs + studying_logs)
    db_session.commit()

    coding_status = compute_domain(
        tasks=[{"done": log.completed} for log in coding_logs],
        minimum=coding.minimum,
        mvd_tasks=[{"done": log.completed} for log in coding_logs if log.task.is_mvd],
        mvd_status=False,
    )
    studying_status = compute_domain(
        tasks=[{"done": log.completed} for log in studying_logs],
        minimum=studying.minimum,
        mvd_tasks=[{"done": log.completed} for log in studying_logs if log.task.is_mvd],
        mvd_status=True,
    )

    assert coding_status == "WIN"
    assert studying_status == "MVD"

    db_session.add_all([
        DomainResult(
            domain_id=coding.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=coding_status,
            mvd_reason=None,
        ),
        DomainResult(
            domain_id=studying.domain_id,
            user_id=user.user_id,
            date=target_date,
            status=studying_status,
            mvd_reason="Exhausted after coding sprint",
        ),
    ])
    db_session.commit()

    saved_day = db_session.get(Day, (user.user_id, target_date))
    saved_coding = db_session.get(DomainResult, (coding.domain_id, user.user_id, target_date))
    saved_studying = db_session.get(DomainResult, (studying.domain_id, user.user_id, target_date))

    assert saved_day is not None
    assert saved_day.notes == "Busy exam week"
    assert saved_coding.status == "WIN"
    assert saved_coding.mvd_reason is None
    assert saved_studying.status == "MVD"
    assert saved_studying.mvd_reason == "Exhausted after coding sprint"

    coding_hist = _load_dated_history(db_session, coding, user)
    studying_hist = _load_dated_history(db_session, studying, user)
    assert streak(coding_hist)["current_streak"] == 1
    assert streak(studying_hist)["current_streak"] == 0
    assert check_mvd_limit(coding_hist, today=target_date) == 2
    assert check_mvd_limit(studying_hist, today=target_date) == 1


def test_multi_day_loss_and_mvd_pause_without_reset(db_session):
    user = _create_user(db_session, "multi_pause")
    domain = _create_domain(db_session, user, "Coding", minimum=2, is_primary=True)

    # Mon..Sun 2026-03-02 .. 2026-03-08: LOSS (Wed) + MVD (Fri) within 4 days pause without resetting
    statuses = ["WIN", "WIN", "LOSS", "WIN", "MVD", "WIN", "WIN"]
    start_date = date(2026, 3, 2)
    end_date = date(2026, 3, 8)

    for i, status in enumerate(statuses):
        db_session.add(
            DomainResult(
                domain_id=domain.domain_id,
                user_id=user.user_id,
                date=start_date + timedelta(days=i),
                status=status,
                mvd_reason="Recovery day" if status == "MVD" else None,
            )
        )
    db_session.commit()

    dated_history = _load_dated_history(db_session, domain, user)

    streak_result = streak(dated_history)
    assert streak_result["current_streak"] == 5
    assert streak_result["misses"] == 1
    assert streak_result["misses_in_week"] == 1
    assert streak_result["mvd_in_week"] == 1
    assert streak_result["window_reset"] is False
    assert streak_result["consecutive_mvd_warning"] is False

    warning_result = warn(dated_history)
    assert warning_result == {
        "weekly_misses": 1,
        "weekly_mvd": 1,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }

    assert check_mvd_limit(dated_history, today=end_date) == 1


def test_weekly_mvd_cap_exhaustion_rejects_mvd_and_grades_normally(db_session):
    user = _create_user(db_session, "cap_exhaust")
    domain = _create_domain(db_session, user, "Coding", minimum=2, is_primary=True)

    # Mon MVD, Tue WIN, Wed MVD -> 2 MVDs used in week of 2026-03-02
    db_session.add_all([
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 2), status="MVD", mvd_reason="Sick"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 3), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 4), status="MVD", mvd_reason="Travel"),
    ])
    db_session.commit()

    thursday = date(2026, 3, 5)
    dated_history = _load_dated_history(db_session, domain, user)
    remaining_mvd = check_mvd_limit(dated_history, today=thursday)
    assert remaining_mvd == 0

    # Because 0 weekly MVDs remain, MVD mode cannot be activated; grade normally against domain.minimum
    mvd_allowed = remaining_mvd > 0
    assert mvd_allowed is False

    # User completes only 1 of 2 tasks (the MVD task) -> graded normally as LOSS since 1 < domain.minimum (2)
    status_below_min = compute_domain(
        tasks=[{"done": True}, {"done": False}],
        minimum=domain.minimum,
        mvd_tasks=[{"done": True}],
        mvd_status=mvd_allowed,
    )
    assert status_below_min == "LOSS"

    # Completing >= domain.minimum yields WIN
    status_at_min = compute_domain(
        tasks=[{"done": True}, {"done": True}],
        minimum=domain.minimum,
        mvd_tasks=[{"done": True}],
        mvd_status=mvd_allowed,
    )
    assert status_at_min == "WIN"

    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=thursday,
            status=status_below_min,
        )
    )
    db_session.commit()

    saved = db_session.get(DomainResult, (domain.domain_id, user.user_id, thursday))
    assert saved.status == "LOSS"
    assert saved.mvd_reason is None


def test_cross_week_three_consecutive_mvds_reset_streak_while_weekly_cap_resets_monday(db_session):
    user = _create_user(db_session, "cross_week")
    domain = _create_domain(db_session, user, "Fitness", minimum=2, is_primary=True)

    # Sat Mar 7 WIN, Sun Mar 8 MVD, Mon Mar 9 MVD (2 consecutive -> warn), Tue Mar 10 MVD (3 consecutive -> reset)
    db_session.add_all([
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 6), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 7), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 8), status="MVD", mvd_reason="Sore legs"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 9), status="MVD", mvd_reason="Still sore"),
    ])
    db_session.commit()

    # After 2 consecutive MVDs (Sun -> Mon): streak preserved at 2, consecutive_mvd_warning is True, weekly cap reset on Monday (1 left)
    two_mvd_history = _load_dated_history(db_session, domain, user)
    two_mvd_streak = streak(two_mvd_history)
    two_mvd_warn = warn(two_mvd_history)
    assert two_mvd_streak["current_streak"] == 2
    assert two_mvd_streak["consecutive_mvd_warning"] is True
    assert two_mvd_warn["consecutive_mvd_warning"] is True
    assert check_mvd_limit(two_mvd_history, today=date(2026, 3, 9)) == 1

    # Add 3rd consecutive MVD on Tue Mar 10 -> resets streak to 0 and exhausts new week's cap
    db_session.add(
        DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=date(2026, 3, 10),
            status="MVD",
            mvd_reason="Third recovery day",
        )
    )
    db_session.commit()

    three_mvd_history = _load_dated_history(db_session, domain, user)
    three_mvd_streak = streak(three_mvd_history)
    assert three_mvd_streak["current_streak"] == 0
    assert three_mvd_streak["window_reset"] is False
    assert three_mvd_streak["consecutive_mvd_warning"] is False
    assert check_mvd_limit(three_mvd_history, today=date(2026, 3, 10)) == 0


def test_unlogged_calendar_day_treated_as_loss_end_to_end(db_session):
    user = _create_user(db_session, "unlogged_gap")
    domain = _create_domain(db_session, user, "Studying", minimum=1, is_primary=True)

    # Mar 2 WIN, Mar 3 WIN, Mar 4 LOSS, [Mar 5 unlogged -> LOSS], Mar 6 WIN
    db_session.add_all([
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 2), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 3), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 4), status="LOSS"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 6), status="WIN"),
    ])
    db_session.commit()

    dated_history = _load_dated_history(db_session, domain, user)
    streak_result = streak(dated_history)
    warning_result = warn(dated_history)

    # Unlogged Mar 5 counts as 2nd LOSS in 4-day window -> resets streak on Mar 5; Mar 6 starts new streak of 1
    assert streak_result["current_streak"] == 1
    assert streak_result["misses"] == 2
    assert streak_result["misses_in_week"] == 2
    assert streak_result["window_reset"] is True
    assert warning_result["weekly_misses"] == 2
    assert warning_result["window_reset"] is True


def test_duplicate_domain_result_fails(db_session):
    user = _create_user(db_session, "dup")
    domain = _create_domain(db_session, user, "Coding", minimum=2)
    target_date = date(2026, 3, 10)

    db_session.add(
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=target_date, status="WIN")
    )
    db_session.commit()

    db_session.add(
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=target_date, status="LOSS")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_same_domain_different_dates_allowed(db_session):
    user = _create_user(db_session, "dates")
    domain = _create_domain(db_session, user, "Coding", minimum=2)

    db_session.add_all([
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 8, 28), status="WIN"),
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 8, 29), status="LOSS"),
    ])
    db_session.commit()

    saved = (
        db_session.query(DomainResult)
        .filter_by(domain_id=domain.domain_id, user_id=user.user_id)
        .all()
    )
    assert len(saved) == 2


def test_invalid_domain_result_status_fails(db_session):
    user = _create_user(db_session, "status")
    domain = _create_domain(db_session, user, "Coding", minimum=2)

    db_session.add(
        DomainResult(domain_id=domain.domain_id, user_id=user.user_id, date=date(2026, 3, 10), status="PAUSED")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
