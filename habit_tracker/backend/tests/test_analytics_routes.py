from datetime import date, timedelta
import uuid

from fastapi.testclient import TestClient
import pytest

from app.config import get_today
from app.dependencies import get_db, get_token_verifier
from app.main import create_app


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


def test_unauthenticated_analytics_and_dashboard_routes_return_401(client):
    paths = [
        "/domains/1/analytics",
        "/domains/1/results",
        "/days",
        "/days/2025-01-06",
        "/dashboard",
    ]
    for path in paths:
        resp = client.get(path)
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        assert resp.json()["code"] == "INVALID_TOKEN"


def test_analytics_and_results_routes_404_422_and_200(client, alice, bob):
    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1, "is_primary": True},
    ).json()
    domain_id = domain["domain_id"]
    task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Solve 1 problem", "is_mvd": True},
    ).json()

    # Brand-new domain analytics -> 200 zeroed
    r_zero = client.get(
        f"/domains/{domain_id}/analytics?as_of=2025-01-07",
        headers=alice["headers"],
    )
    assert r_zero.status_code == 200
    assert r_zero.json() == {
        "domain_id": domain_id,
        "current_streak": 0,
        "misses": 0,
        "misses_in_week": 0,
        "mvd_in_week": 0,
        "weekly_misses": 0,
        "weekly_mvd": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
        "remaining_mvd_this_week": 2,
        "graded_today": False,
        "evaluation_cutoff": "2025-01-06",
    }

    # Grade 2025-01-06 WIN and 2025-01-07 MVD
    client.put(
        f"/days/2025-01-06/domains/{domain_id}/result",
        headers=alice["headers"],
        json={"tasks": [{"task_id": task["task_id"], "completed": True}]},
    )
    client.put(
        f"/days/2025-01-07/domains/{domain_id}/result",
        headers=alice["headers"],
        json={
            "mvd_status": True,
            "mvd_reason": "Travel",
            "tasks": [{"task_id": task["task_id"], "completed": True}],
        },
    )

    # Point-in-time as_of=2025-01-06 ignores 2025-01-07 MVD
    r_as_of = client.get(
        f"/domains/{domain_id}/analytics?as_of=2025-01-06",
        headers=alice["headers"],
    )
    assert r_as_of.status_code == 200
    assert r_as_of.json()["current_streak"] == 1
    assert r_as_of.json()["remaining_mvd_this_week"] == 2
    assert r_as_of.json()["graded_today"] is True
    assert r_as_of.json()["evaluation_cutoff"] == "2025-01-06"

    # Results date-range filter -> 200
    r_results = client.get(
        f"/domains/{domain_id}/results?start_date=2025-01-07&end_date=2025-01-07",
        headers=alice["headers"],
    )
    assert r_results.status_code == 200
    assert r_results.json() == [
        {
            "domain_id": domain_id,
            "user_id": alice["user_id"],
            "date": "2025-01-07",
            "status": "MVD",
            "mvd_reason": "Travel",
        }
    ]

    # Invalid date range -> 422 INVALID_DATE_RANGE
    r_bad_range = client.get(
        f"/domains/{domain_id}/results?start_date=2025-01-08&end_date=2025-01-06",
        headers=alice["headers"],
    )
    assert r_bad_range.status_code == 422
    assert r_bad_range.json()["code"] == "INVALID_DATE_RANGE"

    # Foreign user & missing domain -> 404 DOMAIN_NOT_FOUND
    for path in (f"/domains/{domain_id}/analytics", f"/domains/{domain_id}/results"):
        r_bob = client.get(path, headers=bob["headers"])
        assert r_bob.status_code == 404
        assert r_bob.json()["code"] == "DOMAIN_NOT_FOUND"

    for path in ("/domains/999999/analytics", "/domains/999999/results"):
        r_missing = client.get(path, headers=alice["headers"])
        assert r_missing.status_code == 404
        assert r_missing.json()["code"] == "DOMAIN_NOT_FOUND"


def test_days_list_and_day_detail_routes_200_and_422(client, alice):
    client.put(
        "/days/2025-01-06",
        headers=alice["headers"],
        json={"notes": "Monday reflection"},
    )
    client.put(
        "/days/2025-01-08",
        headers=alice["headers"],
        json={"notes": "Wednesday reflection"},
    )

    r_list = client.get(
        "/days?start_date=2025-01-07&end_date=2025-01-09",
        headers=alice["headers"],
    )
    assert r_list.status_code == 200
    days = r_list.json()
    assert len(days) == 1
    assert days[0]["date"] == "2025-01-08"
    assert days[0]["notes"] == "Wednesday reflection"

    r_bad_range = client.get(
        "/days?start_date=2025-01-10&end_date=2025-01-05",
        headers=alice["headers"],
    )
    assert r_bad_range.status_code == 422
    assert r_bad_range.json()["code"] == "INVALID_DATE_RANGE"

    r_detail = client.get("/days/2025-01-06", headers=alice["headers"])
    assert r_detail.status_code == 200
    assert r_detail.json() == {
        "date": "2025-01-06",
        "notes": "Monday reflection",
        "domains": [],
    }


def test_end_to_end_user_lifecycle_tracking_archiving_cutoff_and_dashboard(
    client, offline_auth
):
    # 1. Authenticate & auto-provision user
    auth = _authenticate(client, offline_auth, "harvey_e2e")
    headers = auth["headers"]

    today = get_today()
    yesterday = today - timedelta(days=1)
    today_iso = today.isoformat()
    yesterday_iso = yesterday.isoformat()

    # 2. Create Primary ("Coding") & Secondary ("Studying") + extra Primary ("Fitness" to archive)
    coding = client.post(
        "/domains",
        headers=headers,
        json={
            "domain_name": "Coding",
            "description": "Algorithms & backend",
            "is_primary": True,
            "minimum": 2,
        },
    ).json()
    coding_id = coding["domain_id"]
    c_t1 = client.post(
        f"/domains/{coding_id}/tasks",
        headers=headers,
        json={"description": "Solve 1 LeetCode", "is_mvd": True},
    ).json()
    c_t2 = client.post(
        f"/domains/{coding_id}/tasks",
        headers=headers,
        json={"description": "Build feature", "is_mvd": False},
    ).json()

    studying = client.post(
        "/domains",
        headers=headers,
        json={
            "domain_name": "Studying",
            "description": "Systems design",
            "is_primary": False,
            "minimum": 2,
        },
    ).json()
    studying_id = studying["domain_id"]
    s_t1 = client.post(
        f"/domains/{studying_id}/tasks",
        headers=headers,
        json={"description": "Read 1 chapter", "is_mvd": True},
    ).json()
    s_t2 = client.post(
        f"/domains/{studying_id}/tasks",
        headers=headers,
        json={"description": "Write summary notes", "is_mvd": False},
    ).json()

    fitness = client.post(
        "/domains",
        headers=headers,
        json={
            "domain_name": "Fitness",
            "description": "Morning gym",
            "is_primary": True,
            "minimum": 1,
        },
    ).json()
    fitness_id = fitness["domain_id"]
    f_t1 = client.post(
        f"/domains/{fitness_id}/tasks",
        headers=headers,
        json={"description": "30m run", "is_mvd": True},
    ).json()

    # 3. Save Day notes & incremental DailyLog drafts on yesterday
    r_notes = client.put(
        f"/days/{yesterday_iso}",
        headers=headers,
        json={"notes": "Busy day: Coding full win, Studying MVD, Fitness win"},
    )
    assert r_notes.status_code == 200

    assert (
        client.put(
            f"/tasks/{c_t1['task_id']}/logs/{yesterday_iso}",
            headers=headers,
            json={"completed": True, "feedback": "Graph problem"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/tasks/{c_t2['task_id']}/logs/{yesterday_iso}",
            headers=headers,
            json={"completed": True, "feedback": "Shipped API"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/tasks/{s_t1['task_id']}/logs/{yesterday_iso}",
            headers=headers,
            json={"completed": True, "feedback": "Read DDIA"},
        ).status_code
        == 200
    )

    # 4. Grade independent same-day outcomes on yesterday: Coding = WIN, Studying = MVD, Fitness = WIN
    r_coding_yest = client.put(
        f"/days/{yesterday_iso}/domains/{coding_id}/result",
        headers=headers,
        json={"mvd_status": False},
    )
    assert r_coding_yest.status_code == 200
    assert r_coding_yest.json()["status"] == "WIN"

    r_studying_yest = client.put(
        f"/days/{yesterday_iso}/domains/{studying_id}/result",
        headers=headers,
        json={"mvd_status": True, "mvd_reason": "Late work meeting"},
    )
    assert r_studying_yest.status_code == 200
    assert r_studying_yest.json()["status"] == "MVD"
    assert r_studying_yest.json()["mvd_reason"] == "Late work meeting"

    r_fitness_yest = client.put(
        f"/days/{yesterday_iso}/domains/{fitness_id}/result",
        headers=headers,
        json={"tasks": [{"task_id": f_t1["task_id"], "completed": True}]},
    )
    assert r_fitness_yest.status_code == 200
    assert r_fitness_yest.json()["status"] == "WIN"

    # Also setup another baseline WIN for Studying 2 days ago so Studying has streak 1 paused by yesterday's MVD!
    two_days_ago_iso = (today - timedelta(days=2)).isoformat()
    client.put(
        f"/days/{two_days_ago_iso}/domains/{studying_id}/result",
        headers=headers,
        json={
            "tasks": [
                {"task_id": s_t1["task_id"], "completed": True},
                {"task_id": s_t2["task_id"], "completed": True},
            ]
        },
    )

    # 5. Deactivate c_t2 (and lower Coding minimum to 1) & archive Fitness
    assert client.delete(f"/tasks/{c_t2['task_id']}", headers=headers).status_code == 200
    assert (
        client.patch(
            f"/domains/{coding_id}",
            headers=headers,
            json={"minimum": 1},
        ).status_code
        == 200
    )
    assert client.delete(f"/domains/{fitness_id}", headers=headers).status_code == 200

    # 6. Grade Coding today -> WIN, while leaving Studying ungraded today
    r_coding_today = client.put(
        f"/days/{today_iso}/domains/{coding_id}/result",
        headers=headers,
        json={"tasks": [{"task_id": c_t1["task_id"], "completed": True}]},
    )
    assert r_coding_today.status_code == 200
    assert r_coding_today.json()["status"] == "WIN"

    # 7. Inspect historical GET /days/{yesterday} & /domains/{fitness_id}/results
    hist_day = client.get(f"/days/{yesterday_iso}", headers=headers)
    assert hist_day.status_code == 200
    hist_body = hist_day.json()
    assert hist_body["notes"] == "Busy day: Coding full win, Studying MVD, Fitness win"
    # Archived Fitness & deactivated c_t2 remain visible on yesterday!
    assert [d["domain_name"] for d in hist_body["domains"]] == [
        "Coding",
        "Fitness",
        "Studying",
    ]
    coding_hist = hist_body["domains"][0]
    assert [t["task_id"] for t in coding_hist["tasks"]] == [
        c_t1["task_id"],
        c_t2["task_id"],
    ]
    assert coding_hist["tasks"][1]["is_active"] is False
    assert coding_hist["tasks"][1]["completed"] is True

    fitness_hist = hist_body["domains"][1]
    assert fitness_hist["is_active"] is False
    assert fitness_hist["result"]["status"] == "WIN"

    # On today's GET /days/{today}, archived Fitness and deactivated c_t2 are excluded
    today_day = client.get(f"/days/{today_iso}", headers=headers).json()
    assert [d["domain_name"] for d in today_day["domains"]] == ["Coding", "Studying"]
    assert [t["task_id"] for t in today_day["domains"][0]["tasks"]] == [c_t1["task_id"]]

    # Archived Fitness results & analytics remain readable
    r_fit_results = client.get(f"/domains/{fitness_id}/results", headers=headers)
    assert r_fit_results.status_code == 200
    assert len(r_fit_results.json()) == 1
    assert r_fit_results.json()[0]["status"] == "WIN"

    # 8. Verify independent per-domain Evaluation Cutoff & GET /dashboard
    dash_resp = client.get("/dashboard", headers=headers)
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["as_of"] == today_iso
    assert [d["domain_name"] for d in dash["primary_domains"]] == ["Coding"]
    assert [d["domain_name"] for d in dash["secondary_domains"]] == ["Studying"]

    dash_coding = dash["primary_domains"][0]
    assert dash_coding["graded_today"] is True
    assert dash_coding["today_status"] == "WIN"
    assert dash_coding["analytics"]["evaluation_cutoff"] == today_iso
    assert dash_coding["analytics"]["current_streak"] == 2

    dash_studying = dash["secondary_domains"][0]
    assert dash_studying["graded_today"] is False
    assert dash_studying["today_status"] is None
    assert dash_studying["analytics"]["evaluation_cutoff"] == yesterday_iso
    # Streak of 1 (from 2 days ago WIN, paused by yesterday MVD) is NOT penalized by ungraded today!
    assert dash_studying["analytics"]["current_streak"] == 1
    assert dash_studying["analytics"]["misses"] == 0


def test_dashboard_as_of_query_param_and_cross_user_isolation(client, alice, bob):
    d_alice = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1, "is_primary": True},
    ).json()
    t_alice = client.post(
        f"/domains/{d_alice['domain_id']}/tasks",
        headers=alice["headers"],
        json={"description": "Code", "is_mvd": False},
    ).json()

    client.put(
        f"/days/2025-01-06/domains/{d_alice['domain_id']}/result",
        headers=alice["headers"],
        json={"tasks": [{"task_id": t_alice["task_id"], "completed": True}]},
    )
    client.put(
        f"/days/2025-01-07/domains/{d_alice['domain_id']}/result",
        headers=alice["headers"],
        json={"tasks": [{"task_id": t_alice["task_id"], "completed": False}]},
    )

    # Alice dashboard as_of=2025-01-06 ignores 2025-01-07 LOSS
    r_alice = client.get("/dashboard?as_of=2025-01-06", headers=alice["headers"])
    assert r_alice.status_code == 200
    body_alice = r_alice.json()
    assert body_alice["as_of"] == "2025-01-06"
    assert len(body_alice["primary_domains"]) == 1
    assert body_alice["primary_domains"][0]["today_status"] == "WIN"
    assert body_alice["primary_domains"][0]["analytics"]["current_streak"] == 1
    assert body_alice["primary_domains"][0]["analytics"]["misses"] == 0

    # Bob sees empty dashboard and empty /days/2025-01-06
    r_bob_dash = client.get("/dashboard?as_of=2025-01-06", headers=bob["headers"])
    assert r_bob_dash.status_code == 200
    assert r_bob_dash.json() == {
        "as_of": "2025-01-06",
        "primary_domains": [],
        "secondary_domains": [],
    }

    r_bob_day = client.get("/days/2025-01-06", headers=bob["headers"])
    assert r_bob_day.status_code == 200
    assert r_bob_day.json() == {
        "date": "2025-01-06",
        "notes": None,
        "domains": [],
    }


def test_day_view_respects_task_active_from_and_keeps_active_domains_visible(
    client, alice
):
    today = get_today()
    yesterday = today - timedelta(days=1)
    two_days_ago = today - timedelta(days=2)

    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1, "is_primary": True},
    ).json()
    domain_id = domain["domain_id"]

    # Task created today (active_from defaults to today)
    today_task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={"description": "Today only task"},
    ).json()
    assert today_task["active_from"] == today.isoformat()

    # Task created with active_from=yesterday
    backfilled_task = client.post(
        f"/domains/{domain_id}/tasks",
        headers=alice["headers"],
        json={
            "description": "Yesterday backfilled task",
            "active_from": yesterday.isoformat(),
        },
    ).json()
    assert backfilled_task["active_from"] == yesterday.isoformat()

    # On two_days_ago: active domain still shown, neither task appears
    d_two_ago = client.get(
        f"/days/{two_days_ago.isoformat()}", headers=alice["headers"]
    )
    assert d_two_ago.status_code == 200
    assert [d["domain_name"] for d in d_two_ago.json()["domains"]] == ["Coding"]
    assert d_two_ago.json()["domains"][0]["tasks"] == []

    # On yesterday: only backfilled_task appears, today_task does NOT
    d_yest = client.get(f"/days/{yesterday.isoformat()}", headers=alice["headers"])
    assert d_yest.status_code == 200
    assert [t["task_id"] for t in d_yest.json()["domains"][0]["tasks"]] == [
        backfilled_task["task_id"]
    ]

    # On today: both tasks appear
    d_today = client.get(f"/days/{today.isoformat()}", headers=alice["headers"])
    assert d_today.status_code == 200
    assert [t["task_id"] for t in d_today.json()["domains"][0]["tasks"]] == [
        today_task["task_id"],
        backfilled_task["task_id"],
    ]


def test_dashboard_and_analytics_respect_x_timezone_and_allow_as_of_override(
    client, alice, freeze_utc_now
):
    from datetime import datetime, timezone

    # 2026-12-30 18:46 UTC == 2026-12-31 00:16 Asia/Kolkata
    freeze_utc_now(datetime(2026, 12, 30, 18, 46, tzinfo=timezone.utc))

    domain = client.post(
        "/domains",
        headers=alice["headers"],
        json={"domain_name": "Coding", "minimum": 1, "is_primary": True},
    ).json()
    domain_id = domain["domain_id"]

    ist_headers = {**alice["headers"], "X-Timezone": "Asia/Kolkata"}
    unknown_tz_headers = {**alice["headers"], "X-Timezone": "Etc/Unknown"}

    # Dashboard without as_of resolves today from X-Timezone (2026-12-31)
    dash_ist = client.get("/dashboard", headers=ist_headers)
    assert dash_ist.status_code == 200
    assert dash_ist.json()["as_of"] == "2026-12-31"
    assert dash_ist.json()["primary_domains"][0]["analytics"]["evaluation_cutoff"] == "2026-12-30"

    # Explicit as_of overrides X-Timezone
    dash_explicit = client.get("/dashboard?as_of=2026-12-30", headers=ist_headers)
    assert dash_explicit.status_code == 200
    assert dash_explicit.json()["as_of"] == "2026-12-30"
    assert dash_explicit.json()["primary_domains"][0]["analytics"]["evaluation_cutoff"] == "2026-12-29"

    # Analytics without as_of resolves today from X-Timezone (2026-12-31 -> cutoff 2026-12-30)
    analytics_ist = client.get(f"/domains/{domain_id}/analytics", headers=ist_headers)
    assert analytics_ist.status_code == 200
    assert analytics_ist.json()["evaluation_cutoff"] == "2026-12-30"

    # Unrecognized X-Timezone falls back cleanly to APP_TIMEZONE (UTC 2026-12-30) and never breaks explicit as_of
    dash_fallback = client.get("/dashboard", headers=unknown_tz_headers)
    assert dash_fallback.status_code == 200
    assert dash_fallback.json()["as_of"] == "2026-12-30"

    dash_fallback_explicit = client.get("/dashboard?as_of=2026-12-31", headers=unknown_tz_headers)
    assert dash_fallback_explicit.status_code == 200
    assert dash_fallback_explicit.json()["as_of"] == "2026-12-31"

    analytics_fallback = client.get(f"/domains/{domain_id}/analytics", headers=unknown_tz_headers)
    assert analytics_fallback.status_code == 200
    assert analytics_fallback.json()["evaluation_cutoff"] == "2026-12-29"

