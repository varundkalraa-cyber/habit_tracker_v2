from dataclasses import dataclass
from datetime import date, datetime
import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_URL = f"sqlite:///{BASE_DIR / 'habit_tracker.db'}"
_DEV_DEFAULT_JWT_SECRET = "dev-only-insecure-secret-key-change-in-production-32bytes"
_DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


_POSTGRES_DRIVER_PREFIX = "postgresql+psycopg://"
_BARE_POSTGRES_PREFIXES = ("postgres://", "postgresql://")


def normalize_database_url(url: str) -> str:
    """Point bare ``postgres://``/``postgresql://`` URLs (as issued by hosting
    providers) at the installed psycopg (v3) driver; leave others untouched."""
    for prefix in _BARE_POSTGRES_PREFIXES:
        if url.startswith(prefix):
            return _POSTGRES_DRIVER_PREFIX + url[len(prefix):]
    return url


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_timezone: str
    jwt_secret_key: str
    jwt_access_token_expire_days: int
    database_url: str
    cors_origins: tuple[str, ...] = _DEFAULT_CORS_ORIGINS


def load_settings() -> Settings:
    app_env = os.environ.get("APP_ENV", "development").strip() or "development"
    app_timezone = os.environ.get("APP_TIMEZONE", "UTC").strip() or "UTC"

    try:
        ZoneInfo(app_timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError(f"Invalid APP_TIMEZONE: {app_timezone!r}") from exc

    raw_expire_days = os.environ.get("JWT_ACCESS_TOKEN_EXPIRE_DAYS", "7")
    try:
        jwt_access_token_expire_days = int(raw_expire_days)
    except ValueError as exc:
        raise ValueError(
            f"Invalid JWT_ACCESS_TOKEN_EXPIRE_DAYS: {raw_expire_days!r}. Expected a positive integer."
        ) from exc

    if jwt_access_token_expire_days <= 0:
        raise ValueError(
            f"Invalid JWT_ACCESS_TOKEN_EXPIRE_DAYS: {jwt_access_token_expire_days}. Expected a positive integer."
        )

    raw_secret = os.environ.get("JWT_SECRET_KEY")
    if app_env == "production":
        if raw_secret is None or not raw_secret.strip() or len(raw_secret.encode("utf-8")) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be set and at least 32 bytes when APP_ENV is 'production'."
            )
        jwt_secret_key = raw_secret
    else:
        jwt_secret_key = raw_secret if (raw_secret is not None and raw_secret.strip()) else _DEV_DEFAULT_JWT_SECRET

    database_url = normalize_database_url(os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL)

    raw_cors = os.environ.get("CORS_ORIGINS")
    if raw_cors is None:
        cors_origins = _DEFAULT_CORS_ORIGINS
    else:
        cors_origins = tuple(origin.strip() for origin in raw_cors.split(",") if origin.strip())

    return Settings(
        app_env=app_env,
        app_timezone=app_timezone,
        jwt_secret_key=jwt_secret_key,
        jwt_access_token_expire_days=jwt_access_token_expire_days,
        database_url=database_url,
        cors_origins=cors_origins,
    )


def get_settings() -> Settings:
    return load_settings()


def get_today(settings: Settings | None = None) -> date:
    active_settings = settings if settings is not None else get_settings()
    return datetime.now(ZoneInfo(active_settings.app_timezone)).date()
