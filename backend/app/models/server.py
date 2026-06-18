from sqlalchemy import Column, String, Boolean, DateTime, Float, Integer, Text, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.core.database import Base
from app.models.cloud_credential import ProviderEnum
import uuid
import enum
from datetime import datetime


class ServerStatusEnum(str, enum.Enum):
    RUNNING = "running"
    STOPPED = "stopped"
    PENDING = "pending"
    STOPPING = "stopping"
    STARTING = "starting"
    REBOOTING = "rebooting"
    TERMINATED = "terminated"
    UNKNOWN = "unknown"


class EnvironmentEnum(str, enum.Enum):
    PRODUCTION = "production"
    STAGING = "staging"
    DEVELOPMENT = "development"
    TESTING = "testing"
    OTHER = "other"


class SafeShutdownPolicyEnum(str, enum.Enum):
    NONE = "none"
    DRAIN = "drain"
    WAIT_FOR_JOBS = "wait_for_jobs"
    BLOCK = "block"


class Server(Base):
    __tablename__ = "servers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Provider identity
    provider = Column(SAEnum(ProviderEnum), nullable=False, index=True)
    provider_instance_id = Column(String(255), nullable=False)  # e.g., i-0abc123def
    credential_id = Column(UUID(as_uuid=True), ForeignKey("cloud_credentials.id"), nullable=False)

    # Location
    region = Column(String(100), nullable=False)
    availability_zone = Column(String(100))

    # Identity
    name = Column(String(255), nullable=False, index=True)
    display_name = Column(String(255))
    environment = Column(SAEnum(EnvironmentEnum), default=EnvironmentEnum.OTHER, index=True)
    owner = Column(String(255), index=True)
    team = Column(String(255))

    # Status
    status = Column(SAEnum(ServerStatusEnum), default=ServerStatusEnum.UNKNOWN, nullable=False, index=True)
    last_status_change = Column(DateTime(timezone=True))

    # Network
    public_ip = Column(String(45))
    private_ip = Column(String(45))
    public_dns = Column(String(512))
    private_dns = Column(String(512))

    # Hardware / instance type
    instance_type = Column(String(100))
    vcpus = Column(Integer)
    ram_gb = Column(Float)
    disk_gb = Column(Float)

    # Cost
    hourly_cost = Column(Float, default=0.0)
    monthly_cost_estimate = Column(Float, default=0.0)

    # Health
    health_check_url = Column(String(512))
    health_check_type = Column(String(50), default="none")  # none, http, tcp, agent
    health_check_port = Column(Integer)
    health_check_path = Column(String(255), default="/health")
    last_health_check = Column(DateTime(timezone=True))
    is_healthy = Column(Boolean)

    # Safe shutdown
    safe_shutdown_policy = Column(SAEnum(SafeShutdownPolicyEnum), default=SafeShutdownPolicyEnum.NONE)
    shutdown_drain_timeout_seconds = Column(Integer, default=300)
    protected_processes = Column(ARRAY(String), default=list)

    # Idle detection
    idle_shutdown_enabled = Column(Boolean, default=False)
    cpu_idle_threshold = Column(Float)
    network_idle_threshold = Column(Float)
    idle_duration_minutes = Column(Integer)
    last_idle_check = Column(DateTime(timezone=True))
    is_idle = Column(Boolean, default=False)

    # Flags
    is_protected = Column(Boolean, default=False)   # never auto-stop
    is_spot = Column(Boolean, default=False)

    # Metadata
    os_type = Column(String(50))
    os_version = Column(String(100))
    image_id = Column(String(255))
    vpc_id = Column(String(255))
    subnet_id = Column(String(255))

    # Raw provider metadata
    provider_metadata = Column(JSONB, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    last_synced_at = Column(DateTime(timezone=True))

    # Relationships
    tags = relationship("ServerTag", back_populates="server", cascade="all, delete-orphan")
    metrics = relationship("ServerMetric", back_populates="server", cascade="all, delete-orphan")
    schedule_assignments = relationship("ScheduleServer", back_populates="server")
    cost_records = relationship("CostRecord", back_populates="server")


class ServerTag(Base):
    __tablename__ = "server_tags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    key = Column(String(255), nullable=False)
    value = Column(String(1024))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    server = relationship("Server", back_populates="tags")


class ServerMetric(Base):
    __tablename__ = "server_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False, index=True)

    cpu_percent = Column(Float)
    ram_percent = Column(Float)
    disk_percent = Column(Float)
    network_in_mbps = Column(Float)
    network_out_mbps = Column(Float)
    active_connections = Column(Integer)

    server = relationship("Server", back_populates="metrics")
