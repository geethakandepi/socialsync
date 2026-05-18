from collections.abc import AsyncGenerator
import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import PyMongoError

from app.core.config import get_settings

client: AsyncIOMotorClient | None = None
database: AsyncIOMotorDatabase | None = None
logger = logging.getLogger("socialsync.database")


async def connect_to_mongo() -> None:
    global client, database
    settings = get_settings()
    try:
        client = AsyncIOMotorClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)
        await client.admin.command("ping")
        database = client[settings.mongodb_db]
        await database.users.create_index("email", unique=True)
        await database.users.create_index("username", unique=True)
        await database.groups.create_index("is_public")
        await database.messages.create_index([("created_at", -1)])
        await database.messages.create_index([("sender_id", 1), ("receiver_id", 1), ("created_at", -1)])
        await database.messages.create_index([("group_id", 1), ("created_at", -1)])
        logger.info("MongoDB connected and indexes ensured", extra={"database": settings.mongodb_db})
    except PyMongoError as exc:
        logger.exception("Failed to connect to MongoDB")
        if client is not None:
            client.close()
        client = None
        database = None
        raise RuntimeError("MongoDB connection failed") from exc


async def close_mongo_connection() -> None:
    global client, database
    if client is not None:
        client.close()
        logger.info("MongoDB connection closed")
    client = None
    database = None


def get_database() -> AsyncIOMotorDatabase:
    if database is None:
        raise RuntimeError("MongoDB connection is not initialized")
    return database


async def get_database_dependency() -> AsyncGenerator[AsyncIOMotorDatabase, None]:
    yield get_database()
