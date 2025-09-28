"""
Performance tests for concurrent users and edge cases
"""

import pytest
import asyncio
import aiohttp
import time
import tempfile
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from tests.fixtures.test_documents import create_test_pdf_scanned, cleanup_test_files

class TestConcurrentUserPerformance:
    """Test system performance with multiple concurrent users"""
    
    BASE_URL = "http://localhost:8000"
    
    @pytest.fixture
    def auth_token(self):
        """Get authentication token"""
        import requests
        response = requests.post(f"{self.BASE_URL}/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        assert response.status_code == 200
        return response.json()["access_token"]
    
    def test_concurrent_document_uploads(self, auth_token):
        """Test concurrent document uploads"""
        def upload_document(user_id):
            """Upload a document for a specific user"""
            # Create a test PDF
            temp_file = create_test_pdf_scanned()
            
            try:
                with open(temp_file, "rb") as f:
                    files = {"file": (f"test_{user_id}.pdf", f, "application/pdf")}
                    headers = {"Authorization": f"Bearer {auth_token}"}
                    
                    import requests
                    response = requests.post(
                        f"{self.BASE_URL}/api/v1/documents/upload",
                        headers=headers,
                        files=files
                    )
                    
                    return {
                        "user_id": user_id,
                        "status_code": response.status_code,
                        "response_time": response.elapsed.total_seconds(),
                        "success": response.status_code == 200
                    }
            finally:
                cleanup_test_files([temp_file])
        
        # Test with 5 concurrent users
        num_users = 5
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_users) as executor:
            futures = [executor.submit(upload_document, i) for i in range(num_users)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful_uploads = sum(1 for r in results if r["success"])
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        max_response_time = max(r["response_time"] for r in results)
        
        print(f"\nConcurrent Upload Test Results:")
        print(f"Total users: {num_users}")
        print(f"Successful uploads: {successful_uploads}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        print(f"Max response time: {max_response_time:.2f}s")
        
        # Assertions
        assert successful_uploads >= num_users * 0.8  # At least 80% success rate
        assert avg_response_time < 10.0  # Average response time under 10 seconds
        assert max_response_time < 30.0  # Max response time under 30 seconds
    
    def test_concurrent_analysis_requests(self, auth_token):
        """Test concurrent analysis requests"""
        # First, upload a document
        temp_file = create_test_pdf_scanned()
        
        try:
            with open(temp_file, "rb") as f:
                files = {"file": ("test.pdf", f, "application/pdf")}
                headers = {"Authorization": f"Bearer {auth_token}"}
                
                import requests
                response = requests.post(
                    f"{self.BASE_URL}/api/v1/documents/upload",
                    headers=headers,
                    files=files
                )
                
                assert response.status_code == 200
                document_id = response.json()["id"]
        finally:
            cleanup_test_files([temp_file])
        
        def analyze_document(user_id):
            """Start analysis for a specific user"""
            headers = {"Authorization": f"Bearer {auth_token}"}
            data = {"query": f"What is the revenue for user {user_id}?"}
            
            import requests
            response = requests.post(
                f"{self.BASE_URL}/api/v1/documents/{document_id}/analyze",
                headers=headers,
                data=data
            )
            
            return {
                "user_id": user_id,
                "status_code": response.status_code,
                "response_time": response.elapsed.total_seconds(),
                "success": response.status_code == 200
            }
        
        # Test with 3 concurrent analysis requests
        num_users = 3
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_users) as executor:
            futures = [executor.submit(analyze_document, i) for i in range(num_users)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful_analyses = sum(1 for r in results if r["success"])
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        
        print(f"\nConcurrent Analysis Test Results:")
        print(f"Total users: {num_users}")
        print(f"Successful analyses: {successful_analyses}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        
        # Assertions
        assert successful_analyses >= num_users * 0.8  # At least 80% success rate
        assert avg_response_time < 5.0  # Average response time under 5 seconds
    
    def test_system_resource_under_load(self, auth_token):
        """Test system resources under load"""
        def make_api_request(user_id):
            """Make API request to test system resources"""
            headers = {"Authorization": f"Bearer {auth_token}"}
            
            import requests
            response = requests.get(
                f"{self.BASE_URL}/api/v1/system/resources",
                headers=headers
            )
            
            return {
                "user_id": user_id,
                "status_code": response.status_code,
                "response_time": response.elapsed.total_seconds(),
                "success": response.status_code == 200
            }
        
        # Test with 10 concurrent resource requests
        num_users = 10
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_users) as executor:
            futures = [executor.submit(make_api_request, i) for i in range(num_users)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful_requests = sum(1 for r in results if r["success"])
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        
        print(f"\nSystem Resource Load Test Results:")
        print(f"Total requests: {num_users}")
        print(f"Successful requests: {successful_requests}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        
        # Assertions
        assert successful_requests == num_users  # All requests should succeed
        assert avg_response_time < 2.0  # Average response time under 2 seconds
    
    def test_memory_usage_under_load(self, auth_token):
        """Test memory usage under load"""
        def upload_large_document(user_id):
            """Upload a large document to test memory usage"""
            # Create a moderately large PDF (10MB)
            temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
            content = b'%PDF-1.4\n' + b'X' * (1024 * 1024)  # 1MB of X's
            for _ in range(10):  # 10MB total
                temp_file.write(content)
            temp_file.close()
            
            try:
                with open(temp_file.name, "rb") as f:
                    files = {"file": (f"large_{user_id}.pdf", f, "application/pdf")}
                    headers = {"Authorization": f"Bearer {auth_token}"}
                    
                    import requests
                    response = requests.post(
                        f"{self.BASE_URL}/api/v1/documents/upload",
                        headers=headers,
                        files=files
                    )
                    
                    return {
                        "user_id": user_id,
                        "status_code": response.status_code,
                        "response_time": response.elapsed.total_seconds(),
                        "success": response.status_code == 200
                    }
            finally:
                cleanup_test_files([temp_file.name])
        
        # Test with 3 concurrent large uploads
        num_users = 3
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_users) as executor:
            futures = [executor.submit(upload_large_document, i) for i in range(num_users)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful_uploads = sum(1 for r in results if r["success"])
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        
        print(f"\nMemory Usage Load Test Results:")
        print(f"Total large uploads: {num_users}")
        print(f"Successful uploads: {successful_uploads}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        
        # Check system resources after load
        headers = {"Authorization": f"Bearer {auth_token}"}
        import requests
        response = requests.get(
            f"{self.BASE_URL}/api/v1/system/resources",
            headers=headers
        )
        
        if response.status_code == 200:
            resources = response.json()["resources"]
            memory_percent = resources["memory"]["percentage"]
            print(f"Memory usage after load: {memory_percent:.1f}%")
            
            # Assertions
            assert memory_percent < 90.0  # Memory usage should be under 90%
        
        # Assertions
        assert successful_uploads >= num_users * 0.8  # At least 80% success rate
        assert avg_response_time < 15.0  # Average response time under 15 seconds

class TestEdgeCasePerformance:
    """Test performance of edge case handling"""
    
    BASE_URL = "http://localhost:8000"
    
    @pytest.fixture
    def auth_token(self):
        """Get authentication token"""
        import requests
        response = requests.post(f"{self.BASE_URL}/api/v1/auth/login", json={
            "email": "admin@example.com",
            "password": "admin123"
        })
        assert response.status_code == 200
        return response.json()["access_token"]
    
    def test_corrupted_file_handling_performance(self, auth_token):
        """Test performance of corrupted file handling"""
        def test_corrupted_upload():
            """Test uploading corrupted file"""
            temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
            temp_file.write(b'%PDF-1.4\n%corrupted content\ninvalid pdf structure')
            temp_file.close()
            
            try:
                with open(temp_file.name, "rb") as f:
                    files = {"file": ("corrupted.pdf", f, "application/pdf")}
                    headers = {"Authorization": f"Bearer {auth_token}"}
                    
                    import requests
                    response = requests.post(
                        f"{self.BASE_URL}/api/v1/documents/upload",
                        headers=headers,
                        files=files
                    )
                    
                    return {
                        "status_code": response.status_code,
                        "response_time": response.elapsed.total_seconds(),
                        "expected_failure": response.status_code == 400
                    }
            finally:
                cleanup_test_files([temp_file.name])
        
        # Test multiple corrupted uploads
        num_tests = 5
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_tests) as executor:
            futures = [executor.submit(test_corrupted_upload) for _ in range(num_tests)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        correct_failures = sum(1 for r in results if r["expected_failure"])
        
        print(f"\nCorrupted File Handling Performance:")
        print(f"Total tests: {num_tests}")
        print(f"Correct failures: {correct_failures}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        
        # Assertions
        assert correct_failures == num_tests  # All should fail correctly
        assert avg_response_time < 5.0  # Should fail quickly
    
    def test_malicious_query_handling_performance(self, auth_token):
        """Test performance of malicious query handling"""
        # First, upload a document
        temp_file = create_test_pdf_scanned()
        
        try:
            with open(temp_file, "rb") as f:
                files = {"file": ("test.pdf", f, "application/pdf")}
                headers = {"Authorization": f"Bearer {auth_token}"}
                
                import requests
                response = requests.post(
                    f"{self.BASE_URL}/api/v1/documents/upload",
                    headers=headers,
                    files=files
                )
                
                assert response.status_code == 200
                document_id = response.json()["id"]
        finally:
            cleanup_test_files([temp_file])
        
        def test_malicious_query(query):
            """Test malicious query"""
            headers = {"Authorization": f"Bearer {auth_token}"}
            data = {"query": query}
            
            import requests
            response = requests.post(
                f"{self.BASE_URL}/api/v1/documents/{document_id}/analyze",
                headers=headers,
                data=data
            )
            
            return {
                "query": query[:50] + "..." if len(query) > 50 else query,
                "status_code": response.status_code,
                "response_time": response.elapsed.total_seconds(),
                "expected_failure": response.status_code == 400
            }
        
        # Test various malicious queries
        malicious_queries = [
            "<script>alert('xss')</script>What is the revenue?",
            "javascript:alert('xss')",
            "'; DROP TABLE users; --",
            "What is the revenue? " * 1000,  # Very long query
            "Hi",  # Too short
        ]
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=len(malicious_queries)) as executor:
            futures = [executor.submit(test_malicious_query, query) for query in malicious_queries]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        correct_failures = sum(1 for r in results if r["expected_failure"])
        
        print(f"\nMalicious Query Handling Performance:")
        print(f"Total queries: {len(malicious_queries)}")
        print(f"Correct failures: {correct_failures}")
        print(f"Total time: {total_time:.2f}s")
        print(f"Average response time: {avg_response_time:.2f}s")
        
        # Print individual results
        for result in results:
            print(f"  {result['query']}: {result['status_code']} ({result['response_time']:.2f}s)")
        
        # Assertions
        assert correct_failures == len(malicious_queries)  # All should fail correctly
        assert avg_response_time < 2.0  # Should fail quickly
