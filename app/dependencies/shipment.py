"""Shipment dependency providers."""

from app.repositories.shipment_repository import ShipmentRepository
from app.services.shipment_service import ShipmentService


def get_shipment_service() -> ShipmentService:
    """Build a shipment service for the current request."""

    return ShipmentService(repository=ShipmentRepository())
