from sqlalchemy import Column, String, Boolean, DateTime, Integer, Text, ForeignKey, Time, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from app.core.database import Base
import uuid
import enum
from datetime import datetime


class ScheduleActionEnum(str, enum.Enum):
    START = "start"
    STOP = "stop"
    RESTART = "restart"


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, default=True, nullable=False)

    # Timing
    action = Column(SAEnum(ScheduleActionEnum), nullable=False)
    cron_expression = Column(String(100))   # fallback / advanced
    time_of_day = Column(Time, nullable=False)
    timezone = Column(String(100), default="UTC", nullable=False)

    # Days
    run_on_weekdays = Column(Boolean, default=True)
    run_on_weekends = Column(Boolean, default=False)
    run_on_holidays = Column(Boolean, default=False)
    holiday_country = Column(String(10), default="US")

    # Auto-expiry
    expires_at = Column(DateTime(timezone=True))

    # Created by
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    last_run_at = Column(DateTime(timezone=True))
    next_run_at = Column(DateTime(timezone=True))

    servers = relationship("ScheduleServer", back_populates="schedule", cascade="all, delete-orphan")
    overrides = relationship("ScheduleOverride", back_populates="schedule", cascade="all, delete-orphan")


class ScheduleServer(Base):
    __tablename__ = "schedule_servers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id = Column(UUID(as_uuid=True), ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    schedule = relationship("Schedule", back_populates="servers")
    server = relationship("Server", back_populates="schedule_assignments")


class ScheduleOverride(Base):
    __tablename__ = "schedule_overrides"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id = Column(UUID(as_uuid=True), ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False)
    override_date = Column(DateTime(timezone=True), nullable=False)
    skip = Column(Boolean, default=False)       # skip this run
    override_action = Column(SAEnum(ScheduleActionEnum))  # override action
    reason = Column(Text)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    expires_at = Column(DateTime(timezone=True))  # temporary override expiry

    schedule = relationship("Schedule", back_populates="overrides")
