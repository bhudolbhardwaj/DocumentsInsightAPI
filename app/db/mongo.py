from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING

from app.core.config import Settings


def create_mongo_client(settings: Settings) -> AsyncIOMotorClient:
    return AsyncIOMotorClient(settings.mongodb_uri)


async def get_database(client: AsyncIOMotorClient, settings: Settings) -> AsyncIOMotorDatabase:
    db = client[settings.mongodb_db]
    await ensure_indexes(db)
    return db


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.documents.create_index([("user_id", ASCENDING), ("status", ASCENDING)])
    await db.documents.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db.documents.create_index([("user_id", ASCENDING), ("content_hash", ASCENDING)])

