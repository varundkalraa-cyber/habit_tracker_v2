from collections.abc import Generator
from functools import lru_cache

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.db import SessionLocal
from app.models.users import User
from app.services.auth_service import (
    JWKSSupabaseTokenVerifier,
    SupabaseTokenVerifier,
    VerifiedSupabaseClaims,
    get_or_provision_user,
)
from app.services.exceptions import UnauthorizedError


bearer_scheme = HTTPBearer(auto_error=False)


class _UnconfiguredSupabaseTokenVerifier:
    def verify(self, token: str) -> VerifiedSupabaseClaims:
        raise RuntimeError(
            "Supabase JWKS verification is not configured. "
            "Set SUPABASE_URL (or SUPABASE_JWKS_URL and SUPABASE_JWT_ISSUER)."
        )


@lru_cache(maxsize=8)
def _build_jwks_verifier(
    jwks_url: str,
    issuer: str,
    audience: str,
) -> JWKSSupabaseTokenVerifier:
    return JWKSSupabaseTokenVerifier(
        jwks_url=jwks_url,
        issuer=issuer,
        audience=audience,
    )


def get_token_verifier() -> SupabaseTokenVerifier:
    settings = get_settings()
    if settings.supabase_jwks_url is None or settings.supabase_jwt_issuer is None:
        return _UnconfiguredSupabaseTokenVerifier()
    return _build_jwks_verifier(
        settings.supabase_jwks_url,
        settings.supabase_jwt_issuer,
        settings.supabase_jwt_audience,
    )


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
