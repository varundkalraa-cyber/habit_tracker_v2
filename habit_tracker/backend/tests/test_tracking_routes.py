from datetime import date, timedelta

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_today
from app.dependencies import get_db
from app.main import create_app
from app.models.daily_logs import DailyLog
from app.models.domain_results import DomainResult


@pytest.fixture()
def client(db_session):
    app = create_app()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register_and_login(
    client: TestClient, username: str, password: str = "secure-password-1"
) -> dict:
    reg = client.post(
        "/auth/register",
        json={"username": username, "password": password},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user_id"]

    login = client.post(
        "/auth/login",
        data={"username": username, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {
        "user_id": user_id,
        "headers": {"Authorization": f"Bearer {token}"},
    }


@pytest.fixture()
def alice(client):
    return _register_and_login(client, "alice")


@pytest.fixture()
def bob(client):
    return _register_and_login(client, "bob")


def test_unauthenticated_tracking_endpoints_return_401(client):
    endpoints = [
        ("PUT", "/days/2025-01-06", {"notes": "Hello"}),
        ("PUT", "/tasks/1/logs/2025-01-06", {"completed": True}),
        ("PUT", "/days/2025-01-06/domains/1/result", {"mvd_status": False}),
    ]
    for method, path, payload in endpoints:
        resp = client.request(method, path, json=payload)
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        assert resp.json()["code"] == "INVALID_TOKEN"


def test_put_day_notes_creates_updates_and_rejects_future_date(client, alice):
    target = "2025-01-06"

    r1 = client.put(
        f"/days/{target}",
        headers=alice["headers"],
        json={"notes": "Solid start"},
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["user_id"] == alice["user_id"]
    assert body1["date"] == target
    assert body1["notes"] == "Solid start"
    assert isinstance(body1["created_at"], str)

    r2 = client.put(
        f"/days/{target}",
        headers=alice["headers"],
        json={"notes": "Updated note"},
    )
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["notes"] == "Updated note"
    assert body2["created_at"] == body1["created_at"]

    future = (get_today() + timedelta(days=1)).isoformat()
    r_future = client.put(
        f"/days/{future}",
        headers=alice["headers"],
        json={"notes": "Future"},
    )
    assert r_future.status_code == 422
    assert r_future.json()["code"] == "FUTURE_DATE_NOT_ALLOWED"
    assert "detail" in r_future.json()


def test_put_daily_log_draft_lifecycle_and_error_codes(client, db_session, alice, bob):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    task = client.post(
        f"/domains/{domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={"description": "Solve 1 problem", "is_mvd": True},
    ).json()
    task_id = task["task_id"]
    target = "2025-01-06"

    # Create draft log
    r1 = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=alice["headers"],
        json={"completed": True, "feedback": "Nice"},
    )
    assert r1.status_code == 200
    assert r1.json() == {
        "task_id": task_id,
        "user_id": alice["user_id"],
        "date": target,
        "completed": True,
        "feedback": "Nice",
    }
    # No DomainResult created prematurely
    assert db_session.scalars(select(DomainResult)).all() == []

    # Update draft log
    r2 = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=alice["headers"],
        json={"completed": False, "feedback": None},
    )
    assert r2.status_code == 200
    assert r2.json()["completed"] is False
    assert r2.json()["feedback"] is None

    # Feedback > 200 -> 422
    r_long = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=alice["headers"],
        json={"completed": True, "feedback": "x" * 201},
    )
    assert r_long.status_code == 422

    # Future date -> 422 FUTURE_DATE_NOT_ALLOWED
    future = (get_today() + timedelta(days=1)).isoformat()
    r_future = client.put(
        f"/tasks/{task_id}/logs/{future}",
        headers=alice["headers"],
        json={"completed": True},
    )
    assert r_future.status_code == 422
    assert r_future.json()["code"] == "FUTURE_DATE_NOT_ALLOWED"

    # Foreign user -> 404 TASK_NOT_FOUND
    r_bob = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=bob["headers"],
        json={"completed": True},
    )
    assert r_bob.status_code == 404
    assert r_bob.json()["code"] == "TASK_NOT_FOUND"

    # Missing task -> 404 TASK_NOT_FOUND
    r_missing = client.put(
        f"/tasks/999999/logs/{target}",
        headers=alice["headers"],
        json={"completed": True},
    )
    assert r_missing.status_code == 404
    assert r_missing.json()["code"] == "TASK_NOT_FOUND"

    # Inactive task -> 409 TASK_INACTIVE
    client.delete(f"/tasks/{task_id}", headers=alice["headers"])
    r_inactive = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=alice["headers"],
        json={"completed": True},
    )
    assert r_inactive.status_code == 409
    assert r_inactive.json()["code"] == "TASK_INACTIVE"

    # Archived domain -> 409 DOMAIN_ARCHIVED
    client.delete(f"/domains/{domain['domain_id']}", headers=alice["headers"])
    r_archived = client.put(
        f"/tasks/{task_id}/logs/{target}",
        headers=alice["headers"],
        json={"completed": True},
    )
    assert r_archived.status_code == 409
    assert r_archived.json()["code"] == "DOMAIN_ARCHIVED"


def test_put_domain_result_grading_mvd_guardrails_and_tenant_isolation(
    client, db_session, alice, bob
):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 2},
    ).json()
    domain_id = domain["domain_id"]

    t1 = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "MVD task", "is_mvd": True},
    ).json()
    t2 = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Regular task", "is_mvd": False},
    ).json()

    no_mvd_domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Reading", "minimum": 1},
    ).json()
    client.post(
        f"/domains/{no_mvd_domain['domain_id']}/tasks",
        headers=alice["headers"],
        json={"description": "Read 10 pages", "is_mvd": False},
    )

    mon = "2025-01-06"  # Monday
    tue = "2025-01-07"  # Tuesday
    wed = "2025-01-08"  # Wednesday

    # 1. Atomic inline grading -> MVD on Monday
    r_mon = client.put(
        f"/days/{mon}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": True,
            "mvd_reason": "  Flu  ",
            "tasks": [{"task_id": t1["task_id"], "completed": True, "feedback": "Minimal"}],
        },
    )
    assert r_mon.status_code == 200
    assert r_mon.json() == {
        "domain_id": domain_id,
        "user_id": alice["user_id"],
        "date": mon,
        "status": "MVD",
        "mvd_reason": "Flu",
    }

    # 2. Second MVD on Tuesday -> succeeds
    r_tue = client.put(
        f"/days/{tue}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": True,
            "mvd_reason": "Still recovering",
            "tasks": [{"task_id": t1["task_id"], "completed": True}],
        },
    )
    assert r_tue.status_code == 200
    assert r_tue.json()["status"] == "MVD"

    # 3. Third MVD on Wednesday -> 422 MVD_WEEKLY_LIMIT_EXHAUSTED (and rolls back inline log)
    r_wed_mvd = client.put(
        f"/days/{wed}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": True,
            "mvd_reason": "Third attempt",
            "tasks": [{"task_id": t1["task_id"], "completed": True}],
        },
    )
    assert r_wed_mvd.status_code == 422
    assert r_wed_mvd.json()["code"] == "MVD_WEEKLY_LIMIT_EXHAUSTED"
    assert db_session.get(DailyLog, (t1["task_id"], alice["user_id"], date(2025, 1, 8))) is None

    # 4. Missing MVD reason -> 422 MVD_REASON_REQUIRED
    r_no_reason = client.put(
        f"/days/{mon}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={"mvd_status": True, "mvd_reason": "   "},
    )
    assert r_no_reason.status_code == 422
    assert r_no_reason.json()["code"] == "MVD_REASON_REQUIRED"

    # 5. No active MVD tasks -> 422 NO_ACTIVE_MVD_TASKS
    r_no_mvd = client.put(
        f"/days/{mon}/domains/{no_mvd_domain['domain_id']}/result",
        headers=alice["headers"],
        json={"mvd_status": True, "mvd_reason": "Tired"},
    )
    assert r_no_mvd.status_code == 422
    assert r_no_mvd.json()["code"] == "NO_ACTIVE_MVD_TASKS"

    # 6. Invalid inline task_id -> 422 INVALID_TASK_FOR_DOMAIN
    r_bad_task = client.put(
        f"/days/{wed}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={"tasks": [{"task_id": 999999, "completed": True}]},
    )
    assert r_bad_task.status_code == 422
    assert r_bad_task.json()["code"] == "INVALID_TASK_FOR_DOMAIN"

    # 7. Re-grade Monday MVD -> WIN clears mvd_reason
    r_regrade = client.put(
        f"/days/{mon}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": False,
            "tasks": [
                {"task_id": t1["task_id"], "completed": True},
                {"task_id": t2["task_id"], "completed": True},
            ],
        },
    )
    assert r_regrade.status_code == 200
    assert r_regrade.json()["status"] == "WIN"
    assert r_regrade.json()["mvd_reason"] is None

    # 8. Future date -> 422 FUTURE_DATE_NOT_ALLOWED
    future = (get_today() + timedelta(days=1)).isoformat()
    r_future = client.put(
        f"/days/{future}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={"mvd_status": False},
    )
    assert r_future.status_code == 422
    assert r_future.json()["code"] == "FUTURE_DATE_NOT_ALLOWED"

    # 9. Cross-user isolation -> 404 DOMAIN_NOT_FOUND
    r_bob = client.put(
        f"/days/{mon}/domains/{domain_id}/result",
        headers=bob["headers"],
        json={"mvd_status": False},
    )
    assert r_bob.status_code == 404
    assert r_bob.json()["code"] == "DOMAIN_NOT_FOUND"

    # 10. Archived domain -> 409 DOMAIN_ARCHIVED
    client.delete(f"/domains/{domain_id}", headers=alice["headers"])
    r_archived = client.put(
        f"/days/{wed}/domains/{domain_id}/result",
        headers=alice["headers"],
        json={"mvd_status": False},
    )
    assert r_archived.status_code == 409
    assert r_archived.json()["code"] == "DOMAIN_ARCHIVED"


def test_put_domain_result_concurrent_modification_returns_409(
    client, db_session, alice, monkeypatch
):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1},
    ).json()
    domain_id = domain["domain_id"]
    task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Solve 1 problem", "is_mvd": False},
    ).json()

    def fail_on_commit():
        raise IntegrityError("INSERT INTO domain_results", {}, Exception("simulated race"))

    monkeypatch.setattr(db_session, "commit", fail_on_commit)

    resp = client.put(
        f"/days/2025-01-06/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": False,
            "tasks": [{"task_id": task["task_id"], "completed": True}],
        },
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["code"] == "CONCURRENT_MODIFICATION"
    assert isinstance(body["detail"], str) and body["detail"]
