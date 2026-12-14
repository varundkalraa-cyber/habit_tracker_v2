from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DomainCreate(BaseModel):
    domain_name: str
    description: str | None = Field(default=None, max_length=255)
    is_primary: bool = False
    minimum: int = Field(..., ge=1)

    @field_validator("domain_name")
    @classmethod
    def validate_domain_name(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Domain name must not be blank.")
        if len(trimmed) > 100:
            raise ValueError("Domain name must be at most 100 characters.")
        return trimmed


class DomainUpdate(BaseModel):
    domain_name: str | None = None
    description: str | None = Field(default=None, max_length=255)
    is_primary: bool | None = None
    minimum: int | None = Field(default=None, ge=1)

    @field_validator("domain_name")
    @classmethod
    def validate_domain_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Domain name must not be blank.")
        if len(trimmed) > 100:
            raise ValueError("Domain name must be at most 100 characters.")
        return trimmed


class DomainResponse(BaseModel):
    domain_id: int
    domain_name: str
    description: str | None
    is_primary: bool
    minimum: int
    is_active: bool
    created_at: datetime
    user_id: int

    model_config = ConfigDict(from_attributes=True)
