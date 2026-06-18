import asyncio
from app.workers.celery_app import celery_app
from app.core.logging import logger
from app.core.config import settings


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.idle_monitor.check_idle_servers")
def check_idle_servers():
    return run_async(_check_idle_servers())


async def _check_idle_servers():
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.server import Server, ServerStatusEnum, ServerMetric
    from app.models.cloud_credential import CloudCredential
    from app.providers.registry import ProviderRegistry
    from app.core.security import decrypt_credential
    from datetime import datetime, timedelta
    import json

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Server).where(
                (Server.idle_shutdown_enabled == True) &
                (Server.status == ServerStatusEnum.RUNNING) &
                (Server.is_protected == False)
            )
        )
        servers = result.scalars().all()

    for server in servers:
        try:
            await _check_server_idle(server)
        except Exception as e:
            logger.error("Idle check failed", server=str(server.id), error=str(e))


async def _check_server_idle(server):
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.server import Server, ServerMetric
    from app.models.cloud_credential import CloudCredential
    from app.providers.registry import ProviderRegistry
    from app.core.security import decrypt_credential
    from datetime import datetime, timedelta
    import json

    cpu_threshold = server.cpu_idle_threshold or settings.CPU_IDLE_THRESHOLD
    network_threshold = server.network_idle_threshold or settings.NETWORK_IDLE_THRESHOLD
    idle_duration = server.idle_duration_minutes or settings.IDLE_DURATION_MINUTES

    async with AsyncSessionLocal() as db:
        cred_result = await db.execute(
            select(CloudCredential).where(CloudCredential.id == server.credential_id)
        )
        cred = cred_result.scalar_one_or_none()
        if not cred:
            return

        raw_creds = json.loads(decrypt_credential(cred.encrypted_credentials))
        provider = ProviderRegistry.get_provider(cred.provider.value, raw_creds)

        metrics = await provider.get_metrics(server.provider_instance_id, server.region)

        cpu = metrics.get("cpu_percent", 100.0)
        net_in = metrics.get("network_in_mbps", 100.0)
        net_out = metrics.get("network_out_mbps", 100.0)

        is_idle = cpu < cpu_threshold and (net_in + net_out) < network_threshold

        srv_result = await db.execute(select(Server).where(Server.id == server.id))
        srv = srv_result.scalar_one_or_none()
        if not srv:
            return

        if is_idle:
            if not srv.is_idle:
                srv.is_idle = True
                logger.info("Server marked idle", server=str(server.id), cpu=cpu)

            # Check if idle long enough to shut down
            if srv.last_idle_check:
                idle_since = (datetime.utcnow() - srv.last_idle_check).total_seconds() / 60
                if idle_since >= idle_duration:
                    logger.info("Initiating idle shutdown", server=str(server.id))
                    from app.workers.tasks.server_actions import execute_server_action
                    from app.models.job import BackgroundJob
                    from app.models.audit import AuditLog, AuditActionEnum

                    idempotency_key = f"{server.id}:stop:idle:{datetime.utcnow().strftime('%Y%m%d%H')}"
                    existing = await db.execute(
                        select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
                    )
                    if not existing.scalar_one_or_none():
                        job = BackgroundJob(
                            job_type="server.stop",
                            resource_type="server",
                            resource_id=str(server.id),
                            idempotency_key=idempotency_key,
                            payload={"server_id": str(server.id), "action": "stop", "reason": "idle_shutdown"},
                        )
                        db.add(job)
                        await db.flush()
                        task = execute_server_action.delay(str(job.id))
                        job.celery_task_id = task.id

                        log = AuditLog(
                            action=AuditActionEnum.IDLE_SHUTDOWN,
                            resource_type="server",
                            resource_id=str(server.id),
                            resource_name=server.name,
                            metadata={"cpu": cpu, "net_in": net_in, "net_out": net_out},
                        )
                        db.add(log)
        else:
            if srv.is_idle:
                srv.is_idle = False
                logger.info("Server no longer idle", server=str(server.id))

        srv.last_idle_check = datetime.utcnow()
        await db.commit()
