from sqlalchemy import Column, String, Boolean, DateTime, Float, Integer, Text, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base
from app.models.cloud_credential import ProviderEnum
import uuid
import enum
from datetime import datetime


class AlertSeverityEnum(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class CostRecord(Base):
    __tablename__ = "cost_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    provider = Column(SAEnum(ProviderEnum), nullable=False, index=True)
    credential_id = Column(UUID(as_uuid=True), ForeignKey("cloud_credentials.id"))

    period_start = Column(DateTime(timezone=True), nullable=False, index=True)
    period_end = Column(DateTime(timezone=True), nullable=False)

    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="USD")
    service = Column(String(255))
    usage_type = Column(String(255))

    is_estimated = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    server = relationship("Server", back_populates="cost_records")


class BudgetAlert(Base):
    __tablename__ = "budget_alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    provider = Column(SAEnum(ProviderEnum))  # null = all providers
    credential_id = Column(UUID(as_uuid=True), ForeignKey("cloud_credentials.id"))

    monthly_budget = Column(Float, nullable=False)
    alert_threshold_pct = Column(Float, default=80.0)
    is_active = Column(Boolean, default=True)

    last_triggered_at = Column(DateTime(timezone=True))
    last_amount = Column(Float)
    last_severity = Column(SAEnum(AlertSeverityEnum))

    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class CostAnomaly(Base):
    __tablename__ = "cost_anomalies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    provider = Column(SAEnum(ProviderEnum))
    credential_id = Column(UUID(as_uuid=True), ForeignKey("cloud_credentials.id"))

    detected_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)

    expected_cost = Column(Float, nullable=False)
    actual_cost = Column(Float, nullable=False)
    anomaly_score = Column(Float)   # z-score or percent deviation

    description = Column(Text)
    is_acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    acknowledged_at = Column(DateTime(timezone=True))


class RightsizingRecommendation(Base):
    __tablename__ = "rightsizing_recommendations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)

    current_instance_type = Column(String(100))
    recommended_instance_type = Column(String(100))

    current_monthly_cost = Column(Float)
    recommended_monthly_cost = Column(Float)
    estimated_monthly_savings = Column(Float)

    avg_cpu_utilization = Column(Float)
    avg_ram_utilization = Column(Float)
    analysis_period_days = Column(Integer, default=14)

    reason = Column(Text)
    is_applied = Column(Boolean, default=False)
    applied_at = Column(DateTime(timezone=True))
    applied_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    expires_at = Column(DateTime(timezone=True))
