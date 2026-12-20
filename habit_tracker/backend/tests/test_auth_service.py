from datetime import datetime, timedelta, timezone
import json
import uuid

from cryptography.hazmat.primitives.asymmetric import ec, rsa
import jwt
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.models.users import User
from app.services.auth_service import (
    JWKSSupabaseTokenVerifier,
    VerifiedSupabaseClaims,
    decode_supabase_jwt,
    get_or_provision_user,
)
from app.services.exceptions import UnauthorizedError


_TEST_ISSUER = "https://exampleproj.supabase.co/auth/v1"
_TEST_AUDIENCE = "authenticated"


@pytest.fixture(scope="module")
def ec_keypair():
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


@pytest.fixture(scope="module")
def rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _make_jwt(
    private_key,
    *,
    algorithm: str = "ES256",
    sub: str | None = None,
    email: str | None = "Alice@Example.com",
    user_metadata: dict | None = None,
    iss: str | None = _TEST_ISSUER,
    aud: str | None = _TEST_AUDIENCE,
    exp: datetime | None = None,
    include_exp: bool = True,
    headers: dict | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict = {"iat": now}
    if sub is not None:
        payload["sub"] = sub
    if email is not None:
        payload["email"] = email
    if user_metadata is not None:
        payload["user_metadata"] = user_metadata
    if iss is not None:
        payload["iss"] = iss
    if aud is not None:
        payload["aud"] = aud
    if include_exp:
        payload["exp"] = exp if exp is not None else now + timedelta(hours=1)
    return jwt.encode(payload, private_key, algorithm=algorithm, headers=headers)


def test_decode_supabase_jwt_accepts_valid_es256_token(ec_keypair):
    private_key, public_key = ec_keypair
    sub_uuid = uuid.uuid4()
    token = _make_jwt(
        private_key,
        algorithm="ES256",
        sub=str(sub_uuid),
        email="  Alice@Example.COM  ",
        user_metadata={"full_name": "  Alice Wonderland  "},
    )

    claims = decode_supabase_jwt(
        token, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
    )

    assert claims == VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="alice@example.com",
        display_name="Alice Wonderland",
    )


def test_decode_supabase_jwt_accepts_valid_rs256_token(rsa_keypair):
    private_key, public_key = rsa_keypair
    sub_uuid = uuid.uuid4()
    token = _make_jwt(
        private_key,
        algorithm="RS256",
        sub=str(sub_uuid),
        email="bob@example.com",
        user_metadata={"name": "Bob Builder"},
    )

    claims = decode_supabase_jwt(
        token, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
    )

    assert claims == VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="bob@example.com",
        display_name="Bob Builder",
    )


def test_decode_supabase_jwt_rejects_expired_token(ec_keypair):
    private_key, public_key = ec_keypair
    token = _make_jwt(
        private_key,
        sub=str(uuid.uuid4()),
        exp=datetime.now(timezone.utc) - timedelta(minutes=5),
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_supabase_jwt(
            token, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "TOKEN_EXPIRED"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_decode_supabase_jwt_rejects_wrong_signing_key(ec_keypair):
    private_key, _ = ec_keypair
    other_public_key = ec.generate_private_key(ec.SECP256R1()).public_key()
    token = _make_jwt(private_key, sub=str(uuid.uuid4()))

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_supabase_jwt(
            token, other_public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_supabase_jwt_rejects_tampered_signature(ec_keypair):
    private_key, public_key = ec_keypair
    token = _make_jwt(private_key, sub=str(uuid.uuid4()))
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.tampered"

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_supabase_jwt(
            tampered, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_supabase_jwt_rejects_hs256_and_none_algorithms(ec_keypair):
    _, public_key = ec_keypair
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(uuid.uuid4()),
        "iss": _TEST_ISSUER,
        "aud": _TEST_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(hours=1),
    }

    hs256_token = jwt.encode(payload, "a" * 32, algorithm="HS256")
    none_token = jwt.encode(payload, key=None, algorithm="none")

    for bad_token in (hs256_token, none_token):
        with pytest.raises(UnauthorizedError) as exc_info:
            decode_supabase_jwt(
                bad_token, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
            )
        assert exc_info.value.status_code == 401
        assert exc_info.value.code == "INVALID_TOKEN"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"iss": "https://other.supabase.co/auth/v1"},
        {"iss": None},
        {"aud": "anon"},
        {"aud": None},
        {"include_exp": False},
        {"sub": None},
        {"sub": "not-a-uuid"},
    ],
)
def test_decode_supabase_jwt_rejects_invalid_claims(ec_keypair, kwargs):
    private_key, public_key = ec_keypair
    defaults = {"sub": str(uuid.uuid4())}
    defaults.update(kwargs)
    token = _make_jwt(private_key, **defaults)

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_supabase_jwt(
            token, public_key, issuer=_TEST_ISSUER, audience=_TEST_AUDIENCE
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_jwks_verifier_resolves_signing_key_by_kid_and_rejects_unknown_kid(ec_keypair):
    private_key, public_key = ec_keypair
    jwk_dict = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(public_key))
    jwk_dict["kid"] = "test-kid-1"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"

    jwk_client = jwt.PyJWKClient("https://exampleproj.supabase.co/auth/v1/.well-known/jwks.json")
    jwk_client.fetch_data = lambda: {"keys": [jwk_dict]}

    verifier = JWKSSupabaseTokenVerifier(
        jwks_url="https://exampleproj.supabase.co/auth/v1/.well-known/jwks.json",
        issuer=_TEST_ISSUER,
        audience=_TEST_AUDIENCE,
        jwk_client=jwk_client,
    )

    sub_uuid = uuid.uuid4()
    valid_token = _make_jwt(
        private_key,
        sub=str(sub_uuid),
        email="jwks@example.com",
        headers={"kid": "test-kid-1"},
    )
    claims = verifier.verify(valid_token)
    assert claims.supabase_user_id == sub_uuid
    assert claims.email == "jwks@example.com"

    unknown_kid_token = _make_jwt(
        private_key,
        sub=str(sub_uuid),
        headers={"kid": "unknown-kid"},
    )
    with pytest.raises(UnauthorizedError) as exc_info:
        verifier.verify(unknown_kid_token)
    assert exc_info.value.code == "INVALID_TOKEN"


def test_get_or_provision_user_creates_and_reuses_user(db_session):
    sub_uuid = uuid.uuid4()
    claims = VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="  Alice@Example.com  ",
        display_name="Alice",
    )

    created = get_or_provision_user(db_session, claims)
    assert created.user_id is not None
    assert created.supabase_user_id == sub_uuid
    assert created.email == "alice@example.com"
    assert created.display_name == "Alice"
    assert created.password_hash is None
    assert created.username == f"sb_{sub_uuid.hex}"

    reused = get_or_provision_user(db_session, claims)
    assert reused.user_id == created.user_id

    total_users = db_session.scalar(select(func.count()).select_from(User))
    assert total_users == 1


def test_get_or_provision_user_derives_display_name_from_email_prefix_when_missing(
    db_session,
):
    sub_uuid = uuid.uuid4()
    claims = VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="varun.kalra@example.com",
        display_name=None,
    )

    user = get_or_provision_user(db_session, claims)
    assert user.display_name == "varun.kalra"
    assert user.email == "varun.kalra@example.com"


def test_get_or_provision_user_handles_concurrent_insert_race(db_engine):
    sub_uuid = uuid.uuid4()
    claims = VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="race@example.com",
        display_name="Race User",
    )

    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session_a = SessionFactory()
    session_b = SessionFactory()

    # Simulate a race where session_a misses the initial lookup, then session_b
    # commits the same supabase_user_id before session_a commits.
    original_commit = session_a.commit
    raced = {"done": False}

    def racing_commit():
        if not raced["done"]:
            raced["done"] = True
            get_or_provision_user(session_b, claims)
        return original_commit()

    session_a.commit = racing_commit
    try:
        user_from_a = get_or_provision_user(session_a, claims)
        user_from_b = session_b.scalar(
            select(User).where(User.supabase_user_id == sub_uuid)
        )
        assert user_from_b is not None
        assert user_from_a.user_id == user_from_b.user_id
        total_users = session_b.scalar(select(func.count()).select_from(User))
        assert total_users == 1
    finally:
        session_a.close()
        session_b.close()
