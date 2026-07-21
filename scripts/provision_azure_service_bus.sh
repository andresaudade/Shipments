#!/usr/bin/env bash
set -euo pipefail

: "${AZURE_RESOURCE_GROUP:?Set AZURE_RESOURCE_GROUP}"
: "${AZURE_LOCATION:?Set AZURE_LOCATION}"
: "${AZURE_SERVICE_BUS_NAMESPACE_NAME:?Set AZURE_SERVICE_BUS_NAMESPACE_NAME}"

topic_name="${AZURE_SERVICE_BUS_TOPIC:-logistics-events}"
audit_subscription="${AZURE_SERVICE_BUS_AUDIT_SUBSCRIPTION:-audit}"

az group create \
  --name "$AZURE_RESOURCE_GROUP" \
  --location "$AZURE_LOCATION"

az servicebus namespace create \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name "$AZURE_SERVICE_BUS_NAMESPACE_NAME" \
  --location "$AZURE_LOCATION" \
  --sku Standard \
  --minimum-tls-version 1.2

az servicebus topic create \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --namespace-name "$AZURE_SERVICE_BUS_NAMESPACE_NAME" \
  --name "$topic_name" \
  --enable-duplicate-detection true \
  --duplicate-detection-history-time-window P1D

az servicebus topic subscription create \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --namespace-name "$AZURE_SERVICE_BUS_NAMESPACE_NAME" \
  --topic-name "$topic_name" \
  --name "$audit_subscription" \
  --max-delivery-count 10 \
  --enable-dead-lettering-on-message-expiration true

namespace_id="$(az servicebus namespace show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name "$AZURE_SERVICE_BUS_NAMESPACE_NAME" \
  --query id \
  --output tsv)"
principal_id="$(az ad signed-in-user show --query id --output tsv)"

az role assignment create \
  --assignee-object-id "$principal_id" \
  --assignee-principal-type User \
  --role "Azure Service Bus Data Sender" \
  --scope "$namespace_id"

az role assignment create \
  --assignee-object-id "$principal_id" \
  --assignee-principal-type User \
  --role "Azure Service Bus Data Receiver" \
  --scope "$namespace_id"
