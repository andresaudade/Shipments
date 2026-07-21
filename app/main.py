from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from pymongo import AsyncMongoClient

from app.api.error_handlers import register_error_handlers
from app.api.middleware import register_observability_middleware
from app.api.routes.health import router as health_router
from app.api.routes.shipments import router as shipments_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.database import initialize_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize and close application infrastructure."""

    client: AsyncMongoClient = await initialize_database(get_settings())
    app.state.mongodb_client = client
    try:
        yield
    finally:
        await client.close()


settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
    title="Logistics Integration API",
    description="API para la gestión e integración de operaciones logísticas.",
    version="0.1.0",
    lifespan=lifespan,
)

register_error_handlers(app)
register_observability_middleware(app)

app.include_router(
    health_router,
    prefix="/api/v1",
)
app.include_router(
    shipments_router,
    prefix="/api/v1",
)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    return {
        "message": "Logistics Integration API",
        "documentation": "/docs",
    }
