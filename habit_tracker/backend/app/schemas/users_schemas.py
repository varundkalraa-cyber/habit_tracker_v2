from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    user_id: int
    email: str | None = None
    display_name: str | None = None

    model_config = ConfigDict(from_attributes=True)
