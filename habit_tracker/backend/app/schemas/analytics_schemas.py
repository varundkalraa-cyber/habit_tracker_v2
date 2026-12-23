from datetime import date

from pydantic import BaseModel

from app.schemas.tracking_schemas import DomainResultResponse, DomainStatus


class DomainAnalyticsResponse(BaseModel):
    domain_id: int
    current_streak: int
    misses: int
    misses_in_week: int
    mvd_in_week: int
    weekly_misses: int
    weekly_mvd: int
    window_reset: bool
    consecutive_mvd_warning: bool
    remaining_mvd_this_week: int
    graded_today: bool
    evaluation_cutoff: date


class DayTaskView(BaseModel):
    task_id: int
    description: str
    is_mvd: bool
    is_active: bool
    is_recurring: bool = True
    completed: bool | None
    feedback: str | None


class DayDomainView(BaseModel):
    domain_id: int
    domain_name: str
    description: str | None
    is_primary: bool
    minimum: int
    is_active: bool
    result: DomainResultResponse | None
    tasks: list[DayTaskView]


class DayDetailResponse(BaseModel):
    date: date
    notes: str | None
    domains: list[DayDomainView]


class DashboardDomainItem(BaseModel):
    domain_id: int
    domain_name: str
    description: str | None
    is_primary: bool
    minimum: int
    graded_today: bool
    today_status: DomainStatus | None
    today_mvd_reason: str | None
    analytics: DomainAnalyticsResponse


class DashboardResponse(BaseModel):
    as_of: date
    primary_domains: list[DashboardDomainItem]
    secondary_domains: list[DashboardDomainItem]
