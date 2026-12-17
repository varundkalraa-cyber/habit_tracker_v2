from fastapi.testclient import TestClient

from app.config import load_settings
from app.main import create_app


def test_default_cors_origins_loaded_in_settings(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    settings = load_settings()

    assert settings.cors_origins == (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


def test_custom_cors_origins_env_var_parsed_and_trimmed(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " https://app.example.com , http://localhost:3000 , ")

    settings = load_settings()

    assert settings.cors_origins == (
        "https://app.example.com",
        "http://localhost:3000",
    )


def test_cors_preflight_allows_configured_origin_and_blocks_disallowed(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    client = TestClient(create_app())

    allowed = client.options(
        "/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "authorization" in allowed.headers.get("access-control-allow-headers", "").lower()

    disallowed = client.options(
        "/auth/login",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert disallowed.headers.get("access-control-allow-origin") is None


def test_cors_header_present_on_actual_request_for_allowed_origin(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    client = TestClient(create_app())

    allowed = client.get("/auth/me", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    disallowed = client.get("/auth/me", headers={"Origin": "https://evil.example.com"})
    assert disallowed.headers.get("access-control-allow-origin") is None

