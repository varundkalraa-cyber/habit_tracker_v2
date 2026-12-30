from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.config import Settings, get_settings, get_today, load_settings


def test_load_settings_defaults(monkeypatch):
    for var in (
        "APP_ENV",
        "APP_TIMEZONE",
        "DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_JWKS_URL",
        "SUPABASE_JWT_ISSUER",
        "SUPABASE_JWT_AUDIENCE",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = load_settings()

    assert isinstance(settings, Settings)
    assert settings.app_env == "development"
    assert settings.app_timezone == "UTC"
    assert settings.database_url.startswith("sqlite:///")
    assert settings.database_url.endswith("habit_tracker.db")
    assert settings.supabase_url is None
    assert settings.supabase_jwks_url is None
    assert settings.supabase_jwt_issuer is None
    assert settings.supabase_jwt_audience == "authenticated"


def test_load_settings_derives_jwks_and_issuer_from_supabase_url(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/custom.db")
    monkeypatch.setenv("SUPABASE_URL", "https://exampleproj.supabase.co/")
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.delenv("SUPABASE_JWT_ISSUER", raising=False)
    monkeypatch.delenv("SUPABASE_JWT_AUDIENCE", raising=False)

    settings = load_settings()

    assert settings.app_env == "production"
    assert settings.app_timezone == "Asia/Kolkata"
    assert settings.database_url == "sqlite:////tmp/custom.db"
    assert settings.supabase_url == "https://exampleproj.supabase.co"
    assert (
        settings.supabase_jwks_url
        == "https://exampleproj.supabase.co/auth/v1/.well-known/jwks.json"
    )
    assert settings.supabase_jwt_issuer == "https://exampleproj.supabase.co/auth/v1"
    assert settings.supabase_jwt_audience == "authenticated"


def test_load_settings_allows_explicit_jwks_issuer_and_audience_overrides(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv(
        "SUPABASE_JWKS_URL",
        "https://custom.supabase.co/auth/v1/.well-known/jwks.json",
    )
    monkeypatch.setenv("SUPABASE_JWT_ISSUER", "https://custom.supabase.co/auth/v1")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "custom-aud")

    settings = load_settings()

    assert settings.supabase_url is None
    assert (
        settings.supabase_jwks_url
        == "https://custom.supabase.co/auth/v1/.well-known/jwks.json"
    )
    assert settings.supabase_jwt_issuer == "https://custom.supabase.co/auth/v1"
    assert settings.supabase_jwt_audience == "custom-aud"


def test_invalid_timezone_raises_value_error(monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "Mars/Olympus_Mons")

    with pytest.raises(ValueError, match="APP_TIMEZONE"):
        load_settings()


@pytest.mark.parametrize("supabase_url", [None, "", "   "])
def test_production_fails_fast_when_supabase_auth_config_missing(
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
        load_settings()


def test_get_today_respects_configured_timezone():
    kiritimati = Settings(
        app_env="development",
        app_timezone="Pacific/Kiritimati",
        database_url="sqlite:///:memory:",
    )
    pago_pago = Settings(
        app_env="development",
        app_timezone="Pacific/Pago_Pago",
        database_url="sqlite:///:memory:",
    )

    today_east = get_today(kiritimati)
    today_west = get_today(pago_pago)

    assert isinstance(today_east, date)
    assert today_east == datetime.now(ZoneInfo("Pacific/Kiritimati")).date()
    assert today_west == datetime.now(ZoneInfo("Pacific/Pago_Pago")).date()
    # UTC+14 and UTC-11 are 25 hours apart, so their calendar dates always differ.
    assert today_east > today_west


def test_get_settings_returns_settings(monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "UTC")
    settings = get_settings()
    assert isinstance(settings, Settings)
    assert get_today(settings) == datetime.now(ZoneInfo("UTC")).date()


def test_get_today_accepts_explicit_timezone_override():
    utc_settings = Settings(
        app_env="development",
        app_timezone="UTC",
        database_url="sqlite:///:memory:",
    )

    today_east = get_today(utc_settings, timezone_name="Pacific/Kiritimati")
    today_west = get_today(utc_settings, timezone_name="Pacific/Pago_Pago")
    today_kolkata = get_today(utc_settings, timezone_name="Asia/Kolkata")
    today_calcutta = get_today(utc_settings, timezone_name="Asia/Calcutta")
    today_blank = get_today(utc_settings, timezone_name="   ")

    assert today_east == datetime.now(ZoneInfo("Pacific/Kiritimati")).date()
    assert today_west == datetime.now(ZoneInfo("Pacific/Pago_Pago")).date()
    assert today_calcutta == today_kolkata
    assert today_east > today_west
    assert today_blank == datetime.now(ZoneInfo("UTC")).date()


def test_get_today_rejects_invalid_timezone_override():
    utc_settings = Settings(
        app_env="development",
        app_timezone="UTC",
        database_url="sqlite:///:memory:",
    )

    with pytest.raises(ValueError, match="Invalid timezone"):
        get_today(utc_settings, timezone_name="Mars/Olympus_Mons")

