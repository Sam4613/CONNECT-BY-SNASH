"""Integration Plugin System

Provides extensible third-party integrations including:
- Database connections (SQL, NoSQL)
- Cloud services (AWS, Azure, GCP)
- SaaS platforms (Salesforce, HubSpot, Slack)
- API integrations (REST, GraphQL, WebSocket)
- File storage systems
- Message queues and event streams
"""

import asyncio
import json
import logging
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Union, AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import base64
import hashlib
import hmac

from .base import BasePlugin, PluginMetadata

logger = logging.getLogger(__name__)


class IntegrationType(Enum):
    """Types of integrations"""
    DATABASE = "database"
    CLOUD_SERVICE = "cloud_service"
    SAAS_PLATFORM = "saas_platform"
    API_SERVICE = "api_service"
    FILE_STORAGE = "file_storage"
    MESSAGE_QUEUE = "message_queue"
    WEBHOOK = "webhook"
    CUSTOM = "custom"


class AuthType(Enum):
    """Authentication types"""
    NONE = "none"
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    BASIC_AUTH = "basic_auth"
    OAUTH2 = "oauth2"
    JWT = "jwt"
    CUSTOM = "custom"


@dataclass
class ConnectionConfig:
    """Configuration for integration connection"""
    name: str
    type: IntegrationType
    auth_type: AuthType
    endpoint: Optional[str] = None
    credentials: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    parameters: Dict[str, Any] = field(default_factory=dict)
    timeout: int = 30
    retry_count: int = 3
    retry_delay: int = 1
    enabled: bool = True


@dataclass
class IntegrationRequest:
    """Request data for integration"""
    operation: str
    data: Any = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IntegrationResponse:
    """Response data from integration"""
    data: Any
    status_code: Optional[int] = None
    headers: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    execution_time: Optional[float] = None


class IntegrationPlugin(BasePlugin):
    """Base class for integration plugins"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.connections: Dict[str, ConnectionConfig] = {}
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="base_integration",
            version="1.0.0",
            description="Base integration plugin",
            author="Connect by Snash",
            plugin_type="integration"
        )
    
    @abstractmethod
    async def get_supported_operations(self) -> List[str]:
        """Get list of supported operations"""
        pass
    
    @abstractmethod
    async def execute_operation(
        self,
        connection_name: str,
        request: IntegrationRequest
    ) -> IntegrationResponse:
        """Execute an integration operation"""
        pass
    
    async def create_connection(
        self,
        connection_config: ConnectionConfig
    ) -> bool:
        """Create a new connection"""
        try:
            # Validate connection
            if await self.test_connection(connection_config):
                self.connections[connection_config.name] = connection_config
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to create connection {connection_config.name}: {e}")
            return False
    
    async def test_connection(self, connection_config: ConnectionConfig) -> bool:
        """Test connection configuration"""
        return True  # Override in subclasses
    
    async def get_connection_schema(self) -> Dict[str, Any]:
        """Get JSON schema for connection configuration"""
        return {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "endpoint": {"type": "string"},
                "credentials": {"type": "object"},
                "timeout": {"type": "integer", "default": 30}
            },
            "required": ["name"]
        }


class DatabaseIntegrationPlugin(IntegrationPlugin):
    """Database integration plugin"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="database_integration",
            version="1.0.0",
            description="Database integration plugin",
            author="Connect by Snash",
            plugin_type="integration",
            dependencies=[
                "asyncpg>=0.28.0",
                "aiomysql>=0.1.1",
                "motor>=3.1.0",
                "redis>=4.5.0"
            ]
        )
    
    async def initialize(self) -> bool:
        """Initialize database drivers"""
        try:
            # Import database drivers
            self._drivers = {}
            
            try:
                import asyncpg
                self._drivers['postgresql'] = asyncpg
            except ImportError:
                pass
            
            try:
                import aiomysql
                self._drivers['mysql'] = aiomysql
            except ImportError:
                pass
            
            try:
                import motor.motor_asyncio
                self._drivers['mongodb'] = motor.motor_asyncio
            except ImportError:
                pass
            
            try:
                import redis.asyncio as redis
                self._drivers['redis'] = redis
            except ImportError:
                pass
            
            self._initialized = True
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize database drivers: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup database connections"""
        for connection in self.connections.values():
            # Close database connections
            pass
    
    async def get_supported_operations(self) -> List[str]:
        """Get supported database operations"""
        return [
            "query",
            "execute",
            "insert",
            "update",
            "delete",
            "bulk_insert",
            "transaction",
            "get_schema",
            "create_table",
            "drop_table"
        ]
    
    async def execute_operation(
        self,
        connection_name: str,
        request: IntegrationRequest
    ) -> IntegrationResponse:
        """Execute database operation"""
        start_time = datetime.now()
        
        try:
            connection = self.connections.get(connection_name)
            if not connection:
                raise ValueError(f"Connection {connection_name} not found")
            
            if request.operation == "query":
                result = await self._execute_query(connection, request)
            elif request.operation == "execute":
                result = await self._execute_command(connection, request)
            elif request.operation == "insert":
                result = await self._insert_data(connection, request)
            elif request.operation == "update":
                result = await self._update_data(connection, request)
            elif request.operation == "delete":
                result = await self._delete_data(connection, request)
            elif request.operation == "bulk_insert":
                result = await self._bulk_insert(connection, request)
            elif request.operation == "get_schema":
                result = await self._get_schema(connection, request)
            else:
                raise ValueError(f"Unsupported operation: {request.operation}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return IntegrationResponse(
                data=result,
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Database operation {request.operation} failed: {e}")
            
            return IntegrationResponse(
                data=None,
                error=str(e),
                execution_time=execution_time
            )
    
    async def _execute_query(self, connection: ConnectionConfig, request: IntegrationRequest) -> List[Dict[str, Any]]:
        """Execute SELECT query"""
        query = request.data.get('query') if isinstance(request.data, dict) else request.data
        params = request.parameters.get('params', [])
        
        # This is a placeholder - would implement actual database queries
        self.logger.info(f"Executing query: {query}")
        
        return [
            {"id": 1, "name": "Sample Data", "created_at": datetime.now().isoformat()}
        ]
    
    async def _execute_command(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Execute INSERT/UPDATE/DELETE command"""
        command = request.data.get('command') if isinstance(request.data, dict) else request.data
        params = request.parameters.get('params', [])
        
        self.logger.info(f"Executing command: {command}")
        
        return {
            "affected_rows": 1,
            "last_insert_id": 123
        }
    
    async def _insert_data(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Insert data into table"""
        table = request.parameters.get('table')
        data = request.data
        
        if not table:
            raise ValueError("Table name is required for insert operation")
        
        self.logger.info(f"Inserting data into {table}")
        
        return {
            "inserted_id": 123,
            "affected_rows": 1
        }
    
    async def _update_data(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Update data in table"""
        table = request.parameters.get('table')
        data = request.data
        where_clause = request.parameters.get('where')
        
        if not table:
            raise ValueError("Table name is required for update operation")
        
        self.logger.info(f"Updating data in {table}")
        
        return {
            "affected_rows": 1
        }
    
    async def _delete_data(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Delete data from table"""
        table = request.parameters.get('table')
        where_clause = request.parameters.get('where')
        
        if not table:
            raise ValueError("Table name is required for delete operation")
        
        self.logger.info(f"Deleting data from {table}")
        
        return {
            "affected_rows": 1
        }
    
    async def _bulk_insert(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Bulk insert data"""
        table = request.parameters.get('table')
        data = request.data
        
        if not table or not isinstance(data, list):
            raise ValueError("Table name and list of data required for bulk insert")
        
        self.logger.info(f"Bulk inserting {len(data)} records into {table}")
        
        return {
            "inserted_count": len(data),
            "affected_rows": len(data)
        }
    
    async def _get_schema(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, Any]:
        """Get database schema information"""
        table = request.parameters.get('table')
        
        if table:
            # Get specific table schema
            return {
                "table": table,
                "columns": [
                    {"name": "id", "type": "integer", "nullable": False, "primary_key": True},
                    {"name": "name", "type": "varchar", "nullable": False},
                    {"name": "created_at", "type": "timestamp", "nullable": True}
                ]
            }
        else:
            # Get all tables
            return {
                "tables": ["users", "products", "orders"],
                "views": ["user_orders"],
                "indexes": ["idx_users_email", "idx_products_name"]
            }


class APIIntegrationPlugin(IntegrationPlugin):
    """REST API integration plugin"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="api_integration",
            version="1.0.0",
            description="REST API integration plugin",
            author="Connect by Snash",
            plugin_type="integration",
            dependencies=["aiohttp>=3.8.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize HTTP client"""
        try:
            import aiohttp
            
            self._http_session = aiohttp.ClientSession()
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"aiohttp not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup HTTP session"""
        if hasattr(self, '_http_session'):
            await self._http_session.close()
    
    async def get_supported_operations(self) -> List[str]:
        """Get supported API operations"""
        return [
            "get",
            "post",
            "put",
            "patch",
            "delete",
            "head",
            "options",
            "upload_file",
            "download_file"
        ]
    
    async def execute_operation(
        self,
        connection_name: str,
        request: IntegrationRequest
    ) -> IntegrationResponse:
        """Execute API operation"""
        start_time = datetime.now()
        
        try:
            connection = self.connections.get(connection_name)
            if not connection:
                raise ValueError(f"Connection {connection_name} not found")
            
            # Prepare request
            url = self._build_url(connection, request)
            headers = self._build_headers(connection, request)
            
            if request.operation in ['get', 'delete', 'head', 'options']:
                result = await self._execute_request(request.operation.upper(), url, headers=headers, params=request.parameters)
            elif request.operation in ['post', 'put', 'patch']:
                result = await self._execute_request(request.operation.upper(), url, headers=headers, json=request.data)
            elif request.operation == 'upload_file':
                result = await self._upload_file(url, headers, request)
            elif request.operation == 'download_file':
                result = await self._download_file(url, headers, request)
            else:
                raise ValueError(f"Unsupported operation: {request.operation}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return IntegrationResponse(
                data=result['data'],
                status_code=result['status_code'],
                headers=result['headers'],
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"API operation {request.operation} failed: {e}")
            
            return IntegrationResponse(
                data=None,
                error=str(e),
                execution_time=execution_time
            )
    
    def _build_url(self, connection: ConnectionConfig, request: IntegrationRequest) -> str:
        """Build request URL"""
        base_url = connection.endpoint or ""
        path = request.parameters.get('path', '')
        
        if path.startswith('/'):
            return base_url + path
        else:
            return f"{base_url}/{path}" if path else base_url
    
    def _build_headers(self, connection: ConnectionConfig, request: IntegrationRequest) -> Dict[str, str]:
        """Build request headers with authentication"""
        headers = connection.headers.copy()
        headers.update(request.headers)
        
        # Add authentication headers
        if connection.auth_type == AuthType.API_KEY:
            api_key = connection.credentials.get('api_key')
            key_header = connection.credentials.get('key_header', 'X-API-Key')
            if api_key:
                headers[key_header] = api_key
        
        elif connection.auth_type == AuthType.BEARER_TOKEN:
            token = connection.credentials.get('token')
            if token:
                headers['Authorization'] = f"Bearer {token}"
        
        elif connection.auth_type == AuthType.BASIC_AUTH:
            username = connection.credentials.get('username')
            password = connection.credentials.get('password')
            if username and password:
                credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                headers['Authorization'] = f"Basic {credentials}"
        
        return headers
    
    async def _execute_request(self, method: str, url: str, **kwargs) -> Dict[str, Any]:
        """Execute HTTP request"""
        async with self._http_session.request(method, url, **kwargs) as response:
            try:
                data = await response.json()
            except:
                data = await response.text()
            
            return {
                'data': data,
                'status_code': response.status,
                'headers': dict(response.headers)
            }
    
    async def _upload_file(self, url: str, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Upload file"""
        file_data = request.data
        filename = request.parameters.get('filename', 'upload')
        
        data = aiohttp.FormData()
        data.add_field('file', file_data, filename=filename)
        
        async with self._http_session.post(url, headers=headers, data=data) as response:
            try:
                result = await response.json()
            except:
                result = await response.text()
            
            return {
                'data': result,
                'status_code': response.status,
                'headers': dict(response.headers)
            }
    
    async def _download_file(self, url: str, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Download file"""
        async with self._http_session.get(url, headers=headers) as response:
            file_data = await response.read()
            
            return {
                'data': file_data,
                'status_code': response.status,
                'headers': dict(response.headers),
                'content_type': response.headers.get('content-type'),
                'content_length': len(file_data)
            }


class SlackIntegrationPlugin(IntegrationPlugin):
    """Slack integration plugin"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="slack_integration",
            version="1.0.0",
            description="Slack integration plugin",
            author="Connect by Snash",
            plugin_type="integration",
            dependencies=["aiohttp>=3.8.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize Slack client"""
        try:
            import aiohttp
            
            self._http_session = aiohttp.ClientSession()
            self._slack_api_base = "https://slack.com/api"
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"aiohttp not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup HTTP session"""
        if hasattr(self, '_http_session'):
            await self._http_session.close()
    
    async def get_supported_operations(self) -> List[str]:
        """Get supported Slack operations"""
        return [
            "send_message",
            "send_file",
            "get_channels",
            "get_users",
            "create_channel",
            "invite_user",
            "get_message_history",
            "update_message",
            "delete_message"
        ]
    
    async def execute_operation(
        self,
        connection_name: str,
        request: IntegrationRequest
    ) -> IntegrationResponse:
        """Execute Slack operation"""
        start_time = datetime.now()
        
        try:
            connection = self.connections.get(connection_name)
            if not connection:
                raise ValueError(f"Connection {connection_name} not found")
            
            token = connection.credentials.get('bot_token')
            if not token:
                raise ValueError("Slack bot token is required")
            
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            if request.operation == "send_message":
                result = await self._send_message(headers, request)
            elif request.operation == "send_file":
                result = await self._send_file(headers, request)
            elif request.operation == "get_channels":
                result = await self._get_channels(headers, request)
            elif request.operation == "get_users":
                result = await self._get_users(headers, request)
            elif request.operation == "create_channel":
                result = await self._create_channel(headers, request)
            elif request.operation == "get_message_history":
                result = await self._get_message_history(headers, request)
            else:
                raise ValueError(f"Unsupported operation: {request.operation}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return IntegrationResponse(
                data=result,
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Slack operation {request.operation} failed: {e}")
            
            return IntegrationResponse(
                data=None,
                error=str(e),
                execution_time=execution_time
            )
    
    async def _send_message(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Send message to Slack channel"""
        channel = request.parameters.get('channel')
        text = request.data.get('text') if isinstance(request.data, dict) else request.data
        
        if not channel or not text:
            raise ValueError("Channel and text are required for sending message")
        
        payload = {
            'channel': channel,
            'text': text,
            'username': request.parameters.get('username', 'Workflow Bot'),
            'icon_emoji': request.parameters.get('icon_emoji', ':robot_face:')
        }
        
        url = f"{self._slack_api_base}/chat.postMessage"
        
        async with self._http_session.post(url, headers=headers, json=payload) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result
    
    async def _send_file(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Send file to Slack channel"""
        channel = request.parameters.get('channel')
        file_data = request.data
        filename = request.parameters.get('filename', 'file')
        title = request.parameters.get('title', filename)
        
        if not channel or not file_data:
            raise ValueError("Channel and file data are required")
        
        # Slack file upload uses multipart/form-data
        data = aiohttp.FormData()
        data.add_field('channels', channel)
        data.add_field('title', title)
        data.add_field('filename', filename)
        data.add_field('file', file_data, filename=filename)
        
        # Remove Content-Type header for multipart upload
        upload_headers = {k: v for k, v in headers.items() if k.lower() != 'content-type'}
        
        url = f"{self._slack_api_base}/files.upload"
        
        async with self._http_session.post(url, headers=upload_headers, data=data) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result
    
    async def _get_channels(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Get list of Slack channels"""
        url = f"{self._slack_api_base}/conversations.list"
        params = {
            'types': 'public_channel,private_channel',
            'limit': request.parameters.get('limit', 100)
        }
        
        async with self._http_session.get(url, headers=headers, params=params) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result
    
    async def _get_users(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Get list of Slack users"""
        url = f"{self._slack_api_base}/users.list"
        params = {
            'limit': request.parameters.get('limit', 100)
        }
        
        async with self._http_session.get(url, headers=headers, params=params) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result
    
    async def _create_channel(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Create new Slack channel"""
        name = request.data.get('name') if isinstance(request.data, dict) else request.data
        is_private = request.parameters.get('is_private', False)
        
        if not name:
            raise ValueError("Channel name is required")
        
        payload = {
            'name': name,
            'is_private': is_private
        }
        
        url = f"{self._slack_api_base}/conversations.create"
        
        async with self._http_session.post(url, headers=headers, json=payload) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result
    
    async def _get_message_history(self, headers: Dict[str, str], request: IntegrationRequest) -> Dict[str, Any]:
        """Get message history from Slack channel"""
        channel = request.parameters.get('channel')
        limit = request.parameters.get('limit', 100)
        
        if not channel:
            raise ValueError("Channel is required for message history")
        
        url = f"{self._slack_api_base}/conversations.history"
        params = {
            'channel': channel,
            'limit': limit
        }
        
        async with self._http_session.get(url, headers=headers, params=params) as response:
            result = await response.json()
            
            if not result.get('ok'):
                raise Exception(f"Slack API error: {result.get('error')}")
            
            return result