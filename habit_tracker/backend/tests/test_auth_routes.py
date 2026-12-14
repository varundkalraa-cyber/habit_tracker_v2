from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest

from app.dependencies import get_db
from app.main import create_app
from app.services.auth_service import create_access_token


@pytest.fixture()
def client(db_session):
    app = create_app()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_register_creates_user_and_returns_201(client):
    response = client.post(
        "/auth/register",
        json={"username": "  Alice  ", "password": "secure-password-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["user_id"], int)
    assert body["username"] == "alice"
    assert "password_hash" not in body
    assert "password" not in body


def test_register_duplicate_case_insensitive_returns_409(client):
    first = client.post(
        "/auth/register",
        json={"username": "Alice", "password": "secure-password-1"},
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/auth/register",
        json={"username": "  ALICE ", "password": "different-password"},
    )

    assert duplicate.status_code == 409
    body = duplicate.json()
    assert body["code"] == "USERNAME_ALREADY_EXISTS"
    assert isinstance(body["detail"], str) and body["detail"]


def test_register_short_password_returns_422(client):
    response = client.post(
        "/auth/register",
        json={"username": "alice", "password": "short77"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_register_blank_username_returns_422(client):
    response = client.post(
        "/auth/register",
        json={"username": "   ", "password": "secure-password-1"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_login_returns_bearer_token_and_auth_me_returns_current_user(client):
    reg = client.post(
        "/auth/register",
        json={"username": "Alice", "password": "  space-password  "},
    )
    assert reg.status_code == 201
    registered = reg.json()

    login = client.post(
        "/auth/login",
        data={"username": "ALICE", "password": "  space-password  "},
    )
    assert login.status_code == 200
    token_body = login.json()
    assert token_body["token_type"] == "bearer"
    assert isinstance(token_body["access_token"], str) and token_body["access_token"]

    me = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json() == {
        "user_id": registered["user_id"],
        "username": "alice",
    }


def test_login_bad_credentials_returns_401(client):
    client.post(
        "/auth/register",
        json={"username": "alice", "password": "secure-password-1"},
    )

    bad_pw = client.post(
        "/auth/login",
        data={"username": "alice", "password": "wrong-password"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.headers.get("www-authenticate") == "Bearer"
    assert bad_pw.json()["code"] == "INVALID_CREDENTIALS"

    unknown_user = client.post(
        "/auth/login",
        data={"username": "nobody", "password": "secure-password-1"},
    )
    assert unknown_user.status_code == 401
    assert unknown_user.headers.get("www-authenticate") == "Bearer"
    assert unknown_user.json()["code"] == "INVALID_CREDENTIALS"


def test_auth_me_missing_token_returns_401(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json()["code"] == "INVALID_TOKEN"


def test_auth_me_invalid_token_returns_401(client):
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json()["code"] == "INVALID_TOKEN"


def test_auth_me_expired_token_returns_401_token_expired(client):
    reg = client.post(
        "/auth/register",
        json={"username": "alice", "password": "secure-password-1"},
    )
    user_id = reg.json()["user_id"]
    expired_token = create_access_token(
        user_id=user_id,
        now=datetime.now(timezone.utc) - timedelta(days=10),
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json()["code"] == "TOKEN_EXPIRED"


def test_auth_me_token_for_missing_user_returns_401(client):
    orphan_token = create_access_token(user_id=999999)

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {orphan_token}"},
    )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json()["code"] == "INVALID_TOKEN"


@pytest.mark.parametrize("secret", [None, "", "too-short-secret"])
def test_create_app_fails_fast_in_production_without_valid_jwt_secret(monkeypatch, secret):
    monkeypatch.setenv("APP_ENV", "production")
    if secret is None:
        monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("JWT_SECRET_KEY", secret)

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app()


def test_create_app_succeeds_in_production_with_valid_32_byte_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 32)

    app = create_app()
    assert app is not None
