#!/usr/bin/env python3
"""Test configuration for Connect by Snash framework.

This module provides centralized configuration for all test environments,
including database settings, security parameters, performance thresholds,
and integration test configurations.
"""

import os
import tempfile
from pathlib import Path
from typing import Dict, Any, List

# Project root directory
PROJECT_ROOT = Path(__file__).parent

# Test environment configurations
TEST_ENVIRONMENTS = {
    'unit': {
        'description': 'Isolated unit tests with mocked dependencies',
        'database_url': 'sqlite:///:memory:',
        'redis_url': 'redis://localhost:6379/15',  # Test database
        'log_level': 'WARNING',
        'enable_security': True,
        'enable_rate_limiting': False,
        'mock_external_apis': True,
        'timeout': 30  # seconds
    },
    'integration': {
        'description': 'Integration tests with real database connections',
        'database_url': 'sqlite:///test_integration.db',
        'redis_url': 'redis://localhost:6379/14',  # Test database
        'log_level': 'INFO',
        'enable_security': True,
        'enable_rate_limiting': True,
        'mock_external_apis': False,
        'timeout': 300  # seconds
    },
    'performance': {
        'description': 'Performance and load testing environment',
        'database_url': 'sqlite:///test_performance.db',
        'redis_url': 'redis://localhost:6379/13',  # Test database
        'log_level': 'ERROR',
        'enable_security': True,
        'enable_rate_limiting': True,
        'mock_external_apis': True,
        'timeout': 600  # seconds
    },
    'security': {
        'description': 'Security testing with vulnerability scanning',
        'database_url': 'sqlite:///test_security.db',
        'redis_url': 'redis://localhost:6379/12',  # Test database
        'log_level': 'DEBUG',
        'enable_security': True,
        'enable_rate_limiting': True,
        'mock_external_apis': True,
        'timeout': 300  # seconds
    }
}

# Database configuration for tests
TEST_DATABASE_CONFIG = {
    'pool_size': 5,
    'max_overflow': 10,
    'pool_timeout': 30,
    'pool_recycle': 3600,
    'echo': False,  # Set to True for SQL debugging
    'isolation_level': 'READ_COMMITTED'
}

# Security configuration for tests
TEST_SECURITY_CONFIG = {
    'secret_key': 'test-secret-key-do-not-use-in-production',
    'jwt_secret': 'test-jwt-secret-key-for-testing-only',
    'jwt_expiration': 3600,  # 1 hour
    'password_hash_rounds': 4,  # Reduced for faster tests
    'encryption_key': b'test-encryption-key-32-bytes-long',
    'session_timeout': 1800,  # 30 minutes
    'max_login_attempts': 5,
    'lockout_duration': 300,  # 5 minutes
    'require_mfa': False,  # Disabled for most tests
    'allowed_origins': ['http://localhost:3000', 'http://127.0.0.1:3000']
}

# Performance test thresholds
PERFORMANCE_THRESHOLDS = {
    'database': {
        'single_query_max_time': 0.1,  # 100ms
        'bulk_insert_max_time': 1.0,   # 1 second for 1000 records
        'connection_max_time': 0.05,   # 50ms
        'transaction_max_time': 0.5    # 500ms
    },
    'api': {
        'response_time_max': 0.2,      # 200ms
        'throughput_min': 100,         # requests per second
        'concurrent_users_max': 50,    # simultaneous users
        'memory_usage_max': 100        # MB
    },
    'workflow': {
        'execution_time_max': 5.0,     # 5 seconds
        'node_processing_max': 0.5,    # 500ms per node
        'concurrent_workflows_max': 10 # simultaneous workflows
    },
    'rag': {
        'query_time_max': 1.0,         # 1 second
        'indexing_time_max': 2.0,      # 2 seconds per document
        'embedding_time_max': 0.5      # 500ms per text chunk
    },
    'security': {
        'hash_time_max': 0.1,          # 100ms
        'encryption_time_max': 0.05,   # 50ms
        'jwt_generation_max': 0.01     # 10ms
    }
}

# Test data configurations
TEST_DATA_CONFIG = {
    'users': {
        'regular_user': {
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'TestPassword123!',
            'role': 'user',
            'permissions': ['read', 'write']
        },
        'admin_user': {
            'username': 'admin',
            'email': 'admin@example.com',
            'password': 'AdminPassword123!',
            'role': 'admin',
            'permissions': ['read', 'write', 'admin', 'delete']
        },
        'readonly_user': {
            'username': 'readonly',
            'email': 'readonly@example.com',
            'password': 'ReadOnlyPassword123!',
            'role': 'readonly',
            'permissions': ['read']
        }
    },
    'workflows': {
        'simple_workflow': {
            'name': 'Simple Test Workflow',
            'description': 'A basic workflow for testing',
            'nodes': [
                {
                    'id': 'start',
                    'type': 'start',
                    'config': {}
                },
                {
                    'id': 'process',
                    'type': 'transform',
                    'config': {
                        'operation': 'uppercase',
                        'field': 'text'
                    }
                },
                {
                    'id': 'end',
                    'type': 'end',
                    'config': {}
                }
            ],
            'connections': [
                {'from': 'start', 'to': 'process'},
                {'from': 'process', 'to': 'end'}
            ]
        },
        'complex_workflow': {
            'name': 'Complex Test Workflow',
            'description': 'A complex workflow with conditions and loops',
            'nodes': [
                {
                    'id': 'start',
                    'type': 'start',
                    'config': {}
                },
                {
                    'id': 'condition',
                    'type': 'condition',
                    'config': {
                        'expression': 'data.value > 10'
                    }
                },
                {
                    'id': 'high_value',
                    'type': 'transform',
                    'config': {
                        'operation': 'multiply',
                        'factor': 2
                    }
                },
                {
                    'id': 'low_value',
                    'type': 'transform',
                    'config': {
                        'operation': 'add',
                        'value': 5
                    }
                },
                {
                    'id': 'end',
                    'type': 'end',
                    'config': {}
                }
            ],
            'connections': [
                {'from': 'start', 'to': 'condition'},
                {'from': 'condition', 'to': 'high_value', 'condition': 'true'},
                {'from': 'condition', 'to': 'low_value', 'condition': 'false'},
                {'from': 'high_value', 'to': 'end'},
                {'from': 'low_value', 'to': 'end'}
            ]
        }
    },
    'integrations': {
        'test_api': {
            'name': 'Test API Integration',
            'type': 'rest_api',
            'config': {
                'base_url': 'https://jsonplaceholder.typicode.com',
                'headers': {
                    'Content-Type': 'application/json'
                },
                'timeout': 30,
                'retry_attempts': 3
            }
        },
        'test_database': {
            'name': 'Test Database Integration',
            'type': 'database',
            'config': {
                'connection_string': 'sqlite:///test_external.db',
                'pool_size': 5,
                'timeout': 30
            }
        }
    },
    'rag_documents': [
        {
            'title': 'Test Document 1',
            'content': 'This is a test document for RAG system testing. It contains sample content for indexing and retrieval.',
            'metadata': {
                'category': 'test',
                'tags': ['sample', 'testing'],
                'created_at': '2024-01-01T00:00:00Z'
            }
        },
        {
            'title': 'Test Document 2',
            'content': 'Another test document with different content. This helps test the diversity of the RAG system.',
            'metadata': {
                'category': 'test',
                'tags': ['sample', 'diversity'],
                'created_at': '2024-01-02T00:00:00Z'
            }
        }
    ]
}

# Mock API responses for testing
MOCK_API_RESPONSES = {
    'llm_response': {
        'choices': [{
            'message': {
                'role': 'assistant',
                'content': 'This is a mock LLM response for testing purposes.'
            },
            'finish_reason': 'stop'
        }],
        'usage': {
            'prompt_tokens': 10,
            'completion_tokens': 15,
            'total_tokens': 25
        }
    },
    'external_api_success': {
        'status': 'success',
        'data': {
            'id': 1,
            'name': 'Test Item',
            'value': 'Test Value'
        }
    },
    'external_api_error': {
        'status': 'error',
        'message': 'Test error message',
        'code': 'TEST_ERROR'
    }
}

# Test file paths and directories
TEST_PATHS = {
    'temp_dir': tempfile.gettempdir(),
    'test_data_dir': PROJECT_ROOT / 'tests' / 'data',
    'test_reports_dir': PROJECT_ROOT / 'test_reports',
    'coverage_dir': PROJECT_ROOT / 'test_reports' / 'coverage',
    'logs_dir': PROJECT_ROOT / 'logs' / 'test_logs',
    'fixtures_dir': PROJECT_ROOT / 'tests' / 'fixtures'
}

# Ensure test directories exist
for path in TEST_PATHS.values():
    if isinstance(path, Path):
        path.mkdir(parents=True, exist_ok=True)

# Test markers and categories
TEST_MARKERS = {
    'unit': 'Unit tests - isolated component testing',
    'integration': 'Integration tests - component interaction testing',
    'performance': 'Performance tests - speed and resource usage testing',
    'security': 'Security tests - vulnerability and compliance testing',
    'slow': 'Slow tests - tests that take longer than 5 seconds',
    'external': 'External tests - require external services',
    'database': 'Database tests - require database connection',
    'api': 'API tests - test REST API endpoints',
    'workflow': 'Workflow tests - test workflow execution',
    'rag': 'RAG tests - test RAG system functionality',
    'auth': 'Authentication tests - test security and permissions',
    'gui': 'GUI tests - test user interface components'
}

# Coverage configuration
COVERAGE_CONFIG = {
    'source': ['backend'],
    'omit': [
        '*/tests/*',
        '*/venv/*',
        '*/env/*',
        '*/__pycache__/*',
        '*/migrations/*',
        '*/alembic/*'
    ],
    'exclude_lines': [
        'pragma: no cover',
        'def __repr__',
        'if self.debug:',
        'if settings.DEBUG',
        'raise AssertionError',
        'raise NotImplementedError',
        'if 0:',
        'if __name__ == .__main__.'
    ],
    'fail_under': 85,
    'show_missing': True,
    'skip_covered': False,
    'precision': 1
}

# Logging configuration for tests
TEST_LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        },
        'simple': {
            'format': '%(levelname)s - %(message)s'
        }
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'INFO',
            'formatter': 'simple',
            'stream': 'ext://sys.stdout'
        },
        'file': {
            'class': 'logging.FileHandler',
            'level': 'DEBUG',
            'formatter': 'detailed',
            'filename': str(TEST_PATHS['logs_dir'] / 'test.log'),
            'mode': 'a'
        }
    },
    'loggers': {
        'connect_by_snash': {
            'level': 'DEBUG',
            'handlers': ['console', 'file'],
            'propagate': False
        },
        'tests': {
            'level': 'DEBUG',
            'handlers': ['console', 'file'],
            'propagate': False
        }
    },
    'root': {
        'level': 'WARNING',
        'handlers': ['console']
    }
}


class TestConfig:
    """Test configuration class for easy access to test settings."""
    
    def __init__(self, environment: str = 'unit'):
        """Initialize test configuration for specified environment.
        
        Args:
            environment: Test environment name ('unit', 'integration', 'performance', 'security')
        """
        if environment not in TEST_ENVIRONMENTS:
            raise ValueError(f"Unknown test environment: {environment}")
        
        self.environment = environment
        self.config = TEST_ENVIRONMENTS[environment].copy()
        
        # Override with environment variables if present
        self._load_environment_overrides()
    
    def _load_environment_overrides(self):
        """Load configuration overrides from environment variables."""
        env_mappings = {
            'TEST_DATABASE_URL': 'database_url',
            'TEST_REDIS_URL': 'redis_url',
            'TEST_LOG_LEVEL': 'log_level',
            'TEST_TIMEOUT': 'timeout'
        }
        
        for env_var, config_key in env_mappings.items():
            value = os.getenv(env_var)
            if value:
                # Convert timeout to int if it's a timeout setting
                if config_key == 'timeout':
                    try:
                        value = int(value)
                    except ValueError:
                        continue
                
                self.config[config_key] = value
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value.
        
        Args:
            key: Configuration key
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        return self.config.get(key, default)
    
    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration for current environment.
        
        Returns:
            Database configuration dictionary
        """
        config = TEST_DATABASE_CONFIG.copy()
        config['url'] = self.config['database_url']
        return config
    
    def get_security_config(self) -> Dict[str, Any]:
        """Get security configuration for current environment.
        
        Returns:
            Security configuration dictionary
        """
        return TEST_SECURITY_CONFIG.copy()
    
    def get_performance_thresholds(self) -> Dict[str, Any]:
        """Get performance thresholds for current environment.
        
        Returns:
            Performance thresholds dictionary
        """
        return PERFORMANCE_THRESHOLDS.copy()
    
    def get_test_data(self, category: str) -> Any:
        """Get test data for specified category.
        
        Args:
            category: Test data category
            
        Returns:
            Test data for category
        """
        return TEST_DATA_CONFIG.get(category, {})
    
    def get_mock_response(self, response_type: str) -> Any:
        """Get mock API response for testing.
        
        Args:
            response_type: Type of mock response
            
        Returns:
            Mock response data
        """
        return MOCK_API_RESPONSES.get(response_type, {})
    
    def is_environment(self, env_name: str) -> bool:
        """Check if current environment matches specified name.
        
        Args:
            env_name: Environment name to check
            
        Returns:
            True if environment matches
        """
        return self.environment == env_name
    
    def should_mock_external_apis(self) -> bool:
        """Check if external APIs should be mocked.
        
        Returns:
            True if external APIs should be mocked
        """
        return self.config.get('mock_external_apis', True)
    
    def get_timeout(self) -> int:
        """Get timeout for current environment.
        
        Returns:
            Timeout in seconds
        """
        return self.config.get('timeout', 30)


def get_test_config(environment: str = None) -> TestConfig:
    """Get test configuration for specified environment.
    
    Args:
        environment: Test environment name (defaults to PYTEST_CURRENT_TEST environment)
        
    Returns:
        TestConfig instance
    """
    if environment is None:
        # Try to detect environment from pytest
        current_test = os.getenv('PYTEST_CURRENT_TEST', '')
        if 'integration' in current_test:
            environment = 'integration'
        elif 'performance' in current_test:
            environment = 'performance'
        elif 'security' in current_test:
            environment = 'security'
        else:
            environment = 'unit'
    
    return TestConfig(environment)


# Export commonly used configurations
__all__ = [
    'TestConfig',
    'get_test_config',
    'TEST_ENVIRONMENTS',
    'TEST_DATABASE_CONFIG',
    'TEST_SECURITY_CONFIG',
    'PERFORMANCE_THRESHOLDS',
    'TEST_DATA_CONFIG',
    'MOCK_API_RESPONSES',
    'TEST_PATHS',
    'TEST_MARKERS',
    'COVERAGE_CONFIG',
    'TEST_LOGGING_CONFIG'
]