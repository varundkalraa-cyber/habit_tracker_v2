from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.database.db import enable_sqlite_foreign_keys
from app.dependencies import get_db, get_token_verifier
from app.main import create_app
from app.models.users import User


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


def test_legacy_register_and_login_endpoints_are_retired(client):
    register_res = client.post(
        "/auth/register",
        json={"username": "alice", "password": "secure-password-1"},
    )
    assert register_res.status_code == 404

    login_res = client.post(
        "/auth/login",
        data={"username": "alice", "password": "secure-password-1"},
    )
    assert login_res.status_code == 404


def test_auth_me_auto_provisions_user_and_is_idempotent(
    client, db_session, offline_auth
):
    sub_uuid = uuid.uuid4()
    headers = offline_auth.auth_headers(
        sub=sub_uuid,
        email="  Alice@Example.com ",
        display_name="Alice Wonderland",
    )

    first = client.get("/auth/me", headers=headers)
    assert first.status_code == 200
    body = first.json()
    assert isinstance(body["user_id"], int)
    assert body == {
        "user_id": body["user_id"],
        "email": "alice@example.com",
        "display_name": "Alice Wonderland",
    }

    second = client.get("/auth/me", headers=headers)
    assert second.status_code == 200
    assert second.json() == body

    total_users = db_session.scalar(select(func.count()).select_from(User))
    assert total_users == 1


def test_auth_me_derives_display_name_from_email_prefix_when_no_profile_name(
    client, offline_auth
):
    headers = offline_auth.auth_headers(
        sub=uuid.uuid4(),
        email="jane.doe@example.com",
        display_name=None,
    )

    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "jane.doe@example.com"
    assert body["display_name"] == "jane.doe"


def test_first_authenticated_request_to_protected_endpoint_auto_provisions_user(
    client, db_session, offline_auth
):
    sub_uuid = uuid.uuid4()
    headers = offline_auth.auth_headers(
        sub=sub_uuid,
        email="firstcall@example.com",
        display_name="First Call",
    )

    domains_res = client.get("/domains", headers=headers)
    assert domains_res.status_code == 200
    assert domains_res.json() == []

    provisioned = db_session.scalar(
        select(User).where(User.supabase_user_id == sub_uuid)
    )
    assert provisioned is not None
    assert provisioned.email == "firstcall@example.com"
    assert provisioned.display_name == "First Call"


def test_concurrent_first_requests_provision_single_user_without_errors(
    tmp_path, offline_auth
):
    db_file = tmp_path / "concurrent_auth.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    app = create_app()

    def override_get_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_token_verifier] = lambda: offline_auth

    sub_uuid = uuid.uuid4()
    headers = offline_auth.auth_headers(
        sub=sub_uuid,
        email="concurrent@example.com",
        display_name="Concurrent User",
    )

    try:
        with TestClient(app) as test_client:
            def call_me():
                return test_client.get("/auth/me", headers=headers)

            with ThreadPoolExecutor(max_workers=6) as pool:
                responses = list(pool.map(lambda _: call_me(), range(6)))

        assert all(r.status_code == 200 for r in responses)
        user_ids = {r.json()["user_id"] for r in responses}
        assert len(user_ids) == 1

        with SessionFactory() as verify_session:
            total_users = verify_session.scalar(select(func.count()).select_from(User))
            assert total_users == 1
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_auth_me_missing_token_returns_401(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    body = response.json()
    assert body["code"] == "INVALID_TOKEN"
    assert isinstance(body["detail"], str) and body["detail"]


def test_auth_me_malformed_token_returns_401(client):
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    body = response.json()
    assert body["code"] == "INVALID_TOKEN"
    assert isinstance(body["detail"], str) and body["detail"]


def test_auth_me_expired_token_returns_401_token_expired(client, offline_auth):
    expired_token = offline_auth.issue_token(
        sub=uuid.uuid4(),
        email="expired@example.com",
        exp=datetime.now(timezone.utc) - timedelta(minutes=10),
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    body = response.json()
    assert body["code"] == "TOKEN_EXPIRED"
    assert isinstance(body["detail"], str) and body["detail"]


def test_auth_me_invalid_signature_returns_401(client, offline_auth):
    other_private_key = ec.generate_private_key(ec.SECP256R1())
    bad_sig_token = offline_auth.issue_token(
        sub=uuid.uuid4(),
        signing_key=other_private_key,
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {bad_sig_token}"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json()["code"] == "INVALID_TOKEN"


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"sub": uuid.uuid4(), "iss": "https://wrong.supabase.co/auth/v1"},
        {"sub": uuid.uuid4(), "aud": "anon"},
        {"sub": None},
        {"sub": "not-a-uuid"},
    ],
)
def test_auth_me_rejects_wrong_issuer_audience_or_subject(
    client, offline_auth, token_kwargs
):
    token = offline_auth.issue_token(**token_kwargs)

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    body = response.json()
    assert body["code"] == "INVALID_TOKEN"
    assert isinstance(body["detail"], str) and body["detail"]


@pytest.mark.parametrize("supabase_url", [None, "", "   "])
def test_create_app_fails_fast_in_production_without_supabase_url(
    monkeypatch, supabase_url
):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.delenv("SUPABASE_JWT_ISSUER", raising=False)
    if supabase_url is None:
        monkeypatch.delenv("SUPABASE_URL", raising=False)
    else:
        monkeypatch.setenv("SUPABASE_URL", supabase_url)

    with pytest.raises(ValueError, match="SUPABASE_URL"):
        create_app()


def test_create_app_succeeds_in_production_with_supabase_url(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", "https://exampleproj.supabase.co")

    app = create_app()
    assert app is not None
