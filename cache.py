"""
Redis Caching System for Financial Document Analyzer
Implements comprehensive caching for performance optimization
"""

import os
import json
import pickle
import asyncio
from typing import Any, Optional, Dict, List, Union
from datetime import datetime, timedelta
try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None
from functools import wraps
import hashlib

class CacheConfig:
    """Cache configuration settings"""
    DEFAULT_TTL = 3600  # 1 hour
    ANALYSIS_TTL = 7200  # 2 hours for analysis results
    USER_TTL = 1800  # 30 minutes for user data
    DOCUMENT_TTL = 86400  # 24 hours for document metadata
    STATS_TTL = 300  # 5 minutes for statistics

class RedisCache:
    """Redis-based caching system"""
    
    def __init__(self):
        self.redis_client = None
        self._setup_redis()
    
    def _setup_redis(self):
        """Setup Redis connection"""
        try:
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
            self.redis_client = redis.from_url(redis_url, decode_responses=False)
            print("✅ Redis cache connection established")
        except Exception as e:
            print(f"❌ Failed to connect to Redis: {e}")
            self.redis_client = None
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        if not self.redis_client:
            return None
        
        try:
            value = await self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            print(f"❌ Cache get error: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: int = CacheConfig.DEFAULT_TTL) -> bool:
        """Set value in cache with TTL"""
        if not self.redis_client:
            return False
        
        try:
            serialized_value = json.dumps(value, default=str)
            await self.redis_client.setex(key, ttl, serialized_value)
            return True
        except Exception as e:
            print(f"❌ Cache set error: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache"""
        if not self.redis_client:
            return False
        
        try:
            await self.redis_client.delete(key)
            return True
        except Exception as e:
            print(f"❌ Cache delete error: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        if not self.redis_client:
            return False
        
        try:
            return await self.redis_client.exists(key)
        except Exception as e:
            print(f"❌ Cache exists error: {e}")
            return False
    
    async def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Get multiple values from cache"""
        if not self.redis_client or not keys:
            return {}
        
        try:
            values = await self.redis_client.mget(keys)
            result = {}
            for key, value in zip(keys, values):
                if value:
                    result[key] = pickle.loads(value)
            return result
        except Exception as e:
            print(f"❌ Cache get_many error: {e}")
            return {}
    
    async def set_many(self, mapping: Dict[str, Any], ttl: int = CacheConfig.DEFAULT_TTL) -> bool:
        """Set multiple values in cache"""
        if not self.redis_client or not mapping:
            return False
        
        try:
            pipe = self.redis_client.pipeline()
            for key, value in mapping.items():
                serialized_value = pickle.dumps(value)
                pipe.setex(key, ttl, serialized_value)
            await pipe.execute()
            return True
        except Exception as e:
            print(f"❌ Cache set_many error: {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1, ttl: int = CacheConfig.DEFAULT_TTL) -> int:
        """Increment counter in cache"""
        if not self.redis_client:
            return 0
        
        try:
            result = await self.redis_client.incrby(key, amount)
            await self.redis_client.expire(key, ttl)
            return result
        except Exception as e:
            print(f"❌ Cache increment error: {e}")
            return 0
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        if not self.redis_client:
            return {}
        
        try:
            info = await self.redis_client.info()
            return {
                "connected_clients": info.get("connected_clients", 0),
                "used_memory": info.get("used_memory_human", "0B"),
                "keyspace_hits": info.get("keyspace_hits", 0),
                "keyspace_misses": info.get("keyspace_misses", 0),
                "total_commands_processed": info.get("total_commands_processed", 0)
            }
        except Exception as e:
            print(f"❌ Cache stats error: {e}")
            return {}

# Global cache instance
cache = RedisCache()

# Cache key generators
def generate_cache_key(prefix: str, *args) -> str:
    """Generate consistent cache key"""
    key_data = f"{prefix}:{':'.join(str(arg) for arg in args)}"
    return hashlib.md5(key_data.encode()).hexdigest()

def user_cache_key(user_id: str) -> str:
    """Generate user cache key"""
    return generate_cache_key("user", user_id)

def document_cache_key(document_id: str) -> str:
    """Generate document cache key"""
    return generate_cache_key("document", document_id)

def analysis_cache_key(document_id: str, query: str) -> str:
    """Generate analysis cache key"""
    query_hash = hashlib.md5(query.encode()).hexdigest()[:8]
    return generate_cache_key("analysis", document_id, query_hash)

def stats_cache_key(stat_type: str) -> str:
    """Generate statistics cache key"""
    return generate_cache_key("stats", stat_type)

# Caching decorators
def cache_result(ttl: int = CacheConfig.DEFAULT_TTL, key_func: callable = None):
    """Decorator to cache function results"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                cache_key = generate_cache_key(func.__name__, *args, *kwargs.values())
            
            # Try to get from cache
            cached_result = await cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Execute function and cache result
            result = await func(*args, **kwargs)
            await cache.set(cache_key, result, ttl)
            return result
        
        return wrapper
    return decorator

def cache_invalidate(pattern: str = None):
    """Decorator to invalidate cache after function execution"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            result = await func(*args, **kwargs)
            
            # Invalidate cache
            if pattern:
                # This would require Redis SCAN for pattern matching
                # For now, we'll implement specific invalidation
                pass
            
            return result
        
        return wrapper
    return decorator

# Specific caching functions
class DocumentCache:
    """Document-specific caching operations"""
    
    @staticmethod
    async def get_document_metadata(document_id: str) -> Optional[Dict]:
        """Get cached document metadata"""
        key = document_cache_key(document_id)
        return await cache.get(key)
    
    @staticmethod
    async def set_document_metadata(document_id: str, metadata: Dict) -> bool:
        """Cache document metadata"""
        key = document_cache_key(document_id)
        return await cache.set(key, metadata, CacheConfig.DOCUMENT_TTL)
    
    @staticmethod
    async def invalidate_document(document_id: str) -> bool:
        """Invalidate document cache"""
        key = document_cache_key(document_id)
        return await cache.delete(key)

class AnalysisCache:
    """Analysis-specific caching operations"""
    
    @staticmethod
    async def get_analysis_result(document_id: str, query: str) -> Optional[Dict]:
        """Get cached analysis result"""
        key = analysis_cache_key(document_id, query)
        return await cache.get(key)
    
    @staticmethod
    async def set_analysis_result(document_id: str, query: str, result: Dict) -> bool:
        """Cache analysis result"""
        key = analysis_cache_key(document_id, query)
        return await cache.set(key, result, CacheConfig.ANALYSIS_TTL)
    
    @staticmethod
    async def invalidate_analysis(document_id: str, query: str = None) -> bool:
        """Invalidate analysis cache"""
        if query:
            key = analysis_cache_key(document_id, query)
            return await cache.delete(key)
        else:
            # Invalidate all analyses for document
            # This would require pattern matching in Redis
            return True

class UserCache:
    """User-specific caching operations"""
    
    @staticmethod
    async def get_user_profile(user_id: str) -> Optional[Dict]:
        """Get cached user profile"""
        key = user_cache_key(user_id)
        return await cache.get(key)
    
    @staticmethod
    async def set_user_profile(user_id: str, profile: Dict) -> bool:
        """Cache user profile"""
        key = user_cache_key(user_id)
        return await cache.set(key, profile, CacheConfig.USER_TTL)
    
    @staticmethod
    async def invalidate_user(user_id: str) -> bool:
        """Invalidate user cache"""
        key = user_cache_key(user_id)
        return await cache.delete(key)

class StatsCache:
    """Statistics caching operations"""
    
    @staticmethod
    async def get_dashboard_stats() -> Optional[Dict]:
        """Get cached dashboard statistics"""
        key = stats_cache_key("dashboard")
        return await cache.get(key)
    
    @staticmethod
    async def set_dashboard_stats(stats: Dict) -> bool:
        """Cache dashboard statistics"""
        key = stats_cache_key("dashboard")
        return await cache.set(key, stats, CacheConfig.STATS_TTL)
    
    @staticmethod
    async def get_llm_metrics() -> Optional[Dict]:
        """Get cached LLM metrics"""
        key = stats_cache_key("llm_metrics")
        return await cache.get(key)
    
    @staticmethod
    async def set_llm_metrics(metrics: Dict) -> bool:
        """Cache LLM metrics"""
        key = stats_cache_key("llm_metrics")
        return await cache.set(key, metrics, CacheConfig.STATS_TTL)

# Rate limiting cache
class RateLimitCache:
    """Rate limiting using Redis cache"""
    
    @staticmethod
    async def check_rate_limit(user_id: str, endpoint: str, limit: int, window: int) -> bool:
        """Check if user has exceeded rate limit"""
        key = f"rate_limit:{user_id}:{endpoint}"
        current_count = await cache.increment(key, 1, window)
        return current_count <= limit
    
    @staticmethod
    async def get_rate_limit_info(user_id: str, endpoint: str) -> Dict:
        """Get current rate limit information"""
        key = f"rate_limit:{user_id}:{endpoint}"
        current_count = await cache.get(key) or 0
        ttl = await cache.redis_client.ttl(key) if cache.redis_client else 0
        
        return {
            "current_count": current_count,
            "reset_in": ttl
        }

# Cache warming functions
async def warm_cache():
    """Warm up frequently accessed cache data"""
    try:
        from database import get_documents_collection, get_analyses_collection
        
        # Warm document metadata cache
        documents_collection = get_documents_collection()
        recent_docs = await documents_collection.find().sort("uploaded_at", -1).limit(100).to_list(100)
        
        for doc in recent_docs:
            await DocumentCache.set_document_metadata(doc["id"], doc)
        
        # Warm analysis results cache
        analyses_collection = get_analyses_collection()
        recent_analyses = await analyses_collection.find({"status": "completed"}).sort("completed_at", -1).limit(50).to_list(50)
        
        for analysis in recent_analyses:
            await AnalysisCache.set_analysis_result(
                analysis["document_id"], 
                analysis["query"], 
                analysis["result"]
            )
        
        print("✅ Cache warming completed")
    except Exception as e:
        print(f"❌ Cache warming failed: {e}")

# Cache health check
async def cache_health_check() -> Dict[str, Any]:
    """Check cache system health"""
    try:
        # Test basic operations
        test_key = "health_check"
        test_value = {"timestamp": datetime.utcnow().isoformat()}
        
        # Test set/get
        await cache.set(test_key, test_value, 60)
        retrieved_value = await cache.get(test_key)
        
        # Test delete
        await cache.delete(test_key)
        
        # Get stats
        stats = await cache.get_stats()
        
        return {
            "status": "healthy" if retrieved_value == test_value else "unhealthy",
            "stats": stats,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }
