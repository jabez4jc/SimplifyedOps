from sqlalchemy import Column, String, Boolean, DateTime, Integer, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base
import uuid
import enum
from datetime import datetime


class JobStatusEnum(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILURE = "failure"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    celery_task_id = Column(String(255), unique=True, index=True)

    job_type = Column(String(100), nullable=False, index=True)
    status = Column(SAEnum(JobStatusEnum), default=JobStatusEnum.PENDING, nullable=False, index=True)

    resource_type = Column(String(100))
    resource_id = Column(String(255))

    payload = Column(JSONB, default=dict)
    result = Column(JSONB)
    error_message = Column(Text)

    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)

    idempotency_key = Column(String(255), unique=True, index=True)  # prevent double-execution

    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
