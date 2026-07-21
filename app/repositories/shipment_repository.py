"""Beanie-backed shipment persistence operations."""

from pymongo.errors import DuplicateKeyError

from app.exceptions.shipment import ShipmentPersistenceConflictError
from app.models.shipment import Shipment, ShipmentStatus


class ShipmentRepository:
    """Encapsulate MongoDB access for shipments."""

    async def create(self, shipment: Shipment) -> Shipment:
        try:
            return await shipment.insert()
        except DuplicateKeyError as exc:
            raise ShipmentPersistenceConflictError from exc

    async def get_by_tracking_number(
        self,
        tracking_number: str,
    ) -> Shipment | None:
        return await Shipment.find_one(Shipment.tracking_number == tracking_number)

    async def list(
        self,
        *,
        skip: int,
        limit: int,
        status: ShipmentStatus | None = None,
    ) -> list[Shipment]:
        query = Shipment.find(
            Shipment.status == status if status is not None else {}
        )
        return await query.sort(-Shipment.created_at).skip(skip).limit(limit).to_list()

    async def count(self, *, status: ShipmentStatus | None = None) -> int:
        query = Shipment.find(
            Shipment.status == status if status is not None else {}
        )
        return await query.count()

    async def update(self, shipment: Shipment) -> Shipment:
        return await shipment.save()

    async def delete(self, shipment: Shipment) -> None:
        await shipment.delete()
