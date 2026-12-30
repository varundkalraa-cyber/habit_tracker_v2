from datetime import date, timedelta
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.config import get_today
from app.dependencies import get_db, get_token_verifier
from app.main import create_app
from app.models.daily_logs import DailyLog


@pytest.fixture()
def client(db_session, offline_auth):
    app = create_app()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_token_verifier] = lambda: offline_auth
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _authenticate(client: TestClient, offline_auth, name: str) -> dict:
    headers = offline_auth.auth_headers(
        sub=uuid.uuid4(),
        email=f"{name}@example.com",
        display_name=name.title(),
    )
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    return {
        "user_id": me.json()["user_id"],
        "headers": headers,
    }


@pytest.fixture()
def alice(client, offline_auth):
    return _authenticate(client, offline_auth, "alice")


@pytest.fixture()
def bob(client, offline_auth):
    return _authenticate(client, offline_auth, "bob")


def test_unauthenticated_requests_return_401(client):
    endpoints = [
        ("POST", "/domains", {"domain_name": "Coding", "minimum": 1}),
        ("GET", "/domains", None),
        ("GET", "/domains/1", None),
        ("PATCH", "/domains/1", {"minimum": 2}),
        ("DELETE", "/domains/1", None),
        ("POST", "/domains/1/reactivate", None),
        ("POST", "/domains/1/tasks", {"description": "Solve problem"}),
        ("GET", "/domains/1/tasks", None),
        ("PATCH", "/tasks/1", {"description": "Updated"}),
        ("DELETE", "/tasks/1", None),
    ]

    for method, path, payload in endpoints:
        response = client.request(method, path, json=payload)
        assert response.status_code == 401, f"Expected 401 for {method} {path}, got {response.status_code}"
        assert response.headers.get("www-authenticate") == "Bearer"
        assert response.json()["code"] == "INVALID_TOKEN"


def test_create_domain_returns_201_with_trimmed_name_and_defaults(client, alice):
    response = client.post(
        "/domains",
        headers=alice["headers"],
        json={
            "domain_name": "  Coding  ",
            "description": "Daily engineering",
            "is_primary": True,
            "minimum": 2,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["domain_id"], int)
    assert body["domain_name"] == "Coding"
    assert body["description"] == "Daily engineering"
    assert body["is_primary"] is True
    assert body["minimum"] == 2
    assert body["is_active"] is True
    assert body["user_id"] == alice["user_id"]
    assert isinstance(body["created_at"], str)


@pytest.mark.parametrize(
    "payload",
    [
        {"domain_name": "   ", "minimum": 1},
        {"domain_name": "", "minimum": 1},
        {"domain_name": "a" * 101, "minimum": 1},
        {"domain_name": "Coding", "is_primary": True, "minimum": 0},
        {"domain_name": "Coding", "minimum": -1},
        {"domain_name": "Coding", "minimum": 1, "description": "x" * 256},
    ],
)
def test_create_domain_invalid_input_returns_422(client, alice, payload):
    response = client.post("/domains", headers=alice["headers"], json=payload)
    assert response.status_code == 422


def test_create_secondary_domain_allows_zero_minimum(client, alice):
    response = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Optional Reading", "is_primary": False, "minimum": 0},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["is_primary"] is False
    assert body["minimum"] == 0

    # Promoting to Primary without raising minimum >= 1 is rejected
    promote = client.patch(
        f"/domains/{body['domain_id']}",
        headers=alice["headers"],
        json={"is_primary": True},
    )
    assert promote.status_code == 422
    assert promote.json()["code"] == "INVALID_MINIMUM"


def test_create_domain_duplicate_active_name_returns_409(client, alice, bob):
    first = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    )
    assert first.status_code == 201

    dup = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "  cOdInG  ", "minimum": 2},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "DOMAIN_NAME_ALREADY_EXISTS"

    # Another user can use the same name
    bob_resp = client.post(
        "/domains",
        headers=bob["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    )
    assert bob_resp.status_code == 201


def test_list_and_get_domains_with_archived_filter(client, alice):
    d1 = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    d2 = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Fitness", "minimum": 1},
    ).json()

    del_resp = client.delete(f"/domains/{d2['domain_id']}", headers=alice["headers"])
    assert del_resp.status_code == 200
    assert del_resp.json()["is_active"] is False

    active_list = client.get("/domains", headers=alice["headers"])
    assert active_list.status_code == 200
    assert [d["domain_id"] for d in active_list.json()] == [d1["domain_id"]]

    full_list = client.get("/domains?include_archived=true", headers=alice["headers"])
    assert full_list.status_code == 200
    assert {d["domain_id"] for d in full_list.json()} == {d1["domain_id"], d2["domain_id"]}

    get_archived = client.get(f"/domains/{d2['domain_id']}", headers=alice["headers"])
    assert get_archived.status_code == 200
    assert get_archived.json()["is_active"] is False

    get_missing = client.get("/domains/999999", headers=alice["headers"])
    assert get_missing.status_code == 404
    assert get_missing.json()["code"] == "DOMAIN_NOT_FOUND"


def test_patch_domain_updates_fields_clears_description_and_checks_conflicts(client, alice):
    d1 = client.post(
        "/domains",
        headers=alice["headers"],
        json={
            "domain_name": "Coding",
            "description": "Initial description",
            "is_primary": False,
            "minimum": 1,
        },
    ).json()
    d2 = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Fitness", "minimum": 1},
    ).json()

    # Partial update omits description -> preserves it
    patch_min = client.patch(
        f"/domains/{d1['domain_id']}",
        headers=alice["headers"],
        json={"minimum": 3, "is_primary": True},
    )
    assert patch_min.status_code == 200
    assert patch_min.json()["minimum"] == 3
    assert patch_min.json()["is_primary"] is True
    assert patch_min.json()["description"] == "Initial description"

    # Explicit null clears description
    clear_desc = client.patch(
        f"/domains/{d1['domain_id']}",
        headers=alice["headers"],
        json={"description": None},
    )
    assert clear_desc.status_code == 200
    assert clear_desc.json()["description"] is None
    assert clear_desc.json()["minimum"] == 3

    # Rename collision -> 409
    collision = client.patch(
        f"/domains/{d2['domain_id']}",
        headers=alice["headers"],
        json={"domain_name": " coding "},
    )
    assert collision.status_code == 409
    assert collision.json()["code"] == "DOMAIN_NAME_ALREADY_EXISTS"

    # Blank domain_name -> 422
    blank_name = client.patch(
        f"/domains/{d1['domain_id']}",
        headers=alice["headers"],
        json={"domain_name": "   "},
    )
    assert blank_name.status_code == 422

    # Archive then patch -> 409 DOMAIN_ARCHIVED
    client.delete(f"/domains/{d1['domain_id']}", headers=alice["headers"])
    archived_patch = client.patch(
        f"/domains/{d1['domain_id']}",
        headers=alice["headers"],
        json={"minimum": 4},
    )
    assert archived_patch.status_code == 409
    assert archived_patch.json()["code"] == "DOMAIN_ARCHIVED"


def test_archive_reuse_name_and_reactivate_domain_lifecycle(client, alice):
    original = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()

    archived = client.delete(f"/domains/{original['domain_id']}", headers=alice["headers"])
    assert archived.status_code == 200
    assert archived.json()["is_active"] is False

    # Reuse archived name for a new active domain
    replacement = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "coding", "minimum": 2},
    )
    assert replacement.status_code == 201
    replacement_id = replacement.json()["domain_id"]

    # Reactivating original conflicts with active replacement
    conflict = client.post(
        f"/domains/{original['domain_id']}/reactivate",
        headers=alice["headers"],
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "DOMAIN_NAME_ALREADY_EXISTS"

    # Archiving replacement allows reactivating original
    client.delete(f"/domains/{replacement_id}", headers=alice["headers"])
    reactivated = client.post(
        f"/domains/{original['domain_id']}/reactivate",
        headers=alice["headers"],
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True


def test_task_crud_soft_deactivate_preserves_daily_log_and_archived_domain_blocks_writes(
    client, db_session, alice
):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    domain_id = domain["domain_id"]

    # Create tasks
    t1_resp = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "  Solve 2 algorithms  ", "is_mvd": True},
    )
    assert t1_resp.status_code == 201
    t1 = t1_resp.json()
    assert t1["description"] == "Solve 2 algorithms"
    assert t1["is_mvd"] is True
    assert t1["is_active"] is True
    assert t1["domain_id"] == domain_id
    assert t1["user_id"] == alice["user_id"]

    t2 = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Read docs"},
    ).json()

    # Blank task description -> 422
    bad_task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "   "},
    )
    assert bad_task.status_code == 422

    # Patch task
    patched = client.patch(
        f"/tasks/{t2['task_id']}",
        headers=alice["headers"],
        json={"description": "  Read API docs  ", "is_mvd": True},
    )
    assert patched.status_code == 200
    assert patched.json()["description"] == "Read API docs"
    assert patched.json()["is_mvd"] is True
    assert patched.json()["is_active"] is True

    # Add a DailyLog for t2 and soft-deactivate t2
    db_session.add(
        DailyLog(
            task_id=t2["task_id"],
            user_id=alice["user_id"],
            date=date(2026, 4, 1),
            completed=True,
            feedback="Great session",
        )
    )
    db_session.commit()

    deactivated = client.delete(f"/tasks/{t2['task_id']}", headers=alice["headers"])
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    preserved_logs = db_session.scalars(
        select(DailyLog).where(DailyLog.task_id == t2["task_id"])
    ).all()
    assert len(preserved_logs) == 1
    assert preserved_logs[0].completed is True
    assert preserved_logs[0].feedback == "Great session"

    # List active vs include_archived
    active_tasks = client.get(f"/domains/{domain_id}/tasks", headers=alice["headers"])
    assert active_tasks.status_code == 200
    assert [t["task_id"] for t in active_tasks.json()] == [t1["task_id"]]

    all_tasks = client.get(
        f"/domains/{domain_id}/tasks?include_archived=true",
        headers=alice["headers"],
    )
    assert all_tasks.status_code == 200
    assert {t["task_id"] for t in all_tasks.json()} == {t1["task_id"], t2["task_id"]}

    # Reactivate and deactivate task via PATCH is_active
    reactivated_task = client.patch(
        f"/tasks/{t2['task_id']}",
        headers=alice["headers"],
        json={"is_active": True},
    )
    assert reactivated_task.status_code == 200
    assert reactivated_task.json()["is_active"] is True

    re_deactivated_task = client.patch(
        f"/tasks/{t2['task_id']}",
        headers=alice["headers"],
        json={"is_active": False},
    )
    assert re_deactivated_task.status_code == 200
    assert re_deactivated_task.json()["is_active"] is False

    # Archive parent domain -> task writes return 409 DOMAIN_ARCHIVED
    client.delete(f"/domains/{domain_id}", headers=alice["headers"])

    create_under_archived = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Blocked task"},
    )
    assert create_under_archived.status_code == 409
    assert create_under_archived.json()["code"] == "DOMAIN_ARCHIVED"

    patch_under_archived = client.patch(
        f"/tasks/{t1['task_id']}",
        headers=alice["headers"],
        json={"description": "Blocked update"},
    )
    assert patch_under_archived.status_code == 409
    assert patch_under_archived.json()["code"] == "DOMAIN_ARCHIVED"

    delete_under_archived = client.delete(
        f"/tasks/{t1['task_id']}",
        headers=alice["headers"],
    )
    assert delete_under_archived.status_code == 409
    assert delete_under_archived.json()["code"] == "DOMAIN_ARCHIVED"


def test_cross_user_tenant_isolation_returns_404(client, alice, bob):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "AliceSecret", "minimum": 1},
    ).json()
    domain_id = domain["domain_id"]

    task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Alice private task"},
    ).json()
    task_id = task["task_id"]

    # Bob cannot see Alice's domain in list
    bob_domains = client.get("/domains?include_archived=true", headers=bob["headers"])
    assert bob_domains.status_code == 200
    assert bob_domains.json() == []

    # All domain-scoped endpoints return 404 DOMAIN_NOT_FOUND
    domain_calls = [
        ("GET", f"/domains/{domain_id}", None),
        ("PATCH", f"/domains/{domain_id}", {"minimum": 2}),
        ("DELETE", f"/domains/{domain_id}", None),
        ("POST", f"/domains/{domain_id}/reactivate", None),
        ("POST", f"/domains/{domain_id}/tasks", {"description": "Injected"}),
        ("GET", f"/domains/{domain_id}/tasks", None),
    ]
    for method, path, payload in domain_calls:
        resp = client.request(method, path, headers=bob["headers"], json=payload)
        assert resp.status_code == 404, f"Expected 404 for {method} {path}, got {resp.status_code}"
        assert resp.json()["code"] == "DOMAIN_NOT_FOUND"

    # All task-scoped endpoints return 404 TASK_NOT_FOUND
    task_calls = [
        ("PATCH", f"/tasks/{task_id}", {"description": "Hacked"}),
        ("DELETE", f"/tasks/{task_id}", None),
    ]
    for method, path, payload in task_calls:
        resp = client.request(method, path, headers=bob["headers"], json=payload)
        assert resp.status_code == 404, f"Expected 404 for {method} {path}, got {resp.status_code}"
        assert resp.json()["code"] == "TASK_NOT_FOUND"


def test_primary_domain_limit_routes_return_409_and_allow_uncapped_secondary(client, alice):
    for name in ("Primary 1", "Primary 2", "Primary 3"):
        resp = client.post(
            "/domains",
            headers=alice["headers"],
            json={"domain_name": name, "minimum": 1, "is_primary": True},
        )
        assert resp.status_code == 201

    # 4th primary -> 409 PRIMARY_DOMAIN_LIMIT_REACHED
    fourth = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Primary 4", "minimum": 1, "is_primary": True},
    )
    assert fourth.status_code == 409
    assert fourth.json()["code"] == "PRIMARY_DOMAIN_LIMIT_REACHED"

    # Secondary domains remain uncapped
    secondary = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Secondary 1", "minimum": 1, "is_primary": False},
    )
    assert secondary.status_code == 201
    secondary_id = secondary.json()["domain_id"]

    # Promoting Secondary -> Primary fails at 3
    promote = client.patch(
        f"/domains/{secondary_id}",
        headers=alice["headers"],
        json={"is_primary": True},
    )
    assert promote.status_code == 409
    assert promote.json()["code"] == "PRIMARY_DOMAIN_LIMIT_REACHED"

    # Archive one primary -> allows creating a new primary
    domains = client.get("/domains", headers=alice["headers"]).json()
    first_primary = next(d for d in domains if d["domain_name"] == "Primary 1")
    assert client.delete(f"/domains/{first_primary['domain_id']}", headers=alice["headers"]).status_code == 200

    replacement = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Primary 4", "minimum": 1, "is_primary": True},
    )
    assert replacement.status_code == 201

    # Reactivating archived primary fails at 3
    reactivate = client.post(
        f"/domains/{first_primary['domain_id']}/reactivate",
        headers=alice["headers"],
    )
    assert reactivate.status_code == 409
    assert reactivate.json()["code"] == "PRIMARY_DOMAIN_LIMIT_REACHED"


def test_create_task_route_rejects_future_active_from(client, alice):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    tomorrow = (get_today() + timedelta(days=1)).isoformat()

    resp = client.post(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={"description": "Tomorrow task", "active_from": tomorrow},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "FUTURE_DATE_NOT_ALLOWED"


def test_one_off_task_appears_only_on_active_from_date_while_recurring_persists(client, alice):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1, "is_primary": True},
    ).json()
    today = get_today()
    yesterday = today - timedelta(days=1)

    recurring = client.post(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={
            "description": "Daily LeetCode",
            "is_recurring": True,
            "active_from": yesterday.isoformat(),
        },
    )
    assert recurring.status_code == 201
    assert recurring.json()["is_recurring"] is True

    one_off = client.post(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={
            "description": "Ship hotfix PR",
            "is_recurring": False,
            "active_from": yesterday.isoformat(),
        },
    )
    assert one_off.status_code == 201
    assert one_off.json()["is_recurring"] is False

    # Yesterday shows both recurring and one-off tasks
    yday_detail = client.get(f"/days/{yesterday.isoformat()}", headers=alice["headers"]).json()
    yday_names = [t["description"] for t in yday_detail["domains"][0]["tasks"]]
    assert "Daily LeetCode" in yday_names
    assert "Ship hotfix PR" in yday_names

    # Today shows only the recurring task — yesterday's one-off cleared automatically
    today_detail = client.get(f"/days/{today.isoformat()}", headers=alice["headers"]).json()
    today_names = [t["description"] for t in today_detail["domains"][0]["tasks"]]
    assert "Daily LeetCode" in today_names
    assert "Ship hotfix PR" not in today_names

    # Today's new one-off task appears in default domain task list, while yesterday's past one-off auto-hides
    today_one_off = client.post(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={
            "description": "File taxes today",
            "is_recurring": False,
            "active_from": today.isoformat(),
        },
    )
    assert today_one_off.status_code == 201

    default_domain_tasks = client.get(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
    ).json()
    assert [t["description"] for t in default_domain_tasks] == [
        "Daily LeetCode",
        "File taxes today",
    ]

    # Toggling include_archived=true reveals yesterday's past one-off task
    all_domain_tasks = client.get(
        f"/domains/{domain['domain_id']}/tasks?include_archived=true",
        headers=alice["headers"],
    ).json()
    assert [t["description"] for t in all_domain_tasks] == [
        "Daily LeetCode",
        "Ship hotfix PR",
        "File taxes today",
    ]

    # Route-level guard: both DELETE and PATCH is_active=false reject one-off tasks with 409
    del_resp = client.delete(
        f"/tasks/{today_one_off.json()['task_id']}",
        headers=alice["headers"],
    )
    assert del_resp.status_code == 409
    assert del_resp.json()["code"] == "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"

    patch_resp = client.patch(
        f"/tasks/{today_one_off.json()['task_id']}",
        headers=alice["headers"],
        json={"is_active": False},
    )
    assert patch_resp.status_code == 409
    assert patch_resp.json()["code"] == "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"

    # Switching an already-inactive recurring task to one-off without reactivating is also rejected
    client.delete(f"/tasks/{recurring.json()['task_id']}", headers=alice["headers"])
    inactive_to_one_off = client.patch(
        f"/tasks/{recurring.json()['task_id']}",
        headers=alice["headers"],
        json={"is_recurring": False},
    )
    assert inactive_to_one_off.status_code == 409
    assert inactive_to_one_off.json()["code"] == "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"

    # Supplying is_active=True alongside is_recurring=False cleanly converts & reactivates it
    converted_active = client.patch(
        f"/tasks/{recurring.json()['task_id']}",
        headers=alice["headers"],
        json={"is_recurring": False, "is_active": True},
    )
    assert converted_active.status_code == 200
    assert converted_active.json()["is_recurring"] is False
    assert converted_active.json()["is_active"] is True


def test_task_routes_respect_x_timezone_across_midnight(client, alice, monkeypatch):
    from datetime import datetime, timezone

    # 2026-12-30 18:46 UTC == 2026-12-31 00:16 Asia/Kolkata
    fixed_utc_now = datetime(2026, 12, 30, 18, 46, tzinfo=timezone.utc)

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_utc_now.astimezone(tz) if tz is not None else fixed_utc_now.replace(tzinfo=None)

    monkeypatch.setenv("APP_TIMEZONE", "UTC")
    monkeypatch.setattr("app.config.datetime", _FrozenDateTime)

    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    domain_id = domain["domain_id"]

    ist_headers = {**alice["headers"], "X-Timezone": "Asia/Kolkata"}
    bad_tz_headers = {**alice["headers"], "X-Timezone": "Mars/Olympus_Mons"}

    # Yesterday's one-off task (2026-12-30 in IST)
    yday_one_off = client.post(
        f"/domains/{domain_id}/tasks",
        headers=ist_headers,
        json={"description": "Yesterday one-off", "is_recurring": False, "active_from": "2026-12-30"},
    )
    assert yday_one_off.status_code == 201

    # Explicit active_from=2026-12-31 succeeds in IST (would fail in UTC)
    today_explicit = client.post(
        f"/domains/{domain_id}/tasks",
        headers=ist_headers,
        json={"description": "IST explicit one-off", "is_recurring": False, "active_from": "2026-12-31"},
    )
    assert today_explicit.status_code == 201
    assert today_explicit.json()["active_from"] == "2026-12-31"

    # Omitted active_from defaults to IST today (2026-12-31), not UTC yesterday (2026-12-30)
    today_default = client.post(
        f"/domains/{domain_id}/tasks",
        headers=ist_headers,
        json={"description": "IST default one-off", "is_recurring": False},
    )
    assert today_default.status_code == 201
    assert today_default.json()["active_from"] == "2026-12-31"

    # True IST tomorrow (2027-01-01) is still rejected
    future_resp = client.post(
        f"/domains/{domain_id}/tasks",
        headers=ist_headers,
        json={"description": "IST tomorrow", "active_from": "2027-01-01"},
    )
    assert future_resp.status_code == 422
    assert future_resp.json()["code"] == "FUTURE_DATE_NOT_ALLOWED"

    # GET /domains/{id}/tasks without as_of uses X-Timezone -> hides 2026-12-30 one-off
    ist_list = client.get(f"/domains/{domain_id}/tasks", headers=ist_headers)
    assert ist_list.status_code == 200
    assert [t["description"] for t in ist_list.json()] == [
        "IST explicit one-off",
        "IST default one-off",
    ]

    # Explicit as_of overrides X-Timezone
    as_of_list = client.get(f"/domains/{domain_id}/tasks?as_of=2026-12-30", headers=ist_headers)
    assert as_of_list.status_code == 200
    assert [t["description"] for t in as_of_list.json()] == [
        "Yesterday one-off",
        "IST explicit one-off",
        "IST default one-off",
    ]

    # Invalid X-Timezone returns 422 INVALID_TIMEZONE on both POST and GET
    bad_post = client.post(
        f"/domains/{domain_id}/tasks",
        headers=bad_tz_headers,
        json={"description": "Bad tz task"},
    )
    assert bad_post.status_code == 422
    assert bad_post.json()["code"] == "INVALID_TIMEZONE"

    bad_get = client.get(f"/domains/{domain_id}/tasks", headers=bad_tz_headers)
    assert bad_get.status_code == 422
    assert bad_get.json()["code"] == "INVALID_TIMEZONE"

