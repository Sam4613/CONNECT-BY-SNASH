"""Security utilities for backend operations."""

import os
import hashlib
import secrets
import jwt
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash, check_password_hash
import bcrypt


class SecurityManager:
    """Security utilities for authentication, encryption, and data protection."""
    
    def __init__(self, secret_key: str = None, encryption_key: str = None):
        self.secret_key = secret_key or os.environ.get('SECRET_KEY', 'dev-secret-key')
        self.encryption_key = encryption_key or os.environ.get('ENCRYPTION_KEY')
        
        if self.encryption_key:
            self.cipher = Fernet(self.encryption_key.encode() if isinstance(self.encryption_key, str) else self.encryption_key)
        else:
            # Generate a new key if none provided
            self.cipher = Fernet(Fernet.generate_key())
    
    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        return generate_password_hash(password, method='pbkdf2:sha256')
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify a password against its hash."""
        return check_password_hash(password_hash, password)
    
    def generate_salt(self, length: int = 32) -> str:
        """Generate a random salt."""
        return secrets.token_hex(length)
    
    def generate_token(self, length: int = 32) -> str:
        """Generate a secure random token."""
        return secrets.token_urlsafe(length)
    
    def generate_api_key(self, prefix: str = 'sk') -> str:
        """Generate an API key with prefix."""
        return f"{prefix}_{secrets.token_urlsafe(32)}"
    
    def hash_api_key(self, api_key: str) -> str:
        """Hash an API key for storage."""
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    def create_jwt_token(self, payload: Dict[str, Any], expires_in: int = 3600) -> str:
        """Create a JWT token."""
        payload = payload.copy()
        payload['exp'] = datetime.utcnow() + timedelta(seconds=expires_in)
        payload['iat'] = datetime.utcnow()
        
        return jwt.encode(payload, self.secret_key, algorithm='HS256')
    
    def verify_jwt_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode a JWT token."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=['HS256'])
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def encrypt_data(self, data: str) -> str:
        """Encrypt sensitive data."""
        if isinstance(data, str):
            data = data.encode()
        return self.cipher.encrypt(data).decode()
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """Decrypt sensitive data."""
        if isinstance(encrypted_data, str):
            encrypted_data = encrypted_data.encode()
        return self.cipher.decrypt(encrypted_data).decode()
    
    def sanitize_input(self, input_data: str) -> str:
        """Sanitize user input to prevent XSS and injection attacks."""
        if not isinstance(input_data, str):
            return str(input_data)
        
        # Remove null bytes
        sanitized = input_data.replace('\x00', '')
        
        # Basic HTML entity encoding for common XSS vectors
        sanitized = sanitized.replace('<', '&lt;')
        sanitized = sanitized.replace('>', '&gt;')
        sanitized = sanitized.replace('"', '&quot;')
        sanitized = sanitized.replace("'", '&#x27;')
        sanitized = sanitized.replace('&', '&amp;')
        
        return sanitized
    
    def validate_csrf_token(self, token: str, session_token: str) -> bool:
        """Validate CSRF token."""
        return secrets.compare_digest(token, session_token)
    
    def generate_csrf_token(self) -> str:
        """Generate CSRF token."""
        return secrets.token_urlsafe(32)
    
    def check_rate_limit(self, identifier: str, limit: int, window: int, 
                        storage: Dict[str, List[float]] = None) -> bool:
        """Simple in-memory rate limiting check."""
        if storage is None:
            storage = {}
        
        now = datetime.utcnow().timestamp()
        
        if identifier not in storage:
            storage[identifier] = []
        
        # Remove old entries outside the window
        storage[identifier] = [timestamp for timestamp in storage[identifier] 
                             if now - timestamp < window]
        
        # Check if limit exceeded
        if len(storage[identifier]) >= limit:
            return False
        
        # Add current request
        storage[identifier].append(now)
        return True
    
    def mask_sensitive_data(self, data: str, mask_char: str = '*', 
                          visible_chars: int = 4) -> str:
        """Mask sensitive data like API keys or tokens."""
        if not data or len(data) <= visible_chars:
            return mask_char * len(data) if data else ''
        
        return data[:visible_chars] + mask_char * (len(data) - visible_chars)
    
    def validate_ip_address(self, ip: str) -> bool:
        """Validate IP address format."""
        import ipaddress
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False
    
    def is_safe_redirect_url(self, url: str, allowed_hosts: List[str] = None) -> bool:
        """Check if redirect URL is safe."""
        if not url:
            return False
        
        # Relative URLs are generally safe
        if url.startswith('/'):
            return True
        
        # Check against allowed hosts
        if allowed_hosts:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            return parsed.netloc in allowed_hosts
        
        return False
    
    def generate_secure_filename(self, filename: str) -> str:
        """Generate a secure filename."""
        import re
        from werkzeug.utils import secure_filename
        
        # Use werkzeug's secure_filename as base
        safe_name = secure_filename(filename)
        
        # Add timestamp to prevent conflicts
        timestamp = str(int(datetime.utcnow().timestamp()))
        name, ext = os.path.splitext(safe_name)
        
        return f"{name}_{timestamp}{ext}"
    
    def audit_log_entry(self, user_id: str, action: str, resource: str = None, 
                       details: Dict[str, Any] = None, ip_address: str = None) -> Dict[str, Any]:
        """Create audit log entry."""
        return {
            'user_id': user_id,
            'action': action,
            'resource': resource,
            'details': details or {},
            'ip_address': ip_address,
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': self.generate_token(16)
        }
    
    @staticmethod
    def constant_time_compare(a: str, b: str) -> bool:
        """Constant time string comparison to prevent timing attacks."""
        return secrets.compare_digest(a.encode(), b.encode())