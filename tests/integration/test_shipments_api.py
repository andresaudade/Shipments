"""Integration tests for the shipment HTTP boundary."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import httpx
import pytest

from app.exceptions.shipment import ShipmentAlreadyExistsError, ShipmentNotFoundError
from app.main import app
from app.models.shipment import ShipmentStatus
from app.schemas.shipment import (
    PaginationMetadata,
    ShipmentListResponse,
    ShipmentResponse,
)


pytestmark = pytest.mark.integration


@pytest.fixture
def shipment_response() -> ShipmentResponse:
    now = datetime.now(UTC)
    return ShipmentResponse(
        id="507f1f77bcf86cd799439011",
        tracking_number="SHP-2026-0001",
        customer_reference="ORDER-9382",
        origin={"country": "MX", "city": "Monterrey"},
        destination={"country": "US", "city": "Dallas"},
        status=ShipmentStatus.CREATED,
        carrier="Example Carrier",
        estimated_delivery_at=None,
        created_at=now,
        updated_at=now,
    )


async def test_create_shipment_validates_http_and_invokes_service(
    api_client: httpx.AsyncClient,
    shipment_service_mock: AsyncMock,
    shipment_payload: dict[str, object],
    shipment_response: ShipmentResponse,
) -> None:
    shipment_service_mock.create_shipment.return_value = shipment_response

    response = await api_client.post("/api/v1/shipments", json=shipment_payload)

    assert response.status_code == 201
    assert response.headers["X-Request-ID"]
    assert response.json()["tracking_number"] == "SHP-2026-0001"
    command = shipment_service_mock.create_shipment.await_args.args[0]
    assert command.tracking_number == "SHP-2026-0001"
    assert command.origin.country == "MX"


async def test_crud_routes_expose_expected_contracts(
    api_client: httpx.AsyncClient,
    shipment_service_mock: AsyncMock,
    shipment_response: ShipmentResponse,
) -> None:
    shipment_service_mock.get_shipment.return_value = shipment_response
    shipment_service_mock.list_shipments.return_value = ShipmentListResponse(
        items=[shipment_response],
        pagination=PaginationMetadata(offset=0, limit=20, total=1),
    )
    shipment_service_mock.update_shipment.return_value = shipment_response
    shipment_service_mock.delete_shipment.return_value = None

    fetched = await api_client.get("/api/v1/shipments/SHP-2026-0001")
    listed = await api_client.get("/api/v1/shipments?offset=0&limit=20")
    updated = await api_client.patch(
        "/api/v1/shipments/SHP-2026-0001",
        json={"carrier": "New Carrier"},
    )
    deleted = await api_client.delete("/api/v1/shipments/SHP-2026-0001")

    assert fetched.status_code == 200
    assert listed.status_code == 200
    assert listed.json()["pagination"]["total"] == 1
    assert updated.status_code == 200
    assert deleted.status_code == 204
    assert deleted.content == b""


async def test_not_found_uses_standard_error_envelope(
    api_client: httpx.AsyncClient,
    shipment_service_mock: AsyncMock,
) -> None:
    shipment_service_mock.get_shipment.side_effect = ShipmentNotFoundError

    response = await api_client.get("/api/v1/shipments/MISSING-1")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SHIPMENT_NOT_FOUND"


async def test_duplicate_uses_standard_error_envelope(
    api_client: httpx.AsyncClient,
    shipment_service_mock: AsyncMock,
    shipment_payload: dict[str, object],
) -> None:
    shipment_service_mock.create_shipment.side_effect = ShipmentAlreadyExistsError

    response = await api_client.post("/api/v1/shipments", json=shipment_payload)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SHIPMENT_ALREADY_EXISTS"


async def test_unexpected_error_is_sanitized(
    shipment_service_mock: AsyncMock,
) -> None:
    shipment_service_mock.get_shipment.side_effect = RuntimeError(
        "sensitive internal database detail"
    )
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.get("/api/v1/shipments/SHP-2026-0001")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred.",
        }
    }
    assert "sensitive internal database detail" not in response.text
    assert "Traceback" not in response.text
