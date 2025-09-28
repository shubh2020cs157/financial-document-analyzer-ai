"""
API Rate Limiting System
Implements comprehensive rate limiting for API endpoints
"""

import time
from typing import Dict, Optional, Callable
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import asyncio

from cache import RateLimitCache

class RateLimitConfig:
    """Rate limiting configuration"""
    
    # Default limits (requests per window) - Development-friendly limits
    DEFAULT_LIMITS = {
        "auth": {"limit": 50, "window": 300},  # 50 requests per 5 minutes
        "upload": {"limit": 100, "window": 3600},  # 100 uploads per hour
        "analysis": {"limit": 200, "window": 3600},  # 200 analyses per hour
        "api": {"limit": 10000, "window": 3600},  # 10000 API calls per hour
        "admin": {"limit": 10000, "window": 3600},  # 10000 admin calls per hour
    }
    
    # IP-based limits - Development-friendly limits
    IP_LIMITS = {
        "default": {"limit": 10000, "window": 3600},  # 10000 requests per hour per IP
        "strict": {"limit": 1000, "window": 3600},  # 1000 requests per hour for suspicious IPs
    }

class RateLimiter:
    """Rate limiting implementation"""
    
    def __init__(self):
        self.cache = RateLimitCache()
        self.suspicious_ips = set()
    
    async def check_rate_limit(
        self, 
        identifier: str, 
        endpoint: str, 
        limit: int, 
        window: int
    ) -> Dict[str, any]:
        """Check if request is within rate limit"""
        try:
            is_allowed = await self.cache.check_rate_limit(identifier, endpoint, limit, window)
            rate_info = await self.cache.get_rate_limit_info(identifier, endpoint)
            
            return {
                "allowed": is_allowed,
                "limit": limit,
                "remaining": max(0, limit - rate_info.get("current_count", 0)),
                "reset_in": rate_info.get("reset_in", 0),
                "window": window
            }
        except Exception as e:
            print(f"❌ Rate limit check failed: {e}")
            # Fail open - allow request if rate limiting fails
            return {
                "allowed": True,
                "limit": limit,
                "remaining": limit,
                "reset_in": 0,
                "window": window,
                "error": str(e)
            }
    
    async def check_ip_rate_limit(self, ip: str) -> Dict[str, any]:
        """Check IP-based rate limit"""
        # Determine if IP is suspicious
        if ip in self.suspicious_ips:
            limit_config = RateLimitConfig.IP_LIMITS["strict"]
        else:
            limit_config = RateLimitConfig.IP_LIMITS["default"]
        
        return await self.check_rate_limit(
            f"ip:{ip}", 
            "ip_limit", 
            limit_config["limit"], 
            limit_config["window"]
        )
    
    async def check_user_rate_limit(self, user_id: str, endpoint: str) -> Dict[str, any]:
        """Check user-based rate limit"""
        limit_config = RateLimitConfig.DEFAULT_LIMITS.get(endpoint, RateLimitConfig.DEFAULT_LIMITS["api"])
        
        return await self.check_rate_limit(
            f"user:{user_id}", 
            endpoint, 
            limit_config["limit"], 
            limit_config["window"]
        )
    
    def mark_ip_suspicious(self, ip: str):
        """Mark IP as suspicious"""
        self.suspicious_ips.add(ip)
    
    def unmark_ip_suspicious(self, ip: str):
        """Remove IP from suspicious list"""
        self.suspicious_ips.discard(ip)

# Global rate limiter instance
rate_limiter = RateLimiter()

class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.rate_limiter = rate_limiter
    
    async def dispatch(self, request: Request, call_next):
        """Process request with rate limiting"""
        try:
            # Get client IP
            client_ip = self.get_client_ip(request)
            
            # Check IP rate limit
            ip_limit_result = await self.rate_limiter.check_ip_rate_limit(client_ip)
            
            if not ip_limit_result["allowed"]:
                return self.create_rate_limit_response(ip_limit_result, "IP rate limit exceeded")
            
            # Check user rate limit if authenticated
            user_id = self.get_user_id(request)
            if user_id:
                endpoint = self.get_endpoint_type(request)
                user_limit_result = await self.rate_limiter.check_user_rate_limit(user_id, endpoint)
                
                if not user_limit_result["allowed"]:
                    return self.create_rate_limit_response(user_limit_result, "User rate limit exceeded")
            
            # Process request
            response = await call_next(request)
            
            # Add rate limit headers
            self.add_rate_limit_headers(response, ip_limit_result)
            
            return response
        
        except Exception as e:
            print(f"❌ Rate limit middleware error: {e}")
            # Continue without rate limiting if there's an error
            return await call_next(request)
    
    def get_client_ip(self, request: Request) -> str:
        """Extract client IP address"""
        # Check for forwarded headers first
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct connection
        return request.client.host if request.client else "unknown"
    
    def get_user_id(self, request: Request) -> Optional[str]:
        """Extract user ID from request"""
        # This would typically come from JWT token or session
        # For now, we'll check if there's a user_id in the request state
        return getattr(request.state, "user_id", None)
    
    def get_endpoint_type(self, request: Request) -> str:
        """Determine endpoint type for rate limiting"""
        path = request.url.path
        
        if "/auth/" in path:
            return "auth"
        elif "/documents/upload" in path:
            return "upload"
        elif "/documents/" in path and "/analyze" in path:
            return "analysis"
        elif "/admin/" in path or "/users" in path:
            return "admin"
        else:
            return "api"
    
    def create_rate_limit_response(self, limit_info: Dict, message: str) -> JSONResponse:
        """Create rate limit exceeded response"""
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error": "Rate limit exceeded",
                "message": message,
                "limit": limit_info["limit"],
                "remaining": limit_info["remaining"],
                "reset_in": limit_info["reset_in"],
                "retry_after": limit_info["reset_in"]
            },
            headers={
                "Retry-After": str(limit_info["reset_in"]),
                "X-RateLimit-Limit": str(limit_info["limit"]),
                "X-RateLimit-Remaining": str(limit_info["remaining"]),
                "X-RateLimit-Reset": str(int(time.time()) + limit_info["reset_in"])
            }
        )
    
    def add_rate_limit_headers(self, response, limit_info: Dict):
        """Add rate limit headers to response"""
        response.headers["X-RateLimit-Limit"] = str(limit_info["limit"])
        response.headers["X-RateLimit-Remaining"] = str(limit_info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + limit_info["reset_in"])

# Decorator for endpoint-specific rate limiting
def rate_limit(limit: int, window: int, per: str = "user"):
    """Decorator for endpoint-specific rate limiting"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract request and user info
            request = None
            user_id = None
            
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            
            if not request:
                return await func(*args, **kwargs)
            
            # Determine identifier
            if per == "user":
                user_id = getattr(request.state, "user_id", None)
                if not user_id:
                    return await func(*args, **kwargs)
                identifier = f"user:{user_id}"
            else:  # per IP
                identifier = f"ip:{rate_limiter.get_client_ip(request)}"
            
            # Check rate limit
            limit_result = await rate_limiter.check_rate_limit(
                identifier, 
                func.__name__, 
                limit, 
                window
            )
            
            if not limit_result["allowed"]:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "error": "Rate limit exceeded",
                        "limit": limit,
                        "remaining": limit_result["remaining"],
                        "reset_in": limit_result["reset_in"]
                    }
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator

# Specific rate limit decorators - Development-friendly limits
def auth_rate_limit(func):
    """Rate limit for authentication endpoints"""
    return rate_limit(50, 300, "ip")(func)  # 50 attempts per 5 minutes per IP

def upload_rate_limit(func):
    """Rate limit for file upload endpoints"""
    return rate_limit(100, 3600, "user")(func)  # 100 uploads per hour per user

def analysis_rate_limit(func):
    """Rate limit for analysis endpoints"""
    return rate_limit(200, 3600, "user")(func)  # 200 analyses per hour per user

def admin_rate_limit(func):
    """Rate limit for admin endpoints"""
    return rate_limit(10000, 3600, "user")(func)  # 10000 admin calls per hour per user

# Rate limit management functions
async def get_rate_limit_status(user_id: str = None, ip: str = None) -> Dict[str, any]:
    """Get current rate limit status for user or IP"""
    try:
        status = {}
        
        if user_id:
            for endpoint, config in RateLimitConfig.DEFAULT_LIMITS.items():
                limit_info = await rate_limiter.check_user_rate_limit(user_id, endpoint)
                status[f"user_{endpoint}"] = limit_info
        
        if ip:
            ip_limit_info = await rate_limiter.check_ip_rate_limit(ip)
            status["ip_limit"] = ip_limit_info
        
        return status
    except Exception as e:
        return {"error": str(e)}

async def reset_rate_limits(user_id: str = None, ip: str = None) -> bool:
    """Reset rate limits for user or IP"""
    try:
        if user_id:
            # Reset all user rate limits
            for endpoint in RateLimitConfig.DEFAULT_LIMITS.keys():
                await rate_limiter.cache.delete(f"rate_limit:user:{user_id}:{endpoint}")
        
        if ip:
            # Reset IP rate limits
            await rate_limiter.cache.delete(f"rate_limit:ip:{ip}:ip_limit")
        
        return True
    except Exception as e:
        print(f"❌ Failed to reset rate limits: {e}")
        return False

# Rate limit monitoring
async def get_rate_limit_metrics() -> Dict[str, any]:
    """Get rate limiting metrics"""
    try:
        from cache import cache
        
        # Get cache statistics
        cache_stats = await cache.get_stats()
        
        return {
            "cache_stats": cache_stats,
            "suspicious_ips": len(rate_limiter.suspicious_ips),
            "config": RateLimitConfig.DEFAULT_LIMITS
        }
    except Exception as e:
        return {"error": str(e)}
