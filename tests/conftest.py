"""
Test configuration and fixtures
"""

import pytest
import asyncio
import tempfile
import os
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)

@pytest.fixture
def test_files():
    """Create test files for testing"""
    files = []
    try:
        # Create various test files
        from tests.fixtures.test_documents import (
            create_test_pdf_corrupted, create_test_pdf_password_protected,
            create_test_pdf_large, create_test_pdf_scanned, create_test_executable_file
        )
        
        files.append(create_test_pdf_corrupted())
        files.append(create_test_pdf_password_protected())
        files.append(create_test_pdf_large())
        files.append(create_test_pdf_scanned())
        files.append(create_test_executable_file())
        
        yield files
    finally:
        # Cleanup
        from tests.fixtures.test_documents import cleanup_test_files
        cleanup_test_files(files)

@pytest.fixture
def mock_redis():
    """Mock Redis for testing"""
    from unittest.mock import Mock
    redis_mock = Mock()
    redis_mock.get.return_value = None
    redis_mock.set.return_value = True
    redis_mock.delete.return_value = True
    redis_mock.exists.return_value = False
    return redis_mock

@pytest.fixture
def mock_mongodb():
    """Mock MongoDB for testing"""
    from unittest.mock import Mock, AsyncMock
    mongodb_mock = Mock()
    mongodb_mock.find_one = AsyncMock(return_value=None)
    mongodb_mock.insert_one = AsyncMock(return_value=Mock(inserted_id="test-id"))
    mongodb_mock.update_one = AsyncMock(return_value=Mock(modified_count=1))
    mongodb_mock.delete_one = AsyncMock(return_value=Mock(deleted_count=1))
    mongodb_mock.count_documents = AsyncMock(return_value=0)
    return mongodb_mock

@pytest.fixture
def mock_celery():
    """Mock Celery for testing"""
    from unittest.mock import Mock
    celery_mock = Mock()
    celery_mock.send_task = Mock(return_value=Mock(id="test-task-id"))
    return celery_mock

# Test markers
def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line("markers", "unit: mark test as a unit test")
    config.addinivalue_line("markers", "integration: mark test as an integration test")
    config.addinivalue_line("markers", "performance: mark test as a performance test")
    config.addinivalue_line("markers", "slow: mark test as slow running")
    config.addinivalue_line("markers", "edge_case: mark test as testing edge cases")

# Test collection hooks
def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    for item in items:
        # Add markers based on test file location
        if "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "performance" in str(item.fspath):
            item.add_marker(pytest.mark.performance)
        
        # Add edge_case marker for edge case tests
        if "edge_case" in item.name or "edge_cases" in str(item.fspath):
            item.add_marker(pytest.mark.edge_case)

# Test reporting
def pytest_html_report_title(report):
    """Set HTML report title"""
    report.title = "Financial Document Analyzer - Edge Case Tests"

def pytest_html_results_summary(prefix, summary, postfix):
    """Customize HTML report summary"""
    prefix.extend([
        "<h2>Test Summary</h2>",
        "<p>This report contains comprehensive tests for edge case handling in the Financial Document Analyzer.</p>",
        "<p>Tests cover document validation, query validation, system resources, and performance under load.</p>"
    ])

# Async test support
@pytest.fixture
def async_client():
    """Create async HTTP client for testing"""
    import aiohttp
    return aiohttp.ClientSession()

@pytest.fixture(autouse=True)
def cleanup_after_test():
    """Cleanup after each test"""
    yield
    # Any cleanup code here
    pass

# Test data fixtures
@pytest.fixture
def sample_queries():
    """Sample queries for testing"""
    return {
        "normal": "What is the revenue for Q1?",
        "short": "Hi",
        "long": "What is the revenue for Q1? " * 1000,
        "malicious": "<script>alert('xss')</script>What is the revenue?",
        "sql_injection": "'; DROP TABLE users; --",
        "unicode": "What is the revenue for Q1? 🚀💰📊"
    }

@pytest.fixture
def sample_users():
    """Sample user data for testing"""
    return {
        "admin": {
            "email": "admin@example.com",
            "password": "admin123",
            "username": "admin",
            "role": "admin"
        },
        "viewer": {
            "email": "viewer@example.com",
            "password": "viewer123",
            "username": "viewer",
            "role": "viewer"
        }
    }

# Performance test fixtures
@pytest.fixture
def performance_config():
    """Performance test configuration"""
    return {
        "max_concurrent_users": 10,
        "max_response_time": 30.0,
        "min_success_rate": 0.8,
        "memory_threshold": 90.0
    }

# Environment setup
@pytest.fixture(autouse=True)
def setup_test_environment():
    """Setup test environment"""
    # Set test environment variables
    os.environ["TESTING"] = "true"
    os.environ["LOG_LEVEL"] = "WARNING"  # Reduce log noise during tests
    
    yield
    
    # Cleanup environment
    if "TESTING" in os.environ:
        del os.environ["TESTING"]
    if "LOG_LEVEL" in os.environ:
        del os.environ["LOG_LEVEL"]
