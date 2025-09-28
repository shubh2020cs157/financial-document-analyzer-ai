"""
Comprehensive Edge Case Handling System
Handles all edge cases mentioned in requirements
"""

import os
import asyncio
import aiofiles
import PyPDF2
import pdfplumber
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import hashlib
import mimetypes
from PIL import Image
import logging
import re
import gc
import psutil
import concurrent.futures
from functools import lru_cache

# Optional imports with fallbacks
try:
    import magic
    MAGIC_AVAILABLE = True
except ImportError:
    MAGIC_AVAILABLE = False
    print("⚠️ python-magic not available, using fallback MIME detection")

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    print("⚠️ pytesseract not available, OCR features disabled")

try:
    from langdetect import detect, LangDetectException
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    print("⚠️ langdetect not available, language detection disabled")

from database import get_documents_collection, get_system_logs_collection
from cache import DocumentCache

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentValidator:
    """Comprehensive document validation and processing"""
    
    def __init__(self):
        self.max_file_size = int(os.getenv("MAX_FILE_SIZE_MB", "100")) * 1024 * 1024
        self.max_query_length = int(os.getenv("MAX_QUERY_LENGTH", "10000"))
        self.allowed_mime_types = [
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-excel"
        ]
        self.supported_languages = ["en", "es", "fr", "de", "it", "pt", "zh", "ja", "ko", "ar", "hi", "ru"]
        self.ocr_quality_threshold = 0.7  # Minimum OCR confidence threshold
    
    async def validate_document(self, file_path: str, original_filename: str) -> Dict[str, Any]:
        """Comprehensive document validation"""
        validation_result = {
            "valid": True,
            "warnings": [],
            "errors": [],
            "metadata": {},
            "processing_notes": []
        }
        
        try:
            # Check file existence
            if not Path(file_path).exists():
                validation_result["valid"] = False
                validation_result["errors"].append("File does not exist")
                return validation_result
            
            # Check file size
            file_size = Path(file_path).stat().st_size
            if file_size > self.max_file_size:
                validation_result["valid"] = False
                validation_result["errors"].append(f"File too large: {file_size / (1024*1024):.2f}MB > {self.max_file_size / (1024*1024)}MB")
                return validation_result
            
            # Check if file is empty
            if file_size == 0:
                validation_result["valid"] = False
                validation_result["errors"].append("File is empty")
                return validation_result
            
            # Detect MIME type
            if MAGIC_AVAILABLE:
                try:
                    mime_type = magic.from_file(file_path, mime=True)
                except Exception as e:
                    logger.warning(f"Magic MIME detection failed: {e}")
                    mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
            else:
                mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
            
            validation_result["metadata"]["mime_type"] = mime_type
            
            if mime_type not in self.allowed_mime_types:
                validation_result["valid"] = False
                validation_result["errors"].append(f"Unsupported file type: {mime_type}")
                return validation_result
            
            # File-specific validation
            if mime_type == "application/pdf":
                pdf_validation = await self._validate_pdf(file_path)
                validation_result.update(pdf_validation)
            elif mime_type in ["application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
                doc_validation = await self._validate_document_file(file_path)
                validation_result.update(doc_validation)
            
            # Check for malicious content
            security_check = await self._security_scan(file_path)
            validation_result.update(security_check)
            
            # Generate file hash
            file_hash = await self._generate_file_hash(file_path)
            validation_result["metadata"]["file_hash"] = file_hash
            
            # Check for duplicate files
            duplicate_check = await self._check_duplicate(file_hash)
            if duplicate_check["is_duplicate"]:
                validation_result["warnings"].append("Duplicate file detected")
                validation_result["metadata"]["duplicate_of"] = duplicate_check["original_id"]
            
            # Language detection for non-English documents
            if mime_type == "application/pdf":
                language_info = await self._detect_document_language(file_path)
                validation_result["metadata"]["language"] = language_info
                if language_info.get("language") != "en":
                    validation_result["warnings"].append(f"Non-English document detected: {language_info.get('language', 'unknown')}")
            
            return validation_result
        
        except Exception as e:
            logger.error(f"Document validation failed: {e}")
            validation_result["valid"] = False
            validation_result["errors"].append(f"Validation error: {str(e)}")
            return validation_result
    
    async def _validate_pdf(self, file_path: str) -> Dict[str, Any]:
        """Validate PDF-specific properties"""
        result = {"valid": True, "warnings": [], "errors": [], "metadata": {}}
        
        try:
            # Check if PDF is corrupted
            with open(file_path, 'rb') as file:
                try:
                    pdf_reader = PyPDF2.PdfReader(file)
                    result["metadata"]["page_count"] = len(pdf_reader.pages)
                    result["metadata"]["is_encrypted"] = pdf_reader.is_encrypted
                    
                    if pdf_reader.is_encrypted:
                        result["valid"] = False
                        result["errors"].append("Password-protected PDF not supported")
                        return result
                    
                    # Check for empty pages
                    empty_pages = 0
                    for page_num, page in enumerate(pdf_reader.pages):
                        text = page.extract_text().strip()
                        if not text:
                            empty_pages += 1
                    
                    if empty_pages > 0:
                        result["warnings"].append(f"{empty_pages} empty pages detected")
                    
                    # Check for scanned documents
                    if result["metadata"]["page_count"] > 0:
                        first_page = pdf_reader.pages[0]
                        text = first_page.extract_text().strip()
                        if len(text) < 100:  # Likely scanned
                            result["warnings"].append("Document appears to be scanned - OCR quality may vary")
                            result["metadata"]["is_scanned"] = True
                            
                            # Assess OCR quality for scanned documents
                            ocr_quality = await self._assess_ocr_quality(file_path)
                            result["metadata"]["ocr_quality"] = ocr_quality
                            
                            if not ocr_quality.get("is_acceptable", False):
                                result["warnings"].append(f"Poor OCR quality detected: {ocr_quality.get('recommendation', 'Unknown')}")
                        else:
                            result["metadata"]["is_scanned"] = False
                    
                except PyPDF2.errors.PdfReadError as e:
                    result["valid"] = False
                    result["errors"].append(f"Corrupted PDF: {str(e)}")
                    return result
            
            # Additional validation with pdfplumber
            try:
                with pdfplumber.open(file_path) as pdf:
                    total_text_length = 0
                    table_count = 0
                    
                    for page in pdf.pages:
                        text = page.extract_text() or ""
                        total_text_length += len(text)
                        
                        tables = page.extract_tables()
                        table_count += len(tables)
                    
                    result["metadata"]["total_text_length"] = total_text_length
                    result["metadata"]["table_count"] = table_count
                    
                    if total_text_length < 50:
                        result["warnings"].append("Very little text content detected")
                    
                    if table_count > 10:
                        result["warnings"].append("Document contains many tables - processing may take longer")
            
            except Exception as e:
                result["warnings"].append(f"Additional PDF validation failed: {str(e)}")
        
        except Exception as e:
            result["valid"] = False
            result["errors"].append(f"PDF validation error: {str(e)}")
        
        return result
    
    async def _validate_document_file(self, file_path: str) -> Dict[str, Any]:
        """Validate Word document files"""
        result = {"valid": True, "warnings": [], "errors": [], "metadata": {}}
        
        try:
            # Basic file structure validation
            # Note: Full Word document validation would require python-docx
            # For now, we'll do basic checks
            
            result["metadata"]["file_type"] = "word_document"
            result["warnings"].append("Word document processing is limited - consider converting to PDF")
        
        except Exception as e:
            result["valid"] = False
            result["errors"].append(f"Document validation error: {str(e)}")
        
        return result
    
    async def _security_scan(self, file_path: str) -> Dict[str, Any]:
        """Basic security scanning"""
        result = {"valid": True, "warnings": [], "errors": [], "metadata": {}}
        
        try:
            # Check for suspicious file patterns
            with open(file_path, 'rb') as file:
                content = file.read(1024)  # Read first 1KB
                
                # Check for executable signatures
                executable_signatures = [
                    b'MZ',  # PE executable
                    b'\x7fELF',  # ELF executable
                    b'\xfe\xed\xfa',  # Mach-O executable
                ]
                
                for sig in executable_signatures:
                    if content.startswith(sig):
                        result["valid"] = False
                        result["errors"].append("File appears to be an executable - not allowed")
                        return result
                
                # Check for embedded scripts
                script_patterns = [
                    b'<script',
                    b'javascript:',
                    b'vbscript:',
                    b'<?php',
                    b'#!/bin/',
                ]
                
                for pattern in script_patterns:
                    if pattern in content.lower():
                        result["warnings"].append("File contains script-like content")
                        break
            
            # Check file extension vs MIME type
            file_extension = Path(file_path).suffix.lower()
            expected_extensions = {
                "application/pdf": [".pdf"],
                "application/msword": [".doc"],
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"]
            }
            
            mime_type = result.get("metadata", {}).get("mime_type", "")
            if mime_type in expected_extensions:
                if file_extension not in expected_extensions[mime_type]:
                    result["warnings"].append(f"File extension {file_extension} doesn't match MIME type {mime_type}")
        
        except Exception as e:
            result["warnings"].append(f"Security scan warning: {str(e)}")
        
        return result
    
    async def _generate_file_hash(self, file_path: str) -> str:
        """Generate SHA-256 hash of file"""
        try:
            hash_sha256 = hashlib.sha256()
            async with aiofiles.open(file_path, 'rb') as f:
                while chunk := await f.read(8192):
                    hash_sha256.update(chunk)
            return hash_sha256.hexdigest()
        except Exception as e:
            logger.error(f"Failed to generate file hash: {e}")
            return ""
    
    async def _check_duplicate(self, file_hash: str) -> Dict[str, Any]:
        """Check for duplicate files"""
        try:
            documents_collection = get_documents_collection()
            existing_doc = await documents_collection.find_one({"metadata.file_hash": file_hash})
            
            if existing_doc:
                return {
                    "is_duplicate": True,
                    "original_id": existing_doc["id"],
                    "original_filename": existing_doc["original_filename"]
                }
            
            return {"is_duplicate": False}
        
        except Exception as e:
            logger.error(f"Duplicate check failed: {e}")
            return {"is_duplicate": False}
    
    async def _detect_document_language(self, file_path: str) -> Dict[str, Any]:
        """Detect document language using text extraction and language detection"""
        try:
            # Extract text from first few pages for language detection
            text_sample = ""
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages[:3]):  # Check first 3 pages
                    text = page.extract_text() or ""
                    text_sample += text + " "
                    if len(text_sample) > 1000:  # Enough text for detection
                        break
            
            if not text_sample.strip():
                return {"language": "unknown", "confidence": 0.0, "method": "no_text"}
            
            # Clean text for better detection
            text_sample = re.sub(r'[^\w\s]', ' ', text_sample)
            text_sample = re.sub(r'\s+', ' ', text_sample).strip()
            
            if len(text_sample) < 50:
                return {"language": "unknown", "confidence": 0.0, "method": "insufficient_text"}
            
            # Detect language
            if LANGDETECT_AVAILABLE:
                try:
                    detected_lang = detect(text_sample)
                    confidence = 0.8  # langdetect doesn't provide confidence, so we estimate
                    
                    return {
                        "language": detected_lang,
                        "confidence": confidence,
                        "method": "langdetect",
                        "text_sample_length": len(text_sample)
                    }
                except LangDetectException:
                    return {"language": "unknown", "confidence": 0.0, "method": "detection_failed"}
            else:
                # Fallback: simple heuristic based on character patterns
                if any(ord(char) > 127 for char in text_sample[:100]):
                    return {"language": "non-english", "confidence": 0.5, "method": "heuristic"}
                else:
                    return {"language": "en", "confidence": 0.6, "method": "heuristic"}
        
        except Exception as e:
            logger.error(f"Language detection failed: {e}")
            return {"language": "unknown", "confidence": 0.0, "method": "error", "error": str(e)}
    
    async def _assess_ocr_quality(self, file_path: str) -> Dict[str, Any]:
        """Assess OCR quality for scanned documents"""
        try:
            # Convert PDF pages to images and assess OCR quality
            import fitz  # PyMuPDF for better image extraction
            
            doc = fitz.open(file_path)
            ocr_results = []
            
            for page_num in range(min(3, len(doc))):  # Check first 3 pages
                page = doc[page_num]
                pix = page.get_pixmap()
                img_data = pix.tobytes("png")
                
                # Use PIL to process image
                from io import BytesIO
                img = Image.open(BytesIO(img_data))
                
                # Basic image quality assessment
                width, height = img.size
                aspect_ratio = width / height
                
                # Check if image is too small or has poor aspect ratio
                quality_score = 1.0
                if width < 800 or height < 600:
                    quality_score -= 0.3
                if aspect_ratio < 0.5 or aspect_ratio > 2.0:
                    quality_score -= 0.2
                
                # Convert to grayscale for OCR
                gray_img = img.convert('L')
                
                # Try OCR with confidence scoring
                if TESSERACT_AVAILABLE:
                    try:
                        ocr_data = pytesseract.image_to_data(gray_img, output_type=pytesseract.Output.DICT)
                        confidences = [int(conf) for conf in ocr_data['conf'] if int(conf) > 0]
                        
                        if confidences:
                            avg_confidence = sum(confidences) / len(confidences) / 100.0
                            quality_score = min(quality_score, avg_confidence)
                        
                        ocr_results.append({
                            "page": page_num + 1,
                            "quality_score": quality_score,
                            "avg_confidence": avg_confidence if confidences else 0.0,
                            "text_blocks": len(confidences)
                        })
                    except Exception as ocr_error:
                        logger.warning(f"OCR failed for page {page_num + 1}: {ocr_error}")
                        ocr_results.append({
                            "page": page_num + 1,
                            "quality_score": 0.0,
                            "error": str(ocr_error)
                        })
                else:
                    # Fallback: basic image quality assessment without OCR
                    ocr_results.append({
                        "page": page_num + 1,
                        "quality_score": quality_score,
                        "avg_confidence": 0.0,
                        "text_blocks": 0,
                        "note": "OCR not available, using image quality assessment only"
                    })
            
            doc.close()
            
            # Calculate overall quality
            if ocr_results:
                overall_quality = sum(r.get("quality_score", 0) for r in ocr_results) / len(ocr_results)
                return {
                    "overall_quality": overall_quality,
                    "is_acceptable": overall_quality >= self.ocr_quality_threshold,
                    "page_results": ocr_results,
                    "recommendation": "Good quality" if overall_quality >= 0.8 else 
                                    "Acceptable quality" if overall_quality >= 0.6 else 
                                    "Poor quality - may need manual review"
                }
            else:
                return {
                    "overall_quality": 0.0,
                    "is_acceptable": False,
                    "error": "No OCR results obtained"
                }
        
        except Exception as e:
            logger.error(f"OCR quality assessment failed: {e}")
            return {
                "overall_quality": 0.0,
                "is_acceptable": False,
                "error": str(e)
            }

class DocumentProcessor:
    """Advanced document processing with edge case handling"""
    
    def __init__(self):
        self.validator = DocumentValidator()
        self.max_concurrent_uploads = int(os.getenv("MAX_CONCURRENT_UPLOADS", "5"))
        self.current_uploads = 0
        self.upload_semaphore = asyncio.Semaphore(self.max_concurrent_uploads)
    
    async def process_document(self, file_path: str, original_filename: str, user_id: str) -> Dict[str, Any]:
        """Process document with comprehensive edge case handling"""
        async with self.upload_semaphore:
            self.current_uploads += 1
            
            try:
                # Validate document
                validation_result = await self.validator.validate_document(file_path, original_filename)
                
                if not validation_result["valid"]:
                    await self._log_processing_error(
                        user_id, 
                        original_filename, 
                        "validation_failed", 
                        validation_result["errors"]
                    )
                    return validation_result
                
                # Handle warnings
                if validation_result["warnings"]:
                    await self._log_processing_warning(
                        user_id, 
                        original_filename, 
                        validation_result["warnings"]
                    )
                
                # Process based on document type
                processing_result = await self._process_by_type(file_path, validation_result)
                
                # Store document metadata
                document_id = await self._store_document_metadata(
                    file_path, 
                    original_filename, 
                    user_id, 
                    validation_result["metadata"]
                )
                
                return {
                    "success": True,
                    "document_id": document_id,
                    "validation": validation_result,
                    "processing": processing_result
                }
            
            except Exception as e:
                logger.error(f"Document processing failed: {e}")
                await self._log_processing_error(user_id, original_filename, "processing_failed", [str(e)])
                return {
                    "success": False,
                    "error": str(e),
                    "validation": validation_result if 'validation_result' in locals() else {}
                }
            
            finally:
                self.current_uploads -= 1
    
    async def _process_by_type(self, file_path: str, validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Process document based on its type"""
        mime_type = validation_result["metadata"].get("mime_type", "")
        
        if mime_type == "application/pdf":
            return await self._process_pdf(file_path, validation_result)
        elif mime_type in ["application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
            return await self._process_word_document(file_path, validation_result)
        else:
            return {"error": "Unsupported file type"}
    
    async def _process_pdf(self, file_path: str, validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Process PDF with advanced handling"""
        result = {"type": "pdf", "pages_processed": 0, "text_extracted": False}
        
        try:
            # Handle scanned documents
            if validation_result["metadata"].get("is_scanned", False):
                result["ocr_required"] = True
                result["ocr_quality"] = "unknown"
                # Note: OCR implementation would go here
            
            # Extract text content
            with pdfplumber.open(file_path) as pdf:
                extracted_text = ""
                for page_num, page in enumerate(pdf.pages):
                    try:
                        text = page.extract_text() or ""
                        extracted_text += text + "\n"
                        result["pages_processed"] += 1
                    except Exception as e:
                        logger.warning(f"Failed to extract text from page {page_num}: {e}")
                
                if extracted_text.strip():
                    result["text_extracted"] = True
                    result["text_length"] = len(extracted_text)
                    result["preview"] = extracted_text[:500] + "..." if len(extracted_text) > 500 else extracted_text
                else:
                    result["text_extracted"] = False
                    result["warning"] = "No text content could be extracted"
            
            # Extract tables
            table_data = []
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()
                    for table_num, table in enumerate(tables):
                        table_data.append({
                            "page": page_num + 1,
                            "table": table_num + 1,
                            "rows": len(table),
                            "columns": len(table[0]) if table else 0
                        })
            
            result["tables"] = table_data
            result["table_count"] = len(table_data)
        
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"PDF processing failed: {e}")
        
        return result
    
    async def _process_word_document(self, file_path: str, validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Process Word document"""
        result = {
            "type": "word_document",
            "warning": "Word document processing is limited - consider converting to PDF for better results"
        }
        
        # Note: Full Word document processing would require python-docx
        # For now, we'll return basic information
        
        return result
    
    async def _store_document_metadata(
        self, 
        file_path: str, 
        original_filename: str, 
        user_id: str, 
        metadata: Dict[str, Any]
    ) -> str:
        """Store document metadata in database"""
        try:
            from database import Document, DocumentType, get_documents_collection
            import uuid
            
            file_extension = Path(file_path).suffix.lower().lstrip('.')
            document_id = str(uuid.uuid4())
            
            document = Document(
                id=document_id,
                filename=Path(file_path).name,
                original_filename=original_filename,
                file_path=file_path,
                file_size=Path(file_path).stat().st_size,
                file_type=DocumentType(file_extension),
                uploaded_by=user_id,
                metadata=metadata
            )
            
            documents_collection = get_documents_collection()
            await documents_collection.insert_one(document.model_dump())
            
            # Cache document metadata
            await DocumentCache.set_document_metadata(document_id, document.model_dump())
            
            return document_id
        
        except Exception as e:
            logger.error(f"Failed to store document metadata: {e}")
            raise
    
    async def _log_processing_error(self, user_id: str, filename: str, error_type: str, errors: List[str]):
        """Log document processing errors"""
        try:
            logs_collection = get_system_logs_collection()
            await logs_collection.insert_one({
                "type": "document_processing_error",
                "level": "ERROR",
                "message": f"Document processing failed: {filename}",
                "user_id": user_id,
                "timestamp": datetime.utcnow(),
                "metadata": {
                    "filename": filename,
                    "error_type": error_type,
                    "errors": errors
                }
            })
        except Exception as e:
            logger.error(f"Failed to log processing error: {e}")
    
    async def _log_processing_warning(self, user_id: str, filename: str, warnings: List[str]):
        """Log document processing warnings"""
        try:
            logs_collection = get_system_logs_collection()
            await logs_collection.insert_one({
                "type": "document_processing_warning",
                "level": "WARNING",
                "message": f"Document processing warnings: {filename}",
                "user_id": user_id,
                "timestamp": datetime.utcnow(),
                "metadata": {
                    "filename": filename,
                    "warnings": warnings
                }
            })
        except Exception as e:
            logger.error(f"Failed to log processing warning: {e}")

class QueryValidator:
    """Validate user queries for edge cases"""
    
    def __init__(self):
        self.max_query_length = int(os.getenv("MAX_QUERY_LENGTH", "10000"))
        self.min_query_length = 10
        self.blocked_patterns = [
            r'<script.*?>.*?</script>',
            r'javascript:',
            r'vbscript:',
            r'data:text/html',
            r'<iframe.*?>',
            r'<object.*?>',
            r'<embed.*?>',
        ]
    
    def validate_query(self, query: str) -> Dict[str, Any]:
        """Validate user query for security and length"""
        result = {
            "valid": True,
            "warnings": [],
            "errors": [],
            "sanitized_query": query
        }
        
        # Check query length
        if len(query) < self.min_query_length:
            result["valid"] = False
            result["errors"].append(f"Query too short (minimum {self.min_query_length} characters)")
        
        if len(query) > self.max_query_length:
            result["valid"] = False
            result["errors"].append(f"Query too long (maximum {self.max_query_length} characters)")
        
        # Check for malicious patterns
        for pattern in self.blocked_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                result["valid"] = False
                result["errors"].append("Query contains potentially malicious content")
                break
        
        # Check for excessive repetition
        words = query.split()
        if len(words) > 10:
            word_counts = {}
            for word in words:
                word_counts[word] = word_counts.get(word, 0) + 1
            
            max_repetition = max(word_counts.values())
            if max_repetition > len(words) * 0.3:  # More than 30% repetition
                result["warnings"].append("Query contains excessive repetition")
        
        # Sanitize query
        result["sanitized_query"] = re.sub(r'[<>"\']', '', query)
        
        return result

class SystemResourceManager:
    """Manage system resources and prevent exhaustion"""
    
    def __init__(self):
        self.max_memory_usage = int(os.getenv("MAX_MEMORY_USAGE_MB", "1024")) * 1024 * 1024
        self.max_disk_usage = int(os.getenv("MAX_DISK_USAGE_GB", "10")) * 1024 * 1024 * 1024
        self.memory_warning_threshold = 0.8  # 80% memory usage warning
    
    async def check_system_resources(self) -> Dict[str, Any]:
        """Check current system resource usage"""
        import psutil
        
        try:
            # Memory usage
            memory = psutil.virtual_memory()
            memory_usage = {
                "total": memory.total,
                "available": memory.available,
                "used": memory.used,
                "percentage": memory.percent
            }
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_usage = {
                "total": disk.total,
                "used": disk.used,
                "free": disk.free,
                "percentage": (disk.used / disk.total) * 100
            }
            
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Check for memory warnings
            memory_warning = memory_usage["percentage"] > (self.memory_warning_threshold * 100)
            
            return {
                "memory": memory_usage,
                "disk": disk_usage,
                "cpu_percent": cpu_percent,
                "healthy": (
                    memory_usage["percentage"] < 90 and
                    disk_usage["percentage"] < 90 and
                    cpu_percent < 90
                ),
                "memory_warning": memory_warning,
                "recommendations": self._get_resource_recommendations(memory_usage, disk_usage, cpu_percent)
            }
        
        except Exception as e:
            logger.error(f"Failed to check system resources: {e}")
            return {"error": str(e), "healthy": False}
    
    async def cleanup_resources(self):
        """Clean up system resources"""
        try:
            # Clean up temporary files
            temp_dir = Path("temp")
            if temp_dir.exists():
                for file in temp_dir.glob("*"):
                    if file.is_file():
                        file.unlink()
            
            # Clear old cache entries
            from cache import cache
            # Note: This would require implementing cache cleanup logic
            
            logger.info("System resources cleaned up")
        
        except Exception as e:
            logger.error(f"Failed to cleanup resources: {e}")
    
    def _get_resource_recommendations(self, memory_usage: Dict, disk_usage: Dict, cpu_percent: float) -> List[str]:
        """Get recommendations based on resource usage"""
        recommendations = []
        
        if memory_usage["percentage"] > 80:
            recommendations.append("High memory usage detected - consider reducing concurrent operations")
        
        if disk_usage["percentage"] > 80:
            recommendations.append("High disk usage detected - consider cleaning up temporary files")
        
        if cpu_percent > 80:
            recommendations.append("High CPU usage detected - consider reducing processing load")
        
        if not recommendations:
            recommendations.append("System resources are healthy")
        
        return recommendations
    
    async def force_garbage_collection(self):
        """Force garbage collection to free memory"""
        try:
            # Force garbage collection
            collected = gc.collect()
            logger.info(f"Garbage collection freed {collected} objects")
            
            # Log memory usage after cleanup
            memory = psutil.virtual_memory()
            logger.info(f"Memory usage after cleanup: {memory.percent}%")
            
            return {"collected_objects": collected, "memory_percent": memory.percent}
        except Exception as e:
            logger.error(f"Failed to perform garbage collection: {e}")
            return {"error": str(e)}

class FrontendEdgeCaseHandler:
    """Handle frontend-specific edge cases"""
    
    def __init__(self):
        self.max_browser_memory_mb = int(os.getenv("MAX_BROWSER_MEMORY_MB", "50"))
        self.chunk_size = 1024 * 1024  # 1MB chunks for large file uploads
    
    def validate_file_for_browser(self, file_size: int, file_type: str) -> Dict[str, Any]:
        """Validate if file can be safely handled by browser"""
        result = {
            "valid": True,
            "warnings": [],
            "errors": [],
            "recommendations": []
        }
        
        # Check file size against browser memory limits
        if file_size > self.max_browser_memory_mb * 1024 * 1024:
            result["warnings"].append(f"Large file detected ({file_size / (1024*1024):.1f}MB)")
            result["recommendations"].append("Consider using chunked upload for better performance")
        
        # Check for problematic file types
        if file_type.lower() in ['.exe', '.bat', '.cmd', '.scr']:
            result["valid"] = False
            result["errors"].append("Executable files are not allowed")
        
        return result
    
    def get_upload_strategy(self, file_size: int) -> Dict[str, Any]:
        """Determine best upload strategy based on file size"""
        if file_size < 10 * 1024 * 1024:  # < 10MB
            return {
                "strategy": "direct_upload",
                "chunk_size": None,
                "progress_interval": 1000
            }
        elif file_size < 100 * 1024 * 1024:  # < 100MB
            return {
                "strategy": "chunked_upload",
                "chunk_size": 5 * 1024 * 1024,  # 5MB chunks
                "progress_interval": 500
            }
        else:  # >= 100MB
            return {
                "strategy": "chunked_upload",
                "chunk_size": 10 * 1024 * 1024,  # 10MB chunks
                "progress_interval": 200
            }

# Global instances
document_validator = DocumentValidator()
document_processor = DocumentProcessor()
resource_manager = SystemResourceManager()
query_validator = QueryValidator()
frontend_handler = FrontendEdgeCaseHandler()
