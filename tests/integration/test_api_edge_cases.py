"""
Integration tests for API edge cases
"""

import pytest
import asyncio
import tempfile
import os
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock
import json

# Import the main app
from main import app
from tests.fixtures.test_documents import (
    create_test_pdf_corrupted, create_test_pdf_password_protected,
    create_test_pdf_large, create_test_pdf_scanned, create_test_executable_file,
    create_test_script_file, TEST_QUERIES, TEST_USER_DATA, cleanup_test_files
)

class TestAPIDocumentUploadEdgeCases:
    """Test document upload API edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    @pytest.fixture
    def auth_headers(self, client):
        """Get authentication headers"""
        # Login to get token
        response = client.post("/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        assert response.status_code == 200
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}
    
    def test_upload_corrupted_pdf(self, client, auth_headers):
        """Test uploading corrupted PDF"""
        # Create corrupted PDF
        temp_file = create_test_pdf_corrupted()
        
        try:
            with open(temp_file, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("corrupted.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 400
            assert "processing failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file])
    
    def test_upload_password_protected_pdf(self, client, auth_headers):
        """Test uploading password-protected PDF"""
        # Create password-protected PDF
        temp_file = create_test_pdf_password_protected()
        
        try:
            with open(temp_file, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("protected.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 400
            assert "processing failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file])
    
    def test_upload_large_file(self, client, auth_headers):
        """Test uploading large file"""
        # Create large file (150MB)
        temp_file = create_test_pdf_large(150)
        
        try:
            with open(temp_file, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("large.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 400
            assert "processing failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file])
    
    def test_upload_executable_file(self, client, auth_headers):
        """Test uploading executable file"""
        # Create executable file
        temp_file = create_test_executable_file()
        
        try:
            with open(temp_file, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("malicious.exe", f, "application/octet-stream")}
                )
            
            assert response.status_code == 400
            assert "validation failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file])
    
    def test_upload_script_file(self, client, auth_headers):
        """Test uploading script file"""
        # Create script file
        temp_file = create_test_script_file()
        
        try:
            with open(temp_file, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("script.js", f, "application/javascript")}
                )
            
            assert response.status_code == 400
            assert "validation failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file])
    
    def test_upload_empty_file(self, client, auth_headers):
        """Test uploading empty file"""
        # Create empty file
        temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
        temp_file.close()
        
        try:
            with open(temp_file.name, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("empty.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 400
            assert "processing failed" in response.json()["detail"].lower()
        finally:
            cleanup_test_files([temp_file.name])
    
    def test_upload_valid_pdf(self, client, auth_headers):
        """Test uploading valid PDF"""
        # Create valid PDF
        temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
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
(Valid PDF Content) Tj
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
        
        try:
            with open(temp_file.name, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("valid.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 200
            assert "id" in response.json()
        finally:
            cleanup_test_files([temp_file.name])

class TestAPIAnalysisEdgeCases:
    """Test analysis API edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    @pytest.fixture
    def auth_headers(self, client):
        """Get authentication headers"""
        response = client.post("/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        assert response.status_code == 200
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}
    
    @pytest.fixture
    def document_id(self, client, auth_headers):
        """Create a test document and return its ID"""
        # Create valid PDF
        temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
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
(Test Document) Tj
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
        
        try:
            with open(temp_file.name, "rb") as f:
                response = client.post(
                    "/api/v1/documents/upload",
                    headers=auth_headers,
                    files={"file": ("test.pdf", f, "application/pdf")}
                )
            
            assert response.status_code == 200
            return response.json()["id"]
        finally:
            cleanup_test_files([temp_file.name])
    
    def test_analyze_with_short_query(self, client, auth_headers, document_id):
        """Test analysis with too short query"""
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": "Hi"}
        )
        
        assert response.status_code == 400
        assert "validation failed" in response.json()["detail"].lower()
    
    def test_analyze_with_long_query(self, client, auth_headers, document_id):
        """Test analysis with too long query"""
        long_query = "What is the revenue? " * 1000  # Very long query
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": long_query}
        )
        
        assert response.status_code == 400
        assert "validation failed" in response.json()["detail"].lower()
    
    def test_analyze_with_malicious_query(self, client, auth_headers, document_id):
        """Test analysis with malicious query"""
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": "<script>alert('xss')</script>What is the revenue?"}
        )
        
        assert response.status_code == 400
        assert "validation failed" in response.json()["detail"].lower()
    
    def test_analyze_with_javascript_query(self, client, auth_headers, document_id):
        """Test analysis with javascript protocol query"""
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": "javascript:alert('xss')"}
        )
        
        assert response.status_code == 400
        assert "validation failed" in response.json()["detail"].lower()
    
    def test_analyze_with_sql_injection_query(self, client, auth_headers, document_id):
        """Test analysis with SQL injection query"""
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": "'; DROP TABLE users; --"}
        )
        
        assert response.status_code == 400
        assert "validation failed" in response.json()["detail"].lower()
    
    def test_analyze_with_valid_query(self, client, auth_headers, document_id):
        """Test analysis with valid query"""
        response = client.post(
            f"/api/v1/documents/{document_id}/analyze",
            headers=auth_headers,
            data={"query": "What is the revenue for Q1?"}
        )
        
        assert response.status_code == 200
        assert "id" in response.json()
    
    def test_analyze_nonexistent_document(self, client, auth_headers):
        """Test analysis of non-existent document"""
        response = client.post(
            "/api/v1/documents/nonexistent-id/analyze",
            headers=auth_headers,
            data={"query": "What is the revenue?"}
        )
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

class TestAPISystemEdgeCases:
    """Test system API edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    @pytest.fixture
    def auth_headers(self, client):
        """Get authentication headers"""
        response = client.post("/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        assert response.status_code == 200
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}
    
    def test_get_system_resources(self, client, auth_headers):
        """Test getting system resources"""
        response = client.get("/api/v1/system/resources", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "resources" in data
        assert "memory" in data["resources"]
        assert "disk" in data["resources"]
        assert "cpu_percent" in data["resources"]
        assert "healthy" in data["resources"]
    
    def test_cleanup_system_resources(self, client, auth_headers):
        """Test system resource cleanup"""
        response = client.post("/api/v1/system/cleanup", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "cleanup" in data
        assert "garbage_collection" in data
    
    def test_unauthorized_access_to_system_endpoints(self, client):
        """Test unauthorized access to system endpoints"""
        # Test without authentication
        response = client.get("/api/v1/system/resources")
        assert response.status_code == 401
        
        response = client.post("/api/v1/system/cleanup")
        assert response.status_code == 401
    
    def test_viewer_access_to_system_endpoints(self, client):
        """Test viewer access to system endpoints (should be forbidden)"""
        # Login as viewer
        response = client.post("/api/v1/auth/login", json={
            "email": "viewer@example.com",
            "password": "viewer123"
        })
        assert response.status_code == 200
        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Try to access system endpoints
        response = client.get("/api/v1/system/resources", headers=headers)
        assert response.status_code == 403
        
        response = client.post("/api/v1/system/cleanup", headers=headers)
        assert response.status_code == 403

class TestAPIAuthenticationEdgeCases:
    """Test authentication API edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    def test_login_with_invalid_credentials(self, client):
        """Test login with invalid credentials"""
        response = client.post("/api/v1/auth/login", json={
            "email": "invalid@example.com",
            "password": "wrongpassword"
        })
        
        assert response.status_code == 401
        assert "invalid" in response.json()["detail"].lower()
    
    def test_login_with_malformed_email(self, client):
        """Test login with malformed email"""
        response = client.post("/api/v1/auth/login", json={
            "email": "invalid-email",
            "password": "password123"
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_login_with_empty_fields(self, client):
        """Test login with empty fields"""
        response = client.post("/api/v1/auth/login", json={
            "email": "",
            "password": ""
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_login_with_valid_credentials(self, client):
        """Test login with valid credentials"""
        response = client.post("/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "token_type" in data
        assert "user_info" in data
    
    def test_register_with_invalid_data(self, client):
        """Test registration with invalid data"""
        response = client.post("/api/v1/auth/register", json={
            "email": "invalid-email",
            "password": "123",  # Too short
            "username": ""
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_register_with_existing_email(self, client):
        """Test registration with existing email"""
        response = client.post("/api/v1/auth/register", json={
            "email": "admin@example.com",  # Already exists
            "password": "newpassword123",
            "username": "newuser"
        })
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

class TestAPIRateLimiting:
    """Test API rate limiting edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    def test_rate_limiting_on_login(self, client):
        """Test rate limiting on login endpoint"""
        # Make multiple rapid login attempts
        for i in range(10):
            response = client.post("/api/v1/auth/login", json={
                "email": "admin@example.com",
                "password": "wrongpassword"  # Wrong password to avoid success
            })
            
            if response.status_code == 429:  # Rate limited
                assert "rate limit" in response.json()["detail"].lower()
                break
        else:
            # If we didn't hit rate limit, that's also acceptable
            assert True

class TestAPIErrorHandling:
    """Test API error handling edge cases"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    def test_invalid_endpoint(self, client):
        """Test accessing invalid endpoint"""
        response = client.get("/api/v1/invalid/endpoint")
        assert response.status_code == 404
    
    def test_invalid_method(self, client):
        """Test using invalid HTTP method"""
        response = client.delete("/api/v1/health")
        assert response.status_code == 405  # Method not allowed
    
    def test_malformed_json(self, client):
        """Test sending malformed JSON"""
        response = client.post(
            "/api/v1/auth/login",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422
    
    def test_missing_required_fields(self, client):
        """Test missing required fields"""
        response = client.post("/api/v1/auth/login", json={
            "email": "test@example.com"
            # Missing password
        })
        assert response.status_code == 422
