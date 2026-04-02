import pytest


@pytest.mark.asyncio
async def test_register_service(client):
    resp = await client.post(
        "/api/v1/services",
        json={"service_name": "test-svc", "tier": "CRITICAL", "owner": "team-a", "type": "INTERNAL"},
        headers={"X-API-Key": "demo-api-key-123"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["service_name"] == "test-svc"
    assert data["id"] > 0


@pytest.mark.asyncio
async def test_register_service_upsert(client):
    headers = {"X-API-Key": "demo-api-key-123"}
    resp1 = await client.post(
        "/api/v1/services",
        json={"service_name": "test-svc", "tier": "STANDARD", "owner": "team-a", "type": "INTERNAL"},
        headers=headers,
    )
    assert resp1.status_code == 201
    resp2 = await client.post(
        "/api/v1/services",
        json={"service_name": "test-svc", "tier": "CRITICAL", "owner": "team-a", "type": "INTERNAL"},
        headers=headers,
    )
    # Upsert returns 201 (demo simplification — both create and update return 201)
    assert resp2.status_code == 201
    assert resp2.json()["tier"] == "CRITICAL"
    assert resp2.json()["id"] == resp1.json()["id"]


@pytest.mark.asyncio
async def test_list_services(client):
    headers = {"X-API-Key": "demo-api-key-123"}
    await client.post(
        "/api/v1/services",
        json={"service_name": "svc-a", "tier": "CRITICAL", "owner": "t", "type": "INTERNAL"},
        headers=headers,
    )
    await client.post(
        "/api/v1/services",
        json={"service_name": "svc-b", "tier": "STANDARD", "owner": "t", "type": "INTERNAL"},
        headers=headers,
    )
    resp = await client.get("/api/v1/services", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()["services"]) == 2


@pytest.mark.asyncio
async def test_missing_api_key(client):
    resp = await client.post(
        "/api/v1/services",
        json={"service_name": "test", "tier": "CRITICAL", "owner": "t", "type": "INTERNAL"},
    )
    assert resp.status_code == 422 or resp.status_code == 401
