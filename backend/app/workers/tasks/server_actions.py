import asyncio
import json
from celery import shared_task
from tenacity import retry, stop_after_attempt, wait_exponential
from app.workers.celery_app import celery_app
from app.core.logging import logger


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3, name="app.workers.tasks.server_actions.execute_server_action")
def execute_server_action(self, job_id: str):
    return run_async(_execute_server_action(self, job_id))


async def _execute_server_action(task, job_id: str):
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.core.database import AsyncSessionLocal
    from app.models.job import BackgroundJob, JobStatusEnum
    from app.models.server import Server, ServerStatusEnum
    from app.models.cloud_credential import CloudCredential
    from app.providers.registry import ProviderRegistry
    from app.core.security import decrypt_credential
    from datetime import datetime

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select

        result = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            logger.error("Job not found", job_id=job_id)
            return

        if job.status == JobStatusEnum.SUCCESS:
            logger.info("Job already completed (idempotent skip)", job_id=job_id)
            return

        job.status = JobStatusEnum.RUNNING
        job.started_at = datetime.utcnow()
        await db.commit()

        try:
            payload = job.payload
            server_id = payload["server_id"]
            action = payload["action"]

            srv_result = await db.execute(select(Server).where(Server.id == server_id))
            server = srv_result.scalar_one_or_none()
            if not server:
                raise ValueError(f"Server {server_id} not found")

            cred_result = await db.execute(
                select(CloudCredential).where(CloudCredential.id == server.credential_id)
            )
            cred = cred_result.scalar_one_or_none()
            if not cred:
                raise ValueError("Credential not found")

            credentials = json.loads(decrypt_credential(cred.encrypted_credentials))
            provider = ProviderRegistry.get_provider(cred.provider.value, credentials)

            # Safe shutdown check
            if action == "stop" and server.safe_shutdown_policy.value != "none":
                await _apply_safe_shutdown_policy(server, provider)

            success = False
            if action == "start":
                success = await provider.start_server(server.provider_instance_id, server.region)
                if success:
                    server.status = ServerStatusEnum.STARTING
            elif action == "stop":
                success = await provider.stop_server(server.provider_instance_id, server.region)
                if success:
                    server.status = ServerStatusEnum.STOPPING
            elif action == "restart":
                success = await provider.restart_server(server.provider_instance_id, server.region)
                if success:
                    server.status = ServerStatusEnum.REBOOTING

            if not success:
                raise RuntimeError(f"Provider action {action} returned failure")

            # Post-start health check
            if action == "start" and server.health_check_type and server.health_check_type != "none":
                await _post_start_health_check(server)

            job.status = JobStatusEnum.SUCCESS
            job.completed_at = datetime.utcnow()
            job.result = {"action": action, "server_id": server_id, "success": True}
            server.last_status_change = datetime.utcnow()
            await db.commit()

            logger.info("Server action completed", job_id=job_id, action=action, server=server_id)

        except Exception as e:
            job.status = JobStatusEnum.FAILURE
            job.error_message = str(e)
            job.retry_count += 1
            job.completed_at = datetime.utcnow()
            await db.commit()

            logger.error("Server action failed", job_id=job_id, error=str(e))

            if job.retry_count < job.max_retries:
                raise task.retry(exc=e, countdown=2 ** job.retry_count * 10)
            raise


async def _apply_safe_shutdown_policy(server, provider):
    """Apply safe shutdown policies before stopping."""
    import asyncio
    if server.safe_shutdown_policy.value == "drain":
        logger.info("Draining server before shutdown", server=str(server.id))
        await asyncio.sleep(min(server.shutdown_drain_timeout_seconds or 30, 30))
    elif server.safe_shutdown_policy.value == "block":
        raise RuntimeError(f"Server {server.name} is protected from shutdown (policy=block)")


async def _post_start_health_check(server, max_wait_seconds: int = 120):
    """Wait for server to pass health check after start."""
    import asyncio
    import httpx
    from datetime import datetime

    logger.info("Running post-start health check", server=str(server.id))

    if server.health_check_type == "http":
        url = server.health_check_url or f"http://{server.public_ip or server.private_ip}:{server.health_check_port or 80}{server.health_check_path or '/health'}"
        for _ in range(max_wait_seconds // 10):
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    resp = await client.get(url)
                    if resp.status_code < 400:
                        logger.info("Health check passed", server=str(server.id))
                        return
            except Exception:
                pass
            await asyncio.sleep(10)
    elif server.health_check_type == "tcp":
        import socket
        host = server.public_ip or server.private_ip
        port = server.health_check_port or 22
        for _ in range(max_wait_seconds // 10):
            try:
                sock = socket.create_connection((host, port), timeout=5)
                sock.close()
                logger.info("TCP health check passed", server=str(server.id))
                return
            except Exception:
                pass
            await asyncio.sleep(10)
