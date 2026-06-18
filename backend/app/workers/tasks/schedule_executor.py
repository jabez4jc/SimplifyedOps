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


@celery_app.task(name="app.workers.tasks.schedule_executor.check_and_execute_schedules")
def check_and_execute_schedules():
    return run_async(_check_and_execute())


async def _check_and_execute():
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.schedule import Schedule, ScheduleServer, ScheduleOverride
    from app.models.server import Server
    from app.models.job import BackgroundJob
    from app.models.audit import AuditLog, AuditActionEnum
    from app.workers.tasks.server_actions import execute_server_action
    from datetime import datetime, timedelta
    import pytz

    now_utc = datetime.utcnow()

    async with AsyncSessionLocal() as db:
        from sqlalchemy.orm import selectinload
        result = await db.execute(
            select(Schedule)
            .options(selectinload(Schedule.servers), selectinload(Schedule.overrides))
            .where(Schedule.is_active == True)
        )
        schedules = result.scalars().all()

        executed = 0
        for schedule in schedules:
            try:
                if schedule.expires_at and now_utc > schedule.expires_at:
                    schedule.is_active = False
                    continue

                tz = pytz.timezone(schedule.timezone or "UTC")
                now_local = now_utc.replace(tzinfo=pytz.utc).astimezone(tz)

                # Check if it should run now (within 1-minute window)
                run_time = schedule.time_of_day
                if not (now_local.hour == run_time.hour and now_local.minute == run_time.minute):
                    continue

                # Day-of-week check
                weekday = now_local.weekday()  # 0=Mon, 6=Sun
                if weekday < 5 and not schedule.run_on_weekdays:
                    continue
                if weekday >= 5 and not schedule.run_on_weekends:
                    continue

                # Check overrides
                skip = False
                override_action = None
                for override in (schedule.overrides or []):
                    ov_date = override.override_date.date() if hasattr(override.override_date, 'date') else override.override_date
                    if ov_date == now_local.date():
                        if override.expires_at and now_utc > override.expires_at:
                            continue
                        if override.skip:
                            skip = True
                        if override.override_action:
                            override_action = override.override_action
                        break

                if skip:
                    continue

                action = (override_action or schedule.action).value

                for schedule_server in (schedule.servers or []):
                    idempotency_key = f"schedule:{schedule.id}:{schedule_server.server_id}:{now_local.strftime('%Y%m%d%H%M')}"

                    existing = await db.execute(
                        select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
                    )
                    if existing.scalar_one_or_none():
                        continue

                    job = BackgroundJob(
                        job_type=f"server.{action}",
                        resource_type="server",
                        resource_id=str(schedule_server.server_id),
                        idempotency_key=idempotency_key,
                        payload={
                            "server_id": str(schedule_server.server_id),
                            "action": action,
                            "reason": f"schedule:{schedule.name}",
                        },
                    )
                    db.add(job)
                    await db.flush()

                    task = execute_server_action.delay(str(job.id))
                    job.celery_task_id = task.id

                    log = AuditLog(
                        action=AuditActionEnum.SCHEDULE_EXECUTE,
                        resource_type="server",
                        resource_id=str(schedule_server.server_id),
                        metadata={"schedule_id": str(schedule.id), "schedule_name": schedule.name, "action": action},
                    )
                    db.add(log)
                    executed += 1

                schedule.last_run_at = now_utc

            except Exception as e:
                logger.error("Schedule execution failed", schedule=str(schedule.id), error=str(e))

        await db.commit()

    logger.info("Schedule check complete", executed=executed)
    return {"executed": executed}
