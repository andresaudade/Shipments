"""Shipment persistence document."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from beanie import Document, Indexed
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.models.outbox import PendingOutboxEvent


class ShipmentStatus(StrEnum):
    """Supported shipment lifecycle states."""

    CREATED = "created"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Location(BaseModel):
    """Location embedded in a shipment document."""

    country: str
    city: str


class Shipment(Document):
    """A logistics shipment stored in MongoDB."""

    tracking_number: Annotated[str, Indexed(unique=True)]
    customer_reference: str | None = None
    origin: Location
    destination: Location
    status: ShipmentStatus = ShipmentStatus.CREATED
    carrier: str | None = None
    estimated_delivery_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    pending_events: list[PendingOutboxEvent] = Field(default_factory=list)

    class Settings:
        name = "shipments"
        indexes = [
            IndexModel([("status", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
            IndexModel([("pending_events.event.event_id", ASCENDING)]),
        ]
