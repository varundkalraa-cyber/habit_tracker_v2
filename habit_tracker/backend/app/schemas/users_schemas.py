from pydantic import BaseModel, ConfigDict


class UserRegister(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    user_id: int
    username: str

    model_config = ConfigDict(from_attributes=True)
