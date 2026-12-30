from datetime import date, timedelta
import uuid

import pytest
from sqlalchemy import select

from app.config import get_today
from app.models.daily_logs import DailyLog
from app.models.tasks import Task
from app.services.auth_service import VerifiedSupabaseClaims, get_or_provision_user
from app.services.domain_service import (
    archive_domain,
    create_domain,
    create_task,
    deactivate_task,
    get_domain,
    get_task,
    list_domains,
    list_tasks,
    reactivate_domain,
    task_effective_date,
    update_domain,
    update_task,
)
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)


@pytest.fixture()
def alice(db_session):
    return get_or_provision_user(
        db_session,
        VerifiedSupabaseClaims(
            supabase_user_id=uuid.uuid4(),
            email="alice@example.com",
            display_name="Alice",
        ),
    )


@pytest.fixture()
def bob(db_session):
    return get_or_provision_user(
        db_session,
        VerifiedSupabaseClaims(
            supabase_user_id=uuid.uuid4(),
            email="bob@example.com",
            display_name="Bob",
        ),
    )


def test_create_domain_trims_name_and_persists_defaults(db_session, alice):
    domain = create_domain(
        db_session,
        user_id=alice.user_id,
        domain_name="  Coding  ",
        minimum=2,
        description="Daily engineering practice",
        is_primary=True,
    )

    assert domain.domain_id is not None
    assert domain.user_id == alice.user_id
    assert domain.domain_name == "Coding"
    assert domain.description == "Daily engineering practice"
    assert domain.is_primary is True
    assert domain.is_active is True
    assert domain.minimum == 2


@pytest.mark.parametrize("bad_name", ["", "   ", "a" * 101])
def test_create_domain_rejects_invalid_domain_name(db_session, alice, bad_name):
    with pytest.raises(DomainValidationError) as exc_info:
        create_domain(
            db_session,
            user_id=alice.user_id,
            domain_name=bad_name,
            minimum=1,
        )

    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "INVALID_DOMAIN_NAME"


@pytest.mark.parametrize("bad_minimum", [0, -1, -10])
def test_create_primary_domain_rejects_non_positive_minimum(db_session, alice, bad_minimum):
    with pytest.raises(DomainValidationError) as exc_info:
        create_domain(
            db_session,
            user_id=alice.user_id,
            domain_name="Fitness",
            minimum=bad_minimum,
            is_primary=True,
        )

    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "INVALID_MINIMUM"


def test_create_secondary_domain_allows_zero_minimum_and_rejects_negative(db_session, alice):
    domain = create_domain(
        db_session,
        user_id=alice.user_id,
        domain_name="Optional Hobbies",
        minimum=0,
        is_primary=False,
    )
    assert domain.minimum == 0
    assert domain.is_primary is False

    with pytest.raises(DomainValidationError) as exc_info:
        create_domain(
            db_session,
            user_id=alice.user_id,
            domain_name="Invalid Negative",
            minimum=-1,
            is_primary=False,
        )
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "INVALID_MINIMUM"


def test_create_domain_allows_minimum_greater_than_zero_with_zero_tasks(db_session, alice):
    domain = create_domain(
        db_session,
        user_id=alice.user_id,
        domain_name="Reading",
        minimum=5,
    )

    assert domain.minimum == 5


def test_create_domain_rejects_case_insensitive_active_duplicate_for_same_user(db_session, alice, bob):
    create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)

    with pytest.raises(ConflictError) as exc_info:
        create_domain(db_session, user_id=alice.user_id, domain_name="  cOdInG  ", minimum=2)

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "DOMAIN_NAME_ALREADY_EXISTS"

    # Another user may create an active domain with the same name.
    bob_domain = create_domain(db_session, user_id=bob.user_id, domain_name="Coding", minimum=1)
    assert bob_domain.user_id == bob.user_id
    assert bob_domain.domain_name == "Coding"


def test_list_domains_excludes_archived_by_default_and_includes_when_requested(db_session, alice, bob):
    active_domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    archived_domain = create_domain(db_session, user_id=alice.user_id, domain_name="Fitness", minimum=1)
    archive_domain(db_session, user_id=alice.user_id, domain_id=archived_domain.domain_id)
    create_domain(db_session, user_id=bob.user_id, domain_name="BobOnly", minimum=1)

    active_only = list_domains(db_session, user_id=alice.user_id)
    assert [d.domain_id for d in active_only] == [active_domain.domain_id]

    all_domains = list_domains(db_session, user_id=alice.user_id, include_archived=True)
    assert {d.domain_id for d in all_domains} == {active_domain.domain_id, archived_domain.domain_id}


def test_get_domain_reads_active_and_archived_and_enforces_tenant_isolation(db_session, alice, bob):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    archive_domain(db_session, user_id=alice.user_id, domain_id=domain.domain_id)

    fetched = get_domain(db_session, user_id=alice.user_id, domain_id=domain.domain_id)
    assert fetched.domain_id == domain.domain_id
    assert fetched.is_active is False

    with pytest.raises(NotFoundError) as foreign_exc:
        get_domain(db_session, user_id=bob.user_id, domain_id=domain.domain_id)
    assert foreign_exc.value.status_code == 404
    assert foreign_exc.value.code == "DOMAIN_NOT_FOUND"

    with pytest.raises(NotFoundError) as missing_exc:
        get_domain(db_session, user_id=alice.user_id, domain_id=999999)
    assert missing_exc.value.status_code == 404
    assert missing_exc.value.code == "DOMAIN_NOT_FOUND"


def test_update_domain_updates_fields_clears_description_and_validates(db_session, alice):
    domain = create_domain(
        db_session,
        user_id=alice.user_id,
        domain_name="Coding",
        minimum=2,
        description="Initial",
        is_primary=False,
    )

    updated = update_domain(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        domain_name="  Engineering  ",
        description=None,
        is_primary=True,
        minimum=3,
    )

    assert updated.domain_name == "Engineering"
    assert updated.description is None
    assert updated.is_primary is True
    assert updated.minimum == 3

    # Omitting description leaves it untouched (when non-null)
    update_domain(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="Keep me",
    )
    still_kept = update_domain(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        minimum=4,
    )
    assert still_kept.description == "Keep me"
    assert still_kept.minimum == 4


def test_update_domain_rejects_duplicate_name_and_archived_domain(db_session, alice):
    d1 = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    d2 = create_domain(db_session, user_id=alice.user_id, domain_name="Fitness", minimum=1)

    with pytest.raises(ConflictError) as dup_exc:
        update_domain(db_session, user_id=alice.user_id, domain_id=d2.domain_id, domain_name=" coding ")
    assert dup_exc.value.status_code == 409
    assert dup_exc.value.code == "DOMAIN_NAME_ALREADY_EXISTS"

    # Case-only rename on the same domain is allowed
    renamed_self = update_domain(db_session, user_id=alice.user_id, domain_id=d1.domain_id, domain_name="CODING")
    assert renamed_self.domain_name == "CODING"

    # Archived domain cannot be updated
    archive_domain(db_session, user_id=alice.user_id, domain_id=d1.domain_id)
    with pytest.raises(ConflictError) as arch_exc:
        update_domain(db_session, user_id=alice.user_id, domain_id=d1.domain_id, minimum=2)
    assert arch_exc.value.status_code == 409
    assert arch_exc.value.code == "DOMAIN_ARCHIVED"


def test_archive_allows_name_reuse_and_reactivate_blocks_active_conflict(db_session, alice):
    original = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    archived = archive_domain(db_session, user_id=alice.user_id, domain_id=original.domain_id)
    assert archived.is_active is False

    # Reusing the archived name for a new active domain succeeds
    replacement = create_domain(db_session, user_id=alice.user_id, domain_name="coding", minimum=2)
    assert replacement.is_active is True
    assert replacement.domain_id != original.domain_id

    # Reactivating the archived domain conflicts with the active replacement
    with pytest.raises(ConflictError) as conflict_exc:
        reactivate_domain(db_session, user_id=alice.user_id, domain_id=original.domain_id)
    assert conflict_exc.value.status_code == 409
    assert conflict_exc.value.code == "DOMAIN_NAME_ALREADY_EXISTS"

    # Once replacement is archived, original can be reactivated
    archive_domain(db_session, user_id=alice.user_id, domain_id=replacement.domain_id)
    reactivated = reactivate_domain(db_session, user_id=alice.user_id, domain_id=original.domain_id)
    assert reactivated.is_active is True


def test_domain_mutations_enforce_tenant_isolation(db_session, alice, bob):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)

    with pytest.raises(NotFoundError) as upd_exc:
        update_domain(db_session, user_id=bob.user_id, domain_id=domain.domain_id, minimum=2)
    assert upd_exc.value.code == "DOMAIN_NOT_FOUND"

    with pytest.raises(NotFoundError) as arch_exc:
        archive_domain(db_session, user_id=bob.user_id, domain_id=domain.domain_id)
    assert arch_exc.value.code == "DOMAIN_NOT_FOUND"

    with pytest.raises(NotFoundError) as react_exc:
        reactivate_domain(db_session, user_id=bob.user_id, domain_id=domain.domain_id)
    assert react_exc.value.code == "DOMAIN_NOT_FOUND"


def test_create_task_trims_description_and_validates(db_session, alice):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)

    task = create_task(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="  Solve 2 algorithms  ",
        is_mvd=True,
    )

    assert task.task_id is not None
    assert task.domain_id == domain.domain_id
    assert task.user_id == alice.user_id
    assert task.description == "Solve 2 algorithms"
    assert task.is_mvd is True
    assert task.is_active is True


@pytest.mark.parametrize("bad_desc", ["", "   ", "x" * 256])
def test_create_task_rejects_invalid_description(db_session, alice, bad_desc):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)

    with pytest.raises(DomainValidationError) as exc_info:
        create_task(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            description=bad_desc,
        )

    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "INVALID_TASK_DESCRIPTION"


def test_list_tasks_and_get_task_handle_archived_and_tenant_isolation(db_session, alice, bob):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    active_task = create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Active")
    inactive_task = create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Inactive")
    deactivate_task(db_session, user_id=alice.user_id, task_id=inactive_task.task_id)

    assert [t.task_id for t in list_tasks(db_session, user_id=alice.user_id, domain_id=domain.domain_id)] == [
        active_task.task_id
    ]
    assert {
        t.task_id
        for t in list_tasks(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            include_archived=True,
        )
    } == {active_task.task_id, inactive_task.task_id}

    # Historical read works even after parent domain is archived
    archive_domain(db_session, user_id=alice.user_id, domain_id=domain.domain_id)
    assert [
        t.task_id for t in list_tasks(db_session, user_id=alice.user_id, domain_id=domain.domain_id)
    ] == [active_task.task_id]
    assert get_task(db_session, user_id=alice.user_id, task_id=inactive_task.task_id).task_id == inactive_task.task_id

    # Cross-user isolation
    with pytest.raises(NotFoundError) as list_exc:
        list_tasks(db_session, user_id=bob.user_id, domain_id=domain.domain_id)
    assert list_exc.value.code == "DOMAIN_NOT_FOUND"

    with pytest.raises(NotFoundError) as get_exc:
        get_task(db_session, user_id=bob.user_id, task_id=active_task.task_id)
    assert get_exc.value.code == "TASK_NOT_FOUND"

    with pytest.raises(NotFoundError) as missing_exc:
        get_task(db_session, user_id=alice.user_id, task_id=999999)
    assert missing_exc.value.code == "TASK_NOT_FOUND"


def test_update_task_updates_fields_and_validates(db_session, alice, bob):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    task = create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Old", is_mvd=False)

    updated = update_task(
        db_session,
        user_id=alice.user_id,
        task_id=task.task_id,
        description="  New description  ",
        is_mvd=True,
        is_active=False,
    )
    assert updated.description == "New description"
    assert updated.is_mvd is True
    assert updated.is_active is False

    # Omitting fields leaves them untouched; can reactivate task while domain is active
    reactivated = update_task(
        db_session,
        user_id=alice.user_id,
        task_id=task.task_id,
        is_active=True,
    )
    assert reactivated.description == "New description"
    assert reactivated.is_mvd is True
    assert reactivated.is_active is True

    with pytest.raises(DomainValidationError) as bad_desc_exc:
        update_task(db_session, user_id=alice.user_id, task_id=task.task_id, description="   ")
    assert bad_desc_exc.value.code == "INVALID_TASK_DESCRIPTION"

    with pytest.raises(NotFoundError) as foreign_exc:
        update_task(db_session, user_id=bob.user_id, task_id=task.task_id, description="Hacked")
    assert foreign_exc.value.code == "TASK_NOT_FOUND"


def test_task_mutations_blocked_under_archived_domain(db_session, alice):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    task = create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Write tests")
    archive_domain(db_session, user_id=alice.user_id, domain_id=domain.domain_id)

    with pytest.raises(ConflictError) as create_exc:
        create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Another task")
    assert create_exc.value.status_code == 409
    assert create_exc.value.code == "DOMAIN_ARCHIVED"

    with pytest.raises(ConflictError) as update_exc:
        update_task(db_session, user_id=alice.user_id, task_id=task.task_id, description="Edited")
    assert update_exc.value.status_code == 409
    assert update_exc.value.code == "DOMAIN_ARCHIVED"

    with pytest.raises(ConflictError) as deact_exc:
        deactivate_task(db_session, user_id=alice.user_id, task_id=task.task_id)
    assert deact_exc.value.status_code == 409
    assert deact_exc.value.code == "DOMAIN_ARCHIVED"


def test_deactivate_task_preserves_historical_daily_logs(db_session, alice, bob):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    task = create_task(db_session, user_id=alice.user_id, domain_id=domain.domain_id, description="Write code")

    log = DailyLog(
        task_id=task.task_id,
        user_id=alice.user_id,
        date=date(2026, 4, 1),
        completed=True,
        feedback="Solid session",
    )
    db_session.add(log)
    db_session.commit()

    deactivated = deactivate_task(db_session, user_id=alice.user_id, task_id=task.task_id)
    assert deactivated.is_active is False

    preserved = db_session.scalars(
        select(DailyLog).where(DailyLog.task_id == task.task_id)
    ).all()
    assert len(preserved) == 1
    assert preserved[0].completed is True
    assert preserved[0].feedback == "Solid session"

    with pytest.raises(NotFoundError) as foreign_exc:
        deactivate_task(db_session, user_id=bob.user_id, task_id=task.task_id)
    assert foreign_exc.value.code == "TASK_NOT_FOUND"


def test_deactivate_one_off_task_rejected(db_session, alice):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    one_off = create_task(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="Submit expense report",
        is_recurring=False,
    )

    with pytest.raises(ConflictError) as exc:
        deactivate_task(db_session, user_id=alice.user_id, task_id=one_off.task_id)
    assert exc.value.status_code == 409
    assert exc.value.code == "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"

    with pytest.raises(ConflictError) as patch_exc:
        update_task(
            db_session,
            user_id=alice.user_id,
            task_id=one_off.task_id,
            is_active=False,
        )
    assert patch_exc.value.status_code == 409
    assert patch_exc.value.code == "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"


def test_primary_domain_limit_enforced_across_create_update_and_reactivate(
    db_session, alice, bob
):
    p1 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Coding", minimum=1, is_primary=True
    )
    p2 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Fitness", minimum=1, is_primary=True
    )
    p3 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Reading", minimum=1, is_primary=True
    )

    # 4th active primary fails with 409 PRIMARY_DOMAIN_LIMIT_REACHED
    with pytest.raises(ConflictError) as create_exc:
        create_domain(
            db_session, user_id=alice.user_id, domain_name="Writing", minimum=1, is_primary=True
        )
    assert create_exc.value.status_code == 409
    assert create_exc.value.code == "PRIMARY_DOMAIN_LIMIT_REACHED"

    # Secondary domains remain uncapped
    s1 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Music", minimum=1, is_primary=False
    )
    s2 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Cooking", minimum=1, is_primary=False
    )
    assert s1.is_primary is False
    assert s2.is_primary is False

    # Another user has their own independent cap
    bob_p1 = create_domain(
        db_session, user_id=bob.user_id, domain_name="Coding", minimum=1, is_primary=True
    )
    assert bob_p1.is_primary is True

    # Updating an already-primary domain still succeeds at cap
    updated_p1 = update_domain(
        db_session, user_id=alice.user_id, domain_id=p1.domain_id, minimum=2, is_primary=True
    )
    assert updated_p1.minimum == 2

    # Promoting Secondary -> Primary fails at 3
    with pytest.raises(ConflictError) as promote_exc:
        update_domain(
            db_session, user_id=alice.user_id, domain_id=s1.domain_id, is_primary=True
        )
    assert promote_exc.value.status_code == 409
    assert promote_exc.value.code == "PRIMARY_DOMAIN_LIMIT_REACHED"

    # Archiving one primary frees a slot
    archive_domain(db_session, user_id=alice.user_id, domain_id=p3.domain_id)
    p4 = create_domain(
        db_session, user_id=alice.user_id, domain_name="Writing", minimum=1, is_primary=True
    )
    assert p4.is_primary is True

    # Reactivating the archived primary fails while at 3 active primaries
    with pytest.raises(ConflictError) as react_exc:
        reactivate_domain(db_session, user_id=alice.user_id, domain_id=p3.domain_id)
    assert react_exc.value.status_code == 409
    assert react_exc.value.code == "PRIMARY_DOMAIN_LIMIT_REACHED"

    # Demoting an active primary frees a slot for reactivating p3
    update_domain(
        db_session, user_id=alice.user_id, domain_id=p2.domain_id, is_primary=False
    )
    reactivated = reactivate_domain(db_session, user_id=alice.user_id, domain_id=p3.domain_id)
    assert reactivated.is_active is True
    assert reactivated.is_primary is True


def test_create_task_active_from_defaults_backfill_and_rejects_future(db_session, alice):
    domain = create_domain(db_session, user_id=alice.user_id, domain_name="Coding", minimum=1)
    today = get_today()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    default_task = create_task(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="Default date task",
    )
    assert default_task.active_from == today
    assert task_effective_date(default_task) == today

    past_task = create_task(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="Past date task",
        active_from=yesterday,
    )
    assert past_task.active_from == yesterday
    assert task_effective_date(past_task) == yesterday

    # Legacy task with active_from=None falls back to created_at.date()
    legacy_task = Task(
        domain_id=domain.domain_id,
        user_id=alice.user_id,
        description="Legacy task",
        is_mvd=False,
        is_active=True,
        active_from=None,
    )
    db_session.add(legacy_task)
    db_session.commit()
    db_session.refresh(legacy_task)
    assert task_effective_date(legacy_task) == legacy_task.created_at.date()

    with pytest.raises(DomainValidationError) as exc_info:
        create_task(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            description="Future task",
            active_from=tomorrow,
        )
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "FUTURE_DATE_NOT_ALLOWED"

    # Injected today overrides server clock for both default and future validation
    injected_today = date(2026, 12, 31)
    injected_default = create_task(
        db_session,
        user_id=alice.user_id,
        domain_id=domain.domain_id,
        description="Injected today task",
        today=injected_today,
    )
    assert injected_default.active_from == injected_today

    with pytest.raises(DomainValidationError) as injected_exc:
        create_task(
            db_session,
            user_id=alice.user_id,
            domain_id=domain.domain_id,
            description="Injected future task",
            active_from=date(2027, 1, 1),
            today=injected_today,
        )
    assert injected_exc.value.status_code == 422
    assert injected_exc.value.code == "FUTURE_DATE_NOT_ALLOWED"
