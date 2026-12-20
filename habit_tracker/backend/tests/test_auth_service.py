from datetime import datetime, timedelta, timezone
import json
import uuid

from cryptography.hazmat.primitives.asymmetric import ec, rsa
import jwt
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.config import SupabaseAuthConfig
from app.models.users import User
from app.services.auth_service import (
    JWKSSupabaseTokenVerifier,
    VerifiedSupabaseClaims,
    decode_supabase_jwt,
    get_or_provision_user,
)
from app.services.exceptions import UnauthorizedError


@pytest.fixture(scope="module")
def rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def test_decode_supabase_jwt_accepts_valid_es256_token(offline_auth):
    sub_uuid = uuid.uuid4()
    token = offline_auth.issue_token(
        sub=sub_uuid,
        email="  Alice@Example.COM  ",
        user_metadata={"full_name": "  Alice Wonderland  "},
    )

    claims = offline_auth.verify(token)

    assert claims == VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="alice@example.com",
        display_name="Alice Wonderland",
    )


def test_decode_supabase_jwt_accepts_valid_rs256_token(offline_auth, rsa_keypair):
    private_key, public_key = rsa_keypair
    sub_uuid = uuid.uuid4()
    token = offline_auth.issue_token(
        sub=sub_uuid,
        email="bob@example.com",
        user_metadata={"name": "Bob Builder"},
        algorithm="RS256",
        signing_key=private_key,
    )

    claims = decode_supabase_jwt(
        token,
        public_key,
        issuer=offline_auth.issuer,
        audience=offline_auth.audience,
    )

    assert claims == VerifiedSupabaseClaims(
        supabase_user_id=sub_uuid,
        email="bob@example.com",
        display_name="Bob Builder",
    )


def test_decode_supabase_jwt_rejects_expired_token(offline_auth):
    token = offline_auth.issue_token(
        sub=uuid.uuid4(),
        exp=datetime.now(timezone.utc) - timedelta(minutes=5),
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        offline_auth.verify(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "TOKEN_EXPIRED"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_decode_supabase_jwt_rejects_wrong_signing_key(offline_auth):
    other_public_key = ec.generate_private_key(ec.SECP256R1()).public_key()
    token = offline_auth.issue_token(sub=uuid.uuid4())

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_supabase_jwt(
            token,
            other_public_key,
            issuer=offline_auth.issuer,
            audience=offline_auth.audience,
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_supabase_jwt_rejects_tampered_signature(offline_auth):
    token = offline_auth.issue_token(sub=uuid.uuid4())
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.tampered"

    with pytest.raises(UnauthorizedError) as exc_info:
        offline_auth.verify(tampered)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_decode_supabase_jwt_rejects_hs256_and_none_algorithms(offline_auth):
    hs256_token = offline_auth.issue_token(
        sub=uuid.uuid4(),
        algorithm="HS256",
        signing_key="a" * 32,
    )
    none_token = offline_auth.issue_token(
        sub=uuid.uuid4(),
        algorithm="none",
        signing_key=None,
    )

    for bad_token in (hs256_token, none_token):
        with pytest.raises(UnauthorizedError) as exc_info:
            offline_auth.verify(bad_token)
        assert exc_info.value.status_code == 401
        assert exc_info.value.code == "INVALID_TOKEN"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"iss": "https://other.supabase.co/auth/v1"},
        {"include_iss": False},
        {"aud": "anon"},
        {"include_aud": False},
        {"include_exp": False},
        {"sub": None},
        {"sub": "not-a-uuid"},
    ],
)
def test_decode_supabase_jwt_rejects_invalid_claims(offline_auth, kwargs):
    defaults: dict = {"sub": uuid.uuid4()}
    defaults.update(kwargs)
    token = offline_auth.issue_token(**defaults)

    with pytest.raises(UnauthorizedError) as exc_info:
        offline_auth.verify(token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_TOKEN"


def test_jwks_verifier_resolves_signing_key_by_kid_and_rejects_unknown_kid(
    offline_auth,
):
    jwk_dict = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(offline_auth.public_key))
    jwk_dict["kid"] = "test-kid-1"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"

    jwks_url = f"{offline_auth.issuer}/.well-known/jwks.json"
    jwk_client = jwt.PyJWKClient(jwks_url)
    jwk_client.fetch_data = lambda: {"keys": [jwk_dict]}

    verifier = JWKSSupabaseTokenVerifier(
        SupabaseAuthConfig(
            jwks_url=jwks_url,
            issuer=offline_auth.issuer,
            audience=offline_auth.audience,
        ),
        jwk_client=jwk_client,
    )

    sub_uuid = uuid.uuid4()
    valid_token = offline_auth.issue_token(
        sub=sub_uuid,
        email="jwks@example.com",
        headers={"kid": "test-kid-1"},
    )
    claims = verifier.verify(valid_token)
    assert claims.supabase_user_id == sub_uuid
    assert claims.email == "jwks@example.com"

    unknown_kid_token = offline_auth.issue_token(
        sub=sub_uuid,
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
