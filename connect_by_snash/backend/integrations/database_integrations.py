"""Database Integration Templates for Connect by Snash

Provides pre-configured integration templates for popular databases
including SQL databases, NoSQL databases, and cloud data warehouses.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
import aiohttp
import psycopg2
import pymongo
import redis
import sqlite3
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from elasticsearch import Elasticsearch
import boto3
from google.cloud import bigquery
from azure.cosmos import CosmosClient

from ..services.integration_service import (
    IntegrationType, AuthType, IntegrationConfig, AuthConfig,
    IntegrationRequest, IntegrationResponse, SyncDirection
)
from ..utils.security import SecurityManager
from ..utils.validation import ValidationUtils

logger = logging.getLogger(__name__)

class DatabaseType(Enum):
    """Supported database types"""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    MONGODB = "mongodb"
    REDIS = "redis"
    SQLITE = "sqlite"
    ELASTICSEARCH = "elasticsearch"
    BIGQUERY = "bigquery"
    SNOWFLAKE = "snowflake"
    REDSHIFT = "redshift"
    COSMOSDB = "cosmosdb"
    DYNAMODB = "dynamodb"
    CASSANDRA = "cassandra"
    INFLUXDB = "influxdb"
    CLICKHOUSE = "clickhouse"

@dataclass
class DatabaseConnectionConfig:
    """Database connection configuration"""
    database_type: DatabaseType
    host: str
    port: int
    database: str
    username: Optional[str] = None
    password: Optional[str] = None
    connection_string: Optional[str] = None
    ssl_enabled: bool = True
    connection_timeout: int = 30
    pool_size: int = 10
    max_overflow: int = 20
    additional_params: Dict[str, Any] = None

@dataclass
class QueryConfig:
    """Database query configuration"""
    query: str
    parameters: Dict[str, Any] = None
    timeout: int = 300
    batch_size: int = 1000
    result_format: str = "json"  # json, csv, parquet
    include_metadata: bool = True

class DatabaseIntegrationTemplate:
    """Base class for database integration templates"""
    
    def __init__(self, db_type: DatabaseType):
        self.db_type = db_type
        self.security_manager = SecurityManager()
        self.validator = ValidationUtils()
    
    def get_template_config(self) -> Dict[str, Any]:
        """Get integration template configuration"""
        return {
            'name': f'{self.db_type.value.title()} Database Integration',
            'description': f'Connect to {self.db_type.value.title()} database',
            'integration_type': IntegrationType.DATABASE,
            'auth_types': self._get_supported_auth_types(),
            'configuration_schema': self._get_configuration_schema(),
            'capabilities': self._get_capabilities(),
            'examples': self._get_examples()
        }
    
    def _get_supported_auth_types(self) -> List[AuthType]:
        """Get supported authentication types"""
        if self.db_type in [DatabaseType.BIGQUERY, DatabaseType.DYNAMODB]:
            return [AuthType.OAUTH2, AuthType.API_KEY]
        elif self.db_type == DatabaseType.COSMOSDB:
            return [AuthType.API_KEY]
        else:
            return [AuthType.BASIC_AUTH, AuthType.API_KEY]
    
    def _get_configuration_schema(self) -> Dict[str, Any]:
        """Get configuration schema"""
        base_schema = {
            'type': 'object',
            'properties': {
                'host': {'type': 'string', 'description': 'Database host'},
                'port': {'type': 'integer', 'description': 'Database port'},
                'database': {'type': 'string', 'description': 'Database name'},
                'ssl_enabled': {'type': 'boolean', 'default': True},
                'connection_timeout': {'type': 'integer', 'default': 30},
                'pool_size': {'type': 'integer', 'default': 10}
            },
            'required': ['host', 'database']
        }
        
        # Add database-specific properties
        if self.db_type == DatabaseType.MONGODB:
            base_schema['properties']['replica_set'] = {
                'type': 'string', 'description': 'MongoDB replica set name'
            }
        elif self.db_type == DatabaseType.REDIS:
            base_schema['properties']['db_index'] = {
                'type': 'integer', 'default': 0, 'description': 'Redis database index'
            }
        elif self.db_type == DatabaseType.ELASTICSEARCH:
            base_schema['properties']['index_pattern'] = {
                'type': 'string', 'description': 'Elasticsearch index pattern'
            }
        
        return base_schema
    
    def _get_capabilities(self) -> List[str]:
        """Get integration capabilities"""
        base_capabilities = ['query', 'test_connection', 'schema_discovery']
        
        if self.db_type in [DatabaseType.POSTGRESQL, DatabaseType.MYSQL, DatabaseType.SQLITE]:
            base_capabilities.extend(['insert', 'update', 'delete', 'bulk_operations'])
        elif self.db_type == DatabaseType.MONGODB:
            base_capabilities.extend(['insert', 'update', 'delete', 'aggregation'])
        elif self.db_type == DatabaseType.ELASTICSEARCH:
            base_capabilities.extend(['index', 'search', 'aggregation'])
        
        return base_capabilities
    
    def _get_examples(self) -> List[Dict[str, Any]]:
        """Get usage examples"""
        examples = []
        
        if self.db_type == DatabaseType.POSTGRESQL:
            examples = [
                {
                    'name': 'Query Users Table',
                    'description': 'Fetch all users from users table',
                    'request': {
                        'method': 'query',
                        'query': 'SELECT * FROM users WHERE created_at > $1',
                        'parameters': {'1': '2024-01-01'}
                    }
                },
                {
                    'name': 'Insert New Record',
                    'description': 'Insert a new user record',
                    'request': {
                        'method': 'insert',
                        'table': 'users',
                        'data': {'name': 'John Doe', 'email': 'john@example.com'}
                    }
                }
            ]
        elif self.db_type == DatabaseType.MONGODB:
            examples = [
                {
                    'name': 'Find Documents',
                    'description': 'Find documents in collection',
                    'request': {
                        'method': 'find',
                        'collection': 'users',
                        'filter': {'status': 'active'},
                        'limit': 100
                    }
                }
            ]
        elif self.db_type == DatabaseType.ELASTICSEARCH:
            examples = [
                {
                    'name': 'Search Documents',
                    'description': 'Search documents with query',
                    'request': {
                        'method': 'search',
                        'index': 'logs-*',
                        'query': {
                            'match': {'message': 'error'}
                        }
                    }
                }
            ]
        
        return examples

class PostgreSQLIntegration(DatabaseIntegrationTemplate):
    """PostgreSQL database integration"""
    
    def __init__(self):
        super().__init__(DatabaseType.POSTGRESQL)
    
    def create_connection(self, config: DatabaseConnectionConfig) -> Any:
        """Create PostgreSQL connection"""
        try:
            if config.connection_string:
                engine = create_engine(
                    config.connection_string,
                    pool_size=config.pool_size,
                    max_overflow=config.max_overflow,
                    pool_timeout=config.connection_timeout
                )
            else:
                connection_url = (
                    f"postgresql://{config.username}:{config.password}@"
                    f"{config.host}:{config.port}/{config.database}"
                )
                if config.ssl_enabled:
                    connection_url += "?sslmode=require"
                
                engine = create_engine(
                    connection_url,
                    pool_size=config.pool_size,
                    max_overflow=config.max_overflow,
                    pool_timeout=config.connection_timeout
                )
            
            # Test connection
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            return engine
        
        except Exception as e:
            logger.error(f"PostgreSQL connection failed: {e}")
            raise
    
    def execute_query(self, engine: Any, query_config: QueryConfig) -> Dict[str, Any]:
        """Execute PostgreSQL query"""
        try:
            with engine.connect() as conn:
                result = conn.execute(
                    text(query_config.query),
                    query_config.parameters or {}
                )
                
                if result.returns_rows:
                    rows = result.fetchall()
                    columns = list(result.keys())
                    
                    data = [
                        dict(zip(columns, row)) for row in rows
                    ]
                    
                    return {
                        'success': True,
                        'data': data,
                        'row_count': len(data),
                        'columns': columns,
                        'metadata': {
                            'query': query_config.query,
                            'execution_time': datetime.utcnow().isoformat()
                        } if query_config.include_metadata else None
                    }
                else:
                    return {
                        'success': True,
                        'affected_rows': result.rowcount,
                        'metadata': {
                            'query': query_config.query,
                            'execution_time': datetime.utcnow().isoformat()
                        } if query_config.include_metadata else None
                    }
        
        except Exception as e:
            logger.error(f"PostgreSQL query failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__
            }

class MongoDBIntegration(DatabaseIntegrationTemplate):
    """MongoDB database integration"""
    
    def __init__(self):
        super().__init__(DatabaseType.MONGODB)
    
    def create_connection(self, config: DatabaseConnectionConfig) -> Any:
        """Create MongoDB connection"""
        try:
            if config.connection_string:
                client = pymongo.MongoClient(
                    config.connection_string,
                    serverSelectionTimeoutMS=config.connection_timeout * 1000
                )
            else:
                connection_url = f"mongodb://{config.host}:{config.port}/"
                if config.username and config.password:
                    connection_url = (
                        f"mongodb://{config.username}:{config.password}@"
                        f"{config.host}:{config.port}/"
                    )
                
                client = pymongo.MongoClient(
                    connection_url,
                    serverSelectionTimeoutMS=config.connection_timeout * 1000,
                    ssl=config.ssl_enabled
                )
            
            # Test connection
            client.admin.command('ping')
            
            return client[config.database]
        
        except Exception as e:
            logger.error(f"MongoDB connection failed: {e}")
            raise
    
    def execute_operation(self, db: Any, operation: str, collection: str, **kwargs) -> Dict[str, Any]:
        """Execute MongoDB operation"""
        try:
            coll = db[collection]
            
            if operation == 'find':
                filter_query = kwargs.get('filter', {})
                limit = kwargs.get('limit', 0)
                sort = kwargs.get('sort')
                
                cursor = coll.find(filter_query)
                if sort:
                    cursor = cursor.sort(sort)
                if limit > 0:
                    cursor = cursor.limit(limit)
                
                documents = list(cursor)
                
                # Convert ObjectId to string
                for doc in documents:
                    if '_id' in doc:
                        doc['_id'] = str(doc['_id'])
                
                return {
                    'success': True,
                    'data': documents,
                    'count': len(documents)
                }
            
            elif operation == 'insert_one':
                result = coll.insert_one(kwargs.get('document', {}))
                return {
                    'success': True,
                    'inserted_id': str(result.inserted_id)
                }
            
            elif operation == 'update_one':
                result = coll.update_one(
                    kwargs.get('filter', {}),
                    kwargs.get('update', {})
                )
                return {
                    'success': True,
                    'matched_count': result.matched_count,
                    'modified_count': result.modified_count
                }
            
            elif operation == 'delete_one':
                result = coll.delete_one(kwargs.get('filter', {}))
                return {
                    'success': True,
                    'deleted_count': result.deleted_count
                }
            
            elif operation == 'aggregate':
                pipeline = kwargs.get('pipeline', [])
                results = list(coll.aggregate(pipeline))
                
                # Convert ObjectId to string
                for doc in results:
                    if '_id' in doc:
                        doc['_id'] = str(doc['_id'])
                
                return {
                    'success': True,
                    'data': results,
                    'count': len(results)
                }
            
            else:
                raise ValueError(f"Unsupported operation: {operation}")
        
        except Exception as e:
            logger.error(f"MongoDB operation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__
            }

class ElasticsearchIntegration(DatabaseIntegrationTemplate):
    """Elasticsearch integration"""
    
    def __init__(self):
        super().__init__(DatabaseType.ELASTICSEARCH)
    
    def create_connection(self, config: DatabaseConnectionConfig) -> Any:
        """Create Elasticsearch connection"""
        try:
            hosts = [{
                'host': config.host,
                'port': config.port,
                'use_ssl': config.ssl_enabled
            }]
            
            if config.username and config.password:
                client = Elasticsearch(
                    hosts,
                    http_auth=(config.username, config.password),
                    timeout=config.connection_timeout
                )
            else:
                client = Elasticsearch(
                    hosts,
                    timeout=config.connection_timeout
                )
            
            # Test connection
            if not client.ping():
                raise ConnectionError("Elasticsearch ping failed")
            
            return client
        
        except Exception as e:
            logger.error(f"Elasticsearch connection failed: {e}")
            raise
    
    def execute_search(self, client: Any, index: str, query: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Execute Elasticsearch search"""
        try:
            response = client.search(
                index=index,
                body={'query': query},
                size=kwargs.get('size', 10),
                from_=kwargs.get('from', 0),
                sort=kwargs.get('sort'),
                timeout=f"{kwargs.get('timeout', 30)}s"
            )
            
            hits = response['hits']['hits']
            documents = [hit['_source'] for hit in hits]
            
            return {
                'success': True,
                'data': documents,
                'total': response['hits']['total']['value'],
                'max_score': response['hits']['max_score'],
                'took': response['took']
            }
        
        except Exception as e:
            logger.error(f"Elasticsearch search failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__
            }

class DatabaseIntegrationFactory:
    """Factory for creating database integrations"""
    
    _integrations = {
        DatabaseType.POSTGRESQL: PostgreSQLIntegration,
        DatabaseType.MONGODB: MongoDBIntegration,
        DatabaseType.ELASTICSEARCH: ElasticsearchIntegration,
        # Add more database integrations here
    }
    
    @classmethod
    def create_integration(cls, db_type: DatabaseType) -> DatabaseIntegrationTemplate:
        """Create database integration instance"""
        integration_class = cls._integrations.get(db_type)
        if not integration_class:
            raise ValueError(f"Unsupported database type: {db_type}")
        
        return integration_class()
    
    @classmethod
    def get_supported_databases(cls) -> List[DatabaseType]:
        """Get list of supported database types"""
        return list(cls._integrations.keys())
    
    @classmethod
    def get_all_templates(cls) -> Dict[str, Dict[str, Any]]:
        """Get all database integration templates"""
        templates = {}
        
        for db_type in cls._integrations.keys():
            integration = cls.create_integration(db_type)
            templates[f"database_{db_type.value}"] = integration.get_template_config()
        
        return templates

# Export templates for integration service
def get_database_integration_templates() -> Dict[str, Dict[str, Any]]:
    """Get all database integration templates"""
    return DatabaseIntegrationFactory.get_all_templates()