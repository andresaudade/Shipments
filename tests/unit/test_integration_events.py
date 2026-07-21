"""Unit tests for versioned integration event contracts."""

import pytest

from app.events.base import IntegrationEvent
from app.events.shipment_created import build_shipment_created_event


pytestmark = pytest.mark.unit


def test_shipment_created_round_trips_through_json() -> None:
    event = build_shipment_created_event(
        shipment_id="shipment-123",
        tracking_number="SHP-2026-0001",
        status="created",
        correlation_id="request-123",
    )

    restored = IntegrationEvent.model_validate_json(event.model_dump_json())

    assert restored == event
    assert restored.event_type == "shipment.created"
    assert restored.event_version == 1
    assert restored.correlation_id == "request-123"
