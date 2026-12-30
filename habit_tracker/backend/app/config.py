from dataclasses import dataclass
from datetime import date, datetime
import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_URL = f"sqlite:///{BASE_DIR / 'habit_tracker.db'}"
_DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
_DEFAULT_SUPABASE_JWT_AUDIENCE = "authenticated"


_POSTGRES_DRIVER_PREFIX = "postgresql+psycopg://"
_BARE_POSTGRES_PREFIXES = ("postgres://", "postgresql://")


def normalize_database_url(url: str) -> str:
    """Point bare ``postgres://``/``postgresql://`` URLs (as issued by hosting
    providers) at the installed psycopg (v3) driver; leave others untouched."""
    for prefix in _BARE_POSTGRES_PREFIXES:
        if url.startswith(prefix):
            return _POSTGRES_DRIVER_PREFIX + url[len(prefix):]
    return url


def _optional_env(name: str) -> str | None:
    raw = os.environ.get(name)
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped if stripped else None


@dataclass(frozen=True)
class SupabaseAuthConfig:
    jwks_url: str
    issuer: str
    audience: str = _DEFAULT_SUPABASE_JWT_AUDIENCE


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_timezone: str
    database_url: str
    cors_origins: tuple[str, ...] = _DEFAULT_CORS_ORIGINS
    supabase_url: str | None = None
    supabase_jwks_url: str | None = None
    supabase_jwt_issuer: str | None = None
    supabase_jwt_audience: str = _DEFAULT_SUPABASE_JWT_AUDIENCE

    @property
    def supabase_auth(self) -> SupabaseAuthConfig | None:
        if self.supabase_jwks_url is None or self.supabase_jwt_issuer is None:
            return None
        return SupabaseAuthConfig(
            jwks_url=self.supabase_jwks_url,
            issuer=self.supabase_jwt_issuer,
            audience=self.supabase_jwt_audience,
        )


def load_settings() -> Settings:
    app_env = os.environ.get("APP_ENV", "development").strip() or "development"
    app_timezone = os.environ.get("APP_TIMEZONE", "UTC").strip() or "UTC"

    try:
        ZoneInfo(app_timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError(f"Invalid APP_TIMEZONE: {app_timezone!r}") from exc

    raw_supabase_url = _optional_env("SUPABASE_URL")
    supabase_url = raw_supabase_url.rstrip("/") if raw_supabase_url else None

    supabase_jwks_url = _optional_env("SUPABASE_JWKS_URL")
    if supabase_jwks_url is None and supabase_url is not None:
        supabase_jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"

    supabase_jwt_issuer = _optional_env("SUPABASE_JWT_ISSUER")
    if supabase_jwt_issuer is None and supabase_url is not None:
        supabase_jwt_issuer = f"{supabase_url}/auth/v1"

    supabase_jwt_audience = (
        _optional_env("SUPABASE_JWT_AUDIENCE") or _DEFAULT_SUPABASE_JWT_AUDIENCE
    )

    if app_env == "production" and (
        supabase_jwks_url is None or supabase_jwt_issuer is None
    ):
        raise ValueError(
            "SUPABASE_URL (or both SUPABASE_JWKS_URL and SUPABASE_JWT_ISSUER) "
            "must be set when APP_ENV is 'production'."
        )

    database_url = normalize_database_url(
        os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
    )

    raw_cors = os.environ.get("CORS_ORIGINS")
    if raw_cors is None:
        cors_origins = _DEFAULT_CORS_ORIGINS
    else:
        cors_origins = tuple(
            origin.strip() for origin in raw_cors.split(",") if origin.strip()
        )

    return Settings(
        app_env=app_env,
        app_timezone=app_timezone,
        database_url=database_url,
        cors_origins=cors_origins,
        supabase_url=supabase_url,
        supabase_jwks_url=supabase_jwks_url,
        supabase_jwt_issuer=supabase_jwt_issuer,
        supabase_jwt_audience=supabase_jwt_audience,
    )


def get_settings() -> Settings:
    return load_settings()


def get_today(
    settings: Settings | None = None,
    timezone_name: str | None = None,
) -> date:
    if timezone_name is not None and timezone_name.strip():
        tz_key = timezone_name.strip()
        try:
            tz = ZoneInfo(tz_key)
        except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
            raise ValueError(f"Invalid timezone: {tz_key!r}") from exc
        return datetime.now(tz).date()

    active_settings = settings if settings is not None else get_settings()
    return datetime.now(ZoneInfo(active_settings.app_timezone)).date()
