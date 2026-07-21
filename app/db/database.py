"""MongoDB and Beanie initialization."""

from beanie import init_beanie
from pymongo import AsyncMongoClient

from app.core.config import Settings
from app.models.shipment import Shipment


async def initialize_database(settings: Settings) -> AsyncMongoClient:
    """Connect to MongoDB and initialize all Beanie documents."""

    client = AsyncMongoClient(settings.mongodb_uri, tz_aware=True)
    await init_beanie(
        database=client[settings.mongodb_database],
        document_models=[Shipment],
    )
    return client
