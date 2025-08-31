# Connect by Snash - Integration Management
# External API Integrations and Data Synchronization

"""
Integration Management Module

This module provides comprehensive integration capabilities including:

- External API connections and management
- Data synchronization and transformation
- Third-party service integrations
- Webhook handling and event processing
- Protocol adapters (REST, GraphQL, SOAP, gRPC)
- Authentication and authorization for external services
- Rate limiting and throttling
- Error handling and retry mechanisms
- Data mapping and validation
- Real-time data streaming
"""

# Import all integration modules
from .database_integrations import (
    DatabaseIntegrationFactory,
    DatabaseType,
    get_database_integration_templates
)
from .saas_integrations import (
    SaaSIntegrationFactory,
    SaaSPlatform,
    get_saas_integration_templates,
    get_webhook_handler
)
from .cloud_integrations import (
    CloudIntegrationFactory,
    CloudProvider,
    get_cloud_integration_templates,
    get_cloud_resource_manager
)
from .api_integrations import (
    APIIntegrationFactory,
    APIProtocol,
    DataFormat,
    HTTPMethod,
    get_api_integration_templates,
    create_api_connector,
    validate_webhook_signature
)
from .integration_registry import (
    IntegrationRegistry,
    IntegrationCategory,
    IntegrationStatus,
    IntegrationTemplate,
    IntegrationMetrics,
    IntegrationSearchFilter,
    get_integration_registry,
    search_integrations,
    get_popular_integrations,
    get_integrations_by_category,
    validate_integration_config
)

import logging
import asyncio
import json
import time
import uuid
import hashlib
from typing import Dict, Any, Optional, List, Callable, Union, Type
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import threading
from collections import defaultdict, deque
import aiohttp
import ssl
from urllib.parse import urljoin, urlparse
import base64
import hmac
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

class IntegrationType(Enum):
    """Integration type enumeration"""
    REST_API = "rest_api"
    GRAPHQL = "graphql"
    SOAP = "soap"
    GRPC = "grpc"
    WEBHOOK = "webhook"
    DATABASE = "database"
    MESSAGE_QUEUE = "message_queue"
    FILE_SYSTEM = "file_system"
    CLOUD_STORAGE = "cloud_storage"
    CUSTOM = "custom"

class AuthenticationType(Enum):
    """Authentication type enumeration"""
    NONE = "none"
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    BASIC_AUTH = "basic_auth"
    OAUTH2 = "oauth2"
    JWT = "jwt"
    CUSTOM_HEADER = "custom_header"
    SIGNATURE = "signature"

class IntegrationStatus(Enum):
    """Integration status enumeration"""
    INACTIVE = "inactive"
    ACTIVE = "active"
    ERROR = "error"
    MAINTENANCE = "maintenance"
    RATE_LIMITED = "rate_limited"
    SUSPENDED = "suspended"

class SyncDirection(Enum):
    """Data synchronization direction"""
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    BIDIRECTIONAL = "bidirectional"

class DataFormat(Enum):
    """Data format enumeration"""
    JSON = "json"
    XML = "xml"
    CSV = "csv"
    YAML = "yaml"
    BINARY = "binary"
    TEXT = "text"
    FORM_DATA = "form_data"

@dataclass
class AuthenticationConfig:
    """Authentication configuration"""
    auth_type: AuthenticationType
    credentials: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    token_refresh_url: Optional[str] = None
    token_expiry: Optional[datetime] = None
    
    def is_token_expired(self) -> bool:
        """Check if token is expired"""
        if not self.token_expiry:
            return False
        return datetime.utcnow() >= self.token_expiry

@dataclass
class RateLimitConfig:
    """Rate limiting configuration"""
    requests_per_second: float = 10.0
    requests_per_minute: float = 600.0
    requests_per_hour: float = 36000.0
    burst_limit: int = 50
    backoff_factor: float = 2.0
    max_retry_delay: float = 300.0

@dataclass
class RetryConfig:
    """Retry configuration"""
    max_retries: int = 3
    initial_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True
    retry_on_status: List[int] = field(default_factory=lambda: [429, 500, 502, 503, 504])

@dataclass
class DataMapping:
    """Data field mapping configuration"""
    source_field: str
    target_field: str
    transformation: Optional[str] = None
    default_value: Any = None
    required: bool = False
    validation_rule: Optional[str] = None

@dataclass
class IntegrationConfig:
    """Integration configuration"""
    integration_id: str
    name: str
    integration_type: IntegrationType
    base_url: str
    authentication: AuthenticationConfig
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    retry_config: RetryConfig = field(default_factory=RetryConfig)
    timeout: float = 30.0
    ssl_verify: bool = True
    headers: Dict[str, str] = field(default_factory=dict)
    data_format: DataFormat = DataFormat.JSON
    data_mappings: List[DataMapping] = field(default_factory=list)
    webhook_secret: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class IntegrationRequest:
    """Integration request data"""
    request_id: str
    integration_id: str
    method: str
    endpoint: str
    data: Any = None
    headers: Dict[str, str] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[float] = None
    created_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class IntegrationResponse:
    """Integration response data"""
    request_id: str
    status_code: int
    data: Any = None
    headers: Dict[str, str] = field(default_factory=dict)
    error_message: Optional[str] = None
    response_time: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    @property
    def is_success(self) -> bool:
        """Check if response is successful"""
        return 200 <= self.status_code < 300

@dataclass
class WebhookEvent:
    """Webhook event data"""
    event_id: str
    integration_id: str
    event_type: str
    payload: Dict[str, Any]
    headers: Dict[str, str] = field(default_factory=dict)
    signature: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    processed: bool = False
    processing_error: Optional[str] = None

@dataclass
class SyncJob:
    """Data synchronization job"""
    job_id: str
    integration_id: str
    sync_direction: SyncDirection
    source_endpoint: str
    target_endpoint: str
    data_mappings: List[DataMapping]
    schedule: Optional[str] = None  # Cron expression
    last_sync: Optional[datetime] = None
    next_sync: Optional[datetime] = None
    status: str = "pending"
    records_processed: int = 0
    records_failed: int = 0
    error_message: Optional[str] = None

class RateLimiter:
    """Rate limiting implementation"""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self.request_times: deque = deque()
        self.logger = logging.getLogger(f"{__name__}.RateLimiter")
        self._lock = threading.RLock()
    
    async def acquire(self) -> bool:
        """Acquire rate limit permission"""
        with self._lock:
            now = time.time()
            
            # Clean old requests
            while self.request_times and now - self.request_times[0] > 1.0:
                self.request_times.popleft()
            
            # Check rate limits
            if len(self.request_times) >= self.config.requests_per_second:
                return False
            
            # Add current request
            self.request_times.append(now)
            return True
    
    async def wait_if_needed(self) -> float:
        """Wait if rate limit is exceeded"""
        if await self.acquire():
            return 0.0
        
        # Calculate wait time
        with self._lock:
            if not self.request_times:
                return 0.0
            
            oldest_request = self.request_times[0]
            wait_time = 1.0 - (time.time() - oldest_request)
            
            if wait_time > 0:
                await asyncio.sleep(wait_time)
                return wait_time
            
            return 0.0

class AuthenticationManager:
    """Authentication management for integrations"""
    
    def __init__(self):
        self.tokens: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(f"{__name__}.AuthenticationManager")
        self._lock = threading.RLock()
    
    async def get_auth_headers(self, config: AuthenticationConfig) -> Dict[str, str]:
        """Get authentication headers"""
        headers = config.headers.copy()
        
        if config.auth_type == AuthenticationType.NONE:
            return headers
        
        elif config.auth_type == AuthenticationType.API_KEY:
            api_key = config.credentials.get("api_key")
            key_header = config.credentials.get("header_name", "X-API-Key")
            if api_key:
                headers[key_header] = api_key
        
        elif config.auth_type == AuthenticationType.BEARER_TOKEN:
            token = await self._get_bearer_token(config)
            if token:
                headers["Authorization"] = f"Bearer {token}"
        
        elif config.auth_type == AuthenticationType.BASIC_AUTH:
            username = config.credentials.get("username")
            password = config.credentials.get("password")
            if username and password:
                credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                headers["Authorization"] = f"Basic {credentials}"
        
        elif config.auth_type == AuthenticationType.JWT:
            jwt_token = await self._get_jwt_token(config)
            if jwt_token:
                headers["Authorization"] = f"Bearer {jwt_token}"
        
        elif config.auth_type == AuthenticationType.CUSTOM_HEADER:
            custom_headers = config.credentials.get("headers", {})
            headers.update(custom_headers)
        
        return headers
    
    async def _get_bearer_token(self, config: AuthenticationConfig) -> Optional[str]:
        """Get bearer token with refresh if needed"""
        integration_id = id(config)  # Use config object id as key
        
        with self._lock:
            token_info = self.tokens.get(str(integration_id))
            
            # Check if token exists and is not expired
            if token_info and not config.is_token_expired():
                return token_info.get("access_token")
        
        # Refresh token if needed
        if config.token_refresh_url:
            return await self._refresh_token(config, str(integration_id))
        
        # Return static token
        return config.credentials.get("token")
    
    async def _get_jwt_token(self, config: AuthenticationConfig) -> Optional[str]:
        """Get JWT token"""
        # For now, return static JWT token
        # In production, implement JWT generation/refresh logic
        return config.credentials.get("jwt_token")
    
    async def _refresh_token(self, config: AuthenticationConfig, key: str) -> Optional[str]:
        """Refresh authentication token"""
        try:
            refresh_data = {
                "grant_type": "refresh_token",
                "refresh_token": config.credentials.get("refresh_token")
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    config.token_refresh_url,
                    json=refresh_data,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        token_data = await response.json()
                        
                        with self._lock:
                            self.tokens[key] = token_data
                        
                        # Update token expiry
                        expires_in = token_data.get("expires_in", 3600)
                        config.token_expiry = datetime.utcnow() + timedelta(seconds=expires_in)
                        
                        return token_data.get("access_token")
        
        except Exception as e:
            self.logger.error(f"Token refresh failed: {str(e)}")
        
        return None

class DataTransformer:
    """Data transformation and mapping"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.DataTransformer")
    
    def transform_data(self, data: Any, mappings: List[DataMapping], 
                      source_format: DataFormat = DataFormat.JSON,
                      target_format: DataFormat = DataFormat.JSON) -> Any:
        """Transform data using field mappings"""
        try:
            # Parse source data
            parsed_data = self._parse_data(data, source_format)
            
            # Apply field mappings
            transformed_data = self._apply_mappings(parsed_data, mappings)
            
            # Format target data
            return self._format_data(transformed_data, target_format)
            
        except Exception as e:
            self.logger.error(f"Data transformation failed: {str(e)}")
            raise e
    
    def _parse_data(self, data: Any, format_type: DataFormat) -> Dict[str, Any]:
        """Parse data from specific format"""
        if format_type == DataFormat.JSON:
            if isinstance(data, str):
                return json.loads(data)
            return data
        
        elif format_type == DataFormat.XML:
            # XML parsing would require additional library like lxml
            # For now, return as-is
            return {"xml_data": data}
        
        elif format_type == DataFormat.CSV:
            # CSV parsing would require additional processing
            # For now, return as-is
            return {"csv_data": data}
        
        else:
            return {"raw_data": data}
    
    def _apply_mappings(self, data: Dict[str, Any], mappings: List[DataMapping]) -> Dict[str, Any]:
        """Apply field mappings to data"""
        result = {}
        
        for mapping in mappings:
            try:
                # Get source value
                source_value = self._get_nested_value(data, mapping.source_field)
                
                # Apply transformation if specified
                if mapping.transformation:
                    source_value = self._apply_transformation(source_value, mapping.transformation)
                
                # Use default value if source is None and default is specified
                if source_value is None and mapping.default_value is not None:
                    source_value = mapping.default_value
                
                # Validate if required
                if mapping.required and source_value is None:
                    raise ValueError(f"Required field {mapping.source_field} is missing")
                
                # Apply validation rule if specified
                if mapping.validation_rule and source_value is not None:
                    if not self._validate_value(source_value, mapping.validation_rule):
                        raise ValueError(f"Validation failed for field {mapping.source_field}")
                
                # Set target value
                if source_value is not None:
                    self._set_nested_value(result, mapping.target_field, source_value)
                    
            except Exception as e:
                self.logger.warning(f"Mapping failed for {mapping.source_field}: {str(e)}")
                continue
        
        return result
    
    def _get_nested_value(self, data: Dict[str, Any], field_path: str) -> Any:
        """Get nested field value using dot notation"""
        keys = field_path.split('.')
        value = data
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value
    
    def _set_nested_value(self, data: Dict[str, Any], field_path: str, value: Any):
        """Set nested field value using dot notation"""
        keys = field_path.split('.')
        current = data
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        current[keys[-1]] = value
    
    def _apply_transformation(self, value: Any, transformation: str) -> Any:
        """Apply transformation function to value"""
        try:
            # Simple transformation functions
            if transformation == "upper":
                return str(value).upper() if value is not None else None
            elif transformation == "lower":
                return str(value).lower() if value is not None else None
            elif transformation == "strip":
                return str(value).strip() if value is not None else None
            elif transformation == "int":
                return int(value) if value is not None else None
            elif transformation == "float":
                return float(value) if value is not None else None
            elif transformation == "bool":
                return bool(value) if value is not None else None
            elif transformation == "timestamp":
                if isinstance(value, str):
                    return datetime.fromisoformat(value.replace('Z', '+00:00'))
                return value
            else:
                return value
        except Exception:
            return value
    
    def _validate_value(self, value: Any, validation_rule: str) -> bool:
        """Validate value against rule"""
        try:
            # Simple validation rules
            if validation_rule == "not_empty":
                return value is not None and str(value).strip() != ""
            elif validation_rule == "email":
                return "@" in str(value) and "." in str(value)
            elif validation_rule == "numeric":
                try:
                    float(value)
                    return True
                except (ValueError, TypeError):
                    return False
            else:
                return True
        except Exception:
            return False
    
    def _format_data(self, data: Any, format_type: DataFormat) -> Any:
        """Format data to specific format"""
        if format_type == DataFormat.JSON:
            return data
        elif format_type == DataFormat.XML:
            # XML formatting would require additional library
            return json.dumps(data)
        elif format_type == DataFormat.CSV:
            # CSV formatting would require additional processing
            return json.dumps(data)
        else:
            return data

class WebhookHandler:
    """Webhook event handling"""
    
    def __init__(self):
        self.handlers: Dict[str, List[Callable]] = defaultdict(list)
        self.events: deque = deque(maxlen=1000)
        self.logger = logging.getLogger(f"{__name__}.WebhookHandler")
        self._lock = threading.RLock()
    
    def register_handler(self, event_type: str, handler: Callable):
        """Register webhook event handler"""
        with self._lock:
            self.handlers[event_type].append(handler)
            self.logger.info(f"Registered handler for event type: {event_type}")
    
    def unregister_handler(self, event_type: str, handler: Callable):
        """Unregister webhook event handler"""
        with self._lock:
            if event_type in self.handlers:
                try:
                    self.handlers[event_type].remove(handler)
                    self.logger.info(f"Unregistered handler for event type: {event_type}")
                except ValueError:
                    pass
    
    async def process_webhook(self, integration_id: str, event_type: str, 
                             payload: Dict[str, Any], headers: Dict[str, str] = None,
                             signature: str = None) -> WebhookEvent:
        """Process incoming webhook event"""
        event = WebhookEvent(
            event_id=str(uuid.uuid4()),
            integration_id=integration_id,
            event_type=event_type,
            payload=payload,
            headers=headers or {},
            signature=signature
        )
        
        try:
            # Verify signature if provided
            if signature:
                # Signature verification would be implemented here
                pass
            
            # Store event
            with self._lock:
                self.events.append(event)
            
            # Process event handlers
            handlers = self.handlers.get(event_type, [])
            for handler in handlers:
                try:
                    await self._execute_handler(handler, event)
                except Exception as e:
                    self.logger.error(f"Handler execution failed: {str(e)}")
                    event.processing_error = str(e)
            
            event.processed = True
            
        except Exception as e:
            event.processing_error = str(e)
            self.logger.error(f"Webhook processing failed: {str(e)}")
        
        return event
    
    async def _execute_handler(self, handler: Callable, event: WebhookEvent):
        """Execute webhook handler"""
        if asyncio.iscoroutinefunction(handler):
            await handler(event)
        else:
            handler(event)
    
    def get_recent_events(self, limit: int = 100) -> List[WebhookEvent]:
        """Get recent webhook events"""
        with self._lock:
            return list(self.events)[-limit:]
    
    def verify_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify webhook signature"""
        try:
            expected_signature = hmac.new(
                secret.encode(),
                payload,
                hashlib.sha256
            ).hexdigest()
            
            # Remove 'sha256=' prefix if present
            if signature.startswith('sha256='):
                signature = signature[7:]
            
            return hmac.compare_digest(expected_signature, signature)
            
        except Exception as e:
            self.logger.error(f"Signature verification failed: {str(e)}")
            return False

class IntegrationClient:
    """HTTP client for external integrations"""
    
    def __init__(self, config: IntegrationConfig):
        self.config = config
        self.auth_manager = AuthenticationManager()
        self.rate_limiter = RateLimiter(config.rate_limit)
        self.logger = logging.getLogger(f"{__name__}.IntegrationClient")
        self._session: Optional[aiohttp.ClientSession] = None
        self.request_history: deque = deque(maxlen=1000)
    
    async def initialize(self):
        """Initialize HTTP client"""
        connector = aiohttp.TCPConnector(
            ssl=ssl.create_default_context() if self.config.ssl_verify else False
        )
        
        timeout = aiohttp.ClientTimeout(total=self.config.timeout)
        
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers=self.config.headers
        )
    
    async def shutdown(self):
        """Shutdown HTTP client"""
        if self._session:
            await self._session.close()
    
    async def make_request(self, request: IntegrationRequest) -> IntegrationResponse:
        """Make HTTP request with retry and rate limiting"""
        if not self._session:
            await self.initialize()
        
        # Apply rate limiting
        await self.rate_limiter.wait_if_needed()
        
        # Prepare request
        url = urljoin(self.config.base_url, request.endpoint)
        headers = await self.auth_manager.get_auth_headers(self.config.authentication)
        headers.update(request.headers)
        
        # Execute request with retry
        for attempt in range(self.config.retry_config.max_retries + 1):
            try:
                response = await self._execute_request(
                    request.method, url, request.data, headers, request.params, request.timeout
                )
                
                # Store in history
                self.request_history.append((request, response))
                
                return response
                
            except Exception as e:
                if attempt == self.config.retry_config.max_retries:
                    # Final attempt failed
                    error_response = IntegrationResponse(
                        request_id=request.request_id,
                        status_code=0,
                        error_message=str(e)
                    )
                    self.request_history.append((request, error_response))
                    return error_response
                
                # Calculate retry delay
                delay = self._calculate_retry_delay(attempt)
                self.logger.warning(f"Request failed (attempt {attempt + 1}), retrying in {delay}s: {str(e)}")
                await asyncio.sleep(delay)
        
        # Should not reach here
        return IntegrationResponse(
            request_id=request.request_id,
            status_code=0,
            error_message="Max retries exceeded"
        )
    
    async def _execute_request(self, method: str, url: str, data: Any = None,
                              headers: Dict[str, str] = None, params: Dict[str, Any] = None,
                              timeout: Optional[float] = None) -> IntegrationResponse:
        """Execute single HTTP request"""
        start_time = time.time()
        
        # Prepare request data
        request_kwargs = {
            "headers": headers,
            "params": params
        }
        
        if timeout:
            request_kwargs["timeout"] = aiohttp.ClientTimeout(total=timeout)
        
        # Add data based on content type
        if data is not None:
            content_type = headers.get("Content-Type", "application/json")
            
            if "application/json" in content_type:
                request_kwargs["json"] = data
            elif "application/x-www-form-urlencoded" in content_type:
                request_kwargs["data"] = data
            else:
                request_kwargs["data"] = data
        
        # Execute request
        async with self._session.request(method.upper(), url, **request_kwargs) as response:
            response_time = time.time() - start_time
            
            # Read response data
            try:
                if response.content_type == "application/json":
                    response_data = await response.json()
                else:
                    response_data = await response.text()
            except Exception:
                response_data = None
            
            return IntegrationResponse(
                request_id=str(uuid.uuid4()),
                status_code=response.status,
                data=response_data,
                headers=dict(response.headers),
                response_time=response_time
            )
    
    def _calculate_retry_delay(self, attempt: int) -> float:
        """Calculate retry delay with exponential backoff"""
        delay = self.config.retry_config.initial_delay * (
            self.config.retry_config.exponential_base ** attempt
        )
        
        # Apply jitter
        if self.config.retry_config.jitter:
            delay *= (0.5 + 0.5 * random.random())
        
        # Cap at max delay
        return min(delay, self.config.retry_config.max_delay)
    
    def get_request_history(self, limit: int = 100) -> List[tuple]:
        """Get recent request history"""
        return list(self.request_history)[-limit:]

class IntegrationManager:
    """Main integration management system"""
    
    def __init__(self):
        self.integrations: Dict[str, IntegrationConfig] = {}
        self.clients: Dict[str, IntegrationClient] = {}
        self.webhook_handler = WebhookHandler()
        self.data_transformer = DataTransformer()
        self.sync_jobs: Dict[str, SyncJob] = {}
        self.logger = logging.getLogger(f"{__name__}.IntegrationManager")
        self._initialized = False
        self._sync_task: Optional[asyncio.Task] = None
    
    async def initialize(self):
        """Initialize integration manager"""
        if self._initialized:
            return
        
        self.logger.info("Initializing integration manager")
        
        # Initialize existing clients
        for integration_id, config in self.integrations.items():
            client = IntegrationClient(config)
            await client.initialize()
            self.clients[integration_id] = client
        
        # Start sync job scheduler
        self._sync_task = asyncio.create_task(self._sync_scheduler())
        
        self._initialized = True
        self.logger.info("Integration manager initialized")
    
    async def shutdown(self):
        """Shutdown integration manager"""
        if not self._initialized:
            return
        
        self.logger.info("Shutting down integration manager")
        
        # Stop sync scheduler
        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
        
        # Shutdown clients
        for client in self.clients.values():
            await client.shutdown()
        
        self._initialized = False
        self.logger.info("Integration manager shutdown complete")
    
    def add_integration(self, config: IntegrationConfig) -> bool:
        """Add new integration"""
        try:
            self.integrations[config.integration_id] = config
            self.logger.info(f"Added integration: {config.name} ({config.integration_id})")
            return True
        except Exception as e:
            self.logger.error(f"Failed to add integration: {str(e)}")
            return False
    
    def remove_integration(self, integration_id: str) -> bool:
        """Remove integration"""
        try:
            if integration_id in self.integrations:
                del self.integrations[integration_id]
            
            if integration_id in self.clients:
                # Client shutdown should be handled separately
                del self.clients[integration_id]
            
            self.logger.info(f"Removed integration: {integration_id}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to remove integration: {str(e)}")
            return False
    
    async def make_request(self, integration_id: str, method: str, endpoint: str,
                          data: Any = None, headers: Dict[str, str] = None,
                          params: Dict[str, Any] = None, timeout: Optional[float] = None) -> IntegrationResponse:
        """Make request to external integration"""
        if not self._initialized:
            await self.initialize()
        
        # Get or create client
        client = await self._get_client(integration_id)
        if not client:
            return IntegrationResponse(
                request_id=str(uuid.uuid4()),
                status_code=0,
                error_message=f"Integration not found: {integration_id}"
            )
        
        # Create request
        request = IntegrationRequest(
            request_id=str(uuid.uuid4()),
            integration_id=integration_id,
            method=method,
            endpoint=endpoint,
            data=data,
            headers=headers or {},
            params=params or {},
            timeout=timeout
        )
        
        return await client.make_request(request)
    
    async def _get_client(self, integration_id: str) -> Optional[IntegrationClient]:
        """Get or create integration client"""
        if integration_id in self.clients:
            return self.clients[integration_id]
        
        config = self.integrations.get(integration_id)
        if not config:
            return None
        
        client = IntegrationClient(config)
        await client.initialize()
        self.clients[integration_id] = client
        
        return client
    
    async def process_webhook(self, integration_id: str, event_type: str,
                             payload: Dict[str, Any], headers: Dict[str, str] = None,
                             signature: str = None) -> WebhookEvent:
        """Process incoming webhook"""
        return await self.webhook_handler.process_webhook(
            integration_id, event_type, payload, headers, signature
        )
    
    def register_webhook_handler(self, event_type: str, handler: Callable):
        """Register webhook event handler"""
        self.webhook_handler.register_handler(event_type, handler)
    
    def add_sync_job(self, job: SyncJob):
        """Add data synchronization job"""
        self.sync_jobs[job.job_id] = job
        self.logger.info(f"Added sync job: {job.job_id}")
    
    async def _sync_scheduler(self):
        """Background sync job scheduler"""
        while True:
            try:
                await self._process_sync_jobs()
                await asyncio.sleep(60)  # Check every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Sync scheduler error: {str(e)}")
                await asyncio.sleep(30)
    
    async def _process_sync_jobs(self):
        """Process pending sync jobs"""
        now = datetime.utcnow()
        
        for job in self.sync_jobs.values():
            if job.next_sync and now >= job.next_sync:
                try:
                    await self._execute_sync_job(job)
                except Exception as e:
                    job.error_message = str(e)
                    self.logger.error(f"Sync job failed: {job.job_id} - {str(e)}")
    
    async def _execute_sync_job(self, job: SyncJob):
        """Execute data synchronization job"""
        self.logger.info(f"Executing sync job: {job.job_id}")
        
        # This is a simplified implementation
        # In production, implement actual data synchronization logic
        
        job.last_sync = datetime.utcnow()
        job.status = "completed"
        
        # Schedule next sync (simplified - would use proper cron parsing)
        if job.schedule:
            job.next_sync = datetime.utcnow() + timedelta(hours=1)
    
    def get_integration_status(self, integration_id: str) -> Dict[str, Any]:
        """Get integration status and metrics"""
        config = self.integrations.get(integration_id)
        client = self.clients.get(integration_id)
        
        if not config:
            return {"error": "Integration not found"}
        
        status = {
            "integration_id": integration_id,
            "name": config.name,
            "type": config.integration_type.value,
            "status": IntegrationStatus.ACTIVE.value if client else IntegrationStatus.INACTIVE.value,
            "base_url": config.base_url,
            "created_at": config.created_at.isoformat(),
            "updated_at": config.updated_at.isoformat()
        }
        
        if client:
            history = client.get_request_history(10)
            status["recent_requests"] = len(history)
            
            if history:
                successful_requests = sum(1 for _, resp in history if resp.is_success)
                status["success_rate"] = (successful_requests / len(history)) * 100
                
                avg_response_time = sum(resp.response_time for _, resp in history) / len(history)
                status["avg_response_time"] = avg_response_time
        
        return status
    
    def get_all_integrations(self) -> List[Dict[str, Any]]:
        """Get all integration statuses"""
        return [self.get_integration_status(integration_id) 
                for integration_id in self.integrations.keys()]
    
    def get_webhook_events(self, limit: int = 100) -> List[WebhookEvent]:
        """Get recent webhook events"""
        return self.webhook_handler.get_recent_events(limit)
    
    def get_sync_jobs(self) -> List[SyncJob]:
        """Get all sync jobs"""
        return list(self.sync_jobs.values())
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get integration manager health status"""
        return {
            "initialized": self._initialized,
            "total_integrations": len(self.integrations),
            "active_clients": len(self.clients),
            "sync_jobs": len(self.sync_jobs),
            "webhook_handlers": len(self.webhook_handler.handlers),
            "recent_webhook_events": len(self.webhook_handler.get_recent_events(100))
        }

# Initialize integration registry
_registry = None

def get_registry() -> 'IntegrationRegistry':
    """Get the global integration registry"""
    global _registry
    if _registry is None:
        _registry = get_integration_registry()
    return _registry

# Integration registry will be populated by integration services
INTEGRATION_REGISTRY = {}

# Populate registry with all available templates
def _populate_registry():
    """Populate the integration registry with all templates"""
    global INTEGRATION_REGISTRY
    
    try:
        # Database integrations
        db_templates = get_database_integration_templates()
        INTEGRATION_REGISTRY.update(db_templates)
        
        # SaaS integrations
        saas_templates = get_saas_integration_templates()
        INTEGRATION_REGISTRY.update(saas_templates)
        
        # Cloud integrations
        cloud_templates = get_cloud_integration_templates()
        INTEGRATION_REGISTRY.update(cloud_templates)
        
        # API integrations
        api_templates = get_api_integration_templates()
        INTEGRATION_REGISTRY.update(api_templates)
    except ImportError:
        # Modules not available, skip population
        pass

# Initialize registry
_populate_registry()

# Export main classes
__all__ = [
    # Core types
    "IntegrationType",
    "AuthenticationType",
    "IntegrationStatus",
    "SyncDirection",
    "DataFormat",
    "AuthenticationConfig",
    "RateLimitConfig",
    "RetryConfig",
    "DataMapping",
    "IntegrationConfig",
    "IntegrationRequest",
    "IntegrationResponse",
    "WebhookEvent",
    "SyncJob",
    "RateLimiter",
    "AuthenticationManager",
    "DataTransformer",
    "WebhookHandler",
    "IntegrationClient",
    "IntegrationManager",
    
    # Registry types
    "IntegrationCategory",
    "IntegrationTemplate",
    "IntegrationMetrics",
    "IntegrationSearchFilter",
    
    # Registry
    "IntegrationRegistry",
    "INTEGRATION_REGISTRY",
    "get_registry",
    "get_integration_registry",
    
    # Database integrations
    "DatabaseIntegrationFactory",
    "DatabaseType",
    "get_database_integration_templates",
    
    # SaaS integrations
    "SaaSIntegrationFactory",
    "SaaSPlatform",
    "get_saas_integration_templates",
    "get_webhook_handler",
    
    # Cloud integrations
    "CloudIntegrationFactory",
    "CloudProvider",
    "get_cloud_integration_templates",
    "get_cloud_resource_manager",
    
    # API integrations
    "APIIntegrationFactory",
    "APIProtocol",
    "HTTPMethod",
    "get_api_integration_templates",
    "create_api_connector",
    "validate_webhook_signature",
    
    # Utility functions
    "search_integrations",
    "get_popular_integrations",
    "get_integrations_by_category",
    "validate_integration_config"
]

logger.info("Integration Management module loaded")

# Example usage and testing
if __name__ == "__main__":
    async def test_integration_manager():
        """Test integration manager functionality"""
        print("Testing Integration Manager...")
        
        # Create integration manager
        integration_manager = IntegrationManager()
        
        try:
            # Initialize integration manager
            await integration_manager.initialize()
            
            # Create test integration config
            auth_config = AuthenticationConfig(
                auth_type=AuthenticationType.API_KEY,
                credentials={"api_key": "test-key"},
                headers={"X-API-Key": "test-key"}
            )
            
            integration_config = IntegrationConfig(
                integration_id="test-api",
                name="Test API Integration",
                integration_type=IntegrationType.REST_API,
                base_url="https://jsonplaceholder.typicode.com",
                authentication=auth_config,
                data_format=DataFormat.JSON
            )
            
            # Add integration
            success = integration_manager.add_integration(integration_config)
            print(f"Integration added: {success}")
            
            # Test API request
            response = await integration_manager.make_request(
                "test-api",
                "GET",
                "/posts/1"
            )
            
            print(f"API Response: {response.status_code}")
            if response.is_success:
                print(f"Response data: {response.data}")
            else:
                print(f"Error: {response.error_message}")
            
            # Test data transformation
            mappings = [
                DataMapping(source_field="title", target_field="post_title"),
                DataMapping(source_field="body", target_field="post_content"),
                DataMapping(source_field="userId", target_field="author_id", transformation="int")
            ]
            
            if response.is_success and response.data:
                transformed_data = integration_manager.data_transformer.transform_data(
                    response.data, mappings
                )
                print(f"Transformed data: {transformed_data}")
            
            # Test webhook handler
            def webhook_handler(event: WebhookEvent):
                print(f"Webhook received: {event.event_type}")
            
            integration_manager.register_webhook_handler("test.event", webhook_handler)
            
            webhook_event = await integration_manager.process_webhook(
                "test-api",
                "test.event",
                {"message": "Hello from webhook"}
            )
            
            print(f"Webhook processed: {webhook_event.processed}")
            
            # Get integration status
            status = integration_manager.get_integration_status("test-api")
            print(f"Integration status: {status}")
            
            # Get health status
            health = integration_manager.get_health_status()
            print(f"Integration manager health: {health}")
            
        finally:
            await integration_manager.shutdown()
        
        print("Integration Manager test completed!")
    
    # Run test
    import random
    asyncio.run(test_integration_manager())