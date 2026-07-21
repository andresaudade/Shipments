"""Shipment API request and response contracts."""

import re
from datetime import UTC, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.shipment import ShipmentStatus


TRACKING_NUMBER_PATTERN = re.compile(r"^[A-Z0-9_-]+$")
COUNTRY_CODE_PATTERN = re.compile(r"^[A-Z]{2}$")


def normalize_tracking_number(value: str) -> str:
    """Normalize a tracking number to its canonical representation."""

    return value.strip().upper()


class LocationSchema(BaseModel):
    """Validated API representation of a location."""

    model_config = ConfigDict(extra="forbid")

    country: str = Field(min_length=2, max_length=2)
    city: str = Field(min_length=2, max_length=100)

    @field_validator("country", mode="before")
    @classmethod
    def normalize_country(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("country")
    @classmethod
    def validate_country(cls, value: str) -> str:
        if not COUNTRY_CODE_PATTERN.fullmatch(value):
            raise ValueError("country must be a two-letter code")
        return value

    @field_validator("city", mode="before")
    @classmethod
    def normalize_city(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ShipmentCreate(BaseModel):
    """Fields accepted when creating a shipment."""

    model_config = ConfigDict(extra="forbid")

    tracking_number: str = Field(min_length=3, max_length=50)
    customer_reference: str | None = Field(default=None, min_length=1, max_length=100)
    origin: LocationSchema
    destination: LocationSchema
    carrier: str | None = Field(default=None, min_length=1, max_length=100)
    estimated_delivery_at: datetime | None = None

    @field_validator("tracking_number", mode="before")
    @classmethod
    def normalize_tracking(cls, value: object) -> object:
        return normalize_tracking_number(value) if isinstance(value, str) else value

    @field_validator("tracking_number")
    @classmethod
    def validate_tracking(cls, value: str) -> str:
        if not TRACKING_NUMBER_PATTERN.fullmatch(value):
            raise ValueError(
                "tracking_number may contain only letters, numbers, hyphens and underscores"
            )
        return value

    @field_validator("customer_reference", "carrier", mode="before")
    @classmethod
    def strip_optional_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("estimated_delivery_at")
    @classmethod
    def validate_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("estimated_delivery_at must include a timezone")
        return value


class ShipmentUpdate(BaseModel):
    """Mutable shipment fields accepted by PATCH."""

    model_config = ConfigDict(extra="forbid")

    customer_reference: str | None = Field(default=None, min_length=1, max_length=100)
    carrier: str | None = Field(default=None, min_length=1, max_length=100)
    estimated_delivery_at: datetime | None = None

    @field_validator("customer_reference", "carrier", mode="before")
    @classmethod
    def strip_optional_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("estimated_delivery_at")
    @classmethod
    def validate_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("estimated_delivery_at must include a timezone")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class ShipmentResponse(BaseModel):
    """Shipment data exposed by the API."""

    id: str
    tracking_number: str
    customer_reference: str | None
    origin: LocationSchema
    destination: LocationSchema
    status: ShipmentStatus
    carrier: str | None
    estimated_delivery_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PaginationMetadata(BaseModel):
    """Metadata for an offset-based page."""

    offset: int
    limit: int
    total: int


class ShipmentListResponse(BaseModel):
    """Paginated shipment response."""

    items: list[ShipmentResponse]
    pagination: PaginationMetadata
