"""Unit tests for shipment API contracts."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from app.schemas.shipment import ShipmentCreate, ShipmentUpdate


pytestmark = pytest.mark.unit


def test_create_normalizes_tracking_country_and_city(
    shipment_payload: dict[str, object],
) -> None:
    shipment = ShipmentCreate.model_validate(shipment_payload)

    assert shipment.tracking_number == "SHP-2026-0001"
    assert shipment.origin.country == "MX"
    assert shipment.origin.city == "Monterrey"


def test_create_rejects_invalid_tracking_number(
    shipment_payload: dict[str, object],
) -> None:
    shipment_payload["tracking_number"] = "shipment number !!!"

    with pytest.raises(ValidationError):
        ShipmentCreate.model_validate(shipment_payload)


def test_create_rejects_naive_estimated_delivery(
    shipment_payload: dict[str, object],
) -> None:
    shipment_payload["estimated_delivery_at"] = datetime(2026, 7, 28, 18)

    with pytest.raises(ValidationError):
        ShipmentCreate.model_validate(shipment_payload)


def test_update_rejects_an_empty_patch() -> None:
    with pytest.raises(ValidationError):
        ShipmentUpdate.model_validate({})


def test_update_rejects_immutable_fields() -> None:
    with pytest.raises(ValidationError):
        ShipmentUpdate.model_validate({"tracking_number": "NEW-TRACKING"})
