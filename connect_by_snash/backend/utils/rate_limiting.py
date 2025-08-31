from functools import wraps
from flask import request, jsonify, g
from typing import Dict, Optional, Callable, Tuple
import time
import logging
from collections import defaultdict, deque
from datetime import datetime, timedelta
import hashlib
import json

logger = logging.getLogger(__name__)

class RateLimiter:
    """Advanced rate limiting system with multiple strategies."""
    
    def __init__(self):
        self.token_buckets = defaultdict(dict)  # {key: {tokens: int, last_refill: float}}
        self.sliding_windows = defaultdict(deque)  # {key: deque of timestamps}
        self.fixed_windows = defaultdict(dict)  # {key: {count: int, window_start: float}}
        self.user_limits = {}  # Custom limits per user
        self.ip_limits = {}    # Custom limits per IP
        
    def _get_client_key(self, identifier_type: str = 'ip') -> str:
        """Get client identifier for rate limiting."""
        if identifier_type == 'user':
            user_id = getattr(g, 'user_id', None)
            if user_id:
                return f"user:{user_id}"
        
        # Fallback to IP
        ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', 'unknown'))
        if ',' in ip:
            ip = ip.split(',')[0].strip()
        return f"ip:{ip}"
    
    def _get_endpoint_key(self) -> str:
        """Get endpoint identifier."""
        return f"{request.method}:{request.endpoint or request.path}"
    
    def token_bucket_limit(self, key: str, max_tokens: int, refill_rate: float, refill_period: float = 1.0) -> bool:
        """Token bucket rate limiting algorithm."""
        current_time = time.time()
        
        if key not in self.token_buckets:
            self.token_buckets[key] = {
                'tokens': max_tokens,
                'last_refill': current_time
            }
        
        bucket = self.token_buckets[key]
        
        # Calculate tokens to add based on time elapsed
        time_elapsed = current_time - bucket['last_refill']
        tokens_to_add = (time_elapsed / refill_period) * refill_rate
        
        # Update bucket
        bucket['tokens'] = min(max_tokens, bucket['tokens'] + tokens_to_add)
        bucket['last_refill'] = current_time
        
        # Check if request can be processed
        if bucket['tokens'] >= 1:
            bucket['tokens'] -= 1
            return True
        
        return False
    
    def sliding_window_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """Sliding window rate limiting algorithm."""
        current_time = time.time()
        window_start = current_time - window_seconds
        
        # Clean old entries
        window = self.sliding_windows[key]
        while window and window[0] < window_start:
            window.popleft()
        
        # Check if under limit
        if len(window) < max_requests:
            window.append(current_time)
            return True
        
        return False
    
    def fixed_window_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """Fixed window rate limiting algorithm."""
        current_time = time.time()
        
        if key not in self.fixed_windows:
            self.fixed_windows[key] = {
                'count': 0,
                'window_start': current_time
            }
        
        window = self.fixed_windows[key]
        
        # Check if we need to reset the window
        if current_time - window['window_start'] >= window_seconds:
            window['count'] = 0
            window['window_start'] = current_time
        
        # Check if under limit
        if window['count'] < max_requests:
            window['count'] += 1
            return True
        
        return False
    
    def is_allowed(self, 
                   max_requests: int = 100, 
                   window_seconds: int = 60,
                   algorithm: str = 'sliding_window',
                   identifier_type: str = 'ip',
                   per_endpoint: bool = True) -> Tuple[bool, Dict]:
        """Check if request is allowed based on rate limiting rules."""
        
        client_key = self._get_client_key(identifier_type)
        
        if per_endpoint:
            endpoint_key = self._get_endpoint_key()
            key = f"{client_key}:{endpoint_key}"
        else:
            key = client_key
        
        # Check custom limits
        custom_limit = None
        if identifier_type == 'user':
            user_id = getattr(g, 'user_id', None)
            if user_id and user_id in self.user_limits:
                custom_limit = self.user_limits[user_id]
        elif identifier_type == 'ip':
            ip = client_key.split(':', 1)[1]
            if ip in self.ip_limits:
                custom_limit = self.ip_limits[ip]
        
        if custom_limit:
            max_requests = custom_limit.get('max_requests', max_requests)
            window_seconds = custom_limit.get('window_seconds', window_seconds)
        
        # Apply rate limiting algorithm
        allowed = False
        if algorithm == 'token_bucket':
            refill_rate = max_requests / window_seconds
            allowed = self.token_bucket_limit(key, max_requests, refill_rate, 1.0)
        elif algorithm == 'sliding_window':
            allowed = self.sliding_window_limit(key, max_requests, window_seconds)
        elif algorithm == 'fixed_window':
            allowed = self.fixed_window_limit(key, max_requests, window_seconds)
        else:
            raise ValueError(f"Unknown algorithm: {algorithm}")
        
        # Calculate remaining requests and reset time
        remaining = self._get_remaining_requests(key, max_requests, algorithm)
        reset_time = self._get_reset_time(key, window_seconds, algorithm)
        
        return allowed, {
            'allowed': allowed,
            'limit': max_requests,
            'remaining': remaining,
            'reset_time': reset_time,
            'retry_after': max(0, reset_time - time.time()) if not allowed else 0
        }
    
    def _get_remaining_requests(self, key: str, max_requests: int, algorithm: str) -> int:
        """Get remaining requests for the current window."""
        if algorithm == 'token_bucket':
            if key in self.token_buckets:
                return int(self.token_buckets[key]['tokens'])
            return max_requests
        elif algorithm == 'sliding_window':
            if key in self.sliding_windows:
                return max(0, max_requests - len(self.sliding_windows[key]))
            return max_requests
        elif algorithm == 'fixed_window':
            if key in self.fixed_windows:
                return max(0, max_requests - self.fixed_windows[key]['count'])
            return max_requests
        return 0
    
    def _get_reset_time(self, key: str, window_seconds: int, algorithm: str) -> float:
        """Get time when the rate limit resets."""
        current_time = time.time()
        
        if algorithm == 'token_bucket':
            if key in self.token_buckets:
                bucket = self.token_buckets[key]
                if bucket['tokens'] < 1:
                    return current_time + 1.0  # Next token in 1 second
            return current_time
        elif algorithm == 'sliding_window':
            if key in self.sliding_windows and self.sliding_windows[key]:
                oldest_request = self.sliding_windows[key][0]
                return oldest_request + window_seconds
            return current_time
        elif algorithm == 'fixed_window':
            if key in self.fixed_windows:
                window_start = self.fixed_windows[key]['window_start']
                return window_start + window_seconds
            return current_time + window_seconds
        
        return current_time
    
    def set_user_limit(self, user_id: str, max_requests: int, window_seconds: int):
        """Set custom rate limit for a specific user."""
        self.user_limits[user_id] = {
            'max_requests': max_requests,
            'window_seconds': window_seconds
        }
    
    def set_ip_limit(self, ip: str, max_requests: int, window_seconds: int):
        """Set custom rate limit for a specific IP."""
        self.ip_limits[ip] = {
            'max_requests': max_requests,
            'window_seconds': window_seconds
        }
    
    def remove_user_limit(self, user_id: str):
        """Remove custom rate limit for a user."""
        self.user_limits.pop(user_id, None)
    
    def remove_ip_limit(self, ip: str):
        """Remove custom rate limit for an IP."""
        self.ip_limits.pop(ip, None)
    
    def clear_limits(self, key: str = None):
        """Clear rate limiting data."""
        if key:
            self.token_buckets.pop(key, None)
            self.sliding_windows.pop(key, None)
            self.fixed_windows.pop(key, None)
        else:
            self.token_buckets.clear()
            self.sliding_windows.clear()
            self.fixed_windows.clear()

# Global rate limiter instance
rate_limiter = RateLimiter()

def rate_limit(max_requests: int = 100,
               window_seconds: int = 60,
               algorithm: str = 'sliding_window',
               identifier_type: str = 'ip',
               per_endpoint: bool = True,
               skip_successful_requests: bool = False):
    """Decorator for rate limiting endpoints."""
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Check rate limit
            allowed, info = rate_limiter.is_allowed(
                max_requests=max_requests,
                window_seconds=window_seconds,
                algorithm=algorithm,
                identifier_type=identifier_type,
                per_endpoint=per_endpoint
            )
            
            if not allowed:
                logger.warning(f"Rate limit exceeded for {rate_limiter._get_client_key(identifier_type)} on {rate_limiter._get_endpoint_key()}")
                
                response = jsonify({
                    'error': 'Rate limit exceeded',
                    'message': f'Too many requests. Limit: {info["limit"]} per {window_seconds} seconds',
                    'retry_after': info['retry_after']
                })
                
                # Add rate limit headers
                response.headers['X-RateLimit-Limit'] = str(info['limit'])
                response.headers['X-RateLimit-Remaining'] = str(info['remaining'])
                response.headers['X-RateLimit-Reset'] = str(int(info['reset_time']))
                response.headers['Retry-After'] = str(int(info['retry_after']))
                
                return response, 429
            
            # Execute the function
            try:
                result = f(*args, **kwargs)
                
                # Add rate limit headers to successful responses
                if hasattr(result, 'headers'):
                    result.headers['X-RateLimit-Limit'] = str(info['limit'])
                    result.headers['X-RateLimit-Remaining'] = str(info['remaining'])
                    result.headers['X-RateLimit-Reset'] = str(int(info['reset_time']))
                
                return result
                
            except Exception as e:
                # If skip_successful_requests is True and there's an error,
                # we might want to refund the request (implementation depends on algorithm)
                if skip_successful_requests:
                    # This is a simplified refund - in production you might want more sophisticated logic
                    pass
                raise e
                
        return decorated_function
    return decorator

# Predefined rate limit decorators for common use cases
def strict_rate_limit(f: Callable) -> Callable:
    """Very strict rate limiting: 10 requests per minute."""
    return rate_limit(max_requests=10, window_seconds=60, algorithm='sliding_window')(f)

def moderate_rate_limit(f: Callable) -> Callable:
    """Moderate rate limiting: 100 requests per minute."""
    return rate_limit(max_requests=100, window_seconds=60, algorithm='sliding_window')(f)

def lenient_rate_limit(f: Callable) -> Callable:
    """Lenient rate limiting: 1000 requests per minute."""
    return rate_limit(max_requests=1000, window_seconds=60, algorithm='sliding_window')(f)

def api_rate_limit(f: Callable) -> Callable:
    """API rate limiting: 1000 requests per hour per user."""
    return rate_limit(max_requests=1000, window_seconds=3600, algorithm='sliding_window', identifier_type='user')(f)

def burst_rate_limit(f: Callable) -> Callable:
    """Burst-friendly rate limiting using token bucket."""
    return rate_limit(max_requests=50, window_seconds=60, algorithm='token_bucket')(f)