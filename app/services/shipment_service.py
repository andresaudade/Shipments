"""Shipment business use cases."""

import logging
from datetime import UTC, datetime

from beanie import PydanticObjectId

from app.core.logging import request_id_context
from app.events.shipment_created import build_shipment_created_event
from app.exceptions.shipment import (
    InvalidShipmentDeliveryDateError,
    ShipmentAlreadyExistsError,
    ShipmentNotFoundError,
    ShipmentPersistenceConflictError,
)
from app.models.outbox import PendingOutboxEvent
from app.models.shipment import Location, Shipment, ShipmentStatus
from app.repositories.shipment_repository import ShipmentRepository
from app.schemas.shipment import (
    LocationSchema,
    PaginationMetadata,
    ShipmentCreate,
    ShipmentListResponse,
    ShipmentResponse,
    ShipmentUpdate,
    normalize_tracking_number,
)


logger = logging.getLogger(__name__)


class ShipmentService:
    """Coordinate shipment rules and persistence."""

    def __init__(self, repository: ShipmentRepository) -> None:
        self.repository = repository

    async def create_shipment(self, data: ShipmentCreate) -> ShipmentResponse:
        tracking_number = normalize_tracking_number(data.tracking_number)
        if await self.repository.get_by_tracking_number(tracking_number) is not None:
            raise ShipmentAlreadyExistsError

        now = datetime.now(UTC)
        self._validate_estimated_delivery(data.estimated_delivery_at, now)
        shipment_id = PydanticObjectId()
        correlation_id = request_id_context.get() or str(shipment_id)
        event = build_shipment_created_event(
            shipment_id=str(shipment_id),
            tracking_number=tracking_number,
            status=ShipmentStatus.CREATED.value,
            correlation_id=correlation_id,
        )
        shipment = Shipment(
            id=shipment_id,
            tracking_number=tracking_number,
            customer_reference=data.customer_reference,
            origin=Location(**data.origin.model_dump()),
            destination=Location(**data.destination.model_dump()),
            status=ShipmentStatus.CREATED,
            carrier=data.carrier,
            estimated_delivery_at=data.estimated_delivery_at,
            created_at=now,
            updated_at=now,
            pending_events=[PendingOutboxEvent(event=event)],
        )
        try:
            created = await self.repository.create(shipment)
        except ShipmentPersistenceConflictError as exc:
            raise ShipmentAlreadyExistsError from exc
        logger.info(
            "shipment_created",
            extra={
                "shipment_id": str(created.id),
                "shipment_status": created.status.value,
            },
        )
        return self._to_response(created)

    async def get_shipment(self, tracking_number: str) -> ShipmentResponse:
        shipment = await self._get_existing(tracking_number)
        return self._to_response(shipment)

    async def list_shipments(
        self,
        *,
        offset: int,
        limit: int,
        status: ShipmentStatus | None,
    ) -> ShipmentListResponse:
        shipments = await self.repository.list(
            skip=offset,
            limit=limit,
            status=status,
        )
        total = await self.repository.count(status=status)
        return ShipmentListResponse(
            items=[self._to_response(shipment) for shipment in shipments],
            pagination=PaginationMetadata(
                offset=offset,
                limit=limit,
                total=total,
            ),
        )

    async def update_shipment(
        self,
        tracking_number: str,
        data: ShipmentUpdate,
    ) -> ShipmentResponse:
        shipment = await self._get_existing(tracking_number)
        changes = data.model_dump(exclude_unset=True)
        if "estimated_delivery_at" in changes:
            self._validate_estimated_delivery(
                changes["estimated_delivery_at"], shipment.created_at
            )
        for field_name, value in changes.items():
            setattr(shipment, field_name, value)
        shipment.updated_at = datetime.now(UTC)
        updated = await self.repository.update(shipment)
        return self._to_response(updated)

    async def delete_shipment(self, tracking_number: str) -> None:
        shipment = await self._get_existing(tracking_number)
        await self.repository.delete(shipment)

    async def _get_existing(self, tracking_number: str) -> Shipment:
        normalized = normalize_tracking_number(tracking_number)
        shipment = await self.repository.get_by_tracking_number(normalized)
        if shipment is None:
            raise ShipmentNotFoundError
        return shipment

    @staticmethod
    def _validate_estimated_delivery(
        estimated_delivery_at: datetime | None,
        earliest: datetime,
    ) -> None:
        if estimated_delivery_at is not None and estimated_delivery_at <= earliest:
            raise InvalidShipmentDeliveryDateError

    @staticmethod
    def _to_response(shipment: Shipment) -> ShipmentResponse:
        if shipment.id is None:
            raise RuntimeError("persisted shipment has no identifier")
        return ShipmentResponse(
            id=str(shipment.id),
            tracking_number=shipment.tracking_number,
            customer_reference=shipment.customer_reference,
            origin=LocationSchema.model_validate(shipment.origin.model_dump()),
            destination=LocationSchema.model_validate(shipment.destination.model_dump()),
            status=shipment.status,
            carrier=shipment.carrier,
            estimated_delivery_at=shipment.estimated_delivery_at,
            created_at=shipment.created_at,
            updated_at=shipment.updated_at,
        )
