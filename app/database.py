# MongoDB connection
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.config import settings
from app.models.resume import Resume
from app.models.analysis import Analysis

client = None
db = None

async def connect_to_database():
    global client, db
    client = AsyncIOMotorClient(settings.MONGO_URI)
    db = client[settings.DATABASE_NAME]
    
    # Initialize Beanie with models
    await init_beanie(
        database=db,
        document_models=[Resume, Analysis]
    )

async def close_database_connection():
    global client
    if client:
        client.close()
