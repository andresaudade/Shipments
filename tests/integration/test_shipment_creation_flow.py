"""Integration test for the shipment creation flow across application layers."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from beanie import PydanticObjectId

from app.dependencies.shipment import get_shipment_service
from app.main import app
from app.models.shipment import Shipment
from app.repositories.shipment_repository import ShipmentRepository
from app.services.shipment_service import ShipmentService


pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def shipment_creation_flow(
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[tuple[httpx.AsyncClient, AsyncMock]]:
    """Use real route/schema/service layers and mock only persistence I/O."""

    monkeypatch.setattr(
        Shipment,
        "get_pymongo_collection",
        classmethod(lambda cls: None),
    )
    repository = AsyncMock(spec=ShipmentRepository)
    repository.get_by_tracking_number.return_value = None

    async def persist(shipment: Shipment) -> Shipment:
        if shipment.id is None:
            shipment.id = PydanticObjectId()
        return shipment

    repository.create.side_effect = persist
    service = ShipmentService(repository=repository)
    app.dependency_overrides[get_shipment_service] = lambda: service

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client, repository

    app.dependency_overrides.pop(get_shipment_service, None)


async def test_create_crosses_route_schema_service_and_repository(
    shipment_creation_flow: tuple[httpx.AsyncClient, AsyncMock],
    shipment_payload: dict[str, object],
) -> None:
    client, repository = shipment_creation_flow

    response = await client.post("/api/v1/shipments", json=shipment_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["tracking_number"] == "SHP-2026-0001"
    assert body["origin"] == {"country": "MX", "city": "Monterrey"}
    assert body["status"] == "created"
    assert body["id"]
    repository.get_by_tracking_number.assert_awaited_once_with("SHP-2026-0001")
    repository.create.assert_awaited_once()
