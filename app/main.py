from fastapi import FastAPI

from app.api.routes.health import router as health_router


app = FastAPI(
    title="Logistics Integration API",
    description="API para la gestión e integración de operaciones logísticas.",
    version="0.1.0",
)

app.include_router(
    health_router,
    prefix="/api/v1",
)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    return {
        "message": "Logistics Integration API",
        "documentation": "/docs",
    }