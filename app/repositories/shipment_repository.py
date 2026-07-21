"""Beanie-backed shipment persistence operations."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from beanie import PydanticObjectId
from pymongo.errors import DuplicateKeyError

from app.exceptions.shipment import ShipmentPersistenceConflictError
from app.models.shipment import Shipment, ShipmentStatus


logger = logging.getLogger(__name__)


def _log_mongo_query(operation: str, started_at: float) -> None:
    logger.info(
        "mongo_query",
        extra={
            "database_operation": operation,
            "collection": "shipments",
            "duration_ms": round((perf_counter() - started_at) * 1000, 3),
        },
    )


class ShipmentRepository:
    """Encapsulate MongoDB access for shipments."""

    async def create(self, shipment: Shipment) -> Shipment:
        started_at = perf_counter()
        try:
            return await shipment.insert()
        except DuplicateKeyError as exc:
            raise ShipmentPersistenceConflictError from exc
        finally:
            _log_mongo_query("insert", started_at)

    async def get_by_tracking_number(
        self,
        tracking_number: str,
    ) -> Shipment | None:
        started_at = perf_counter()
        try:
            return await Shipment.find_one(Shipment.tracking_number == tracking_number)
        finally:
            _log_mongo_query("find_one", started_at)

    async def list(
        self,
        *,
        skip: int,
        limit: int,
        status: ShipmentStatus | None = None,
    ) -> list[Shipment]:
        started_at = perf_counter()
        query = Shipment.find(
            Shipment.status == status if status is not None else {}
        )
        try:
            return await query.sort(-Shipment.created_at).skip(skip).limit(limit).to_list()
        finally:
            _log_mongo_query("find_many", started_at)

    async def count(self, *, status: ShipmentStatus | None = None) -> int:
        started_at = perf_counter()
        query = Shipment.find(
            Shipment.status == status if status is not None else {}
        )
        try:
            return await query.count()
        finally:
            _log_mongo_query("count", started_at)

    async def update(self, shipment: Shipment) -> Shipment:
        started_at = perf_counter()
        try:
            return await shipment.save()
        finally:
            _log_mongo_query("replace", started_at)

    async def delete(self, shipment: Shipment) -> None:
        started_at = perf_counter()
        try:
            await shipment.delete()
        finally:
            _log_mongo_query("delete", started_at)

    async def list_with_pending_events(self, *, limit: int) -> list[Shipment]:
        """Return a bounded batch of aggregates containing outbox events."""

        started_at = perf_counter()
        try:
            return await (
                Shipment.find({"pending_events.0": {"$exists": True}})
                .sort(Shipment.created_at)
                .limit(limit)
                .to_list()
            )
        finally:
            _log_mongo_query("find_pending_outbox", started_at)

    async def mark_event_published(
        self,
        *,
        shipment_id: PydanticObjectId,
        event_id: UUID,
    ) -> None:
        """Remove an event only after Azure accepted it."""

        started_at = perf_counter()
        try:
            await Shipment.find_one(Shipment.id == shipment_id).update(
                {
                    "$pull": {
                        "pending_events": {"event.event_id": event_id},
                    }
                }
            )
        finally:
            _log_mongo_query("acknowledge_outbox", started_at)

    async def record_event_attempt(
        self,
        *,
        shipment_id: PydanticObjectId,
        event_id: UUID,
    ) -> None:
        """Record a failed publication attempt without storing error details."""

        started_at = perf_counter()
        try:
            await Shipment.find_one(Shipment.id == shipment_id).update(
                {
                    "$inc": {"pending_events.$[item].attempts": 1},
                    "$set": {
                        "pending_events.$[item].last_attempt_at": datetime.now(UTC),
                    },
                },
                array_filters=[{"item.event.event_id": event_id}],
            )
        finally:
            _log_mongo_query("record_outbox_attempt", started_at)
