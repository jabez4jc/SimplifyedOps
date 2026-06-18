from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime


class ProviderEnum(str, Enum):
    AWS_EC2 = "aws_ec2"
    AWS_LIGHTSAIL = "aws_lightsail"
    GCP = "gcp"
    AZURE = "azure"
    LINODE = "linode"


class ServerStatusEnum(str, Enum):
    RUNNING = "running"
    STOPPED = "stopped"
    PENDING = "pending"
    STOPPING = "stopping"
    STARTING = "starting"
    REBOOTING = "rebooting"
    TERMINATED = "terminated"
    UNKNOWN = "unknown"


class ServerTag(BaseModel):
    key: str
    value: Optional[str] = ""


class ServerResponse(BaseModel):
    id: str
    provider: str
    provider_instance_id: str
    region: str
    availability_zone: Optional[str]
    name: str
    display_name: Optional[str]
    environment: Optional[str]
    owner: Optional[str]
    team: Optional[str]
    status: str
    public_ip: Optional[str]
    private_ip: Optional[str]
    instance_type: Optional[str]
    vcpus: Optional[int]
    ram_gb: Optional[float]
    disk_gb: Optional[float]
    hourly_cost: float
    monthly_cost_estimate: float
    is_healthy: Optional[bool]
    is_protected: bool
    is_idle: bool
    idle_shutdown_enabled: bool
    tags: List[ServerTag] = []
    schedule_count: int = 0
    last_synced_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class ServerUpdate(BaseModel):
    display_name: Optional[str] = None
    environment: Optional[str] = None
    owner: Optional[str] = None
    team: Optional[str] = None
    health_check_url: Optional[str] = None
    health_check_type: Optional[str] = None
    health_check_port: Optional[int] = None
    health_check_path: Optional[str] = None
    safe_shutdown_policy: Optional[str] = None
    shutdown_drain_timeout_seconds: Optional[int] = None
    idle_shutdown_enabled: Optional[bool] = None
    cpu_idle_threshold: Optional[float] = None
    network_idle_threshold: Optional[float] = None
    idle_duration_minutes: Optional[int] = None
    is_protected: Optional[bool] = None


class ServerAction(BaseModel):
    action: str  # start, stop, restart
    reason: Optional[str] = None


class BulkAction(BaseModel):
    server_ids: List[str]
    action: str
    reason: Optional[str] = None


class ServerFilter(BaseModel):
    provider: Optional[str] = None
    region: Optional[str] = None
    status: Optional[str] = None
    environment: Optional[str] = None
    owner: Optional[str] = None
    search: Optional[str] = None
    page: int = 1
    page_size: int = 50
