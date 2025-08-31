# -*- coding: utf-8 -*-
"""
Connect by Snash - Security Manager

Enterprise-grade security management system:
- Multi-factor authentication
- Role-based access control (RBAC)
- JWT token management
- Encryption and data protection
- Threat detection and prevention
- Security audit logging
- Rate limiting and DDoS protection

Author: Snash World Team
Version: 1.0.0
"""

import logging
import hashlib
import secrets
import jwt
import bcrypt
import pyotp
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re
import ipaddress
import time
from collections import defaultdict, deque
import threading
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import os
import json
from functools import wraps

logger = logging.getLogger(__name__)

class UserRole(Enum):
    """User roles for RBAC"""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    MANAGER = "manager"
    DEVELOPER = "developer"
    USER = "user"
    GUEST = "guest"

class Permission(Enum):
    """System permissions"""
    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    
    # Workflow management
    WORKFLOW_CREATE = "workflow:create"
    WORKFLOW_READ = "workflow:read"
    WORKFLOW_UPDATE = "workflow:update"
    WORKFLOW_DELETE = "workflow:delete"
    WORKFLOW_EXECUTE = "workflow:execute"
    
    # Agent management
    AGENT_CREATE = "agent:create"
    AGENT_READ = "agent:read"
    AGENT_UPDATE = "agent:update"
    AGENT_DELETE = "agent:delete"
    AGENT_CHAT = "agent:chat"
    
    # System administration
    SYSTEM_CONFIG = "system:config"
    SYSTEM_MONITOR = "system:monitor"
    SYSTEM_AUDIT = "system:audit"
    
    # API access
    API_READ = "api:read"
    API_WRITE = "api:write"
    API_ADMIN = "api:admin"

class ThreatLevel(Enum):
    """Threat severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class SecurityEvent:
    """Security event for audit logging"""
    event_type: str
    user_id: Optional[str]
    ip_address: str
    user_agent: str
    timestamp: datetime
    details: Dict[str, Any] = field(default_factory=dict)
    threat_level: ThreatLevel = ThreatLevel.LOW

@dataclass
class AuthToken:
    """Authentication token information"""
    token: str
    user_id: str
    expires_at: datetime
    token_type: str = "access"
    permissions: Set[str] = field(default_factory=set)

@dataclass
class RateLimitRule:
    """Rate limiting rule"""
    name: str
    max_requests: int
    time_window: timedelta
    block_duration: timedelta = field(default_factory=lambda: timedelta(minutes=15))

class SecurityManager:
    """
    Comprehensive security management system providing authentication,
    authorization, encryption, and threat detection capabilities.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Security configuration
        self.jwt_secret = self.config.get('jwt_secret', self._generate_secret())
        self.jwt_algorithm = self.config.get('jwt_algorithm', 'HS256')
        self.access_token_expire = timedelta(
            minutes=self.config.get('access_token_expire_minutes', 30)
        )
        self.refresh_token_expire = timedelta(
            days=self.config.get('refresh_token_expire_days', 7)
        )
        
        # Encryption setup
        self.encryption_key = self._setup_encryption()
        self.cipher_suite = Fernet(self.encryption_key)
        
        # Security state
        self._active_tokens: Dict[str, AuthToken] = {}
        self._blacklisted_tokens: Set[str] = set()
        self._failed_attempts: Dict[str, List[datetime]] = defaultdict(list)
        self._rate_limits: Dict[str, deque] = defaultdict(lambda: deque())
        self._security_events: List[SecurityEvent] = []
        
        # Thread safety
        self._lock = threading.RLock()
        
        # Role-based permissions
        self._role_permissions = self._setup_role_permissions()
        
        # Rate limiting rules
        self._rate_limit_rules = self._setup_rate_limiting()
        
        # Threat detection patterns
        self._threat_patterns = self._setup_threat_patterns()
        
        logger.info("Security Manager initialized")
    
    def _generate_secret(self) -> str:
        """Generate cryptographically secure secret"""
        return secrets.token_urlsafe(32)
    
    def _setup_encryption(self) -> bytes:
        """Setup encryption key"""
        key = self.config.get('encryption_key')
        if key:
            # If key is a string, derive a proper Fernet key from it
            if isinstance(key, str):
                # Use PBKDF2 to derive a proper key from the string
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=b'connect_by_snash_salt',  # Fixed salt for consistency
                    iterations=100000,
                )
                return base64.urlsafe_b64encode(kdf.derive(key.encode()))
            else:
                # Assume it's already base64 encoded
                return base64.urlsafe_b64decode(key)
        
        # Generate new key if not provided
        return Fernet.generate_key()
    
    def _setup_role_permissions(self) -> Dict[UserRole, Set[Permission]]:
        """Setup role-based permissions"""
        return {
            UserRole.SUPER_ADMIN: set(Permission),  # All permissions
            UserRole.ADMIN: {
                Permission.USER_CREATE, Permission.USER_READ, Permission.USER_UPDATE,
                Permission.WORKFLOW_CREATE, Permission.WORKFLOW_READ, Permission.WORKFLOW_UPDATE, Permission.WORKFLOW_DELETE, Permission.WORKFLOW_EXECUTE,
                Permission.AGENT_CREATE, Permission.AGENT_READ, Permission.AGENT_UPDATE, Permission.AGENT_DELETE, Permission.AGENT_CHAT,
                Permission.SYSTEM_MONITOR, Permission.SYSTEM_AUDIT,
                Permission.API_READ, Permission.API_WRITE
            },
            UserRole.MANAGER: {
                Permission.USER_READ,
                Permission.WORKFLOW_CREATE, Permission.WORKFLOW_READ, Permission.WORKFLOW_UPDATE, Permission.WORKFLOW_EXECUTE,
                Permission.AGENT_CREATE, Permission.AGENT_READ, Permission.AGENT_UPDATE, Permission.AGENT_CHAT,
                Permission.SYSTEM_MONITOR,
                Permission.API_READ, Permission.API_WRITE
            },
            UserRole.DEVELOPER: {
                Permission.WORKFLOW_CREATE, Permission.WORKFLOW_READ, Permission.WORKFLOW_UPDATE, Permission.WORKFLOW_EXECUTE,
                Permission.AGENT_CREATE, Permission.AGENT_READ, Permission.AGENT_UPDATE, Permission.AGENT_CHAT,
                Permission.API_READ, Permission.API_WRITE
            },
            UserRole.USER: {
                Permission.WORKFLOW_READ, Permission.WORKFLOW_EXECUTE,
                Permission.AGENT_READ, Permission.AGENT_CHAT,
                Permission.API_READ
            },
            UserRole.GUEST: {
                Permission.WORKFLOW_READ,
                Permission.AGENT_READ,
                Permission.API_READ
            }
        }
    
    def _setup_rate_limiting(self) -> Dict[str, RateLimitRule]:
        """Setup rate limiting rules"""
        return {
            'login': RateLimitRule(
                name='login',
                max_requests=5,
                time_window=timedelta(minutes=15),
                block_duration=timedelta(minutes=30)
            ),
            'api_general': RateLimitRule(
                name='api_general',
                max_requests=1000,
                time_window=timedelta(hours=1)
            ),
            'api_heavy': RateLimitRule(
                name='api_heavy',
                max_requests=100,
                time_window=timedelta(hours=1)
            )
        }
    
    def _setup_threat_patterns(self) -> Dict[str, re.Pattern]:
        """Setup threat detection patterns"""
        return {
            'sql_injection': re.compile(r"(union|select|insert|update|delete|drop|create|alter)\s", re.IGNORECASE),
            'xss': re.compile(r"<script|javascript:|on\w+\s*=", re.IGNORECASE),
            'path_traversal': re.compile(r"\.\./|\.\.\\|\.\./\.\./"),
            'command_injection': re.compile(r"[;&|`$(){}\[\]]"),
        }
    
    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt"""
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')
    
    def verify_password(self, password: str, hashed: str) -> bool:
        """Verify password against hash"""
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    
    def generate_totp_secret(self) -> str:
        """Generate TOTP secret for 2FA"""
        return pyotp.random_base32()
    
    def verify_totp(self, secret: str, token: str) -> bool:
        """Verify TOTP token"""
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=1)
    
    def authenticate_user(self, username: str, password: str, 
                         totp_token: Optional[str] = None,
                         ip_address: str = "unknown",
                         user_agent: str = "unknown") -> Optional[Dict[str, Any]]:
        """Authenticate user with optional 2FA"""
        
        # Check rate limiting
        if not self._check_rate_limit('login', ip_address):
            self._log_security_event(
                'rate_limit_exceeded',
                None,
                ip_address,
                user_agent,
                {'type': 'login', 'username': username},
                ThreatLevel.MEDIUM
            )
            raise SecurityException("Rate limit exceeded")
        
        # TODO: In real implementation, fetch user from database
        # This is a placeholder for demonstration
        user_data = self._get_user_by_username(username)
        
        if not user_data:
            self._record_failed_attempt(ip_address)
            self._log_security_event(
                'login_failed',
                None,
                ip_address,
                user_agent,
                {'username': username, 'reason': 'user_not_found'}
            )
            return None
        
        # Verify password
        if not self.verify_password(password, user_data['password_hash']):
            self._record_failed_attempt(ip_address)
            self._log_security_event(
                'login_failed',
                user_data['id'],
                ip_address,
                user_agent,
                {'username': username, 'reason': 'invalid_password'}
            )
            return None
        
        # Check 2FA if enabled
        if user_data.get('totp_secret') and not totp_token:
            return {'requires_2fa': True}
        
        if user_data.get('totp_secret'):
            if not self.verify_totp(user_data['totp_secret'], totp_token):
                self._record_failed_attempt(ip_address)
                self._log_security_event(
                    'login_failed',
                    user_data['id'],
                    ip_address,
                    user_agent,
                    {'username': username, 'reason': 'invalid_2fa'}
                )
                return None
        
        # Generate tokens
        access_token = self._generate_access_token(user_data)
        refresh_token = self._generate_refresh_token(user_data)
        
        self._log_security_event(
            'login_success',
            user_data['id'],
            ip_address,
            user_agent,
            {'username': username}
        )
        
        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user_data['id'],
                'username': user_data['username'],
                'role': user_data['role'],
                'permissions': list(self._get_user_permissions(user_data['role']))
            }
        }
    
    def _get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username (placeholder - implement with database)"""
        # This is a placeholder - in real implementation, query database
        # For demo purposes, return a sample user
        if username == "admin":
            return {
                'id': '1',
                'username': 'admin',
                'password_hash': self.hash_password('admin123'),
                'role': UserRole.ADMIN.value,
                'totp_secret': None,
                'is_active': True
            }
        return None
    
    def _generate_access_token(self, user_data: Dict[str, Any]) -> str:
        """Generate JWT access token"""
        now = datetime.utcnow()
        expires_at = now + self.access_token_expire
        
        payload = {
            'user_id': user_data['id'],
            'username': user_data['username'],
            'role': user_data['role'],
            'permissions': list(self._get_user_permissions(user_data['role'])),
            'iat': now,
            'exp': expires_at,
            'type': 'access'
        }
        
        token = jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
        
        # Store token info
        with self._lock:
            self._active_tokens[token] = AuthToken(
                token=token,
                user_id=user_data['id'],
                expires_at=expires_at,
                token_type='access',
                permissions=set(payload['permissions'])
            )
        
        return token
    
    def _generate_refresh_token(self, user_data: Dict[str, Any]) -> str:
        """Generate JWT refresh token"""
        now = datetime.utcnow()
        expires_at = now + self.refresh_token_expire
        
        payload = {
            'user_id': user_data['id'],
            'iat': now,
            'exp': expires_at,
            'type': 'refresh'
        }
        
        token = jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
        
        # Store token info
        with self._lock:
            self._active_tokens[token] = AuthToken(
                token=token,
                user_id=user_data['id'],
                expires_at=expires_at,
                token_type='refresh'
            )
        
        return token
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify JWT token"""
        try:
            # Check if token is blacklisted
            with self._lock:
                if token in self._blacklisted_tokens:
                    return None
            
            # Decode token
            payload = jwt.decode(token, self.jwt_secret, algorithms=[self.jwt_algorithm])
            
            # Check if token exists in active tokens
            with self._lock:
                token_info = self._active_tokens.get(token)
                if not token_info:
                    return None
                
                # Check expiration
                if datetime.utcnow() > token_info.expires_at:
                    del self._active_tokens[token]
                    return None
            
            return payload
            
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def refresh_access_token(self, refresh_token: str) -> Optional[str]:
        """Refresh access token using refresh token"""
        payload = self.verify_token(refresh_token)
        
        if not payload or payload.get('type') != 'refresh':
            return None
        
        # Get user data and generate new access token
        user_data = self._get_user_by_id(payload['user_id'])
        if not user_data:
            return None
        
        return self._generate_access_token(user_data)
    
    def _get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID (placeholder)"""
        # Placeholder implementation
        if user_id == '1':
            return {
                'id': '1',
                'username': 'admin',
                'role': UserRole.ADMIN.value,
                'is_active': True
            }
        return None
    
    def revoke_token(self, token: str):
        """Revoke/blacklist a token"""
        with self._lock:
            self._blacklisted_tokens.add(token)
            if token in self._active_tokens:
                del self._active_tokens[token]
    
    def check_permission(self, user_role: str, permission: Permission) -> bool:
        """Check if user role has specific permission"""
        try:
            role = UserRole(user_role)
            return permission in self._role_permissions.get(role, set())
        except ValueError:
            return False
    
    def _get_user_permissions(self, role: str) -> Set[str]:
        """Get all permissions for a role"""
        try:
            user_role = UserRole(role)
            permissions = self._role_permissions.get(user_role, set())
            return {perm.value for perm in permissions}
        except ValueError:
            return set()
    
    def require_permission(self, permission: Permission):
        """Decorator to require specific permission"""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                # This would typically get user from request context
                # For now, it's a placeholder
                user_role = kwargs.get('user_role', 'guest')
                
                if not self.check_permission(user_role, permission):
                    raise SecurityException(f"Permission denied: {permission.value}")
                
                return func(*args, **kwargs)
            return wrapper
        return decorator
    
    def _check_rate_limit(self, rule_name: str, identifier: str) -> bool:
        """Check if request is within rate limit"""
        rule = self._rate_limit_rules.get(rule_name)
        if not rule:
            return True
        
        now = datetime.utcnow()
        key = f"{rule_name}:{identifier}"
        
        with self._lock:
            requests = self._rate_limits[key]
            
            # Remove old requests outside time window
            cutoff = now - rule.time_window
            while requests and requests[0] < cutoff:
                requests.popleft()
            
            # Check if limit exceeded
            if len(requests) >= rule.max_requests:
                return False
            
            # Add current request
            requests.append(now)
            return True
    
    def _record_failed_attempt(self, ip_address: str):
        """Record failed authentication attempt"""
        with self._lock:
            self._failed_attempts[ip_address].append(datetime.utcnow())
            
            # Clean old attempts (older than 1 hour)
            cutoff = datetime.utcnow() - timedelta(hours=1)
            self._failed_attempts[ip_address] = [
                attempt for attempt in self._failed_attempts[ip_address]
                if attempt > cutoff
            ]
    
    def detect_threats(self, request_data: Dict[str, Any]) -> List[str]:
        """Detect potential security threats in request data"""
        threats = []
        
        # Check for common attack patterns
        for key, value in request_data.items():
            if isinstance(value, str):
                for threat_name, pattern in self._threat_patterns.items():
                    if pattern.search(value):
                        threats.append(f"{threat_name}_in_{key}")
        
        return threats
    
    def _log_security_event(self, event_type: str, user_id: Optional[str],
                           ip_address: str, user_agent: str,
                           details: Dict[str, Any],
                           threat_level: ThreatLevel = ThreatLevel.LOW):
        """Log security event"""
        event = SecurityEvent(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            timestamp=datetime.utcnow(),
            details=details,
            threat_level=threat_level
        )
        
        with self._lock:
            self._security_events.append(event)
            
            # Keep only recent events (last 10000)
            if len(self._security_events) > 10000:
                self._security_events = self._security_events[-10000:]
        
        # Log to system logger
        log_level = {
            ThreatLevel.LOW: logging.INFO,
            ThreatLevel.MEDIUM: logging.WARNING,
            ThreatLevel.HIGH: logging.ERROR,
            ThreatLevel.CRITICAL: logging.CRITICAL
        }.get(threat_level, logging.INFO)
        
        logger.log(log_level, f"Security event: {event_type} - {details}")
    
    def encrypt_data(self, data: str) -> str:
        """Encrypt sensitive data"""
        return self.cipher_suite.encrypt(data.encode()).decode()
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        return self.cipher_suite.decrypt(encrypted_data.encode()).decode()
    
    def get_security_events(self, limit: int = 100,
                           threat_level: Optional[ThreatLevel] = None) -> List[SecurityEvent]:
        """Get recent security events"""
        with self._lock:
            events = self._security_events.copy()
        
        if threat_level:
            events = [e for e in events if e.threat_level == threat_level]
        
        return sorted(events, key=lambda x: x.timestamp, reverse=True)[:limit]
    
    def get_security_stats(self) -> Dict[str, Any]:
        """Get security statistics"""
        with self._lock:
            events = self._security_events.copy()
            active_tokens_count = len(self._active_tokens)
            blacklisted_tokens_count = len(self._blacklisted_tokens)
        
        # Count events by type and threat level
        event_types = defaultdict(int)
        threat_levels = defaultdict(int)
        
        for event in events:
            event_types[event.event_type] += 1
            threat_levels[event.threat_level.value] += 1
        
        return {
            'total_events': len(events),
            'active_tokens': active_tokens_count,
            'blacklisted_tokens': blacklisted_tokens_count,
            'event_types': dict(event_types),
            'threat_levels': dict(threat_levels),
            'failed_attempts': {k: len(v) for k, v in self._failed_attempts.items()}
        }
    
    def cleanup_expired_tokens(self):
        """Clean up expired tokens"""
        now = datetime.utcnow()
        
        with self._lock:
            expired_tokens = [
                token for token, info in self._active_tokens.items()
                if now > info.expires_at
            ]
            
            for token in expired_tokens:
                del self._active_tokens[token]
        
        logger.info(f"Cleaned up {len(expired_tokens)} expired tokens")

class SecurityException(Exception):
    """Security-related exception"""
    pass

# Global security manager instance
_security_manager = None

def get_security_manager(config: Optional[Dict[str, Any]] = None) -> SecurityManager:
    """Get singleton security manager instance"""
    global _security_manager
    
    if _security_manager is None:
        _security_manager = SecurityManager(config)
    
    return _security_manager