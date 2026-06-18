from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload
from typing import List, Optional
from app.core.database import get_db
from app.models.server import Server, ServerTag, ServerStatusEnum
from app.models.audit import AuditLog, AuditActionEnum
from app.models.job import BackgroundJob, JobStatusEnum
from app.models.cloud_credential import CloudCredential
from app.schemas.server import ServerResponse, ServerUpdate, ServerAction, BulkAction
from app.api.deps import get_current_user
from app.models.user import User
from app.workers.tasks.server_actions import execute_server_action
from app.core.security import decrypt_credential
from datetime import datetime
import uuid
import json

router = APIRouter(prefix="/servers", tags=["servers"])


def _server_to_response(server: Server) -> dict:
    tags = [{"key": t.key, "value": t.value} for t in (server.tags or [])]
    return {
        "id": str(server.id),
        "provider": server.provider.value if server.provider else None,
        "provider_instance_id": server.provider_instance_id,
        "region": server.region,
        "availability_zone": server.availability_zone,
        "name": server.name,
        "display_name": server.display_name,
        "environment": server.environment.value if server.environment else None,
        "owner": server.owner,
        "team": server.team,
        "status": server.status.value if server.status else "unknown",
        "public_ip": server.public_ip,
        "private_ip": server.private_ip,
        "instance_type": server.instance_type,
        "vcpus": server.vcpus,
        "ram_gb": server.ram_gb,
        "disk_gb": server.disk_gb,
        "hourly_cost": server.hourly_cost or 0.0,
        "monthly_cost_estimate": server.monthly_cost_estimate or 0.0,
        "is_healthy": server.is_healthy,
        "is_protected": server.is_protected or False,
        "is_idle": server.is_idle or False,
        "idle_shutdown_enabled": server.idle_shutdown_enabled or False,
        "tags": tags,
        "schedule_count": len(server.schedule_assignments or []),
        "last_synced_at": server.last_synced_at.isoformat() if server.last_synced_at else None,
        "updated_at": server.updated_at.isoformat() if server.updated_at else None,
    }


@router.get("")
async def list_servers(
    provider: Optional[str] = None,
    region: Optional[str] = None,
    status: Optional[str] = None,
    environment: Optional[str] = None,
    owner: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Server).options(
        selectinload(Server.tags),
        selectinload(Server.schedule_assignments),
    )

    filters = []
    if provider:
        filters.append(Server.provider == provider)
    if region:
        filters.append(Server.region == region)
    if status:
        filters.append(Server.status == status)
    if environment:
        filters.append(Server.environment == environment)
    if owner:
        filters.append(Server.owner == owner)
    if search:
        like = f"%{search}%"
        filters.append(or_(
            Server.name.ilike(like),
            Server.display_name.ilike(like),
            Server.public_ip.ilike(like),
            Server.private_ip.ilike(like),
            Server.provider_instance_id.ilike(like),
        ))

    if filters:
        query = query.where(and_(*filters))

    count_q = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_q)

    query = query.offset((page - 1) * page_size).limit(page_size).order_by(Server.name)
    result = await db.execute(query)
    servers = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_server_to_response(s) for s in servers],
    }


@router.get("/{server_id}")
async def get_server(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Server)
        .options(selectinload(Server.tags), selectinload(Server.schedule_assignments))
        .where(Server.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    return _server_to_response(server)


@router.patch("/{server_id}")
async def update_server(
    server_id: str,
    body: ServerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Server).where(Server.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(server, field, value)

    return {"message": "Updated", "id": server_id}


@router.post("/{server_id}/action")
async def server_action(
    server_id: str,
    body: ServerAction,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Server).options(selectinload(Server.tags)).where(Server.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    if body.action not in ("start", "stop", "restart"):
        raise HTTPException(status_code=400, detail="Invalid action")

    if server.is_protected and body.action == "stop":
        raise HTTPException(status_code=403, detail="Server is protected from stop actions")

    # Create idempotency key
    idempotency_key = f"{server_id}:{body.action}:{datetime.utcnow().strftime('%Y%m%d%H%M')}"

    # Check for duplicate in-flight job
    existing = await db.execute(
        select(BackgroundJob).where(
            and_(
                BackgroundJob.idempotency_key == idempotency_key,
                BackgroundJob.status.in_([JobStatusEnum.PENDING, JobStatusEnum.RUNNING]),
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Action already in progress")

    job = BackgroundJob(
        job_type=f"server.{body.action}",
        resource_type="server",
        resource_id=server_id,
        idempotency_key=idempotency_key,
        payload={"server_id": server_id, "action": body.action, "reason": body.reason},
    )
    db.add(job)
    await db.flush()

    # Audit log
    log = AuditLog(
        action=getattr(AuditActionEnum, f"SERVER_{body.action.upper()}"),
        user_id=current_user.id,
        user_email=current_user.email,
        resource_type="server",
        resource_id=server_id,
        resource_name=server.name,
        metadata={"reason": body.reason, "job_id": str(job.id)},
    )
    db.add(log)

    # Dispatch to Celery
    task = execute_server_action.delay(str(job.id))
    job.celery_task_id = task.id

    return {"job_id": str(job.id), "task_id": task.id, "status": "queued"}


@router.post("/bulk-action")
async def bulk_action(
    body: BulkAction,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if body.action not in ("start", "stop", "restart"):
        raise HTTPException(status_code=400, detail="Invalid action")
    if len(body.server_ids) > 50:
        raise HTTPException(status_code=400, detail="Max 50 servers per bulk action")

    jobs = []
    for sid in body.server_ids:
        result = await db.execute(select(Server).where(Server.id == sid))
        server = result.scalar_one_or_none()
        if not server:
            continue
        if server.is_protected and body.action == "stop":
            continue

        idempotency_key = f"{sid}:{body.action}:{datetime.utcnow().strftime('%Y%m%d%H%M')}"
        job = BackgroundJob(
            job_type=f"server.{body.action}",
            resource_type="server",
            resource_id=sid,
            idempotency_key=idempotency_key,
            payload={"server_id": sid, "action": body.action, "reason": body.reason},
        )
        db.add(job)
        jobs.append(job)

    await db.flush()

    log = AuditLog(
        action=AuditActionEnum.SERVER_BULK_ACTION,
        user_id=current_user.id,
        user_email=current_user.email,
        resource_type="server",
        metadata={"server_ids": body.server_ids, "action": body.action, "reason": body.reason},
    )
    db.add(log)

    for job in jobs:
        task = execute_server_action.delay(str(job.id))
        job.celery_task_id = task.id

    return {"queued": len(jobs), "job_ids": [str(j.id) for j in jobs]}


@router.get("/{server_id}/metrics")
async def get_server_metrics(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.server import ServerMetric
    result = await db.execute(
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .order_by(ServerMetric.timestamp.desc())
        .limit(60)
    )
    metrics = result.scalars().all()
    return [
        {
            "timestamp": m.timestamp.isoformat(),
            "cpu_percent": m.cpu_percent,
            "ram_percent": m.ram_percent,
            "network_in_mbps": m.network_in_mbps,
            "network_out_mbps": m.network_out_mbps,
        }
        for m in reversed(metrics)
    ]
