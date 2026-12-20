from dataclasses import dataclass
from typing import Any, Protocol
import uuid

import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.users import User
from app.services.exceptions import UnauthorizedError


_ALLOWED_ASYMMETRIC_ALGORITHMS = ("ES256", "RS256")
_MAX_DISPLAY_NAME_LENGTH = 100
_JWKS_CACHE_LIFESPAN_SECONDS = 300


@dataclass(frozen=True)
class VerifiedSupabaseClaims:
    supabase_user_id: uuid.UUID
    email: str | None = None
    display_name: str | None = None


class SupabaseTokenVerifier(Protocol):
    def verify(self, token: str) -> VerifiedSupabaseClaims: ...


def _normalize_email(raw_email: Any) -> str | None:
    if not isinstance(raw_email, str):
        return None
    normalized = raw_email.strip().lower()
    return normalized if normalized else None


def _extract_profile_display_name(payload: dict[str, Any]) -> str | None:
    # user_metadata is user-editable and is used solely for cosmetic display_name,
    # never for authorization decisions.
    metadata = payload.get("user_metadata")
    if not isinstance(metadata, dict):
        return None
    for key in ("full_name", "name"):
        raw = metadata.get(key)
        if isinstance(raw, str):
            trimmed = raw.strip()
            if trimmed:
                return trimmed[:_MAX_DISPLAY_NAME_LENGTH]
    return None


def _derive_display_name(
    profile_display_name: str | None,
    normalized_email: str | None,
) -> str | None:
    if profile_display_name is not None:
        trimmed = profile_display_name.strip()
        if trimmed:
            return trimmed[:_MAX_DISPLAY_NAME_LENGTH]
    if normalized_email is not None:
        local_part = normalized_email.split("@", 1)[0].strip()
        if local_part:
            return local_part[:_MAX_DISPLAY_NAME_LENGTH]
    return None


def decode_supabase_jwt(
    token: str,
    signing_key: Any,
    *,
    issuer: str,
    audience: str = "authenticated",
) -> VerifiedSupabaseClaims:
    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=list(_ALLOWED_ASYMMETRIC_ALGORITHMS),
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("TOKEN_EXPIRED", "Access token has expired.") from exc
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.") from exc

    raw_sub = payload.get("sub")
    if not isinstance(raw_sub, str):
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.")

    try:
        supabase_user_id = uuid.UUID(raw_sub)
    except ValueError as exc:
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.") from exc

    return VerifiedSupabaseClaims(
        supabase_user_id=supabase_user_id,
        email=_normalize_email(payload.get("email")),
        display_name=_extract_profile_display_name(payload),
    )


class JWKSSupabaseTokenVerifier:
    def __init__(
        self,
        *,
        jwks_url: str,
        issuer: str,
        audience: str = "authenticated",
        jwk_client: jwt.PyJWKClient | None = None,
    ) -> None:
        self.jwks_url = jwks_url
        self.issuer = issuer
        self.audience = audience
        self._jwk_client = (
            jwk_client
            if jwk_client is not None
            else jwt.PyJWKClient(jwks_url, lifespan=_JWKS_CACHE_LIFESPAN_SECONDS)
        )

    def verify(self, token: str) -> VerifiedSupabaseClaims:
        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(token)
        except (jwt.PyJWKClientError, jwt.InvalidTokenError, ValueError, TypeError) as exc:
            raise UnauthorizedError(
                "INVALID_TOKEN", "Invalid authentication token."
            ) from exc

        return decode_supabase_jwt(
            token,
            signing_key.key,
            issuer=self.issuer,
            audience=self.audience,
        )


def get_or_provision_user(session: Session, claims: VerifiedSupabaseClaims) -> User:
    existing = session.scalar(
        select(User).where(User.supabase_user_id == claims.supabase_user_id)
    )
    if existing is not None:
        return existing

    normalized_email = _normalize_email(claims.email)
    display_name = _derive_display_name(claims.display_name, normalized_email)
    internal_username = f"sb_{claims.supabase_user_id.hex}"

    user = User(
        username=internal_username,
        password_hash=None,
        supabase_user_id=claims.supabase_user_id,
        email=normalized_email,
        display_name=display_name,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raced_user = session.scalar(
            select(User).where(User.supabase_user_id == claims.supabase_user_id)
        )
        if raced_user is not None:
            return raced_user
        raise

    session.refresh(user)
    return user
