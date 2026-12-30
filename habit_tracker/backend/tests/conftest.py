from datetime import datetime, timedelta, timezone
import uuid

from cryptography.hazmat.primitives.asymmetric import ec
import jwt
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.db import enable_sqlite_foreign_keys
from app.services.auth_service import VerifiedSupabaseClaims, decode_supabase_jwt


_DEFAULT_SIGNING_KEY = object()


class OfflineSupabaseAuth:
    """Deterministic, 100% offline asymmetric (ES256) Supabase JWT issuer/verifier for tests."""

    def __init__(
        self,
        *,
        issuer: str = "https://test-project.supabase.co/auth/v1",
        audience: str = "authenticated",
    ) -> None:
        self._private_key = ec.generate_private_key(ec.SECP256R1())
        self.public_key = self._private_key.public_key()
        self.issuer = issuer
        self.audience = audience

    def verify(self, token: str) -> VerifiedSupabaseClaims:
        return decode_supabase_jwt(
            token,
            self.public_key,
            issuer=self.issuer,
            audience=self.audience,
        )

    def issue_token(
        self,
        *,
        sub: str | uuid.UUID | None = None,
        email: str | None = None,
        display_name: str | None = None,
        user_metadata: dict | None = None,
        iss: str | None = None,
        include_iss: bool = True,
        aud: str | None = None,
        include_aud: bool = True,
        exp: datetime | None = None,
        include_exp: bool = True,
        algorithm: str = "ES256",
        signing_key=_DEFAULT_SIGNING_KEY,
        headers: dict | None = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        payload: dict = {"iat": now}
        if sub is not None:
            payload["sub"] = str(sub)
        if email is not None:
            payload["email"] = email
        if user_metadata is not None:
            payload["user_metadata"] = user_metadata
        elif display_name is not None:
            payload["user_metadata"] = {"full_name": display_name}
        if include_iss:
            payload["iss"] = iss if iss is not None else self.issuer
        if include_aud:
            payload["aud"] = aud if aud is not None else self.audience
        if include_exp:
            payload["exp"] = exp if exp is not None else now + timedelta(hours=1)
        key = self._private_key if signing_key is _DEFAULT_SIGNING_KEY else signing_key
        return jwt.encode(payload, key, algorithm=algorithm, headers=headers)

    def auth_headers(
        self,
        *,
        sub: uuid.UUID | None = None,
        email: str | None = None,
        display_name: str | None = None,
    ) -> dict[str, str]:
        token = self.issue_token(
            sub=sub if sub is not None else uuid.uuid4(),
            email=email,
            display_name=display_name,
        )
        return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def offline_auth() -> OfflineSupabaseAuth:
    return OfflineSupabaseAuth()


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", enable_sqlite_foreign_keys)

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    test_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )
    with test_session_local() as session:
        yield session


@pytest.fixture()
def freeze_utc_now(monkeypatch):
    def _freeze(utc_now: datetime, *, app_timezone: str = "UTC") -> None:
        class _FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return (
                    utc_now.astimezone(tz)
                    if tz is not None
                    else utc_now.replace(tzinfo=None)
                )

        monkeypatch.setenv("APP_TIMEZONE", app_timezone)
        monkeypatch.setattr("app.config.datetime", _FrozenDateTime)

    return _freeze
