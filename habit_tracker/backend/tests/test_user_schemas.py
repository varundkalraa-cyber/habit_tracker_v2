import importlib
import uuid
import warnings

from pydantic import PydanticDeprecatedSince20

import app.schemas.users_schemas as users_schemas
from app.models.users import User


def test_user_response_validates_from_orm_without_v1_config_deprecation(db_session):
    with warnings.catch_warnings():
        warnings.simplefilter("error", PydanticDeprecatedSince20)
        importlib.reload(users_schemas)

    UserResponse = users_schemas.UserResponse

    sub_uuid = uuid.uuid4()
    user = User(
        username=f"sb_{sub_uuid.hex}",
        password_hash=None,
        supabase_user_id=sub_uuid,
        email="alice@example.com",
        display_name="Alice",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    response = UserResponse.model_validate(user)

    assert response.model_dump() == {
        "user_id": user.user_id,
        "email": "alice@example.com",
        "display_name": "Alice",
    }
    assert UserResponse.model_config.get("from_attributes") is True
    assert not hasattr(UserResponse, "Config")
