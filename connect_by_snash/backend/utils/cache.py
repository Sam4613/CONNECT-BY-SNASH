import json
import pickle
import hashlib
import time
from typing import Any, Dict, Optional, Union, Callable, List
from datetime import datetime, timedelta
from functools import wraps
import threading
from collections import OrderedDict
import logging

logger = logging.getLogger(__name__)

class CacheBackend:
    """Abstract base class for cache backends."""
    
    def get(self, key: str) -> Any:
        raise NotImplementedError
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        raise NotImplementedError
    
    def delete(self, key: str) -> bool:
        raise NotImplementedError
    
    def exists(self, key: str) -> bool:
        raise NotImplementedError
    
    def clear(self) -> bool:
        raise NotImplementedError
    
    def keys(self, pattern: str = None) -> List[str]:
        raise NotImplementedError

class MemoryCache(CacheBackend):
    """In-memory cache implementation with TTL support."""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 3600):
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._cache = OrderedDict()
        self._expiry = {}
        self._lock = threading.RLock()
    
    def _is_expired(self, key: str) -> bool:
        """Check if a key has expired."""
        if key not in self._expiry:
            return False
        return time.time() > self._expiry[key]
    
    def _cleanup_expired(self):
        """Remove expired keys."""
        current_time = time.time()
        expired_keys = [k for k, exp_time in self._expiry.items() if current_time > exp_time]
        for key in expired_keys:
            self._cache.pop(key, None)
            self._expiry.pop(key, None)
    
    def _evict_lru(self):
        """Evict least recently used items if cache is full."""
        while len(self._cache) >= self.max_size:
            oldest_key = next(iter(self._cache))
            self._cache.pop(oldest_key)
            self._expiry.pop(oldest_key, None)
    
    def get(self, key: str) -> Any:
        """Get value from cache."""
        with self._lock:
            if key not in self._cache:
                return None
            
            if self._is_expired(key):
                self._cache.pop(key)
                self._expiry.pop(key, None)
                return None
            
            # Move to end (most recently used)
            value = self._cache.pop(key)
            self._cache[key] = value
            return value
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache."""
        with self._lock:
            try:
                # Clean up expired items
                self._cleanup_expired()
                
                # Evict LRU items if necessary
                self._evict_lru()
                
                # Set the value
                self._cache[key] = value
                
                # Set expiry time
                if ttl is None:
                    ttl = self.default_ttl
                
                if ttl > 0:
                    self._expiry[key] = time.time() + ttl
                
                return True
            except Exception as e:
                logger.error(f"Error setting cache key {key}: {e}")
                return False
    
    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        with self._lock:
            deleted = key in self._cache
            self._cache.pop(key, None)
            self._expiry.pop(key, None)
            return deleted
    
    def exists(self, key: str) -> bool:
        """Check if key exists and is not expired."""
        with self._lock:
            if key not in self._cache:
                return False
            
            if self._is_expired(key):
                self._cache.pop(key)
                self._expiry.pop(key, None)
                return False
            
            return True
    
    def clear(self) -> bool:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            self._expiry.clear()
            return True
    
    def keys(self, pattern: str = None) -> List[str]:
        """Get all keys, optionally filtered by pattern."""
        with self._lock:
            self._cleanup_expired()
            all_keys = list(self._cache.keys())
            
            if pattern:
                import fnmatch
                return [key for key in all_keys if fnmatch.fnmatch(key, pattern)]
            
            return all_keys
    
    def size(self) -> int:
        """Get current cache size."""
        with self._lock:
            self._cleanup_expired()
            return len(self._cache)
    
    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            self._cleanup_expired()
            return {
                'size': len(self._cache),
                'max_size': self.max_size,
                'hit_ratio': getattr(self, '_hits', 0) / max(getattr(self, '_requests', 1), 1),
                'expired_keys': len([k for k in self._expiry.keys() if self._is_expired(k)])
            }

class RedisCache(CacheBackend):
    """Redis cache implementation."""
    
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0, password: str = None):
        try:
            import redis
            self.redis = redis.Redis(host=host, port=port, db=db, password=password, decode_responses=True)
            self.redis.ping()  # Test connection
        except ImportError:
            raise ImportError("Redis package not installed. Install with: pip install redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    def get(self, key: str) -> Any:
        """Get value from Redis cache."""
        try:
            value = self.redis.get(key)
            if value is None:
                return None
            return json.loads(value)
        except Exception as e:
            logger.error(f"Error getting key {key} from Redis: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in Redis cache."""
        try:
            serialized_value = json.dumps(value, default=str)
            if ttl:
                return self.redis.setex(key, ttl, serialized_value)
            else:
                return self.redis.set(key, serialized_value)
        except Exception as e:
            logger.error(f"Error setting key {key} in Redis: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Delete key from Redis cache."""
        try:
            return bool(self.redis.delete(key))
        except Exception as e:
            logger.error(f"Error deleting key {key} from Redis: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists in Redis cache."""
        try:
            return bool(self.redis.exists(key))
        except Exception as e:
            logger.error(f"Error checking existence of key {key} in Redis: {e}")
            return False
    
    def clear(self) -> bool:
        """Clear all keys from Redis cache."""
        try:
            self.redis.flushdb()
            return True
        except Exception as e:
            logger.error(f"Error clearing Redis cache: {e}")
            return False
    
    def keys(self, pattern: str = None) -> List[str]:
        """Get all keys from Redis cache."""
        try:
            if pattern:
                return self.redis.keys(pattern)
            else:
                return self.redis.keys('*')
        except Exception as e:
            logger.error(f"Error getting keys from Redis: {e}")
            return []

class CacheManager:
    """Advanced cache manager with multiple backends and strategies."""
    
    def __init__(self, backend: CacheBackend = None, key_prefix: str = "cache"):
        self.backend = backend or MemoryCache()
        self.key_prefix = key_prefix
        self._stats = {
            'hits': 0,
            'misses': 0,
            'sets': 0,
            'deletes': 0
        }
    
    def _make_key(self, key: str) -> str:
        """Create a prefixed cache key."""
        return f"{self.key_prefix}:{key}"
    
    def _hash_key(self, key: str) -> str:
        """Create a hash of the key for consistent length."""
        return hashlib.md5(key.encode()).hexdigest()
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get value from cache."""
        cache_key = self._make_key(key)
        value = self.backend.get(cache_key)
        
        if value is not None:
            self._stats['hits'] += 1
            return value
        else:
            self._stats['misses'] += 1
            return default
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache."""
        cache_key = self._make_key(key)
        success = self.backend.set(cache_key, value, ttl)
        
        if success:
            self._stats['sets'] += 1
        
        return success
    
    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        cache_key = self._make_key(key)
        success = self.backend.delete(cache_key)
        
        if success:
            self._stats['deletes'] += 1
        
        return success
    
    def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        cache_key = self._make_key(key)
        return self.backend.exists(cache_key)
    
    def get_or_set(self, key: str, callable_func: Callable, ttl: int = None) -> Any:
        """Get value from cache or set it using the callable."""
        value = self.get(key)
        
        if value is None:
            value = callable_func()
            self.set(key, value, ttl)
        
        return value
    
    def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Get multiple values from cache."""
        result = {}
        for key in keys:
            result[key] = self.get(key)
        return result
    
    def set_many(self, mapping: Dict[str, Any], ttl: int = None) -> Dict[str, bool]:
        """Set multiple values in cache."""
        result = {}
        for key, value in mapping.items():
            result[key] = self.set(key, value, ttl)
        return result
    
    def delete_many(self, keys: List[str]) -> Dict[str, bool]:
        """Delete multiple keys from cache."""
        result = {}
        for key in keys:
            result[key] = self.delete(key)
        return result
    
    def clear(self) -> bool:
        """Clear all cache entries."""
        return self.backend.clear()
    
    def keys(self, pattern: str = None) -> List[str]:
        """Get all keys, optionally filtered by pattern."""
        prefix_pattern = f"{self.key_prefix}:*"
        if pattern:
            prefix_pattern = f"{self.key_prefix}:{pattern}"
        
        keys = self.backend.keys(prefix_pattern)
        # Remove prefix from keys
        return [key.replace(f"{self.key_prefix}:", "", 1) for key in keys]
    
    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        total_requests = self._stats['hits'] + self._stats['misses']
        hit_ratio = self._stats['hits'] / max(total_requests, 1)
        
        stats = {
            'hits': self._stats['hits'],
            'misses': self._stats['misses'],
            'sets': self._stats['sets'],
            'deletes': self._stats['deletes'],
            'hit_ratio': hit_ratio,
            'total_requests': total_requests
        }
        
        # Add backend-specific stats if available
        if hasattr(self.backend, 'stats'):
            stats['backend'] = self.backend.stats()
        
        return stats
    
    def reset_stats(self):
        """Reset cache statistics."""
        self._stats = {
            'hits': 0,
            'misses': 0,
            'sets': 0,
            'deletes': 0
        }

# Global cache manager instance
cache_manager = CacheManager()

def cached(ttl: int = 3600, key_func: Callable = None, cache_instance: CacheManager = None):
    """Decorator for caching function results."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Use provided cache instance or global one
            cache = cache_instance or cache_manager
            
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # Default key generation
                key_parts = [func.__name__]
                if args:
                    key_parts.extend([str(arg) for arg in args])
                if kwargs:
                    key_parts.extend([f"{k}={v}" for k, v in sorted(kwargs.items())])
                cache_key = ":".join(key_parts)
            
            # Try to get from cache
            result = cache.get(cache_key)
            if result is not None:
                return result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            
            return result
        
        # Add cache control methods to the wrapped function
        wrapper.cache_clear = lambda: cache_manager.delete(func.__name__)
        wrapper.cache_info = lambda: cache_manager.stats()
        
        return wrapper
    return decorator

def cache_key(*args, **kwargs) -> str:
    """Generate a cache key from arguments."""
    key_parts = [str(arg) for arg in args]
    key_parts.extend([f"{k}={v}" for k, v in sorted(kwargs.items())])
    return ":".join(key_parts)

def invalidate_cache_pattern(pattern: str, cache_instance: CacheManager = None):
    """Invalidate all cache keys matching a pattern."""
    cache = cache_instance or cache_manager
    keys = cache.keys(pattern)
    for key in keys:
        cache.delete(key)

# Convenience functions
def get_cache(key: str, default: Any = None) -> Any:
    """Get value from global cache."""
    return cache_manager.get(key, default)

def set_cache(key: str, value: Any, ttl: int = None) -> bool:
    """Set value in global cache."""
    return cache_manager.set(key, value, ttl)

def delete_cache(key: str) -> bool:
    """Delete key from global cache."""
    return cache_manager.delete(key)

def clear_cache() -> bool:
    """Clear global cache."""
    return cache_manager.clear()