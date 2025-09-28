"""
Test fixtures for document edge case testing
"""

import os
import tempfile
from pathlib import Path
from typing import Dict, Any

def create_test_pdf_corrupted() -> str:
    """Create a corrupted PDF file for testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    # Write invalid PDF content
    temp_file.write(b'%PDF-1.4\n%corrupted content\ninvalid pdf structure')
    temp_file.close()
    return temp_file.name

def create_test_pdf_password_protected() -> str:
    """Create a password-protected PDF file for testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    # Write PDF with password protection marker
    temp_file.write(b'%PDF-1.4\n/Encrypt 2 0 R\n/Filter /Standard\n/V 1\n/R 2\n')
    temp_file.close()
    return temp_file.name

def create_test_pdf_large(size_mb: int = 150) -> str:
    """Create a large PDF file for testing size limits"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    # Create a large file by writing repeated content
    content = b'%PDF-1.4\n' + b'X' * (1024 * 1024)  # 1MB of X's
    for _ in range(size_mb):
        temp_file.write(content)
    temp_file.close()
    return temp_file.name

def create_test_pdf_scanned() -> str:
    """Create a PDF that appears to be scanned (minimal text)"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    # Minimal text content to simulate scanned document
    content = b'''%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj
4 0 obj
<<
/Length 44
>>
stream
BT
/F1 12 Tf
72 720 Td
(Scanned Document) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000204 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
297
%%EOF'''
    temp_file.write(content)
    temp_file.close()
    return temp_file.name

def create_test_pdf_with_tables() -> str:
    """Create a PDF with complex tables for testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    # PDF with table-like content
    content = b'''%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
>>
endobj
4 0 obj
<<
/Length 200
>>
stream
BT
/F1 12 Tf
72 720 Td
(Financial Report) Tj
0 -20 Td
(Revenue: $1,000,000) Tj
0 -20 Td
(Expenses: $750,000) Tj
0 -20 Td
(Profit: $250,000) Tj
0 -20 Td
(Table: Q1 Q2 Q3 Q4) Tj
0 -20 Td
(Revenue 250K 250K 250K 250K) Tj
0 -20 Td
(Expenses 187K 187K 188K 188K) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000204 00000 n 
trailer
<<
/Size 5
/Root 1 0 R
>>
startxref
453
%%EOF'''
    temp_file.write(content)
    temp_file.close()
    return temp_file.name

def create_test_docx_file() -> str:
    """Create a Word document for testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.docx', delete=False)
    # Basic DOCX structure (simplified)
    content = b'PK\x03\x04\x14\x00\x00\x00\x08\x00' + b'X' * 1000
    temp_file.write(content)
    temp_file.close()
    return temp_file.name

def create_test_executable_file() -> str:
    """Create an executable file for security testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.exe', delete=False)
    # Executable signature
    temp_file.write(b'MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff')
    temp_file.close()
    return temp_file.name

def create_test_script_file() -> str:
    """Create a script file for security testing"""
    temp_file = tempfile.NamedTemporaryFile(suffix='.js', delete=False)
    # JavaScript content
    content = b'<script>alert("test")</script>'
    temp_file.write(content)
    temp_file.close()
    return temp_file.name

def cleanup_test_files(files: list):
    """Clean up test files"""
    for file_path in files:
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
        except Exception as e:
            print(f"Warning: Could not delete {file_path}: {e}")

# Test data for various edge cases
TEST_QUERIES = {
    "normal": "What is the revenue for Q1?",
    "too_short": "Hi",
    "too_long": "What is the revenue for Q1? " * 1000,  # Very long query
    "malicious_script": "<script>alert('xss')</script>What is the revenue?",
    "malicious_javascript": "javascript:alert('xss')",
    "excessive_repetition": "revenue revenue revenue revenue revenue revenue revenue revenue revenue revenue",
    "sql_injection": "'; DROP TABLE users; --",
    "html_tags": "<b>What is the revenue?</b>",
    "special_characters": "What is the revenue for Q1? @#$%^&*()",
    "unicode": "What is the revenue for Q1? 🚀💰📊",
    "newlines": "What is the revenue for Q1?\n\n\nMultiple lines",
    "tabs": "What is the revenue for Q1?\t\tTabs here"
}

TEST_USER_DATA = {
    "valid_admin": {
        "email": "admin@example.com",
        "password": "admin123",
        "username": "admin",
        "role": "admin"
    },
    "valid_viewer": {
        "email": "viewer@example.com", 
        "password": "viewer123",
        "username": "viewer",
        "role": "viewer"
    },
    "invalid_email": {
        "email": "invalid-email",
        "password": "password123",
        "username": "testuser"
    },
    "short_password": {
        "email": "test@example.com",
        "password": "123",
        "username": "testuser"
    },
    "empty_fields": {
        "email": "",
        "password": "",
        "username": ""
    }
}

# Expected results for edge case testing
EXPECTED_EDGE_CASE_RESULTS = {
    "corrupted_pdf": {
        "valid": False,
        "errors": ["Corrupted PDF"],
        "warnings": []
    },
    "password_protected_pdf": {
        "valid": False,
        "errors": ["Password-protected PDF not supported"],
        "warnings": []
    },
    "large_file": {
        "valid": False,
        "errors": ["File too large"],
        "warnings": []
    },
    "scanned_document": {
        "valid": True,
        "errors": [],
        "warnings": ["Document appears to be scanned - OCR quality may vary"]
    },
    "executable_file": {
        "valid": False,
        "errors": ["File appears to be an executable - not allowed"],
        "warnings": []
    },
    "script_file": {
        "valid": False,
        "errors": ["Unsupported file type"],
        "warnings": []
    }
}
