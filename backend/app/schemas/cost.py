from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime


class CostSummary(BaseModel):
    total_current_month: float
    total_forecast_month: float
    total_daily_avg: float
    idle_cost: float
    automation_savings: float
    potential_savings: float
    by_provider: Dict[str, float]
    by_environment: Dict[str, float]
    currency: str = "USD"


class BudgetAlertCreate(BaseModel):
    name: str
    provider: Optional[str] = None
    credential_id: Optional[str] = None
    monthly_budget: float
    alert_threshold_pct: float = 80.0


class BudgetAlertResponse(BaseModel):
    id: str
    name: str
    provider: Optional[str]
    monthly_budget: float
    alert_threshold_pct: float
    is_active: bool
    last_triggered_at: Optional[datetime]
    last_amount: Optional[float]
    last_severity: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class RightsizingResponse(BaseModel):
    id: str
    server_id: str
    server_name: Optional[str]
    current_instance_type: Optional[str]
    recommended_instance_type: Optional[str]
    current_monthly_cost: Optional[float]
    recommended_monthly_cost: Optional[float]
    estimated_monthly_savings: Optional[float]
    avg_cpu_utilization: Optional[float]
    avg_ram_utilization: Optional[float]
    reason: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class CostTrend(BaseModel):
    date: str
    amount: float
    provider: Optional[str]
