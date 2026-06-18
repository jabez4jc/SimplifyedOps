from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional
from datetime import datetime, timedelta
from app.core.database import get_db
from app.models.audit import AuditLog
from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
async def list_audit_logs(
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    days: int = Query(7, ge=1, le=90),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    since = datetime.utcnow() - timedelta(days=days)
    filters = [AuditLog.created_at >= since]

    if resource_type:
        filters.append(AuditLog.resource_type == resource_type)
    if resource_id:
        filters.append(AuditLog.resource_id == resource_id)
    if user_id:
        filters.append(AuditLog.user_id == user_id)
    if action:
        filters.append(AuditLog.action == action)

    q = select(AuditLog).where(and_(*filters))
    total = await db.scalar(select(func.count()).select_from(q.subquery()))
    result = await db.execute(
        q.offset((page - 1) * page_size).limit(page_size).order_by(AuditLog.created_at.desc())
    )
    logs = result.scalars().all()

    return {
        "total": total,
        "items": [
            {
                "id": str(l.id),
                "action": l.action.value,
                "user_email": l.user_email,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "resource_name": l.resource_name,
                "success": l.success,
                "error_message": l.error_message,
                "ip_address": str(l.ip_address) if l.ip_address else None,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }
