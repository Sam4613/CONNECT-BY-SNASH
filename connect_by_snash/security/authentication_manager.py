# Connect by Snash - Authentication Manager
# Advanced Authentication and Session Management System

import asyncio
import hashlib
import hmac
import secrets
import time
import uuid
import json
import base64
import struct
import os
import threading
from typing import Dict, List, Optional, Any, Union, Callable, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import logging
from collections import defaultdict
from pathlib import Path
import re

# Authentication imports
import bcrypt
import jwt
import pyotp
from passlib.context import CryptContext
from passlib.hash import argon2, scrypt, pbkdf2_sha256
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from cryptography.fernet import Fernet

# Biometric simulation (in production, integrate with actual biometric SDKs)
import hashlib
from functools import wraps

class AuthenticationMethod(str, Enum):
    """Authentication methods"""
    PASSWORD = "password"
    BIOMETRIC = "biometric"
    TOKEN = "token"
    CERTIFICATE = "certificate"
    OAUTH = "oauth"
    SAML = "saml"
    LDAP = "ldap"
    API_KEY = "api_key"
    JWT = "jwt"
    MFA = "mfa"

class BiometricType(str, Enum):
    """Biometric authentication types"""
    FINGERPRINT = "fingerprint"
    FACE = "face"
    IRIS = "iris"
    VOICE = "voice"
    PALM = "palm"
    RETINA = "retina"
    BEHAVIORAL = "behavioral"

class SessionStatus(str, Enum):
    """Session status"""
    ACTIVE = "active"
    EXPIRED = "expired"
    TERMINATED = "terminated"
    SUSPENDED = "suspended"
    LOCKED = "locked"

class AuthenticationStatus(str, Enum):
    """Authentication attempt status"""
    SUCCESS = "success"
    FAILED = "failed"
    BLOCKED = "blocked"
    PENDING_MFA = "pending_mfa"
    EXPIRED = "expired"
    LOCKED = "locked"

class UserRole(str, Enum):
    """User roles"""
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"
    SERVICE = "service"
    API = "api"
    SYSTEM = "system"

class SecurityLevel(str, Enum):
    """Security levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class BiometricTemplate:
    """Biometric template data"""
    template_id: str
    biometric_type: BiometricType
    template_data: bytes  # Encrypted biometric template
    quality_score: float
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_used: Optional[datetime] = None
    usage_count: int = 0
    is_active: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "template_id": self.template_id,
            "biometric_type": self.biometric_type,
            "template_data": base64.b64encode(self.template_data).decode('utf-8'),
            "quality_score": self.quality_score,
            "created_at": self.created_at.isoformat(),
            "last_used": self.last_used.isoformat() if self.last_used else None,
            "usage_count": self.usage_count,
            "is_active": self.is_active
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BiometricTemplate':
        return cls(
            template_id=data["template_id"],
            biometric_type=BiometricType(data["biometric_type"]),
            template_data=base64.b64decode(data["template_data"]),
            quality_score=data["quality_score"],
            created_at=datetime.fromisoformat(data["created_at"]),
            last_used=datetime.fromisoformat(data["last_used"]) if data.get("last_used") else None,
            usage_count=data.get("usage_count", 0),
            is_active=data.get("is_active", True)
        )

@dataclass
class UserCredentials:
    """User credentials container"""
    user_id: str
    username: str
    email: str
    
    # Password authentication
    password_hash: Optional[str] = None
    password_salt: Optional[str] = None
    password_algorithm: str = "argon2"
    
    # Multi-factor authentication
    mfa_enabled: bool = False
    mfa_secret: Optional[str] = None
    mfa_backup_codes: List[str] = field(default_factory=list)
    
    # Biometric authentication
    biometric_templates: List[BiometricTemplate] = field(default_factory=list)
    
    # Account status
    is_active: bool = True
    is_locked: bool = False
    failed_attempts: int = 0
    last_failed_attempt: Optional[datetime] = None
    locked_until: Optional[datetime] = None
    
    # Security settings
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    require_mfa: bool = False
    allowed_auth_methods: Set[AuthenticationMethod] = field(
        default_factory=lambda: {AuthenticationMethod.PASSWORD}
    )
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    last_password_change: Optional[datetime] = None
    
    # Role and permissions
    role: UserRole = UserRole.USER
    permissions: Set[str] = field(default_factory=set)
    
    def is_account_locked(self) -> bool:
        """Check if account is locked"""
        if self.is_locked:
            if self.locked_until and datetime.utcnow() > self.locked_until:
                self.is_locked = False
                self.locked_until = None
                self.failed_attempts = 0
                return False
            return True
        return False
    
    def increment_failed_attempts(self, max_attempts: int = 5, lockout_duration: timedelta = timedelta(minutes=30)):
        """Increment failed login attempts"""
        self.failed_attempts += 1
        self.last_failed_attempt = datetime.utcnow()
        
        if self.failed_attempts >= max_attempts:
            self.is_locked = True
            self.locked_until = datetime.utcnow() + lockout_duration
    
    def reset_failed_attempts(self):
        """Reset failed login attempts"""
        self.failed_attempts = 0
        self.last_failed_attempt = None
        self.is_locked = False
        self.locked_until = None
    
    def add_biometric_template(self, template: BiometricTemplate):
        """Add biometric template"""
        self.biometric_templates.append(template)
        self.updated_at = datetime.utcnow()
    
    def remove_biometric_template(self, template_id: str) -> bool:
        """Remove biometric template"""
        for i, template in enumerate(self.biometric_templates):
            if template.template_id == template_id:
                del self.biometric_templates[i]
                self.updated_at = datetime.utcnow()
                return True
        return False

@dataclass
class AuthenticationSession:
    """Authentication session"""
    session_id: str
    user_id: str
    username: str
    
    # Session details
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(hours=8))
    
    # Authentication details
    auth_method: AuthenticationMethod = AuthenticationMethod.PASSWORD
    mfa_verified: bool = False
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    
    # Session metadata
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    device_fingerprint: Optional[str] = None
    location: Optional[Dict[str, Any]] = None
    
    # Session status
    status: SessionStatus = SessionStatus.ACTIVE
    
    # Permissions and roles
    role: UserRole = UserRole.USER
    permissions: Set[str] = field(default_factory=set)
    
    # Session data
    session_data: Dict[str, Any] = field(default_factory=dict)
    
    def is_valid(self) -> bool:
        """Check if session is valid"""
        if self.status != SessionStatus.ACTIVE:
            return False
        
        if datetime.utcnow() > self.expires_at:
            self.status = SessionStatus.EXPIRED
            return False
        
        return True
    
    def extend_session(self, duration: timedelta = timedelta(hours=8)):
        """Extend session expiration"""
        if self.is_valid():
            self.expires_at = datetime.utcnow() + duration
            self.last_activity = datetime.utcnow()
    
    def update_activity(self):
        """Update last activity timestamp"""
        self.last_activity = datetime.utcnow()
    
    def terminate(self):
        """Terminate session"""
        self.status = SessionStatus.TERMINATED
        self.expires_at = datetime.utcnow()

@dataclass
class AuthenticationAttempt:
    """Authentication attempt record"""
    attempt_id: str
    user_id: Optional[str]
    username: str
    
    # Attempt details
    timestamp: datetime = field(default_factory=datetime.utcnow)
    auth_method: AuthenticationMethod = AuthenticationMethod.PASSWORD
    status: AuthenticationStatus = AuthenticationStatus.FAILED
    
    # Request details
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    device_fingerprint: Optional[str] = None
    
    # Failure details
    failure_reason: Optional[str] = None
    risk_score: float = 0.0
    
    # Security flags
    is_suspicious: bool = False
    blocked_by_policy: bool = False

class PasswordPolicy:
    """Password policy configuration"""
    
    def __init__(
        self,
        min_length: int = 12,
        max_length: int = 128,
        require_uppercase: bool = True,
        require_lowercase: bool = True,
        require_digits: bool = True,
        require_special: bool = True,
        min_special_chars: int = 1,
        prevent_common: bool = True,
        prevent_personal_info: bool = True,
        max_age_days: int = 90,
        history_count: int = 12
    ):
        self.min_length = min_length
        self.max_length = max_length
        self.require_uppercase = require_uppercase
        self.require_lowercase = require_lowercase
        self.require_digits = require_digits
        self.require_special = require_special
        self.min_special_chars = min_special_chars
        self.prevent_common = prevent_common
        self.prevent_personal_info = prevent_personal_info
        self.max_age_days = max_age_days
        self.history_count = history_count
        
        # Common weak passwords (subset for demo)
        self.common_passwords = {
            "password", "123456", "password123", "admin", "qwerty",
            "letmein", "welcome", "monkey", "dragon", "master"
        }
    
    def validate_password(self, password: str, user_info: Optional[Dict[str, str]] = None) -> Tuple[bool, List[str]]:
        """Validate password against policy
        
        Args:
            password: Password to validate
            user_info: User information for personal info check
            
        Returns:
            Tuple[bool, List[str]]: (is_valid, error_messages)
        """
        
        errors = []
        
        # Length check
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters long")
        
        if len(password) > self.max_length:
            errors.append(f"Password must be no more than {self.max_length} characters long")
        
        # Character requirements
        if self.require_uppercase and not re.search(r'[A-Z]', password):
            errors.append("Password must contain at least one uppercase letter")
        
        if self.require_lowercase and not re.search(r'[a-z]', password):
            errors.append("Password must contain at least one lowercase letter")
        
        if self.require_digits and not re.search(r'\d', password):
            errors.append("Password must contain at least one digit")
        
        if self.require_special:
            special_chars = re.findall(r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>\/?]', password)
            if len(special_chars) < self.min_special_chars:
                errors.append(f"Password must contain at least {self.min_special_chars} special character(s)")
        
        # Common password check
        if self.prevent_common and password.lower() in self.common_passwords:
            errors.append("Password is too common")
        
        # Personal information check
        if self.prevent_personal_info and user_info:
            password_lower = password.lower()
            for key, value in user_info.items():
                if value and len(value) > 2 and value.lower() in password_lower:
                    errors.append(f"Password cannot contain {key}")
        
        return len(errors) == 0, errors

class BiometricAuthenticator:
    """Biometric authentication handler"""
    
    def __init__(self, encryption_key: bytes):
        self.encryption_key = encryption_key
        self.logger = logging.getLogger(__name__)
        
        # Biometric matching thresholds
        self.match_thresholds = {
            BiometricType.FINGERPRINT: 0.85,
            BiometricType.FACE: 0.80,
            BiometricType.IRIS: 0.95,
            BiometricType.VOICE: 0.75,
            BiometricType.PALM: 0.85,
            BiometricType.RETINA: 0.95,
            BiometricType.BEHAVIORAL: 0.70
        }
    
    def enroll_biometric(
        self,
        user_id: str,
        biometric_type: BiometricType,
        biometric_data: bytes,
        quality_score: float
    ) -> BiometricTemplate:
        """Enroll biometric template
        
        Args:
            user_id: User identifier
            biometric_type: Type of biometric
            biometric_data: Raw biometric data
            quality_score: Quality score (0.0-1.0)
            
        Returns:
            BiometricTemplate: Enrolled template
        """
        
        try:
            # Generate template ID
            template_id = f"bio_{user_id}_{biometric_type}_{uuid.uuid4().hex[:8]}"
            
            # Process and encrypt biometric data
            processed_data = self._process_biometric_data(biometric_data, biometric_type)
            encrypted_data = self._encrypt_template(processed_data)
            
            # Create template
            template = BiometricTemplate(
                template_id=template_id,
                biometric_type=biometric_type,
                template_data=encrypted_data,
                quality_score=quality_score
            )
            
            self.logger.info(f"Enrolled {biometric_type} template for user {user_id}")
            return template
            
        except Exception as e:
            self.logger.error(f"Biometric enrollment failed: {str(e)}")
            raise
    
    def verify_biometric(
        self,
        template: BiometricTemplate,
        biometric_data: bytes
    ) -> Tuple[bool, float]:
        """Verify biometric against template
        
        Args:
            template: Stored biometric template
            biometric_data: Live biometric data
            
        Returns:
            Tuple[bool, float]: (match_result, confidence_score)
        """
        
        try:
            # Decrypt template
            stored_template = self._decrypt_template(template.template_data)
            
            # Process live biometric data
            processed_data = self._process_biometric_data(biometric_data, template.biometric_type)
            
            # Perform matching
            confidence_score = self._match_biometric_templates(
                stored_template,
                processed_data,
                template.biometric_type
            )
            
            # Check against threshold
            threshold = self.match_thresholds.get(template.biometric_type, 0.80)
            is_match = confidence_score >= threshold
            
            # Update template usage
            if is_match:
                template.last_used = datetime.utcnow()
                template.usage_count += 1
            
            self.logger.info(
                f"Biometric verification: {template.biometric_type}, "
                f"Score: {confidence_score:.3f}, Match: {is_match}"
            )
            
            return is_match, confidence_score
            
        except Exception as e:
            self.logger.error(f"Biometric verification failed: {str(e)}")
            return False, 0.0
    
    def _process_biometric_data(self, data: bytes, biometric_type: BiometricType) -> bytes:
        """Process raw biometric data into template format
        
        Note: This is a simplified implementation. In production,
        use specialized biometric processing libraries.
        """
        
        # Simulate biometric processing
        if biometric_type == BiometricType.FINGERPRINT:
            # Simulate minutiae extraction
            processed = hashlib.sha256(data + b"fingerprint_processing").digest()
        elif biometric_type == BiometricType.FACE:
            # Simulate facial feature extraction
            processed = hashlib.sha256(data + b"face_processing").digest()
        elif biometric_type == BiometricType.IRIS:
            # Simulate iris pattern extraction
            processed = hashlib.sha256(data + b"iris_processing").digest()
        else:
            # Generic processing
            processed = hashlib.sha256(data + biometric_type.encode()).digest()
        
        return processed
    
    def _encrypt_template(self, template_data: bytes) -> bytes:
        """Encrypt biometric template"""
        
        fernet = Fernet(base64.urlsafe_b64encode(self.encryption_key))
        return fernet.encrypt(template_data)
    
    def _decrypt_template(self, encrypted_data: bytes) -> bytes:
        """Decrypt biometric template"""
        
        fernet = Fernet(base64.urlsafe_b64encode(self.encryption_key))
        return fernet.decrypt(encrypted_data)
    
    def _match_biometric_templates(
        self,
        template1: bytes,
        template2: bytes,
        biometric_type: BiometricType
    ) -> float:
        """Match two biometric templates
        
        Note: This is a simplified implementation. In production,
        use specialized biometric matching algorithms.
        """
        
        # Simulate biometric matching
        # In reality, this would use sophisticated algorithms
        # specific to each biometric type
        
        # Calculate similarity (simplified)
        similarity = 0.0
        
        if len(template1) == len(template2):
            matching_bytes = sum(1 for a, b in zip(template1, template2) if a == b)
            similarity = matching_bytes / len(template1)
        
        # Add some randomness to simulate real-world variance
        import random
        variance = random.uniform(-0.1, 0.1)
        similarity = max(0.0, min(1.0, similarity + variance))
        
        return similarity

class AuthenticationManager:
    """Advanced Authentication Manager for Snash.World Security Framework
    
    Provides comprehensive user authentication, session management,
    multi-factor authentication, and biometric authentication.
    """
    
    def __init__(self, storage_path: str = "./auth", encryption_key: Optional[bytes] = None):
        self.logger = logging.getLogger(__name__)
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize encryption
        if encryption_key is None:
            encryption_key = secrets.token_bytes(32)
        self.encryption_key = encryption_key
        
        # Initialize password context
        self.pwd_context = CryptContext(
            schemes=["argon2", "scrypt", "pbkdf2_sha256"],
            default="argon2",
            argon2__memory_cost=65536,
            argon2__time_cost=3,
            argon2__parallelism=1
        )
        
        # Initialize biometric authenticator
        self.biometric_auth = BiometricAuthenticator(encryption_key)
        
        # Initialize password policy
        self.password_policy = PasswordPolicy()
        
        # Storage
        self.users: Dict[str, UserCredentials] = {}
        self.sessions: Dict[str, AuthenticationSession] = {}
        self.auth_attempts: List[AuthenticationAttempt] = []
        
        # JWT settings
        self.jwt_secret = base64.urlsafe_b64encode(encryption_key).decode('utf-8')
        self.jwt_algorithm = "HS256"
        self.jwt_expiration = timedelta(hours=8)
        
        # Rate limiting
        self.rate_limits: Dict[str, List[datetime]] = defaultdict(list)
        self.max_attempts_per_minute = 5
        
        # Load existing data
        self._load_users()
        
        # Start background tasks
        self._start_background_tasks()
        
        self.logger.info("AuthenticationManager initialized")
    
    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        role: UserRole = UserRole.USER,
        security_level: SecurityLevel = SecurityLevel.MEDIUM
    ) -> str:
        """Create new user account
        
        Args:
            username: Username
            email: Email address
            password: Password
            role: User role
            security_level: Security level
            
        Returns:
            str: User ID
        """
        
        try:
            # Validate input
            if not username or not email or not password:
                raise ValueError("Username, email, and password are required")
            
            # Check if user exists
            if self._user_exists(username, email):
                raise ValueError("User already exists")
            
            # Validate password
            user_info = {"username": username, "email": email}
            is_valid, errors = self.password_policy.validate_password(password, user_info)
            if not is_valid:
                raise ValueError(f"Password validation failed: {'; '.join(errors)}")
            
            # Generate user ID
            user_id = f"user_{uuid.uuid4().hex}"
            
            # Hash password
            password_hash = self.pwd_context.hash(password)
            
            # Create user credentials
            credentials = UserCredentials(
                user_id=user_id,
                username=username,
                email=email,
                password_hash=password_hash,
                role=role,
                security_level=security_level,
                last_password_change=datetime.utcnow()
            )
            
            # Store user
            self.users[user_id] = credentials
            self._save_user(credentials)
            
            self.logger.info(f"Created user: {username} ({user_id})")
            return user_id
            
        except Exception as e:
            self.logger.error(f"User creation failed: {str(e)}")
            raise
    
    def authenticate_user(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None
    ) -> Tuple[AuthenticationStatus, Optional[str], Optional[str]]:
        """Authenticate user with password
        
        Args:
            username: Username or email
            password: Password
            ip_address: Client IP address
            user_agent: User agent string
            device_fingerprint: Device fingerprint
            
        Returns:
            Tuple[AuthenticationStatus, Optional[str], Optional[str]]: 
            (status, session_id, mfa_token)
        """
        
        attempt_id = f"auth_{uuid.uuid4().hex}"
        
        try:
            # Rate limiting check
            if not self._check_rate_limit(ip_address or "unknown"):
                self._log_auth_attempt(
                    attempt_id, None, username, AuthenticationStatus.BLOCKED,
                    ip_address, user_agent, device_fingerprint,
                    "Rate limit exceeded"
                )
                return AuthenticationStatus.BLOCKED, None, None
            
            # Find user
            user = self._find_user(username)
            if not user:
                self._log_auth_attempt(
                    attempt_id, None, username, AuthenticationStatus.FAILED,
                    ip_address, user_agent, device_fingerprint,
                    "User not found"
                )
                return AuthenticationStatus.FAILED, None, None
            
            # Check account status
            if not user.is_active:
                self._log_auth_attempt(
                    attempt_id, user.user_id, username, AuthenticationStatus.FAILED,
                    ip_address, user_agent, device_fingerprint,
                    "Account inactive"
                )
                return AuthenticationStatus.FAILED, None, None
            
            if user.is_account_locked():
                self._log_auth_attempt(
                    attempt_id, user.user_id, username, AuthenticationStatus.LOCKED,
                    ip_address, user_agent, device_fingerprint,
                    "Account locked"
                )
                return AuthenticationStatus.LOCKED, None, None
            
            # Verify password
            if not self.pwd_context.verify(password, user.password_hash):
                user.increment_failed_attempts()
                self._save_user(user)
                
                self._log_auth_attempt(
                    attempt_id, user.user_id, username, AuthenticationStatus.FAILED,
                    ip_address, user_agent, device_fingerprint,
                    "Invalid password"
                )
                return AuthenticationStatus.FAILED, None, None
            
            # Reset failed attempts on successful password verification
            user.reset_failed_attempts()
            user.last_login = datetime.utcnow()
            self._save_user(user)
            
            # Check if MFA is required
            if user.mfa_enabled or user.require_mfa:
                # Generate MFA token
                mfa_token = self._generate_mfa_token(user.user_id)
                
                self._log_auth_attempt(
                    attempt_id, user.user_id, username, AuthenticationStatus.PENDING_MFA,
                    ip_address, user_agent, device_fingerprint
                )
                
                return AuthenticationStatus.PENDING_MFA, None, mfa_token
            
            # Create session
            session_id = self._create_session(
                user, AuthenticationMethod.PASSWORD,
                ip_address, user_agent, device_fingerprint
            )
            
            self._log_auth_attempt(
                attempt_id, user.user_id, username, AuthenticationStatus.SUCCESS,
                ip_address, user_agent, device_fingerprint
            )
            
            return AuthenticationStatus.SUCCESS, session_id, None
            
        except Exception as e:
            self.logger.error(f"Authentication failed: {str(e)}")
            self._log_auth_attempt(
                attempt_id, None, username, AuthenticationStatus.FAILED,
                ip_address, user_agent, device_fingerprint,
                f"System error: {str(e)}"
            )
            return AuthenticationStatus.FAILED, None, None
    
    def verify_mfa(
        self,
        mfa_token: str,
        mfa_code: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None
    ) -> Tuple[AuthenticationStatus, Optional[str]]:
        """Verify MFA code
        
        Args:
            mfa_token: MFA token from initial authentication
            mfa_code: MFA code from authenticator app
            ip_address: Client IP address
            user_agent: User agent string
            device_fingerprint: Device fingerprint
            
        Returns:
            Tuple[AuthenticationStatus, Optional[str]]: (status, session_id)
        """
        
        try:
            # Decode MFA token
            try:
                payload = jwt.decode(mfa_token, self.jwt_secret, algorithms=[self.jwt_algorithm])
                user_id = payload.get("user_id")
                token_type = payload.get("type")
                
                if token_type != "mfa" or not user_id:
                    return AuthenticationStatus.FAILED, None
                    
            except jwt.InvalidTokenError:
                return AuthenticationStatus.FAILED, None
            
            # Get user
            user = self.users.get(user_id)
            if not user or not user.mfa_secret:
                return AuthenticationStatus.FAILED, None
            
            # Verify TOTP code
            totp = pyotp.TOTP(user.mfa_secret)
            if not totp.verify(mfa_code, valid_window=1):
                # Check backup codes
                if mfa_code not in user.mfa_backup_codes:
                    return AuthenticationStatus.FAILED, None
                else:
                    # Remove used backup code
                    user.mfa_backup_codes.remove(mfa_code)
                    self._save_user(user)
            
            # Create session
            session_id = self._create_session(
                user, AuthenticationMethod.MFA,
                ip_address, user_agent, device_fingerprint,
                mfa_verified=True
            )
            
            return AuthenticationStatus.SUCCESS, session_id
            
        except Exception as e:
            self.logger.error(f"MFA verification failed: {str(e)}")
            return AuthenticationStatus.FAILED, None
    
    def authenticate_biometric(
        self,
        username: str,
        biometric_type: BiometricType,
        biometric_data: bytes,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None
    ) -> Tuple[AuthenticationStatus, Optional[str]]:
        """Authenticate user with biometric
        
        Args:
            username: Username or email
            biometric_type: Type of biometric
            biometric_data: Biometric data
            ip_address: Client IP address
            user_agent: User agent string
            device_fingerprint: Device fingerprint
            
        Returns:
            Tuple[AuthenticationStatus, Optional[str]]: (status, session_id)
        """
        
        try:
            # Find user
            user = self._find_user(username)
            if not user or not user.is_active or user.is_account_locked():
                return AuthenticationStatus.FAILED, None
            
            # Check if biometric authentication is allowed
            if AuthenticationMethod.BIOMETRIC not in user.allowed_auth_methods:
                return AuthenticationStatus.FAILED, None
            
            # Find matching biometric templates
            matching_templates = [
                template for template in user.biometric_templates
                if template.biometric_type == biometric_type and template.is_active
            ]
            
            if not matching_templates:
                return AuthenticationStatus.FAILED, None
            
            # Try to match against all templates
            best_match = False
            best_confidence = 0.0
            
            for template in matching_templates:
                is_match, confidence = self.biometric_auth.verify_biometric(
                    template, biometric_data
                )
                
                if is_match and confidence > best_confidence:
                    best_match = True
                    best_confidence = confidence
            
            if not best_match:
                user.increment_failed_attempts()
                self._save_user(user)
                return AuthenticationStatus.FAILED, None
            
            # Reset failed attempts and update login time
            user.reset_failed_attempts()
            user.last_login = datetime.utcnow()
            self._save_user(user)
            
            # Create session
            session_id = self._create_session(
                user, AuthenticationMethod.BIOMETRIC,
                ip_address, user_agent, device_fingerprint
            )
            
            return AuthenticationStatus.SUCCESS, session_id
            
        except Exception as e:
            self.logger.error(f"Biometric authentication failed: {str(e)}")
            return AuthenticationStatus.FAILED, None
    
    def create_session(
        self,
        user_id: str,
        auth_method: AuthenticationMethod = AuthenticationMethod.PASSWORD,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None,
        mfa_verified: bool = False
    ) -> Optional[str]:
        """Create authentication session
        
        Args:
            user_id: User identifier
            auth_method: Authentication method used
            ip_address: Client IP address
            user_agent: User agent string
            device_fingerprint: Device fingerprint
            mfa_verified: Whether MFA was verified
            
        Returns:
            Optional[str]: Session ID
        """
        
        try:
            user = self.users.get(user_id)
            if not user:
                return None
            
            return self._create_session(
                user, auth_method, ip_address, user_agent,
                device_fingerprint, mfa_verified
            )
            
        except Exception as e:
            self.logger.error(f"Session creation failed: {str(e)}")
            return None
    
    def validate_session(self, session_id: str) -> Optional[AuthenticationSession]:
        """Validate session
        
        Args:
            session_id: Session identifier
            
        Returns:
            Optional[AuthenticationSession]: Session if valid
        """
        
        session = self.sessions.get(session_id)
        if session and session.is_valid():
            session.update_activity()
            return session
        
        # Clean up invalid session
        if session:
            del self.sessions[session_id]
        
        return None
    
    def terminate_session(self, session_id: str) -> bool:
        """Terminate session
        
        Args:
            session_id: Session identifier
            
        Returns:
            bool: Termination success
        """
        
        session = self.sessions.get(session_id)
        if session:
            session.terminate()
            del self.sessions[session_id]
            self.logger.info(f"Terminated session: {session_id}")
            return True
        
        return False
    
    def terminate_user_sessions(self, user_id: str) -> int:
        """Terminate all sessions for user
        
        Args:
            user_id: User identifier
            
        Returns:
            int: Number of sessions terminated
        """
        
        terminated_count = 0
        sessions_to_remove = []
        
        for session_id, session in self.sessions.items():
            if session.user_id == user_id:
                session.terminate()
                sessions_to_remove.append(session_id)
                terminated_count += 1
        
        for session_id in sessions_to_remove:
            del self.sessions[session_id]
        
        self.logger.info(f"Terminated {terminated_count} sessions for user {user_id}")
        return terminated_count
    
    def setup_mfa(self, user_id: str) -> Tuple[str, List[str]]:
        """Setup MFA for user
        
        Args:
            user_id: User identifier
            
        Returns:
            Tuple[str, List[str]]: (secret_key, backup_codes)
        """
        
        try:
            user = self.users.get(user_id)
            if not user:
                raise ValueError("User not found")
            
            # Generate TOTP secret
            secret = pyotp.random_base32()
            
            # Generate backup codes
            backup_codes = [secrets.token_hex(4).upper() for _ in range(10)]
            
            # Update user
            user.mfa_secret = secret
            user.mfa_backup_codes = backup_codes
            user.mfa_enabled = True
            user.updated_at = datetime.utcnow()
            
            self._save_user(user)
            
            self.logger.info(f"MFA setup completed for user {user_id}")
            return secret, backup_codes
            
        except Exception as e:
            self.logger.error(f"MFA setup failed: {str(e)}")
            raise
    
    def disable_mfa(self, user_id: str) -> bool:
        """Disable MFA for user
        
        Args:
            user_id: User identifier
            
        Returns:
            bool: Success status
        """
        
        try:
            user = self.users.get(user_id)
            if not user:
                return False
            
            user.mfa_enabled = False
            user.mfa_secret = None
            user.mfa_backup_codes = []
            user.updated_at = datetime.utcnow()
            
            self._save_user(user)
            
            self.logger.info(f"MFA disabled for user {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"MFA disable failed: {str(e)}")
            return False
    
    def enroll_biometric(
        self,
        user_id: str,
        biometric_type: BiometricType,
        biometric_data: bytes,
        quality_score: float
    ) -> bool:
        """Enroll biometric template for user
        
        Args:
            user_id: User identifier
            biometric_type: Type of biometric
            biometric_data: Biometric data
            quality_score: Quality score
            
        Returns:
            bool: Enrollment success
        """
        
        try:
            user = self.users.get(user_id)
            if not user:
                return False
            
            # Enroll biometric
            template = self.biometric_auth.enroll_biometric(
                user_id, biometric_type, biometric_data, quality_score
            )
            
            # Add to user
            user.add_biometric_template(template)
            
            # Enable biometric authentication
            user.allowed_auth_methods.add(AuthenticationMethod.BIOMETRIC)
            
            self._save_user(user)
            
            self.logger.info(f"Enrolled {biometric_type} for user {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Biometric enrollment failed: {str(e)}")
            return False
    
    def change_password(
        self,
        user_id: str,
        old_password: str,
        new_password: str
    ) -> bool:
        """Change user password
        
        Args:
            user_id: User identifier
            old_password: Current password
            new_password: New password
            
        Returns:
            bool: Change success
        """
        
        try:
            user = self.users.get(user_id)
            if not user:
                return False
            
            # Verify old password
            if not self.pwd_context.verify(old_password, user.password_hash):
                return False
            
            # Validate new password
            user_info = {"username": user.username, "email": user.email}
            is_valid, errors = self.password_policy.validate_password(new_password, user_info)
            if not is_valid:
                raise ValueError(f"Password validation failed: {'; '.join(errors)}")
            
            # Hash new password
            new_hash = self.pwd_context.hash(new_password)
            
            # Update user
            user.password_hash = new_hash
            user.last_password_change = datetime.utcnow()
            user.updated_at = datetime.utcnow()
            
            self._save_user(user)
            
            # Terminate all existing sessions
            self.terminate_user_sessions(user_id)
            
            self.logger.info(f"Password changed for user {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Password change failed: {str(e)}")
            return False
    
    def generate_jwt_token(self, session_id: str) -> Optional[str]:
        """Generate JWT token for session
        
        Args:
            session_id: Session identifier
            
        Returns:
            Optional[str]: JWT token
        """
        
        try:
            session = self.validate_session(session_id)
            if not session:
                return None
            
            payload = {
                "session_id": session_id,
                "user_id": session.user_id,
                "username": session.username,
                "role": session.role,
                "permissions": list(session.permissions),
                "iat": datetime.utcnow(),
                "exp": session.expires_at,
                "iss": "snash.world",
                "aud": "connect_by_snash"
            }
            
            token = jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
            return token
            
        except Exception as e:
            self.logger.error(f"JWT token generation failed: {str(e)}")
            return None
    
    def validate_jwt_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate JWT token
        
        Args:
            token: JWT token
            
        Returns:
            Optional[Dict[str, Any]]: Token payload if valid
        """
        
        try:
            payload = jwt.decode(token, self.jwt_secret, algorithms=[self.jwt_algorithm])
            
            # Validate session still exists
            session_id = payload.get("session_id")
            if session_id and not self.validate_session(session_id):
                return None
            
            return payload
            
        except jwt.InvalidTokenError:
            return None
        except Exception as e:
            self.logger.error(f"JWT token validation failed: {str(e)}")
            return None
    
    def get_user_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user information
        
        Args:
            user_id: User identifier
            
        Returns:
            Optional[Dict[str, Any]]: User information
        """
        
        user = self.users.get(user_id)
        if not user:
            return None
        
        return {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "security_level": user.security_level,
            "is_active": user.is_active,
            "is_locked": user.is_account_locked(),
            "mfa_enabled": user.mfa_enabled,
            "biometric_types": list(set(t.biometric_type for t in user.biometric_templates if t.is_active)),
            "created_at": user.created_at.isoformat(),
            "last_login": user.last_login.isoformat() if user.last_login else None,
            "last_password_change": user.last_password_change.isoformat() if user.last_password_change else None
        }
    
    def list_active_sessions(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List active sessions
        
        Args:
            user_id: Filter by user ID
            
        Returns:
            List[Dict[str, Any]]: Active sessions
        """
        
        sessions = []
        
        for session_id, session in self.sessions.items():
            if session.is_valid() and (user_id is None or session.user_id == user_id):
                sessions.append({
                    "session_id": session_id,
                    "user_id": session.user_id,
                    "username": session.username,
                    "created_at": session.created_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "expires_at": session.expires_at.isoformat(),
                    "auth_method": session.auth_method,
                    "mfa_verified": session.mfa_verified,
                    "ip_address": session.ip_address,
                    "user_agent": session.user_agent
                })
        
        return sessions
    
    def get_authentication_statistics(self) -> Dict[str, Any]:
        """Get authentication statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        now = datetime.utcnow()
        last_24h = now - timedelta(hours=24)
        last_7d = now - timedelta(days=7)
        
        # Filter recent attempts
        recent_attempts_24h = [a for a in self.auth_attempts if a.timestamp >= last_24h]
        recent_attempts_7d = [a for a in self.auth_attempts if a.timestamp >= last_7d]
        
        # Count by status
        status_counts_24h = defaultdict(int)
        status_counts_7d = defaultdict(int)
        
        for attempt in recent_attempts_24h:
            status_counts_24h[attempt.status] += 1
        
        for attempt in recent_attempts_7d:
            status_counts_7d[attempt.status] += 1
        
        return {
            "total_users": len(self.users),
            "active_sessions": len([s for s in self.sessions.values() if s.is_valid()]),
            "authentication_attempts": {
                "last_24h": {
                    "total": len(recent_attempts_24h),
                    "by_status": dict(status_counts_24h)
                },
                "last_7d": {
                    "total": len(recent_attempts_7d),
                    "by_status": dict(status_counts_7d)
                }
            },
            "users_with_mfa": len([u for u in self.users.values() if u.mfa_enabled]),
            "users_with_biometrics": len([u for u in self.users.values() if u.biometric_templates]),
            "locked_accounts": len([u for u in self.users.values() if u.is_account_locked()])
        }
    
    def _user_exists(self, username: str, email: str) -> bool:
        """Check if user exists"""
        
        for user in self.users.values():
            if user.username == username or user.email == email:
                return True
        return False
    
    def _find_user(self, identifier: str) -> Optional[UserCredentials]:
        """Find user by username or email"""
        
        for user in self.users.values():
            if user.username == identifier or user.email == identifier:
                return user
        return None
    
    def _check_rate_limit(self, identifier: str) -> bool:
        """Check rate limiting"""
        
        now = datetime.utcnow()
        minute_ago = now - timedelta(minutes=1)
        
        # Clean old attempts
        self.rate_limits[identifier] = [
            timestamp for timestamp in self.rate_limits[identifier]
            if timestamp > minute_ago
        ]
        
        # Check limit
        if len(self.rate_limits[identifier]) >= self.max_attempts_per_minute:
            return False
        
        # Add current attempt
        self.rate_limits[identifier].append(now)
        return True
    
    def _generate_mfa_token(self, user_id: str) -> str:
        """Generate MFA token"""
        
        payload = {
            "user_id": user_id,
            "type": "mfa",
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=5)
        }
        
        return jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
    
    def _create_session(
        self,
        user: UserCredentials,
        auth_method: AuthenticationMethod,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None,
        mfa_verified: bool = False
    ) -> str:
        """Create authentication session"""
        
        session_id = f"sess_{uuid.uuid4().hex}"
        
        session = AuthenticationSession(
            session_id=session_id,
            user_id=user.user_id,
            username=user.username,
            auth_method=auth_method,
            mfa_verified=mfa_verified,
            security_level=user.security_level,
            ip_address=ip_address,
            user_agent=user_agent,
            device_fingerprint=device_fingerprint,
            role=user.role,
            permissions=user.permissions.copy()
        )
        
        self.sessions[session_id] = session
        
        self.logger.info(f"Created session {session_id} for user {user.username}")
        return session_id
    
    def _log_auth_attempt(
        self,
        attempt_id: str,
        user_id: Optional[str],
        username: str,
        status: AuthenticationStatus,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None,
        failure_reason: Optional[str] = None
    ):
        """Log authentication attempt"""
        
        attempt = AuthenticationAttempt(
            attempt_id=attempt_id,
            user_id=user_id,
            username=username,
            status=status,
            ip_address=ip_address,
            user_agent=user_agent,
            device_fingerprint=device_fingerprint,
            failure_reason=failure_reason
        )
        
        self.auth_attempts.append(attempt)
        
        # Keep only recent attempts (last 30 days)
        cutoff = datetime.utcnow() - timedelta(days=30)
        self.auth_attempts = [a for a in self.auth_attempts if a.timestamp > cutoff]
    
    def _save_user(self, user: UserCredentials):
        """Save user to storage"""
        
        try:
            user_file = self.storage_path / f"{user.user_id}.json"
            
            # Prepare user data for serialization
            user_data = {
                "user_id": user.user_id,
                "username": user.username,
                "email": user.email,
                "password_hash": user.password_hash,
                "password_salt": user.password_salt,
                "password_algorithm": user.password_algorithm,
                "mfa_enabled": user.mfa_enabled,
                "mfa_secret": user.mfa_secret,
                "mfa_backup_codes": user.mfa_backup_codes,
                "biometric_templates": [t.to_dict() for t in user.biometric_templates],
                "is_active": user.is_active,
                "is_locked": user.is_locked,
                "failed_attempts": user.failed_attempts,
                "last_failed_attempt": user.last_failed_attempt.isoformat() if user.last_failed_attempt else None,
                "locked_until": user.locked_until.isoformat() if user.locked_until else None,
                "security_level": user.security_level,
                "require_mfa": user.require_mfa,
                "allowed_auth_methods": list(user.allowed_auth_methods),
                "created_at": user.created_at.isoformat(),
                "updated_at": user.updated_at.isoformat(),
                "last_login": user.last_login.isoformat() if user.last_login else None,
                "last_password_change": user.last_password_change.isoformat() if user.last_password_change else None,
                "role": user.role,
                "permissions": list(user.permissions)
            }
            
            with open(user_file, "w") as f:
                json.dump(user_data, f, indent=2)
            
            # Set secure permissions
            os.chmod(user_file, 0o600)
            
        except Exception as e:
            self.logger.error(f"Failed to save user {user.user_id}: {str(e)}")
    
    def _load_users(self):
        """Load users from storage"""
        
        try:
            user_files = list(self.storage_path.glob("*.json"))
            
            for user_file in user_files:
                try:
                    with open(user_file, "r") as f:
                        user_data = json.load(f)
                    
                    # Reconstruct biometric templates
                    biometric_templates = [
                        BiometricTemplate.from_dict(t) for t in user_data.get("biometric_templates", [])
                    ]
                    
                    user = UserCredentials(
                        user_id=user_data["user_id"],
                        username=user_data["username"],
                        email=user_data["email"],
                        password_hash=user_data.get("password_hash"),
                        password_salt=user_data.get("password_salt"),
                        password_algorithm=user_data.get("password_algorithm", "argon2"),
                        mfa_enabled=user_data.get("mfa_enabled", False),
                        mfa_secret=user_data.get("mfa_secret"),
                        mfa_backup_codes=user_data.get("mfa_backup_codes", []),
                        biometric_templates=biometric_templates,
                        is_active=user_data.get("is_active", True),
                        is_locked=user_data.get("is_locked", False),
                        failed_attempts=user_data.get("failed_attempts", 0),
                        last_failed_attempt=datetime.fromisoformat(user_data["last_failed_attempt"]) if user_data.get("last_failed_attempt") else None,
                        locked_until=datetime.fromisoformat(user_data["locked_until"]) if user_data.get("locked_until") else None,
                        security_level=SecurityLevel(user_data.get("security_level", SecurityLevel.MEDIUM)),
                        require_mfa=user_data.get("require_mfa", False),
                        allowed_auth_methods=set(AuthenticationMethod(m) for m in user_data.get("allowed_auth_methods", ["password"])),
                        created_at=datetime.fromisoformat(user_data["created_at"]),
                        updated_at=datetime.fromisoformat(user_data["updated_at"]),
                        last_login=datetime.fromisoformat(user_data["last_login"]) if user_data.get("last_login") else None,
                        last_password_change=datetime.fromisoformat(user_data["last_password_change"]) if user_data.get("last_password_change") else None,
                        role=UserRole(user_data.get("role", UserRole.USER)),
                        permissions=set(user_data.get("permissions", []))
                    )
                    
                    self.users[user.user_id] = user
                    
                except Exception as e:
                    self.logger.error(f"Failed to load user from {user_file}: {str(e)}")
            
            self.logger.info(f"Loaded {len(self.users)} users from storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load users: {str(e)}")
    
    def _start_background_tasks(self):
        """Start background maintenance tasks"""
        
        def cleanup_task():
            """Background cleanup task"""
            while True:
                try:
                    # Clean expired sessions
                    expired_sessions = []
                    for session_id, session in self.sessions.items():
                        if not session.is_valid():
                            expired_sessions.append(session_id)
                    
                    for session_id in expired_sessions:
                        del self.sessions[session_id]
                    
                    if expired_sessions:
                        self.logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")
                    
                    # Clean old authentication attempts
                    cutoff = datetime.utcnow() - timedelta(days=30)
                    old_count = len(self.auth_attempts)
                    self.auth_attempts = [a for a in self.auth_attempts if a.timestamp > cutoff]
                    
                    if len(self.auth_attempts) < old_count:
                        self.logger.info(f"Cleaned up {old_count - len(self.auth_attempts)} old auth attempts")
                    
                    # Clean rate limit data
                    minute_ago = datetime.utcnow() - timedelta(minutes=1)
                    for identifier in list(self.rate_limits.keys()):
                        self.rate_limits[identifier] = [
                            timestamp for timestamp in self.rate_limits[identifier]
                            if timestamp > minute_ago
                        ]
                        
                        if not self.rate_limits[identifier]:
                            del self.rate_limits[identifier]
                    
                    # Sleep for 5 minutes
                    time.sleep(300)
                    
                except Exception as e:
                    self.logger.error(f"Background cleanup task error: {str(e)}")
                    time.sleep(60)  # Sleep for 1 minute on error
        
        # Start cleanup thread
        cleanup_thread = threading.Thread(target=cleanup_task, daemon=True)
        cleanup_thread.start()
        
        self.logger.info("Background tasks started")

# Authentication decorators and utilities

def require_authentication(auth_manager: AuthenticationManager):
    """Decorator to require authentication"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract session ID from request (implementation depends on web framework)
            session_id = kwargs.get('session_id') or (args[0].get('session_id') if args else None)
            
            if not session_id:
                raise ValueError("Authentication required")
            
            session = auth_manager.validate_session(session_id)
            if not session:
                raise ValueError("Invalid or expired session")
            
            # Add session to kwargs
            kwargs['session'] = session
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

def require_role(auth_manager: AuthenticationManager, required_role: UserRole):
    """Decorator to require specific role"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            session = kwargs.get('session')
            if not session:
                # Try to get session from session_id
                session_id = kwargs.get('session_id') or (args[0].get('session_id') if args else None)
                if session_id:
                    session = auth_manager.validate_session(session_id)
            
            if not session:
                raise ValueError("Authentication required")
            
            if session.role != required_role and session.role != UserRole.ADMIN:
                raise ValueError(f"Role {required_role} required")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

def require_permission(auth_manager: AuthenticationManager, required_permission: str):
    """Decorator to require specific permission"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            session = kwargs.get('session')
            if not session:
                # Try to get session from session_id
                session_id = kwargs.get('session_id') or (args[0].get('session_id') if args else None)
                if session_id:
                    session = auth_manager.validate_session(session_id)
            
            if not session:
                raise ValueError("Authentication required")
            
            if required_permission not in session.permissions and session.role != UserRole.ADMIN:
                raise ValueError(f"Permission {required_permission} required")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

def require_mfa(auth_manager: AuthenticationManager):
    """Decorator to require MFA verification"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            session = kwargs.get('session')
            if not session:
                # Try to get session from session_id
                session_id = kwargs.get('session_id') or (args[0].get('session_id') if args else None)
                if session_id:
                    session = auth_manager.validate_session(session_id)
            
            if not session:
                raise ValueError("Authentication required")
            
            if not session.mfa_verified:
                raise ValueError("MFA verification required")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

# Example usage and testing
if __name__ == "__main__":
    # Initialize authentication manager
    auth_manager = AuthenticationManager()
    
    # Create test user
    user_id = auth_manager.create_user(
        username="testuser",
        email="test@example.com",
        password="SecurePassword123!",
        role=UserRole.USER
    )
    
    print(f"Created user: {user_id}")
    
    # Test authentication
    status, session_id, mfa_token = auth_manager.authenticate_user(
        username="testuser",
        password="SecurePassword123!",
        ip_address="127.0.0.1"
    )
    
    print(f"Authentication status: {status}")
    if session_id:
        print(f"Session ID: {session_id}")
        
        # Generate JWT token
        jwt_token = auth_manager.generate_jwt_token(session_id)
        print(f"JWT Token: {jwt_token[:50]}...")
        
        # Validate JWT token
        payload = auth_manager.validate_jwt_token(jwt_token)
        print(f"JWT Payload: {payload}")
    
    # Get user info
    user_info = auth_manager.get_user_info(user_id)
    print(f"User info: {user_info}")
    
    # Get statistics
    stats = auth_manager.get_authentication_statistics()
    print(f"Statistics: {stats}")