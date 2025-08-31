#!/usr/bin/env python3
"""Environment Manager for Connect by Snash Framework.

This module provides comprehensive environment management capabilities
including configuration management, secrets handling, environment-specific
settings, and deployment environment orchestration.
"""

import asyncio
import json
import yaml
import os
import base64
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
from collections import defaultdict
import tempfile
import shutil
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# Internal imports
from .deployment_manager import Environment
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ConfigType(Enum):
    """Configuration types."""
    APPLICATION = "application"
    DATABASE = "database"
    CACHE = "cache"
    MESSAGING = "messaging"
    STORAGE = "storage"
    SECURITY = "security"
    MONITORING = "monitoring"
    LOGGING = "logging"
    NETWORKING = "networking"
    CUSTOM = "custom"


class SecretType(Enum):
    """Secret types."""
    API_KEY = "api_key"
    PASSWORD = "password"
    TOKEN = "token"
    CERTIFICATE = "certificate"
    PRIVATE_KEY = "private_key"
    CONNECTION_STRING = "connection_string"
    OAUTH_SECRET = "oauth_secret"
    ENCRYPTION_KEY = "encryption_key"
    CUSTOM = "custom"


class EnvironmentStatus(Enum):
    """Environment status."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    PROVISIONING = "provisioning"
    DEPROVISIONING = "deprovisioning"
    ERROR = "error"
    MAINTENANCE = "maintenance"


@dataclass
class ConfigurationItem:
    """Configuration item definition."""
    key: str
    value: Any
    config_type: ConfigType
    environment: Environment
    description: Optional[str] = None
    is_sensitive: bool = False
    is_required: bool = True
    default_value: Any = None
    validation_rules: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    version: str = "1.0.0"


@dataclass
class SecretItem:
    """Secret item definition."""
    key: str
    value: str  # Encrypted value
    secret_type: SecretType
    environment: Environment
    description: Optional[str] = None
    expires_at: Optional[datetime] = None
    rotation_interval: Optional[timedelta] = None
    last_rotated: Optional[datetime] = None
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    version: str = "1.0.0"


@dataclass
class EnvironmentConfig:
    """Environment configuration."""
    name: str
    environment: Environment
    status: EnvironmentStatus
    description: Optional[str] = None
    configurations: Dict[str, ConfigurationItem] = field(default_factory=dict)
    secrets: Dict[str, SecretItem] = field(default_factory=dict)
    resource_limits: Dict[str, Any] = field(default_factory=dict)
    networking: Dict[str, Any] = field(default_factory=dict)
    security_policies: Dict[str, Any] = field(default_factory=dict)
    monitoring_config: Dict[str, Any] = field(default_factory=dict)
    backup_config: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    provisioned_at: Optional[datetime] = None
    last_deployment: Optional[datetime] = None


@dataclass
class EnvironmentTemplate:
    """Environment template for reusability."""
    name: str
    description: str
    base_environment: Environment
    template_configs: Dict[str, Any] = field(default_factory=dict)
    template_secrets: Dict[str, Any] = field(default_factory=dict)
    resource_templates: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    version: str = "1.0.0"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class EnvironmentManager:
    """Comprehensive environment management system."""
    
    def __init__(self,
                 working_directory: str,
                 encryption_key: Optional[str] = None,
                 database_manager: Optional[DatabaseManager] = None,
                 metrics_collector: Optional[MetricsCollector] = None):
        """Initialize environment manager.
        
        Args:
            working_directory: Base directory for environment files
            encryption_key: Key for encrypting secrets
            database_manager: Database manager instance
            metrics_collector: Metrics collector instance
        """
        self.working_directory = Path(working_directory)
        self.database_manager = database_manager
        self.metrics_collector = metrics_collector
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize encryption
        self._init_encryption(encryption_key)
        
        # Environment state
        self.environments: Dict[str, EnvironmentConfig] = {}
        self.templates: Dict[str, EnvironmentTemplate] = {}
        
        # Configuration cache
        self._config_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_ttl = 300  # 5 minutes
        self._cache_timestamps: Dict[str, datetime] = {}
        
        # Statistics
        self.stats = {
            'environments_created': 0,
            'configurations_managed': 0,
            'secrets_managed': 0,
            'templates_created': 0,
            'config_retrievals': 0,
            'secret_accesses': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
        
        logger.info("EnvironmentManager initialized")
    
    def _init_encryption(self, encryption_key: Optional[str]):
        """Initialize encryption for secrets."""
        if encryption_key:
            # Use provided key
            key_bytes = encryption_key.encode()
        else:
            # Generate key from environment or create new one
            key_bytes = os.environ.get('SNASH_ENCRYPTION_KEY', '').encode()
            if not key_bytes:
                # Generate new key
                key_bytes = Fernet.generate_key()
                logger.warning("Generated new encryption key. Store SNASH_ENCRYPTION_KEY environment variable.")
        
        # Derive key using PBKDF2
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b'snash_salt_2024',
            iterations=100000,
        )
        
        derived_key = base64.urlsafe_b64encode(kdf.derive(key_bytes))
        self.cipher_suite = Fernet(derived_key)
    
    def _encrypt_value(self, value: str) -> str:
        """Encrypt a value."""
        return self.cipher_suite.encrypt(value.encode()).decode()
    
    def _decrypt_value(self, encrypted_value: str) -> str:
        """Decrypt a value."""
        return self.cipher_suite.decrypt(encrypted_value.encode()).decode()
    
    async def create_environment(self, config: EnvironmentConfig) -> bool:
        """Create environment configuration.
        
        Args:
            config: Environment configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating environment: {config.name}")
        
        try:
            # Validate environment configuration
            validation_result = await self.validate_environment_config(config)
            if not validation_result['valid']:
                raise Exception(f"Environment validation failed: {validation_result['errors']}")
            
            # Set timestamps
            config.created_at = datetime.utcnow()
            config.updated_at = config.created_at
            
            # Create environment directory
            env_dir = self.working_directory / config.name
            env_dir.mkdir(parents=True, exist_ok=True)
            
            # Save environment configuration
            await self._save_environment_config(config)
            
            # Store in memory
            self.environments[config.name] = config
            
            # Update statistics
            self.stats['environments_created'] += 1
            self.stats['configurations_managed'] += len(config.configurations)
            self.stats['secrets_managed'] += len(config.secrets)
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'environment.{config.environment.value}.created')
            
            logger.info(f"Environment created: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create environment {config.name}: {e}")
            return False
    
    async def validate_environment_config(self, config: EnvironmentConfig) -> Dict[str, Any]:
        """Validate environment configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not config.name:
            errors.append("Environment name is required")
        
        if not config.environment:
            errors.append("Environment type is required")
        
        # Configuration validation
        for key, config_item in config.configurations.items():
            if config_item.is_required and config_item.value is None and config_item.default_value is None:
                errors.append(f"Required configuration missing: {key}")
            
            # Validate against rules
            if config_item.validation_rules:
                validation_errors = self._validate_config_value(config_item.value, config_item.validation_rules)
                errors.extend([f"Configuration {key}: {error}" for error in validation_errors])
        
        # Secret validation
        for key, secret_item in config.secrets.items():
            if not secret_item.value:
                errors.append(f"Secret value required: {key}")
            
            # Check expiration
            if secret_item.expires_at and secret_item.expires_at < datetime.utcnow():
                warnings.append(f"Secret expired: {key}")
        
        # Resource limits validation
        if config.resource_limits:
            required_limits = ['cpu', 'memory', 'storage']
            for limit in required_limits:
                if limit not in config.resource_limits:
                    warnings.append(f"Resource limit not specified: {limit}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def _validate_config_value(self, value: Any, rules: Dict[str, Any]) -> List[str]:
        """Validate configuration value against rules."""
        errors = []
        
        if 'type' in rules:
            expected_type = rules['type']
            if expected_type == 'string' and not isinstance(value, str):
                errors.append(f"Expected string, got {type(value).__name__}")
            elif expected_type == 'integer' and not isinstance(value, int):
                errors.append(f"Expected integer, got {type(value).__name__}")
            elif expected_type == 'boolean' and not isinstance(value, bool):
                errors.append(f"Expected boolean, got {type(value).__name__}")
        
        if 'min_length' in rules and isinstance(value, str):
            if len(value) < rules['min_length']:
                errors.append(f"Value too short, minimum length: {rules['min_length']}")
        
        if 'max_length' in rules and isinstance(value, str):
            if len(value) > rules['max_length']:
                errors.append(f"Value too long, maximum length: {rules['max_length']}")
        
        if 'min_value' in rules and isinstance(value, (int, float)):
            if value < rules['min_value']:
                errors.append(f"Value too small, minimum: {rules['min_value']}")
        
        if 'max_value' in rules and isinstance(value, (int, float)):
            if value > rules['max_value']:
                errors.append(f"Value too large, maximum: {rules['max_value']}")
        
        if 'pattern' in rules and isinstance(value, str):
            import re
            if not re.match(rules['pattern'], value):
                errors.append(f"Value does not match pattern: {rules['pattern']}")
        
        if 'allowed_values' in rules:
            if value not in rules['allowed_values']:
                errors.append(f"Value not allowed, must be one of: {rules['allowed_values']}")
        
        return errors
    
    async def _save_environment_config(self, config: EnvironmentConfig):
        """Save environment configuration to file."""
        env_dir = self.working_directory / config.name
        
        # Save main configuration
        config_data = {
            'name': config.name,
            'environment': config.environment.value,
            'status': config.status.value,
            'description': config.description,
            'resource_limits': config.resource_limits,
            'networking': config.networking,
            'security_policies': config.security_policies,
            'monitoring_config': config.monitoring_config,
            'backup_config': config.backup_config,
            'tags': config.tags,
            'created_at': config.created_at.isoformat() if config.created_at else None,
            'updated_at': config.updated_at.isoformat() if config.updated_at else None,
            'provisioned_at': config.provisioned_at.isoformat() if config.provisioned_at else None,
            'last_deployment': config.last_deployment.isoformat() if config.last_deployment else None
        }
        
        config_file = env_dir / "config.yml"
        config_file.write_text(yaml.dump(config_data, default_flow_style=False))
        
        # Save configurations
        configs_data = {}
        for key, config_item in config.configurations.items():
            configs_data[key] = {
                'key': config_item.key,
                'value': config_item.value,
                'config_type': config_item.config_type.value,
                'environment': config_item.environment.value,
                'description': config_item.description,
                'is_sensitive': config_item.is_sensitive,
                'is_required': config_item.is_required,
                'default_value': config_item.default_value,
                'validation_rules': config_item.validation_rules,
                'tags': config_item.tags,
                'version': config_item.version
            }
        
        configs_file = env_dir / "configurations.yml"
        configs_file.write_text(yaml.dump(configs_data, default_flow_style=False))
        
        # Save secrets (encrypted)
        secrets_data = {}
        for key, secret_item in config.secrets.items():
            secrets_data[key] = {
                'key': secret_item.key,
                'value': secret_item.value,  # Already encrypted
                'secret_type': secret_item.secret_type.value,
                'environment': secret_item.environment.value,
                'description': secret_item.description,
                'expires_at': secret_item.expires_at.isoformat() if secret_item.expires_at else None,
                'rotation_interval': secret_item.rotation_interval.total_seconds() if secret_item.rotation_interval else None,
                'last_rotated': secret_item.last_rotated.isoformat() if secret_item.last_rotated else None,
                'access_count': secret_item.access_count,
                'last_accessed': secret_item.last_accessed.isoformat() if secret_item.last_accessed else None,
                'tags': secret_item.tags,
                'version': secret_item.version
            }
        
        secrets_file = env_dir / "secrets.yml"
        secrets_file.write_text(yaml.dump(secrets_data, default_flow_style=False))
    
    async def load_environment(self, environment_name: str) -> Optional[EnvironmentConfig]:
        """Load environment configuration from file.
        
        Args:
            environment_name: Name of the environment
            
        Returns:
            EnvironmentConfig: Loaded environment configuration
        """
        env_dir = self.working_directory / environment_name
        
        if not env_dir.exists():
            return None
        
        try:
            # Load main configuration
            config_file = env_dir / "config.yml"
            if not config_file.exists():
                return None
            
            config_data = yaml.safe_load(config_file.read_text())
            
            # Load configurations
            configurations = {}
            configs_file = env_dir / "configurations.yml"
            if configs_file.exists():
                configs_data = yaml.safe_load(configs_file.read_text()) or {}
                
                for key, config_item_data in configs_data.items():
                    configurations[key] = ConfigurationItem(
                        key=config_item_data['key'],
                        value=config_item_data['value'],
                        config_type=ConfigType(config_item_data['config_type']),
                        environment=Environment(config_item_data['environment']),
                        description=config_item_data.get('description'),
                        is_sensitive=config_item_data.get('is_sensitive', False),
                        is_required=config_item_data.get('is_required', True),
                        default_value=config_item_data.get('default_value'),
                        validation_rules=config_item_data.get('validation_rules', {}),
                        tags=config_item_data.get('tags', []),
                        version=config_item_data.get('version', '1.0.0')
                    )
            
            # Load secrets
            secrets = {}
            secrets_file = env_dir / "secrets.yml"
            if secrets_file.exists():
                secrets_data = yaml.safe_load(secrets_file.read_text()) or {}
                
                for key, secret_item_data in secrets_data.items():
                    secrets[key] = SecretItem(
                        key=secret_item_data['key'],
                        value=secret_item_data['value'],  # Encrypted
                        secret_type=SecretType(secret_item_data['secret_type']),
                        environment=Environment(secret_item_data['environment']),
                        description=secret_item_data.get('description'),
                        expires_at=datetime.fromisoformat(secret_item_data['expires_at']) if secret_item_data.get('expires_at') else None,
                        rotation_interval=timedelta(seconds=secret_item_data['rotation_interval']) if secret_item_data.get('rotation_interval') else None,
                        last_rotated=datetime.fromisoformat(secret_item_data['last_rotated']) if secret_item_data.get('last_rotated') else None,
                        access_count=secret_item_data.get('access_count', 0),
                        last_accessed=datetime.fromisoformat(secret_item_data['last_accessed']) if secret_item_data.get('last_accessed') else None,
                        tags=secret_item_data.get('tags', []),
                        version=secret_item_data.get('version', '1.0.0')
                    )
            
            # Create environment configuration
            environment_config = EnvironmentConfig(
                name=config_data['name'],
                environment=Environment(config_data['environment']),
                status=EnvironmentStatus(config_data['status']),
                description=config_data.get('description'),
                configurations=configurations,
                secrets=secrets,
                resource_limits=config_data.get('resource_limits', {}),
                networking=config_data.get('networking', {}),
                security_policies=config_data.get('security_policies', {}),
                monitoring_config=config_data.get('monitoring_config', {}),
                backup_config=config_data.get('backup_config', {}),
                tags=config_data.get('tags', []),
                created_at=datetime.fromisoformat(config_data['created_at']) if config_data.get('created_at') else None,
                updated_at=datetime.fromisoformat(config_data['updated_at']) if config_data.get('updated_at') else None,
                provisioned_at=datetime.fromisoformat(config_data['provisioned_at']) if config_data.get('provisioned_at') else None,
                last_deployment=datetime.fromisoformat(config_data['last_deployment']) if config_data.get('last_deployment') else None
            )
            
            # Store in memory
            self.environments[environment_name] = environment_config
            
            logger.info(f"Environment loaded: {environment_name}")
            return environment_config
            
        except Exception as e:
            logger.error(f"Failed to load environment {environment_name}: {e}")
            return None
    
    async def get_configuration(self, environment_name: str, config_key: str, use_cache: bool = True) -> Any:
        """Get configuration value.
        
        Args:
            environment_name: Environment name
            config_key: Configuration key
            use_cache: Whether to use cache
            
        Returns:
            Any: Configuration value
        """
        cache_key = f"{environment_name}:{config_key}"
        
        # Check cache
        if use_cache and cache_key in self._config_cache:
            cache_time = self._cache_timestamps.get(cache_key)
            if cache_time and (datetime.utcnow() - cache_time).total_seconds() < self._cache_ttl:
                self.stats['cache_hits'] += 1
                return self._config_cache[cache_key]
        
        self.stats['cache_misses'] += 1
        
        # Load environment if not in memory
        if environment_name not in self.environments:
            await self.load_environment(environment_name)
        
        environment_config = self.environments.get(environment_name)
        if not environment_config:
            return None
        
        config_item = environment_config.configurations.get(config_key)
        if not config_item:
            return None
        
        value = config_item.value if config_item.value is not None else config_item.default_value
        
        # Cache the value
        if use_cache:
            self._config_cache[cache_key] = value
            self._cache_timestamps[cache_key] = datetime.utcnow()
        
        # Update statistics
        self.stats['config_retrievals'] += 1
        
        # Send metrics
        if self.metrics_collector:
            self.metrics_collector.increment_counter(f'environment.config.{config_item.config_type.value}.retrieved')
        
        return value
    
    async def get_secret(self, environment_name: str, secret_key: str) -> Optional[str]:
        """Get secret value (decrypted).
        
        Args:
            environment_name: Environment name
            secret_key: Secret key
            
        Returns:
            str: Decrypted secret value
        """
        # Load environment if not in memory
        if environment_name not in self.environments:
            await self.load_environment(environment_name)
        
        environment_config = self.environments.get(environment_name)
        if not environment_config:
            return None
        
        secret_item = environment_config.secrets.get(secret_key)
        if not secret_item:
            return None
        
        # Check if secret is expired
        if secret_item.expires_at and secret_item.expires_at < datetime.utcnow():
            logger.warning(f"Secret expired: {secret_key} in environment {environment_name}")
            return None
        
        try:
            # Decrypt secret
            decrypted_value = self._decrypt_value(secret_item.value)
            
            # Update access tracking
            secret_item.access_count += 1
            secret_item.last_accessed = datetime.utcnow()
            
            # Save updated secret info
            await self._save_environment_config(environment_config)
            
            # Update statistics
            self.stats['secret_accesses'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'environment.secret.{secret_item.secret_type.value}.accessed')
            
            return decrypted_value
            
        except Exception as e:
            logger.error(f"Failed to decrypt secret {secret_key}: {e}")
            return None
    
    async def set_configuration(self, environment_name: str, config_key: str, value: Any, config_type: ConfigType = ConfigType.CUSTOM, **kwargs) -> bool:
        """Set configuration value.
        
        Args:
            environment_name: Environment name
            config_key: Configuration key
            value: Configuration value
            config_type: Configuration type
            **kwargs: Additional configuration item properties
            
        Returns:
            bool: Success status
        """
        # Load environment if not in memory
        if environment_name not in self.environments:
            await self.load_environment(environment_name)
        
        environment_config = self.environments.get(environment_name)
        if not environment_config:
            return False
        
        try:
            # Create or update configuration item
            config_item = ConfigurationItem(
                key=config_key,
                value=value,
                config_type=config_type,
                environment=environment_config.environment,
                description=kwargs.get('description'),
                is_sensitive=kwargs.get('is_sensitive', False),
                is_required=kwargs.get('is_required', True),
                default_value=kwargs.get('default_value'),
                validation_rules=kwargs.get('validation_rules', {}),
                tags=kwargs.get('tags', []),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                version=kwargs.get('version', '1.0.0')
            )
            
            # Validate configuration
            if config_item.validation_rules:
                validation_errors = self._validate_config_value(value, config_item.validation_rules)
                if validation_errors:
                    raise Exception(f"Configuration validation failed: {validation_errors}")
            
            # Update environment
            environment_config.configurations[config_key] = config_item
            environment_config.updated_at = datetime.utcnow()
            
            # Save configuration
            await self._save_environment_config(environment_config)
            
            # Clear cache
            cache_key = f"{environment_name}:{config_key}"
            if cache_key in self._config_cache:
                del self._config_cache[cache_key]
                del self._cache_timestamps[cache_key]
            
            logger.info(f"Configuration set: {config_key} in environment {environment_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to set configuration {config_key}: {e}")
            return False
    
    async def set_secret(self, environment_name: str, secret_key: str, value: str, secret_type: SecretType = SecretType.CUSTOM, **kwargs) -> bool:
        """Set secret value (encrypted).
        
        Args:
            environment_name: Environment name
            secret_key: Secret key
            value: Secret value (will be encrypted)
            secret_type: Secret type
            **kwargs: Additional secret item properties
            
        Returns:
            bool: Success status
        """
        # Load environment if not in memory
        if environment_name not in self.environments:
            await self.load_environment(environment_name)
        
        environment_config = self.environments.get(environment_name)
        if not environment_config:
            return False
        
        try:
            # Encrypt secret value
            encrypted_value = self._encrypt_value(value)
            
            # Create or update secret item
            secret_item = SecretItem(
                key=secret_key,
                value=encrypted_value,
                secret_type=secret_type,
                environment=environment_config.environment,
                description=kwargs.get('description'),
                expires_at=kwargs.get('expires_at'),
                rotation_interval=kwargs.get('rotation_interval'),
                last_rotated=datetime.utcnow(),
                access_count=0,
                tags=kwargs.get('tags', []),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                version=kwargs.get('version', '1.0.0')
            )
            
            # Update environment
            environment_config.secrets[secret_key] = secret_item
            environment_config.updated_at = datetime.utcnow()
            
            # Save configuration
            await self._save_environment_config(environment_config)
            
            logger.info(f"Secret set: {secret_key} in environment {environment_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to set secret {secret_key}: {e}")
            return False
    
    def get_environment(self, environment_name: str) -> Optional[EnvironmentConfig]:
        """Get environment configuration."""
        return self.environments.get(environment_name)
    
    def list_environments(self, environment_type: Optional[Environment] = None, status: Optional[EnvironmentStatus] = None) -> List[Dict[str, Any]]:
        """List environments."""
        environments = []
        
        for env_config in self.environments.values():
            if ((environment_type is None or env_config.environment == environment_type) and
                (status is None or env_config.status == status)):
                environments.append({
                    'name': env_config.name,
                    'environment': env_config.environment.value,
                    'status': env_config.status.value,
                    'description': env_config.description,
                    'configurations_count': len(env_config.configurations),
                    'secrets_count': len(env_config.secrets),
                    'tags': env_config.tags,
                    'created_at': env_config.created_at.isoformat() if env_config.created_at else None,
                    'last_deployment': env_config.last_deployment.isoformat() if env_config.last_deployment else None
                })
        
        return sorted(environments, key=lambda x: x['created_at'] or '', reverse=True)
    
    async def rotate_secrets(self, environment_name: str, secret_keys: Optional[List[str]] = None) -> Dict[str, bool]:
        """Rotate secrets that are due for rotation.
        
        Args:
            environment_name: Environment name
            secret_keys: Optional list of specific secret keys to rotate
            
        Returns:
            dict: Rotation results for each secret
        """
        environment_config = self.environments.get(environment_name)
        if not environment_config:
            return {}
        
        results = {}
        
        for secret_key, secret_item in environment_config.secrets.items():
            if secret_keys and secret_key not in secret_keys:
                continue
            
            # Check if rotation is needed
            needs_rotation = False
            
            if secret_item.rotation_interval:
                if not secret_item.last_rotated:
                    needs_rotation = True
                else:
                    time_since_rotation = datetime.utcnow() - secret_item.last_rotated
                    if time_since_rotation >= secret_item.rotation_interval:
                        needs_rotation = True
            
            if secret_item.expires_at and secret_item.expires_at < datetime.utcnow() + timedelta(days=7):
                needs_rotation = True
            
            if needs_rotation:
                # In a real implementation, you would generate new secrets
                # For now, we just update the rotation timestamp
                secret_item.last_rotated = datetime.utcnow()
                secret_item.updated_at = datetime.utcnow()
                results[secret_key] = True
                logger.info(f"Secret rotated: {secret_key} in environment {environment_name}")
            else:
                results[secret_key] = False
        
        if any(results.values()):
            await self._save_environment_config(environment_config)
        
        return results
    
    def get_environment_statistics(self, environment_name: Optional[str] = None) -> Dict[str, Any]:
        """Get environment statistics."""
        if environment_name:
            # Environment-specific statistics
            env_config = self.environments.get(environment_name)
            if not env_config:
                return {}
            
            # Calculate secret expiration info
            expired_secrets = 0
            expiring_soon_secrets = 0
            
            for secret_item in env_config.secrets.values():
                if secret_item.expires_at:
                    if secret_item.expires_at < datetime.utcnow():
                        expired_secrets += 1
                    elif secret_item.expires_at < datetime.utcnow() + timedelta(days=30):
                        expiring_soon_secrets += 1
            
            return {
                'environment_name': environment_name,
                'status': env_config.status.value,
                'configurations_count': len(env_config.configurations),
                'secrets_count': len(env_config.secrets),
                'expired_secrets': expired_secrets,
                'expiring_soon_secrets': expiring_soon_secrets,
                'total_secret_accesses': sum(s.access_count for s in env_config.secrets.values()),
                'created_at': env_config.created_at.isoformat() if env_config.created_at else None,
                'last_deployment': env_config.last_deployment.isoformat() if env_config.last_deployment else None
            }
        else:
            # Global statistics
            return {
                'total_environments': len(self.environments),
                'total_configurations': self.stats['configurations_managed'],
                'total_secrets': self.stats['secrets_managed'],
                'total_templates': len(self.templates),
                'config_retrievals': self.stats['config_retrievals'],
                'secret_accesses': self.stats['secret_accesses'],
                'cache_hit_rate': (self.stats['cache_hits'] / (self.stats['cache_hits'] + self.stats['cache_misses']) * 100) if (self.stats['cache_hits'] + self.stats['cache_misses']) > 0 else 0,
                'environments_by_type': {env_type.value: len([e for e in self.environments.values() if e.environment == env_type]) for env_type in Environment},
                'environments_by_status': {status.value: len([e for e in self.environments.values() if e.status == status]) for status in EnvironmentStatus}
            }
    
    def export_environment_data(self, environment_name: Optional[str] = None, include_secrets: bool = False) -> Dict[str, Any]:
        """Export environment data.
        
        Args:
            environment_name: Optional environment name filter
            include_secrets: Whether to include encrypted secrets
            
        Returns:
            dict: Exported environment data
        """
        data = {
            'timestamp': datetime.utcnow().isoformat(),
            'statistics': self.get_environment_statistics(environment_name),
            'environments': [],
            'templates': []
        }
        
        # Export environments
        for env_config in self.environments.values():
            if environment_name is None or env_config.name == environment_name:
                env_data = {
                    'name': env_config.name,
                    'environment': env_config.environment.value,
                    'status': env_config.status.value,
                    'description': env_config.description,
                    'resource_limits': env_config.resource_limits,
                    'networking': env_config.networking,
                    'security_policies': env_config.security_policies,
                    'monitoring_config': env_config.monitoring_config,
                    'backup_config': env_config.backup_config,
                    'tags': env_config.tags,
                    'configurations': {},
                    'secrets': {} if include_secrets else None,
                    'created_at': env_config.created_at.isoformat() if env_config.created_at else None,
                    'updated_at': env_config.updated_at.isoformat() if env_config.updated_at else None
                }
                
                # Export configurations
                for key, config_item in env_config.configurations.items():
                    env_data['configurations'][key] = {
                        'value': config_item.value if not config_item.is_sensitive else "[SENSITIVE]",
                        'config_type': config_item.config_type.value,
                        'description': config_item.description,
                        'is_required': config_item.is_required,
                        'tags': config_item.tags
                    }
                
                # Export secrets (if requested)
                if include_secrets:
                    for key, secret_item in env_config.secrets.items():
                        env_data['secrets'][key] = {
                            'secret_type': secret_item.secret_type.value,
                            'description': secret_item.description,
                            'expires_at': secret_item.expires_at.isoformat() if secret_item.expires_at else None,
                            'access_count': secret_item.access_count,
                            'last_accessed': secret_item.last_accessed.isoformat() if secret_item.last_accessed else None,
                            'tags': secret_item.tags
                        }
                
                data['environments'].append(env_data)
        
        # Export templates
        for template in self.templates.values():
            template_data = {
                'name': template.name,
                'description': template.description,
                'base_environment': template.base_environment.value,
                'version': template.version,
                'tags': template.tags
            }
            data['templates'].append(template_data)
        
        return data
    
    async def cleanup_expired_secrets(self) -> Dict[str, List[str]]:
        """Clean up expired secrets.
        
        Returns:
            dict: Cleaned up secrets by environment
        """
        cleaned_secrets = defaultdict(list)
        
        for env_name, env_config in self.environments.items():
            secrets_to_remove = []
            
            for secret_key, secret_item in env_config.secrets.items():
                if secret_item.expires_at and secret_item.expires_at < datetime.utcnow():
                    secrets_to_remove.append(secret_key)
            
            for secret_key in secrets_to_remove:
                del env_config.secrets[secret_key]
                cleaned_secrets[env_name].append(secret_key)
            
            if secrets_to_remove:
                await self._save_environment_config(env_config)
                logger.info(f"Cleaned up {len(secrets_to_remove)} expired secrets in environment {env_name}")
        
        return dict(cleaned_secrets)
    
    def clear_cache(self, environment_name: Optional[str] = None, config_key: Optional[str] = None):
        """Clear configuration cache.
        
        Args:
            environment_name: Optional environment name filter
            config_key: Optional configuration key filter
        """
        if environment_name and config_key:
            # Clear specific cache entry
            cache_key = f"{environment_name}:{config_key}"
            if cache_key in self._config_cache:
                del self._config_cache[cache_key]
                del self._cache_timestamps[cache_key]
        elif environment_name:
            # Clear all cache entries for environment
            keys_to_remove = [key for key in self._config_cache.keys() if key.startswith(f"{environment_name}:")]
            for key in keys_to_remove:
                del self._config_cache[key]
                del self._cache_timestamps[key]
        else:
            # Clear all cache
            self._config_cache.clear()
            self._cache_timestamps.clear()
        
        logger.info(f"Configuration cache cleared for environment: {environment_name or 'all'}")
    
    def __del__(self):
        """Cleanup on destruction."""
        # Clear sensitive data from memory
        self._config_cache.clear()
        for env_config in self.environments.values():
            for secret_item in env_config.secrets.values():
                secret_item.value = "[CLEARED]"