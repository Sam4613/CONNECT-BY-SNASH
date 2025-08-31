import asyncio
import json
import uuid
import pickle
import hashlib
from typing import Dict, List, Optional, Any, Union, Callable, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timedelta
import threading
import logging
from collections import defaultdict, deque
import weakref
from contextlib import asynccontextmanager

class StateScope(str, Enum):
    """State scope enumeration"""
    GLOBAL = "global"
    SESSION = "session"
    WORKFLOW = "workflow"
    AGENT = "agent"
    TASK = "task"
    TEMPORARY = "temporary"

class StateType(str, Enum):
    """State type enumeration"""
    PRIMITIVE = "primitive"
    OBJECT = "object"
    COLLECTION = "collection"
    BINARY = "binary"
    ENCRYPTED = "encrypted"
    REFERENCE = "reference"

class StatePersistence(str, Enum):
    """State persistence level"""
    MEMORY_ONLY = "memory_only"
    SESSION_PERSISTENT = "session_persistent"
    WORKFLOW_PERSISTENT = "workflow_persistent"
    PERMANENT = "permanent"
    DISTRIBUTED = "distributed"

@dataclass
class StateMetadata:
    """Metadata for state entries"""
    key: str
    scope: StateScope
    state_type: StateType
    persistence: StatePersistence
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    accessed_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    version: int = 1
    checksum: Optional[str] = None
    size_bytes: int = 0
    access_count: int = 0
    tags: Set[str] = field(default_factory=set)
    dependencies: Set[str] = field(default_factory=set)
    owner_id: Optional[str] = None
    permissions: Dict[str, Any] = field(default_factory=dict)

@dataclass
class StateEntry:
    """Complete state entry with data and metadata"""
    metadata: StateMetadata
    data: Any
    serialized_data: Optional[bytes] = None
    encryption_key: Optional[str] = None
    compression_type: Optional[str] = None

class StateChangeEvent:
    """State change event for notifications"""
    
    def __init__(
        self,
        event_type: str,
        key: str,
        scope: StateScope,
        old_value: Any = None,
        new_value: Any = None,
        metadata: Optional[StateMetadata] = None,
        timestamp: Optional[datetime] = None
    ):
        self.event_type = event_type  # created, updated, deleted, accessed
        self.key = key
        self.scope = scope
        self.old_value = old_value
        self.new_value = new_value
        self.metadata = metadata
        self.timestamp = timestamp or datetime.utcnow()
        self.event_id = str(uuid.uuid4())

class StateTransaction:
    """State transaction for atomic operations"""
    
    def __init__(self, transaction_id: str, state_manager: 'StateManager'):
        self.transaction_id = transaction_id
        self.state_manager = state_manager
        self.operations: List[Dict[str, Any]] = []
        self.rollback_data: Dict[str, Any] = {}
        self.is_active = True
        self.created_at = datetime.utcnow()
        self.logger = logging.getLogger(f"StateTransaction.{transaction_id}")
    
    async def set(
        self,
        key: str,
        value: Any,
        scope: StateScope = StateScope.SESSION,
        **kwargs
    ):
        """Set value in transaction"""
        
        if not self.is_active:
            raise RuntimeError("Transaction is not active")
        
        # Store current value for rollback
        current_value = await self.state_manager.get(key, scope=scope)
        self.rollback_data[f"{scope.value}:{key}"] = current_value
        
        # Record operation
        self.operations.append({
            "type": "set",
            "key": key,
            "value": value,
            "scope": scope,
            "kwargs": kwargs
        })
    
    async def delete(self, key: str, scope: StateScope = StateScope.SESSION):
        """Delete value in transaction"""
        
        if not self.is_active:
            raise RuntimeError("Transaction is not active")
        
        # Store current value for rollback
        current_value = await self.state_manager.get(key, scope=scope)
        self.rollback_data[f"{scope.value}:{key}"] = current_value
        
        # Record operation
        self.operations.append({
            "type": "delete",
            "key": key,
            "scope": scope
        })
    
    async def commit(self):
        """Commit transaction"""
        
        if not self.is_active:
            raise RuntimeError("Transaction is not active")
        
        try:
            # Execute all operations
            for operation in self.operations:
                if operation["type"] == "set":
                    await self.state_manager.set(
                        operation["key"],
                        operation["value"],
                        scope=operation["scope"],
                        **operation["kwargs"]
                    )
                elif operation["type"] == "delete":
                    await self.state_manager.delete(
                        operation["key"],
                        scope=operation["scope"]
                    )
            
            self.is_active = False
            self.logger.info(f"Transaction {self.transaction_id} committed successfully")
            
        except Exception as e:
            await self.rollback()
            raise RuntimeError(f"Transaction commit failed: {str(e)}")
    
    async def rollback(self):
        """Rollback transaction"""
        
        if not self.is_active:
            return
        
        try:
            # Restore previous values
            for scope_key, value in self.rollback_data.items():
                scope_str, key = scope_key.split(":", 1)
                scope = StateScope(scope_str)
                
                if value is not None:
                    await self.state_manager.set(key, value, scope=scope)
                else:
                    await self.state_manager.delete(key, scope=scope)
            
            self.is_active = False
            self.logger.info(f"Transaction {self.transaction_id} rolled back")
            
        except Exception as e:
            self.logger.error(f"Transaction rollback failed: {str(e)}")

class StateIndex:
    """Index for efficient state queries"""
    
    def __init__(self):
        self.scope_index: Dict[StateScope, Set[str]] = defaultdict(set)
        self.type_index: Dict[StateType, Set[str]] = defaultdict(set)
        self.tag_index: Dict[str, Set[str]] = defaultdict(set)
        self.owner_index: Dict[str, Set[str]] = defaultdict(set)
        self.expiry_index: Dict[datetime, Set[str]] = defaultdict(set)
        self._lock = threading.RLock()
    
    def add_entry(self, key: str, metadata: StateMetadata):
        """Add entry to indexes"""
        
        with self._lock:
            self.scope_index[metadata.scope].add(key)
            self.type_index[metadata.state_type].add(key)
            
            for tag in metadata.tags:
                self.tag_index[tag].add(key)
            
            if metadata.owner_id:
                self.owner_index[metadata.owner_id].add(key)
            
            if metadata.expires_at:
                self.expiry_index[metadata.expires_at].add(key)
    
    def remove_entry(self, key: str, metadata: StateMetadata):
        """Remove entry from indexes"""
        
        with self._lock:
            self.scope_index[metadata.scope].discard(key)
            self.type_index[metadata.state_type].discard(key)
            
            for tag in metadata.tags:
                self.tag_index[tag].discard(key)
            
            if metadata.owner_id:
                self.owner_index[metadata.owner_id].discard(key)
            
            if metadata.expires_at:
                self.expiry_index[metadata.expires_at].discard(key)
    
    def find_by_scope(self, scope: StateScope) -> Set[str]:
        """Find keys by scope"""
        
        with self._lock:
            return self.scope_index[scope].copy()
    
    def find_by_tags(self, tags: List[str]) -> Set[str]:
        """Find keys by tags (intersection)"""
        
        with self._lock:
            if not tags:
                return set()
            
            result = self.tag_index[tags[0]].copy()
            for tag in tags[1:]:
                result &= self.tag_index[tag]
            
            return result
    
    def find_expired(self, current_time: datetime) -> Set[str]:
        """Find expired keys"""
        
        with self._lock:
            expired_keys = set()
            
            for expiry_time, keys in list(self.expiry_index.items()):
                if expiry_time <= current_time:
                    expired_keys.update(keys)
                    del self.expiry_index[expiry_time]
            
            return expired_keys

class StateManager:
    """Advanced State Management and Context Persistence System
    
    Provides comprehensive state management with support for different scopes,
    persistence levels, transactions, indexing, and distributed state.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Core state storage
        self.state_store: Dict[str, StateEntry] = {}
        self.state_index = StateIndex()
        
        # Session management
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.session_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Context management
        self.execution_contexts: Dict[str, Dict[str, Any]] = {}
        self.context_hierarchy: Dict[str, List[str]] = {}  # Parent -> Children
        
        # Transaction management
        self.active_transactions: Dict[str, StateTransaction] = {}
        
        # Event system
        self.event_handlers: Dict[str, List[Callable]] = defaultdict(list)
        self.event_queue: deque = deque(maxlen=10000)
        
        # Performance optimization
        self.cache: Dict[str, Any] = {}
        self.cache_metadata: Dict[str, Dict[str, Any]] = {}
        self.cache_max_size = config.get("cache_max_size", 10000)
        
        # Persistence configuration
        self.persistence_config = config.get("persistence", {})
        self.auto_persist = self.persistence_config.get("auto_persist", True)
        self.persist_interval = self.persistence_config.get("interval", 60)
        
        # Distributed state (if enabled)
        self.distributed_enabled = config.get("distributed", {}).get("enabled", False)
        self.node_id = config.get("distributed", {}).get("node_id", str(uuid.uuid4()))
        
        # Synchronization
        self._lock = threading.RLock()
        self._session_locks: Dict[str, threading.RLock] = {}
        
        # Background tasks
        self._cleanup_task = None
        self._persistence_task = None
        
        # Initialize background tasks
        asyncio.create_task(self._start_background_tasks())
        
        self.logger.info("StateManager initialized successfully")
    
    async def _start_background_tasks(self):
        """Start background maintenance tasks"""
        
        self._cleanup_task = asyncio.create_task(self._cleanup_expired_states())
        
        if self.auto_persist:
            self._persistence_task = asyncio.create_task(self._periodic_persistence())
    
    async def set(
        self,
        key: str,
        value: Any,
        scope: StateScope = StateScope.SESSION,
        persistence: StatePersistence = StatePersistence.SESSION_PERSISTENT,
        expires_in: Optional[timedelta] = None,
        tags: Optional[Set[str]] = None,
        owner_id: Optional[str] = None,
        encrypt: bool = False,
        compress: bool = False
    ) -> bool:
        """Set state value with comprehensive options
        
        Args:
            key: State key
            value: State value
            scope: State scope
            persistence: Persistence level
            expires_in: Optional expiration time
            tags: Optional tags for indexing
            owner_id: Optional owner identifier
            encrypt: Whether to encrypt the value
            compress: Whether to compress the value
            
        Returns:
            bool: Success status
        """
        
        try:
            # Generate full key with scope
            full_key = self._generate_full_key(key, scope)
            
            # Get existing entry for comparison
            old_entry = self.state_store.get(full_key)
            old_value = old_entry.data if old_entry else None
            
            # Determine state type
            state_type = self._determine_state_type(value)
            
            # Create metadata
            metadata = StateMetadata(
                key=key,
                scope=scope,
                state_type=state_type,
                persistence=persistence,
                expires_at=(
                    datetime.utcnow() + expires_in if expires_in else None
                ),
                tags=tags or set(),
                owner_id=owner_id,
                version=old_entry.metadata.version + 1 if old_entry else 1
            )
            
            # Process value (encryption, compression, serialization)
            processed_data, serialized_data = await self._process_value(
                value, encrypt, compress
            )
            
            # Calculate checksum and size
            if serialized_data:
                metadata.checksum = hashlib.sha256(serialized_data).hexdigest()
                metadata.size_bytes = len(serialized_data)
            else:
                value_str = str(processed_data)
                metadata.checksum = hashlib.sha256(value_str.encode()).hexdigest()
                metadata.size_bytes = len(value_str.encode())
            
            # Create state entry
            entry = StateEntry(
                metadata=metadata,
                data=processed_data,
                serialized_data=serialized_data
            )
            
            # Store in state store
            with self._lock:
                # Remove old entry from index
                if old_entry:
                    self.state_index.remove_entry(full_key, old_entry.metadata)
                
                # Store new entry
                self.state_store[full_key] = entry
                
                # Add to index
                self.state_index.add_entry(full_key, metadata)
                
                # Update cache
                self.cache[full_key] = processed_data
                self.cache_metadata[full_key] = {
                    "accessed_at": datetime.utcnow(),
                    "access_count": 1
                }
            
            # Emit change event
            await self._emit_state_change_event(
                "updated" if old_entry else "created",
                key,
                scope,
                old_value,
                processed_data,
                metadata
            )
            
            # Persist if required
            if persistence in [StatePersistence.PERMANENT, StatePersistence.DISTRIBUTED]:
                await self._persist_entry(full_key, entry)
            
            self.logger.debug(f"Set state: {full_key}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to set state {key}: {str(e)}")
            return False
    
    async def get(
        self,
        key: str,
        scope: StateScope = StateScope.SESSION,
        default: Any = None,
        decrypt: bool = False
    ) -> Any:
        """Get state value
        
        Args:
            key: State key
            scope: State scope
            default: Default value if not found
            decrypt: Whether to decrypt the value
            
        Returns:
            Any: State value or default
        """
        
        try:
            full_key = self._generate_full_key(key, scope)
            
            # Check cache first
            if full_key in self.cache:
                await self._update_access_metadata(full_key)
                return self.cache[full_key]
            
            # Get from state store
            with self._lock:
                entry = self.state_store.get(full_key)
            
            if not entry:
                return default
            
            # Check expiration
            if entry.metadata.expires_at and entry.metadata.expires_at <= datetime.utcnow():
                await self.delete(key, scope)
                return default
            
            # Process value (decryption, decompression)
            value = await self._unprocess_value(entry, decrypt)
            
            # Update cache
            with self._lock:
                self.cache[full_key] = value
                self.cache_metadata[full_key] = {
                    "accessed_at": datetime.utcnow(),
                    "access_count": self.cache_metadata.get(full_key, {}).get("access_count", 0) + 1
                }
            
            # Update access metadata
            await self._update_access_metadata(full_key)
            
            # Emit access event
            await self._emit_state_change_event(
                "accessed",
                key,
                scope,
                None,
                value,
                entry.metadata
            )
            
            return value
            
        except Exception as e:
            self.logger.error(f"Failed to get state {key}: {str(e)}")
            return default
    
    async def delete(
        self,
        key: str,
        scope: StateScope = StateScope.SESSION
    ) -> bool:
        """Delete state value
        
        Args:
            key: State key
            scope: State scope
            
        Returns:
            bool: Success status
        """
        
        try:
            full_key = self._generate_full_key(key, scope)
            
            with self._lock:
                entry = self.state_store.get(full_key)
                
                if not entry:
                    return False
                
                # Remove from state store
                del self.state_store[full_key]
                
                # Remove from index
                self.state_index.remove_entry(full_key, entry.metadata)
                
                # Remove from cache
                self.cache.pop(full_key, None)
                self.cache_metadata.pop(full_key, None)
            
            # Emit deletion event
            await self._emit_state_change_event(
                "deleted",
                key,
                scope,
                entry.data,
                None,
                entry.metadata
            )
            
            self.logger.debug(f"Deleted state: {full_key}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to delete state {key}: {str(e)}")
            return False
    
    async def exists(
        self,
        key: str,
        scope: StateScope = StateScope.SESSION
    ) -> bool:
        """Check if state key exists
        
        Args:
            key: State key
            scope: State scope
            
        Returns:
            bool: Existence status
        """
        
        full_key = self._generate_full_key(key, scope)
        
        with self._lock:
            entry = self.state_store.get(full_key)
            
            if not entry:
                return False
            
            # Check expiration
            if entry.metadata.expires_at and entry.metadata.expires_at <= datetime.utcnow():
                # Clean up expired entry
                asyncio.create_task(self.delete(key, scope))
                return False
            
            return True
    
    async def list_keys(
        self,
        scope: Optional[StateScope] = None,
        tags: Optional[List[str]] = None,
        owner_id: Optional[str] = None,
        pattern: Optional[str] = None
    ) -> List[str]:
        """List state keys with optional filtering
        
        Args:
            scope: Optional scope filter
            tags: Optional tags filter
            owner_id: Optional owner filter
            pattern: Optional key pattern
            
        Returns:
            List[str]: Matching keys
        """
        
        try:
            keys = set()
            
            # Filter by scope
            if scope:
                keys = self.state_index.find_by_scope(scope)
            else:
                keys = set(self.state_store.keys())
            
            # Filter by tags
            if tags:
                tag_keys = self.state_index.find_by_tags(tags)
                keys &= tag_keys
            
            # Filter by owner
            if owner_id:
                owner_keys = self.state_index.owner_index.get(owner_id, set())
                keys &= owner_keys
            
            # Filter by pattern
            if pattern:
                import re
                pattern_regex = re.compile(pattern)
                keys = {key for key in keys if pattern_regex.search(key)}
            
            # Extract original keys (remove scope prefix)
            result_keys = []
            for full_key in keys:
                if ":" in full_key:
                    _, original_key = full_key.split(":", 1)
                    result_keys.append(original_key)
                else:
                    result_keys.append(full_key)
            
            return sorted(result_keys)
            
        except Exception as e:
            self.logger.error(f"Failed to list keys: {str(e)}")
            return []
    
    async def get_metadata(
        self,
        key: str,
        scope: StateScope = StateScope.SESSION
    ) -> Optional[StateMetadata]:
        """Get state metadata
        
        Args:
            key: State key
            scope: State scope
            
        Returns:
            Optional[StateMetadata]: Metadata or None
        """
        
        full_key = self._generate_full_key(key, scope)
        
        with self._lock:
            entry = self.state_store.get(full_key)
            return entry.metadata if entry else None
    
    @asynccontextmanager
    async def transaction(self, transaction_id: Optional[str] = None):
        """Create state transaction context
        
        Args:
            transaction_id: Optional transaction ID
            
        Yields:
            StateTransaction: Transaction instance
        """
        
        if not transaction_id:
            transaction_id = str(uuid.uuid4())
        
        transaction = StateTransaction(transaction_id, self)
        self.active_transactions[transaction_id] = transaction
        
        try:
            yield transaction
            await transaction.commit()
        except Exception as e:
            await transaction.rollback()
            raise
        finally:
            self.active_transactions.pop(transaction_id, None)
    
    async def create_session(
        self,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create new session
        
        Args:
            session_id: Optional session ID
            metadata: Optional session metadata
            
        Returns:
            str: Session ID
        """
        
        if not session_id:
            session_id = str(uuid.uuid4())
        
        with self._lock:
            self.sessions[session_id] = {}
            self.session_metadata[session_id] = {
                "created_at": datetime.utcnow(),
                "last_accessed": datetime.utcnow(),
                "metadata": metadata or {}
            }
            self._session_locks[session_id] = threading.RLock()
        
        self.logger.info(f"Created session: {session_id}")
        return session_id
    
    async def destroy_session(self, session_id: str) -> bool:
        """Destroy session and cleanup associated state
        
        Args:
            session_id: Session ID
            
        Returns:
            bool: Success status
        """
        
        try:
            # Find all session-scoped keys
            session_keys = []
            with self._lock:
                for full_key in list(self.state_store.keys()):
                    if full_key.startswith(f"{StateScope.SESSION.value}:"):
                        entry = self.state_store[full_key]
                        if entry.metadata.owner_id == session_id:
                            session_keys.append(full_key)
            
            # Delete session state
            for full_key in session_keys:
                scope_str, key = full_key.split(":", 1)
                await self.delete(key, StateScope(scope_str))
            
            # Remove session
            with self._lock:
                self.sessions.pop(session_id, None)
                self.session_metadata.pop(session_id, None)
                self._session_locks.pop(session_id, None)
            
            self.logger.info(f"Destroyed session: {session_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to destroy session {session_id}: {str(e)}")
            return False
    
    async def create_execution_context(
        self,
        context_id: str,
        parent_context_id: Optional[str] = None,
        context_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Create execution context
        
        Args:
            context_id: Context ID
            parent_context_id: Optional parent context ID
            context_data: Optional initial context data
            
        Returns:
            Dict[str, Any]: Created context
        """
        
        context = {
            "id": context_id,
            "parent_id": parent_context_id,
            "created_at": datetime.utcnow(),
            "data": context_data or {},
            "variables": {},
            "results": {},
            "metadata": {}
        }
        
        with self._lock:
            self.execution_contexts[context_id] = context
            
            # Update hierarchy
            if parent_context_id:
                if parent_context_id not in self.context_hierarchy:
                    self.context_hierarchy[parent_context_id] = []
                self.context_hierarchy[parent_context_id].append(context_id)
        
        self.logger.debug(f"Created execution context: {context_id}")
        return context
    
    async def get_execution_context(
        self,
        context_id: str,
        include_parent: bool = True
    ) -> Optional[Dict[str, Any]]:
        """Get execution context with optional parent merging
        
        Args:
            context_id: Context ID
            include_parent: Whether to include parent context data
            
        Returns:
            Optional[Dict[str, Any]]: Context or None
        """
        
        with self._lock:
            context = self.execution_contexts.get(context_id)
            
            if not context:
                return None
            
            if include_parent and context.get("parent_id"):
                parent_context = await self.get_execution_context(
                    context["parent_id"], include_parent=True
                )
                
                if parent_context:
                    # Merge parent context (parent values as defaults)
                    merged_context = parent_context.copy()
                    merged_context.update(context)
                    
                    # Merge nested dictionaries
                    for key in ["data", "variables", "results", "metadata"]:
                        if key in parent_context and key in context:
                            merged_dict = parent_context[key].copy()
                            merged_dict.update(context[key])
                            merged_context[key] = merged_dict
                    
                    return merged_context
            
            return context.copy()
    
    def register_event_handler(
        self,
        event_type: str,
        handler: Callable[[StateChangeEvent], None]
    ):
        """Register state change event handler
        
        Args:
            event_type: Event type (created, updated, deleted, accessed)
            handler: Event handler function
        """
        
        self.event_handlers[event_type].append(handler)
        self.logger.debug(f"Registered event handler for: {event_type}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get state manager statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        with self._lock:
            total_entries = len(self.state_store)
            cache_entries = len(self.cache)
            
            # Count by scope
            scope_counts = {}
            for scope in StateScope:
                scope_keys = self.state_index.find_by_scope(scope)
                scope_counts[scope.value] = len(scope_keys)
            
            # Calculate total size
            total_size = sum(
                entry.metadata.size_bytes 
                for entry in self.state_store.values()
            )
            
            return {
                "total_entries": total_entries,
                "cache_entries": cache_entries,
                "cache_hit_ratio": cache_entries / max(total_entries, 1),
                "total_size_bytes": total_size,
                "scope_distribution": scope_counts,
                "active_sessions": len(self.sessions),
                "active_contexts": len(self.execution_contexts),
                "active_transactions": len(self.active_transactions),
                "event_queue_size": len(self.event_queue)
            }
    
    async def cleanup_expired(self) -> int:
        """Clean up expired state entries
        
        Returns:
            int: Number of cleaned entries
        """
        
        current_time = datetime.utcnow()
        expired_keys = self.state_index.find_expired(current_time)
        
        cleaned_count = 0
        for full_key in expired_keys:
            if ":" in full_key:
                scope_str, key = full_key.split(":", 1)
                scope = StateScope(scope_str)
                if await self.delete(key, scope):
                    cleaned_count += 1
        
        if cleaned_count > 0:
            self.logger.info(f"Cleaned up {cleaned_count} expired state entries")
        
        return cleaned_count
    
    async def _generate_full_key(self, key: str, scope: StateScope) -> str:
        """Generate full key with scope prefix"""
        
        return f"{scope.value}:{key}"
    
    def _determine_state_type(self, value: Any) -> StateType:
        """Determine state type from value"""
        
        if isinstance(value, (str, int, float, bool, type(None))):
            return StateType.PRIMITIVE
        elif isinstance(value, (list, tuple, set, dict)):
            return StateType.COLLECTION
        elif isinstance(value, bytes):
            return StateType.BINARY
        else:
            return StateType.OBJECT
    
    async def _process_value(
        self,
        value: Any,
        encrypt: bool,
        compress: bool
    ) -> tuple[Any, Optional[bytes]]:
        """Process value for storage (encryption, compression, serialization)"""
        
        processed_value = value
        serialized_data = None
        
        # Serialize complex objects
        if not isinstance(value, (str, int, float, bool, type(None))):
            try:
                serialized_data = pickle.dumps(value)
                processed_value = value  # Keep original for cache
            except Exception as e:
                self.logger.warning(f"Failed to serialize value: {str(e)}")
        
        # TODO: Implement encryption and compression
        if encrypt:
            self.logger.debug("Encryption requested but not implemented")
        
        if compress:
            self.logger.debug("Compression requested but not implemented")
        
        return processed_value, serialized_data
    
    async def _unprocess_value(
        self,
        entry: StateEntry,
        decrypt: bool
    ) -> Any:
        """Unprocess value from storage (decryption, decompression, deserialization)"""
        
        value = entry.data
        
        # TODO: Implement decryption and decompression
        if decrypt:
            self.logger.debug("Decryption requested but not implemented")
        
        # Deserialize if needed
        if entry.serialized_data:
            try:
                value = pickle.loads(entry.serialized_data)
            except Exception as e:
                self.logger.warning(f"Failed to deserialize value: {str(e)}")
        
        return value
    
    async def _update_access_metadata(self, full_key: str):
        """Update access metadata for state entry"""
        
        with self._lock:
            entry = self.state_store.get(full_key)
            if entry:
                entry.metadata.accessed_at = datetime.utcnow()
                entry.metadata.access_count += 1
    
    async def _emit_state_change_event(
        self,
        event_type: str,
        key: str,
        scope: StateScope,
        old_value: Any,
        new_value: Any,
        metadata: StateMetadata
    ):
        """Emit state change event"""
        
        event = StateChangeEvent(
            event_type=event_type,
            key=key,
            scope=scope,
            old_value=old_value,
            new_value=new_value,
            metadata=metadata
        )
        
        # Add to event queue
        self.event_queue.append(event)
        
        # Notify handlers
        handlers = self.event_handlers.get(event_type, [])
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(event)
                else:
                    handler(event)
            except Exception as e:
                self.logger.error(f"Event handler failed: {str(e)}")
    
    async def _persist_entry(self, full_key: str, entry: StateEntry):
        """Persist state entry to storage"""
        
        # TODO: Implement actual persistence to database/file system
        self.logger.debug(f"Persisting entry: {full_key}")
    
    async def _cleanup_expired_states(self):
        """Background task to clean up expired states"""
        
        while True:
            try:
                await asyncio.sleep(300)  # Check every 5 minutes
                await self.cleanup_expired()
            except Exception as e:
                self.logger.error(f"Cleanup task error: {str(e)}")
                await asyncio.sleep(60)  # Retry after 1 minute
    
    async def _periodic_persistence(self):
        """Background task for periodic persistence"""
        
        while True:
            try:
                await asyncio.sleep(self.persist_interval)
                
                # Persist entries that need persistence
                persist_count = 0
                with self._lock:
                    for full_key, entry in self.state_store.items():
                        if entry.metadata.persistence in [
                            StatePersistence.PERMANENT,
                            StatePersistence.DISTRIBUTED
                        ]:
                            await self._persist_entry(full_key, entry)
                            persist_count += 1
                
                if persist_count > 0:
                    self.logger.debug(f"Persisted {persist_count} entries")
                    
            except Exception as e:
                self.logger.error(f"Persistence task error: {str(e)}")
                await asyncio.sleep(60)  # Retry after 1 minute
    
    async def shutdown(self):
        """Shutdown state manager gracefully"""
        
        self.logger.info("Shutting down StateManager...")
        
        # Cancel background tasks
        if self._cleanup_task:
            self._cleanup_task.cancel()
        
        if self._persistence_task:
            self._persistence_task.cancel()
        
        # Persist all permanent state
        persist_count = 0
        with self._lock:
            for full_key, entry in self.state_store.items():
                if entry.metadata.persistence == StatePersistence.PERMANENT:
                    await self._persist_entry(full_key, entry)
                    persist_count += 1
        
        if persist_count > 0:
            self.logger.info(f"Persisted {persist_count} permanent entries")
        
        # Clear all state
        self.state_store.clear()
        self.cache.clear()
        self.sessions.clear()
        self.execution_contexts.clear()
        
        self.logger.info("StateManager shutdown complete")