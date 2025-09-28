"""
Production-ready Financial Document Analyzer API
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from database import connect_to_mongo, close_mongo_connection, create_indexes
from api import router as api_router
from auth import update_last_login, create_default_user
try:
    from rate_limiting import RateLimitMiddleware
    RATE_LIMITING_AVAILABLE = True
except Exception as e:
    print(f"⚠️ Rate limiting unavailable: {e}")
    RATE_LIMITING_AVAILABLE = False
    class RateLimitMiddleware:
        def __init__(self, app):
            self.app = app
        async def __call__(self, scope, receive, send):
            await self.app(scope, receive, send)
try:
    from cache import warm_cache, cache_health_check
    CACHE_AVAILABLE = True
except Exception as e:
    print(f"⚠️ Cache system unavailable: {e}")
    CACHE_AVAILABLE = False
    def warm_cache():
        pass
    def cache_health_check():
        return {"status": "disabled", "message": "Cache unavailable"}
from monitoring import llm_observability
from celery_app import celery_app

# CORS configuration
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    print("🚀 Starting Financial Document Analyzer API...")
    
    # Initialize database
    await connect_to_mongo()
    await create_indexes()
    print("✅ Database connected and indexes created")
    
    # Create default users if none exist
    await create_default_user()
    
    # Initialize monitoring
    print("📊 LLM Observability system initialized")
    
    # Warm up cache
    if CACHE_AVAILABLE:
        try:
            await warm_cache()
            print("✅ Cache warmed up")
        except Exception as e:
            print(f"⚠️ Cache warming failed: {e}")
    else:
        print("⚠️ Cache system disabled")
    
    # Health check
    if CACHE_AVAILABLE:
        try:
            health_status = await cache_health_check()
            print(f"✅ System health check: {health_status['status']}")
        except Exception as e:
            print(f"⚠️ Health check failed: {e}")
    else:
        print("⚠️ Health check disabled")
    
    yield
    
    # Shutdown
    print("🛑 Shutting down Financial Document Analyzer API...")
    await close_mongo_connection()
    print("✅ Database connection closed")

# Create FastAPI application
app = FastAPI(
    title="Financial Document Analyzer",
    description="Enterprise-grade financial document analysis system with AI-powered insights",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "*.localhost"]
)

# Add rate limiting middleware
if RATE_LIMITING_AVAILABLE:
    app.add_middleware(RateLimitMiddleware)
else:
    print("⚠️ Rate limiting disabled")

# Include API routes
app.include_router(api_router, prefix="/api/v1")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Financial Document Analyzer API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc"
    }

@app.get("/api/v1/")
async def api_root():
    """API root endpoint"""
    return {
        "message": "Financial Document Analyzer API v1",
        "endpoints": {
            "auth": "/api/v1/auth/",
            "documents": "/api/v1/documents/",
            "analyses": "/api/v1/analyses/",
            "users": "/api/v1/users/",
            "health": "/api/v1/health"
        }
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )