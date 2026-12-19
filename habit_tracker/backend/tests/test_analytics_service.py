from datetime import date, timedelta

import pytest

from app.models.domains import Domain
from app.models.tasks import Task
from app.models.users import User
from app.services.analytics_service import (
    get_dashboard,
    get_day_view,
    get_domain_analytics,
    list_days,
    list_domain_results,
)
from app.services.exceptions import DomainValidationError, NotFoundError
from app.services.tracking_service import (
    grade_domain_day,
    upsert_daily_log,
    upsert_day_notes,
)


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
    minimum: int = 1,
    *,
    is_primary: bool = True,
    is_active: bool = True,
    description: str | None = None,
) -> Domain:
    domain = Domain(
        user_id=user_id,
        domain_name=name,
        description=description,
        minimum=minimum,
        is_primary=is_primary,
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


def test_get_domain_analytics_brand_new_domain_returns_zeroed_metrics_without_warn_error(
    db_session,
):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, name="Coding")
    today = date(2026, 5, 10)

    analytics = get_domain_analytics(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        today=today,
    )

    assert analytics.domain_id == domain.domain_id
    assert analytics.current_streak == 0
    assert analytics.misses == 0
    assert analytics.misses_in_week == 0
    assert analytics.mvd_in_week == 0
    assert analytics.weekly_misses == 0
    assert analytics.weekly_mvd == 0
    assert analytics.window_reset is False
    assert analytics.consecutive_mvd_warning is False
    assert analytics.remaining_mvd_this_week == 2
    assert analytics.graded_today is False
    assert analytics.evaluation_cutoff == today - timedelta(days=1)


def test_get_domain_analytics_independent_per_domain_evaluation_cutoff(db_session):
    user = _create_user(db_session)
    domain_a = _create_domain(db_session, user.user_id, name="Coding", minimum=1)
    task_a = _create_task(db_session, user.user_id, domain_a.domain_id, "Code")

    domain_b = _create_domain(db_session, user.user_id, name="Studying", minimum=1)
    task_b = _create_task(db_session, user.user_id, domain_b.domain_id, "Study")

    today = date(2026, 5, 10)
    yesterday = today - timedelta(days=1)

    # Domain A graded yesterday (WIN) and today (WIN)
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain_a.domain_id,
        target_date=yesterday,
        tasks=[{"task_id": task_a.task_id, "completed": True}],
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain_a.domain_id,
        target_date=today,
        tasks=[{"task_id": task_a.task_id, "completed": True}],
        today=today,
    )

    # Domain B graded yesterday (WIN), ungraded today
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain_b.domain_id,
        target_date=yesterday,
        tasks=[{"task_id": task_b.task_id, "completed": True}],
        today=today,
    )

    analytics_a = get_domain_analytics(
        db_session,
        user_id=user.user_id,
        domain_id=domain_a.domain_id,
        today=today,
    )
    analytics_b = get_domain_analytics(
        db_session,
        user_id=user.user_id,
        domain_id=domain_b.domain_id,
        today=today,
    )

    assert analytics_a.graded_today is True
    assert analytics_a.evaluation_cutoff == today
    assert analytics_a.current_streak == 2
    assert analytics_a.misses == 0

    assert analytics_b.graded_today is False
    assert analytics_b.evaluation_cutoff == yesterday
    assert analytics_b.current_streak == 1
    assert analytics_b.misses == 0
    assert analytics_b.window_reset is False


def test_get_domain_analytics_multi_day_trailing_unlogged_gap_resets_streak(db_session):
    user = _create_user(db_session)
    domain = _create_domain(db_session, user.user_id, name="Coding", minimum=1)
    task = _create_task(db_session, user.user_id, domain.domain_id, "Code")

    today = date(2026, 5, 10)
    five_days_ago = today - timedelta(days=5)  # 2026-05-05

    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        target_date=five_days_ago,
        tasks=[{"task_id": task.task_id, "completed": True}],
        today=today,
    )

    analytics = get_domain_analytics(
        db_session,
        user_id=user.user_id,
        domain_id=domain.domain_id,
        today=today,
    )

    # Cutoff is yesterday (2026-05-09), expanding 05-06, 05-07, 05-08, 05-09 as 4 trailing LOSSes
    assert analytics.graded_today is False
    assert analytics.evaluation_cutoff == today - timedelta(days=1)
    assert analytics.current_streak == 0
    assert analytics.misses == 4
    assert analytics.misses_in_week == 4
    assert analytics.weekly_misses == 4
    assert analytics.window_reset is True


def test_get_domain_analytics_point_in_time_as_of_and_archived_and_tenant_isolation(
    db_session,
):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    domain = _create_domain(db_session, alice.user_id, name="Coding", minimum=1)
    task = _create_task(
        db_session, alice.user_id, domain.domain_id, "Code", is_mvd=True
    )

    mon = date(2026, 5, 4)
    tue = date(2026, 5, 5)
    wed = date(2026, 5, 6)
    thu = date(2026, 5, 7)

    # Mon: WIN, Tue: MVD, Wed: MVD, Thu: LOSS
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        target_date=mon,
        tasks=[{"task_id": task.task_id, "completed": True}],
        today=thu,
    )
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        target_date=tue,
        mvd_status=True,
        mvd_reason="Tired",
        tasks=[{"task_id": task.task_id, "completed": True}],
        today=thu,
    )
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        target_date=wed,
        mvd_status=True,
        mvd_reason="Busy",
        tasks=[{"task_id": task.task_id, "completed": True}],
        today=thu,
    )
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        target_date=thu,
        tasks=[{"task_id": task.task_id, "completed": False}],
        today=thu,
    )

    # Point-in-time before first result (Sun 2026-05-03) -> zeroed metrics
    before_first = get_domain_analytics(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        today=date(2026, 5, 3),
    )
    assert before_first.current_streak == 0
    assert before_first.graded_today is False
    assert before_first.remaining_mvd_this_week == 2

    # Point-in-time on Wednesday (2026-05-06) -> ignores Thursday's LOSS!
    as_of_wed = get_domain_analytics(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        today=wed,
    )
    assert as_of_wed.graded_today is True
    assert as_of_wed.evaluation_cutoff == wed
    assert as_of_wed.current_streak == 1
    assert as_of_wed.misses == 0
    assert as_of_wed.mvd_in_week == 2
    assert as_of_wed.weekly_mvd == 2
    assert as_of_wed.consecutive_mvd_warning is True
    assert as_of_wed.remaining_mvd_this_week == 0

    # Soft-archive domain -> analytics remain readable
    domain.is_active = False
    db_session.commit()
    archived_analytics = get_domain_analytics(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        today=thu,
    )
    assert archived_analytics.domain_id == domain.domain_id
    assert archived_analytics.misses == 1

    # Cross-user isolation & missing domain -> 404 DOMAIN_NOT_FOUND
    with pytest.raises(NotFoundError) as exc_bob:
        get_domain_analytics(
            db_session,
            user_id=bob.user_id,
            domain_id=domain.domain_id,
            today=thu,
        )
    assert exc_bob.value.status_code == 404
    assert exc_bob.value.code == "DOMAIN_NOT_FOUND"

    with pytest.raises(NotFoundError) as exc_missing:
        get_domain_analytics(
            db_session,
            user_id=alice.user_id,
            domain_id=999999,
            today=thu,
        )
    assert exc_missing.value.status_code == 404
    assert exc_missing.value.code == "DOMAIN_NOT_FOUND"


def test_list_domain_results_filtering_ordering_archived_visibility_and_errors(
    db_session,
):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    domain = _create_domain(db_session, alice.user_id, name="Coding", minimum=1)
    task = _create_task(db_session, alice.user_id, domain.domain_id, "Code")

    today = date(2026, 5, 10)
    d1 = date(2026, 5, 6)
    d2 = date(2026, 5, 8)
    d3 = date(2026, 5, 10)

    # Insert out of chronological order
    for d, done in ((d3, True), (d1, True), (d2, False)):
        grade_domain_day(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            target_date=d,
            tasks=[{"task_id": task.task_id, "completed": done}],
            today=today,
        )

    # Soft-archive domain: results must still be readable
    domain.is_active = False
    db_session.commit()

    all_results = list_domain_results(
        db_session, user_id=alice.user_id, domain_id=domain.domain_id
    )
    assert [(r.date, r.status) for r in all_results] == [
        (d1, "WIN"),
        (d2, "LOSS"),
        (d3, "WIN"),
    ]

    filtered = list_domain_results(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        start_date=date(2026, 5, 7),
        end_date=date(2026, 5, 9),
    )
    assert [(r.date, r.status) for r in filtered] == [(d2, "LOSS")]

    # start_date > end_date -> 422 INVALID_DATE_RANGE
    with pytest.raises(DomainValidationError) as exc_range:
        list_domain_results(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            start_date=date(2026, 5, 9),
            end_date=date(2026, 5, 7),
        )
    assert exc_range.value.status_code == 422
    assert exc_range.value.code == "INVALID_DATE_RANGE"

    # Cross-user & missing domain -> 404 DOMAIN_NOT_FOUND
    with pytest.raises(NotFoundError) as exc_bob:
        list_domain_results(
            db_session, user_id=bob.user_id, domain_id=domain.domain_id
        )
    assert exc_bob.value.status_code == 404
    assert exc_bob.value.code == "DOMAIN_NOT_FOUND"


def test_list_days_filtering_ordering_user_isolation_and_invalid_range(db_session):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")
    today = date(2026, 5, 10)

    upsert_day_notes(
        db_session,
        user_id=alice.user_id,
        target_date=date(2026, 5, 9),
        notes="Day 9",
        today=today,
    )
    upsert_day_notes(
        db_session,
        user_id=alice.user_id,
        target_date=date(2026, 5, 5),
        notes="Day 5",
        today=today,
    )
    upsert_day_notes(
        db_session,
        user_id=alice.user_id,
        target_date=date(2026, 5, 7),
        notes="Day 7",
        today=today,
    )
    upsert_day_notes(
        db_session,
        user_id=bob.user_id,
        target_date=date(2026, 5, 7),
        notes="Bob Day 7",
        today=today,
    )

    alice_days = list_days(db_session, user_id=alice.user_id)
    assert [(d.date, d.notes) for d in alice_days] == [
        (date(2026, 5, 5), "Day 5"),
        (date(2026, 5, 7), "Day 7"),
        (date(2026, 5, 9), "Day 9"),
    ]

    ranged_days = list_days(
        db_session,
        user_id=alice.user_id,
        start_date=date(2026, 5, 6),
        end_date=date(2026, 5, 8),
    )
    assert [(d.date, d.notes) for d in ranged_days] == [(date(2026, 5, 7), "Day 7")]

    with pytest.raises(DomainValidationError) as exc_range:
        list_days(
            db_session,
            user_id=alice.user_id,
            start_date=date(2026, 5, 10),
            end_date=date(2026, 5, 1),
        )
    assert exc_range.value.status_code == 422
    assert exc_range.value.code == "INVALID_DATE_RANGE"


def test_get_day_view_historical_visibility_ordering_and_tenant_isolation(db_session):
    alice = _create_user(db_session, "alice")
    bob = _create_user(db_session, "bob")

    today = date(2026, 5, 10)
    past_recorded = date(2026, 5, 8)
    past_unrecorded = date(2026, 5, 9)

    # Secondary active domain created first (lower domain_id)
    secondary = _create_domain(
        db_session,
        alice.user_id,
        name="Reading",
        minimum=1,
        is_primary=False,
        description="Read books",
    )
    sec_task = _create_task(
        db_session,
        alice.user_id,
        secondary.domain_id,
        "Read 20 pages",
        is_mvd=True,
        active_from=past_recorded,
    )

    # Primary active domain created second (higher domain_id, should appear BEFORE secondary)
    primary = _create_domain(
        db_session,
        alice.user_id,
        name="Coding",
        minimum=2,
        is_primary=True,
        description="Daily coding",
    )
    prim_active_task = _create_task(
        db_session,
        alice.user_id,
        primary.domain_id,
        "Active task",
        is_mvd=True,
        active_from=past_recorded,
    )
    prim_later_deactivated = _create_task(
        db_session,
        alice.user_id,
        primary.domain_id,
        "Retired task",
        is_mvd=False,
        active_from=past_recorded,
    )

    # Domain that gets graded LOSS with 0 DailyLogs on past_recorded, then archived
    archived_with_result = _create_domain(
        db_session,
        alice.user_id,
        name="Fitness",
        minimum=1,
        is_primary=True,
    )
    fitness_active_task = _create_task(
        db_session,
        alice.user_id,
        archived_with_result.domain_id,
        "Workout",
        active_from=past_recorded,
    )
    fitness_inactive_unlogged_task = _create_task(
        db_session,
        alice.user_id,
        archived_with_result.domain_id,
        "Old stretch",
        is_active=False,
        active_from=past_recorded,
    )

    # Domain with only a draft DailyLog on past_recorded (ungraded), then archived
    archived_with_draft = _create_domain(
        db_session,
        alice.user_id,
        name="Journaling",
        minimum=1,
        is_primary=False,
    )
    journal_task = _create_task(
        db_session,
        alice.user_id,
        archived_with_draft.domain_id,
        "Write entry",
        active_from=past_recorded,
    )

    # Bob's domain/notes on the same date (must never leak into Alice's day view)
    bob_domain = _create_domain(db_session, bob.user_id, name="BobHabit", minimum=1)
    bob_task = _create_task(db_session, bob.user_id, bob_domain.domain_id, "BobTask")
    upsert_day_notes(
        db_session,
        user_id=bob.user_id,
        target_date=past_recorded,
        notes="Bob private note",
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=bob.user_id,
        domain_id=bob_domain.domain_id,
        target_date=past_recorded,
        tasks=[{"task_id": bob_task.task_id, "completed": True}],
        today=today,
    )

    # Record activity for Alice on past_recorded (2026-05-08)
    upsert_day_notes(
        db_session,
        user_id=alice.user_id,
        target_date=past_recorded,
        notes="Great historical day",
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=primary.domain_id,
        target_date=past_recorded,
        tasks=[
            {
                "task_id": prim_active_task.task_id,
                "completed": True,
                "feedback": "Solved DP",
            },
            {
                "task_id": prim_later_deactivated.task_id,
                "completed": False,
                "feedback": "Skipped",
            },
        ],
        today=today,
    )
    # Grade Fitness with 0 DailyLogs -> LOSS
    grade_domain_day(
        db_session,
        user_id=alice.user_id,
        domain_id=archived_with_result.domain_id,
        target_date=past_recorded,
        today=today,
    )
    # Save draft DailyLog on Journaling without grading
    upsert_daily_log(
        db_session,
        user_id=alice.user_id,
        task_id=journal_task.task_id,
        target_date=past_recorded,
        completed=True,
        feedback="Draft journal",
        today=today,
    )

    # Now deactivate prim_later_deactivated and archive Fitness & Journaling
    prim_later_deactivated.is_active = False
    archived_with_result.is_active = False
    archived_with_draft.is_active = False
    db_session.commit()

    # 1. Inspect historical recorded date (2026-05-08)
    recorded_view = get_day_view(
        db_session, user_id=alice.user_id, target_date=past_recorded
    )
    assert recorded_view.date == past_recorded
    assert recorded_view.notes == "Great historical day"
    # Ordered by is_primary DESC, domain_id ASC:
    # Coding (primary), Fitness (primary, archived w/ result), Reading (secondary, active), Journaling (secondary, archived w/ draft)
    assert [d.domain_name for d in recorded_view.domains] == [
        "Coding",
        "Fitness",
        "Reading",
        "Journaling",
    ]

    coding_view = recorded_view.domains[0]
    assert coding_view.is_active is True
    assert coding_view.result is not None
    assert coding_view.result.status == "LOSS"
    assert [
        (t.task_id, t.is_active, t.completed, t.feedback) for t in coding_view.tasks
    ] == [
        (prim_active_task.task_id, True, True, "Solved DP"),
        (prim_later_deactivated.task_id, False, False, "Skipped"),
    ]

    fitness_view = recorded_view.domains[1]
    assert fitness_view.is_active is False
    assert fitness_view.result is not None
    assert fitness_view.result.status == "LOSS"
    # Active task in archived domain remains visible even with 0 DailyLogs; deactivated unlogged task is hidden
    assert [(t.task_id, t.completed) for t in fitness_view.tasks] == [
        (fitness_active_task.task_id, None)
    ]
    assert fitness_inactive_unlogged_task.task_id not in [
        t.task_id for t in fitness_view.tasks
    ]

    reading_view = recorded_view.domains[2]
    assert reading_view.result is None
    assert [(t.task_id, t.completed, t.feedback) for t in reading_view.tasks] == [
        (sec_task.task_id, None, None)
    ]

    journaling_view = recorded_view.domains[3]
    assert journaling_view.is_active is False
    assert journaling_view.result is None
    assert [(t.task_id, t.completed, t.feedback) for t in journaling_view.tasks] == [
        (journal_task.task_id, True, "Draft journal")
    ]

    # 2. Inspect unrecorded date (2026-05-09): archived domains & deactivated tasks with no activity are hidden!
    unrecorded_view = get_day_view(
        db_session, user_id=alice.user_id, target_date=past_unrecorded
    )
    assert unrecorded_view.date == past_unrecorded
    assert unrecorded_view.notes is None
    assert [d.domain_name for d in unrecorded_view.domains] == ["Coding", "Reading"]
    assert [t.task_id for t in unrecorded_view.domains[0].tasks] == [
        prim_active_task.task_id
    ]


def test_get_dashboard_groups_active_domains_with_independent_evaluation_cutoffs(
    db_session,
):
    user = _create_user(db_session, "alice")
    today = date(2026, 5, 10)
    yesterday = today - timedelta(days=1)

    sec = _create_domain(
        db_session,
        user.user_id,
        name="Studying",
        minimum=2,
        is_primary=False,
        description="CS study",
    )
    sec_mvd_task = _create_task(
        db_session, user.user_id, sec.domain_id, "Flashcards", is_mvd=True
    )

    prim_graded = _create_domain(
        db_session,
        user.user_id,
        name="Coding",
        minimum=1,
        is_primary=True,
        description="LeetCode",
    )
    prim_graded_task = _create_task(
        db_session, user.user_id, prim_graded.domain_id, "1 problem"
    )

    prim_ungraded = _create_domain(
        db_session,
        user.user_id,
        name="Fitness",
        minimum=1,
        is_primary=True,
    )
    prim_ungraded_task = _create_task(
        db_session, user.user_id, prim_ungraded.domain_id, "Run"
    )

    archived = _create_domain(
        db_session,
        user.user_id,
        name="OldHabit",
        minimum=1,
        is_primary=True,
        is_active=False,
    )

    # Yesterday: WIN for Coding and Fitness
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=prim_graded.domain_id,
        target_date=yesterday,
        tasks=[{"task_id": prim_graded_task.task_id, "completed": True}],
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=prim_ungraded.domain_id,
        target_date=yesterday,
        tasks=[{"task_id": prim_ungraded_task.task_id, "completed": True}],
        today=today,
    )

    # Today: Coding graded WIN, Studying graded MVD, Fitness left ungraded
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=prim_graded.domain_id,
        target_date=today,
        tasks=[{"task_id": prim_graded_task.task_id, "completed": True}],
        today=today,
    )
    grade_domain_day(
        db_session,
        user_id=user.user_id,
        domain_id=sec.domain_id,
        target_date=today,
        mvd_status=True,
        mvd_reason="Exam prep",
        tasks=[{"task_id": sec_mvd_task.task_id, "completed": True}],
        today=today,
    )

    dashboard = get_dashboard(db_session, user_id=user.user_id, today=today)

    assert dashboard.as_of == today
    assert [d.domain_name for d in dashboard.primary_domains] == ["Coding", "Fitness"]
    assert [d.domain_name for d in dashboard.secondary_domains] == ["Studying"]
    assert archived.domain_id not in [
        d.domain_id
        for d in (*dashboard.primary_domains, *dashboard.secondary_domains)
    ]

    coding_item = dashboard.primary_domains[0]
    assert coding_item.graded_today is True
    assert coding_item.today_status == "WIN"
    assert coding_item.today_mvd_reason is None
    assert coding_item.analytics.evaluation_cutoff == today
    assert coding_item.analytics.current_streak == 2

    fitness_item = dashboard.primary_domains[1]
    assert fitness_item.graded_today is False
    assert fitness_item.today_status is None
    assert fitness_item.today_mvd_reason is None
    assert fitness_item.analytics.evaluation_cutoff == yesterday
    assert fitness_item.analytics.current_streak == 1

    studying_item = dashboard.secondary_domains[0]
    assert studying_item.graded_today is True
    assert studying_item.today_status == "MVD"
    assert studying_item.today_mvd_reason == "Exam prep"
    assert studying_item.analytics.evaluation_cutoff == today
    assert studying_item.analytics.remaining_mvd_this_week == 1


def test_get_day_view_and_get_dashboard_execute_constant_batch_queries_without_n_plus_1(
    db_session,
):
    from sqlalchemy import event

    user = _create_user(db_session, "batch_user")
    today = date(2026, 5, 10)

    for idx in range(5):
        dom = _create_domain(
            db_session,
            user.user_id,
            name=f"Domain_{idx}",
            minimum=1,
            is_primary=(idx % 2 == 0),
        )
        t1 = _create_task(db_session, user.user_id, dom.domain_id, f"TaskA_{idx}")
        _create_task(db_session, user.user_id, dom.domain_id, f"TaskB_{idx}")
        grade_domain_day(
            db_session,
            user_id=user.user_id,
            domain_id=dom.domain_id,
            target_date=today,
            tasks=[{"task_id": t1.task_id, "completed": True}],
            today=today,
        )

    user_id = user.user_id
    bind = db_session.get_bind()
    statements: list[str] = []

    def count_stmt(_conn, _cursor, statement, _params, _context, _executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(bind, "before_cursor_execute", count_stmt)
    try:
        statements.clear()
        day_view = get_day_view(db_session, user_id=user_id, target_date=today)
        assert len(day_view.domains) == 5
        assert len(statements) == 5

        statements.clear()
        dashboard = get_dashboard(db_session, user_id=user_id, today=today)
        assert len(dashboard.primary_domains) + len(dashboard.secondary_domains) == 5
        assert len(statements) == 2
    finally:
        event.remove(bind, "before_cursor_execute", count_stmt)
