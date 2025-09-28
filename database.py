"""
Database configuration and models for Financial Document Analyzer
"""

import os
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

# Database connection
class Database:
    client: AsyncIOMotorClient = None
    database = None

# Global database instance
db = Database()

async def connect_to_mongo():
    """Create database connection"""
    try:
        mongodb_url = os.getenv("MONGODB_URL")
        if not mongodb_url:
            raise ValueError("MONGODB_URL environment variable not set")
        
        db.client = AsyncIOMotorClient(mongodb_url)
        db.database = db.client.financial_analyzer
        
        # Test the connection
        await db.client.admin.command('ping')
        print("✅ Connected to MongoDB Atlas successfully!")
        
    except Exception as e:
        print(f"❌ Failed to connect to MongoDB: {e}")
        raise

async def close_mongo_connection():
    """Close database connection"""
    if db.client:
        db.client.close()
        print("✅ Disconnected from MongoDB")

# Enums
class UserRole(str, Enum):
    ADMIN = "admin"
    VIEWER = "viewer"
    ANALYST = "analyst"

class AnalysisStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class DocumentType(str, Enum):
    PDF = "pdf"
    DOC = "doc"
    DOCX = "docx"

# Database Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    username: str
    hashed_password: str
    role: UserRole = UserRole.VIEWER
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None

class Document(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    original_filename: str
    file_path: str
    file_size: int
    file_type: DocumentType
    uploaded_by: str  # User ID
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = {}

class Analysis(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    user_id: str
    query: str
    status: AnalysisStatus = AnalysisStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    processing_time: Optional[float] = None  # in seconds

class AnalysisHistory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    analysis_id: str
    document_name: str
    query: str
    result_summary: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class SystemLog(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    level: str  # INFO, WARNING, ERROR
    message: str
    user_id: Optional[str] = None
    endpoint: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = {}

# Database Collections
def get_users_collection():
    return db.database.users

def get_documents_collection():
    return db.database.documents

def get_analyses_collection():
    return db.database.analyses

def get_analysis_history_collection():
    return db.database.analysis_history

def get_system_logs_collection():
    return db.database.system_logs

# Database Indexes
async def create_indexes():
    """Create database indexes for better performance"""
    try:
        # Users collection indexes
        users_collection = get_users_collection()
        await users_collection.create_index("email", unique=True)
        await users_collection.create_index("username", unique=True)
        
        # Documents collection indexes
        documents_collection = get_documents_collection()
        await documents_collection.create_index("uploaded_by")
        await documents_collection.create_index("uploaded_at")
        
        # Analyses collection indexes
        analyses_collection = get_analyses_collection()
        await analyses_collection.create_index("document_id")
        await analyses_collection.create_index("user_id")
        await analyses_collection.create_index("status")
        await analyses_collection.create_index("created_at")
        
        # Analysis history indexes
        history_collection = get_analysis_history_collection()
        await history_collection.create_index("user_id")
        await history_collection.create_index("created_at")
        
        # System logs indexes
        logs_collection = get_system_logs_collection()
        await logs_collection.create_index("timestamp")
        await logs_collection.create_index("level")
        
        print("✅ Database indexes created successfully!")
        
    except Exception as e:
        print(f"❌ Failed to create database indexes: {e}")
        raise
