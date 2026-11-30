"""
AgriConnect AI - MongoDB Verification & Index Initialization Script
Connects to MongoDB, initializes Beanie ODM (creating indexes), and prints status.
Does NOT insert any fake business data.
"""

import asyncio
import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import connect_to_mongodb, close_mongodb_connection, ping_mongodb, get_database
from app.core.config import settings


async def verify():
    print(f"Connecting to MongoDB at {settings.MONGODB_URL} (DB: {settings.MONGODB_DB_NAME})...")
    await connect_to_mongodb()
    status = await ping_mongodb()
    print(f"Ping connected: {status['connected']}")
    db = get_database()
    if db is not None:
        collections = await db.list_collection_names()
        print(f"Collections ({len(collections)}): {sorted(collections)}")
        for col in sorted(collections):
            indexes = await db[col].index_information()
            print(f"  - {col}: indexes = {list(indexes.keys())}")
    await close_mongodb_connection()


if __name__ == "__main__":
    asyncio.run(verify())
