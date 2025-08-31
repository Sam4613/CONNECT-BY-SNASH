# Connect by Snash - Configuration Management
# Enterprise-Grade Configuration with Security Protocols

import os
from typing import Optional, Dict, Any
from pydantic import BaseSettings, Field
from enum import Enum

class Environment(str, Enum):
    """Environment types for deployment"""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"

class SecurityLevel(str, Enum):
    """Security levels for snash.guard framework"""
    BASIC = "basic"
    ENHANCED = "enhanced"
    ENTERPRISE = "enterprise"
    MILITARY_GRADE = "military_grade"

class ConnectBySnashConfig(BaseSettings):
    """Main configuration class for Connect by Snash framework"""
    
    # Core Application Settings
    app_name: str = Field(default="Connect by Snash", description="Application name")
    version: str = Field(default="1.0.0", description="Application version")
    environment: Environment = Field(default=Environment.DEVELOPMENT, description="Deployment environment")
    debug: bool = Field(default=False, description="Debug mode")
    
    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    workers: int = Field(default=4, description="Number of worker processes")
    
    # Security Configuration - Snash.World Protocols
    security_level: SecurityLevel = Field(default=SecurityLevel.ENTERPRISE, description="Security level")
    secret_key: str = Field(default="snash-world-ultra-secure-key-2024", description="Application secret key")
    jwt_secret: str = Field(default="snash-jwt-secret-enterprise-grade", description="JWT secret key")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expiration: int = Field(default=3600, description="JWT expiration in seconds")
    
    # Encryption Settings - Snash.Guard Framework
    encryption_algorithm: str = Field(default="AES-256-GCM", description="Encryption algorithm")
    key_derivation_iterations: int = Field(default=100000, description="Key derivation iterations")
    salt_length: int = Field(default=32, description="Salt length for encryption")
    
    # Database Configuration
    database_url: str = Field(default="postgresql://snash:secure@localhost:5432/connect_snash", description="Database URL")
    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis URL")
    mongodb_url: str = Field(default="mongodb://localhost:27017/connect_snash", description="MongoDB URL")
    
    # AI & ML Configuration
    max_agents: int = Field(default=100, description="Maximum number of concurrent agents")
    default_model: str = Field(default="gpt-4-turbo", description="Default language model")
    context_window: int = Field(default=128000, description="Context window size")
    max_tokens: int = Field(default=4096, description="Maximum tokens per response")
    
    # RAG Configuration
    vector_db_type: str = Field(default="chroma", description="Vector database type")
    embedding_model: str = Field(default="text-embedding-3-large", description="Embedding model")
    chunk_size: int = Field(default=1000, description="Document chunk size")
    chunk_overlap: int = Field(default=200, description="Chunk overlap")
    
    # Performance Settings
    max_concurrent_requests: int = Field(default=1000, description="Maximum concurrent requests")
    request_timeout: int = Field(default=300, description="Request timeout in seconds")
    cache_ttl: int = Field(default=3600, description="Cache TTL in seconds")
    
    # Monitoring & Logging
    log_level: str = Field(default="INFO", description="Logging level")
    enable_metrics: bool = Field(default=True, description="Enable Prometheus metrics")
    metrics_port: int = Field(default=9090, description="Metrics server port")
    
    # API Integration Settings
    api_rate_limit: int = Field(default=1000, description="API rate limit per hour")
    webhook_timeout: int = Field(default=30, description="Webhook timeout in seconds")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

class SnashWorldSecurityProtocols:
    """Snash.World proprietary security protocols implementation"""
    
    @staticmethod
    def get_security_headers() -> Dict[str, str]:
        """Get security headers for HTTP responses"""
        return {
            "X-Snash-Security": "Enterprise-Grade",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'",
            "Referrer-Policy": "strict-origin-when-cross-origin"
        }
    
    @staticmethod
    def get_cors_settings() -> Dict[str, Any]:
        """Get CORS settings for API endpoints"""
        return {
            "allow_origins": ["https://snash.world", "https://app.snash.world"],
            "allow_credentials": True,
            "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["*"],
            "expose_headers": ["X-Snash-Security"]
        }

# Global configuration instance
config = ConnectBySnashConfig()
security_protocols = SnashWorldSecurityProtocols()

# Environment-specific configurations
DEVELOPMENT_CONFIG = {
    "debug": True,
    "log_level": "DEBUG",
    "security_level": SecurityLevel.ENHANCED
}

PRODUCTION_CONFIG = {
    "debug": False,
    "log_level": "WARNING",
    "security_level": SecurityLevel.MILITARY_GRADE,
    "workers": 8
}

def get_config() -> ConnectBySnashConfig:
    """Get configuration based on environment"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    
    if env == "production":
        for key, value in PRODUCTION_CONFIG.items():
            setattr(config, key, value)
    elif env == "development":
        for key, value in DEVELOPMENT_CONFIG.items():
            setattr(config, key, value)
    
    return config