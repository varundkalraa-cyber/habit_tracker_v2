from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models.users import User
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    UnauthorizedError,
)


_password_hasher = PasswordHash((Argon2Hasher(),))
_JWT_ALGORITHM = "HS256"
_MAX_USERNAME_LENGTH = 60
_MIN_PASSWORD_LENGTH = 8


def normalize_username(username: str) -> str:
    return username.strip().lower()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except (UnknownHashError, ValueError):
        return False


def create_access_token(
    user_id: int,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> str:
    active_settings = settings if settings is not None else get_settings()
    issued_at = now if now is not None else datetime.now(timezone.utc)
    if issued_at.tzinfo is None:
        issued_at = issued_at.replace(tzinfo=timezone.utc)
    expires_at = issued_at + timedelta(days=active_settings.jwt_access_token_expire_days)

    payload = {
        "sub": str(user_id),
        "iat": issued_at,
        "exp": expires_at,
    }
    return jwt.encode(payload, active_settings.jwt_secret_key, algorithm=_JWT_ALGORITHM)


def decode_access_token(
    token: str,
    settings: Settings | None = None,
) -> int:
    active_settings = settings if settings is not None else get_settings()
    try:
        payload = jwt.decode(
            token,
            active_settings.jwt_secret_key,
            algorithms=[_JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("TOKEN_EXPIRED", "Access token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.") from exc

    raw_sub = payload.get("sub")
    if not isinstance(raw_sub, str):
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.")

    try:
        return int(raw_sub)
    except ValueError as exc:
        raise UnauthorizedError("INVALID_TOKEN", "Invalid authentication token.") from exc


def register_user(session: Session, username: str, password: str) -> User:
    normalized = normalize_username(username)
    if not normalized or len(normalized) > _MAX_USERNAME_LENGTH:
        raise DomainValidationError(
            "INVALID_USERNAME",
            f"Username must be between 1 and {_MAX_USERNAME_LENGTH} characters.",
        )

    if len(password) < _MIN_PASSWORD_LENGTH:
        raise DomainValidationError(
            "INVALID_PASSWORD",
            f"Password must be at least {_MIN_PASSWORD_LENGTH} characters long.",
        )

    existing = session.scalar(
        select(User).where(func.lower(func.trim(User.username)) == normalized)
    )
    if existing is not None:
        raise ConflictError(
            "USERNAME_ALREADY_EXISTS",
            "A user with this username already exists.",
        )

    user = User(
        username=normalized,
        password_hash=hash_password(password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "USERNAME_ALREADY_EXISTS",
            "A user with this username already exists.",
        ) from exc

    session.refresh(user)
    return user


def authenticate_user(session: Session, username: str, password: str) -> User:
    normalized = normalize_username(username)
    user = session.scalar(
        select(User).where(func.lower(func.trim(User.username)) == normalized)
    )
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError("INVALID_CREDENTIALS", "Invalid username or password.")

    return user
