"""Backend utilities package."""

from .validation import ValidationUtils
from .security import SecurityManager
from .permissions import require_permission, require_role, require_admin, permission_manager
from .rate_limiting import rate_limit, rate_limiter, strict_rate_limit, moderate_rate_limit, lenient_rate_limit
from .audit import audit_log, audit_logger, AuditCategory, AuditLevel
from .response import APIResponse, ErrorResponse, SuccessResponse, success, error, not_found, unauthorized, forbidden
from .cache import CacheManager, cache_manager, cached, get_cache, set_cache, delete_cache, clear_cache

__all__ = [
    # Validation
    'ValidationUtils',
    
    # Security
    'SecurityManager',
    
    # Permissions
    'require_permission',
    'require_role', 
    'require_admin',
    'permission_manager',
    
    # Rate Limiting
    'rate_limit',
    'rate_limiter',
    'strict_rate_limit',
    'moderate_rate_limit', 
    'lenient_rate_limit',
    
    # Audit Logging
    'audit_log',
    'audit_logger',
    'AuditCategory',
    'AuditLevel',
    
    # Response Utilities
    'APIResponse',
    'ErrorResponse',
    'SuccessResponse',
    'success',
    'error',
    'not_found',
    'unauthorized',
    'forbidden',
    
    # Cache Management
    'CacheManager',
    'cache_manager',
    'cached',
    'get_cache',
    'set_cache',
    'delete_cache',
    'clear_cache'
]