# Azure Service Bus and the outbox worker

## Why the outbox exists

Creating a shipment and publishing an event are two separate operations. If the
API writes MongoDB and Azure is unavailable immediately afterward, publishing
directly from the request would lose the event.

This project embeds a pending event in the new Shipment document. MongoDB stores
both with one atomic insert. The API can then respond without waiting for Azure.

The outbox worker continuously performs this loop:

1. Read a bounded batch of Shipments with pending events.
2. Publish each event to the `logistics-events` Azure Service Bus topic.
3. Remove the pending event only after Azure accepts the message.
4. Record a failed attempt and leave the event pending when publishing fails.

Delivery is **at least once**. If Azure accepts a message but the worker stops
before MongoDB removes it, the worker sends it again. The Azure topic therefore
uses duplicate detection and the event ID as the Service Bus message ID.
Consumers must also process `event_id` idempotently.

## Azure resources

Install Azure CLI, authenticate, and export the provisioning values:

```bash
az login
export AZURE_RESOURCE_GROUP=logistics-mvp
export AZURE_LOCATION=eastus
export AZURE_SERVICE_BUS_NAMESPACE_NAME=<globally-unique-name>
./scripts/provision_azure_service_bus.sh
```

The script creates a Standard namespace, the `logistics-events` topic with
duplicate detection, the `audit` subscription, and sender/receiver RBAC roles
for the signed-in Azure user.

Create `.env` from `.env.example` and set the fully qualified namespace:

```env
AZURE_SERVICE_BUS_NAMESPACE=<name>.servicebus.windows.net
AZURE_SERVICE_BUS_TOPIC=logistics-events
AZURE_SERVICE_BUS_AUDIT_SUBSCRIPTION=audit
```

## Run the components

Run each component in a separate terminal:

```bash
.venv/bin/uvicorn app.main:app --reload
.venv/bin/python -m app.workers.outbox_worker
.venv/bin/python -m app.workers.audit_consumer
```

After `POST /api/v1/shipments`, the API stores `shipment.created`; the outbox
worker sends it to Azure; and the audit consumer receives and completes it.
Invalid event contracts are moved explicitly to the subscription dead-letter
queue. Messages that repeatedly fail delivery also reach the DLQ according to
the subscription's maximum delivery count.
