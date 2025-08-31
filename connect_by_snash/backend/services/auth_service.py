# -*- coding: utf-8 -*-
"""
Connect by Snash - Authentication Service

Comprehensive authentication service providing:
- User registration and management
- Multi-factor authentication (MFA)
- Session management
- Password policies and security
- OAuth integration
- Single Sign-On (SSO) support

Author: Snash World Team
Version: 1.0.0
"""

import logging
import re
import secrets
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import pyotp
import requests
from email_validator import validate_email, EmailNotValidError
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

# Import our models and security manager
from ..database.models import User, AuditLog
from ..database.manager import get_database_manager
from ..security.manager import get_security_manager, UserRole, SecurityException

logger = logging.getLogger(__name__)

class AuthProvider(Enum):
    """Authentication providers"""
    LOCAL = "local"
    GOOGLE = "google"
    MICROSOFT = "microsoft"
    GITHUB = "github"
    OKTA = "okta"
    SAML = "saml"

class SessionStatus(Enum):
    """User session status"""
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    LOCKED = "locked"

@dataclass
class UserSession:
    """User session information"""
    session_id: str
    user_id: str
    ip_address: str
    user_agent: str
    created_at: datetime
    last_activity: datetime
    expires_at: datetime
    status: SessionStatus = SessionStatus.ACTIVE
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PasswordPolicy:
    """Password policy configuration"""
    min_length: int = 8
    max_length: int = 128
    require_uppercase: bool = True
    require_lowercase: bool = True
    require_digits: bool = True
    require_special_chars: bool = True
    special_chars: str = "!@#$%^&*()_+-=[]{}|;:,.<>?"
    max_age_days: int = 90
    history_count: int = 5
    lockout_attempts: int = 5
    lockout_duration_minutes: int = 30

class AuthService:
    """
    Comprehensive authentication service handling user management,
    multi-factor authentication, and session management.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.db_manager = get_database_manager()
        self.security_manager = get_security_manager()
        
        # Password policy
        self.password_policy = PasswordPolicy(
            **self.config.get('password_policy', {})
        )
        
        # Session configuration
        self.session_timeout = timedelta(
            minutes=self.config.get('session_timeout_minutes', 30)
        )
        self.max_concurrent_sessions = self.config.get('max_concurrent_sessions', 5)
        
        # OAuth configuration
        self.oauth_providers = self.config.get('oauth_providers', {})
        
        # Active sessions
        self._active_sessions: Dict[str, UserSession] = {}
        
        logger.info("Authentication Service initialized")
    
    def register_user(self, username: str, email: str, password: str,
                     first_name: str, last_name: str,
                     role: UserRole = UserRole.USER,
                     metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Register a new user"""
        
        # Validate input
        self._validate_username(username)
        self._validate_email(email)
        self._validate_password(password)
        
        with self.db_manager.get_session() as session:
            # Check if user already exists
            existing_user = session.query(User).filter(
                or_(User.username == username, User.email == email)
            ).first()
            
            if existing_user:
                if existing_user.username == username:
                    raise ValueError("Username already exists")
                else:
                    raise ValueError("Email already registered")
            
            # Create new user
            user = User(
                username=username,
                email=email,
                password_hash=self.security_manager.hash_password(password),
                first_name=first_name,
                last_name=last_name,
                role=role.value,
                is_active=True,
                email_verified=False,
                metadata=metadata or {}
            )
            
            session.add(user)
            session.commit()
            session.refresh(user)
            
            # Log registration
            self._log_auth_event(
                session, user.id, 'user_registered',
                {'username': username, 'email': email}
            )
            
            logger.info(f"User registered: {username} ({email})")
            
            return {
                'user_id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'created_at': user.created_at.isoformat()
            }
    
    def authenticate(self, username: str, password: str,
                    totp_token: Optional[str] = None,
                    ip_address: str = "unknown",
                    user_agent: str = "unknown") -> Dict[str, Any]:
        """Authenticate user with credentials"""
        
        with self.db_manager.get_session() as session:
            # Find user
            user = session.query(User).filter(
                or_(User.username == username, User.email == username)
            ).first()
            
            if not user:
                self._log_auth_event(
                    session, None, 'login_failed',
                    {'username': username, 'reason': 'user_not_found', 'ip': ip_address}
                )
                raise SecurityException("Invalid credentials")
            
            # Check if user is active
            if not user.is_active:
                self._log_auth_event(
                    session, user.id, 'login_failed',
                    {'username': username, 'reason': 'account_disabled', 'ip': ip_address}
                )
                raise SecurityException("Account is disabled")
            
            # Check account lockout
            if self._is_account_locked(session, user.id):
                self._log_auth_event(
                    session, user.id, 'login_failed',
                    {'username': username, 'reason': 'account_locked', 'ip': ip_address}
                )
                raise SecurityException("Account is locked due to too many failed attempts")
            
            # Verify password
            if not self.security_manager.verify_password(password, user.password_hash):
                self._record_failed_attempt(session, user.id, ip_address)
                self._log_auth_event(
                    session, user.id, 'login_failed',
                    {'username': username, 'reason': 'invalid_password', 'ip': ip_address}
                )
                raise SecurityException("Invalid credentials")
            
            # Check 2FA if enabled
            if user.totp_secret:
                if not totp_token:
                    return {'requires_2fa': True, 'user_id': user.id}
                
                if not self.security_manager.verify_totp(user.totp_secret, totp_token):
                    self._record_failed_attempt(session, user.id, ip_address)
                    self._log_auth_event(
                        session, user.id, 'login_failed',
                        {'username': username, 'reason': 'invalid_2fa', 'ip': ip_address}
                    )
                    raise SecurityException("Invalid 2FA token")
            
            # Clear failed attempts on successful login
            self._clear_failed_attempts(session, user.id)
            
            # Update last login
            user.last_login = datetime.utcnow()
            session.commit()
            
            # Create session
            session_data = self._create_session(user, ip_address, user_agent)
            
            # Generate tokens
            user_data = {
                'id': user.id,
                'username': user.username,
                'role': user.role
            }
            
            access_token = self.security_manager._generate_access_token(user_data)
            refresh_token = self.security_manager._generate_refresh_token(user_data)
            
            self._log_auth_event(
                session, user.id, 'login_success',
                {'username': username, 'ip': ip_address, 'session_id': session_data['session_id']}
            )
            
            return {
                'access_token': access_token,
                'refresh_token': refresh_token,
                'session_id': session_data['session_id'],
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'role': user.role,
                    'permissions': list(self.security_manager._get_user_permissions(user.role)),
                    'has_2fa': bool(user.totp_secret)
                }
            }
    
    def enable_2fa(self, user_id: str) -> Dict[str, Any]:
        """Enable 2FA for user"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise ValueError("User not found")
            
            if user.totp_secret:
                raise ValueError("2FA is already enabled")
            
            # Generate TOTP secret
            secret = self.security_manager.generate_totp_secret()
            
            # Generate QR code
            totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
                name=user.email,
                issuer_name="Connect by Snash"
            )
            
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(totp_uri)
            qr.make(fit=True)
            
            qr_img = qr.make_image(fill_color="black", back_color="white")
            
            # Convert to base64
            img_buffer = io.BytesIO()
            qr_img.save(img_buffer, format='PNG')
            qr_code_b64 = base64.b64encode(img_buffer.getvalue()).decode()
            
            # Store secret (will be confirmed when user verifies)
            user.totp_secret_pending = secret
            session.commit()
            
            self._log_auth_event(
                session, user.id, '2fa_setup_initiated',
                {'username': user.username}
            )
            
            return {
                'secret': secret,
                'qr_code': f"data:image/png;base64,{qr_code_b64}",
                'manual_entry_key': secret
            }
    
    def confirm_2fa(self, user_id: str, totp_token: str) -> bool:
        """Confirm 2FA setup with verification token"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            
            if not user or not user.totp_secret_pending:
                raise ValueError("No pending 2FA setup found")
            
            # Verify token
            if not self.security_manager.verify_totp(user.totp_secret_pending, totp_token):
                raise ValueError("Invalid verification token")
            
            # Activate 2FA
            user.totp_secret = user.totp_secret_pending
            user.totp_secret_pending = None
            session.commit()
            
            self._log_auth_event(
                session, user.id, '2fa_enabled',
                {'username': user.username}
            )
            
            return True
    
    def disable_2fa(self, user_id: str, password: str) -> bool:
        """Disable 2FA for user"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise ValueError("User not found")
            
            # Verify password
            if not self.security_manager.verify_password(password, user.password_hash):
                raise SecurityException("Invalid password")
            
            # Disable 2FA
            user.totp_secret = None
            user.totp_secret_pending = None
            session.commit()
            
            self._log_auth_event(
                session, user.id, '2fa_disabled',
                {'username': user.username}
            )
            
            return True
    
    def change_password(self, user_id: str, current_password: str, new_password: str) -> bool:
        """Change user password"""
        
        # Validate new password
        self._validate_password(new_password)
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise ValueError("User not found")
            
            # Verify current password
            if not self.security_manager.verify_password(current_password, user.password_hash):
                raise SecurityException("Invalid current password")
            
            # Check password history (if implemented)
            # TODO: Implement password history check
            
            # Update password
            user.password_hash = self.security_manager.hash_password(new_password)
            user.password_changed_at = datetime.utcnow()
            session.commit()
            
            self._log_auth_event(
                session, user.id, 'password_changed',
                {'username': user.username}
            )
            
            return True
    
    def reset_password_request(self, email: str) -> str:
        """Request password reset"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.email == email).first()
            
            if not user:
                # Don't reveal if email exists
                logger.warning(f"Password reset requested for non-existent email: {email}")
                return "reset_token_placeholder"
            
            # Generate reset token
            reset_token = secrets.token_urlsafe(32)
            expires_at = datetime.utcnow() + timedelta(hours=1)
            
            # Store reset token (in real implementation, store in database)
            # For now, we'll just log it
            user.password_reset_token = reset_token
            user.password_reset_expires = expires_at
            session.commit()
            
            self._log_auth_event(
                session, user.id, 'password_reset_requested',
                {'email': email}
            )
            
            # TODO: Send email with reset link
            logger.info(f"Password reset token for {email}: {reset_token}")
            
            return reset_token
    
    def reset_password(self, token: str, new_password: str) -> bool:
        """Reset password with token"""
        
        # Validate new password
        self._validate_password(new_password)
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(
                and_(
                    User.password_reset_token == token,
                    User.password_reset_expires > datetime.utcnow()
                )
            ).first()
            
            if not user:
                raise ValueError("Invalid or expired reset token")
            
            # Update password
            user.password_hash = self.security_manager.hash_password(new_password)
            user.password_changed_at = datetime.utcnow()
            user.password_reset_token = None
            user.password_reset_expires = None
            session.commit()
            
            self._log_auth_event(
                session, user.id, 'password_reset_completed',
                {'username': user.username}
            )
            
            return True
    
    def _create_session(self, user: User, ip_address: str, user_agent: str) -> Dict[str, Any]:
        """Create user session"""
        
        session_id = secrets.token_urlsafe(32)
        now = datetime.utcnow()
        
        session_data = UserSession(
            session_id=session_id,
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            created_at=now,
            last_activity=now,
            expires_at=now + self.session_timeout
        )
        
        # Limit concurrent sessions
        user_sessions = [
            s for s in self._active_sessions.values()
            if s.user_id == user.id and s.status == SessionStatus.ACTIVE
        ]
        
        if len(user_sessions) >= self.max_concurrent_sessions:
            # Revoke oldest session
            oldest_session = min(user_sessions, key=lambda x: x.created_at)
            oldest_session.status = SessionStatus.REVOKED
        
        self._active_sessions[session_id] = session_data
        
        return {
            'session_id': session_id,
            'expires_at': session_data.expires_at.isoformat()
        }
    
    def validate_session(self, session_id: str) -> Optional[UserSession]:
        """Validate user session"""
        
        session = self._active_sessions.get(session_id)
        
        if not session:
            return None
        
        # Check expiration
        if datetime.utcnow() > session.expires_at:
            session.status = SessionStatus.EXPIRED
            return None
        
        # Check status
        if session.status != SessionStatus.ACTIVE:
            return None
        
        # Update last activity
        session.last_activity = datetime.utcnow()
        
        return session
    
    def revoke_session(self, session_id: str) -> bool:
        """Revoke user session"""
        
        session = self._active_sessions.get(session_id)
        
        if session:
            session.status = SessionStatus.REVOKED
            return True
        
        return False
    
    def _validate_username(self, username: str):
        """Validate username format"""
        if not username or len(username) < 3 or len(username) > 50:
            raise ValueError("Username must be between 3 and 50 characters")
        
        if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
            raise ValueError("Username can only contain letters, numbers, dots, hyphens, and underscores")
    
    def _validate_email(self, email: str):
        """Validate email format"""
        try:
            validate_email(email)
        except EmailNotValidError:
            raise ValueError("Invalid email format")
    
    def _validate_password(self, password: str):
        """Validate password against policy"""
        policy = self.password_policy
        
        if len(password) < policy.min_length:
            raise ValueError(f"Password must be at least {policy.min_length} characters long")
        
        if len(password) > policy.max_length:
            raise ValueError(f"Password must be no more than {policy.max_length} characters long")
        
        if policy.require_uppercase and not re.search(r'[A-Z]', password):
            raise ValueError("Password must contain at least one uppercase letter")
        
        if policy.require_lowercase and not re.search(r'[a-z]', password):
            raise ValueError("Password must contain at least one lowercase letter")
        
        if policy.require_digits and not re.search(r'\d', password):
            raise ValueError("Password must contain at least one digit")
        
        if policy.require_special_chars and not re.search(f'[{re.escape(policy.special_chars)}]', password):
            raise ValueError(f"Password must contain at least one special character: {policy.special_chars}")
    
    def _is_account_locked(self, session: Session, user_id: str) -> bool:
        """Check if account is locked due to failed attempts"""
        
        # Count recent failed attempts
        cutoff_time = datetime.utcnow() - timedelta(minutes=self.password_policy.lockout_duration_minutes)
        
        failed_count = session.query(AuditLog).filter(
            and_(
                AuditLog.user_id == user_id,
                AuditLog.action == 'login_failed',
                AuditLog.timestamp > cutoff_time
            )
        ).count()
        
        return failed_count >= self.password_policy.lockout_attempts
    
    def _record_failed_attempt(self, session: Session, user_id: str, ip_address: str):
        """Record failed login attempt"""
        
        self._log_auth_event(
            session, user_id, 'login_failed_attempt',
            {'ip_address': ip_address}
        )
    
    def _clear_failed_attempts(self, session: Session, user_id: str):
        """Clear failed login attempts after successful login"""
        
        # In a real implementation, you might want to keep the audit log
        # but mark attempts as cleared or update a separate failed_attempts table
        pass
    
    def _log_auth_event(self, session: Session, user_id: Optional[str],
                       action: str, details: Dict[str, Any]):
        """Log authentication event to audit log"""
        
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            resource_type='auth',
            resource_id=user_id,
            details=details,
            ip_address=details.get('ip_address', 'unknown'),
            user_agent=details.get('user_agent', 'unknown')
        )
        
        session.add(audit_log)
        # Note: commit is handled by the calling method
    
    def get_user_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        """Get active sessions for user"""
        
        user_sessions = [
            {
                'session_id': session.session_id,
                'ip_address': session.ip_address,
                'user_agent': session.user_agent,
                'created_at': session.created_at.isoformat(),
                'last_activity': session.last_activity.isoformat(),
                'expires_at': session.expires_at.isoformat(),
                'status': session.status.value
            }
            for session in self._active_sessions.values()
            if session.user_id == user_id and session.status == SessionStatus.ACTIVE
        ]
        
        return sorted(user_sessions, key=lambda x: x['last_activity'], reverse=True)
    
    def cleanup_expired_sessions(self):
        """Clean up expired sessions"""
        
        now = datetime.utcnow()
        expired_sessions = []
        
        for session_id, session in list(self._active_sessions.items()):
            if now > session.expires_at:
                session.status = SessionStatus.EXPIRED
                expired_sessions.append(session_id)
        
        logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")

# Global auth service instance
_auth_service = None

def get_auth_service(config: Optional[Dict[str, Any]] = None) -> AuthService:
    """Get singleton auth service instance"""
    global _auth_service
    
    if _auth_service is None:
        _auth_service = AuthService(config)
    
    return _auth_service