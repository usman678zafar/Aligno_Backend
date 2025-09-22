from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from pathlib import Path
import os
import logging

from app.database import connect_to_database, close_database_connection
from app.routes import upload, analysis
from app.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        await connect_to_database()
        logger.info("✅ Connected to MongoDB")
    except Exception as e:
        logger.warning(f"⚠️ MongoDB connection failed: {e}. Running without database.")
    
    yield
    
    # Shutdown
    await close_database_connection()
    logger.info("❌ Disconnected from MongoDB")

# Create FastAPI app
app = FastAPI(
    title="Aligno - Resume Analyzer API",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(upload.router)
app.include_router(analysis.router)

# Root endpoint
@app.get("/api/status")
async def api_status():
    return {
        "status": "online",
        "message": "Aligno API is running",
        "version": "1.0.0"
    }

# Health check
@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Serve React frontend build
frontend_build = Path(__file__).parent.parent.parent / "frontend" / "build"
if frontend_build.exists():
    # Mount static files
    app.mount("/static", StaticFiles(directory=str(frontend_build / "static")), name="static")
    
    # Catch-all route for React Router
    @app.get("/{full_path:path}")
    async def serve_react_app(full_path: str):
        file_path = frontend_build / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(frontend_build / "index.html"))
else:
    logger.warning("Frontend build not found. API-only mode.")
