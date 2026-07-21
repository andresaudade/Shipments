"""Translate domain errors into stable HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.exceptions.shipment import (
    InvalidShipmentDeliveryDateError,
    ShipmentAlreadyExistsError,
    ShipmentNotFoundError,
)


def register_error_handlers(app: FastAPI) -> None:
    """Register all application exception handlers."""

    @app.exception_handler(ShipmentNotFoundError)
    async def shipment_not_found_handler(
        request: Request,
        exc: ShipmentNotFoundError,
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": {
                    "code": "SHIPMENT_NOT_FOUND",
                    "message": "The requested shipment does not exist.",
                }
            },
        )

    @app.exception_handler(ShipmentAlreadyExistsError)
    async def shipment_already_exists_handler(
        request: Request,
        exc: ShipmentAlreadyExistsError,
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "error": {
                    "code": "SHIPMENT_ALREADY_EXISTS",
                    "message": "A shipment with this tracking number already exists.",
                }
            },
        )

    @app.exception_handler(InvalidShipmentDeliveryDateError)
    async def invalid_delivery_date_handler(
        request: Request,
        exc: InvalidShipmentDeliveryDateError,
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "INVALID_ESTIMATED_DELIVERY_DATE",
                    "message": (
                        "The estimated delivery date must be after shipment creation."
                    ),
                }
            },
        )
