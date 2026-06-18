from sqlalchemy import Column, String, DateTime, Text, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB, INET
from app.core.database import Base
import uuid
import enum
from datetime import datetime


class AuditActionEnum(str, enum.Enum):
    SERVER_START = "server.start"
    SERVER_STOP = "server.stop"
    SERVER_RESTART = "server.restart"
    SERVER_BULK_ACTION = "server.bulk_action"
    SCHEDULE_CREATE = "schedule.create"
    SCHEDULE_UPDATE = "schedule.update"
    SCHEDULE_DELETE = "schedule.delete"
    SCHEDULE_EXECUTE = "schedule.execute"
    CREDENTIAL_CREATE = "credential.create"
    CREDENTIAL_UPDATE = "credential.update"
    CREDENTIAL_DELETE = "credential.delete"
    USER_CREATE = "user.create"
    USER_UPDATE = "user.update"
    USER_DELETE = "user.delete"
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    BUDGET_ALERT_CREATE = "budget_alert.create"
    BUDGET_ALERT_TRIGGER = "budget_alert.trigger"
    IDLE_SHUTDOWN = "idle.shutdown"
    HEALTH_CHECK = "health.check"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action = Column(SAEnum(AuditActionEnum), nullable=False, index=True)

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    user_email = Column(String(255))        # denormalized for immutability

    resource_type = Column(String(100), index=True)
    resource_id = Column(String(255), index=True)
    resource_name = Column(String(255))

    before_state = Column(JSONB)
    after_state = Column(JSONB)
    metadata = Column(JSONB, default=dict)

    ip_address = Column(INET)
    user_agent = Column(Text)

    success = Column(String(10), default="true")
    error_message = Column(Text)

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")
