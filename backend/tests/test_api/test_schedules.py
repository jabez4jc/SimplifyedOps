import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_schedules_empty(client: AsyncClient, auth_headers):
    resp = await client.get("/api/v1/schedules", headers=auth_headers)
    assert resp.status_code == 200
    assert "items" in resp.json()


@pytest.mark.asyncio
async def test_create_schedule(client: AsyncClient, auth_headers):
    resp = await client.post("/api/v1/schedules", json={
        "name": "Nightly Stop",
        "action": "stop",
        "time_of_day": "22:00",
        "timezone": "America/New_York",
        "run_on_weekdays": True,
        "run_on_weekends": False,
        "server_ids": [],
    }, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Nightly Stop"
    assert data["action"] == "stop"
    assert data["timezone"] == "America/New_York"


@pytest.mark.asyncio
async def test_get_schedule(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/schedules", json={
        "name": "Get Test Schedule",
        "action": "start",
        "time_of_day": "08:00",
        "timezone": "UTC",
        "run_on_weekdays": True,
        "run_on_weekends": True,
        "server_ids": [],
    }, headers=auth_headers)
    schedule_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/schedules/{schedule_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Get Test Schedule"


@pytest.mark.asyncio
async def test_update_schedule(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/schedules", json={
        "name": "Update Test",
        "action": "stop",
        "time_of_day": "20:00",
        "timezone": "UTC",
        "run_on_weekdays": True,
        "run_on_weekends": False,
        "server_ids": [],
    }, headers=auth_headers)
    schedule_id = create_resp.json()["id"]

    resp = await client.patch(
        f"/api/v1/schedules/{schedule_id}",
        json={"is_active": False, "name": "Updated Name"},
        headers=auth_headers,
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_delete_schedule(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/schedules", json={
        "name": "Delete Me",
        "action": "restart",
        "time_of_day": "03:00",
        "timezone": "UTC",
        "run_on_weekdays": True,
        "run_on_weekends": False,
        "server_ids": [],
    }, headers=auth_headers)
    schedule_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/v1/schedules/{schedule_id}", headers=auth_headers)
    assert resp.status_code == 204

    resp = await client.get(f"/api/v1/schedules/{schedule_id}", headers=auth_headers)
    assert resp.status_code == 404
