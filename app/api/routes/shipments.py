"""Shipment HTTP endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.dependencies.shipment import get_shipment_service
from app.models.shipment import ShipmentStatus
from app.schemas.error import ErrorResponse
from app.schemas.shipment import (
    ShipmentCreate,
    ShipmentListResponse,
    ShipmentResponse,
    ShipmentUpdate,
)
from app.services.shipment_service import ShipmentService


router = APIRouter(prefix="/shipments", tags=["Shipments"])
ShipmentServiceDependency = Annotated[
    ShipmentService,
    Depends(get_shipment_service),
]
TrackingNumber = Annotated[
    str,
    Path(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_-]+$"),
]


@router.post(
    "",
    response_model=ShipmentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}},
)
async def create_shipment(
    payload: ShipmentCreate,
    service: ShipmentServiceDependency,
) -> ShipmentResponse:
    return await service.create_shipment(payload)


@router.get("", response_model=ShipmentListResponse)
async def list_shipments(
    service: ShipmentServiceDependency,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    shipment_status: Annotated[ShipmentStatus | None, Query(alias="status")] = None,
) -> ShipmentListResponse:
    return await service.list_shipments(
        offset=offset,
        limit=limit,
        status=shipment_status,
    )


@router.get(
    "/{tracking_number}",
    response_model=ShipmentResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_shipment(
    tracking_number: TrackingNumber,
    service: ShipmentServiceDependency,
) -> ShipmentResponse:
    return await service.get_shipment(tracking_number)


@router.patch(
    "/{tracking_number}",
    response_model=ShipmentResponse,
    responses={404: {"model": ErrorResponse}},
)
async def update_shipment(
    tracking_number: TrackingNumber,
    payload: ShipmentUpdate,
    service: ShipmentServiceDependency,
) -> ShipmentResponse:
    return await service.update_shipment(tracking_number, payload)


@router.delete(
    "/{tracking_number}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
)
async def delete_shipment(
    tracking_number: TrackingNumber,
    service: ShipmentServiceDependency,
) -> Response:
    await service.delete_shipment(tracking_number)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
