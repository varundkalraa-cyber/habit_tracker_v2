from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DomainStatus = Literal["WIN", "LOSS", "MVD"]


class DayNotesUpsert(BaseModel):
    notes: str | None = None


class DayResponse(BaseModel):
    user_id: int
    date: date
    notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DailyLogUpsert(BaseModel):
    completed: bool
    feedback: str | None = Field(default=None, max_length=200)


class DailyLogResponse(BaseModel):
    task_id: int
    user_id: int
    date: date
    completed: bool
    feedback: str | None

    model_config = ConfigDict(from_attributes=True)


class InlineTaskLog(BaseModel):
    task_id: int
    completed: bool
    feedback: str | None = Field(default=None, max_length=200)


class DomainGradeRequest(BaseModel):
    mvd_status: bool = False
    mvd_reason: str | None = Field(default=None, max_length=255)
    tasks: list[InlineTaskLog] | None = None


class DomainResultResponse(BaseModel):
    domain_id: int
    user_id: int
    date: date
    status: DomainStatus
    mvd_reason: str | None

    model_config = ConfigDict(from_attributes=True)
