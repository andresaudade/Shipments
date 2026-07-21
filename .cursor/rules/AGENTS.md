# Logistics API — Agent Instructions

## Project objective

Build a production-oriented logistics backend MVP using:

- Python 3.12+
- FastAPI
- Pydantic v2
- MongoDB
- Beanie ODM
- pytest
- Async programming with async and await

The project must demonstrate scalable backend design, API validation,
automated testing, secure configuration, observability and responsible
AI-assisted development.

## Architecture

Use the following dependency flow:

API route
→ service
→ repository
→ Beanie document / external integration

Responsibilities:

- `app/api/routes`: HTTP handling only.
- `app/schemas`: request and response validation.
- `app/services`: business rules and use cases.
- `app/repositories`: database operations.
- `app/models`: Beanie documents.
- `app/core`: configuration, security, logging and shared infrastructure.
- `app/integrations`: external providers and enterprise systems.
- `tests/unit`: isolated business tests.
- `tests/integration`: API and database integration tests.

Do not place business logic or direct database queries inside API routes.

## Python standards

- Use Python 3.12 or newer.
- Add type annotations to functions, methods and important variables.
- Use `async def` for I/O-bound operations.
- Await all asynchronous database and external-service calls.
- Do not use blocking libraries inside async request handlers.
- Prefer small functions with a single responsibility.
- Use descriptive English names in code.
- Avoid unnecessary abstractions and premature generalization.
- Do not catch `Exception` unless translating, logging or recovering from it.
- Never use mutable values as function defaults.

## FastAPI standards

- Version endpoints under `/api/v1`.
- Define request and response models explicitly.
- Always configure `response_model` where applicable.
- Use FastAPI dependencies for authentication and shared request context.
- Return appropriate HTTP status codes.
- Do not expose internal exception details to clients.
- Document endpoint behavior and expected errors.
- Keep route handlers thin.

## Pydantic standards

- Use Pydantic v2 APIs.
- Use `ConfigDict`; do not introduce legacy Pydantic v1 configuration.
- Validate identifiers, lengths, enums and business constraints.
- Keep API schemas separate from Beanie persistence documents.
- Do not return database documents directly when a response schema is expected.

## MongoDB and Beanie standards

- Use Beanie for persistence models and MongoDB operations.
- Keep MongoDB access in repositories.
- Add indexes for fields used for uniqueness or frequent filtering.
- Use timezone-aware UTC datetimes.
- Avoid unbounded collection queries.
- Paginate list endpoints.
- Do not build MongoDB queries from untrusted raw input.
- Consider atomic operations for concurrent updates.
- Use transactions only when their benefit justifies the complexity.

## Security

- Never write credentials, tokens or connection strings in source code.
- Load configuration from environment variables through Pydantic Settings.
- Never commit `.env` files.
- Do not log passwords, JWTs, authorization headers or personal data.
- Validate JWT issuer, audience, signature and expiration.
- Validate OIDC configuration against the identity provider.
- Apply least-privilege principles.

## Testing

Every new behavior must include appropriate tests.

Run:

```bash
pytest
```
