# User model (optional)
from beanie import Document
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional, List
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class User(Document):
    email: EmailStr
    name: Optional[str] = None
    hashed_password: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    subscription_tier: str = "free"  # free, pro, enterprise
    resume_history: List[str] = []
    saved_analyses: List[str] = []
    analysis_count: int = 0
    monthly_analysis_limit: int = 3
    is_active: bool = True
    is_verified: bool = False
    
    def verify_password(self, password: str) -> bool:
        return pwd_context.verify(password, self.hashed_password)
    
    @staticmethod
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)
    
    class Settings:
        name = "users"

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: Optional[str]
    subscription_tier: str
    analysis_count: int
    monthly_analysis_limit: int
    created_at: datetime
