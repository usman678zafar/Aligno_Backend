import os
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # MongoDB - Use environment variable or embedded/local
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    DATABASE_NAME: str = "resume_analyzer"
    
    # Google Gemini API Key - MUST be set in HF Spaces secrets
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    
    # JWT Settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    
    # CORS - Allow Hugging Face domain
    ALLOWED_ORIGINS: list = ["*"]  # Configure properly in production
    
    # Application settings
    PORT: int = int(os.getenv("PORT", 7860))
    HOST: str = "0.0.0.0"
    
    # File upload settings
    MAX_FILE_SIZE: int = 5 * 1024 * 1024  # 5MB
    
    # Redis settings (Add these lines)
    REDIS_ENABLED: bool = False  # Disable Redis by default for development
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
