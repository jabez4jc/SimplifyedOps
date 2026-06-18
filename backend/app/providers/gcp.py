import asyncio
from typing import List, Dict, Optional, Any
import httpx
from app.providers.base import BaseProvider, ServerInfo
from app.core.logging import logger

GCP_COMPUTE_BASE = "https://compute.googleapis.com/compute/v1"

STATUS_MAP = {
    "RUNNING": "running",
    "TERMINATED": "stopped",
    "PROVISIONING": "pending",
    "STAGING": "starting",
    "STOPPING": "stopping",
    "SUSPENDED": "stopped",
    "REPAIRING": "pending",
}

GCP_PRICING: Dict[str, float] = {
    "e2-micro": 0.0084, "e2-small": 0.0168, "e2-medium": 0.0335,
    "e2-standard-2": 0.0671, "e2-standard-4": 0.1342, "e2-standard-8": 0.2684,
    "n1-standard-1": 0.0475, "n1-standard-2": 0.095, "n1-standard-4": 0.19,
    "n1-standard-8": 0.38, "n2-standard-2": 0.0971, "n2-standard-4": 0.1942,
}


class GCPProvider(BaseProvider):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__(credentials)
        self.project_id = credentials.get("project_id", "")
        self._access_token: Optional[str] = None

    async def _get_token(self) -> str:
        """Get access token from service account key."""
        import json, time, base64
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        import jwt as pyjwt

        sa_key = self.credentials.get("service_account_key", {})
        if isinstance(sa_key, str):
            import json
            sa_key = json.loads(sa_key)

        now = int(time.time())
        payload = {
            "iss": sa_key["client_email"],
            "scope": "https://www.googleapis.com/auth/compute",
            "aud": "https://oauth2.googleapis.com/token",
            "exp": now + 3600,
            "iat": now,
        }

        private_key = serialization.load_pem_private_key(
            sa_key["private_key"].encode(), password=None
        )
        assertion = pyjwt.encode(payload, private_key, algorithm="RS256",
                                  headers={"kid": sa_key.get("private_key_id")})

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
            )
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
                    f"{GCP_COMPUTE_BASE}/projects/{self.project_id}/zones",
                    headers=headers,
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def list_regions(self) -> List[str]:
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GCP_COMPUTE_BASE}/projects/{self.project_id}/regions",
                headers=headers,
            )
            resp.raise_for_status()
            return [r["name"] for r in resp.json().get("items", [])]

    async def list_servers(self, region: Optional[str] = None) -> List[ServerInfo]:
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GCP_COMPUTE_BASE}/projects/{self.project_id}/aggregated/instances",
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()

        servers = []
        for zone_key, zone_data in data.get("items", {}).items():
            for inst in zone_data.get("instances", []):
                zone = zone_key.replace("zones/", "")
                inst_region = "-".join(zone.split("-")[:-1])
                if region and inst_region != region:
                    continue
                machine_type = inst.get("machineType", "").split("/")[-1]
                labels = inst.get("labels", {})
                ips = inst.get("networkInterfaces", [{}])[0]
                public_ip = None
                if ips.get("accessConfigs"):
                    public_ip = ips["accessConfigs"][0].get("natIP")
                servers.append(ServerInfo(
                    provider_instance_id=str(inst["id"]),
                    name=inst.get("name", str(inst["id"])),
                    region=inst_region,
                    availability_zone=zone,
                    status=STATUS_MAP.get(inst.get("status", ""), "unknown"),
                    instance_type=machine_type,
                    vcpus=None,
                    ram_gb=None,
                    disk_gb=None,
                    public_ip=public_ip,
                    private_ip=ips.get("networkIP"),
                    public_dns=None,
                    private_dns=None,
                    os_type="linux",
                    image_id=None,
                    hourly_cost=GCP_PRICING.get(machine_type, 0.0),
                    is_spot=inst.get("scheduling", {}).get("preemptible", False),
                    tags=labels,
                    provider_metadata={"zone": zone, "self_link": inst.get("selfLink")},
                ))
        return servers

    async def get_server(self, instance_id: str, region: str) -> Optional[ServerInfo]:
        # GCP needs zone; try all zones in region
        headers = await self._headers()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GCP_COMPUTE_BASE}/projects/{self.project_id}/aggregated/instances",
                headers=headers,
            )
        for zone_key, zone_data in resp.json().get("items", {}).items():
            for inst in zone_data.get("instances", []):
                if str(inst["id"]) == instance_id or inst["name"] == instance_id:
                    zone = zone_key.replace("zones/", "")
                    machine_type = inst.get("machineType", "").split("/")[-1]
                    ips = inst.get("networkInterfaces", [{}])[0]
                    public_ip = None
                    if ips.get("accessConfigs"):
                        public_ip = ips["accessConfigs"][0].get("natIP")
                    return ServerInfo(
                        provider_instance_id=str(inst["id"]),
                        name=inst.get("name", instance_id),
                        region=region,
                        availability_zone=zone,
                        status=STATUS_MAP.get(inst.get("status", ""), "unknown"),
                        instance_type=machine_type,
                        vcpus=None, ram_gb=None, disk_gb=None,
                        public_ip=public_ip,
                        private_ip=ips.get("networkIP"),
                        public_dns=None, private_dns=None,
                        os_type="linux", image_id=None,
                        hourly_cost=GCP_PRICING.get(machine_type, 0.0),
                        is_spot=inst.get("scheduling", {}).get("preemptible", False),
                        tags=inst.get("labels", {}),
                        provider_metadata={"zone": zone},
                    )
        return None

    async def _instance_action(self, instance_id: str, region: str, action: str) -> bool:
        headers = await self._headers()
        # Find the instance zone first
        server = await self.get_server(instance_id, region)
        if not server or not server.provider_metadata.get("zone"):
            return False
        zone = server.provider_metadata["zone"]
        name = server.name
        url = f"{GCP_COMPUTE_BASE}/projects/{self.project_id}/zones/{zone}/instances/{name}/{action}"
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, headers=headers)
            return resp.status_code in (200, 201)

    async def start_server(self, instance_id: str, region: str) -> bool:
        return await self._instance_action(instance_id, region, "start")

    async def stop_server(self, instance_id: str, region: str) -> bool:
        return await self._instance_action(instance_id, region, "stop")

    async def restart_server(self, instance_id: str, region: str) -> bool:
        return await self._instance_action(instance_id, region, "reset")
