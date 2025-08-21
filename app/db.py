from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
import certifi

from .config import get_settings


_motor_client: Optional[AsyncIOMotorClient] = None


def get_mongo_client() -> AsyncIOMotorClient:
    global _motor_client
    if _motor_client is not None:
        return _motor_client
    settings = get_settings()
    if not settings.mongo_url:
        raise RuntimeError("MONGO_URL is not configured")
    _motor_client = AsyncIOMotorClient(settings.mongo_url, tlsCAFile=certifi.where())
    return _motor_client


def get_database() -> AsyncIOMotorDatabase:
    client = get_mongo_client()
    return client[get_settings().mongo_db_name]


def get_extracts_database() -> AsyncIOMotorDatabase:
    client = get_mongo_client()
    return client[get_settings().extracts_db_name]
