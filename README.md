# Logistics Integration API

Backend logístico orientado a producción construido con FastAPI, MongoDB,
Beanie y Azure Service Bus. El proyecto demuestra Clean Architecture,
validación con Pydantic, pruebas automatizadas, observabilidad estructurada y
comunicación Event Driven mediante un Outbox Worker.

## Capacidades

- CRUD asíncrono de embarques (`Shipment`).
- Validación estricta de contratos de entrada y salida.
- Persistencia con MongoDB y Beanie.
- Paginación y filtros controlados.
- Errores de dominio traducidos a respuestas HTTP estables.
- Logs JSON con `request_id` y tiempos de respuesta.
- Evento versionado `shipment.created`.
- Publicación asíncrona en un topic de Azure Service Bus.
- Consumidor de auditoría mediante una subscription independiente.
- Patrón Outbox con entrega al menos una vez.
- Unit tests, mocks, fixtures e integration tests con pytest.

## Arquitectura

El flujo HTTP respeta esta dirección de dependencias:

```text
Route
  → Schema
    → ShipmentService
      → ShipmentRepository
        → Beanie Document
          → MongoDB
```

Las rutas no contienen reglas de negocio ni consultan MongoDB directamente.

El flujo Event Driven es:

```text
POST /api/v1/shipments
          │
          ▼
Shipment + shipment.created
se guardan atómicamente en MongoDB
          │
          ▼
     Outbox Worker
          │
          ▼
Azure Service Bus Topic: logistics-events
          │
     ┌────┴──────────────┐
     ▼                   ▼
 subscription: audit    subscription: order-processing
     │                   │
     ▼                   ▼
Audit Consumer       Futuro worker de negocio
```

El productor publica una sola vez en el topic. Azure entrega una copia a cada
subscription, por lo que pueden agregarse consumidores para SAP, Carrier,
auditoría u otros sistemas sin modificar el productor.

## Estructura

```text
app/
├── api/                 # Rutas, middleware y exception handlers
├── core/                # Configuración y logging
├── db/                  # Inicialización MongoDB/Beanie
├── dependencies/        # Inyección de servicios
├── events/              # Contratos de eventos versionados
├── exceptions/          # Errores de dominio
├── integrations/        # Adaptadores externos futuros
├── messaging/           # Puerto EventPublisher y adaptador Azure
├── models/              # Documentos Beanie y Outbox embebido
├── repositories/        # Operaciones de persistencia
├── schemas/             # Contratos Pydantic de API
├── services/            # Casos de uso y reglas de negocio
└── workers/             # Outbox Worker y consumidores

tests/
├── unit/
└── integration/
```

## Requisitos

- Python 3.12 o superior.
- MongoDB 8 o compatible.
- Docker y Docker Compose para desarrollo local.
- Una suscripción de Azure para la integración real.
- Azure CLI para aprovisionar recursos y autenticarse localmente.

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Crear la configuración local:

```bash
cp .env.example .env
```

`.env` está ignorado por Git. Nunca deben versionarse contraseñas, connection
strings, tokens ni credenciales reales.

## Configuración

Variables principales:

```env
MONGODB_ROOT_USERNAME=<usuario-local>
MONGODB_ROOT_PASSWORD=<password-local>
MONGODB_URI=mongodb://<usuario>:<password>@localhost:27017/?authSource=admin
MONGODB_DATABASE=logistics

LOG_LEVEL=INFO

AZURE_SERVICE_BUS_NAMESPACE=<namespace>.servicebus.windows.net
AZURE_SERVICE_BUS_TOPIC=logistics-events
AZURE_SERVICE_BUS_AUDIT_SUBSCRIPTION=audit

OUTBOX_POLL_INTERVAL_SECONDS=2
OUTBOX_BATCH_SIZE=20
```

`AZURE_SERVICE_BUS_NAMESPACE` debe ser el hostname completo, sin `https://` ni
puerto:

```text
logistics-events-mvp.servicebus.windows.net
```

### Autenticación de Azure

El proyecto usa `DefaultAzureCredential`; no almacena la contraseña de Azure.
En desarrollo utiliza la sesión de Azure CLI:

```bash
az login
az account show
```

La identidad necesita estos roles sobre el namespace:

- `Azure Service Bus Data Sender` para el Outbox Worker.
- `Azure Service Bus Data Receiver` para los consumidores.

En un despliegue de Azure debe utilizarse Managed Identity con los mismos roles,
sin connection strings ni secretos dentro de la aplicación.

## MongoDB local

Configurar primero en `.env` las variables `MONGODB_ROOT_USERNAME` y
`MONGODB_ROOT_PASSWORD`, y después ejecutar:

```bash
docker compose up -d mongodb
docker compose ps
```

Las credenciales de MongoDB se establecen al crear el volumen por primera vez.
Modificar las variables posteriormente no cambia los usuarios de un volumen ya
existente.

## Aprovisionar Azure Service Bus

Para crear un ambiente nuevo:

```bash
az login

export AZURE_RESOURCE_GROUP=rg-logistics-mvp
export AZURE_LOCATION=eastus
export AZURE_SERVICE_BUS_NAMESPACE_NAME=<nombre-globalmente-unico>
export AZURE_SERVICE_BUS_TOPIC=logistics-events
export AZURE_SERVICE_BUS_AUDIT_SUBSCRIPTION=audit

./scripts/provision_azure_service_bus.sh
```

El script crea:

- Namespace Standard.
- Topic `logistics-events`.
- Duplicate detection para tolerar reenvíos del Outbox.
- Subscription `audit` con DLQ.
- Roles Data Sender y Data Receiver para el usuario autenticado.

## Ejecutar el sistema

Cada componente es un proceso independiente.

Terminal 1, API:

```bash
.venv/bin/uvicorn app.main:app --reload
```

Documentación interactiva:

- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- Health check: <http://localhost:8000/api/v1/health>

Terminal 2, publicación MongoDB → Azure:

```bash
.venv/bin/python -m app.workers.outbox_worker
```

Terminal 3, consumidor Azure → Auditoría:

```bash
.venv/bin/python -m app.workers.audit_consumer
```

## Ejecutar con Docker

La misma imagen se reutiliza para la API y los workers. Dentro de la red de
Compose, MongoDB se resuelve mediante `mongodb:27017`; `localhost` dentro del
contenedor apuntaría al propio contenedor de la aplicación.

La imagen instala únicamente `requirements-runtime.txt`; las dependencias de
pruebas y desarrollo no se incluyen en producción.

Construir y levantar MongoDB con la API:

```bash
docker compose up -d --build mongodb api
docker compose ps
```

Consultar logs:

```bash
docker compose logs -f api
```

Levantar también los workers:

```bash
docker compose --profile workers up -d --build
docker compose logs -f outbox-worker audit-consumer
```

`DefaultAzureCredential` no puede utilizar automáticamente la sesión `az login`
del host desde dentro del contenedor. Para workers locales en Docker se deben
definir `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` y `AZURE_CLIENT_SECRET` de una
identidad con mínimo privilegio. En Azure se deben omitir esos secretos y usar
Managed Identity.

Detener los servicios sin eliminar MongoDB:

```bash
docker compose --profile workers stop
```

Eliminar contenedores conservando el volumen:

```bash
docker compose --profile workers down
```

No usar `docker compose down -v` salvo que se quiera eliminar toda la información
local de MongoDB.

## API de Shipments

| Método | Endpoint | Descripción |
|---|---|---|
| `POST` | `/api/v1/shipments` | Crear un Shipment |
| `GET` | `/api/v1/shipments/{tracking_number}` | Consultar por tracking |
| `GET` | `/api/v1/shipments` | Listar con paginación y filtro |
| `PATCH` | `/api/v1/shipments/{tracking_number}` | Actualizar campos permitidos |
| `DELETE` | `/api/v1/shipments/{tracking_number}` | Eliminar físicamente |

El listado soporta:

```http
GET /api/v1/shipments?offset=0&limit=20&status=in_transit
```

Crear un Shipment:

```bash
curl -i \
  -X POST http://localhost:8000/api/v1/shipments \
  -H 'Content-Type: application/json' \
  -d '{
    "tracking_number": "SHP-2026-0001",
    "customer_reference": "ORDER-9382",
    "origin": {
      "country": "MX",
      "city": "Monterrey"
    },
    "destination": {
      "country": "US",
      "city": "Dallas"
    },
    "carrier": "Example Carrier",
    "estimated_delivery_at": "2026-08-01T18:00:00Z"
  }'
```

El backend normaliza el tracking a mayúsculas, valida países de dos letras,
rechaza fechas sin zona horaria y asigna inicialmente `status=created`.

`PATCH` permite modificar únicamente:

- `customer_reference`
- `carrier`
- `estimated_delivery_at`

El tracking, timestamps y estado no pueden modificarse mediante ese endpoint.

## Contrato del evento

Los eventos comparten un envelope versionado:

```json
{
  "event_id": "13b68003-d8b9-4d7c-a4c2-22e939a0d4dc",
  "event_type": "shipment.created",
  "event_version": 1,
  "occurred_at": "2026-07-22T03:00:00Z",
  "source": "logistics-api",
  "correlation_id": "request-id",
  "data": {
    "shipment_id": "...",
    "tracking_number": "SHP-2026-0001",
    "status": "created"
  }
}
```

En Azure, `event_id` se utiliza también como `MessageId`.

## Cómo funciona el Outbox

El Shipment y `shipment.created` se insertan en un solo documento MongoDB. Esto
evita guardar el Shipment y perder el evento si Azure está temporalmente caído.

El Outbox Worker:

1. Lee un lote limitado de Shipments con eventos pendientes.
2. Publica cada evento en Azure Service Bus.
3. Elimina el evento pendiente solo después de la confirmación de Azure.
4. Si la publicación falla, registra el intento y conserva el evento.

La entrega es **al menos una vez**. Si Azure acepta un mensaje y el worker falla
antes de confirmar en MongoDB, el evento puede reenviarse. Por eso se recomienda
duplicate detection en el topic y consumidores idempotentes por `event_id`.

Más detalles en [docs/azure-service-bus.md](docs/azure-service-bus.md).

## Manejo de errores

Los servicios lanzan excepciones de dominio; FastAPI las transforma mediante
handlers centralizados:

| Caso | HTTP | Código |
|---|---:|---|
| Shipment inexistente | `404` | `SHIPMENT_NOT_FOUND` |
| Tracking duplicado | `409` | `SHIPMENT_ALREADY_EXISTS` |
| Fecha estimada inválida | `422` | `INVALID_ESTIMATED_DELIVERY_DATE` |
| Error inesperado | `500` | `INTERNAL_SERVER_ERROR` |

Ejemplo:

```json
{
  "error": {
    "code": "SHIPMENT_ALREADY_EXISTS",
    "message": "A shipment with this tracking number already exists."
  }
}
```

Los errores inesperados se registran internamente, pero la respuesta nunca
expone traceback ni detalles sensibles.

## Observabilidad

Los logs se emiten como JSON a `stdout`:

```text
request_received
→ mongo_query
→ shipment_created
→ response_completed
```

Cada solicitud recibe un `request_id`, que también se devuelve en el header:

```http
X-Request-ID: <uuid>
```

Ejemplo:

```json
{
  "level": "INFO",
  "event": "response_completed",
  "request_id": "...",
  "http_method": "POST",
  "http_path": "/api/v1/shipments",
  "status_code": 201,
  "duration_ms": 28.11
}
```

No se registran bodies, tokens, authorization headers, contraseñas ni URIs con
credenciales.

## Inspeccionar mensajes en Azure

Para observar un mensaje sin eliminarlo, detener temporalmente el consumidor y
usar:

```text
Azure Portal
→ Service Bus Namespace
→ Topics
→ logistics-events
→ Service Bus Explorer
→ Subscription: audit
→ Peek Mode
→ Peek from start
```

Consultar contadores desde Azure CLI:

```bash
az servicebus topic subscription show \
  --resource-group rg-logistics-mvp \
  --namespace-name <namespace> \
  --topic-name logistics-events \
  --name audit \
  --query countDetails
```

## Pruebas

Ejecutar toda la suite:

```bash
.venv/bin/pytest -q
```

Solo unit tests:

```bash
.venv/bin/pytest -q -m unit
```

Solo integration tests:

```bash
.venv/bin/pytest -q -m integration
```

Un archivo específico:

```bash
.venv/bin/pytest tests/unit/test_outbox_worker.py -vv
```

Las pruebas incluyen:

- Fixtures reutilizables.
- `AsyncMock` para repositorios y servicios.
- Validaciones Pydantic.
- Reglas de negocio de `ShipmentService`.
- Contratos HTTP de FastAPI.
- Flujo Route → Schema → Service → Repository mock.
- Contrato JSON de eventos.
- Confirmación y reintento del Outbox Worker.
- Formato de logs estructurados.

## Seguridad

- `.env` no se versiona.
- Azure usa tokens temporales mediante `DefaultAzureCredential`.
- Producción debe usar Managed Identity.
- Se aplica mínimo privilegio con roles Data Sender/Data Receiver.
- No se almacenan connection strings de Azure en el código.
- Los errores HTTP no exponen stack traces.
- Los logs excluyen credenciales y datos sensibles.

## Próximos pasos

- Implementar un consumidor idempotente para `order-processing`.
- Agregar integración SAP simulada mediante una subscription independiente.
- Incorporar un consumidor Carrier.
- Añadir alertas para mensajes activos acumulados y DLQ mayor que cero.
- Ejecutar workers como servicios desplegados, no como terminales manuales.
- Usar Managed Identity y Azure Monitor en el despliegue.
