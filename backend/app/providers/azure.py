import asyncio
from typing import List, Dict, Optional, Any
import httpx
from app.providers.base import BaseProvider, ServerInfo
from app.core.logging import logger

AZURE_MGMT_BASE = "https://management.azure.com"
AZURE_AUTH_URL = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

STATUS_MAP = {
    "running": "running",
    "stopped": "stopped",
    "deallocated": "stopped",
    "starting": "starting",
    "stopping": "stopping",
    "deallocating": "stopping",
    "unknown": "unknown",
}

AZURE_PRICING: Dict[str, float] = {
    "Standard_B1s": 0.0104, "Standard_B1ms": 0.0207, "Standard_B2s": 0.0416,
    "Standard_B2ms": 0.0832, "Standard_D2s_v3": 0.096, "Standard_D4s_v3": 0.192,
    "Standard_D8s_v3": 0.384, "Standard_E2s_v3": 0.126, "Standard_F2s_v2": 0.085,
}


class AzureProvider(BaseProvider):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__(credentials)
        self.tenant_id = credentials.get("tenant_id", "")
        self.client_id = credentials.get("client_id", "")
        self.client_secret = credentials.get("client_secret", "")
        self.subscription_id = credentials.get("subscription_id", "")
        self._access_token: Optional[str] = None

    async def _get_token(self) -> str:
        url = AZURE_AUTH_URL.format(tenant_id=self.tenant_id)
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": "https://management.azure.com/.default",
            })
            resp.raise_for_status()
            return resp.json()["access_token"]

    async def _headers(self) -> Dict[str, str]:
        if not self._access_token:
            self._access_token = await self._get_token()
        return {"Authorization": f"Bearer {self._access_token}"}

    async def validate_credentials(self) -> bool:
        try:
            headers = await self._headers()
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{AZURE_MGMT_BASE}/subscriptions/{self.subscription_id}?api-version=2020-01-01",
                    headers=headers,
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def list_regions(self) -> List[str]:
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{AZURE_MGMT_BASE}/subscriptions/{self.subscription_id}/locations?api-version=2020-01-01",
                headers=headers,
            )
            resp.raise_for_status()
            return [loc["name"] for loc in resp.json().get("value", [])]

    async def list_servers(self, region: Optional[str] = None) -> List[ServerInfo]:
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{AZURE_MGMT_BASE}/subscriptions/{self.subscription_id}/providers/Microsoft.Compute/virtualMachines?api-version=2023-07-01",
                headers=headers,
            )
            resp.raise_for_status()
            vms = resp.json().get("value", [])

        servers = []
        for vm in vms:
            loc = vm.get("location", "")
            if region and loc != region:
                continue
            props = vm.get("properties", {})
            hw = props.get("hardwareProfile", {})
            vm_size = hw.get("vmSize", "")
            tags = vm.get("tags", {}) or {}

            # Get power state
            status = "unknown"
            statuses = props.get("instanceView", {}).get("statuses", [])
            for s in statuses:
                code = s.get("code", "")
                if code.startswith("PowerState/"):
                    status = STATUS_MAP.get(code.replace("PowerState/", ""), "unknown")
                    break

            net_profile = props.get("networkProfile", {})
            servers.append(ServerInfo(
                provider_instance_id=vm["id"],
                name=vm.get("name", ""),
                region=loc,
                availability_zone=None,
                status=status,
                instance_type=vm_size,
                vcpus=None,
                ram_gb=None,
                disk_gb=None,
                public_ip=None,
                private_ip=None,
                public_dns=None,
                private_dns=None,
                os_type=props.get("storageProfile", {}).get("osDisk", {}).get("osType", "Linux").lower(),
                image_id=None,
                hourly_cost=AZURE_PRICING.get(vm_size, 0.0),
                is_spot=props.get("priority") == "Spot",
                tags=tags,
                provider_metadata={
                    "resource_group": vm["id"].split("/")[4] if "/" in vm["id"] else "",
                    "vm_id": props.get("vmId"),
                },
            ))
        return servers

    async def get_server(self, instance_id: str, region: str) -> Optional[ServerInfo]:
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{AZURE_MGMT_BASE}{instance_id}?api-version=2023-07-01&$expand=instanceView",
                headers=headers,
            )
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
        vm = resp.json()
        props = vm.get("properties", {})
        hw = props.get("hardwareProfile", {})
        vm_size = hw.get("vmSize", "")
        status = "unknown"
        for s in props.get("instanceView", {}).get("statuses", []):
            code = s.get("code", "")
            if code.startswith("PowerState/"):
                status = STATUS_MAP.get(code.replace("PowerState/", ""), "unknown")
                break
        return ServerInfo(
            provider_instance_id=instance_id,
            name=vm.get("name", ""),
            region=vm.get("location", region),
            availability_zone=None,
            status=status,
            instance_type=vm_size,
            vcpus=None, ram_gb=None, disk_gb=None,
            public_ip=None, private_ip=None,
            public_dns=None, private_dns=None,
            os_type="linux", image_id=None,
            hourly_cost=AZURE_PRICING.get(vm_size, 0.0),
            is_spot=props.get("priority") == "Spot",
            tags=vm.get("tags", {}),
            provider_metadata={"resource_group": instance_id.split("/")[4] if "/" in instance_id else ""},
        )

    async def _vm_action(self, instance_id: str, action: str) -> bool:
        headers = await self._headers()
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{AZURE_MGMT_BASE}{instance_id}/{action}?api-version=2023-07-01",
                headers=headers,
            )
            return resp.status_code in (200, 202)

    async def start_server(self, instance_id: str, region: str) -> bool:
        return await self._vm_action(instance_id, "start")

    async def stop_server(self, instance_id: str, region: str) -> bool:
        return await self._vm_action(instance_id, "deallocate")

    async def restart_server(self, instance_id: str, region: str) -> bool:
        return await self._vm_action(instance_id, "restart")
