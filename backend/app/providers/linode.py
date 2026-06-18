import asyncio
from typing import List, Dict, Optional, Any
import httpx
from app.providers.base import BaseProvider, ServerInfo
from app.core.logging import logger

LINODE_API_BASE = "https://api.linode.com/v4"

STATUS_MAP = {
    "running": "running",
    "offline": "stopped",
    "booting": "starting",
    "shutting_down": "stopping",
    "rebooting": "rebooting",
    "provisioning": "pending",
    "deleting": "stopping",
    "migrating": "pending",
    "rebuilding": "pending",
    "cloning": "pending",
    "restoring": "pending",
    "stopped": "stopped",
}

LINODE_PRICING: Dict[str, float] = {
    "g6-nanode-1": 0.0075, "g6-standard-1": 0.015, "g6-standard-2": 0.03,
    "g6-standard-4": 0.06, "g6-standard-6": 0.12, "g6-standard-8": 0.18,
    "g6-standard-16": 0.36, "g6-standard-20": 0.45, "g6-standard-24": 0.54,
    "g6-standard-32": 0.72, "g7-premium-2": 0.043, "g7-premium-4": 0.086,
}


class LinodeProvider(BaseProvider):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__(credentials)
        self.api_token = credentials.get("api_token", "")

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_token}", "Content-Type": "application/json"}

    async def validate_credentials(self) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{LINODE_API_BASE}/profile", headers=self._headers())
            return resp.status_code == 200

    async def list_regions(self) -> List[str]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{LINODE_API_BASE}/regions", headers=self._headers())
            resp.raise_for_status()
            return [r["id"] for r in resp.json().get("data", [])]

    async def list_servers(self, region: Optional[str] = None) -> List[ServerInfo]:
        async with httpx.AsyncClient() as client:
            params = {}
            if region:
                params["region"] = region
            resp = await client.get(f"{LINODE_API_BASE}/linode/instances", headers=self._headers(), params=params)
            resp.raise_for_status()
            instances = resp.json().get("data", [])

        servers = []
        for inst in instances:
            ltype = inst.get("type", "")
            servers.append(ServerInfo(
                provider_instance_id=str(inst["id"]),
                name=inst.get("label", str(inst["id"])),
                region=inst.get("region", ""),
                availability_zone=None,
                status=STATUS_MAP.get(inst.get("status", ""), "unknown"),
                instance_type=ltype,
                vcpus=inst.get("specs", {}).get("vcpus"),
                ram_gb=(inst.get("specs", {}).get("memory", 0)) / 1024,
                disk_gb=(inst.get("specs", {}).get("disk", 0)) / 1024,
                public_ip=inst.get("ipv4", [None])[0] if inst.get("ipv4") else None,
                private_ip=None,
                public_dns=None,
                private_dns=None,
                os_type="linux",
                image_id=inst.get("image"),
                hourly_cost=LINODE_PRICING.get(ltype, 0.0),
                is_spot=False,
                tags={t: "" for t in inst.get("tags", [])},
                provider_metadata={"hypervisor": inst.get("hypervisor"), "group": inst.get("group")},
            ))
        return servers

    async def get_server(self, instance_id: str, region: str) -> Optional[ServerInfo]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{LINODE_API_BASE}/linode/instances/{instance_id}", headers=self._headers())
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            inst = resp.json()
        ltype = inst.get("type", "")
        return ServerInfo(
            provider_instance_id=str(inst["id"]),
            name=inst.get("label", instance_id),
            region=inst.get("region", region),
            availability_zone=None,
            status=STATUS_MAP.get(inst.get("status", ""), "unknown"),
            instance_type=ltype,
            vcpus=inst.get("specs", {}).get("vcpus"),
            ram_gb=(inst.get("specs", {}).get("memory", 0)) / 1024,
            disk_gb=(inst.get("specs", {}).get("disk", 0)) / 1024,
            public_ip=inst.get("ipv4", [None])[0] if inst.get("ipv4") else None,
            private_ip=None,
            public_dns=None,
            private_dns=None,
            os_type="linux",
            image_id=inst.get("image"),
            hourly_cost=LINODE_PRICING.get(ltype, 0.0),
            is_spot=False,
            tags={t: "" for t in inst.get("tags", [])},
            provider_metadata={},
        )

    async def start_server(self, instance_id: str, region: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{LINODE_API_BASE}/linode/instances/{instance_id}/boot", headers=self._headers())
            return resp.status_code == 200

    async def stop_server(self, instance_id: str, region: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{LINODE_API_BASE}/linode/instances/{instance_id}/shutdown", headers=self._headers())
            return resp.status_code == 200

    async def restart_server(self, instance_id: str, region: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{LINODE_API_BASE}/linode/instances/{instance_id}/reboot", headers=self._headers())
            return resp.status_code == 200
