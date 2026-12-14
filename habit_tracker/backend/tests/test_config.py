from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.config import Settings, get_settings, get_today, load_settings


def test_load_settings_defaults(monkeypatch):
    for var in (
        "APP_ENV",
        "APP_TIMEZONE",
        "JWT_SECRET_KEY",
        "JWT_ACCESS_TOKEN_EXPIRE_DAYS",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = load_settings()

    assert isinstance(settings, Settings)
    assert settings.app_env == "development"
    assert settings.app_timezone == "UTC"
    assert settings.jwt_access_token_expire_days == 7
    assert settings.database_url.startswith("sqlite:///")
    assert settings.database_url.endswith("habit_tracker.db")
    assert len(settings.jwt_secret_key.encode("utf-8")) >= 32


def test_load_settings_from_environment(monkeypatch):
    secret = "a" * 40
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_DAYS", "14")
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/custom.db")

    settings = load_settings()

    assert settings.app_env == "production"
    assert settings.app_timezone == "Asia/Kolkata"
    assert settings.jwt_secret_key == secret
    assert settings.jwt_access_token_expire_days == 14
    assert settings.database_url == "sqlite:////tmp/custom.db"


def test_invalid_timezone_raises_value_error(monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "Mars/Olympus_Mons")

    with pytest.raises(ValueError, match="APP_TIMEZONE"):
        load_settings()


@pytest.mark.parametrize("bad_days", ["0", "-3", "abc"])
def test_invalid_jwt_expire_days_raises_value_error(monkeypatch, bad_days):
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_DAYS", bad_days)

    with pytest.raises(ValueError, match="JWT_ACCESS_TOKEN_EXPIRE_DAYS"):
        load_settings()


@pytest.mark.parametrize("secret", [None, "", "   ", "short-secret-under-32-bytes"])
def test_production_fails_fast_when_jwt_secret_missing_or_short(monkeypatch, secret):
    monkeypatch.setenv("APP_ENV", "production")
    if secret is None:
        monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("JWT_SECRET_KEY", secret)

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        load_settings()


def test_production_accepts_32_byte_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)

    settings = load_settings()

    assert settings.jwt_secret_key == "x" * 32


def test_get_today_respects_configured_timezone():
    kiritimati = Settings(
        app_env="development",
        app_timezone="Pacific/Kiritimati",
        jwt_secret_key="d" * 32,
        jwt_access_token_expire_days=7,
        database_url="sqlite:///:memory:",
    )
    pago_pago = Settings(
        app_env="development",
        app_timezone="Pacific/Pago_Pago",
        jwt_secret_key="d" * 32,
        jwt_access_token_expire_days=7,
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
