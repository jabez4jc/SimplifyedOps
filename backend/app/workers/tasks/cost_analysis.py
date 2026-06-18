import asyncio
from app.workers.celery_app import celery_app
from app.core.logging import logger


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.cost_analysis.analyze_costs")
def analyze_costs():
    return run_async(_analyze_costs())


async def _analyze_costs():
    """Generate rightsizing recommendations based on CPU utilization."""
    from sqlalchemy import select, func
    from app.core.database import AsyncSessionLocal
    from app.models.server import Server, ServerMetric, ServerStatusEnum
    from app.models.cost import RightsizingRecommendation
    from datetime import datetime, timedelta

    async with AsyncSessionLocal() as db:
        # Get running servers with metrics in last 14 days
        since = datetime.utcnow() - timedelta(days=14)

        result = await db.execute(
            select(Server).where(Server.status == ServerStatusEnum.RUNNING)
        )
        servers = result.scalars().all()

        for server in servers:
            metrics_result = await db.execute(
                select(
                    func.avg(ServerMetric.cpu_percent).label("avg_cpu"),
                    func.avg(ServerMetric.ram_percent).label("avg_ram"),
                ).where(
                    (ServerMetric.server_id == server.id) &
                    (ServerMetric.timestamp >= since)
                )
            )
            row = metrics_result.one_or_none()
            if not row or row.avg_cpu is None:
                continue

            avg_cpu = row.avg_cpu or 0
            avg_ram = row.avg_ram or 0

            # Simple rightsizing heuristic
            if avg_cpu < 10 and avg_ram < 20 and server.vcpus and server.vcpus > 1:
                # Check if recommendation already exists
                existing = await db.execute(
                    select(RightsizingRecommendation).where(
                        (RightsizingRecommendation.server_id == server.id) &
                        (RightsizingRecommendation.is_applied == False)
                    )
                )
                if not existing.scalar_one_or_none():
                    rec = RightsizingRecommendation(
                        server_id=server.id,
                        current_instance_type=server.instance_type,
                        recommended_instance_type=_downsize_recommendation(server.instance_type),
                        current_monthly_cost=server.monthly_cost_estimate,
                        recommended_monthly_cost=server.monthly_cost_estimate * 0.5,
                        estimated_monthly_savings=server.monthly_cost_estimate * 0.5,
                        avg_cpu_utilization=avg_cpu,
                        avg_ram_utilization=avg_ram,
                        analysis_period_days=14,
                        reason=f"Average CPU {avg_cpu:.1f}% and RAM {avg_ram:.1f}% over 14 days - significantly under-utilized",
                    )
                    db.add(rec)

        await db.commit()

    logger.info("Cost analysis complete")


def _downsize_recommendation(instance_type: str) -> str:
    """Simple downsize mapping."""
    downsizing_map = {
        "t3.large": "t3.small", "t3.xlarge": "t3.medium",
        "t3.2xlarge": "t3.large", "m5.xlarge": "m5.large",
        "m5.2xlarge": "m5.xlarge", "c5.xlarge": "c5.large",
        "g6-standard-4": "g6-standard-2", "g6-standard-8": "g6-standard-4",
        "Standard_D4s_v3": "Standard_D2s_v3", "Standard_D8s_v3": "Standard_D4s_v3",
    }
    return downsizing_map.get(instance_type, instance_type + "-smaller")
