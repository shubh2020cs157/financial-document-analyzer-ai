"""
Celery Background Job Processing System
Handles long-running tasks and background processing
"""

import os
from celery import Celery
from celery.schedules import crontab
from datetime import datetime, timedelta
import asyncio
from typing import Dict, Any, Optional

# Celery configuration
CELERY_BROKER_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Create Celery app
celery_app = Celery(
    "financial_analyzer",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["celery_app"]
)

# Add current directory to Python path for imports
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load environment variables for Celery workers
from dotenv import load_dotenv
load_dotenv()

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # 1 hour
    task_routes={
        "celery_app.process_document_analysis": {"queue": "analysis"},
        "celery_app.cleanup_old_files": {"queue": "maintenance"},
        "celery_app.generate_reports": {"queue": "reports"},
        "celery_app.send_notifications": {"queue": "notifications"},
    },
    beat_schedule={
        "cleanup-old-files": {
            "task": "celery_app.cleanup_old_files",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
        "generate-daily-reports": {
            "task": "celery_app.generate_daily_reports",
            "schedule": crontab(hour=6, minute=0),  # Daily at 6 AM
        },
        "health-check": {
            "task": "celery_app.health_check",
            "schedule": 60.0,  # Every minute
        },
    }
)

@celery_app.task(bind=True, name="celery_app.process_document_analysis")
def process_document_analysis(self, analysis_id: str, file_path: str, query: str, user_id: str):
    """
    Process document analysis in background
    This is the main task for document analysis
    """
    try:
        # Update task status
        self.update_state(
            state="PROGRESS",
            meta={"current": 0, "total": 100, "status": "Starting analysis..."}
        )
        
        # Import here to avoid circular imports
        from agents import financial_analyst
        from task import analyze_financial_document
        from database import get_analyses_collection, AnalysisStatus
        from monitoring import llm_observability
        
        # Update progress
        self.update_state(
            state="PROGRESS",
            meta={"current": 10, "total": 100, "status": "Initializing CrewAI..."}
        )
        
        # Run analysis with monitoring
        with llm_observability.monitor_llm_call("gpt-4o-mini", "openai") as monitor:
            from crewai import Crew, Process
            
            financial_crew = Crew(
                agents=[financial_analyst],
                tasks=[analyze_financial_document],
                process=Process.sequential,
            )
            
            self.update_state(
                state="PROGRESS",
                meta={"current": 30, "total": 100, "status": "Running AI analysis..."}
            )
            
            result = financial_crew.kickoff({'query': query, 'file_path': file_path})
            
            self.update_state(
                state="PROGRESS",
                meta={"current": 80, "total": 100, "status": "Processing results..."}
            )
            
            # Update analysis in database
            asyncio.run(update_analysis_result(analysis_id, result, "completed"))
            
            self.update_state(
                state="PROGRESS",
                meta={"current": 100, "total": 100, "status": "Analysis completed!"}
            )
            
            return {
                "status": "completed",
                "result": str(result),
                "analysis_id": analysis_id,
                "processing_time": (datetime.utcnow() - datetime.utcnow()).total_seconds()
            }
    
    except Exception as e:
        # Update analysis with error
        asyncio.run(update_analysis_result(analysis_id, None, "failed", str(e)))
        
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "analysis_id": analysis_id}
        )
        raise

async def update_analysis_result(analysis_id: str, result: Any, status: str, error_message: str = None):
    """Update analysis result in database"""
    try:
        from database import get_analyses_collection, AnalysisStatus
        
        analyses_collection = get_analyses_collection()
        update_data = {
            "status": status,
            "completed_at": datetime.utcnow()
        }
        
        if result:
            update_data["result"] = {"analysis": str(result)}
        
        if error_message:
            update_data["error_message"] = error_message
        
        await analyses_collection.update_one(
            {"id": analysis_id},
            {"$set": update_data}
        )
    except Exception as e:
        print(f"❌ Failed to update analysis result: {e}")

@celery_app.task(name="celery_app.cleanup_old_files")
def cleanup_old_files():
    """
    Clean up old uploaded files and temporary data
    Runs daily to maintain system hygiene
    """
    try:
        from pathlib import Path
        from database import get_documents_collection
        import asyncio
        
        async def cleanup():
            # Get files older than 30 days
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            documents_collection = get_documents_collection()
            old_docs = await documents_collection.find({
                "uploaded_at": {"$lt": cutoff_date}
            }).to_list(None)
            
            deleted_count = 0
            for doc in old_docs:
                try:
                    # Delete file from filesystem
                    file_path = Path(doc["file_path"])
                    if file_path.exists():
                        file_path.unlink()
                    
                    # Delete from database
                    await documents_collection.delete_one({"id": doc["id"]})
                    deleted_count += 1
                except Exception as e:
                    print(f"❌ Failed to delete file {doc['filename']}: {e}")
            
            return {"deleted_files": deleted_count}
        
        return asyncio.run(cleanup())
    
    except Exception as e:
        print(f"❌ Cleanup task failed: {e}")
        return {"error": str(e)}

@celery_app.task(name="celery_app.generate_daily_reports")
def generate_daily_reports():
    """
    Generate daily system reports
    """
    try:
        from database import get_documents_collection, get_analyses_collection, get_system_logs_collection
        import asyncio
        
        async def generate_report():
            yesterday = datetime.utcnow() - timedelta(days=1)
            
            # Get statistics
            docs_collection = get_documents_collection()
            analyses_collection = get_analyses_collection()
            logs_collection = get_system_logs_collection()
            
            # Document statistics
            total_docs = await docs_collection.count_documents({})
            docs_today = await docs_collection.count_documents({
                "uploaded_at": {"$gte": yesterday}
            })
            
            # Analysis statistics
            total_analyses = await analyses_collection.count_documents({})
            analyses_today = await analyses_collection.count_documents({
                "created_at": {"$gte": yesterday}
            })
            completed_analyses = await analyses_collection.count_documents({
                "status": "completed",
                "created_at": {"$gte": yesterday}
            })
            
            # Error statistics
            error_logs = await logs_collection.count_documents({
                "level": "ERROR",
                "timestamp": {"$gte": yesterday}
            })
            
            report = {
                "date": yesterday.strftime("%Y-%m-%d"),
                "documents": {
                    "total": total_docs,
                    "uploaded_today": docs_today
                },
                "analyses": {
                    "total": total_analyses,
                    "started_today": analyses_today,
                    "completed_today": completed_analyses,
                    "success_rate": (completed_analyses / analyses_today * 100) if analyses_today > 0 else 0
                },
                "system": {
                    "errors_today": error_logs
                }
            }
            
            # Store report
            await logs_collection.insert_one({
                "type": "daily_report",
                "level": "INFO",
                "message": "Daily system report generated",
                "timestamp": datetime.utcnow(),
                "metadata": report
            })
            
            return report
        
        return asyncio.run(generate_report())
    
    except Exception as e:
        print(f"❌ Report generation failed: {e}")
        return {"error": str(e)}

@celery_app.task(name="celery_app.send_notifications")
def send_notifications(user_id: str, notification_type: str, data: Dict[str, Any]):
    """
    Send notifications to users
    """
    try:
        # This would integrate with email/SMS/push notification services
        # For now, we'll just log the notification
        
        from database import get_system_logs_collection
        import asyncio
        
        async def send():
            logs_collection = get_system_logs_collection()
            await logs_collection.insert_one({
                "type": "notification",
                "level": "INFO",
                "message": f"Notification sent: {notification_type}",
                "user_id": user_id,
                "timestamp": datetime.utcnow(),
                "metadata": data
            })
        
        asyncio.run(send())
        return {"status": "sent", "type": notification_type}
    
    except Exception as e:
        print(f"❌ Notification failed: {e}")
        return {"error": str(e)}

@celery_app.task(name="celery_app.health_check")
def health_check():
    """
    System health check task
    """
    try:
        from database import connect_to_mongo, close_mongo_connection
        from cache import cache_health_check
        import asyncio
        
        async def check():
            # Check database connection
            try:
                await connect_to_mongo()
                db_status = "healthy"
                await close_mongo_connection()
            except Exception as e:
                db_status = f"error: {e}"
            
            # Check cache (synchronous for Celery)
            try:
                import redis
                redis_client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
                info = redis_client.info()
                cache_status = {
                    "status": "healthy",
                    "stats": {
                        "connected_clients": info.get("connected_clients", 0),
                        "used_memory": info.get("used_memory_human", "0B"),
                        "keyspace_hits": info.get("keyspace_hits", 0),
                        "keyspace_misses": info.get("keyspace_misses", 0),
                        "total_commands_processed": info.get("total_commands_processed", 0)
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            except Exception as e:
                cache_status = {"status": "error", "message": str(e)}
            
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "database": db_status,
                "cache": cache_status,
                "celery": "healthy"
            }
        
        return asyncio.run(check())
    
    except Exception as e:
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "status": "error",
            "error": str(e)
        }

@celery_app.task(name="celery_app.bulk_analysis")
def bulk_analysis(document_ids: list, query: str, user_id: str):
    """
    Process multiple documents in bulk
    """
    try:
        results = []
        total = len(document_ids)
        
        for i, doc_id in enumerate(document_ids):
            # Process each document
            result = process_document_analysis.delay(
                f"bulk_{doc_id}_{int(datetime.utcnow().timestamp())}",
                f"documents/{doc_id}",
                query,
                user_id
            )
            results.append(result)
        
        return {
            "status": "started",
            "total_documents": total,
            "task_ids": [r.id for r in results]
        }
    
    except Exception as e:
        return {"error": str(e)}

# Task monitoring utilities
def get_task_status(task_id: str) -> Dict[str, Any]:
    """Get status of a Celery task"""
    try:
        result = celery_app.AsyncResult(task_id)
        return {
            "task_id": task_id,
            "status": result.status,
            "result": result.result if result.ready() else None,
            "info": result.info
        }
    except Exception as e:
        return {"error": str(e)}

def cancel_task(task_id: str) -> bool:
    """Cancel a running task"""
    try:
        celery_app.control.revoke(task_id, terminate=True)
        return True
    except Exception as e:
        print(f"❌ Failed to cancel task {task_id}: {e}")
        return False

# Worker management
def get_worker_stats() -> Dict[str, Any]:
    """Get Celery worker statistics"""
    try:
        inspect = celery_app.control.inspect()
        return {
            "active": inspect.active(),
            "scheduled": inspect.scheduled(),
            "reserved": inspect.reserved(),
            "stats": inspect.stats()
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    celery_app.start()
