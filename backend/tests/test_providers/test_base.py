import pytest
from app.providers.base import ServerInfo


def test_server_info_defaults():
    info = ServerInfo(
        provider_instance_id="i-12345",
        name="test",
        region="us-east-1",
        availability_zone="us-east-1a",
        status="running",
        instance_type="t3.micro",
        vcpus=2,
        ram_gb=1.0,
        disk_gb=8.0,
        public_ip="1.2.3.4",
        private_ip="10.0.0.1",
        public_dns=None,
        private_dns=None,
        os_type="linux",
        image_id="ami-12345",
    )
    assert info.hourly_cost == 0.0
    assert info.is_spot is False
    assert info.tags == {}
    assert info.provider_metadata == {}


def test_server_info_with_tags():
    info = ServerInfo(
        provider_instance_id="i-abc",
        name="tagged",
        region="us-west-2",
        availability_zone=None,
        status="stopped",
        instance_type=None,
        vcpus=None, ram_gb=None, disk_gb=None,
        public_ip=None, private_ip=None,
        public_dns=None, private_dns=None,
        os_type=None, image_id=None,
        tags={"Environment": "production", "Owner": "platform"},
        hourly_cost=0.096,
    )
    assert info.tags["Environment"] == "production"
    assert info.hourly_cost == 0.096
