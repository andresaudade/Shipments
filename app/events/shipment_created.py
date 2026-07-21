"""Shipment-created event factory."""

from app.events.base import IntegrationEvent


SHIPMENT_CREATED_EVENT_TYPE = "shipment.created"


def build_shipment_created_event(
    *,
    shipment_id: str,
    tracking_number: str,
    status: str,
    correlation_id: str,
) -> IntegrationEvent:
    """Build version 1 of the ShipmentCreated integration event."""

    return IntegrationEvent(
        event_type=SHIPMENT_CREATED_EVENT_TYPE,
        event_version=1,
        source="logistics-api",
        correlation_id=correlation_id,
        data={
            "shipment_id": shipment_id,
            "tracking_number": tracking_number,
            "status": status,
        },
    )
