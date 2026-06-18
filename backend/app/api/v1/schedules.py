from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Optional
from app.core.database import get_db
from app.models.schedule import Schedule, ScheduleServer, ScheduleOverride, ScheduleActionEnum
from app.models.server import Server
from app.schemas.schedule import ScheduleCreate, ScheduleUpdate, ScheduleResponse, OverrideCreate
from app.api.deps import get_current_user
from app.models.user import User
from datetime import datetime, time
import uuid

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.get("")
async def list_schedules(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Schedule).options(selectinload(Schedule.servers))
    total = await db.scalar(select(func.count()).select_from(q.subquery()))
    result = await db.execute(q.offset((page - 1) * page_size).limit(page_size).order_by(Schedule.name))
    schedules = result.scalars().all()
    return {
        "total": total,
        "items": [_schedule_to_dict(s) for s in schedules],
    }


def _schedule_to_dict(s: Schedule) -> dict:
    return {
        "id": str(s.id),
        "name": s.name,
        "description": s.description,
        "action": s.action.value if s.action else None,
        "time_of_day": s.time_of_day.strftime("%H:%M") if s.time_of_day else None,
        "timezone": s.timezone,
        "is_active": s.is_active,
        "run_on_weekdays": s.run_on_weekdays,
        "run_on_weekends": s.run_on_weekends,
        "run_on_holidays": s.run_on_holidays,
        "expires_at": s.expires_at.isoformat() if s.expires_at else None,
        "server_count": len(s.servers or []),
        "next_run_at": s.next_run_at.isoformat() if s.next_run_at else None,
        "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


@router.post("", status_code=201)
async def create_schedule(
    body: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    h, m = map(int, body.time_of_day.split(":"))
    schedule = Schedule(
        name=body.name,
        description=body.description,
        action=ScheduleActionEnum(body.action),
        time_of_day=time(h, m),
        timezone=body.timezone,
        run_on_weekdays=body.run_on_weekdays,
        run_on_weekends=body.run_on_weekends,
        run_on_holidays=body.run_on_holidays,
        expires_at=body.expires_at,
        created_by=current_user.id,
    )
    db.add(schedule)
    await db.flush()

    for sid in body.server_ids:
        server = await db.get(Server, sid)
        if server:
            db.add(ScheduleServer(schedule_id=schedule.id, server_id=server.id))

    return _schedule_to_dict(schedule)


@router.get("/{schedule_id}")
async def get_schedule(
    schedule_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.servers), selectinload(Schedule.overrides))
        .where(Schedule.id == schedule_id)
    )
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return _schedule_to_dict(s)


@router.patch("/{schedule_id}")
async def update_schedule(
    schedule_id: str,
    body: ScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Schedule not found")

    for field, value in body.model_dump(exclude_none=True).items():
        if field == "server_ids":
            continue
        if field == "time_of_day":
            h, m = map(int, value.split(":"))
            s.time_of_day = time(h, m)
        elif field == "action":
            s.action = ScheduleActionEnum(value)
        else:
            setattr(s, field, value)

    if body.server_ids is not None:
        await db.execute(
            ScheduleServer.__table__.delete().where(ScheduleServer.schedule_id == s.id)
        )
        for sid in body.server_ids:
            server = await db.get(Server, sid)
            if server:
                db.add(ScheduleServer(schedule_id=s.id, server_id=server.id))

    return {"message": "Updated"}


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(
    schedule_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Schedule).where(Schedule.id == schedule_id))
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Schedule not found")
    await db.delete(s)


@router.post("/{schedule_id}/overrides", status_code=201)
async def create_override(
    schedule_id: str,
    body: OverrideCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    override = ScheduleOverride(
        schedule_id=schedule_id,
        override_date=body.override_date,
        skip=body.skip,
        override_action=ScheduleActionEnum(body.override_action) if body.override_action else None,
        reason=body.reason,
        expires_at=body.expires_at,
        created_by=current_user.id,
    )
    db.add(override)
    await db.flush()
    return {"id": str(override.id), "message": "Override created"}
