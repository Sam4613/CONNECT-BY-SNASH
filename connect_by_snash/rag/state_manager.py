# -*- coding: utf-8 -*-
"""
Connect by Snash - Advanced State Manager

Comprehensive state management system providing:
- Multi-level state persistence (session, user, global, domain)
- State versioning and rollback capabilities
- Distributed state synchronization
- State compression and optimization
- Real-time state monitoring
- State migration and backup
- Context-aware state management
- Performance optimization

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import json
import pickle
import gzip
import hashlib
import os
import time
import threading
from typing import Dict, List, Optional, Any, Union, Tuple, Callable, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict, deque
from abc import ABC, abstractmethod
import uuid
import weakref

# Database imports
try:
    import sqlite3
    SQLITE_AVAILABLE = True
except ImportError:
    SQLITE_AVAILABLE = False

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

try:
    import pymongo
    MONGODB_AVAILABLE = True
except ImportError:
    MONGODB_AVAILABLE = False

logger = logging.getLogger(__name__)

class StateScope(Enum):
    """State scope levels"""
    SESSION = "session"  # Single session/conversation
    USER = "user"  # User-specific across sessions
    GLOBAL = "global"  # System-wide state
    DOMAIN = "domain"  # Domain/tenant specific
    TEMPORARY = "temporary"  # Short-lived state
    PERSISTENT = "persistent"  # Long-term persistent state

class StateType(Enum):
    """Types of state data"""
    CONTEXT = "context"  # Conversation context
    MEMORY = "memory"  # Long-term memory
    PREFERENCES = "preferences"  # User preferences
    WORKFLOW = "workflow"  # Workflow state
    CACHE = "cache"  # Cached data
    METRICS = "metrics"  # Performance metrics
    CONFIG = "config"  # Configuration data
    CUSTOM = "custom"  # Custom state data

class StateOperation(Enum):
    """State operations for versioning"""
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    MERGE = "merge"
    ROLLBACK = "rollback"
    SNAPSHOT = "snapshot"

class CompressionType(Enum):
    """State compression types"""
    NONE = "none"
    GZIP = "gzip"
    PICKLE = "pickle"
    JSON = "json"
    CUSTOM = "custom"

@dataclass
class StateMetadata:
    """State entry metadata"""
    key: str
    scope: StateScope
    state_type: StateType
    created_at: datetime
    updated_at: datetime
    version: int = 1
    size_bytes: int = 0
    compression: CompressionType = CompressionType.NONE
    ttl: Optional[int] = None  # Time to live in seconds
    tags: Set[str] = field(default_factory=set)
    checksum: Optional[str] = None
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    owner: Optional[str] = None
    permissions: Dict[str, bool] = field(default_factory=dict)
    custom_metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class StateEntry:
    """Complete state entry with data and metadata"""
    metadata: StateMetadata
    data: Any
    compressed_data: Optional[bytes] = None
    
    def __post_init__(self):
        if self.compressed_data is None and self.data is not None:
            self.compressed_data = self._compress_data()
    
    def _compress_data(self) -> bytes:
        """Compress state data based on compression type"""
        try:
            if self.metadata.compression == CompressionType.NONE:
                return pickle.dumps(self.data)
            elif self.metadata.compression == CompressionType.GZIP:
                return gzip.compress(pickle.dumps(self.data))
            elif self.metadata.compression == CompressionType.PICKLE:
                return pickle.dumps(self.data)
            elif self.metadata.compression == CompressionType.JSON:
                return json.dumps(self.data, default=str).encode('utf-8')
            else:
                return pickle.dumps(self.data)
        except Exception:
            return pickle.dumps(self.data)
    
    def decompress_data(self) -> Any:
        """Decompress state data"""
        try:
            if self.compressed_data is None:
                return self.data
            
            if self.metadata.compression == CompressionType.NONE:
                return pickle.loads(self.compressed_data)
            elif self.metadata.compression == CompressionType.GZIP:
                return pickle.loads(gzip.decompress(self.compressed_data))
            elif self.metadata.compression == CompressionType.PICKLE:
                return pickle.loads(self.compressed_data)
            elif self.metadata.compression == CompressionType.JSON:
                return json.loads(self.compressed_data.decode('utf-8'))
            else:
                return pickle.loads(self.compressed_data)
        except Exception:
            return self.data

@dataclass
class StateVersion:
    """State version for rollback capabilities"""
    version: int
    operation: StateOperation
    timestamp: datetime
    data: Any
    metadata: StateMetadata
    previous_version: Optional[int] = None
    change_description: Optional[str] = None
    user_id: Optional[str] = None

@dataclass
class StateQuery:
    """Query parameters for state retrieval"""
    scope: Optional[StateScope] = None
    state_type: Optional[StateType] = None
    key_pattern: Optional[str] = None
    tags: Optional[Set[str]] = None
    owner: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    updated_after: Optional[datetime] = None
    updated_before: Optional[datetime] = None
    min_version: Optional[int] = None
    max_version: Optional[int] = None
    limit: Optional[int] = None
    offset: Optional[int] = None
    sort_by: Optional[str] = None
    sort_order: str = "asc"

@dataclass
class StateStats:
    """State management statistics"""
    total_entries: int = 0
    total_size_bytes: int = 0
    entries_by_scope: Dict[str, int] = field(default_factory=dict)
    entries_by_type: Dict[str, int] = field(default_factory=dict)
    compression_ratio: float = 0.0
    cache_hit_rate: float = 0.0
    avg_access_time: float = 0.0
    total_operations: int = 0
    operations_by_type: Dict[str, int] = field(default_factory=dict)
    memory_usage_mb: float = 0.0
    disk_usage_mb: float = 0.0
    active_sessions: int = 0
    expired_entries: int = 0

class StateBackend(ABC):
    """Abstract state storage backend"""
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the backend"""
        pass
    
    @abstractmethod
    async def store(self, entry: StateEntry) -> bool:
        """Store state entry"""
        pass
    
    @abstractmethod
    async def retrieve(self, key: str, scope: StateScope) -> Optional[StateEntry]:
        """Retrieve state entry"""
        pass
    
    @abstractmethod
    async def delete(self, key: str, scope: StateScope) -> bool:
        """Delete state entry"""
        pass
    
    @abstractmethod
    async def query(self, query: StateQuery) -> List[StateEntry]:
        """Query state entries"""
        pass
    
    @abstractmethod
    async def cleanup_expired(self) -> int:
        """Clean up expired entries"""
        pass
    
    @abstractmethod
    async def get_stats(self) -> StateStats:
        """Get backend statistics"""
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Shutdown the backend"""
        pass

class MemoryStateBackend(StateBackend):
    """In-memory state backend for fast access"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Storage
        self.storage: Dict[str, StateEntry] = {}
        self.versions: Dict[str, List[StateVersion]] = defaultdict(list)
        self.indexes: Dict[str, Set[str]] = defaultdict(set)
        
        # Cache and performance
        self.access_times: Dict[str, float] = {}
        self.access_counts: Dict[str, int] = defaultdict(int)
        
        # Thread safety
        self.lock = threading.RWLock() if hasattr(threading, 'RWLock') else threading.RLock()
        
        # Configuration
        self.max_entries = config.get('max_entries', 10000)
        self.max_versions_per_key = config.get('max_versions_per_key', 10)
        self.enable_compression = config.get('enable_compression', True)
        self.default_ttl = config.get('default_ttl', 3600)
    
    async def initialize(self) -> None:
        """Initialize memory backend"""
        self.logger.info("Memory state backend initialized")
    
    def _generate_storage_key(self, key: str, scope: StateScope) -> str:
        """Generate storage key"""
        return f"{scope.value}:{key}"
    
    def _is_expired(self, entry: StateEntry) -> bool:
        """Check if entry is expired"""
        if entry.metadata.ttl is None:
            return False
        
        age = (datetime.now() - entry.metadata.updated_at).total_seconds()
        return age > entry.metadata.ttl
    
    async def store(self, entry: StateEntry) -> bool:
        """Store state entry in memory"""
        try:
            storage_key = self._generate_storage_key(entry.metadata.key, entry.metadata.scope)
            
            with self.lock:
                # Check capacity
                if len(self.storage) >= self.max_entries and storage_key not in self.storage:
                    await self._evict_entries()
                
                # Store entry
                old_entry = self.storage.get(storage_key)
                entry.metadata.updated_at = datetime.now()
                
                if old_entry:
                    entry.metadata.version = old_entry.metadata.version + 1
                    # Store version history
                    version = StateVersion(
                        version=old_entry.metadata.version,
                        operation=StateOperation.UPDATE,
                        timestamp=old_entry.metadata.updated_at,
                        data=old_entry.decompress_data(),
                        metadata=old_entry.metadata
                    )
                    self.versions[storage_key].append(version)
                    
                    # Limit version history
                    if len(self.versions[storage_key]) > self.max_versions_per_key:
                        self.versions[storage_key] = self.versions[storage_key][-self.max_versions_per_key:]
                
                self.storage[storage_key] = entry
                
                # Update indexes
                self._update_indexes(storage_key, entry)
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to store state entry: {e}")
            return False
    
    async def retrieve(self, key: str, scope: StateScope) -> Optional[StateEntry]:
        """Retrieve state entry from memory"""
        try:
            storage_key = self._generate_storage_key(key, scope)
            
            with self.lock:
                entry = self.storage.get(storage_key)
                
                if entry is None:
                    return None
                
                # Check expiration
                if self._is_expired(entry):
                    del self.storage[storage_key]
                    self._remove_from_indexes(storage_key)
                    return None
                
                # Update access metadata
                entry.metadata.access_count += 1
                entry.metadata.last_accessed = datetime.now()
                self.access_times[storage_key] = time.time()
                self.access_counts[storage_key] += 1
                
                return entry
                
        except Exception as e:
            self.logger.error(f"Failed to retrieve state entry: {e}")
            return None
    
    async def delete(self, key: str, scope: StateScope) -> bool:
        """Delete state entry from memory"""
        try:
            storage_key = self._generate_storage_key(key, scope)
            
            with self.lock:
                if storage_key in self.storage:
                    entry = self.storage[storage_key]
                    
                    # Store deletion version
                    version = StateVersion(
                        version=entry.metadata.version,
                        operation=StateOperation.DELETE,
                        timestamp=datetime.now(),
                        data=entry.decompress_data(),
                        metadata=entry.metadata
                    )
                    self.versions[storage_key].append(version)
                    
                    # Remove from storage
                    del self.storage[storage_key]
                    self._remove_from_indexes(storage_key)
                    
                    return True
                
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to delete state entry: {e}")
            return False
    
    async def query(self, query: StateQuery) -> List[StateEntry]:
        """Query state entries from memory"""
        try:
            results = []
            
            with self.lock:
                for storage_key, entry in self.storage.items():
                    # Check expiration
                    if self._is_expired(entry):
                        continue
                    
                    # Apply filters
                    if not self._matches_query(entry, query):
                        continue
                    
                    results.append(entry)
                
                # Sort results
                if query.sort_by:
                    reverse = query.sort_order.lower() == 'desc'
                    results.sort(key=lambda x: getattr(x.metadata, query.sort_by, 0), reverse=reverse)
                
                # Apply pagination
                if query.offset:
                    results = results[query.offset:]
                if query.limit:
                    results = results[:query.limit]
                
                return results
                
        except Exception as e:
            self.logger.error(f"Failed to query state entries: {e}")
            return []
    
    def _matches_query(self, entry: StateEntry, query: StateQuery) -> bool:
        """Check if entry matches query criteria"""
        metadata = entry.metadata
        
        if query.scope and metadata.scope != query.scope:
            return False
        
        if query.state_type and metadata.state_type != query.state_type:
            return False
        
        if query.key_pattern and query.key_pattern not in metadata.key:
            return False
        
        if query.tags and not query.tags.intersection(metadata.tags):
            return False
        
        if query.owner and metadata.owner != query.owner:
            return False
        
        if query.created_after and metadata.created_at < query.created_after:
            return False
        
        if query.created_before and metadata.created_at > query.created_before:
            return False
        
        if query.updated_after and metadata.updated_at < query.updated_after:
            return False
        
        if query.updated_before and metadata.updated_at > query.updated_before:
            return False
        
        if query.min_version and metadata.version < query.min_version:
            return False
        
        if query.max_version and metadata.version > query.max_version:
            return False
        
        return True
    
    def _update_indexes(self, storage_key: str, entry: StateEntry) -> None:
        """Update search indexes"""
        metadata = entry.metadata
        
        # Scope index
        self.indexes[f"scope:{metadata.scope.value}"].add(storage_key)
        
        # Type index
        self.indexes[f"type:{metadata.state_type.value}"].add(storage_key)
        
        # Tag indexes
        for tag in metadata.tags:
            self.indexes[f"tag:{tag}"].add(storage_key)
        
        # Owner index
        if metadata.owner:
            self.indexes[f"owner:{metadata.owner}"].add(storage_key)
    
    def _remove_from_indexes(self, storage_key: str) -> None:
        """Remove entry from all indexes"""
        for index_set in self.indexes.values():
            index_set.discard(storage_key)
    
    async def _evict_entries(self) -> None:
        """Evict least recently used entries"""
        try:
            # Sort by last access time
            sorted_keys = sorted(
                self.storage.keys(),
                key=lambda k: self.access_times.get(k, 0)
            )
            
            # Remove oldest 10% of entries
            evict_count = max(1, len(sorted_keys) // 10)
            
            for key in sorted_keys[:evict_count]:
                if key in self.storage:
                    del self.storage[key]
                    self._remove_from_indexes(key)
                    self.access_times.pop(key, None)
                    self.access_counts.pop(key, None)
                    
        except Exception as e:
            self.logger.error(f"Failed to evict entries: {e}")
    
    async def cleanup_expired(self) -> int:
        """Clean up expired entries"""
        try:
            expired_keys = []
            
            with self.lock:
                for storage_key, entry in self.storage.items():
                    if self._is_expired(entry):
                        expired_keys.append(storage_key)
                
                for key in expired_keys:
                    del self.storage[key]
                    self._remove_from_indexes(key)
                    self.access_times.pop(key, None)
                    self.access_counts.pop(key, None)
            
            return len(expired_keys)
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup expired entries: {e}")
            return 0
    
    async def get_stats(self) -> StateStats:
        """Get memory backend statistics"""
        try:
            with self.lock:
                stats = StateStats()
                stats.total_entries = len(self.storage)
                
                # Calculate sizes and categorize
                for entry in self.storage.values():
                    stats.total_size_bytes += entry.metadata.size_bytes
                    
                    scope_key = entry.metadata.scope.value
                    stats.entries_by_scope[scope_key] = stats.entries_by_scope.get(scope_key, 0) + 1
                    
                    type_key = entry.metadata.state_type.value
                    stats.entries_by_type[type_key] = stats.entries_by_type.get(type_key, 0) + 1
                
                # Calculate averages
                if self.access_times:
                    stats.avg_access_time = sum(self.access_times.values()) / len(self.access_times)
                
                # Memory usage (approximate)
                stats.memory_usage_mb = stats.total_size_bytes / (1024 * 1024)
                
                return stats
                
        except Exception as e:
            self.logger.error(f"Failed to get stats: {e}")
            return StateStats()
    
    async def shutdown(self) -> None:
        """Shutdown memory backend"""
        try:
            with self.lock:
                self.storage.clear()
                self.versions.clear()
                self.indexes.clear()
                self.access_times.clear()
                self.access_counts.clear()
            
            self.logger.info("Memory state backend shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during memory backend shutdown: {e}")

class SQLiteStateBackend(StateBackend):
    """SQLite-based persistent state backend"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        self.db_path = config.get('db_path', 'state.db')
        self.connection = None
        self.lock = threading.RLock()
        
        # Configuration
        self.enable_wal = config.get('enable_wal', True)
        self.cache_size = config.get('cache_size', 10000)
        self.sync_mode = config.get('sync_mode', 'NORMAL')
    
    async def initialize(self) -> None:
        """Initialize SQLite backend"""
        try:
            if not SQLITE_AVAILABLE:
                raise ImportError("sqlite3 not available")
            
            # Create database directory
            os.makedirs(os.path.dirname(self.db_path) or '.', exist_ok=True)
            
            # Connect to database
            self.connection = sqlite3.connect(
                self.db_path,
                check_same_thread=False,
                timeout=30.0
            )
            
            # Configure SQLite
            cursor = self.connection.cursor()
            
            if self.enable_wal:
                cursor.execute("PRAGMA journal_mode=WAL")
            
            cursor.execute(f"PRAGMA cache_size={self.cache_size}")
            cursor.execute(f"PRAGMA synchronous={self.sync_mode}")
            cursor.execute("PRAGMA foreign_keys=ON")
            
            # Create tables
            await self._create_tables()
            
            self.logger.info(f"SQLite state backend initialized: {self.db_path}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize SQLite backend: {e}")
            raise
    
    async def _create_tables(self) -> None:
        """Create database tables"""
        cursor = self.connection.cursor()
        
        # Main state table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS state_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL,
                scope TEXT NOT NULL,
                state_type TEXT NOT NULL,
                data BLOB NOT NULL,
                metadata TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                ttl INTEGER,
                checksum TEXT,
                access_count INTEGER NOT NULL DEFAULT 0,
                last_accessed TIMESTAMP,
                owner TEXT,
                tags TEXT,
                UNIQUE(key, scope)
            )
        """)
        
        # Version history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS state_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL,
                scope TEXT NOT NULL,
                version INTEGER NOT NULL,
                operation TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                data BLOB NOT NULL,
                metadata TEXT NOT NULL,
                previous_version INTEGER,
                change_description TEXT,
                user_id TEXT
            )
        """)
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_state_key_scope ON state_entries(key, scope)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_state_scope ON state_entries(scope)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_state_type ON state_entries(state_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_state_updated ON state_entries(updated_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_state_owner ON state_entries(owner)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_version_key_scope ON state_versions(key, scope)")
        
        self.connection.commit()
    
    async def store(self, entry: StateEntry) -> bool:
        """Store state entry in SQLite"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                # Serialize metadata and data
                metadata_json = json.dumps(asdict(entry.metadata), default=str)
                data_blob = entry.compressed_data or entry._compress_data()
                tags_json = json.dumps(list(entry.metadata.tags))
                
                # Calculate size
                entry.metadata.size_bytes = len(data_blob)
                
                # Insert or update
                cursor.execute("""
                    INSERT OR REPLACE INTO state_entries (
                        key, scope, state_type, data, metadata, created_at, updated_at,
                        version, size_bytes, ttl, checksum, access_count, last_accessed,
                        owner, tags
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entry.metadata.key,
                    entry.metadata.scope.value,
                    entry.metadata.state_type.value,
                    data_blob,
                    metadata_json,
                    entry.metadata.created_at,
                    entry.metadata.updated_at,
                    entry.metadata.version,
                    entry.metadata.size_bytes,
                    entry.metadata.ttl,
                    entry.metadata.checksum,
                    entry.metadata.access_count,
                    entry.metadata.last_accessed,
                    entry.metadata.owner,
                    tags_json
                ))
                
                self.connection.commit()
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to store state entry in SQLite: {e}")
            return False
    
    async def retrieve(self, key: str, scope: StateScope) -> Optional[StateEntry]:
        """Retrieve state entry from SQLite"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                cursor.execute("""
                    SELECT data, metadata, access_count FROM state_entries
                    WHERE key = ? AND scope = ?
                """, (key, scope.value))
                
                row = cursor.fetchone()
                if not row:
                    return None
                
                data_blob, metadata_json, access_count = row
                
                # Deserialize metadata
                metadata_dict = json.loads(metadata_json)
                metadata_dict['scope'] = StateScope(metadata_dict['scope'])
                metadata_dict['state_type'] = StateType(metadata_dict['state_type'])
                metadata_dict['compression'] = CompressionType(metadata_dict['compression'])
                metadata_dict['created_at'] = datetime.fromisoformat(metadata_dict['created_at'])
                metadata_dict['updated_at'] = datetime.fromisoformat(metadata_dict['updated_at'])
                
                if metadata_dict.get('last_accessed'):
                    metadata_dict['last_accessed'] = datetime.fromisoformat(metadata_dict['last_accessed'])
                
                metadata_dict['tags'] = set(metadata_dict.get('tags', []))
                
                metadata = StateMetadata(**metadata_dict)
                
                # Check expiration
                if metadata.ttl:
                    age = (datetime.now() - metadata.updated_at).total_seconds()
                    if age > metadata.ttl:
                        await self.delete(key, scope)
                        return None
                
                # Create entry
                entry = StateEntry(
                    metadata=metadata,
                    data=None,
                    compressed_data=data_blob
                )
                
                # Update access count
                metadata.access_count += 1
                metadata.last_accessed = datetime.now()
                
                cursor.execute("""
                    UPDATE state_entries SET access_count = ?, last_accessed = ?
                    WHERE key = ? AND scope = ?
                """, (metadata.access_count, metadata.last_accessed, key, scope.value))
                
                self.connection.commit()
                
                return entry
                
        except Exception as e:
            self.logger.error(f"Failed to retrieve state entry from SQLite: {e}")
            return None
    
    async def delete(self, key: str, scope: StateScope) -> bool:
        """Delete state entry from SQLite"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                cursor.execute("""
                    DELETE FROM state_entries WHERE key = ? AND scope = ?
                """, (key, scope.value))
                
                deleted = cursor.rowcount > 0
                self.connection.commit()
                
                return deleted
                
        except Exception as e:
            self.logger.error(f"Failed to delete state entry from SQLite: {e}")
            return False
    
    async def query(self, query: StateQuery) -> List[StateEntry]:
        """Query state entries from SQLite"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                # Build query
                sql = "SELECT data, metadata FROM state_entries WHERE 1=1"
                params = []
                
                if query.scope:
                    sql += " AND scope = ?"
                    params.append(query.scope.value)
                
                if query.state_type:
                    sql += " AND state_type = ?"
                    params.append(query.state_type.value)
                
                if query.key_pattern:
                    sql += " AND key LIKE ?"
                    params.append(f"%{query.key_pattern}%")
                
                if query.owner:
                    sql += " AND owner = ?"
                    params.append(query.owner)
                
                if query.created_after:
                    sql += " AND created_at > ?"
                    params.append(query.created_after)
                
                if query.created_before:
                    sql += " AND created_at < ?"
                    params.append(query.created_before)
                
                if query.updated_after:
                    sql += " AND updated_at > ?"
                    params.append(query.updated_after)
                
                if query.updated_before:
                    sql += " AND updated_at < ?"
                    params.append(query.updated_before)
                
                if query.min_version:
                    sql += " AND version >= ?"
                    params.append(query.min_version)
                
                if query.max_version:
                    sql += " AND version <= ?"
                    params.append(query.max_version)
                
                # Add sorting
                if query.sort_by:
                    order = "DESC" if query.sort_order.lower() == "desc" else "ASC"
                    sql += f" ORDER BY {query.sort_by} {order}"
                
                # Add pagination
                if query.limit:
                    sql += " LIMIT ?"
                    params.append(query.limit)
                
                if query.offset:
                    sql += " OFFSET ?"
                    params.append(query.offset)
                
                cursor.execute(sql, params)
                rows = cursor.fetchall()
                
                results = []
                for data_blob, metadata_json in rows:
                    try:
                        # Deserialize metadata
                        metadata_dict = json.loads(metadata_json)
                        metadata_dict['scope'] = StateScope(metadata_dict['scope'])
                        metadata_dict['state_type'] = StateType(metadata_dict['state_type'])
                        metadata_dict['compression'] = CompressionType(metadata_dict['compression'])
                        metadata_dict['created_at'] = datetime.fromisoformat(metadata_dict['created_at'])
                        metadata_dict['updated_at'] = datetime.fromisoformat(metadata_dict['updated_at'])
                        
                        if metadata_dict.get('last_accessed'):
                            metadata_dict['last_accessed'] = datetime.fromisoformat(metadata_dict['last_accessed'])
                        
                        metadata_dict['tags'] = set(metadata_dict.get('tags', []))
                        
                        metadata = StateMetadata(**metadata_dict)
                        
                        # Create entry
                        entry = StateEntry(
                            metadata=metadata,
                            data=None,
                            compressed_data=data_blob
                        )
                        
                        results.append(entry)
                        
                    except Exception as e:
                        self.logger.error(f"Failed to deserialize entry: {e}")
                        continue
                
                return results
                
        except Exception as e:
            self.logger.error(f"Failed to query state entries from SQLite: {e}")
            return []
    
    async def cleanup_expired(self) -> int:
        """Clean up expired entries from SQLite"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                # Find expired entries
                cursor.execute("""
                    DELETE FROM state_entries
                    WHERE ttl IS NOT NULL
                    AND (julianday('now') - julianday(updated_at)) * 86400 > ttl
                """)
                
                deleted_count = cursor.rowcount
                self.connection.commit()
                
                return deleted_count
                
        except Exception as e:
            self.logger.error(f"Failed to cleanup expired entries from SQLite: {e}")
            return 0
    
    async def get_stats(self) -> StateStats:
        """Get SQLite backend statistics"""
        try:
            with self.lock:
                cursor = self.connection.cursor()
                
                stats = StateStats()
                
                # Total entries and size
                cursor.execute("SELECT COUNT(*), SUM(size_bytes) FROM state_entries")
                row = cursor.fetchone()
                stats.total_entries = row[0] or 0
                stats.total_size_bytes = row[1] or 0
                
                # Entries by scope
                cursor.execute("SELECT scope, COUNT(*) FROM state_entries GROUP BY scope")
                for scope, count in cursor.fetchall():
                    stats.entries_by_scope[scope] = count
                
                # Entries by type
                cursor.execute("SELECT state_type, COUNT(*) FROM state_entries GROUP BY state_type")
                for state_type, count in cursor.fetchall():
                    stats.entries_by_type[state_type] = count
                
                # Disk usage
                if os.path.exists(self.db_path):
                    stats.disk_usage_mb = os.path.getsize(self.db_path) / (1024 * 1024)
                
                return stats
                
        except Exception as e:
            self.logger.error(f"Failed to get SQLite stats: {e}")
            return StateStats()
    
    async def shutdown(self) -> None:
        """Shutdown SQLite backend"""
        try:
            if self.connection:
                self.connection.close()
                self.connection = None
            
            self.logger.info("SQLite state backend shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during SQLite backend shutdown: {e}")

class StateManager:
    """Advanced state manager with multi-backend support"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Backends
        self.backends: Dict[str, StateBackend] = {}
        self.primary_backend = None
        self.cache_backend = None
        
        # State observers
        self.observers: List[Callable] = []
        
        # Performance monitoring
        self.operation_times: deque = deque(maxlen=1000)
        self.operation_counts: Dict[str, int] = defaultdict(int)
        
        # Background tasks
        self.cleanup_task = None
        self.sync_task = None
        
        # Thread safety
        self.lock = threading.RLock()
        
        self.logger.info("State Manager initialized")
    
    async def initialize(self) -> None:
        """Initialize state manager"""
        try:
            # Initialize backends
            await self._initialize_backends()
            
            # Start background tasks
            await self._start_background_tasks()
            
            self.logger.info("State Manager initialization completed")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize State Manager: {e}")
            raise
    
    async def _initialize_backends(self) -> None:
        """Initialize storage backends"""
        backends_config = self.config.get('backends', {})
        
        for name, backend_config in backends_config.items():
            try:
                backend_type = backend_config.get('type', 'memory')
                
                if backend_type == 'memory':
                    backend = MemoryStateBackend(backend_config)
                elif backend_type == 'sqlite':
                    backend = SQLiteStateBackend(backend_config)
                else:
                    self.logger.error(f"Unknown backend type: {backend_type}")
                    continue
                
                await backend.initialize()
                self.backends[name] = backend
                
                # Set primary and cache backends
                if backend_config.get('primary', False):
                    self.primary_backend = backend
                
                if backend_config.get('cache', False):
                    self.cache_backend = backend
                
                self.logger.info(f"Initialized state backend: {name}")
                
            except Exception as e:
                self.logger.error(f"Failed to initialize backend {name}: {e}")
        
        # Set defaults if not specified
        if not self.primary_backend and self.backends:
            self.primary_backend = list(self.backends.values())[0]
        
        if not self.cache_backend:
            # Use memory backend as cache if available
            for backend in self.backends.values():
                if isinstance(backend, MemoryStateBackend):
                    self.cache_backend = backend
                    break
    
    async def _start_background_tasks(self) -> None:
        """Start background maintenance tasks"""
        # Cleanup task
        cleanup_interval = self.config.get('cleanup_interval', 300)  # 5 minutes
        if cleanup_interval > 0:
            self.cleanup_task = asyncio.create_task(self._cleanup_loop(cleanup_interval))
        
        # Sync task (if multiple backends)
        if len(self.backends) > 1:
            sync_interval = self.config.get('sync_interval', 60)  # 1 minute
            if sync_interval > 0:
                self.sync_task = asyncio.create_task(self._sync_loop(sync_interval))
    
    async def _cleanup_loop(self, interval: int) -> None:
        """Background cleanup loop"""
        while True:
            try:
                await asyncio.sleep(interval)
                await self.cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Cleanup loop error: {e}")
    
    async def _sync_loop(self, interval: int) -> None:
        """Background sync loop"""
        while True:
            try:
                await asyncio.sleep(interval)
                await self._sync_backends()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Sync loop error: {e}")
    
    async def _sync_backends(self) -> None:
        """Synchronize state between backends"""
        # Placeholder for backend synchronization logic
        pass
    
    async def store(self, key: str, data: Any, scope: StateScope = StateScope.SESSION,
                   state_type: StateType = StateType.CONTEXT, ttl: Optional[int] = None,
                   tags: Optional[Set[str]] = None, owner: Optional[str] = None,
                   compression: CompressionType = CompressionType.GZIP) -> bool:
        """Store state data"""
        start_time = time.time()
        
        try:
            # Create metadata
            metadata = StateMetadata(
                key=key,
                scope=scope,
                state_type=state_type,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                ttl=ttl,
                tags=tags or set(),
                owner=owner,
                compression=compression
            )
            
            # Create entry
            entry = StateEntry(metadata=metadata, data=data)
            
            # Store in primary backend
            success = False
            if self.primary_backend:
                success = await self.primary_backend.store(entry)
            
            # Store in cache backend if different
            if success and self.cache_backend and self.cache_backend != self.primary_backend:
                await self.cache_backend.store(entry)
            
            # Notify observers
            if success:
                await self._notify_observers('store', key, scope, data)
            
            # Update metrics
            self.operation_times.append(time.time() - start_time)
            self.operation_counts['store'] += 1
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to store state: {e}")
            return False
    
    async def retrieve(self, key: str, scope: StateScope = StateScope.SESSION) -> Optional[Any]:
        """Retrieve state data"""
        start_time = time.time()
        
        try:
            entry = None
            
            # Try cache backend first
            if self.cache_backend:
                entry = await self.cache_backend.retrieve(key, scope)
            
            # Try primary backend if not found in cache
            if not entry and self.primary_backend and self.primary_backend != self.cache_backend:
                entry = await self.primary_backend.retrieve(key, scope)
                
                # Store in cache for future access
                if entry and self.cache_backend:
                    await self.cache_backend.store(entry)
            
            # Decompress and return data
            data = entry.decompress_data() if entry else None
            
            # Notify observers
            if data is not None:
                await self._notify_observers('retrieve', key, scope, data)
            
            # Update metrics
            self.operation_times.append(time.time() - start_time)
            self.operation_counts['retrieve'] += 1
            
            return data
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve state: {e}")
            return None
    
    async def delete(self, key: str, scope: StateScope = StateScope.SESSION) -> bool:
        """Delete state data"""
        start_time = time.time()
        
        try:
            success = False
            
            # Delete from all backends
            for backend in self.backends.values():
                backend_success = await backend.delete(key, scope)
                success = success or backend_success
            
            # Notify observers
            if success:
                await self._notify_observers('delete', key, scope, None)
            
            # Update metrics
            self.operation_times.append(time.time() - start_time)
            self.operation_counts['delete'] += 1
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to delete state: {e}")
            return False
    
    async def query(self, query: StateQuery) -> List[Any]:
        """Query state data"""
        start_time = time.time()
        
        try:
            entries = []
            
            # Query primary backend
            if self.primary_backend:
                entries = await self.primary_backend.query(query)
            
            # Decompress data
            results = []
            for entry in entries:
                try:
                    data = entry.decompress_data()
                    results.append(data)
                except Exception as e:
                    self.logger.error(f"Failed to decompress entry: {e}")
                    continue
            
            # Update metrics
            self.operation_times.append(time.time() - start_time)
            self.operation_counts['query'] += 1
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to query state: {e}")
            return []
    
    async def cleanup_expired(self) -> int:
        """Clean up expired state entries"""
        try:
            total_cleaned = 0
            
            for backend in self.backends.values():
                cleaned = await backend.cleanup_expired()
                total_cleaned += cleaned
            
            if total_cleaned > 0:
                self.logger.info(f"Cleaned up {total_cleaned} expired state entries")
            
            return total_cleaned
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup expired state: {e}")
            return 0
    
    async def get_stats(self) -> Dict[str, StateStats]:
        """Get statistics from all backends"""
        try:
            stats = {}
            
            for name, backend in self.backends.items():
                backend_stats = await backend.get_stats()
                stats[name] = backend_stats
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get state stats: {e}")
            return {}
    
    def add_observer(self, observer: Callable) -> None:
        """Add state change observer"""
        self.observers.append(observer)
    
    def remove_observer(self, observer: Callable) -> None:
        """Remove state change observer"""
        if observer in self.observers:
            self.observers.remove(observer)
    
    async def _notify_observers(self, operation: str, key: str, scope: StateScope, data: Any) -> None:
        """Notify state change observers"""
        for observer in self.observers:
            try:
                if asyncio.iscoroutinefunction(observer):
                    await observer(operation, key, scope, data)
                else:
                    observer(operation, key, scope, data)
            except Exception as e:
                self.logger.error(f"Observer notification error: {e}")
    
    async def export_state(self, scope: Optional[StateScope] = None, 
                          format: str = 'json') -> Dict[str, Any]:
        """Export state data"""
        try:
            query = StateQuery(scope=scope)
            entries = []
            
            if self.primary_backend:
                entries = await self.primary_backend.query(query)
            
            exported_data = {}
            
            for entry in entries:
                try:
                    key = f"{entry.metadata.scope.value}:{entry.metadata.key}"
                    data = entry.decompress_data()
                    
                    exported_data[key] = {
                        'data': data,
                        'metadata': asdict(entry.metadata)
                    }
                    
                except Exception as e:
                    self.logger.error(f"Failed to export entry: {e}")
                    continue
            
            return exported_data
            
        except Exception as e:
            self.logger.error(f"Failed to export state: {e}")
            return {}
    
    async def import_state(self, data: Dict[str, Any]) -> bool:
        """Import state data"""
        try:
            success_count = 0
            
            for key, entry_data in data.items():
                try:
                    # Parse key
                    scope_str, actual_key = key.split(':', 1)
                    scope = StateScope(scope_str)
                    
                    # Extract data and metadata
                    state_data = entry_data['data']
                    metadata_dict = entry_data['metadata']
                    
                    # Store state
                    success = await self.store(
                        key=actual_key,
                        data=state_data,
                        scope=scope,
                        state_type=StateType(metadata_dict.get('state_type', 'context')),
                        ttl=metadata_dict.get('ttl'),
                        tags=set(metadata_dict.get('tags', [])),
                        owner=metadata_dict.get('owner')
                    )
                    
                    if success:
                        success_count += 1
                        
                except Exception as e:
                    self.logger.error(f"Failed to import entry {key}: {e}")
                    continue
            
            self.logger.info(f"Imported {success_count} state entries")
            return success_count > 0
            
        except Exception as e:
            self.logger.error(f"Failed to import state: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Shutdown state manager"""
        try:
            # Cancel background tasks
            if self.cleanup_task:
                self.cleanup_task.cancel()
                try:
                    await self.cleanup_task
                except asyncio.CancelledError:
                    pass
            
            if self.sync_task:
                self.sync_task.cancel()
                try:
                    await self.sync_task
                except asyncio.CancelledError:
                    pass
            
            # Shutdown backends
            for backend in self.backends.values():
                await backend.shutdown()
            
            self.backends.clear()
            self.observers.clear()
            
            self.logger.info("State Manager shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during State Manager shutdown: {e}")