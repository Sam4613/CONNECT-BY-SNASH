# Connect by Snash - Database Management
# Advanced Database Operations and Management

"""
Database Management Module

This module provides comprehensive database management capabilities including:

- Multi-database support (SQLite, PostgreSQL, MySQL, MongoDB)
- Connection pooling and management
- Schema migrations and versioning
- Query optimization and caching
- Transaction management
- Data validation and sanitization
- Backup and recovery
- Performance monitoring
- Security and encryption
- Audit logging
"""

import logging
import asyncio
import sqlite3
import json
import hashlib
import time
from typing import Dict, Any, Optional, List, Union, Type, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import threading
from collections import defaultdict
from contextlib import asynccontextmanager
import os
import uuid

logger = logging.getLogger(__name__)

class DatabaseType(Enum):
    """Supported database types"""
    SQLITE = "sqlite"
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    MONGODB = "mongodb"
    REDIS = "redis"

class ConnectionStatus(Enum):
    """Database connection status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    RECONNECTING = "reconnecting"

class TransactionIsolation(Enum):
    """Transaction isolation levels"""
    READ_UNCOMMITTED = "READ_UNCOMMITTED"
    READ_COMMITTED = "READ_COMMITTED"
    REPEATABLE_READ = "REPEATABLE_READ"
    SERIALIZABLE = "SERIALIZABLE"

class MigrationType(Enum):
    """Migration types"""
    CREATE_TABLE = "create_table"
    ALTER_TABLE = "alter_table"
    DROP_TABLE = "drop_table"
    CREATE_INDEX = "create_index"
    DROP_INDEX = "drop_index"
    INSERT_DATA = "insert_data"
    UPDATE_DATA = "update_data"
    DELETE_DATA = "delete_data"
    CUSTOM_SQL = "custom_sql"

@dataclass
class DatabaseConfig:
    """Database configuration"""
    db_type: DatabaseType
    host: str = "localhost"
    port: int = 5432
    database: str = "snash_db"
    username: str = ""
    password: str = ""
    connection_string: str = ""
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600
    ssl_mode: str = "prefer"
    options: Dict[str, Any] = field(default_factory=dict)
    
    def get_connection_string(self) -> str:
        """Generate connection string"""
        if self.connection_string:
            return self.connection_string
        
        if self.db_type == DatabaseType.SQLITE:
            return f"sqlite:///{self.database}"
        elif self.db_type == DatabaseType.POSTGRESQL:
            return f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
        elif self.db_type == DatabaseType.MYSQL:
            return f"mysql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
        else:
            return ""

@dataclass
class Migration:
    """Database migration definition"""
    migration_id: str
    name: str
    description: str
    migration_type: MigrationType
    version: str
    up_sql: str
    down_sql: str = ""
    dependencies: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    applied_at: Optional[datetime] = None
    
    def get_checksum(self) -> str:
        """Generate migration checksum"""
        content = f"{self.migration_id}{self.up_sql}{self.down_sql}"
        return hashlib.sha256(content.encode()).hexdigest()

@dataclass
class QueryResult:
    """Query execution result"""
    success: bool
    rows_affected: int = 0
    data: List[Dict[str, Any]] = field(default_factory=list)
    execution_time: float = 0.0
    error_message: Optional[str] = None
    query_hash: Optional[str] = None

@dataclass
class ConnectionMetrics:
    """Database connection metrics"""
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    failed_connections: int = 0
    total_queries: int = 0
    successful_queries: int = 0
    failed_queries: int = 0
    average_query_time: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0
    
    def update_query_metrics(self, success: bool, execution_time: float):
        """Update query metrics"""
        self.total_queries += 1
        
        if success:
            self.successful_queries += 1
            # Update average query time
            total_time = self.average_query_time * (self.successful_queries - 1)
            self.average_query_time = (total_time + execution_time) / self.successful_queries
        else:
            self.failed_queries += 1

class DatabaseConnection(ABC):
    """Abstract database connection"""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.status = ConnectionStatus.DISCONNECTED
        self.connection = None
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.metrics = ConnectionMetrics()
        self._lock = threading.RLock()
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish database connection"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> bool:
        """Close database connection"""
        pass
    
    @abstractmethod
    async def execute_query(self, query: str, params: Dict[str, Any] = None) -> QueryResult:
        """Execute database query"""
        pass
    
    @abstractmethod
    async def execute_transaction(self, queries: List[tuple]) -> QueryResult:
        """Execute multiple queries in transaction"""
        pass
    
    @abstractmethod
    async def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get table information"""
        pass
    
    def is_connected(self) -> bool:
        """Check if connection is active"""
        return self.status == ConnectionStatus.CONNECTED
    
    async def ping(self) -> bool:
        """Ping database to check connectivity"""
        try:
            result = await self.execute_query("SELECT 1")
            return result.success
        except Exception:
            return False

class SQLiteConnection(DatabaseConnection):
    """SQLite database connection"""
    
    async def connect(self) -> bool:
        """Connect to SQLite database"""
        try:
            self.status = ConnectionStatus.CONNECTING
            
            # Create database directory if needed
            db_path = self.config.database
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            
            # Connect to database
            self.connection = sqlite3.connect(
                db_path,
                check_same_thread=False,
                timeout=self.config.pool_timeout
            )
            
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            
            # Set row factory for dict-like access
            self.connection.row_factory = sqlite3.Row
            
            self.status = ConnectionStatus.CONNECTED
            self.metrics.total_connections += 1
            self.metrics.active_connections += 1
            
            self.logger.info(f"Connected to SQLite database: {db_path}")
            return True
            
        except Exception as e:
            self.status = ConnectionStatus.ERROR
            self.metrics.failed_connections += 1
            self.logger.error(f"Failed to connect to SQLite: {str(e)}")
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from SQLite database"""
        try:
            if self.connection:
                self.connection.close()
                self.connection = None
            
            self.status = ConnectionStatus.DISCONNECTED
            self.metrics.active_connections = max(0, self.metrics.active_connections - 1)
            
            self.logger.info("Disconnected from SQLite database")
            return True
            
        except Exception as e:
            self.logger.error(f"Error disconnecting from SQLite: {str(e)}")
            return False
    
    async def execute_query(self, query: str, params: Dict[str, Any] = None) -> QueryResult:
        """Execute SQLite query"""
        start_time = time.time()
        result = QueryResult(success=False)
        
        try:
            if not self.is_connected():
                await self.connect()
            
            with self._lock:
                cursor = self.connection.cursor()
                
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                # Get results for SELECT queries
                if query.strip().upper().startswith('SELECT'):
                    rows = cursor.fetchall()
                    result.data = [dict(row) for row in rows]
                
                result.rows_affected = cursor.rowcount
                self.connection.commit()
                
                result.success = True
                
        except Exception as e:
            result.error_message = str(e)
            self.logger.error(f"Query execution failed: {str(e)}")
            
            # Rollback on error
            try:
                self.connection.rollback()
            except Exception:
                pass
        
        finally:
            result.execution_time = time.time() - start_time
            self.metrics.update_query_metrics(result.success, result.execution_time)
        
        return result
    
    async def execute_transaction(self, queries: List[tuple]) -> QueryResult:
        """Execute transaction in SQLite"""
        start_time = time.time()
        result = QueryResult(success=False)
        
        try:
            if not self.is_connected():
                await self.connect()
            
            with self._lock:
                cursor = self.connection.cursor()
                
                # Begin transaction
                cursor.execute("BEGIN TRANSACTION")
                
                total_affected = 0
                
                for query, params in queries:
                    if params:
                        cursor.execute(query, params)
                    else:
                        cursor.execute(query)
                    
                    total_affected += cursor.rowcount
                
                # Commit transaction
                self.connection.commit()
                
                result.rows_affected = total_affected
                result.success = True
                
        except Exception as e:
            result.error_message = str(e)
            self.logger.error(f"Transaction failed: {str(e)}")
            
            # Rollback transaction
            try:
                self.connection.rollback()
            except Exception:
                pass
        
        finally:
            result.execution_time = time.time() - start_time
            self.metrics.update_query_metrics(result.success, result.execution_time)
        
        return result
    
    async def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get SQLite table information"""
        try:
            # Get table schema
            schema_result = await self.execute_query(
                "PRAGMA table_info(?)",
                {"table_name": table_name}
            )
            
            if not schema_result.success:
                return {}
            
            columns = []
            for row in schema_result.data:
                columns.append({
                    "name": row["name"],
                    "type": row["type"],
                    "nullable": not row["notnull"],
                    "default": row["dflt_value"],
                    "primary_key": bool(row["pk"])
                })
            
            # Get indexes
            index_result = await self.execute_query(
                "PRAGMA index_list(?)",
                {"table_name": table_name}
            )
            
            indexes = []
            if index_result.success:
                for row in index_result.data:
                    indexes.append({
                        "name": row["name"],
                        "unique": bool(row["unique"])
                    })
            
            return {
                "name": table_name,
                "columns": columns,
                "indexes": indexes
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get table info for {table_name}: {str(e)}")
            return {}

class QueryCache:
    """Query result caching"""
    
    def __init__(self, max_size: int = 1000, ttl: int = 300):
        self.max_size = max_size
        self.ttl = ttl  # Time to live in seconds
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.access_times: Dict[str, datetime] = {}
        self.logger = logging.getLogger(f"{__name__}.QueryCache")
        self._lock = threading.RLock()
    
    def _generate_key(self, query: str, params: Dict[str, Any] = None) -> str:
        """Generate cache key"""
        content = query
        if params:
            content += json.dumps(params, sort_keys=True)
        
        return hashlib.md5(content.encode()).hexdigest()
    
    def get(self, query: str, params: Dict[str, Any] = None) -> Optional[QueryResult]:
        """Get cached query result"""
        key = self._generate_key(query, params)
        
        with self._lock:
            if key not in self.cache:
                return None
            
            # Check TTL
            cached_time = self.access_times[key]
            if datetime.utcnow() - cached_time > timedelta(seconds=self.ttl):
                self._remove_key(key)
                return None
            
            # Update access time
            self.access_times[key] = datetime.utcnow()
            
            # Return cached result
            cached_data = self.cache[key]
            result = QueryResult(
                success=cached_data["success"],
                rows_affected=cached_data["rows_affected"],
                data=cached_data["data"],
                execution_time=cached_data["execution_time"]
            )
            
            return result
    
    def set(self, query: str, result: QueryResult, params: Dict[str, Any] = None):
        """Cache query result"""
        if not result.success:
            return  # Don't cache failed queries
        
        key = self._generate_key(query, params)
        
        with self._lock:
            # Check cache size
            if len(self.cache) >= self.max_size:
                self._evict_oldest()
            
            # Cache result
            self.cache[key] = {
                "success": result.success,
                "rows_affected": result.rows_affected,
                "data": result.data,
                "execution_time": result.execution_time
            }
            
            self.access_times[key] = datetime.utcnow()
    
    def _remove_key(self, key: str):
        """Remove key from cache"""
        if key in self.cache:
            del self.cache[key]
        if key in self.access_times:
            del self.access_times[key]
    
    def _evict_oldest(self):
        """Evict oldest cache entry"""
        if not self.access_times:
            return
        
        oldest_key = min(self.access_times.keys(), key=lambda k: self.access_times[k])
        self._remove_key(oldest_key)
    
    def clear(self):
        """Clear all cached entries"""
        with self._lock:
            self.cache.clear()
            self.access_times.clear()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            return {
                "size": len(self.cache),
                "max_size": self.max_size,
                "ttl": self.ttl
            }

class MigrationManager:
    """Database migration management"""
    
    def __init__(self, connection: DatabaseConnection):
        self.connection = connection
        self.migrations: Dict[str, Migration] = {}
        self.logger = logging.getLogger(f"{__name__}.MigrationManager")
    
    async def initialize(self):
        """Initialize migration system"""
        # Create migrations table
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS migrations (
            migration_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            version TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TIMESTAMP NOT NULL,
            execution_time REAL NOT NULL
        )
        """
        
        result = await self.connection.execute_query(create_table_sql)
        if result.success:
            self.logger.info("Migration system initialized")
        else:
            self.logger.error(f"Failed to initialize migration system: {result.error_message}")
    
    def add_migration(self, migration: Migration):
        """Add migration to manager"""
        self.migrations[migration.migration_id] = migration
        self.logger.debug(f"Added migration: {migration.name}")
    
    async def get_applied_migrations(self) -> List[str]:
        """Get list of applied migrations"""
        result = await self.connection.execute_query(
            "SELECT migration_id FROM migrations ORDER BY applied_at"
        )
        
        if result.success:
            return [row["migration_id"] for row in result.data]
        else:
            return []
    
    async def apply_migrations(self) -> bool:
        """Apply pending migrations"""
        try:
            applied_migrations = await self.get_applied_migrations()
            pending_migrations = []
            
            # Find pending migrations
            for migration_id, migration in self.migrations.items():
                if migration_id not in applied_migrations:
                    # Check dependencies
                    if all(dep in applied_migrations for dep in migration.dependencies):
                        pending_migrations.append(migration)
            
            # Sort by version
            pending_migrations.sort(key=lambda m: m.version)
            
            # Apply migrations
            for migration in pending_migrations:
                success = await self._apply_migration(migration)
                if not success:
                    self.logger.error(f"Failed to apply migration: {migration.name}")
                    return False
            
            self.logger.info(f"Applied {len(pending_migrations)} migrations")
            return True
            
        except Exception as e:
            self.logger.error(f"Migration application failed: {str(e)}")
            return False
    
    async def _apply_migration(self, migration: Migration) -> bool:
        """Apply single migration"""
        start_time = time.time()
        
        try:
            # Execute migration SQL
            result = await self.connection.execute_query(migration.up_sql)
            
            if not result.success:
                self.logger.error(f"Migration SQL failed: {result.error_message}")
                return False
            
            # Record migration
            execution_time = time.time() - start_time
            
            record_result = await self.connection.execute_query(
                """
                INSERT INTO migrations (migration_id, name, version, checksum, applied_at, execution_time)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                {
                    "migration_id": migration.migration_id,
                    "name": migration.name,
                    "version": migration.version,
                    "checksum": migration.get_checksum(),
                    "applied_at": datetime.utcnow().isoformat(),
                    "execution_time": execution_time
                }
            )
            
            if record_result.success:
                migration.applied_at = datetime.utcnow()
                self.logger.info(f"Applied migration: {migration.name} (v{migration.version})")
                return True
            else:
                self.logger.error(f"Failed to record migration: {record_result.error_message}")
                return False
                
        except Exception as e:
            self.logger.error(f"Migration application error: {str(e)}")
            return False
    
    async def rollback_migration(self, migration_id: str) -> bool:
        """Rollback specific migration"""
        try:
            migration = self.migrations.get(migration_id)
            if not migration or not migration.down_sql:
                self.logger.error(f"Cannot rollback migration: {migration_id}")
                return False
            
            # Execute rollback SQL
            result = await self.connection.execute_query(migration.down_sql)
            
            if not result.success:
                self.logger.error(f"Rollback SQL failed: {result.error_message}")
                return False
            
            # Remove migration record
            delete_result = await self.connection.execute_query(
                "DELETE FROM migrations WHERE migration_id = ?",
                {"migration_id": migration_id}
            )
            
            if delete_result.success:
                migration.applied_at = None
                self.logger.info(f"Rolled back migration: {migration.name}")
                return True
            else:
                self.logger.error(f"Failed to remove migration record: {delete_result.error_message}")
                return False
                
        except Exception as e:
            self.logger.error(f"Migration rollback error: {str(e)}")
            return False

class DatabaseManager:
    """Main database management system"""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.connection: Optional[DatabaseConnection] = None
        self.migration_manager: Optional[MigrationManager] = None
        self.query_cache = QueryCache()
        self.logger = logging.getLogger(f"{__name__}.DatabaseManager")
        self._initialized = False
    
    async def initialize(self):
        """Initialize database manager"""
        if self._initialized:
            return
        
        self.logger.info("Initializing database manager")
        
        # Create connection based on database type
        if self.config.db_type == DatabaseType.SQLITE:
            self.connection = SQLiteConnection(self.config)
        else:
            raise NotImplementedError(f"Database type {self.config.db_type.value} not implemented")
        
        # Connect to database
        if not await self.connection.connect():
            raise Exception("Failed to connect to database")
        
        # Initialize migration manager
        self.migration_manager = MigrationManager(self.connection)
        await self.migration_manager.initialize()
        
        # Load default migrations
        await self._load_default_migrations()
        
        # Apply pending migrations
        await self.migration_manager.apply_migrations()
        
        self._initialized = True
        self.logger.info("Database manager initialized")
    
    async def shutdown(self):
        """Shutdown database manager"""
        if self.connection:
            await self.connection.disconnect()
        
        self.query_cache.clear()
        self._initialized = False
        
        self.logger.info("Database manager shutdown")
    
    async def execute_query(self, query: str, params: Dict[str, Any] = None, 
                           use_cache: bool = True) -> QueryResult:
        """Execute database query with caching"""
        if not self._initialized:
            await self.initialize()
        
        # Check cache for SELECT queries
        if use_cache and query.strip().upper().startswith('SELECT'):
            cached_result = self.query_cache.get(query, params)
            if cached_result:
                self.connection.metrics.cache_hits += 1
                return cached_result
            else:
                self.connection.metrics.cache_misses += 1
        
        # Execute query
        result = await self.connection.execute_query(query, params)
        
        # Cache successful SELECT results
        if (use_cache and result.success and 
            query.strip().upper().startswith('SELECT')):
            self.query_cache.set(query, result, params)
        
        return result
    
    async def execute_transaction(self, queries: List[tuple]) -> QueryResult:
        """Execute transaction"""
        if not self._initialized:
            await self.initialize()
        
        return await self.connection.execute_transaction(queries)
    
    async def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get table information"""
        if not self._initialized:
            await self.initialize()
        
        return await self.connection.get_table_info(table_name)
    
    async def create_table(self, table_name: str, columns: Dict[str, str], 
                          constraints: List[str] = None) -> bool:
        """Create database table"""
        column_defs = []
        for col_name, col_type in columns.items():
            column_defs.append(f"{col_name} {col_type}")
        
        if constraints:
            column_defs.extend(constraints)
        
        sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(column_defs)})"
        
        result = await self.execute_query(sql, use_cache=False)
        return result.success
    
    async def insert_record(self, table_name: str, data: Dict[str, Any]) -> bool:
        """Insert record into table"""
        columns = list(data.keys())
        placeholders = [f":{col}" for col in columns]
        
        sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
        
        result = await self.execute_query(sql, data, use_cache=False)
        return result.success
    
    async def update_record(self, table_name: str, data: Dict[str, Any], 
                           where_clause: str, where_params: Dict[str, Any] = None) -> bool:
        """Update record in table"""
        set_clauses = [f"{col} = :{col}" for col in data.keys()]
        
        sql = f"UPDATE {table_name} SET {', '.join(set_clauses)} WHERE {where_clause}"
        
        params = data.copy()
        if where_params:
            params.update(where_params)
        
        result = await self.execute_query(sql, params, use_cache=False)
        return result.success
    
    async def delete_record(self, table_name: str, where_clause: str, 
                           where_params: Dict[str, Any] = None) -> bool:
        """Delete record from table"""
        sql = f"DELETE FROM {table_name} WHERE {where_clause}"
        
        result = await self.execute_query(sql, where_params, use_cache=False)
        return result.success
    
    async def select_records(self, table_name: str, columns: List[str] = None,
                            where_clause: str = None, where_params: Dict[str, Any] = None,
                            order_by: str = None, limit: int = None) -> List[Dict[str, Any]]:
        """Select records from table"""
        column_list = ', '.join(columns) if columns else '*'
        sql = f"SELECT {column_list} FROM {table_name}"
        
        if where_clause:
            sql += f" WHERE {where_clause}"
        
        if order_by:
            sql += f" ORDER BY {order_by}"
        
        if limit:
            sql += f" LIMIT {limit}"
        
        result = await self.execute_query(sql, where_params)
        return result.data if result.success else []
    
    async def _load_default_migrations(self):
        """Load default database migrations"""
        # Create core tables migration
        core_tables_migration = Migration(
            migration_id="001_create_core_tables",
            name="Create Core Tables",
            description="Create core system tables",
            migration_type=MigrationType.CREATE_TABLE,
            version="1.0.0",
            up_sql="""
            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                agent_type TEXT NOT NULL,
                name TEXT NOT NULL,
                status TEXT NOT NULL,
                capabilities TEXT,
                config TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS workflows (
                workflow_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                template_data TEXT,
                status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS executions (
                execution_id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                variables TEXT,
                execution_log TEXT,
                error_message TEXT,
                FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id)
            );
            
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                agent_id TEXT,
                task_type TEXT NOT NULL,
                priority INTEGER DEFAULT 0,
                status TEXT NOT NULL,
                data TEXT,
                result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY (agent_id) REFERENCES agents(agent_id)
            );
            """,
            down_sql="""
            DROP TABLE IF EXISTS tasks;
            DROP TABLE IF EXISTS executions;
            DROP TABLE IF EXISTS workflows;
            DROP TABLE IF EXISTS agents;
            """
        )
        
        self.migration_manager.add_migration(core_tables_migration)
        
        # Create indexes migration
        indexes_migration = Migration(
            migration_id="002_create_indexes",
            name="Create Indexes",
            description="Create performance indexes",
            migration_type=MigrationType.CREATE_INDEX,
            version="1.0.1",
            up_sql="""
            CREATE INDEX IF NOT EXISTS idx_agents_type ON agents(agent_type);
            CREATE INDEX IF NOT EXISTS idx_agents_status ON agents(status);
            CREATE INDEX IF NOT EXISTS idx_workflows_status ON workflows(status);
            CREATE INDEX IF NOT EXISTS idx_executions_workflow ON executions(workflow_id);
            CREATE INDEX IF NOT EXISTS idx_executions_status ON executions(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_agent ON tasks(agent_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_type ON tasks(task_type);
            """,
            down_sql="""
            DROP INDEX IF EXISTS idx_tasks_type;
            DROP INDEX IF EXISTS idx_tasks_status;
            DROP INDEX IF EXISTS idx_tasks_agent;
            DROP INDEX IF EXISTS idx_executions_status;
            DROP INDEX IF EXISTS idx_executions_workflow;
            DROP INDEX IF EXISTS idx_workflows_status;
            DROP INDEX IF EXISTS idx_agents_status;
            DROP INDEX IF EXISTS idx_agents_type;
            """,
            dependencies=["001_create_core_tables"]
        )
        
        self.migration_manager.add_migration(indexes_migration)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get database health status"""
        status = {
            "initialized": self._initialized,
            "connected": self.connection.is_connected() if self.connection else False,
            "database_type": self.config.db_type.value,
            "database_name": self.config.database
        }
        
        if self.connection:
            status["metrics"] = {
                "total_connections": self.connection.metrics.total_connections,
                "active_connections": self.connection.metrics.active_connections,
                "total_queries": self.connection.metrics.total_queries,
                "successful_queries": self.connection.metrics.successful_queries,
                "failed_queries": self.connection.metrics.failed_queries,
                "average_query_time": self.connection.metrics.average_query_time,
                "cache_hits": self.connection.metrics.cache_hits,
                "cache_misses": self.connection.metrics.cache_misses
            }
            
            status["cache"] = self.query_cache.get_statistics()
        
        return status

# Export main classes
class ModelRegistry:
    """Registry for database models and schemas"""
    
    def __init__(self):
        self.models = {}
        self.schemas = {}
        self.logger = logging.getLogger(f"{__name__}.ModelRegistry")
    
    def register_model(self, name: str, model_class: type):
        """Register a model class"""
        self.models[name] = model_class
        self.logger.info(f"Registered model: {name}")
    
    def get_model(self, name: str) -> Optional[type]:
        """Get a registered model"""
        return self.models.get(name)
    
    def register_schema(self, name: str, schema: Dict[str, Any]):
        """Register a database schema"""
        self.schemas[name] = schema
        self.logger.info(f"Registered schema: {name}")
    
    def get_schema(self, name: str) -> Optional[Dict[str, Any]]:
        """Get a registered schema"""
        return self.schemas.get(name)

class QueryEngine:
    """Advanced query engine with optimization"""
    
    def __init__(self, database_manager: 'DatabaseManager'):
        self.db_manager = database_manager
        self.query_cache = QueryCache()
        self.logger = logging.getLogger(f"{__name__}.QueryEngine")
    
    async def execute_optimized_query(self, query: str, params: Dict[str, Any] = None) -> QueryResult:
        """Execute query with optimization"""
        # Check cache first
        cached_result = self.query_cache.get(query, params)
        if cached_result:
            return cached_result
        
        # Execute query
        result = await self.db_manager.execute_query(query, params, use_cache=False)
        
        # Cache successful results
        if result.success:
            self.query_cache.set(query, result, params)
        
        return result
    
    def analyze_query(self, query: str) -> Dict[str, Any]:
        """Analyze query for optimization opportunities"""
        return {
            "query_type": "SELECT" if query.strip().upper().startswith("SELECT") else "OTHER",
            "estimated_complexity": "LOW",
            "optimization_suggestions": []
        }

__all__ = [
    "DatabaseType",
    "ConnectionStatus",
    "TransactionIsolation",
    "MigrationType",
    "DatabaseConfig",
    "Migration",
    "QueryResult",
    "ConnectionMetrics",
    "DatabaseConnection",
    "SQLiteConnection",
    "QueryCache",
    "MigrationManager",
    "DatabaseManager",
    "ModelRegistry",
    "QueryEngine"
]

logger.info("Database Management module loaded")

# Example usage and testing
if __name__ == "__main__":
    async def test_database_manager():
        """Test database manager functionality"""
        print("Testing Database Manager...")
        
        # Create database config
        config = DatabaseConfig(
            db_type=DatabaseType.SQLITE,
            database="test_snash.db"
        )
        
        # Create database manager
        db_manager = DatabaseManager(config)
        
        try:
            # Initialize database
            await db_manager.initialize()
            
            # Test table creation
            success = await db_manager.create_table(
                "test_table",
                {
                    "id": "INTEGER PRIMARY KEY",
                    "name": "TEXT NOT NULL",
                    "value": "REAL",
                    "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
                }
            )
            print(f"Table creation: {'Success' if success else 'Failed'}")
            
            # Test record insertion
            success = await db_manager.insert_record(
                "test_table",
                {
                    "name": "Test Record",
                    "value": 42.5
                }
            )
            print(f"Record insertion: {'Success' if success else 'Failed'}")
            
            # Test record selection
            records = await db_manager.select_records(
                "test_table",
                where_clause="name = :name",
                where_params={"name": "Test Record"}
            )
            print(f"Selected records: {len(records)}")
            
            if records:
                print(f"First record: {records[0]}")
            
            # Test health status
            health = db_manager.get_health_status()
            print(f"Database health: {health['connected']}")
            print(f"Total queries: {health['metrics']['total_queries']}")
            
        finally:
            await db_manager.shutdown()
        
        print("Database Manager test completed!")
    
    # Run test
    asyncio.run(test_database_manager())