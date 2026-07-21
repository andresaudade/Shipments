"""Standard API error response contracts."""

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Machine-readable and human-readable error information."""

    code: str
    message: str


class ErrorResponse(BaseModel):
    """Standard API error envelope."""

    error: ErrorDetail
