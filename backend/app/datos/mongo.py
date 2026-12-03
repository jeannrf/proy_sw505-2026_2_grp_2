"""Acceso a MongoDB (`licencias_nosql`). Las colecciones las crea database/mongo/01_init.js."""

from functools import lru_cache

from pymongo import MongoClient
from pymongo.database import Database

from app.config import get_settings


@lru_cache
def get_mongo_client() -> MongoClient:
    return MongoClient(get_settings().mongo_url, tz_aware=True, serverSelectionTimeoutMS=3000)


def get_mongo() -> Database:
    return get_mongo_client()[get_settings().mongo_db]
