from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, time


class ScheduleCreate(BaseModel):
    name: str
    description: Optional[str] = None
    action: str  # start, stop, restart
    time_of_day: str   # "HH:MM"
    timezone: str = "UTC"
    run_on_weekdays: bool = True
    run_on_weekends: bool = False
    run_on_holidays: bool = False
    holiday_country: str = "US"
    expires_at: Optional[datetime] = None
    server_ids: List[str] = []


class ScheduleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    time_of_day: Optional[str] = None
    timezone: Optional[str] = None
    run_on_weekdays: Optional[bool] = None
    run_on_weekends: Optional[bool] = None
    run_on_holidays: Optional[bool] = None
    expires_at: Optional[datetime] = None
    server_ids: Optional[List[str]] = None


class ScheduleResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    action: str
    time_of_day: str
    timezone: str
    is_active: bool
    run_on_weekdays: bool
    run_on_weekends: bool
    run_on_holidays: bool
    expires_at: Optional[datetime]
    server_count: int = 0
    next_run_at: Optional[datetime]
    last_run_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class OverrideCreate(BaseModel):
    override_date: datetime
    skip: bool = False
    override_action: Optional[str] = None
    reason: Optional[str] = None
    expires_at: Optional[datetime] = None
