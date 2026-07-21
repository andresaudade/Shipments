"""Unit tests for the MongoDB-to-Azure outbox relay."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from beanie import PydanticObjectId

from app.events.shipment_created import build_shipment_created_event
from app.models.outbox import PendingOutboxEvent
from app.models.shipment import Location, Shipment, ShipmentStatus
from app.repositories.shipment_repository import ShipmentRepository
from app.workers.outbox_worker import OutboxWorker


pytestmark = pytest.mark.unit


@pytest.fixture
def shipment_with_pending_event(monkeypatch: pytest.MonkeyPatch) -> Shipment:
    monkeypatch.setattr(
        Shipment,
        "get_pymongo_collection",
        classmethod(lambda cls: None),
    )
    shipment_id = PydanticObjectId()
    now = datetime.now(UTC)
    event = build_shipment_created_event(
        shipment_id=str(shipment_id),
        tracking_number="SHP-2026-0001",
        status="created",
        correlation_id="request-123",
    )
    return Shipment(
        id=shipment_id,
        tracking_number="SHP-2026-0001",
        origin=Location(country="MX", city="Monterrey"),
        destination=Location(country="US", city="Dallas"),
        status=ShipmentStatus.CREATED,
        created_at=now,
        updated_at=now,
        pending_events=[PendingOutboxEvent(event=event)],
    )


async def test_worker_acknowledges_only_after_publish(
    shipment_with_pending_event: Shipment,
) -> None:
    repository = AsyncMock(spec=ShipmentRepository)
    publisher = AsyncMock()
    repository.list_with_pending_events.return_value = [shipment_with_pending_event]
    worker = OutboxWorker(repository=repository, publisher=publisher, batch_size=20)

    published_count = await worker.run_once()

    event = shipment_with_pending_event.pending_events[0].event
    assert published_count == 1
    publisher.publish.assert_awaited_once_with(event)
    repository.mark_event_published.assert_awaited_once_with(
        shipment_id=shipment_with_pending_event.id,
        event_id=event.event_id,
    )
    repository.record_event_attempt.assert_not_awaited()


async def test_worker_leaves_event_pending_when_azure_fails(
    shipment_with_pending_event: Shipment,
) -> None:
    repository = AsyncMock(spec=ShipmentRepository)
    publisher = AsyncMock()
    publisher.publish.side_effect = RuntimeError("Azure unavailable")
    repository.list_with_pending_events.return_value = [shipment_with_pending_event]
    worker = OutboxWorker(repository=repository, publisher=publisher, batch_size=20)

    published_count = await worker.run_once()

    event = shipment_with_pending_event.pending_events[0].event
    assert published_count == 0
    repository.mark_event_published.assert_not_awaited()
    repository.record_event_attempt.assert_awaited_once_with(
        shipment_id=shipment_with_pending_event.id,
        event_id=event.event_id,
    )
