import hashlib
import json
import logging
from typing import Optional, Dict
from app.config import settings

logger = logging.getLogger(__name__)

class CacheService:
    def __init__(self):
        self.enabled = settings.REDIS_ENABLED
        self.redis = None
        
        if self.enabled:
            try:
                import redis
                self.redis = redis.Redis(
                    host=settings.REDIS_HOST,
                    port=settings.REDIS_PORT,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5
                )
                self.redis.ping()
                logger.info("✅ Redis cache connected")
            except Exception as e:
                logger.warning(f"⚠ Redis not available: {str(e)}")
                self.enabled = False
    
    def get_cache_key(self, resume_text: str, job_desc: str) -> str:
        """Generate cache key"""
        content = f"{resume_text[:1000]}_{job_desc[:500]}"
        return f"analysis:{hashlib.md5(content.encode()).hexdigest()}"
    
    async def get_cached_analysis(self, key: str) -> Optional[Dict]:
        """Get cached analysis"""
        if not self.enabled or not self.redis:
            return None
        
        try:
            cached = self.redis.get(key)
            return json.loads(cached) if cached else None
        except Exception as e:
            logger.error(f"Cache error: {str(e)}")
            return None
    
    async def cache_analysis(self, key: str, data: dict, ttl: int = 3600):
        """Cache analysis with TTL"""
        if not self.enabled or not self.redis:
            return
        
        try:
            self.redis.setex(key, ttl, json.dumps(data))
            logger.info(f"Cached analysis (TTL: {ttl}s)")
        except Exception as e:
            logger.error(f"Cache storage error: {str(e)}")
