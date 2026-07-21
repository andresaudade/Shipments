"""Consume ShipmentCreated events from the Azure audit subscription."""

import asyncio
import logging

from azure.identity.aio import DefaultAzureCredential
from azure.servicebus.aio import ServiceBusClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.events.base import IntegrationEvent


logger = logging.getLogger(__name__)


async def consume(settings: Settings) -> None:
    """Receive, validate and settle audit events continuously."""

    if settings.azure_service_bus_namespace is None:
        raise RuntimeError("AZURE_SERVICE_BUS_NAMESPACE is required")
    credential = DefaultAzureCredential()
    client = ServiceBusClient(
        fully_qualified_namespace=settings.azure_service_bus_namespace,
        credential=credential,
    )
    try:
        async with client:
            receiver = client.get_subscription_receiver(
                topic_name=settings.azure_service_bus_topic,
                subscription_name=settings.azure_service_bus_audit_subscription,
                max_wait_time=5,
            )
            async with receiver:
                logger.info(
                    "audit_consumer_started",
                    extra={
                        "topic": settings.azure_service_bus_topic,
                        "subscription": (
                            settings.azure_service_bus_audit_subscription
                        ),
                    },
                )
                while True:
                    messages = await receiver.receive_messages(
                        max_message_count=10,
                        max_wait_time=5,
                    )
                    for message in messages:
                        try:
                            event = IntegrationEvent.model_validate_json(str(message))
                        except ValidationError:
                            await receiver.dead_letter_message(
                                message,
                                reason="INVALID_EVENT_CONTRACT",
                                error_description="Message did not match IntegrationEvent",
                            )
                            logger.warning("invalid_event_dead_lettered")
                            continue

                        logger.info(
                            "audit_event_received",
                            extra={
                                "event_id": str(event.event_id),
                                "event_type": event.event_type,
                                "event_version": event.event_version,
                                "correlation_id": event.correlation_id,
                            },
                        )
                        await receiver.complete_message(message)
    finally:
        await client.close()
        await credential.close()


def main() -> None:
    """CLI entry point for ``python -m app.workers.audit_consumer``."""

    settings = get_settings()
    configure_logging(settings.log_level)
    asyncio.run(consume(settings))


if __name__ == "__main__":
    main()
