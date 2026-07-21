"""Shared pytest fixtures."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio

from app.dependencies.shipment import get_shipment_service
from app.main import app
from app.schemas.shipment import ShipmentCreate
from app.services.shipment_service import ShipmentService


@pytest.fixture
def shipment_payload() -> dict[str, object]:
    """Return a fresh, valid shipment request payload."""

    return {
        "tracking_number": " shp-2026-0001 ",
        "customer_reference": "ORDER-9382",
        "origin": {"country": "mx", "city": " Monterrey "},
        "destination": {"country": "us", "city": "Dallas"},
        "carrier": "Example Carrier",
        "estimated_delivery_at": (
            datetime.now(UTC) + timedelta(days=7)
        ).isoformat(),
    }


@pytest.fixture
def shipment_create(shipment_payload: dict[str, object]) -> ShipmentCreate:
    """Build the validated create command used by service tests."""

    return ShipmentCreate.model_validate(shipment_payload)


@pytest.fixture
def shipment_service_mock() -> AsyncMock:
    """Mock the service boundary used by HTTP integration tests."""

    return AsyncMock(spec=ShipmentService)


@pytest.fixture
def override_shipment_service(
    shipment_service_mock: AsyncMock,
) -> Iterator[AsyncMock]:
    """Replace dependency construction and restore it after each test."""

    app.dependency_overrides[get_shipment_service] = lambda: shipment_service_mock
    yield shipment_service_mock
    app.dependency_overrides.pop(get_shipment_service, None)


@pytest_asyncio.fixture
async def api_client(override_shipment_service: AsyncMock) -> AsyncIterator[httpx.AsyncClient]:
    """Provide an in-process HTTP client without starting MongoDB."""

    del override_shipment_service
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client
