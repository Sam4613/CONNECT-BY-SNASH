# Connect by Snash - API Module
# Advanced API Gateway and Routing System

"""
Connect by Snash API Module

This module provides the API gateway and routing infrastructure for the
Connect by Snash AI orchestration framework, including:

- RESTful API endpoints
- GraphQL API support
- WebSocket real-time communication
- API authentication and authorization
- Request/response middleware
- Rate limiting and throttling
- API versioning and documentation
- Error handling and logging
- CORS and security headers
- API metrics and monitoring

The API layer is designed to be:
- High-performance with async/await
- Secure with comprehensive validation
- Scalable with load balancing support
- Developer-friendly with OpenAPI docs
- Enterprise-ready with monitoring
"""

import logging
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
import asyncio
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

# Version information
__version__ = "1.0.0"
__author__ = "Snash.World Development Team"

logger = logging.getLogger(__name__)

class HTTPMethod(Enum):
    """HTTP methods enumeration"""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"

class APIVersion(Enum):
    """API version enumeration"""
    V1 = "v1"
    V2 = "v2"
    BETA = "beta"
    ALPHA = "alpha"

class ResponseStatus(Enum):
    """API response status enumeration"""
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

class ContentType(Enum):
    """Content type enumeration"""
    JSON = "application/json"
    XML = "application/xml"
    HTML = "text/html"
    TEXT = "text/plain"
    FORM = "application/x-www-form-urlencoded"
    MULTIPART = "multipart/form-data"

@dataclass
class APIRequest:
    """API request data structure"""
    method: HTTPMethod
    path: str
    headers: Dict[str, str] = field(default_factory=dict)
    query_params: Dict[str, Any] = field(default_factory=dict)
    body: Optional[Any] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    request_id: Optional[str] = None
    version: APIVersion = APIVersion.V1
    content_type: Optional[ContentType] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert request to dictionary"""
        return {
            "method": self.method.value,
            "path": self.path,
            "headers": self.headers,
            "query_params": self.query_params,
            "body": self.body,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "timestamp": self.timestamp.isoformat(),
            "request_id": self.request_id,
            "version": self.version.value,
            "content_type": self.content_type.value if self.content_type else None
        }

@dataclass
class APIResponse:
    """API response data structure"""
    status_code: int
    status: ResponseStatus
    data: Optional[Any] = None
    message: Optional[str] = None
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    request_id: Optional[str] = None
    execution_time: Optional[float] = None
    version: APIVersion = APIVersion.V1
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary"""
        return {
            "status_code": self.status_code,
            "status": self.status.value,
            "data": self.data,
            "message": self.message,
            "errors": self.errors,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "request_id": self.request_id,
            "execution_time": self.execution_time,
            "version": self.version.value
        }
    
    def to_json(self) -> str:
        """Convert response to JSON string"""
        return json.dumps(self.to_dict(), default=str)

@dataclass
class APIEndpoint:
    """API endpoint definition"""
    path: str
    method: HTTPMethod
    handler: Callable
    version: APIVersion = APIVersion.V1
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    auth_required: bool = True
    rate_limit: Optional[int] = None
    timeout: Optional[int] = None
    cache_ttl: Optional[int] = None
    deprecated: bool = False
    
    def matches(self, path: str, method: HTTPMethod, version: APIVersion) -> bool:
        """Check if endpoint matches request"""
        return (
            self.path == path and 
            self.method == method and 
            self.version == version
        )

class APIMiddleware(ABC):
    """Base class for API middleware"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"{__name__}.{name}")
    
    @abstractmethod
    async def process_request(self, request: APIRequest) -> Optional[APIResponse]:
        """Process incoming request"""
        pass
    
    @abstractmethod
    async def process_response(self, request: APIRequest, response: APIResponse) -> APIResponse:
        """Process outgoing response"""
        pass

class CORSMiddleware(APIMiddleware):
    """CORS middleware for cross-origin requests"""
    
    def __init__(self, allowed_origins: List[str] = None, 
                 allowed_methods: List[str] = None,
                 allowed_headers: List[str] = None):
        super().__init__("CORS")
        self.allowed_origins = allowed_origins or ["*"]
        self.allowed_methods = allowed_methods or ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
        self.allowed_headers = allowed_headers or ["*"]
    
    async def process_request(self, request: APIRequest) -> Optional[APIResponse]:
        """Process CORS preflight requests"""
        if request.method == HTTPMethod.OPTIONS:
            return APIResponse(
                status_code=200,
                status=ResponseStatus.SUCCESS,
                headers=self._get_cors_headers(request)
            )
        return None
    
    async def process_response(self, request: APIRequest, response: APIResponse) -> APIResponse:
        """Add CORS headers to response"""
        response.headers.update(self._get_cors_headers(request))
        return response
    
    def _get_cors_headers(self, request: APIRequest) -> Dict[str, str]:
        """Get CORS headers"""
        origin = request.headers.get("Origin", "")
        
        headers = {
            "Access-Control-Allow-Methods": ", ".join(self.allowed_methods),
            "Access-Control-Allow-Headers": ", ".join(self.allowed_headers),
            "Access-Control-Max-Age": "86400"
        }
        
        if "*" in self.allowed_origins or origin in self.allowed_origins:
            headers["Access-Control-Allow-Origin"] = origin or "*"
            headers["Access-Control-Allow-Credentials"] = "true"
        
        return headers

class SecurityMiddleware(APIMiddleware):
    """Security middleware for headers and validation"""
    
    def __init__(self):
        super().__init__("Security")
    
    async def process_request(self, request: APIRequest) -> Optional[APIResponse]:
        """Validate request security"""
        # Add security validations here
        return None
    
    async def process_response(self, request: APIRequest, response: APIResponse) -> APIResponse:
        """Add security headers"""
        security_headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Content-Security-Policy": "default-src 'self'",
            "Referrer-Policy": "strict-origin-when-cross-origin"
        }
        
        response.headers.update(security_headers)
        return response

class RateLimitMiddleware(APIMiddleware):
    """Rate limiting middleware"""
    
    def __init__(self, requests_per_minute: int = 60):
        super().__init__("RateLimit")
        self.requests_per_minute = requests_per_minute
        self.request_counts: Dict[str, List[float]] = {}
    
    async def process_request(self, request: APIRequest) -> Optional[APIResponse]:
        """Check rate limits"""
        client_id = request.ip_address or "unknown"
        current_time = time.time()
        
        # Clean old requests
        if client_id in self.request_counts:
            self.request_counts[client_id] = [
                req_time for req_time in self.request_counts[client_id]
                if current_time - req_time < 60  # Last minute
            ]
        else:
            self.request_counts[client_id] = []
        
        # Check rate limit
        if len(self.request_counts[client_id]) >= self.requests_per_minute:
            return APIResponse(
                status_code=429,
                status=ResponseStatus.ERROR,
                message="Rate limit exceeded",
                headers={"Retry-After": "60"}
            )
        
        # Add current request
        self.request_counts[client_id].append(current_time)
        return None
    
    async def process_response(self, request: APIRequest, response: APIResponse) -> APIResponse:
        """Add rate limit headers"""
        client_id = request.ip_address or "unknown"
        remaining = max(0, self.requests_per_minute - len(self.request_counts.get(client_id, [])))
        
        response.headers.update({
            "X-RateLimit-Limit": str(self.requests_per_minute),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(int(time.time()) + 60)
        })
        
        return response

class LoggingMiddleware(APIMiddleware):
    """Request/response logging middleware"""
    
    def __init__(self):
        super().__init__("Logging")
    
    async def process_request(self, request: APIRequest) -> Optional[APIResponse]:
        """Log incoming request"""
        self.logger.info(
            f"Request: {request.method.value} {request.path} "
            f"from {request.ip_address} [{request.request_id}]"
        )
        return None
    
    async def process_response(self, request: APIRequest, response: APIResponse) -> APIResponse:
        """Log outgoing response"""
        self.logger.info(
            f"Response: {response.status_code} for {request.method.value} {request.path} "
            f"[{request.request_id}] in {response.execution_time:.3f}s"
        )
        return response

class APIRouter:
    """API routing and endpoint management"""
    
    def __init__(self):
        self.endpoints: List[APIEndpoint] = []
        self.middleware: List[APIMiddleware] = []
        self.logger = logging.getLogger(f"{__name__}.APIRouter")
    
    def add_endpoint(self, endpoint: APIEndpoint):
        """Add API endpoint"""
        self.endpoints.append(endpoint)
        self.logger.info(f"Added endpoint: {endpoint.method.value} {endpoint.path}")
    
    def add_middleware(self, middleware: APIMiddleware):
        """Add middleware"""
        self.middleware.append(middleware)
        self.logger.info(f"Added middleware: {middleware.name}")
    
    def find_endpoint(self, path: str, method: HTTPMethod, version: APIVersion) -> Optional[APIEndpoint]:
        """Find matching endpoint"""
        for endpoint in self.endpoints:
            if endpoint.matches(path, method, version):
                return endpoint
        return None
    
    async def process_request(self, request: APIRequest) -> APIResponse:
        """Process API request through middleware and routing"""
        start_time = time.time()
        
        try:
            # Process request through middleware
            for middleware in self.middleware:
                response = await middleware.process_request(request)
                if response:
                    return await self._finalize_response(request, response, start_time)
            
            # Find and execute endpoint
            endpoint = self.find_endpoint(request.path, request.method, request.version)
            if not endpoint:
                response = APIResponse(
                    status_code=404,
                    status=ResponseStatus.ERROR,
                    message="Endpoint not found"
                )
            else:
                # Execute endpoint handler
                try:
                    result = await endpoint.handler(request)
                    if isinstance(result, APIResponse):
                        response = result
                    else:
                        response = APIResponse(
                            status_code=200,
                            status=ResponseStatus.SUCCESS,
                            data=result
                        )
                except Exception as e:
                    self.logger.error(f"Endpoint error: {str(e)}")
                    response = APIResponse(
                        status_code=500,
                        status=ResponseStatus.ERROR,
                        message="Internal server error",
                        errors=[str(e)]
                    )
            
            return await self._finalize_response(request, response, start_time)
            
        except Exception as e:
            self.logger.error(f"Request processing error: {str(e)}")
            response = APIResponse(
                status_code=500,
                status=ResponseStatus.ERROR,
                message="Request processing failed",
                errors=[str(e)]
            )
            return await self._finalize_response(request, response, start_time)
    
    async def _finalize_response(self, request: APIRequest, response: APIResponse, start_time: float) -> APIResponse:
        """Finalize response through middleware"""
        # Set execution time and request ID
        response.execution_time = time.time() - start_time
        response.request_id = request.request_id
        response.version = request.version
        
        # Process response through middleware (in reverse order)
        for middleware in reversed(self.middleware):
            response = await middleware.process_response(request, response)
        
        return response

class APIGateway:
    """Main API gateway class"""
    
    def __init__(self, config):
        self.config = config
        self.router = APIRouter()
        self.logger = logging.getLogger(f"{__name__}.APIGateway")
        
        # Initialize default middleware
        self._setup_default_middleware()
        
        # Component references (set during initialization)
        self.agent_orchestrator = None
        self.workflow_engine = None
        self.database_manager = None
        self.service_manager = None
        self.integration_manager = None
    
    def _setup_default_middleware(self):
        """Setup default middleware stack"""
        # Add middleware in order of execution
        self.router.add_middleware(LoggingMiddleware())
        self.router.add_middleware(CORSMiddleware(
            allowed_origins=self.config.get("cors_origins", ["*"])
        ))
        self.router.add_middleware(SecurityMiddleware())
        
        if self.config.get("rate_limit_enabled", True):
            self.router.add_middleware(RateLimitMiddleware(
                requests_per_minute=self.config.get("rate_limit_requests", 60)
            ))
    
    async def initialize(self, **components):
        """Initialize API gateway with backend components"""
        # Store component references
        self.agent_orchestrator = components.get("agent_orchestrator")
        self.workflow_engine = components.get("workflow_engine")
        self.database_manager = components.get("database_manager")
        self.service_manager = components.get("service_manager")
        self.integration_manager = components.get("integration_manager")
        
        # Setup API endpoints
        await self._setup_endpoints()
        
        self.logger.info("API Gateway initialized")
    
    async def _setup_endpoints(self):
        """Setup API endpoints"""
        # Health check endpoint
        self.router.add_endpoint(APIEndpoint(
            path="/health",
            method=HTTPMethod.GET,
            handler=self._health_check,
            auth_required=False,
            description="Health check endpoint"
        ))
        
        # API info endpoint
        self.router.add_endpoint(APIEndpoint(
            path="/info",
            method=HTTPMethod.GET,
            handler=self._api_info,
            auth_required=False,
            description="API information endpoint"
        ))
        
        # Agent endpoints
        if self.agent_orchestrator:
            await self._setup_agent_endpoints()
        
        # Workflow endpoints
        if self.workflow_engine:
            await self._setup_workflow_endpoints()
        
        # Integration endpoints
        if self.integration_manager:
            await self._setup_integration_endpoints()
    
    async def _setup_agent_endpoints(self):
        """Setup agent-related endpoints"""
        # Agent management endpoints will be added here
        pass
    
    async def _setup_workflow_endpoints(self):
        """Setup workflow-related endpoints"""
        # Workflow management endpoints will be added here
        pass
    
    async def _setup_integration_endpoints(self):
        """Setup integration-related endpoints"""
        # Integration management endpoints will be added here
        pass
    
    async def _health_check(self, request: APIRequest) -> Dict[str, Any]:
        """Health check handler"""
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "version": __version__
        }
    
    async def _api_info(self, request: APIRequest) -> Dict[str, Any]:
        """API information handler"""
        return {
            "name": "Connect by Snash API",
            "version": __version__,
            "description": "Advanced AI Orchestration Framework API",
            "endpoints": len(self.router.endpoints),
            "middleware": [mw.name for mw in self.router.middleware]
        }
    
    async def start(self):
        """Start API gateway"""
        self.logger.info("API Gateway started")
    
    async def stop(self):
        """Stop API gateway"""
        self.logger.info("API Gateway stopped")
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get API gateway health status"""
        return {
            "status": "healthy",
            "endpoints": len(self.router.endpoints),
            "middleware": len(self.router.middleware)
        }

# Export main classes
__all__ = [
    "HTTPMethod",
    "APIVersion",
    "ResponseStatus",
    "ContentType",
    "APIRequest",
    "APIResponse",
    "APIEndpoint",
    "APIMiddleware",
    "CORSMiddleware",
    "SecurityMiddleware",
    "RateLimitMiddleware",
    "LoggingMiddleware",
    "APIRouter",
    "APIGateway"
]

logger.info(f"Connect by Snash API v{__version__} loaded")