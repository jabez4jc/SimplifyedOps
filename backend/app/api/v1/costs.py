from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional
from datetime import datetime, timedelta
from app.core.database import get_db
from app.models.cost import CostRecord, BudgetAlert, RightsizingRecommendation
from app.models.server import Server
from app.models.cloud_credential import CloudCredential
from app.schemas.cost import BudgetAlertCreate, CostSummary
from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/costs", tags=["costs"])


@router.get("/summary")
async def get_cost_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    now = datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Current month total
    total_q = await db.execute(
        select(func.sum(CostRecord.amount)).where(
            and_(CostRecord.period_start >= month_start, CostRecord.is_estimated == False)
        )
    )
    total_current = total_q.scalar() or 0.0

    # Daily average for forecast
    days_elapsed = max((now - month_start).days, 1)
    daily_avg = total_current / days_elapsed
    days_in_month = 30
    forecast = daily_avg * days_in_month

    # By provider
    by_prov_q = await db.execute(
        select(CostRecord.provider, func.sum(CostRecord.amount))
        .where(CostRecord.period_start >= month_start)
        .group_by(CostRecord.provider)
    )
    by_provider = {row[0].value if row[0] else "unknown": row[1] or 0.0 for row in by_prov_q}

    # Idle servers cost
    idle_servers_q = await db.execute(
        select(func.sum(Server.monthly_cost_estimate)).where(Server.is_idle == True)
    )
    idle_cost = (idle_servers_q.scalar() or 0.0)

    # Rightsizing potential savings
    savings_q = await db.execute(
        select(func.sum(RightsizingRecommendation.estimated_monthly_savings))
        .where(RightsizingRecommendation.is_applied == False)
    )
    potential_savings = savings_q.scalar() or 0.0

    return {
        "total_current_month": round(total_current, 2),
        "total_forecast_month": round(forecast, 2),
        "total_daily_avg": round(daily_avg, 2),
        "idle_cost": round(idle_cost / 30 * days_elapsed, 2),
        "automation_savings": 0.0,
        "potential_savings": round(potential_savings, 2),
        "by_provider": {k: round(v, 2) for k, v in by_provider.items()},
        "by_environment": {},
        "currency": "USD",
    }


@router.get("/trends")
async def get_cost_trends(
    days: int = Query(30, ge=7, le=90),
    provider: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    start = datetime.utcnow() - timedelta(days=days)
    q = select(
        func.date_trunc("day", CostRecord.period_start).label("date"),
        func.sum(CostRecord.amount).label("amount"),
        CostRecord.provider,
    ).where(CostRecord.period_start >= start)

    if provider:
        q = q.where(CostRecord.provider == provider)

    q = q.group_by("date", CostRecord.provider).order_by("date")
    result = await db.execute(q)

    return [
        {
            "date": row.date.strftime("%Y-%m-%d") if row.date else None,
            "amount": round(row.amount or 0, 2),
            "provider": row.provider.value if row.provider else None,
        }
        for row in result
    ]


@router.get("/budget-alerts")
async def list_budget_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(BudgetAlert).order_by(BudgetAlert.created_at.desc()))
    alerts = result.scalars().all()
    return [
        {
            "id": str(a.id),
            "name": a.name,
            "provider": a.provider.value if a.provider else None,
            "monthly_budget": a.monthly_budget,
            "alert_threshold_pct": a.alert_threshold_pct,
            "is_active": a.is_active,
            "last_triggered_at": a.last_triggered_at.isoformat() if a.last_triggered_at else None,
            "last_amount": a.last_amount,
            "last_severity": a.last_severity.value if a.last_severity else None,
        }
        for a in alerts
    ]


@router.post("/budget-alerts", status_code=201)
async def create_budget_alert(
    body: BudgetAlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.cloud_credential import ProviderEnum
    alert = BudgetAlert(
        name=body.name,
        provider=ProviderEnum(body.provider) if body.provider else None,
        monthly_budget=body.monthly_budget,
        alert_threshold_pct=body.alert_threshold_pct,
        created_by=current_user.id,
    )
    db.add(alert)
    await db.flush()
    return {"id": str(alert.id), "message": "Budget alert created"}


@router.get("/rightsizing")
async def list_rightsizing(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(RightsizingRecommendation, Server.name)
        .join(Server, RightsizingRecommendation.server_id == Server.id)
        .where(RightsizingRecommendation.is_applied == False)
        .order_by(RightsizingRecommendation.estimated_monthly_savings.desc())
    )
    rows = result.all()
    return [
        {
            "id": str(r.RightsizingRecommendation.id),
            "server_id": str(r.RightsizingRecommendation.server_id),
            "server_name": r.name,
            "current_instance_type": r.RightsizingRecommendation.current_instance_type,
            "recommended_instance_type": r.RightsizingRecommendation.recommended_instance_type,
            "current_monthly_cost": r.RightsizingRecommendation.current_monthly_cost,
            "recommended_monthly_cost": r.RightsizingRecommendation.recommended_monthly_cost,
            "estimated_monthly_savings": r.RightsizingRecommendation.estimated_monthly_savings,
            "avg_cpu_utilization": r.RightsizingRecommendation.avg_cpu_utilization,
            "reason": r.RightsizingRecommendation.reason,
        }
        for r in rows
    ]


@router.get("/anomalies")
async def list_anomalies(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.cost import CostAnomaly
    result = await db.execute(
        select(CostAnomaly)
        .where(CostAnomaly.is_acknowledged == False)
        .order_by(CostAnomaly.detected_at.desc())
        .limit(50)
    )
    anomalies = result.scalars().all()
    return [
        {
            "id": str(a.id),
            "server_id": str(a.server_id) if a.server_id else None,
            "provider": a.provider.value if a.provider else None,
            "detected_at": a.detected_at.isoformat(),
            "expected_cost": a.expected_cost,
            "actual_cost": a.actual_cost,
            "anomaly_score": a.anomaly_score,
            "description": a.description,
        }
        for a in anomalies
    ]
