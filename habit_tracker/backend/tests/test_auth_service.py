from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import Settings
from app.models.users import User
from app.services.auth_service import (
    authenticate_user,
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_username,
    register_user,
    verify_password,
)
from app.services.exceptions import (
    ConflictError,
    DomainValidationError,
    UnauthorizedError,
)


def _test_settings(secret: str = "test-secret-key-at-least-32-bytes-long!!", expire_days: int = 7) -> Settings:
    return Settings(
        app_env="test",
        app_timezone="UTC",
        jwt_secret_key=secret,
        jwt_access_token_expire_days=expire_days,
        database_url="sqlite:///:memory:",
    )


def test_argon2id_password_hashing_and_verification():
    hashed = hash_password("correct-horse-battery")

    assert hashed.startswith("$argon2id$")
    assert hashed != "correct-horse-battery"
    assert verify_password("correct-horse-battery", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password(" correct-horse-battery ", hashed) is False


def test_normalize_username_trims_and_lowercases():
    assert normalize_username("  Alice_123  ") == "alice_123"


def test_access_token_roundtrip_and_claims():
    settings = _test_settings(expire_days=7)
    now = datetime.now(timezone.utc).replace(microsecond=0)

    token = create_access_token(user_id=42, settings=settings, now=now)
    header = jwt.get_unverified_header(token)
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])

    assert header["alg"] == "HS256"
    assert payload["sub"] == "42"
    assert payload["iat"] == int(now.timestamp())
    assert payload["exp"] == int((now + timedelta(days=7)).timestamp())
    assert decode_access_token(token, settings=settings) == 42


def test_decode_access_token_rejects_expired_token():
    settings = _test_settings(expire_days=1)
    past = datetime.now(timezone.utc) - timedelta(days=2)
    expired_token = create_access_token(user_id=7, settings=settings, now=past)

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(expired_token, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "TOKEN_EXPIRED"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_decode_access_token_rejects_wrong_secret():
    issuer_settings = _test_settings(secret="issuer-secret-key-at-least-32-bytes-long!")
    verifier_settings = _test_settings(secret="other-secret-key-at-least-32-bytes-long!!")
    token = create_access_token(user_id=1, settings=issuer_settings)

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(token, settings=verifier_settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_access_token_rejects_tampered_token():
    settings = _test_settings()
    token = create_access_token(user_id=1, settings=settings)
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.tampered_signature"

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(tampered, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_access_token_rejects_hs512_algorithm():
    settings = _test_settings(secret="a" * 64)
    now = datetime.now(timezone.utc)
    hs512_token = jwt.encode(
        {"sub": "1", "iat": now, "exp": now + timedelta(days=1)},
        settings.jwt_secret_key,
        algorithm="HS512",
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(hs512_token, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_access_token_rejects_none_algorithm():
    settings = _test_settings()
    now = datetime.now(timezone.utc)
    none_token = jwt.encode(
        {"sub": "1", "iat": now, "exp": now + timedelta(days=1)},
        key=None,
        algorithm="none",
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(none_token, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_access_token_rejects_missing_exp():
    settings = _test_settings()
    token_without_exp = jwt.encode(
        {"sub": "1"},
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(token_without_exp, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_access_token_rejects_non_integer_sub():
    settings = _test_settings()
    now = datetime.now(timezone.utc)
    bad_sub_token = jwt.encode(
        {"sub": "not-an-int", "iat": now, "exp": now + timedelta(days=1)},
        settings.jwt_secret_key,
        algorithm="HS256",
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(bad_sub_token, settings=settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_register_user_normalizes_username_and_hashes_password(db_session):
    user = register_user(db_session, username="  Alice_One  ", password="  secret12  ")

    assert user.user_id is not None
    assert user.username == "alice_one"
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password("  secret12  ", user.password_hash) is True
    assert verify_password("secret12", user.password_hash) is False


def test_register_user_rejects_case_insensitive_duplicate(db_session):
    register_user(db_session, username="Alice", password="password123")

    with pytest.raises(ConflictError) as exc_info:
        register_user(db_session, username="  ALICE  ", password="password456")

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "USERNAME_ALREADY_EXISTS"


@pytest.mark.parametrize(
    "username,password",
    [
        ("", "password123"),
        ("   ", "password123"),
        ("a" * 61, "password123"),
        ("validuser", "short77"),
    ],
)
def test_register_user_rejects_invalid_inputs(db_session, username, password):
    with pytest.raises(DomainValidationError) as exc_info:
        register_user(db_session, username=username, password=password)

    assert exc_info.value.status_code == 422


def test_authenticate_user_valid_and_invalid_credentials(db_session):
    created = register_user(db_session, username="Bob", password="my-secure-password")

    authenticated = authenticate_user(db_session, username="  BOB ", password="my-secure-password")
    assert authenticated.user_id == created.user_id
    assert authenticated.username == "bob"

    with pytest.raises(UnauthorizedError) as bad_pw:
        authenticate_user(db_session, username="bob", password="wrong-password")
    assert bad_pw.value.status_code == 401
    assert bad_pw.value.code == "INVALID_CREDENTIALS"

    with pytest.raises(UnauthorizedError) as missing_user:
        authenticate_user(db_session, username="unknown_user", password="my-secure-password")
    assert missing_user.value.status_code == 401
    assert missing_user.value.code == "INVALID_CREDENTIALS"


def test_legacy_padded_username_authenticates_and_blocks_duplicate_registration(db_session):
    legacy_user = User(
        username=" LegacyUser ",
        password_hash=hash_password("legacy-secret-123"),
    )
    db_session.add(legacy_user)
    db_session.commit()
    db_session.refresh(legacy_user)

    authenticated = authenticate_user(db_session, username="legacyuser", password="legacy-secret-123")
    assert authenticated.user_id == legacy_user.user_id

    with pytest.raises(ConflictError) as exc_info:
        register_user(db_session, username="legacyuser", password="new-password-456")

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "USERNAME_ALREADY_EXISTS"
