# Auth endpoints (optional)
from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
from app.models.user import User, UserCreate, UserLogin, UserResponse
from app.config import settings
import logging

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = 30

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = await User.get(user_id)
    if user is None:
        raise credentials_exception
    return user

@router.post("/register", response_model=UserResponse)
async def register(user_data: UserCreate):
    """Register a new user"""
    
    # Check if user already exists
    existing_user = await User.find_one(User.email == user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    user = User(
        email=user_data.email,
        name=user_data.name,
        hashed_password=User.hash_password(user_data.password)
    )
    
    # Set tier limits
    if user.subscription_tier == "free":
        user.monthly_analysis_limit = 3
    elif user.subscription_tier == "pro":
        user.monthly_analysis_limit = 50
    else:  # enterprise
        user.monthly_analysis_limit = 999999
    
    await user.save()
    
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        subscription_tier=user.subscription_tier,
        analysis_count=user.analysis_count,
        monthly_analysis_limit=user.monthly_analysis_limit,
        created_at=user.created_at
    )

@router.post("/login")
async def login(credentials: UserLogin):
    """Login and get access token"""
    
    user = await User.find_one(User.email == credentials.email)
    if not user or not user.verify_password(credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Update last login
    user.last_login = datetime.utcnow()
    await user.save()
    
    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(
            id=str(user.id),
            email=user.email,
            name=user.name,
            subscription_tier=user.subscription_tier,
            analysis_count=user.analysis_count,
            monthly_analysis_limit=user.monthly_analysis_limit,
            created_at=user.created_at
        )
    }

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user info"""
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        name=current_user.name,
        subscription_tier=current_user.subscription_tier,
        analysis_count=current_user.analysis_count,
        monthly_analysis_limit=current_user.monthly_analysis_limit,
        created_at=current_user.created_at
    )

@router.post("/check-limit")
async def check_analysis_limit(current_user: User = Depends(get_current_user)):
    """Check if user has reached analysis limit"""
    
    if current_user.subscription_tier == "enterprise":
        return {"can_analyze": True, "remaining": "unlimited"}
    
    remaining = current_user.monthly_analysis_limit - current_user.analysis_count
    can_analyze = remaining > 0
    
    return {
        "can_analyze": can_analyze,
        "remaining": remaining,
        "limit": current_user.monthly_analysis_limit,
        "tier": current_user.subscription_tier
    }
