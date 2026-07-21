"""Outbox event embedded atomically in an aggregate document."""

from datetime import datetime

from pydantic import BaseModel

from app.events.base import IntegrationEvent


class PendingOutboxEvent(BaseModel):
    """An integration event waiting to be published."""

    event: IntegrationEvent
    attempts: int = 0
    last_attempt_at: datetime | None = None
