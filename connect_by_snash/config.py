#!/usr/bin/env python3
"""
Connect by Snash - Configuration Management
Comprehensive configuration system for all environments and components.

This module provides configuration classes for different deployment environments,
including security settings, database configurations, AI model settings,
and enterprise-grade deployment options.

Author: Connect by Snash Team
Version: 1.0.0
License: Enterprise License
"""

import os
import secrets
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from datetime import timedelta

# Get project root directory
BASE_DIR = Path(__file__).parent.absolute()

@dataclass
class DatabaseConfig:
    """Database configuration settings."""
    host: str = 'localhost'
    port: int = 5432
    name: str = 'connect_by_snash'
    username: str = 'postgres'
    password: str = 'password'
    driver: str = 'postgresql'
    pool_size: int = 20
    max_overflow: int = 30
    pool_timeout: int = 30
    pool_recycle: int = 3600
    echo: bool = False
    
    @property
    def uri(self) -> str:
        """Generate database URI."""
        return f"{self.driver}://{self.username}:{self.password}@{self.host}:{self.port}/{self.name}"

@dataclass
class RedisConfig:
    """Redis configuration settings."""
    host: str = 'localhost'
    port: int = 6379
    db: int = 0
    password: Optional[str] = None
    socket_timeout: int = 30
    socket_connect_timeout: int = 30
    socket_keepalive: bool = True
    socket_keepalive_options: Dict[str, int] = field(default_factory=dict)
    connection_pool_max_connections: int = 50
    retry_on_timeout: bool = True
    health_check_interval: int = 30
    
    @property
    def uri(self) -> str:
        """Generate Redis URI."""
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"

@dataclass
class SecurityConfig:
    """Security configuration settings."""
    secret_key: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_secret_key: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_access_token_expires: timedelta = timedelta(hours=1)
    jwt_refresh_token_expires: timedelta = timedelta(days=30)
    password_hash_method: str = 'bcrypt'
    password_hash_rounds: int = 12
    session_timeout: timedelta = timedelta(hours=24)
    max_login_attempts: int = 5
    lockout_duration: timedelta = timedelta(minutes=15)
    csrf_enabled: bool = True
    csrf_time_limit: int = 3600
    secure_cookies: bool = True
    session_cookie_httponly: bool = True
    session_cookie_secure: bool = True
    session_cookie_samesite: str = 'Lax'
    content_security_policy: Dict[str, str] = field(default_factory=lambda: {
        'default-src': "'self'",
        'script-src': "'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com",
        'style-src': "'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com",
        'img-src': "'self' data: https:",
        'font-src': "'self' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com",
        'connect-src': "'self' wss: ws:",
        'frame-ancestors': "'none'",
        'base-uri': "'self'",
        'form-action': "'self'"
    })
    rate_limit_default: str = "1000 per hour"
    rate_limit_login: str = "10 per minute"
    rate_limit_api: str = "100 per minute"
    encryption_algorithm: str = 'AES-256-GCM'
    enable_audit_logging: bool = True
    enable_intrusion_detection: bool = True
    enable_vulnerability_scanning: bool = True

@dataclass
class AIConfig:
    """AI and ML configuration settings."""
    # OpenAI Configuration
    openai_api_key: Optional[str] = None
    openai_model: str = 'gpt-4-turbo-preview'
    openai_max_tokens: int = 4096
    openai_temperature: float = 0.7
    openai_timeout: int = 60
    
    # Anthropic Configuration
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = 'claude-3-sonnet-20240229'
    anthropic_max_tokens: int = 4096
    anthropic_temperature: float = 0.7
    
    # Local Model Configuration
    local_model_path: Optional[str] = None
    local_model_device: str = 'auto'  # 'cpu', 'cuda', 'mps', 'auto'
    local_model_precision: str = 'fp16'  # 'fp32', 'fp16', 'int8', 'int4'
    
    # Embedding Configuration
    embedding_model: str = 'sentence-transformers/all-MiniLM-L6-v2'
    embedding_dimension: int = 384
    embedding_batch_size: int = 32
    
    # Vector Database Configuration
    vector_db_type: str = 'chroma'  # 'chroma', 'faiss', 'pinecone', 'weaviate'
    vector_db_path: str = str(BASE_DIR / 'data' / 'vector_db')
    vector_db_collection: str = 'connect_by_snash'
    
    # RAG Configuration
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 200
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.7
    rag_rerank_enabled: bool = True
    
    # Agent Configuration
    max_concurrent_agents: int = 10
    agent_timeout: int = 300
    agent_retry_attempts: int = 3
    agent_memory_size: int = 1000
    
    # Workflow Configuration
    max_workflow_steps: int = 100
    workflow_timeout: int = 3600
    workflow_retry_enabled: bool = True
    workflow_parallel_execution: bool = True

@dataclass
class MonitoringConfig:
    """Monitoring and observability configuration."""
    enable_prometheus: bool = True
    prometheus_port: int = 9090
    enable_grafana: bool = True
    grafana_port: int = 3000
    enable_jaeger: bool = True
    jaeger_port: int = 16686
    log_level: str = 'INFO'
    log_format: str = 'json'
    log_file_path: str = str(BASE_DIR / 'logs' / 'connect_by_snash.log')
    log_max_size: str = '100MB'
    log_backup_count: int = 10
    metrics_retention_days: int = 30
    trace_sampling_rate: float = 0.1
    enable_health_checks: bool = True
    health_check_interval: int = 30
    alert_webhook_url: Optional[str] = None
    alert_email_recipients: List[str] = field(default_factory=list)

@dataclass
class APIConfig:
    """API configuration settings."""
    enable_swagger: bool = True
    swagger_title: str = 'Connect by Snash API'
    swagger_version: str = '1.0.0'
    swagger_description: str = 'AI-Powered Workflow Automation Platform API'
    api_prefix: str = '/api/v1'
    cors_origins: List[str] = field(default_factory=lambda: ['*'])
    cors_methods: List[str] = field(default_factory=lambda: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'])
    cors_headers: List[str] = field(default_factory=lambda: ['Content-Type', 'Authorization'])
    request_timeout: int = 30
    max_request_size: str = '16MB'
    enable_compression: bool = True
    compression_level: int = 6

class Config:
    """
    Base configuration class with common settings.
    """
    
    # Basic Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_urlsafe(32)
    
    # Application Settings
    APP_NAME = 'Connect by Snash'
    APP_VERSION = '1.0.0'
    APP_DESCRIPTION = 'AI-Powered Workflow Automation Platform'
    
    # Server Configuration
    HOST = os.environ.get('HOST', '127.0.0.1')
    PORT = int(os.environ.get('PORT', 5000))
    DEBUG = False
    TESTING = False
    
    # Database Configuration
    DATABASE = DatabaseConfig()
    SQLALCHEMY_DATABASE_URI = DATABASE.uri
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': DATABASE.pool_size,
        'max_overflow': DATABASE.max_overflow,
        'pool_timeout': DATABASE.pool_timeout,
        'pool_recycle': DATABASE.pool_recycle,
        'echo': DATABASE.echo
    }
    
    # Redis Configuration
    REDIS = RedisConfig()
    REDIS_URL = REDIS.uri
    
    # Security Configuration
    SECURITY = SecurityConfig()
    JWT_SECRET_KEY = SECURITY.jwt_secret_key
    JWT_ACCESS_TOKEN_EXPIRES = SECURITY.jwt_access_token_expires
    JWT_REFRESH_TOKEN_EXPIRES = SECURITY.jwt_refresh_token_expires
    
    # Session Configuration
    SESSION_TYPE = 'redis'
    SESSION_PERMANENT = False
    SESSION_USE_SIGNER = True
    SESSION_KEY_PREFIX = 'connect_by_snash:'
    PERMANENT_SESSION_LIFETIME = SECURITY.session_timeout
    
    # CSRF Configuration
    WTF_CSRF_ENABLED = SECURITY.csrf_enabled
    WTF_CSRF_TIME_LIMIT = SECURITY.csrf_time_limit
    
    # Cookie Configuration
    SESSION_COOKIE_SECURE = SECURITY.session_cookie_secure
    SESSION_COOKIE_HTTPONLY = SECURITY.session_cookie_httponly
    SESSION_COOKIE_SAMESITE = SECURITY.session_cookie_samesite
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    UPLOAD_FOLDER = str(BASE_DIR / 'uploads')
    ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx', 'csv'}
    
    # AI Configuration
    AI = AIConfig()
    
    # Monitoring Configuration
    MONITORING = MonitoringConfig()
    
    # API Configuration
    API = APIConfig()
    
    # SocketIO Configuration
    SOCKETIO_ASYNC_MODE = 'threading'
    SOCKETIO_CORS_ALLOWED_ORIGINS = '*'
    SOCKETIO_PING_TIMEOUT = 60
    SOCKETIO_PING_INTERVAL = 25
    
    # Celery Configuration (for background tasks)
    CELERY_BROKER_URL = REDIS.uri
    CELERY_RESULT_BACKEND = REDIS.uri
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_TIMEZONE = 'UTC'
    CELERY_ENABLE_UTC = True
    
    # Mail Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'localhost')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    
    # Logging Configuration
    LOG_LEVEL = MONITORING.log_level
    LOG_FORMAT = MONITORING.log_format
    LOG_FILE = MONITORING.log_file_path
    
    @classmethod
    def init_app(cls, app):
        """
        Initialize application with configuration.
        
        Args:
            app: Flask application instance
        """
        # Create necessary directories
        os.makedirs(cls.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Path(cls.LOG_FILE).parent, exist_ok=True)
        os.makedirs(cls.AI.vector_db_path, exist_ok=True)
        
        # Set up logging
        import logging
        from logging.handlers import RotatingFileHandler
        
        if not app.debug and not app.testing:
            if not os.path.exists('logs'):
                os.mkdir('logs')
            
            file_handler = RotatingFileHandler(
                cls.LOG_FILE,
                maxBytes=100 * 1024 * 1024,  # 100MB
                backupCount=cls.MONITORING.log_backup_count
            )
            
            file_handler.setFormatter(logging.Formatter(
                '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
            ))
            
            file_handler.setLevel(logging.INFO)
            app.logger.addHandler(file_handler)
            app.logger.setLevel(logging.INFO)
            app.logger.info('Connect by Snash startup')

class DevelopmentConfig(Config):
    """
    Development environment configuration.
    """
    DEBUG = True
    
    # Override database for development
    DATABASE = DatabaseConfig(
        name='connect_by_snash_dev',
        echo=True
    )
    SQLALCHEMY_DATABASE_URI = DATABASE.uri
    
    # Override security for development
    SECURITY = SecurityConfig(
        secure_cookies=False,
        session_cookie_secure=False,
        csrf_enabled=False  # Disable CSRF for easier development
    )
    
    # Override AI config for development
    AI = AIConfig(
        openai_api_key=os.environ.get('OPENAI_API_KEY'),
        anthropic_api_key=os.environ.get('ANTHROPIC_API_KEY'),
        vector_db_path=str(BASE_DIR / 'data' / 'dev_vector_db')
    )
    
    # Override monitoring for development
    MONITORING = MonitoringConfig(
        log_level='DEBUG',
        enable_prometheus=False,
        enable_grafana=False,
        enable_jaeger=False
    )

class ProductionConfig(Config):
    """
    Production environment configuration.
    """
    DEBUG = False
    
    # Override database for production
    DATABASE = DatabaseConfig(
        host=os.environ.get('DB_HOST', 'localhost'),
        port=int(os.environ.get('DB_PORT', 5432)),
        name=os.environ.get('DB_NAME', 'connect_by_snash_prod'),
        username=os.environ.get('DB_USERNAME', 'postgres'),
        password=os.environ.get('DB_PASSWORD', 'password'),
        pool_size=50,
        max_overflow=100
    )
    SQLALCHEMY_DATABASE_URI = DATABASE.uri
    
    # Override Redis for production
    REDIS = RedisConfig(
        host=os.environ.get('REDIS_HOST', 'localhost'),
        port=int(os.environ.get('REDIS_PORT', 6379)),
        password=os.environ.get('REDIS_PASSWORD'),
        connection_pool_max_connections=100
    )
    REDIS_URL = REDIS.uri
    
    # Override security for production
    SECURITY = SecurityConfig(
        secret_key=os.environ.get('SECRET_KEY') or secrets.token_urlsafe(32),
        jwt_secret_key=os.environ.get('JWT_SECRET_KEY') or secrets.token_urlsafe(32),
        secure_cookies=True,
        session_cookie_secure=True,
        csrf_enabled=True,
        enable_audit_logging=True,
        enable_intrusion_detection=True,
        enable_vulnerability_scanning=True
    )
    
    # Override AI config for production
    AI = AIConfig(
        openai_api_key=os.environ.get('OPENAI_API_KEY'),
        anthropic_api_key=os.environ.get('ANTHROPIC_API_KEY'),
        vector_db_path=os.environ.get('VECTOR_DB_PATH', str(BASE_DIR / 'data' / 'prod_vector_db')),
        max_concurrent_agents=50,
        embedding_batch_size=64
    )
    
    # Override monitoring for production
    MONITORING = MonitoringConfig(
        log_level='INFO',
        enable_prometheus=True,
        enable_grafana=True,
        enable_jaeger=True,
        metrics_retention_days=90,
        alert_webhook_url=os.environ.get('ALERT_WEBHOOK_URL'),
        alert_email_recipients=os.environ.get('ALERT_EMAIL_RECIPIENTS', '').split(',')
    )
    
    # Override API config for production
    API = APIConfig(
        enable_swagger=False,  # Disable Swagger in production
        cors_origins=os.environ.get('CORS_ORIGINS', '').split(','),
        enable_compression=True
    )

class TestingConfig(Config):
    """
    Testing environment configuration.
    """
    TESTING = True
    DEBUG = True
    
    # Override database for testing
    DATABASE = DatabaseConfig(
        name='connect_by_snash_test',
        echo=False
    )
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'  # In-memory database for testing
    
    # Override Redis for testing
    REDIS = RedisConfig(
        db=1  # Use different Redis database for testing
    )
    
    # Override security for testing
    SECURITY = SecurityConfig(
        csrf_enabled=False,
        secure_cookies=False,
        session_cookie_secure=False,
        enable_audit_logging=False
    )
    
    # Override AI config for testing
    AI = AIConfig(
        vector_db_path=str(BASE_DIR / 'data' / 'test_vector_db'),
        max_concurrent_agents=2,
        agent_timeout=30
    )
    
    # Override monitoring for testing
    MONITORING = MonitoringConfig(
        log_level='DEBUG',
        enable_prometheus=False,
        enable_grafana=False,
        enable_jaeger=False,
        enable_health_checks=False
    )
    
    # Disable CSRF for testing
    WTF_CSRF_ENABLED = False

# Configuration mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}

def get_config(config_name: str = None) -> Config:
    """
    Get configuration class by name.
    
    Args:
        config_name: Configuration environment name
    
    Returns:
        Configuration class
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    return config.get(config_name, DevelopmentConfig)