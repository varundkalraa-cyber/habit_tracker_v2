import importlib
import warnings

from pydantic import PydanticDeprecatedSince20

import app.schemas.users_schemas as users_schemas
from app.models.users import User


def test_user_response_validates_from_orm_without_v1_config_deprecation(db_session):
    with warnings.catch_warnings():
        warnings.simplefilter("error", PydanticDeprecatedSince20)
        importlib.reload(users_schemas)

    UserResponse = users_schemas.UserResponse

    user = User(username="schema_test_user", password_hash="hashed_pw")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    response = UserResponse.model_validate(user)

    assert response.user_id == user.user_id
    assert response.username == "schema_test_user"
    assert UserResponse.model_config.get("from_attributes") is True
    assert not hasattr(UserResponse, "Config")
