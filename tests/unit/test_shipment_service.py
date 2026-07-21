"""Unit tests for shipment business use cases."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from beanie import PydanticObjectId

from app.exceptions.shipment import (
    InvalidShipmentDeliveryDateError,
    ShipmentAlreadyExistsError,
    ShipmentNotFoundError,
)
from app.models.shipment import Location, Shipment, ShipmentStatus
from app.repositories.shipment_repository import ShipmentRepository
from app.schemas.shipment import ShipmentCreate, ShipmentUpdate
from app.services.shipment_service import ShipmentService


pytestmark = pytest.mark.unit


@pytest.fixture
def repository() -> AsyncMock:
    """Mock persistence so service tests never access MongoDB."""

    return AsyncMock(spec=ShipmentRepository)


@pytest.fixture
def service(repository: AsyncMock, monkeypatch: pytest.MonkeyPatch) -> ShipmentService:
    """Build the system under test with a mocked repository."""

    monkeypatch.setattr(
        Shipment,
        "get_pymongo_collection",
        classmethod(lambda cls: None),
    )
    return ShipmentService(repository=repository)


@pytest.fixture
def persisted_shipment(monkeypatch: pytest.MonkeyPatch) -> Shipment:
    """Return a shipment that behaves like a persisted Beanie document."""

    monkeypatch.setattr(
        Shipment,
        "get_pymongo_collection",
        classmethod(lambda cls: None),
    )
    now = datetime.now(UTC)
    return Shipment(
        id=PydanticObjectId(),
        tracking_number="SHP-2026-0001",
        customer_reference="ORDER-9382",
        origin=Location(country="MX", city="Monterrey"),
        destination=Location(country="US", city="Dallas"),
        status=ShipmentStatus.CREATED,
        carrier="Example Carrier",
        estimated_delivery_at=now + timedelta(days=7),
        created_at=now,
        updated_at=now,
    )


async def test_create_sets_backend_fields_and_calls_repository(
    service: ShipmentService,
    repository: AsyncMock,
    shipment_create: ShipmentCreate,
) -> None:
    repository.get_by_tracking_number.return_value = None

    async def persist(shipment: Shipment) -> Shipment:
        if shipment.id is None:
            shipment.id = PydanticObjectId()
        return shipment

    repository.create.side_effect = persist

    result = await service.create_shipment(shipment_create)

    assert result.tracking_number == "SHP-2026-0001"
    assert result.status is ShipmentStatus.CREATED
    assert result.created_at == result.updated_at
    repository.get_by_tracking_number.assert_awaited_once_with("SHP-2026-0001")
    repository.create.assert_awaited_once()
    persisted = repository.create.await_args.args[0]
    assert len(persisted.pending_events) == 1
    assert persisted.pending_events[0].event.event_type == "shipment.created"
    assert persisted.pending_events[0].event.data["shipment_id"] == result.id


async def test_create_rejects_duplicate_before_insert(
    service: ShipmentService,
    repository: AsyncMock,
    shipment_create: ShipmentCreate,
    persisted_shipment: Shipment,
) -> None:
    repository.get_by_tracking_number.return_value = persisted_shipment

    with pytest.raises(ShipmentAlreadyExistsError):
        await service.create_shipment(shipment_create)

    repository.create.assert_not_awaited()


async def test_create_rejects_past_delivery_date(
    service: ShipmentService,
    repository: AsyncMock,
    shipment_payload: dict[str, object],
) -> None:
    shipment_payload["estimated_delivery_at"] = (
        datetime.now(UTC) - timedelta(days=1)
    ).isoformat()
    repository.get_by_tracking_number.return_value = None

    with pytest.raises(InvalidShipmentDeliveryDateError):
        await service.create_shipment(ShipmentCreate.model_validate(shipment_payload))

    repository.create.assert_not_awaited()


async def test_get_normalizes_tracking_number(
    service: ShipmentService,
    repository: AsyncMock,
    persisted_shipment: Shipment,
) -> None:
    repository.get_by_tracking_number.return_value = persisted_shipment

    result = await service.get_shipment(" shp-2026-0001 ")

    assert result.id == str(persisted_shipment.id)
    repository.get_by_tracking_number.assert_awaited_once_with("SHP-2026-0001")


async def test_list_returns_bounded_page_and_total(
    service: ShipmentService,
    repository: AsyncMock,
    persisted_shipment: Shipment,
) -> None:
    repository.list.return_value = [persisted_shipment]
    repository.count.return_value = 1

    result = await service.list_shipments(
        offset=0,
        limit=20,
        status=ShipmentStatus.CREATED,
    )

    assert len(result.items) == 1
    assert result.pagination.total == 1
    repository.list.assert_awaited_once_with(
        skip=0,
        limit=20,
        status=ShipmentStatus.CREATED,
    )


async def test_update_changes_only_mutable_fields(
    service: ShipmentService,
    repository: AsyncMock,
    persisted_shipment: Shipment,
) -> None:
    repository.get_by_tracking_number.return_value = persisted_shipment
    repository.update.side_effect = lambda shipment: shipment

    result = await service.update_shipment(
        "SHP-2026-0001",
        ShipmentUpdate(carrier="New Carrier"),
    )

    assert result.carrier == "New Carrier"
    assert result.tracking_number == "SHP-2026-0001"
    repository.update.assert_awaited_once_with(persisted_shipment)


async def test_delete_requires_an_existing_shipment(
    service: ShipmentService,
    repository: AsyncMock,
) -> None:
    repository.get_by_tracking_number.return_value = None

    with pytest.raises(ShipmentNotFoundError):
        await service.delete_shipment("MISSING-1")

    repository.delete.assert_not_awaited()
