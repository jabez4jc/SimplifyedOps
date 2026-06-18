import asyncio
import json
from app.workers.celery_app import celery_app
from app.core.logging import logger


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.sync_servers.sync_all_providers")
def sync_all_providers():
    return run_async(_sync_all_providers())


async def _sync_all_providers():
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.cloud_credential import CloudCredential
    from app.providers.registry import ProviderRegistry
    from app.core.security import decrypt_credential

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(CloudCredential).where(CloudCredential.is_active == True))
        credentials = result.scalars().all()

    tasks = [_sync_provider(cred) for cred in credentials]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    synced = sum(1 for r in results if not isinstance(r, Exception))
    errors = [str(r) for r in results if isinstance(r, Exception)]

    logger.info("Sync complete", synced=synced, errors=len(errors))
    return {"synced": synced, "errors": errors}


async def _sync_provider(cred):
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.cloud_credential import CloudCredential
    from app.models.server import Server, ServerStatusEnum, ServerTag
    from app.models.cloud_credential import ProviderEnum
    from app.providers.registry import ProviderRegistry
    from app.core.security import decrypt_credential
    from datetime import datetime

    try:
        raw_creds = json.loads(decrypt_credential(cred.encrypted_credentials))
        provider = ProviderRegistry.get_provider(cred.provider.value, raw_creds)
        server_infos = await provider.list_servers()

        async with AsyncSessionLocal() as db:
            for info in server_infos:
                # Upsert server
                result = await db.execute(
                    select(Server).where(
                        (Server.provider_instance_id == info.provider_instance_id) &
                        (Server.credential_id == cred.id)
                    )
                )
                server = result.scalar_one_or_none()

                if not server:
                    server = Server(
                        provider=cred.provider,
                        provider_instance_id=info.provider_instance_id,
                        credential_id=cred.id,
                    )
                    db.add(server)

                server.name = info.name
                server.region = info.region
                server.availability_zone = info.availability_zone
                server.status = ServerStatusEnum(info.status) if info.status in ServerStatusEnum._value2member_map_ else ServerStatusEnum.UNKNOWN
                server.instance_type = info.instance_type
                server.vcpus = info.vcpus
                server.ram_gb = info.ram_gb
                server.disk_gb = info.disk_gb
                server.public_ip = info.public_ip
                server.private_ip = info.private_ip
                server.public_dns = info.public_dns
                server.private_dns = info.private_dns
                server.os_type = info.os_type
                server.image_id = info.image_id
                server.hourly_cost = info.hourly_cost
                server.monthly_cost_estimate = info.hourly_cost * 730
                server.is_spot = info.is_spot
                server.provider_metadata = info.provider_metadata
                server.last_synced_at = datetime.utcnow()

                await db.flush()

                # Sync tags
                await db.execute(ServerTag.__table__.delete().where(ServerTag.server_id == server.id))
                for key, value in info.tags.items():
                    db.add(ServerTag(server_id=server.id, key=key, value=value))

                # Auto-set environment from tags
                env_tag = info.tags.get("Environment") or info.tags.get("environment") or info.tags.get("env")
                if env_tag and not server.environment:
                    from app.models.server import EnvironmentEnum
                    env_map = {e.value: e for e in EnvironmentEnum}
                    if env_tag.lower() in env_map:
                        server.environment = env_map[env_tag.lower()]

                # Auto-set owner from tags
                owner_tag = info.tags.get("Owner") or info.tags.get("owner")
                if owner_tag and not server.owner:
                    server.owner = owner_tag

            # Update credential sync time
            cred_result = await db.execute(
                select(CloudCredential).where(CloudCredential.id == cred.id)
            )
            db_cred = cred_result.scalar_one_or_none()
            if db_cred:
                db_cred.last_sync = datetime.utcnow()
                db_cred.sync_error = None

            await db.commit()

        logger.info("Provider synced", provider=cred.provider.value, servers=len(server_infos))

    except Exception as e:
        logger.error("Provider sync failed", provider=cred.provider.value, error=str(e))
        async with AsyncSessionLocal() as db:
            from sqlalchemy import select
            from app.models.cloud_credential import CloudCredential
            cred_result = await db.execute(select(CloudCredential).where(CloudCredential.id == cred.id))
            db_cred = cred_result.scalar_one_or_none()
            if db_cred:
                db_cred.sync_error = str(e)
            await db.commit()
        raise
