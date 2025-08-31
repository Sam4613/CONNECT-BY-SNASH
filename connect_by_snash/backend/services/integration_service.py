# -*- coding: utf-8 -*-
"""
Connect by Snash - Integration Service

Comprehensive integration management service providing:
- External API connections and authentication
- Data synchronization and transformation
- Webhook management and processing
- Rate limiting and retry logic
- Integration health monitoring
- Custom connector framework
- Enterprise SaaS integrations

Author: Snash World Team
Version: 1.0.0
"""

import logging
import json
import uuid
import hashlib
import hmac
import base64
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlencode, urlparse
import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

# Import our models and managers
from ..database.models import User, Integration, AuditLog
from ..database.manager import get_database_manager
from ..monitoring.metrics import get_metrics_collector
from ..security.manager import get_security_manager, Permission
from .notification_service import get_notification_service, NotificationType, NotificationPriority

logger = logging.getLogger(__name__)

class IntegrationType(Enum):
    """Integration types"""
    REST_API = "rest_api"
    GRAPHQL = "graphql"
    WEBHOOK = "webhook"
    DATABASE = "database"
    FILE_SYSTEM = "file_system"
    MESSAGE_QUEUE = "message_queue"
    EMAIL = "email"
    CLOUD_STORAGE = "cloud_storage"
    CRM = "crm"
    ERP = "erp"
    MARKETING = "marketing"
    ANALYTICS = "analytics"
    SOCIAL_MEDIA = "social_media"
    PAYMENT = "payment"
    CUSTOM = "custom"

class AuthType(Enum):
    """Authentication types"""
    NONE = "none"
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    BASIC_AUTH = "basic_auth"
    OAUTH1 = "oauth1"
    OAUTH2 = "oauth2"
    JWT = "jwt"
    CUSTOM = "custom"

class IntegrationStatus(Enum):
    """Integration status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    PENDING = "pending"
    DISABLED = "disabled"

class SyncDirection(Enum):
    """Data synchronization direction"""
    INBOUND = "inbound"  # External -> Snash
    OUTBOUND = "outbound"  # Snash -> External
    BIDIRECTIONAL = "bidirectional"

@dataclass
class AuthConfig:
    """Authentication configuration"""
    auth_type: AuthType
    credentials: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    params: Dict[str, str] = field(default_factory=dict)
    token_refresh_url: Optional[str] = None
    token_expires_at: Optional[datetime] = None

@dataclass
class RateLimitConfig:
    """Rate limiting configuration"""
    requests_per_second: Optional[float] = None
    requests_per_minute: Optional[int] = None
    requests_per_hour: Optional[int] = None
    requests_per_day: Optional[int] = None
    burst_limit: Optional[int] = None

@dataclass
class RetryConfig:
    """Retry configuration"""
    max_retries: int = 3
    backoff_factor: float = 1.0
    retry_on_status: List[int] = field(default_factory=lambda: [429, 500, 502, 503, 504])
    retry_on_exception: List[str] = field(default_factory=lambda: ['ConnectionError', 'Timeout'])

@dataclass
class WebhookConfig:
    """Webhook configuration"""
    url: str
    secret: Optional[str] = None
    events: List[str] = field(default_factory=list)
    headers: Dict[str, str] = field(default_factory=dict)
    verify_ssl: bool = True
    timeout: int = 30

@dataclass
class DataMapping:
    """Data transformation mapping"""
    source_field: str
    target_field: str
    transformation: Optional[str] = None  # JavaScript-like expression
    default_value: Any = None
    required: bool = False

@dataclass
class IntegrationConfig:
    """Complete integration configuration"""
    integration_id: str
    name: str
    integration_type: IntegrationType
    base_url: str
    auth_config: AuthConfig
    rate_limit: Optional[RateLimitConfig] = None
    retry_config: Optional[RetryConfig] = None
    webhook_config: Optional[WebhookConfig] = None
    data_mappings: List[DataMapping] = field(default_factory=list)
    sync_direction: SyncDirection = SyncDirection.BIDIRECTIONAL
    sync_interval: Optional[int] = None  # seconds
    custom_headers: Dict[str, str] = field(default_factory=dict)
    timeout: int = 30
    verify_ssl: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class IntegrationRequest:
    """Integration API request"""
    method: str
    endpoint: str
    data: Optional[Dict[str, Any]] = None
    params: Optional[Dict[str, str]] = None
    headers: Optional[Dict[str, str]] = None
    timeout: Optional[int] = None

@dataclass
class IntegrationResponse:
    """Integration API response"""
    status_code: int
    data: Any
    headers: Dict[str, str]
    request_id: str
    duration: float
    success: bool
    error_message: Optional[str] = None

class RateLimiter:
    """Rate limiter for API requests"""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self.requests = []
        self.lock = threading.RLock()
    
    def can_make_request(self) -> bool:
        """Check if request can be made within rate limits"""
        
        with self.lock:
            now = time.time()
            
            # Clean old requests
            self.requests = [req_time for req_time in self.requests if now - req_time < 3600]
            
            # Check various limits
            if self.config.requests_per_second:
                recent_requests = [req_time for req_time in self.requests if now - req_time < 1]
                if len(recent_requests) >= self.config.requests_per_second:
                    return False
            
            if self.config.requests_per_minute:
                recent_requests = [req_time for req_time in self.requests if now - req_time < 60]
                if len(recent_requests) >= self.config.requests_per_minute:
                    return False
            
            if self.config.requests_per_hour:
                recent_requests = [req_time for req_time in self.requests if now - req_time < 3600]
                if len(recent_requests) >= self.config.requests_per_hour:
                    return False
            
            return True
    
    def record_request(self):
        """Record a request"""
        with self.lock:
            self.requests.append(time.time())
    
    def wait_time(self) -> float:
        """Get wait time before next request"""
        
        with self.lock:
            now = time.time()
            
            if self.config.requests_per_second:
                recent_requests = [req_time for req_time in self.requests if now - req_time < 1]
                if len(recent_requests) >= self.config.requests_per_second:
                    return 1.0 - (now - min(recent_requests))
            
            return 0.0

class IntegrationConnector:
    """Base class for integration connectors"""
    
    def __init__(self, config: IntegrationConfig):
        self.config = config
        self.session = requests.Session()
        self.rate_limiter = RateLimiter(config.rate_limit) if config.rate_limit else None
        
        # Setup retry strategy
        if config.retry_config:
            retry_strategy = Retry(
                total=config.retry_config.max_retries,
                backoff_factor=config.retry_config.backoff_factor,
                status_forcelist=config.retry_config.retry_on_status
            )
            adapter = HTTPAdapter(max_retries=retry_strategy)
            self.session.mount("http://", adapter)
            self.session.mount("https://", adapter)
        
        # Setup authentication
        self._setup_auth()
    
    def _setup_auth(self):
        """Setup authentication for requests"""
        
        auth_config = self.config.auth_config
        
        if auth_config.auth_type == AuthType.API_KEY:
            # Add API key to headers or params
            if 'header_name' in auth_config.credentials:
                self.session.headers[auth_config.credentials['header_name']] = auth_config.credentials['api_key']
            elif 'param_name' in auth_config.credentials:
                self.session.params[auth_config.credentials['param_name']] = auth_config.credentials['api_key']
        
        elif auth_config.auth_type == AuthType.BEARER_TOKEN:
            self.session.headers['Authorization'] = f"Bearer {auth_config.credentials['token']}"
        
        elif auth_config.auth_type == AuthType.BASIC_AUTH:
            self.session.auth = (auth_config.credentials['username'], auth_config.credentials['password'])
        
        # Add custom headers
        self.session.headers.update(auth_config.headers)
        self.session.headers.update(self.config.custom_headers)
    
    def make_request(self, request: IntegrationRequest) -> IntegrationResponse:
        """Make API request with rate limiting and error handling"""
        
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        try:
            # Check rate limits
            if self.rate_limiter:
                while not self.rate_limiter.can_make_request():
                    wait_time = self.rate_limiter.wait_time()
                    if wait_time > 0:
                        time.sleep(wait_time)
                
                self.rate_limiter.record_request()
            
            # Prepare request
            url = f"{self.config.base_url.rstrip('/')}/{request.endpoint.lstrip('/')}"
            headers = {**self.session.headers, **(request.headers or {})}
            timeout = request.timeout or self.config.timeout
            
            # Make request
            response = self.session.request(
                method=request.method.upper(),
                url=url,
                json=request.data,
                params=request.params,
                headers=headers,
                timeout=timeout,
                verify=self.config.verify_ssl
            )
            
            duration = time.time() - start_time
            
            # Parse response
            try:
                response_data = response.json() if response.content else None
            except ValueError:
                response_data = response.text
            
            success = 200 <= response.status_code < 300
            
            return IntegrationResponse(
                status_code=response.status_code,
                data=response_data,
                headers=dict(response.headers),
                request_id=request_id,
                duration=duration,
                success=success,
                error_message=None if success else f"HTTP {response.status_code}: {response.text}"
            )
        
        except Exception as e:
            duration = time.time() - start_time
            
            return IntegrationResponse(
                status_code=0,
                data=None,
                headers={},
                request_id=request_id,
                duration=duration,
                success=False,
                error_message=str(e)
            )
    
    def test_connection(self) -> bool:
        """Test integration connection"""
        
        try:
            # Make a simple request to test connectivity
            request = IntegrationRequest(
                method='GET',
                endpoint='',  # Root endpoint
                timeout=10
            )
            
            response = self.make_request(request)
            return response.success or response.status_code == 404  # 404 is OK for root endpoint
        
        except Exception as e:
            logger.error(f"Connection test failed for {self.config.integration_id}: {e}")
            return False
    
    def transform_data(self, data: Dict[str, Any], mappings: List[DataMapping]) -> Dict[str, Any]:
        """Transform data using mappings"""
        
        transformed = {}
        
        for mapping in mappings:
            try:
                # Get source value
                source_value = self._get_nested_value(data, mapping.source_field)
                
                if source_value is None and mapping.default_value is not None:
                    source_value = mapping.default_value
                
                if source_value is None and mapping.required:
                    raise ValueError(f"Required field {mapping.source_field} is missing")
                
                # Apply transformation if specified
                if mapping.transformation and source_value is not None:
                    # Simple transformations (in production, use a proper expression engine)
                    if mapping.transformation == 'upper':
                        source_value = str(source_value).upper()
                    elif mapping.transformation == 'lower':
                        source_value = str(source_value).lower()
                    elif mapping.transformation.startswith('date:'):
                        # Date formatting
                        format_str = mapping.transformation.split(':', 1)[1]
                        if isinstance(source_value, str):
                            source_value = datetime.fromisoformat(source_value).strftime(format_str)
                
                # Set target value
                self._set_nested_value(transformed, mapping.target_field, source_value)
            
            except Exception as e:
                logger.error(f"Data transformation error for {mapping.source_field}: {e}")
                if mapping.required:
                    raise
        
        return transformed
    
    def _get_nested_value(self, data: Dict[str, Any], field_path: str) -> Any:
        """Get nested value from dictionary using dot notation"""
        
        keys = field_path.split('.')
        value = data
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value
    
    def _set_nested_value(self, data: Dict[str, Any], field_path: str, value: Any):
        """Set nested value in dictionary using dot notation"""
        
        keys = field_path.split('.')
        current = data
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        current[keys[-1]] = value

class IntegrationService:
    """
    Comprehensive integration service handling external API connections,
    data synchronization, webhooks, and integration management.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.db_manager = get_database_manager()
        self.metrics_collector = get_metrics_collector()
        self.security_manager = get_security_manager()
        self.notification_service = get_notification_service()
        
        # Active integrations
        self.integrations: Dict[str, IntegrationConnector] = {}
        self.integration_lock = threading.RLock()
        
        # Webhook handlers
        self.webhook_handlers: Dict[str, Callable] = {}
        
        # Sync scheduler
        self.sync_executor = ThreadPoolExecutor(max_workers=5)
        self.sync_running = False
        self.sync_thread = None
        
        # Built-in integration templates
        self.templates = self._initialize_templates()
        
        # Start sync scheduler
        self._start_sync_scheduler()
        
        logger.info("Integration Service initialized")
    
    def create_integration(self, user_id: str, config: IntegrationConfig) -> str:
        """Create new integration"""
        
        # Validate user permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if not self.security_manager.check_permission(user.role, Permission.INTEGRATION_CREATE):
                raise PermissionError("Insufficient permissions to create integration")
            
            # Create integration record
            integration = Integration(
                name=config.name,
                integration_type=config.integration_type.value,
                configuration={
                    'base_url': config.base_url,
                    'auth_type': config.auth_config.auth_type.value,
                    'sync_direction': config.sync_direction.value,
                    'sync_interval': config.sync_interval,
                    'metadata': config.metadata
                },
                # Store encrypted credentials separately
                credentials=self.security_manager.encrypt_data(json.dumps(config.auth_config.credentials)),
                owner_id=user_id,
                status=IntegrationStatus.PENDING.value
            )
            
            session.add(integration)
            session.commit()
            session.refresh(integration)
            
            integration_id = integration.id
            config.integration_id = integration_id
        
        # Create connector
        try:
            connector = IntegrationConnector(config)
            
            # Test connection
            if connector.test_connection():
                with self.db_manager.get_session() as session:
                    integration = session.query(Integration).filter(Integration.id == integration_id).first()
                    integration.status = IntegrationStatus.ACTIVE.value
                    integration.last_sync = datetime.utcnow()
                    session.commit()
                
                # Store active connector
                with self.integration_lock:
                    self.integrations[integration_id] = connector
                
                # Track metrics
                self.metrics_collector.increment('integrations.created')
                
                # Send notification
                self.notification_service.send_template_notification(
                    user_id=user_id,
                    template_id='integration_created',
                    variables={
                        'integration_name': config.name,
                        'integration_type': config.integration_type.value
                    }
                )
                
                logger.info(f"Integration created: {integration_id}")
                
            else:
                with self.db_manager.get_session() as session:
                    integration = session.query(Integration).filter(Integration.id == integration_id).first()
                    integration.status = IntegrationStatus.ERROR.value
                    integration.error_message = "Connection test failed"
                    session.commit()
                
                raise ValueError("Integration connection test failed")
        
        except Exception as e:
            with self.db_manager.get_session() as session:
                integration = session.query(Integration).filter(Integration.id == integration_id).first()
                integration.status = IntegrationStatus.ERROR.value
                integration.error_message = str(e)
                session.commit()
            
            raise e
        
        return integration_id
    
    def get_integration(self, integration_id: str, user_id: str) -> Dict[str, Any]:
        """Get integration details"""
        
        with self.db_manager.get_session() as session:
            integration = session.query(Integration).filter(Integration.id == integration_id).first()
            
            if not integration:
                raise ValueError("Integration not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (integration.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.INTEGRATION_READ)):
                raise PermissionError("Insufficient permissions to view integration")
            
            return {
                'integration_id': integration.id,
                'name': integration.name,
                'integration_type': integration.integration_type,
                'status': integration.status,
                'configuration': integration.configuration,
                'owner_id': integration.owner_id,
                'created_at': integration.created_at.isoformat(),
                'updated_at': integration.updated_at.isoformat(),
                'last_sync': integration.last_sync.isoformat() if integration.last_sync else None,
                'error_message': integration.error_message
            }
    
    def update_integration(self, integration_id: str, user_id: str, config: IntegrationConfig) -> bool:
        """Update integration configuration"""
        
        with self.db_manager.get_session() as session:
            integration = session.query(Integration).filter(Integration.id == integration_id).first()
            
            if not integration:
                raise ValueError("Integration not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (integration.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.INTEGRATION_UPDATE)):
                raise PermissionError("Insufficient permissions to update integration")
            
            # Update integration
            integration.name = config.name
            integration.integration_type = config.integration_type.value
            integration.configuration = {
                'base_url': config.base_url,
                'auth_type': config.auth_config.auth_type.value,
                'sync_direction': config.sync_direction.value,
                'sync_interval': config.sync_interval,
                'metadata': config.metadata
            }
            integration.credentials = self.security_manager.encrypt_data(json.dumps(config.auth_config.credentials))
            integration.updated_at = datetime.utcnow()
            
            session.commit()
        
        # Update active connector
        config.integration_id = integration_id
        connector = IntegrationConnector(config)
        
        if connector.test_connection():
            with self.integration_lock:
                self.integrations[integration_id] = connector
            
            with self.db_manager.get_session() as session:
                integration = session.query(Integration).filter(Integration.id == integration_id).first()
                integration.status = IntegrationStatus.ACTIVE.value
                integration.error_message = None
                session.commit()
            
            logger.info(f"Integration updated: {integration_id}")
            return True
        
        else:
            with self.db_manager.get_session() as session:
                integration = session.query(Integration).filter(Integration.id == integration_id).first()
                integration.status = IntegrationStatus.ERROR.value
                integration.error_message = "Connection test failed after update"
                session.commit()
            
            raise ValueError("Integration connection test failed after update")
    
    def delete_integration(self, integration_id: str, user_id: str) -> bool:
        """Delete integration"""
        
        with self.db_manager.get_session() as session:
            integration = session.query(Integration).filter(Integration.id == integration_id).first()
            
            if not integration:
                raise ValueError("Integration not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (integration.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.INTEGRATION_DELETE)):
                raise PermissionError("Insufficient permissions to delete integration")
            
            # Remove from active integrations
            with self.integration_lock:
                if integration_id in self.integrations:
                    del self.integrations[integration_id]
            
            # Soft delete
            integration.is_deleted = True
            integration.deleted_at = datetime.utcnow()
            session.commit()
            
            # Track metrics
            self.metrics_collector.increment('integrations.deleted')
            
            logger.info(f"Integration deleted: {integration_id}")
            
            return True
    
    def execute_request(self, integration_id: str, user_id: str, request: IntegrationRequest) -> IntegrationResponse:
        """Execute API request through integration"""
        
        # Check permissions
        with self.db_manager.get_session() as session:
            integration = session.query(Integration).filter(Integration.id == integration_id).first()
            
            if not integration:
                raise ValueError("Integration not found")
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (integration.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.INTEGRATION_EXECUTE)):
                raise PermissionError("Insufficient permissions to execute integration request")
        
        # Get connector
        with self.integration_lock:
            connector = self.integrations.get(integration_id)
        
        if not connector:
            raise ValueError("Integration not active")
        
        # Execute request
        response = connector.make_request(request)
        
        # Track metrics
        self.metrics_collector.increment('integration.requests')
        self.metrics_collector.histogram('integration.request.duration', response.duration)
        
        if response.success:
            self.metrics_collector.increment('integration.requests.success')
        else:
            self.metrics_collector.increment('integration.requests.failed')
        
        # Log request
        with self.db_manager.get_session() as session:
            audit_log = AuditLog(
                user_id=user_id,
                action='integration_request',
                resource_type='integration',
                resource_id=integration_id,
                details={
                    'method': request.method,
                    'endpoint': request.endpoint,
                    'status_code': response.status_code,
                    'duration': response.duration,
                    'success': response.success
                }
            )
            session.add(audit_log)
            session.commit()
        
        return response
    
    def sync_data(self, integration_id: str, direction: Optional[SyncDirection] = None) -> Dict[str, Any]:
        """Synchronize data with external system"""
        
        with self.integration_lock:
            connector = self.integrations.get(integration_id)
        
        if not connector:
            raise ValueError("Integration not active")
        
        sync_direction = direction or connector.config.sync_direction
        
        try:
            if sync_direction in [SyncDirection.INBOUND, SyncDirection.BIDIRECTIONAL]:
                # Pull data from external system
                inbound_result = self._sync_inbound(connector)
            
            if sync_direction in [SyncDirection.OUTBOUND, SyncDirection.BIDIRECTIONAL]:
                # Push data to external system
                outbound_result = self._sync_outbound(connector)
            
            # Update last sync time
            with self.db_manager.get_session() as session:
                integration = session.query(Integration).filter(Integration.id == integration_id).first()
                if integration:
                    integration.last_sync = datetime.utcnow()
                    session.commit()
            
            # Track metrics
            self.metrics_collector.increment('integration.sync.success')
            
            return {
                'success': True,
                'sync_direction': sync_direction.value,
                'timestamp': datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            self.metrics_collector.increment('integration.sync.failed')
            logger.error(f"Data sync failed for integration {integration_id}: {e}")
            raise e
    
    def _sync_inbound(self, connector: IntegrationConnector) -> Dict[str, Any]:
        """Sync data from external system to Snash"""
        
        # This is a simplified implementation
        # In production, implement specific sync logic for each integration type
        
        request = IntegrationRequest(
            method='GET',
            endpoint='data'  # Example endpoint
        )
        
        response = connector.make_request(request)
        
        if response.success and response.data:
            # Transform data using mappings
            if connector.config.data_mappings:
                transformed_data = connector.transform_data(response.data, connector.config.data_mappings)
            else:
                transformed_data = response.data
            
            # Store in database (simplified)
            logger.info(f"Inbound sync completed: {len(transformed_data) if isinstance(transformed_data, list) else 1} records")
            
            return {'records_synced': len(transformed_data) if isinstance(transformed_data, list) else 1}
        
        else:
            raise Exception(f"Inbound sync failed: {response.error_message}")
    
    def _sync_outbound(self, connector: IntegrationConnector) -> Dict[str, Any]:
        """Sync data from Snash to external system"""
        
        # This is a simplified implementation
        # In production, get data from Snash database and push to external system
        
        # Example: Get recent data changes
        sample_data = {
            'id': '123',
            'name': 'Sample Record',
            'updated_at': datetime.utcnow().isoformat()
        }
        
        # Transform data using mappings
        if connector.config.data_mappings:
            transformed_data = connector.transform_data(sample_data, connector.config.data_mappings)
        else:
            transformed_data = sample_data
        
        request = IntegrationRequest(
            method='POST',
            endpoint='data',
            data=transformed_data
        )
        
        response = connector.make_request(request)
        
        if response.success:
            logger.info("Outbound sync completed: 1 record")
            return {'records_synced': 1}
        else:
            raise Exception(f"Outbound sync failed: {response.error_message}")
    
    def handle_webhook(self, integration_id: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        """Handle incoming webhook"""
        
        with self.integration_lock:
            connector = self.integrations.get(integration_id)
        
        if not connector:
            raise ValueError("Integration not found")
        
        webhook_config = connector.config.webhook_config
        if not webhook_config:
            raise ValueError("Webhook not configured for this integration")
        
        # Verify webhook signature if secret is configured
        if webhook_config.secret:
            signature = headers.get('X-Signature') or headers.get('X-Hub-Signature-256')
            if not self._verify_webhook_signature(payload, webhook_config.secret, signature):
                raise ValueError("Invalid webhook signature")
        
        # Process webhook
        try:
            # Call registered handler if available
            handler = self.webhook_handlers.get(integration_id)
            if handler:
                result = handler(payload, headers)
            else:
                # Default processing
                result = self._default_webhook_handler(integration_id, payload, headers)
            
            # Track metrics
            self.metrics_collector.increment('webhooks.processed')
            
            return result
        
        except Exception as e:
            self.metrics_collector.increment('webhooks.failed')
            logger.error(f"Webhook processing failed for integration {integration_id}: {e}")
            raise e
    
    def _verify_webhook_signature(self, payload: Dict[str, Any], secret: str, signature: str) -> bool:
        """Verify webhook signature"""
        
        if not signature:
            return False
        
        # Remove algorithm prefix if present (e.g., 'sha256=')
        if '=' in signature:
            signature = signature.split('=', 1)[1]
        
        # Calculate expected signature
        payload_bytes = json.dumps(payload, sort_keys=True).encode('utf-8')
        expected_signature = hmac.new(
            secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    
    def _default_webhook_handler(self, integration_id: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        """Default webhook handler"""
        
        # Log webhook event
        logger.info(f"Webhook received for integration {integration_id}: {payload}")
        
        # Store webhook event (simplified)
        with self.db_manager.get_session() as session:
            audit_log = AuditLog(
                action='webhook_received',
                resource_type='integration',
                resource_id=integration_id,
                details={
                    'payload': payload,
                    'headers': dict(headers)
                }
            )
            session.add(audit_log)
            session.commit()
        
        return {'status': 'processed', 'timestamp': datetime.utcnow().isoformat()}
    
    def register_webhook_handler(self, integration_id: str, handler: Callable):
        """Register custom webhook handler"""
        self.webhook_handlers[integration_id] = handler
    
    def list_integrations(self, user_id: str, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        """List user integrations"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            # Build query
            query = session.query(Integration).filter(
                Integration.owner_id == user_id,
                Integration.is_deleted != True
            )
            
            # Get total count
            total_count = query.count()
            
            # Apply pagination
            offset = (page - 1) * page_size
            integrations = query.order_by(desc(Integration.updated_at)).offset(offset).limit(page_size).all()
            
            # Format results
            integration_list = []
            for integration in integrations:
                integration_list.append({
                    'integration_id': integration.id,
                    'name': integration.name,
                    'integration_type': integration.integration_type,
                    'status': integration.status,
                    'created_at': integration.created_at.isoformat(),
                    'updated_at': integration.updated_at.isoformat(),
                    'last_sync': integration.last_sync.isoformat() if integration.last_sync else None,
                    'error_message': integration.error_message
                })
            
            return {
                'integrations': integration_list,
                'total_count': total_count,
                'page': page,
                'page_size': page_size,
                'total_pages': (total_count + page_size - 1) // page_size
            }
    
    def _initialize_templates(self) -> Dict[str, Dict[str, Any]]:
        """Initialize integration templates"""
        
        templates = {
            'rest_api': {
                'name': 'REST API Integration',
                'type': IntegrationType.REST_API,
                'auth_types': [AuthType.API_KEY, AuthType.BEARER_TOKEN, AuthType.BASIC_AUTH],
                'description': 'Generic REST API integration'
            },
            'salesforce': {
                'name': 'Salesforce CRM',
                'type': IntegrationType.CRM,
                'auth_types': [AuthType.OAUTH2],
                'base_url': 'https://api.salesforce.com',
                'description': 'Salesforce CRM integration'
            },
            'hubspot': {
                'name': 'HubSpot CRM',
                'type': IntegrationType.CRM,
                'auth_types': [AuthType.API_KEY],
                'base_url': 'https://api.hubapi.com',
                'description': 'HubSpot CRM integration'
            },
            'slack': {
                'name': 'Slack',
                'type': IntegrationType.SOCIAL_MEDIA,
                'auth_types': [AuthType.BEARER_TOKEN],
                'base_url': 'https://slack.com/api',
                'description': 'Slack messaging integration'
            }
        }
        
        return templates
    
    def get_templates(self) -> List[Dict[str, Any]]:
        """Get available integration templates"""
        
        return [
            {
                'template_id': template_id,
                'name': template_data['name'],
                'type': template_data['type'].value,
                'description': template_data['description'],
                'supported_auth_types': [auth.value for auth in template_data.get('auth_types', [])]
            }
            for template_id, template_data in self.templates.items()
        ]
    
    def _start_sync_scheduler(self):
        """Start data synchronization scheduler"""
        if not self.sync_running:
            self.sync_running = True
            self.sync_thread = threading.Thread(
                target=self._sync_scheduler_loop,
                daemon=True
            )
            self.sync_thread.start()
            logger.info("Integration sync scheduler started")
    
    def _sync_scheduler_loop(self):
        """Sync scheduler main loop"""
        while self.sync_running:
            try:
                # Check for integrations that need syncing
                with self.db_manager.get_session() as session:
                    now = datetime.utcnow()
                    
                    # Find integrations with sync intervals
                    integrations = session.query(Integration).filter(
                        Integration.status == IntegrationStatus.ACTIVE.value,
                        Integration.is_deleted != True
                    ).all()
                    
                    for integration in integrations:
                        config = integration.configuration
                        sync_interval = config.get('sync_interval')
                        
                        if sync_interval and integration.last_sync:
                            next_sync = integration.last_sync + timedelta(seconds=sync_interval)
                            
                            if now >= next_sync:
                                # Schedule sync
                                self.sync_executor.submit(
                                    self._scheduled_sync,
                                    integration.id
                                )
                
                # Sleep for 60 seconds before next check
                threading.Event().wait(60)
                
            except Exception as e:
                logger.error(f"Sync scheduler error: {e}")
                threading.Event().wait(60)
    
    def _scheduled_sync(self, integration_id: str):
        """Execute scheduled sync"""
        try:
            self.sync_data(integration_id)
            logger.info(f"Scheduled sync completed for integration {integration_id}")
        except Exception as e:
            logger.error(f"Scheduled sync failed for integration {integration_id}: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get integration service statistics"""
        
        with self.db_manager.get_session() as session:
            total_integrations = session.query(Integration).filter(
                Integration.is_deleted != True
            ).count()
            
            active_integrations = session.query(Integration).filter(
                Integration.status == IntegrationStatus.ACTIVE.value,
                Integration.is_deleted != True
            ).count()
            
            # Count by type
            type_counts = {}
            integrations = session.query(Integration).filter(
                Integration.is_deleted != True
            ).all()
            
            for integration in integrations:
                int_type = integration.integration_type
                type_counts[int_type] = type_counts.get(int_type, 0) + 1
        
        with self.integration_lock:
            active_connectors = len(self.integrations)
        
        return {
            'total_integrations': total_integrations,
            'active_integrations': active_integrations,
            'active_connectors': active_connectors,
            'integration_types': type_counts,
            'available_templates': len(self.templates)
        }
    
    def stop(self):
        """Stop integration service"""
        self.sync_running = False
        
        if self.sync_thread and self.sync_thread.is_alive():
            self.sync_thread.join(timeout=5)
        
        self.sync_executor.shutdown(wait=True)
        logger.info("Integration Service stopped")

# Global integration service instance
_integration_service = None

def get_integration_service(config: Optional[Dict[str, Any]] = None) -> IntegrationService:
    """Get singleton integration service instance"""
    global _integration_service
    
    if _integration_service is None:
        _integration_service = IntegrationService(config)
    
    return _integration_service