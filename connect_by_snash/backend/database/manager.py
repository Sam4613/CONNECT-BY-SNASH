# -*- coding: utf-8 -*-
"""
Connect by Snash - Database Manager

Database management system for the Connect by Snash platform:
- SQLAlchemy engine and session management
- Connection pooling and optimization
- Migration support
- Health monitoring
- Backup and recovery utilities

Author: Snash World Team
Version: 1.0.0
"""

import logging
import time
from contextlib import contextmanager
from typing import Optional, Dict, Any, List, Generator
from sqlalchemy import (
    create_engine, text, inspect, MetaData, Table,
    event, pool, exc as sqlalchemy_exc
)
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import QueuePool
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
import redis
import json
from datetime import datetime, timedelta

from .models import Base, User, Workflow, Agent, AuditLog
from ..monitoring.metrics import MetricsCollector

logger = logging.getLogger(__name__)

class DatabaseManager:
    """
    Advanced database manager with connection pooling, health monitoring,
    and performance optimization for the Connect by Snash platform.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.engine = None
        self.session_factory = None
        self.scoped_session = None
        self.redis_client = None
        self.metrics = MetricsCollector()
        self._health_status = {'status': 'unknown', 'last_check': None}
        
        # Connection pool settings
        self.pool_settings = {
            'poolclass': QueuePool,
            'pool_size': config.get('pool_size', 20),
            'max_overflow': config.get('max_overflow', 30),
            'pool_timeout': config.get('pool_timeout', 30),
            'pool_recycle': config.get('pool_recycle', 3600),
            'pool_pre_ping': True
        }
        
        self._initialize_database()
        self._setup_event_listeners()
        
    def _initialize_database(self):
        """Initialize database engine and session factory"""
        try:
            # Create database engine
            database_url = self._build_database_url()
            
            self.engine = create_engine(
                database_url,
                echo=self.config.get('echo', False),
                **self.pool_settings
            )
            
            # Create session factory
            self.session_factory = sessionmaker(
                bind=self.engine,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False
            )
            
            # Create scoped session for thread safety
            self.scoped_session = scoped_session(self.session_factory)
            
            # Initialize Redis for caching
            if self.config.get('redis_enabled', True):
                self._initialize_redis()
            
            # Test connection
            self._test_connection()
            
            logger.info("Database manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    def _build_database_url(self) -> str:
        """Build database URL from configuration"""
        db_config = self.config['database']
        
        if db_config['type'] == 'postgresql':
            return (
                f"postgresql://{db_config['username']}:{db_config['password']}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
            )
        elif db_config['type'] == 'sqlite':
            return f"sqlite:///{db_config['path']}"
        elif db_config['type'] == 'mysql':
            return (
                f"mysql+pymysql://{db_config['username']}:{db_config['password']}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
            )
        else:
            raise ValueError(f"Unsupported database type: {db_config['type']}")
    
    def _initialize_redis(self):
        """Initialize Redis client for caching"""
        try:
            redis_config = self.config.get('redis', {})
            self.redis_client = redis.Redis(
                host=redis_config.get('host', 'localhost'),
                port=redis_config.get('port', 6379),
                db=redis_config.get('db', 0),
                password=redis_config.get('password'),
                decode_responses=True,
                socket_timeout=redis_config.get('timeout', 5)
            )
            
            # Test Redis connection
            self.redis_client.ping()
            logger.info("Redis cache initialized successfully")
            
        except Exception as e:
            logger.warning(f"Redis initialization failed: {e}")
            self.redis_client = None
    
    def _setup_event_listeners(self):
        """Setup SQLAlchemy event listeners for monitoring"""
        
        @event.listens_for(self.engine, "connect")
        def receive_connect(dbapi_connection, connection_record):
            """Handle new database connections"""
            self.metrics.increment('database.connections.created')
            logger.debug("New database connection established")
        
        @event.listens_for(self.engine, "checkout")
        def receive_checkout(dbapi_connection, connection_record, connection_proxy):
            """Handle connection checkout from pool"""
            self.metrics.increment('database.connections.checkout')
        
        @event.listens_for(self.engine, "checkin")
        def receive_checkin(dbapi_connection, connection_record):
            """Handle connection checkin to pool"""
            self.metrics.increment('database.connections.checkin')
        
        @event.listens_for(self.engine, "before_cursor_execute")
        def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            """Track query execution time"""
            context._query_start_time = time.time()
        
        @event.listens_for(self.engine, "after_cursor_execute")
        def receive_after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            """Record query execution metrics"""
            if hasattr(context, '_query_start_time'):
                duration = time.time() - context._query_start_time
                self.metrics.histogram('database.query.duration', duration)
                
                if duration > self.config.get('slow_query_threshold', 1.0):
                    logger.warning(f"Slow query detected: {duration:.3f}s - {statement[:100]}...")
    
    def _test_connection(self):
        """Test database connection"""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Database connection test successful")
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            raise
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Get database session with automatic cleanup"""
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()
    
    def get_scoped_session(self) -> Session:
        """Get thread-local scoped session"""
        return self.scoped_session()
    
    def remove_scoped_session(self):
        """Remove thread-local scoped session"""
        self.scoped_session.remove()
    
    def create_tables(self):
        """Create all database tables"""
        try:
            Base.metadata.create_all(self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            raise
    
    def drop_tables(self):
        """Drop all database tables"""
        try:
            Base.metadata.drop_all(self.engine)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.error(f"Failed to drop tables: {e}")
            raise
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get database health status"""
        try:
            start_time = time.time()
            
            # Test database connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            # Get connection pool status
            pool = self.engine.pool
            pool_status = {
                'size': pool.size(),
                'checked_in': pool.checkedin(),
                'checked_out': pool.checkedout(),
                'overflow': pool.overflow(),
                'invalid': pool.invalid()
            }
            
            # Test Redis if available
            redis_status = None
            if self.redis_client:
                try:
                    self.redis_client.ping()
                    redis_status = 'healthy'
                except:
                    redis_status = 'unhealthy'
            
            response_time = time.time() - start_time
            
            self._health_status = {
                'status': 'healthy',
                'response_time': response_time,
                'pool_status': pool_status,
                'redis_status': redis_status,
                'last_check': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            self._health_status = {
                'status': 'unhealthy',
                'error': str(e),
                'last_check': datetime.utcnow().isoformat()
            }
        
        return self._health_status
    
    def execute_raw_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """Execute raw SQL query"""
        try:
            with self.get_session() as session:
                result = session.execute(text(query), params or {})
                return [dict(row._mapping) for row in result]
        except Exception as e:
            logger.error(f"Raw query execution failed: {e}")
            raise
    
    def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get information about a specific table"""
        try:
            inspector = inspect(self.engine)
            
            if table_name not in inspector.get_table_names():
                raise ValueError(f"Table '{table_name}' does not exist")
            
            columns = inspector.get_columns(table_name)
            indexes = inspector.get_indexes(table_name)
            foreign_keys = inspector.get_foreign_keys(table_name)
            
            return {
                'name': table_name,
                'columns': columns,
                'indexes': indexes,
                'foreign_keys': foreign_keys
            }
        except Exception as e:
            logger.error(f"Failed to get table info: {e}")
            raise
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            with self.get_session() as session:
                stats = {}
                
                # Get table row counts
                for table_name in ['users', 'workflows', 'agents', 'conversations', 'messages']:
                    try:
                        result = session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                        stats[f'{table_name}_count'] = result.scalar()
                    except:
                        stats[f'{table_name}_count'] = 0
                
                # Get database size (PostgreSQL specific)
                if self.config['database']['type'] == 'postgresql':
                    try:
                        db_name = self.config['database']['name']
                        result = session.execute(text(
                            f"SELECT pg_size_pretty(pg_database_size('{db_name}'))"
                        ))
                        stats['database_size'] = result.scalar()
                    except:
                        stats['database_size'] = 'unknown'
                
                return stats
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {}
    
    # Cache operations
    def cache_set(self, key: str, value: Any, ttl: int = 3600) -> bool:
        """Set cache value with TTL"""
        if not self.redis_client:
            return False
        
        try:
            serialized_value = json.dumps(value, default=str)
            return self.redis_client.setex(key, ttl, serialized_value)
        except Exception as e:
            logger.error(f"Cache set failed: {e}")
            return False
    
    def cache_get(self, key: str) -> Optional[Any]:
        """Get cache value"""
        if not self.redis_client:
            return None
        
        try:
            value = self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Cache get failed: {e}")
            return None
    
    def cache_delete(self, key: str) -> bool:
        """Delete cache value"""
        if not self.redis_client:
            return False
        
        try:
            return bool(self.redis_client.delete(key))
        except Exception as e:
            logger.error(f"Cache delete failed: {e}")
            return False
    
    def cache_clear_pattern(self, pattern: str) -> int:
        """Clear cache keys matching pattern"""
        if not self.redis_client:
            return 0
        
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Cache clear pattern failed: {e}")
            return 0
    
    # Migration operations
    def run_migrations(self, alembic_config_path: str = 'alembic.ini'):
        """Run database migrations"""
        try:
            alembic_cfg = Config(alembic_config_path)
            command.upgrade(alembic_cfg, 'head')
            logger.info("Database migrations completed successfully")
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            raise
    
    def get_migration_status(self, alembic_config_path: str = 'alembic.ini') -> Dict[str, Any]:
        """Get current migration status"""
        try:
            alembic_cfg = Config(alembic_config_path)
            script_dir = ScriptDirectory.from_config(alembic_cfg)
            
            with self.engine.connect() as conn:
                context = MigrationContext.configure(conn)
                current_rev = context.get_current_revision()
                head_rev = script_dir.get_current_head()
                
                return {
                    'current_revision': current_rev,
                    'head_revision': head_rev,
                    'is_up_to_date': current_rev == head_rev
                }
        except Exception as e:
            logger.error(f"Failed to get migration status: {e}")
            return {'error': str(e)}
    
    # Backup operations
    def create_backup(self, backup_path: str) -> bool:
        """Create database backup"""
        try:
            db_config = self.config['database']
            
            if db_config['type'] == 'postgresql':
                import subprocess
                cmd = [
                    'pg_dump',
                    f"--host={db_config['host']}",
                    f"--port={db_config['port']}",
                    f"--username={db_config['username']}",
                    f"--dbname={db_config['name']}",
                    f"--file={backup_path}",
                    '--verbose'
                ]
                
                env = {'PGPASSWORD': db_config['password']}
                result = subprocess.run(cmd, env=env, capture_output=True, text=True)
                
                if result.returncode == 0:
                    logger.info(f"Database backup created: {backup_path}")
                    return True
                else:
                    logger.error(f"Backup failed: {result.stderr}")
                    return False
            
            else:
                logger.warning(f"Backup not implemented for {db_config['type']}")
                return False
                
        except Exception as e:
            logger.error(f"Backup creation failed: {e}")
            return False
    
    def close(self):
        """Close database connections and cleanup"""
        try:
            if self.scoped_session:
                self.scoped_session.remove()
            
            if self.engine:
                self.engine.dispose()
            
            if self.redis_client:
                self.redis_client.close()
            
            logger.info("Database manager closed successfully")
            
        except Exception as e:
            logger.error(f"Error closing database manager: {e}")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

# Singleton instance
_db_manager = None

def get_database_manager(config: Optional[Dict[str, Any]] = None) -> DatabaseManager:
    """Get singleton database manager instance"""
    global _db_manager
    
    if _db_manager is None and config:
        _db_manager = DatabaseManager(config)
    
    return _db_manager

def close_database_manager():
    """Close singleton database manager"""
    global _db_manager
    
    if _db_manager:
        _db_manager.close()
        _db_manager = None