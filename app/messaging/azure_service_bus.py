"""Azure Service Bus implementation of the event publisher port."""

import logging
from types import TracebackType

from azure.identity.aio import DefaultAzureCredential
from azure.servicebus import ServiceBusMessage
from azure.servicebus.aio import ServiceBusClient, ServiceBusSender

from app.events.base import IntegrationEvent


logger = logging.getLogger(__name__)


class AzureServiceBusPublisher:
    """Publish versioned events to an Azure Service Bus topic."""

    def __init__(self, *, namespace: str, topic_name: str) -> None:
        if not namespace.strip() or not topic_name.strip():
            raise ValueError("Azure Service Bus namespace and topic are required")
        self.namespace = namespace
        self.topic_name = topic_name
        self._credential: DefaultAzureCredential | None = None
        self._client: ServiceBusClient | None = None
        self._sender: ServiceBusSender | None = None

    async def __aenter__(self) -> "AzureServiceBusPublisher":
        self._credential = DefaultAzureCredential()
        self._client = ServiceBusClient(
            fully_qualified_namespace=self.namespace,
            credential=self._credential,
        )
        self._sender = self._client.get_topic_sender(topic_name=self.topic_name)
        await self._sender.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._sender is not None:
            await self._sender.__aexit__(exc_type, exc_value, traceback)
        if self._client is not None:
            await self._client.close()
        if self._credential is not None:
            await self._credential.close()

    async def publish(self, event: IntegrationEvent) -> None:
        if self._sender is None:
            raise RuntimeError("AzureServiceBusPublisher must be used as a context manager")
        message = ServiceBusMessage(
            event.model_dump_json(),
            message_id=str(event.event_id),
            subject=event.event_type,
            content_type="application/json",
            correlation_id=event.correlation_id,
            application_properties={
                "event_type": event.event_type,
                "event_version": event.event_version,
            },
        )
        await self._sender.send_messages(message)
        logger.info(
            "azure_event_published",
            extra={
                "event_id": str(event.event_id),
                "event_type": event.event_type,
                "event_version": event.event_version,
                "topic": self.topic_name,
            },
        )
