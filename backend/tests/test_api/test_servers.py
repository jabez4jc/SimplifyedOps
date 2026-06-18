import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.server import Server, ServerStatusEnum
from app.models.cloud_credential import CloudCredential, ProviderEnum
from app.core.security import encrypt_credential
import json
import uuid


async def _make_credential(db: AsyncSession) -> CloudCredential:
    cred = CloudCredential(
        name="Test AWS",
        provider=ProviderEnum.AWS_EC2,
        encrypted_credentials=encrypt_credential(json.dumps({
            "access_key_id": "AKIATEST",
            "secret_access_key": "secret",
        })),
        created_by="test",
    )
    db.add(cred)
    await db.commit()
    await db.refresh(cred)
    return cred


async def _make_server(db: AsyncSession, cred_id, name: str = "test-server") -> Server:
    server = Server(
        provider=ProviderEnum.AWS_EC2,
        provider_instance_id=f"i-{uuid.uuid4().hex[:8]}",
        credential_id=cred_id,
        region="us-east-1",
        name=name,
        status=ServerStatusEnum.RUNNING,
        hourly_cost=0.096,
        monthly_cost_estimate=70.08,
    )
    db.add(server)
    await db.commit()
    await db.refresh(server)
    return server


@pytest.mark.asyncio
async def test_list_servers_empty(client: AsyncClient, auth_headers):
    resp = await client.get("/api/v1/servers", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_list_servers_with_data(client: AsyncClient, auth_headers, db_session: AsyncSession):
    cred = await _make_credential(db_session)
    await _make_server(db_session, cred.id, "web-server-1")
    await _make_server(db_session, cred.id, "web-server-2")

    resp = await client.get("/api/v1/servers", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2


@pytest.mark.asyncio
async def test_get_server(client: AsyncClient, auth_headers, db_session: AsyncSession):
    cred = await _make_credential(db_session)
    server = await _make_server(db_session, cred.id, "detail-server")

    resp = await client.get(f"/api/v1/servers/{server.id}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "detail-server"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_get_server_not_found(client: AsyncClient, auth_headers):
    resp = await client.get(f"/api/v1/servers/{uuid.uuid4()}", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_server(client: AsyncClient, auth_headers, db_session: AsyncSession):
    cred = await _make_credential(db_session)
    server = await _make_server(db_session, cred.id, "update-server")

    resp = await client.patch(
        f"/api/v1/servers/{server.id}",
        json={"display_name": "My Updated Server", "owner": "team-infra"},
        headers=auth_headers,
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_server_action_protected(client: AsyncClient, auth_headers, db_session: AsyncSession):
    cred = await _make_credential(db_session)
    server = await _make_server(db_session, cred.id, "protected-server")
    server.is_protected = True
    await db_session.commit()

    resp = await client.post(
        f"/api/v1/servers/{server.id}/action",
        json={"action": "stop"},
        headers=auth_headers,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_server_filter_by_status(client: AsyncClient, auth_headers, db_session: AsyncSession):
    cred = await _make_credential(db_session)
    await _make_server(db_session, cred.id, "running-server")

    resp = await client.get("/api/v1/servers?status=running", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["status"] == "running"
