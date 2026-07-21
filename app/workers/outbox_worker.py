"""Publish pending MongoDB outbox events to Azure Service Bus."""

import asyncio
import logging

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.database import initialize_database
from app.messaging.azure_service_bus import AzureServiceBusPublisher
from app.messaging.publisher import EventPublisher
from app.repositories.shipment_repository import ShipmentRepository


logger = logging.getLogger(__name__)


class OutboxWorker:
    """Reliably relay embedded outbox events to a message broker."""

    def __init__(
        self,
        *,
        repository: ShipmentRepository,
        publisher: EventPublisher,
        batch_size: int,
    ) -> None:
        self.repository = repository
        self.publisher = publisher
        self.batch_size = batch_size

    async def run_once(self) -> int:
        """Publish one bounded batch and return the successful event count."""

        shipments = await self.repository.list_with_pending_events(
            limit=self.batch_size
        )
        published_count = 0
        for shipment in shipments:
            if shipment.id is None:
                continue
            for pending in shipment.pending_events:
                try:
                    await self.publisher.publish(pending.event)
                except Exception:
                    await self.repository.record_event_attempt(
                        shipment_id=shipment.id,
                        event_id=pending.event.event_id,
                    )
                    logger.exception(
                        "outbox_publish_failed",
                        extra={
                            "event_id": str(pending.event.event_id),
                            "event_type": pending.event.event_type,
                        },
                    )
                    continue

                await self.repository.mark_event_published(
                    shipment_id=shipment.id,
                    event_id=pending.event.event_id,
                )
                published_count += 1
        return published_count

    async def run_forever(self, *, poll_interval_seconds: float) -> None:
        """Poll continuously until the process is cancelled."""

        logger.info("outbox_worker_started")
        while True:
            published_count = await self.run_once()
            if published_count:
                logger.info(
                    "outbox_batch_published",
                    extra={"published_count": published_count},
                )
            await asyncio.sleep(poll_interval_seconds)


async def run(settings: Settings) -> None:
    """Initialize infrastructure and run the Azure outbox relay."""

    if settings.azure_service_bus_namespace is None:
        raise RuntimeError("AZURE_SERVICE_BUS_NAMESPACE is required")
    mongodb_client = await initialize_database(settings)
    try:
        async with AzureServiceBusPublisher(
            namespace=settings.azure_service_bus_namespace,
            topic_name=settings.azure_service_bus_topic,
        ) as publisher:
            worker = OutboxWorker(
                repository=ShipmentRepository(),
                publisher=publisher,
                batch_size=settings.outbox_batch_size,
            )
            await worker.run_forever(
                poll_interval_seconds=settings.outbox_poll_interval_seconds
            )
    finally:
        await mongodb_client.close()


def main() -> None:
    """CLI entry point for ``python -m app.workers.outbox_worker``."""

    settings = get_settings()
    configure_logging(settings.log_level)
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
