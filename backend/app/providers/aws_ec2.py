import asyncio
from typing import List, Dict, Optional, Any
import boto3
from botocore.exceptions import ClientError, BotoCoreError
from app.providers.base import BaseProvider, ServerInfo
from app.core.logging import logger


STATUS_MAP = {
    "running": "running",
    "stopped": "stopped",
    "pending": "pending",
    "stopping": "stopping",
    "shutting-down": "stopping",
    "terminated": "terminated",
    "rebooting": "rebooting",
}

# Approximate on-demand pricing (USD/hr) — updated periodically via sync
INSTANCE_PRICING: Dict[str, float] = {
    "t3.nano": 0.0052, "t3.micro": 0.0104, "t3.small": 0.0208,
    "t3.medium": 0.0416, "t3.large": 0.0832, "t3.xlarge": 0.1664,
    "t3.2xlarge": 0.3328, "m5.large": 0.096, "m5.xlarge": 0.192,
    "m5.2xlarge": 0.384, "m5.4xlarge": 0.768, "c5.large": 0.085,
    "c5.xlarge": 0.17, "c5.2xlarge": 0.34, "r5.large": 0.126,
    "r5.xlarge": 0.252, "r5.2xlarge": 0.504,
}


def _get_tag(tags: List[Dict], key: str, default: str = "") -> str:
    for t in (tags or []):
        if t.get("Key") == key:
            return t.get("Value", default)
    return default


def _tags_to_dict(tags: List[Dict]) -> Dict[str, str]:
    return {t["Key"]: t["Value"] for t in (tags or [])}


class AWSEC2Provider(BaseProvider):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__(credentials)

    def _get_client(self, region: str = "us-east-1"):
        kwargs = {
            "region_name": region,
            "aws_access_key_id": self.credentials.get("access_key_id"),
            "aws_secret_access_key": self.credentials.get("secret_access_key"),
        }
        if self.credentials.get("session_token"):
            kwargs["aws_session_token"] = self.credentials["session_token"]
        return boto3.client("ec2", **kwargs)

    async def validate_credentials(self) -> bool:
        try:
            loop = asyncio.get_event_loop()
            client = self._get_client()
            await loop.run_in_executor(None, client.describe_regions)
            return True
        except (ClientError, BotoCoreError) as e:
            logger.warning("AWS EC2 credential validation failed", error=str(e))
            return False

    async def list_regions(self) -> List[str]:
        loop = asyncio.get_event_loop()
        client = self._get_client()
        resp = await loop.run_in_executor(None, lambda: client.describe_regions(AllRegions=False))
        return [r["RegionName"] for r in resp["Regions"]]

    async def list_servers(self, region: Optional[str] = None) -> List[ServerInfo]:
        regions = [region] if region else await self.list_regions()
        all_servers = []
        for r in regions:
            try:
                servers = await self._list_servers_in_region(r)
                all_servers.extend(servers)
            except Exception as e:
                logger.error("Failed to list EC2 instances", region=r, error=str(e))
        return all_servers

    async def _list_servers_in_region(self, region: str) -> List[ServerInfo]:
        loop = asyncio.get_event_loop()
        client = self._get_client(region)

        def _describe():
            paginator = client.get_paginator("describe_instances")
            instances = []
            for page in paginator.paginate(Filters=[{"Name": "instance-state-name",
                                                      "Values": ["pending", "running", "stopping", "stopped", "rebooting"]}]):
                for res in page["Reservations"]:
                    instances.extend(res["Instances"])
            return instances

        instances = await loop.run_in_executor(None, _describe)
        servers = []
        for inst in instances:
            tags = inst.get("Tags", [])
            itype = inst.get("InstanceType", "")
            servers.append(ServerInfo(
                provider_instance_id=inst["InstanceId"],
                name=_get_tag(tags, "Name", inst["InstanceId"]),
                region=region,
                availability_zone=inst.get("Placement", {}).get("AvailabilityZone"),
                status=STATUS_MAP.get(inst["State"]["Name"], "unknown"),
                instance_type=itype,
                vcpus=inst.get("CpuOptions", {}).get("CoreCount"),
                ram_gb=None,
                disk_gb=None,
                public_ip=inst.get("PublicIpAddress"),
                private_ip=inst.get("PrivateIpAddress"),
                public_dns=inst.get("PublicDnsName"),
                private_dns=inst.get("PrivateDnsName"),
                os_type="linux" if "Linux" in inst.get("PlatformDetails", "Linux") else "windows",
                image_id=inst.get("ImageId"),
                hourly_cost=INSTANCE_PRICING.get(itype, 0.0),
                is_spot=inst.get("InstanceLifecycle") == "spot",
                tags=_tags_to_dict(tags),
                provider_metadata={
                    "vpc_id": inst.get("VpcId"),
                    "subnet_id": inst.get("SubnetId"),
                    "security_groups": [sg["GroupId"] for sg in inst.get("SecurityGroups", [])],
                    "iam_role": inst.get("IamInstanceProfile", {}).get("Arn"),
                    "launch_time": str(inst.get("LaunchTime", "")),
                },
            ))
        return servers

    async def get_server(self, instance_id: str, region: str) -> Optional[ServerInfo]:
        loop = asyncio.get_event_loop()
        client = self._get_client(region)
        try:
            resp = await loop.run_in_executor(
                None, lambda: client.describe_instances(InstanceIds=[instance_id])
            )
            reservations = resp.get("Reservations", [])
            if not reservations or not reservations[0]["Instances"]:
                return None
            inst = reservations[0]["Instances"][0]
            tags = inst.get("Tags", [])
            itype = inst.get("InstanceType", "")
            return ServerInfo(
                provider_instance_id=instance_id,
                name=_get_tag(tags, "Name", instance_id),
                region=region,
                availability_zone=inst.get("Placement", {}).get("AvailabilityZone"),
                status=STATUS_MAP.get(inst["State"]["Name"], "unknown"),
                instance_type=itype,
                vcpus=inst.get("CpuOptions", {}).get("CoreCount"),
                ram_gb=None,
                disk_gb=None,
                public_ip=inst.get("PublicIpAddress"),
                private_ip=inst.get("PrivateIpAddress"),
                public_dns=inst.get("PublicDnsName"),
                private_dns=inst.get("PrivateDnsName"),
                os_type="linux",
                image_id=inst.get("ImageId"),
                hourly_cost=INSTANCE_PRICING.get(itype, 0.0),
                is_spot=inst.get("InstanceLifecycle") == "spot",
                tags=_tags_to_dict(tags),
                provider_metadata={},
            )
        except ClientError:
            return None

    async def start_server(self, instance_id: str, region: str) -> bool:
        loop = asyncio.get_event_loop()
        client = self._get_client(region)
        try:
            await loop.run_in_executor(
                None, lambda: client.start_instances(InstanceIds=[instance_id])
            )
            return True
        except ClientError as e:
            logger.error("Failed to start EC2 instance", instance_id=instance_id, error=str(e))
            return False

    async def stop_server(self, instance_id: str, region: str) -> bool:
        loop = asyncio.get_event_loop()
        client = self._get_client(region)
        try:
            await loop.run_in_executor(
                None, lambda: client.stop_instances(InstanceIds=[instance_id])
            )
            return True
        except ClientError as e:
            logger.error("Failed to stop EC2 instance", instance_id=instance_id, error=str(e))
            return False

    async def restart_server(self, instance_id: str, region: str) -> bool:
        loop = asyncio.get_event_loop()
        client = self._get_client(region)
        try:
            await loop.run_in_executor(
                None, lambda: client.reboot_instances(InstanceIds=[instance_id])
            )
            return True
        except ClientError as e:
            logger.error("Failed to reboot EC2 instance", instance_id=instance_id, error=str(e))
            return False

    async def get_metrics(self, instance_id: str, region: str) -> Dict[str, float]:
        import boto3
        from datetime import datetime, timedelta
        loop = asyncio.get_event_loop()
        cw = boto3.client(
            "cloudwatch",
            region_name=region,
            aws_access_key_id=self.credentials.get("access_key_id"),
            aws_secret_access_key=self.credentials.get("secret_access_key"),
        )
        end = datetime.utcnow()
        start = end - timedelta(minutes=10)

        def _get(metric_name):
            try:
                resp = cw.get_metric_statistics(
                    Namespace="AWS/EC2",
                    MetricName=metric_name,
                    Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
                    StartTime=start,
                    EndTime=end,
                    Period=300,
                    Statistics=["Average"],
                )
                dps = resp.get("Datapoints", [])
                return dps[-1]["Average"] if dps else None
            except Exception:
                return None

        cpu = await loop.run_in_executor(None, lambda: _get("CPUUtilization"))
        net_in = await loop.run_in_executor(None, lambda: _get("NetworkIn"))
        net_out = await loop.run_in_executor(None, lambda: _get("NetworkOut"))

        result = {}
        if cpu is not None:
            result["cpu_percent"] = cpu
        if net_in is not None:
            result["network_in_mbps"] = net_in / 1_000_000 / 60  # bytes/min -> MB/s
        if net_out is not None:
            result["network_out_mbps"] = net_out / 1_000_000 / 60
        return result
