"""Message publisher port used by application workers."""

from typing import Protocol

from app.events.base import IntegrationEvent


class EventPublisher(Protocol):
    """Publish integration events without exposing a broker SDK."""

    async def publish(self, event: IntegrationEvent) -> None:
        """Publish one event, returning only after broker acceptance."""

        ...
