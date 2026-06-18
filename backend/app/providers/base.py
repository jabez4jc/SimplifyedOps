from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


class ProviderAction(str, Enum):
    START = "start"
    STOP = "stop"
    RESTART = "restart"


@dataclass
class ServerInfo:
    provider_instance_id: str
    name: str
    region: str
    availability_zone: Optional[str]
    status: str
    instance_type: Optional[str]
    vcpus: Optional[int]
    ram_gb: Optional[float]
    disk_gb: Optional[float]
    public_ip: Optional[str]
    private_ip: Optional[str]
    public_dns: Optional[str]
    private_dns: Optional[str]
    os_type: Optional[str]
    image_id: Optional[str]
    hourly_cost: float = 0.0
    is_spot: bool = False
    tags: Dict[str, str] = field(default_factory=dict)
    provider_metadata: Dict[str, Any] = field(default_factory=dict)


class BaseProvider(ABC):
    def __init__(self, credentials: Dict[str, Any]):
        self.credentials = credentials
        self._client = None

    @abstractmethod
    async def validate_credentials(self) -> bool:
        """Validate that credentials work."""

    @abstractmethod
    async def list_servers(self, region: Optional[str] = None) -> List[ServerInfo]:
        """List all servers/instances."""

    @abstractmethod
    async def get_server(self, instance_id: str, region: str) -> Optional[ServerInfo]:
        """Get a specific server by ID."""

    @abstractmethod
    async def start_server(self, instance_id: str, region: str) -> bool:
        """Start a server. Returns True on success."""

    @abstractmethod
    async def stop_server(self, instance_id: str, region: str) -> bool:
        """Stop a server gracefully."""

    @abstractmethod
    async def restart_server(self, instance_id: str, region: str) -> bool:
        """Restart a server."""

    @abstractmethod
    async def list_regions(self) -> List[str]:
        """List available regions."""

    async def get_metrics(self, instance_id: str, region: str) -> Dict[str, float]:
        """Get current metrics. Optional — override for providers that support it."""
        return {}
