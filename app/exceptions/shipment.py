"""Shipment domain exceptions."""


class ShipmentError(Exception):
    """Base exception for shipment use cases."""


class ShipmentNotFoundError(ShipmentError):
    """Raised when a shipment does not exist."""


class ShipmentAlreadyExistsError(ShipmentError):
    """Raised when a tracking number is already registered."""


class InvalidShipmentStatusTransitionError(ShipmentError):
    """Raised when a requested status transition is not permitted."""


class InvalidShipmentDeliveryDateError(ShipmentError):
    """Raised when an estimated delivery date precedes shipment creation."""


class ShipmentPersistenceConflictError(Exception):
    """Raised when MongoDB rejects a shipment uniqueness constraint."""
