from collections.abc import Generator
from datetime import date
from functools import lru_cache

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import SupabaseAuthConfig, get_settings, get_today
from app.database.db import SessionLocal
from app.models.users import User
from app.services.auth_service import (
    JWKSSupabaseTokenVerifier,
    SupabaseTokenVerifier,
    VerifiedSupabaseClaims,
    get_or_provision_user,
)
from app.services.exceptions import DomainValidationError, UnauthorizedError


bearer_scheme = HTTPBearer(auto_error=False)


class _UnconfiguredSupabaseTokenVerifier:
    def verify(self, token: str) -> VerifiedSupabaseClaims:
        raise RuntimeError(
            "Supabase JWKS verification is not configured. "
            "Set SUPABASE_URL (or SUPABASE_JWKS_URL and SUPABASE_JWT_ISSUER)."
        )


@lru_cache(maxsize=8)
def _build_jwks_verifier(config: SupabaseAuthConfig) -> JWKSSupabaseTokenVerifier:
    return JWKSSupabaseTokenVerifier(config)


def get_token_verifier() -> SupabaseTokenVerifier:
    auth_config = get_settings().supabase_auth
    if auth_config is None:
        return _UnconfiguredSupabaseTokenVerifier()
    return _build_jwks_verifier(auth_config)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    verifier: SupabaseTokenVerifier = Depends(get_token_verifier),
) -> User:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise UnauthorizedError("INVALID_TOKEN", "Missing authentication token.")

    claims = verifier.verify(credentials.credentials)
    return get_or_provision_user(db, claims)


def get_request_today(
    x_timezone: str | None = Header(default=None, alias="X-Timezone"),
) -> date:
    try:
        return get_today(timezone_name=x_timezone)
    except ValueError as exc:
        raise DomainValidationError("INVALID_TIMEZONE", str(exc)) from exc
