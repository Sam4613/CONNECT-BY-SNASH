"""API Integration Templates for Connect by Snash

Pre-configured integration templates for REST APIs, GraphQL endpoints,
webhooks, and other API-based integrations.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
import aiohttp
import requests
from urllib.parse import urljoin, urlparse
import hmac
import hashlib
import base64
from xml.etree import ElementTree as ET

from ..services.integration_service import (
    IntegrationType, AuthType, IntegrationConfig, AuthConfig,
    IntegrationRequest, IntegrationResponse, RateLimitConfig,
    RetryConfig, WebhookConfig, DataMapping
)
from ..utils.security import SecurityManager
from ..utils.validation import ValidationUtils
from ..utils.cache import CacheManager

logger = logging.getLogger(__name__)

class APIProtocol(Enum):
    """Supported API protocols"""
    REST = "rest"
    GRAPHQL = "graphql"
    SOAP = "soap"
    GRPC = "grpc"
    WEBHOOK = "webhook"
    WEBSOCKET = "websocket"
    SSE = "server_sent_events"

class DataFormat(Enum):
    """Supported data formats"""
    JSON = "json"
    XML = "xml"
    YAML = "yaml"
    CSV = "csv"
    FORM_DATA = "form_data"
    BINARY = "binary"
    TEXT = "text"

class HTTPMethod(Enum):
    """HTTP methods"""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"

@dataclass
class APIEndpoint:
    """API endpoint configuration"""
    path: str
    method: HTTPMethod
    description: str
    parameters: Dict[str, Any] = None
    headers: Dict[str, str] = None
    body_schema: Dict[str, Any] = None
    response_schema: Dict[str, Any] = None
    rate_limit: Optional[RateLimitConfig] = None
    auth_required: bool = True
    cache_ttl: Optional[int] = None

@dataclass
class APIConnectionConfig:
    """API connection configuration"""
    base_url: str
    protocol: APIProtocol
    data_format: DataFormat
    timeout: int = 30
    verify_ssl: bool = True
    user_agent: Optional[str] = None
    default_headers: Dict[str, str] = None
    proxy: Optional[str] = None
    max_retries: int = 3
    backoff_factor: float = 0.3

class APIIntegrationTemplate:
    """Base class for API integration templates"""
    
    def __init__(self, template_id: str, name: str, description: str):
        self.template_id = template_id
        self.name = name
        self.description = description
        self.security_manager = SecurityManager()
        self.validator = ValidationUtils()
        self.cache_manager = CacheManager()
    
    def get_template_config(self) -> Dict[str, Any]:
        """Get template configuration"""
        return {
            'template_id': self.template_id,
            'name': self.name,
            'description': self.description,
            'integration_type': self.get_integration_type(),
            'auth_types': self.get_supported_auth_types(),
            'configuration_schema': self.get_configuration_schema(),
            'endpoints': self.get_endpoints(),
            'capabilities': self.get_capabilities(),
            'examples': self.get_examples()
        }
    
    def get_integration_type(self) -> IntegrationType:
        """Get integration type"""
        return IntegrationType.REST_API
    
    def get_supported_auth_types(self) -> List[AuthType]:
        """Get supported authentication types"""
        return [AuthType.API_KEY, AuthType.BEARER_TOKEN, AuthType.BASIC_AUTH]
    
    def get_configuration_schema(self) -> Dict[str, Any]:
        """Get configuration JSON schema"""
        return {
            "type": "object",
            "properties": {
                "base_url": {
                    "type": "string",
                    "format": "uri",
                    "description": "Base URL for the API"
                },
                "timeout": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 300,
                    "default": 30,
                    "description": "Request timeout in seconds"
                },
                "verify_ssl": {
                    "type": "boolean",
                    "default": True,
                    "description": "Verify SSL certificates"
                },
                "rate_limit": {
                    "type": "object",
                    "properties": {
                        "requests_per_minute": {"type": "integer", "minimum": 1},
                        "requests_per_hour": {"type": "integer", "minimum": 1},
                        "requests_per_day": {"type": "integer", "minimum": 1}
                    }
                }
            },
            "required": ["base_url"]
        }
    
    def get_endpoints(self) -> List[Dict[str, Any]]:
        """Get available endpoints"""
        return []
    
    def get_capabilities(self) -> List[str]:
        """Get integration capabilities"""
        return ['read', 'write', 'webhook']
    
    def get_examples(self) -> List[Dict[str, Any]]:
        """Get configuration examples"""
        return []
    
    def create_connection(self, config: APIConnectionConfig, auth_config: AuthConfig) -> 'APIConnector':
        """Create API connection"""
        return APIConnector(config, auth_config, self)
    
    def validate_webhook_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Validate webhook signature (override in subclasses)"""
        return True

class RESTAPIIntegration(APIIntegrationTemplate):
    """Generic REST API integration template"""
    
    def __init__(self):
        super().__init__(
            template_id="api_rest_generic",
            name="Generic REST API",
            description="Generic REST API integration with customizable endpoints"
        )
    
    def get_configuration_schema(self) -> Dict[str, Any]:
        schema = super().get_configuration_schema()
        schema['properties'].update({
            "endpoints": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "path": {"type": "string"},
                        "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
                        "description": {"type": "string"}
                    },
                    "required": ["name", "path", "method"]
                }
            },
            "default_headers": {
                "type": "object",
                "additionalProperties": {"type": "string"}
            }
        })
        return schema
    
    def get_examples(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "JSON API Example",
                "config": {
                    "base_url": "https://api.example.com/v1",
                    "timeout": 30,
                    "verify_ssl": True,
                    "default_headers": {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    "endpoints": [
                        {
                            "name": "list_items",
                            "path": "/items",
                            "method": "GET",
                            "description": "List all items"
                        },
                        {
                            "name": "create_item",
                            "path": "/items",
                            "method": "POST",
                            "description": "Create a new item"
                        }
                    ]
                }
            }
        ]

class GraphQLIntegration(APIIntegrationTemplate):
    """GraphQL API integration template"""
    
    def __init__(self):
        super().__init__(
            template_id="api_graphql",
            name="GraphQL API",
            description="GraphQL API integration with query and mutation support"
        )
    
    def get_configuration_schema(self) -> Dict[str, Any]:
        schema = super().get_configuration_schema()
        schema['properties'].update({
            "graphql_endpoint": {
                "type": "string",
                "format": "uri",
                "description": "GraphQL endpoint URL (usually /graphql)"
            },
            "introspection_enabled": {
                "type": "boolean",
                "default": True,
                "description": "Enable schema introspection"
            },
            "queries": {
                "type": "object",
                "additionalProperties": {"type": "string"},
                "description": "Predefined GraphQL queries"
            },
            "mutations": {
                "type": "object",
                "additionalProperties": {"type": "string"},
                "description": "Predefined GraphQL mutations"
            }
        })
        schema['required'].append('graphql_endpoint')
        return schema
    
    def get_capabilities(self) -> List[str]:
        return ['query', 'mutation', 'subscription', 'introspection']
    
    def get_examples(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "GraphQL API Example",
                "config": {
                    "base_url": "https://api.example.com",
                    "graphql_endpoint": "/graphql",
                    "introspection_enabled": True,
                    "queries": {
                        "getUser": "query GetUser($id: ID!) { user(id: $id) { id name email } }",
                        "listUsers": "query ListUsers { users { id name email } }"
                    },
                    "mutations": {
                        "createUser": "mutation CreateUser($input: UserInput!) { createUser(input: $input) { id name email } }"
                    }
                }
            }
        ]

class WebhookIntegration(APIIntegrationTemplate):
    """Webhook integration template"""
    
    def __init__(self):
        super().__init__(
            template_id="api_webhook",
            name="Webhook Integration",
            description="Webhook integration for receiving real-time events"
        )
    
    def get_configuration_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "webhook_url": {
                    "type": "string",
                    "format": "uri",
                    "description": "Webhook endpoint URL"
                },
                "secret": {
                    "type": "string",
                    "description": "Webhook secret for signature verification"
                },
                "signature_header": {
                    "type": "string",
                    "default": "X-Signature",
                    "description": "Header containing the signature"
                },
                "signature_algorithm": {
                    "type": "string",
                    "enum": ["sha1", "sha256", "md5"],
                    "default": "sha256",
                    "description": "Signature algorithm"
                },
                "events": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of events to subscribe to"
                },
                "filters": {
                    "type": "object",
                    "description": "Event filters"
                }
            },
            "required": ["webhook_url"]
        }
    
    def get_capabilities(self) -> List[str]:
        return ['receive_events', 'signature_verification', 'event_filtering']
    
    def validate_webhook_signature(self, payload: bytes, signature: str, secret: str, algorithm: str = 'sha256') -> bool:
        """Validate webhook signature"""
        try:
            if algorithm == 'sha1':
                expected = hmac.new(secret.encode(), payload, hashlib.sha1).hexdigest()
            elif algorithm == 'sha256':
                expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
            elif algorithm == 'md5':
                expected = hmac.new(secret.encode(), payload, hashlib.md5).hexdigest()
            else:
                return False
            
            # Remove algorithm prefix if present (e.g., "sha256=")
            if '=' in signature:
                signature = signature.split('=', 1)[1]
            
            return hmac.compare_digest(expected, signature)
        
        except Exception as e:
            logger.error(f"Webhook signature validation failed: {e}")
            return False

class SOAPIntegration(APIIntegrationTemplate):
    """SOAP API integration template"""
    
    def __init__(self):
        super().__init__(
            template_id="api_soap",
            name="SOAP API",
            description="SOAP web service integration"
        )
    
    def get_configuration_schema(self) -> Dict[str, Any]:
        schema = super().get_configuration_schema()
        schema['properties'].update({
            "wsdl_url": {
                "type": "string",
                "format": "uri",
                "description": "WSDL URL for service definition"
            },
            "soap_action": {
                "type": "string",
                "description": "SOAP action header"
            },
            "namespace": {
                "type": "string",
                "description": "XML namespace"
            },
            "operations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "input_schema": {"type": "object"},
                        "output_schema": {"type": "object"}
                    }
                }
            }
        })
        return schema
    
    def get_capabilities(self) -> List[str]:
        return ['soap_operations', 'wsdl_parsing', 'xml_processing']

class APIConnector:
    """API connector for making requests"""
    
    def __init__(self, config: APIConnectionConfig, auth_config: AuthConfig, template: APIIntegrationTemplate):
        self.config = config
        self.auth_config = auth_config
        self.template = template
        self.session = None
        self.cache_manager = CacheManager()
        
        # Initialize session
        self._initialize_session()
    
    def _initialize_session(self):
        """Initialize HTTP session"""
        self.session = requests.Session()
        
        # Set default headers
        if self.config.default_headers:
            self.session.headers.update(self.config.default_headers)
        
        if self.config.user_agent:
            self.session.headers['User-Agent'] = self.config.user_agent
        
        # Set up authentication
        self._setup_authentication()
        
        # Set up retries
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        
        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=self.config.backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)
    
    def _setup_authentication(self):
        """Setup authentication for session"""
        if self.auth_config.auth_type == AuthType.API_KEY:
            if self.auth_config.credentials.get('header_name'):
                header_name = self.auth_config.credentials['header_name']
                api_key = self.auth_config.credentials['api_key']
                self.session.headers[header_name] = api_key
        
        elif self.auth_config.auth_type == AuthType.BEARER_TOKEN:
            token = self.auth_config.credentials['token']
            self.session.headers['Authorization'] = f'Bearer {token}'
        
        elif self.auth_config.auth_type == AuthType.BASIC_AUTH:
            username = self.auth_config.credentials['username']
            password = self.auth_config.credentials['password']
            self.session.auth = (username, password)
    
    async def make_request(self, endpoint: APIEndpoint, data: Optional[Dict[str, Any]] = None, 
                          params: Optional[Dict[str, Any]] = None) -> IntegrationResponse:
        """Make API request"""
        try:
            url = urljoin(self.config.base_url, endpoint.path)
            
            # Check cache first
            if endpoint.method == HTTPMethod.GET and endpoint.cache_ttl:
                cache_key = f"{url}:{json.dumps(params, sort_keys=True)}"
                cached_response = self.cache_manager.get(cache_key)
                if cached_response:
                    return IntegrationResponse(
                        success=True,
                        data=cached_response,
                        status_code=200,
                        response_time=0,
                        cached=True
                    )
            
            # Prepare request
            request_kwargs = {
                'timeout': self.config.timeout,
                'verify': self.config.verify_ssl
            }
            
            if params:
                request_kwargs['params'] = params
            
            if data:
                if self.config.data_format == DataFormat.JSON:
                    request_kwargs['json'] = data
                elif self.config.data_format == DataFormat.FORM_DATA:
                    request_kwargs['data'] = data
                elif self.config.data_format == DataFormat.XML:
                    request_kwargs['data'] = self._dict_to_xml(data)
                    self.session.headers['Content-Type'] = 'application/xml'
            
            if endpoint.headers:
                request_kwargs['headers'] = endpoint.headers
            
            # Make request
            start_time = datetime.utcnow()
            response = self.session.request(
                endpoint.method.value,
                url,
                **request_kwargs
            )
            response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            
            # Parse response
            response_data = self._parse_response(response)
            
            # Cache successful GET responses
            if (endpoint.method == HTTPMethod.GET and 
                endpoint.cache_ttl and 
                response.status_code == 200):
                cache_key = f"{url}:{json.dumps(params, sort_keys=True)}"
                self.cache_manager.set(cache_key, response_data, ttl=endpoint.cache_ttl)
            
            return IntegrationResponse(
                success=response.status_code < 400,
                data=response_data,
                status_code=response.status_code,
                response_time=response_time,
                headers=dict(response.headers)
            )
        
        except Exception as e:
            logger.error(f"API request failed: {e}")
            return IntegrationResponse(
                success=False,
                error=str(e),
                status_code=0,
                response_time=0
            )
    
    def _parse_response(self, response: requests.Response) -> Any:
        """Parse response based on content type"""
        content_type = response.headers.get('content-type', '').lower()
        
        if 'application/json' in content_type:
            return response.json()
        elif 'application/xml' in content_type or 'text/xml' in content_type:
            return self._xml_to_dict(response.text)
        elif 'text/' in content_type:
            return response.text
        else:
            return response.content
    
    def _dict_to_xml(self, data: Dict[str, Any], root_name: str = 'root') -> str:
        """Convert dictionary to XML"""
        def dict_to_xml_recursive(d, parent):
            for key, value in d.items():
                if isinstance(value, dict):
                    child = ET.SubElement(parent, key)
                    dict_to_xml_recursive(value, child)
                elif isinstance(value, list):
                    for item in value:
                        child = ET.SubElement(parent, key)
                        if isinstance(item, dict):
                            dict_to_xml_recursive(item, child)
                        else:
                            child.text = str(item)
                else:
                    child = ET.SubElement(parent, key)
                    child.text = str(value)
        
        root = ET.Element(root_name)
        dict_to_xml_recursive(data, root)
        return ET.tostring(root, encoding='unicode')
    
    def _xml_to_dict(self, xml_string: str) -> Dict[str, Any]:
        """Convert XML to dictionary"""
        def xml_to_dict_recursive(element):
            result = {}
            
            # Handle attributes
            if element.attrib:
                result['@attributes'] = element.attrib
            
            # Handle text content
            if element.text and element.text.strip():
                if len(element) == 0:  # Leaf node
                    return element.text.strip()
                else:
                    result['#text'] = element.text.strip()
            
            # Handle child elements
            for child in element:
                child_data = xml_to_dict_recursive(child)
                
                if child.tag in result:
                    # Convert to list if multiple elements with same tag
                    if not isinstance(result[child.tag], list):
                        result[child.tag] = [result[child.tag]]
                    result[child.tag].append(child_data)
                else:
                    result[child.tag] = child_data
            
            return result
        
        try:
            root = ET.fromstring(xml_string)
            return {root.tag: xml_to_dict_recursive(root)}
        except ET.ParseError as e:
            logger.error(f"XML parsing failed: {e}")
            return {'error': 'Invalid XML', 'raw': xml_string}
    
    def test_connection(self) -> bool:
        """Test API connection"""
        try:
            # Try a simple request to the base URL
            response = self.session.get(
                self.config.base_url,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl
            )
            return response.status_code < 500
        
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    def close(self):
        """Close the session"""
        if self.session:
            self.session.close()

class APIIntegrationFactory:
    """Factory for creating API integrations"""
    
    _templates = {
        'rest': RESTAPIIntegration,
        'graphql': GraphQLIntegration,
        'webhook': WebhookIntegration,
        'soap': SOAPIntegration
    }
    
    @classmethod
    def create_integration(cls, api_type: str) -> Optional[APIIntegrationTemplate]:
        """Create API integration instance"""
        template_class = cls._templates.get(api_type.lower())
        if template_class:
            return template_class()
        return None
    
    @classmethod
    def get_supported_types(cls) -> List[str]:
        """Get supported API types"""
        return list(cls._templates.keys())
    
    @classmethod
    def get_all_templates(cls) -> Dict[str, APIIntegrationTemplate]:
        """Get all API integration templates"""
        return {
            api_type: template_class()
            for api_type, template_class in cls._templates.items()
        }

# Convenience functions
def get_api_integration_templates() -> Dict[str, Dict[str, Any]]:
    """Get all API integration templates"""
    factory = APIIntegrationFactory()
    templates = factory.get_all_templates()
    
    return {
        f"api_{template_id}": template.get_template_config()
        for template_id, template in templates.items()
    }

def create_api_connector(api_type: str, config: APIConnectionConfig, auth_config: AuthConfig) -> Optional[APIConnector]:
    """Create API connector"""
    template = APIIntegrationFactory.create_integration(api_type)
    if template:
        return template.create_connection(config, auth_config)
    return None

def validate_webhook_signature(api_type: str, payload: bytes, signature: str, secret: str, algorithm: str = 'sha256') -> bool:
    """Validate webhook signature"""
    template = APIIntegrationFactory.create_integration(api_type)
    if template and hasattr(template, 'validate_webhook_signature'):
        return template.validate_webhook_signature(payload, signature, secret, algorithm)
    return False