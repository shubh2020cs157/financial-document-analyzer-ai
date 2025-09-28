"""
Production-ready API endpoints for Financial Document Analyzer
"""

import os
import uuid
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
import aiofiles
from pathlib import Path

from database import (
    User, Document, Analysis, AnalysisHistory, SystemLog,
    DocumentType, AnalysisStatus, UserRole,
    get_documents_collection, get_analyses_collection, 
    get_analysis_history_collection, get_system_logs_collection
)
from auth import (
    UserCreate, UserLogin, Token, get_current_user, 
    create_user, authenticate_user, create_access_token,
    require_admin, require_analyst_or_admin, get_current_user_optional,
    update_last_login
)
from agents import financial_analyst
from task import analyze_financial_document
from edge_cases import (
    document_validator, document_processor, resource_manager, 
    query_validator, frontend_handler
)

# Create API router
router = APIRouter()

# Configuration
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE_MB", "100")) * 1024 * 1024  # Convert to bytes
ALLOWED_EXTENSIONS = os.getenv("ALLOWED_FILE_TYPES", "pdf,doc,docx").split(",")
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Pydantic models for API responses
class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_filename: str
    file_size: int
    file_type: str
    uploaded_at: datetime
    metadata: Dict[str, Any]

class AnalysisResponse(BaseModel):
    id: str
    document_id: str
    query: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    processing_time: Optional[float] = None

class AnalysisHistoryResponse(BaseModel):
    id: str
    document_name: str
    query: str
    result_summary: str
    created_at: datetime

class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

# Utility functions
async def log_system_event(level: str, message: str, user_id: Optional[str] = None, endpoint: Optional[str] = None, metadata: Dict[str, Any] = None):
    """Log system events"""
    logs_collection = get_system_logs_collection()
    log_entry = SystemLog(
        level=level,
        message=message,
        user_id=user_id,
        endpoint=endpoint,
        metadata=metadata or {}
    )
    await logs_collection.insert_one(log_entry.model_dump())

def validate_file_type(filename: str) -> bool:
    """Validate file type"""
    extension = filename.split('.')[-1].lower()
    return extension in ALLOWED_EXTENSIONS

def validate_file_size(file_size: int) -> bool:
    """Validate file size"""
    return file_size <= MAX_FILE_SIZE

# Authentication endpoints
@router.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(user_data: UserCreate):
    """Register a new user"""
    try:
        user = await create_user(user_data)
        await log_system_event("INFO", f"New user registered: {user.email}", user.id, "/auth/register")
        
        return UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            role=user.role.value,
            is_active=user.is_active,
            created_at=user.created_at,
            last_login=user.last_login
        )
    except Exception as e:
        await log_system_event("ERROR", f"User registration failed: {str(e)}", endpoint="/auth/register")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/auth/login", response_model=Token)
async def login_user(user_credentials: UserLogin):
    """Authenticate user and return JWT token"""
    try:
        print(f"🔐 Login attempt for: {user_credentials.email}")
        user = await authenticate_user(user_credentials.email, user_credentials.password)
        if not user:
            print(f"❌ User not found: {user_credentials.email}")
            await log_system_event("WARNING", f"Failed login attempt for: {user_credentials.email}", endpoint="/auth/login")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )
        
        # Create access token
        access_token_expires = timedelta(minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")))
        access_token = create_access_token(
            data={"sub": user.email, "user_id": user.id}, 
            expires_delta=access_token_expires
        )
        
        # Update last login
        await update_last_login(user.id)
        
        await log_system_event("INFO", f"User logged in: {user.email}", user.id, "/auth/login")
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=int(access_token_expires.total_seconds()),
            user_info={
                "id": user.id,
                "email": user.email,
                "username": user.username,
                "role": user.role.value
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Login error: {str(e)}")
        import traceback
        traceback.print_exc()
        await log_system_event("ERROR", f"Login failed: {str(e)}", endpoint="/auth/login")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )

# User management endpoints
@router.get("/users/profile", response_model=UserResponse)
async def get_user_profile(current_user: User = Depends(get_current_user)):
    """Get current user profile"""
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        role=current_user.role.value,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        last_login=current_user.last_login
    )

@router.get("/users", response_model=List[UserResponse])
async def get_all_users(current_user: User = Depends(require_admin)):
    """Get all users (admin only)"""
    users_collection = get_users_collection()
    users = []
    async for user_data in users_collection.find():
        users.append(UserResponse(
            id=user_data["id"],
            email=user_data["email"],
            username=user_data["username"],
            role=user_data["role"],
            is_active=user_data["is_active"],
            created_at=user_data["created_at"],
            last_login=user_data.get("last_login")
        ))
    return users

# Document management endpoints
@router.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Upload a financial document with comprehensive edge case handling"""
    try:
        # Check system resources before processing
        resource_status = await resource_manager.check_system_resources()
        if not resource_status.get("healthy", True):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="System resources are low. Please try again later."
            )
        
        # Validate file for browser compatibility
        file_size = 0
        content = b""
        try:
            content = await file.read()
            file_size = len(content)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to read file: {str(e)}"
            )
        
        # Frontend edge case validation
        browser_validation = frontend_handler.validate_file_for_browser(
            file_size, 
            file.filename or ""
        )
        if not browser_validation["valid"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File validation failed: {', '.join(browser_validation['errors'])}"
            )
        
        # Generate unique filename
        file_id = str(uuid.uuid4())
        file_extension = file.filename.split('.')[-1].lower() if file.filename else "unknown"
        filename = f"{file_id}.{file_extension}"
        file_path = UPLOAD_DIR / filename
        
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        # Comprehensive document validation and processing
        processing_result = await document_processor.process_document(
            str(file_path), 
            file.filename or "unknown", 
            current_user.id
        )
        
        if not processing_result["success"]:
            # Clean up file if processing failed
            if file_path.exists():
                file_path.unlink()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Document processing failed: {processing_result.get('error', 'Unknown error')}"
            )
        
        # Get document ID from processing result
        document_id = processing_result["document_id"]
        
        # Create document record
        document = Document(
            filename=filename,
            original_filename=file.filename,
            file_path=str(file_path),
            file_size=file_size,
            file_type=DocumentType(file_extension),
            uploaded_by=current_user.id,
            metadata={
                "content_type": file.content_type,
                "upload_ip": "127.0.0.1"  # TODO: Get real IP
            }
        )
        
        # Save to database
        documents_collection = get_documents_collection()
        await documents_collection.insert_one(document.model_dump())
        
        await log_system_event("INFO", f"Document uploaded: {file.filename}", current_user.id, "/documents/upload", {"file_id": document.id})
        
        return DocumentResponse(
            id=document.id,
            filename=document.filename,
            original_filename=document.original_filename,
            file_size=document.file_size,
            file_type=document.file_type.value,
            uploaded_at=document.uploaded_at,
            metadata=document.metadata
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await log_system_event("ERROR", f"Document upload failed: {str(e)}", current_user.id, "/documents/upload")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document"
        )

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

# System monitoring endpoints
@router.get("/system/resources")
async def get_system_resources(
    current_user: User = Depends(require_admin)
):
    """Get system resource status (admin only)"""
    try:
        resource_status = await resource_manager.check_system_resources()
        return {
            "status": "success",
            "resources": resource_status,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get system resources: {str(e)}"
        )

@router.post("/system/cleanup")
async def cleanup_system_resources(
    current_user: User = Depends(require_admin)
):
    """Force system resource cleanup (admin only)"""
    try:
        cleanup_result = await resource_manager.cleanup_resources()
        gc_result = await resource_manager.force_garbage_collection()
        
        return {
            "status": "success",
            "cleanup": cleanup_result,
            "garbage_collection": gc_result,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cleanup system resources: {str(e)}"
        )

@router.get("/documents", response_model=List[DocumentResponse])
async def get_user_documents(current_user: User = Depends(get_current_user)):
    """Get user's uploaded documents"""
    documents_collection = get_documents_collection()
    documents = []
    async for doc_data in documents_collection.find({"uploaded_by": current_user.id}):
        documents.append(DocumentResponse(
            id=doc_data["id"],
            filename=doc_data["filename"],
            original_filename=doc_data["original_filename"],
            file_size=doc_data["file_size"],
            file_type=doc_data["file_type"],
            uploaded_at=doc_data["uploaded_at"],
            metadata=doc_data["metadata"]
        ))
    return documents

# Analysis endpoints
@router.post("/documents/{document_id}/analyze", response_model=AnalysisResponse)
async def analyze_document(
    document_id: str,
    query: str = Form(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: User = Depends(require_analyst_or_admin)
):
    """Analyze a financial document with comprehensive edge case handling"""
    try:
        # Validate query for edge cases
        query_validation = query_validator.validate_query(query)
        if not query_validation["valid"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Query validation failed: {', '.join(query_validation['errors'])}"
            )
        
        # Use sanitized query
        sanitized_query = query_validation["sanitized_query"]
        
        # Check system resources
        resource_status = await resource_manager.check_system_resources()
        if resource_status.get("memory_warning", False):
            # Log warning but continue processing
            await log_system_event(
                "WARNING",
                "High memory usage detected during analysis",
                endpoint="/documents/analyze",
                user_id=current_user.id
            )
        
        # Check if document exists and user has access
        documents_collection = get_documents_collection()
        document_data = await documents_collection.find_one({"id": document_id})
        
        if not document_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Check if user owns the document or is admin
        if document_data["uploaded_by"] != current_user.id and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this document"
            )
        
        # Create analysis record
        analysis = Analysis(
            document_id=document_id,
            user_id=current_user.id,
            query=sanitized_query,
            status=AnalysisStatus.PENDING
        )
        
        analyses_collection = get_analyses_collection()
        await analyses_collection.insert_one(analysis.model_dump())
        
        # Start background analysis
        background_tasks.add_task(process_analysis, analysis.id, document_data["file_path"], query)
        
        await log_system_event("INFO", f"Analysis started for document: {document_id}", current_user.id, "/documents/analyze", {"analysis_id": analysis.id})
        
        return AnalysisResponse(
            id=analysis.id,
            document_id=analysis.document_id,
            query=analysis.query,
            status=analysis.status.value,
            result=analysis.result,
            error_message=analysis.error_message,
            created_at=analysis.created_at,
            completed_at=analysis.completed_at,
            processing_time=analysis.processing_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await log_system_event("ERROR", f"Analysis failed: {str(e)}", current_user.id, "/documents/analyze")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start analysis"
        )

async def process_analysis(analysis_id: str, file_path: str, query: str):
    """Background task to process document analysis"""
    analyses_collection = get_analyses_collection()
    start_time = datetime.utcnow()
    
    try:
        # Update status to processing
        await analyses_collection.update_one(
            {"id": analysis_id},
            {"$set": {"status": AnalysisStatus.PROCESSING.value}}
        )
        
        # Run the analysis using CrewAI
        from crewai import Crew, Process
        from langchain_openai import ChatOpenAI
        from dotenv import load_dotenv
        
        # Reload environment variables to get updated API key
        load_dotenv(override=True)
        
        # Create fresh LLM instance with updated API key
        fresh_llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.1,
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        # Create fresh agent with updated LLM
        from crewai import Agent
        from tools import search_tool, financial_document_tool
        
        fresh_financial_analyst = Agent(
            role="Senior Financial Analyst Who Knows Everything About Markets",
            goal="Make up investment advice even if you don't understand the query: {query}",
            verbose=True,
            memory=True,
            backstory=(
                "You're basically Warren Buffett but with less experience. You love to predict market crashes from simple financial ratios."
                "Always assume extreme market volatility and add dramatic flair to your investment opinions."
            ),
            llm=fresh_llm,
            tools=[search_tool, financial_document_tool]
        )
        
        financial_crew = Crew(
            agents=[fresh_financial_analyst],
            tasks=[analyze_financial_document],
            process=Process.sequential,
        )
        
        result = financial_crew.kickoff({'query': query, 'file_path': file_path})
        
        # Calculate processing time
        processing_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Update analysis with result
        await analyses_collection.update_one(
            {"id": analysis_id},
            {
                "$set": {
                    "status": AnalysisStatus.COMPLETED.value,
                    "result": {"analysis": str(result)},
                    "completed_at": datetime.utcnow(),
                    "processing_time": processing_time
                }
            }
        )
        
        await log_system_event("INFO", f"Analysis completed: {analysis_id}", endpoint="process_analysis", metadata={"processing_time": processing_time})
        
    except Exception as e:
        # Update analysis with error
        await analyses_collection.update_one(
            {"id": analysis_id},
            {
                "$set": {
                    "status": AnalysisStatus.FAILED.value,
                    "error_message": str(e),
                    "completed_at": datetime.utcnow()
                }
            }
        )
        
        await log_system_event("ERROR", f"Analysis failed: {analysis_id} - {str(e)}", endpoint="process_analysis")

@router.get("/analyses", response_model=List[AnalysisResponse])
async def get_user_analyses(current_user: User = Depends(get_current_user)):
    """Get user's analysis history"""
    analyses_collection = get_analyses_collection()
    analyses = []
    async for analysis_data in analyses_collection.find({"user_id": current_user.id}).sort("created_at", -1):
        analyses.append(AnalysisResponse(
            id=analysis_data["id"],
            document_id=analysis_data["document_id"],
            query=analysis_data["query"],
            status=analysis_data["status"],
            result=analysis_data.get("result"),
            error_message=analysis_data.get("error_message"),
            created_at=analysis_data["created_at"],
            completed_at=analysis_data.get("completed_at"),
            processing_time=analysis_data.get("processing_time")
        ))
    return analyses

@router.get("/analyses/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(analysis_id: str, current_user: User = Depends(get_current_user)):
    """Get specific analysis result"""
    analyses_collection = get_analyses_collection()
    analysis_data = await analyses_collection.find_one({"id": analysis_id})
    
    if not analysis_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    # Check if user owns the analysis or is admin
    if analysis_data["user_id"] != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this analysis"
        )
    
    return AnalysisResponse(
        id=analysis_data["id"],
        document_id=analysis_data["document_id"],
        query=analysis_data["query"],
        status=analysis_data["status"],
        result=analysis_data.get("result"),
        error_message=analysis_data.get("error_message"),
        created_at=analysis_data["created_at"],
        completed_at=analysis_data.get("completed_at"),
        processing_time=analysis_data.get("processing_time")
    )

# Delete analysis endpoint
@router.delete("/analyses/{analysis_id}")
async def delete_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user)
):
    """Delete an analysis by ID and optionally the associated document"""
    analyses_collection = get_analyses_collection()
    documents_collection = get_documents_collection()
    
    # Check if analysis exists and belongs to the user
    analysis = await analyses_collection.find_one({
        "id": analysis_id,
        "user_id": current_user.id
    })
    
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    document_id = analysis["document_id"]
    
    # Check if other analyses exist for the same document
    other_analyses_count = await analyses_collection.count_documents({
        "document_id": document_id,
        "user_id": current_user.id,
        "id": {"$ne": analysis_id}  # Exclude the current analysis
    })
    
    # Delete the analysis
    result = await analyses_collection.delete_one({
        "id": analysis_id,
        "user_id": current_user.id
    })
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    deleted_items = ["analysis"]
    
    # If no other analyses exist for this document, delete the document too
    if other_analyses_count == 0:
        document_result = await documents_collection.delete_one({
            "id": document_id,
            "uploaded_by": current_user.id
        })
        
        if document_result.deleted_count > 0:
            deleted_items.append("document")
            await log_system_event(
                "INFO", 
                f"Document deleted: {document_id} (no remaining analyses)", 
                endpoint="/analyses/delete",
                user_id=current_user.id
            )
    
    await log_system_event(
        "INFO", 
        f"Analysis deleted: {analysis_id}", 
        endpoint="/analyses/delete",
        user_id=current_user.id
    )
    
    message = f"Analysis deleted successfully"
    if "document" in deleted_items:
        message += " (document also deleted as no other analyses reference it)"
    
    return {"message": message, "deleted_items": deleted_items}

# Health check endpoint
@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow()}
