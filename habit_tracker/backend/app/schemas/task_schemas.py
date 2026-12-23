from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_validator


class TaskCreate(BaseModel):
    description: str
    is_mvd: bool = False
    is_recurring: bool = True
    active_from: date | None = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Task description must not be blank.")
        if len(trimmed) > 255:
            raise ValueError("Task description must be at most 255 characters.")
        return trimmed


class TaskUpdate(BaseModel):
    description: str | None = None
    is_mvd: bool | None = None
    is_active: bool | None = None
    is_recurring: bool | None = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Task description must not be blank.")
        if len(trimmed) > 255:
            raise ValueError("Task description must be at most 255 characters.")
        return trimmed


class TaskResponse(BaseModel):
    task_id: int
    description: str
    is_mvd: bool
    is_active: bool
    is_recurring: bool
    active_from: date | None
    created_at: datetime
    domain_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)
