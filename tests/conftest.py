"""Pytest configuration and fixtures for Connect by Snash framework tests."""

import os
import sys
import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, MagicMock
from datetime import datetime, timedelta
from typing import Dict, Any, Generator, AsyncGenerator

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "backend"))
sys.path.insert(0, str(project_root / "frontend"))

# Import project modules
from backend.core.database import DatabaseManager
from backend.core.security import SecurityManager
from backend.core.config import Config
from backend.services.user_service import UserService
from backend.services.workflow_service import WorkflowService
from backend.services.integration_service import IntegrationService
from backend.services.rag_service import RAGService


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_config():
    """Test configuration fixture."""
    config = Config()
    config.DATABASE_URL = "sqlite:///:memory:"
    config.TESTING = True
    config.SECRET_KEY = "test-secret-key-for-testing-only"
    config.JWT_SECRET_KEY = "test-jwt-secret-key"
    config.ENCRYPTION_KEY = b"test-encryption-key-32-bytes-long"
    config.REDIS_URL = "redis://localhost:6379/15"  # Test database
    config.LOG_LEVEL = "DEBUG"
    return config


@pytest.fixture(scope="function")
def temp_dir():
    """Create a temporary directory for tests."""
    temp_path = tempfile.mkdtemp()
    yield Path(temp_path)
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture(scope="function")
async def db_manager(test_config):
    """Database manager fixture."""
    manager = DatabaseManager(test_config)
    await manager.initialize()
    yield manager
    await manager.close()


@pytest.fixture(scope="function")
def security_manager(test_config):
    """Security manager fixture."""
    return SecurityManager(test_config)


@pytest.fixture(scope="function")
async def user_service(db_manager, security_manager):
    """User service fixture."""
    service = UserService(db_manager, security_manager)
    yield service


@pytest.fixture(scope="function")
async def workflow_service(db_manager, security_manager):
    """Workflow service fixture."""
    service = WorkflowService(db_manager, security_manager)
    yield service


@pytest.fixture(scope="function")
async def integration_service(db_manager, security_manager):
    """Integration service fixture."""
    service = IntegrationService(db_manager, security_manager)
    yield service


@pytest.fixture(scope="function")
async def rag_service(db_manager, security_manager, temp_dir):
    """RAG service fixture."""
    service = RAGService(db_manager, security_manager, str(temp_dir))
    yield service


@pytest.fixture(scope="function")
def mock_user():
    """Mock user fixture."""
    return {
        "id": "test-user-123",
        "username": "testuser",
        "email": "test@example.com",
        "role": "user",
        "permissions": ["read", "write"],
        "created_at": datetime.utcnow(),
        "is_active": True
    }


@pytest.fixture(scope="function")
def mock_admin_user():
    """Mock admin user fixture."""
    return {
        "id": "admin-user-123",
        "username": "admin",
        "email": "admin@example.com",
        "role": "admin",
        "permissions": ["read", "write", "admin", "delete"],
        "created_at": datetime.utcnow(),
        "is_active": True
    }


@pytest.fixture(scope="function")
def mock_workflow():
    """Mock workflow fixture."""
    return {
        "id": "workflow-123",
        "name": "Test Workflow",
        "description": "A test workflow",
        "user_id": "test-user-123",
        "status": "active",
        "nodes": [
            {
                "id": "node-1",
                "type": "input",
                "config": {"source": "api"}
            },
            {
                "id": "node-2",
                "type": "process",
                "config": {"operation": "transform"}
            },
            {
                "id": "node-3",
                "type": "output",
                "config": {"destination": "database"}
            }
        ],
        "connections": [
            {"from": "node-1", "to": "node-2"},
            {"from": "node-2", "to": "node-3"}
        ],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }


@pytest.fixture(scope="function")
def mock_integration():
    """Mock integration fixture."""
    return {
        "id": "integration-123",
        "name": "Test API Integration",
        "type": "rest_api",
        "user_id": "test-user-123",
        "config": {
            "base_url": "https://api.example.com",
            "auth_type": "bearer",
            "headers": {"Content-Type": "application/json"}
        },
        "status": "active",
        "created_at": datetime.utcnow(),
        "last_sync": datetime.utcnow() - timedelta(hours=1)
    }


@pytest.fixture(scope="function")
def mock_document():
    """Mock document fixture for RAG testing."""
    return {
        "id": "doc-123",
        "title": "Test Document",
        "content": "This is a test document for RAG system testing.",
        "metadata": {
            "source": "test",
            "type": "text",
            "created_at": datetime.utcnow().isoformat()
        },
        "user_id": "test-user-123"
    }


@pytest.fixture(scope="function")
def mock_llm_response():
    """Mock LLM response fixture."""
    return {
        "id": "response-123",
        "model": "gpt-4",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "This is a test response from the LLM."
                },
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 15,
            "total_tokens": 25
        }
    }


@pytest.fixture(scope="function")
def mock_http_client():
    """Mock HTTP client fixture."""
    client = Mock()
    client.get = MagicMock()
    client.post = MagicMock()
    client.put = MagicMock()
    client.delete = MagicMock()
    return client


@pytest.fixture(scope="function")
def mock_redis_client():
    """Mock Redis client fixture."""
    client = Mock()
    client.get = MagicMock(return_value=None)
    client.set = MagicMock(return_value=True)
    client.delete = MagicMock(return_value=1)
    client.exists = MagicMock(return_value=False)
    client.expire = MagicMock(return_value=True)
    return client


@pytest.fixture(scope="function")
def sample_api_response():
    """Sample API response for testing."""
    return {
        "status": "success",
        "data": {
            "id": 123,
            "name": "Test Item",
            "value": 42.5,
            "active": True,
            "tags": ["test", "sample"]
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@pytest.fixture(scope="function")
def performance_metrics():
    """Performance metrics fixture for benchmarking."""
    return {
        "response_time": 0.0,
        "memory_usage": 0,
        "cpu_usage": 0.0,
        "throughput": 0.0,
        "error_rate": 0.0,
        "concurrent_users": 1
    }


# Pytest hooks
def pytest_configure(config):
    """Configure pytest with custom settings."""
    # Set environment variables for testing
    os.environ["TESTING"] = "true"
    os.environ["LOG_LEVEL"] = "DEBUG"
    

def pytest_unconfigure(config):
    """Clean up after pytest run."""
    # Clean up environment variables
    os.environ.pop("TESTING", None)
    

def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test names."""
    for item in items:
        # Add markers based on test file location
        if "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "performance" in str(item.fspath):
            item.add_marker(pytest.mark.performance)
        elif "security" in str(item.fspath):
            item.add_marker(pytest.mark.security)
            
        # Add slow marker for tests that might take longer
        if "slow" in item.name or "performance" in item.name:
            item.add_marker(pytest.mark.slow)