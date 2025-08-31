import logging
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
from functools import wraps
from flask import request, g, current_app
import traceback
import hashlib
import uuid
from enum import Enum

class AuditLevel(Enum):
    """Audit log levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    SECURITY = "security"

class AuditCategory(Enum):
    """Audit event categories."""
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    SYSTEM_ACCESS = "system_access"
    CONFIGURATION = "configuration"
    WORKFLOW = "workflow"
    INTEGRATION = "integration"
    SECURITY = "security"
    ERROR = "error"

class AuditLogger:
    """Advanced audit logging system for security and compliance."""
    
    def __init__(self, log_file: str = None):
        self.logger = logging.getLogger('audit')
        self.logger.setLevel(logging.INFO)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # File handler for audit logs
        if log_file:
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
        
        self.session_id = None
        self.audit_trail = []
        
    def _get_request_context(self) -> Dict[str, Any]:
        """Extract request context information."""
        context = {}
        
        try:
            if request:
                context.update({
                    'method': request.method,
                    'url': request.url,
                    'endpoint': request.endpoint,
                    'remote_addr': request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR')),
                    'user_agent': request.headers.get('User-Agent'),
                    'content_type': request.content_type,
                    'content_length': request.content_length
                })
                
                # Add user context if available
                if hasattr(g, 'user_id'):
                    context['user_id'] = g.user_id
                if hasattr(g, 'username'):
                    context['username'] = g.username
                if hasattr(g, 'session_id'):
                    context['session_id'] = g.session_id
                    
        except RuntimeError:
            # Outside request context
            pass
            
        return context
    
    def _sanitize_data(self, data: Any) -> Any:
        """Sanitize sensitive data before logging."""
        if isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                if any(sensitive in key.lower() for sensitive in ['password', 'token', 'secret', 'key', 'auth']):
                    sanitized[key] = '[REDACTED]'
                else:
                    sanitized[key] = self._sanitize_data(value)
            return sanitized
        elif isinstance(data, list):
            return [self._sanitize_data(item) for item in data]
        elif isinstance(data, str) and len(data) > 1000:
            return data[:1000] + '... [TRUNCATED]'
        else:
            return data
    
    def _generate_event_id(self) -> str:
        """Generate unique event ID."""
        return str(uuid.uuid4())
    
    def log_event(self, 
                  category: AuditCategory,
                  action: str,
                  level: AuditLevel = AuditLevel.INFO,
                  details: Dict[str, Any] = None,
                  user_id: str = None,
                  resource_id: str = None,
                  result: str = 'success',
                  error_message: str = None):
        """Log an audit event."""
        
        event_id = self._generate_event_id()
        timestamp = datetime.utcnow().isoformat()
        context = self._get_request_context()
        
        # Override user_id if provided
        if user_id:
            context['user_id'] = user_id
        
        audit_entry = {
            'event_id': event_id,
            'timestamp': timestamp,
            'category': category.value,
            'action': action,
            'level': level.value,
            'result': result,
            'user_id': context.get('user_id'),
            'session_id': context.get('session_id'),
            'resource_id': resource_id,
            'request_context': {
                'method': context.get('method'),
                'url': context.get('url'),
                'endpoint': context.get('endpoint'),
                'remote_addr': context.get('remote_addr'),
                'user_agent': context.get('user_agent')
            },
            'details': self._sanitize_data(details) if details else {},
            'error_message': error_message
        }
        
        # Add to audit trail
        self.audit_trail.append(audit_entry)
        
        # Log the event
        log_message = json.dumps(audit_entry, default=str)
        
        if level == AuditLevel.CRITICAL or level == AuditLevel.SECURITY:
            self.logger.critical(log_message)
        elif level == AuditLevel.ERROR:
            self.logger.error(log_message)
        elif level == AuditLevel.WARNING:
            self.logger.warning(log_message)
        else:
            self.logger.info(log_message)
    
    def log_authentication(self, action: str, user_id: str = None, result: str = 'success', details: Dict[str, Any] = None):
        """Log authentication events."""
        level = AuditLevel.SECURITY if result != 'success' else AuditLevel.INFO
        self.log_event(
            category=AuditCategory.AUTHENTICATION,
            action=action,
            level=level,
            user_id=user_id,
            result=result,
            details=details
        )
    
    def log_authorization(self, action: str, resource_id: str = None, result: str = 'success', details: Dict[str, Any] = None):
        """Log authorization events."""
        level = AuditLevel.SECURITY if result != 'success' else AuditLevel.INFO
        self.log_event(
            category=AuditCategory.AUTHORIZATION,
            action=action,
            level=level,
            resource_id=resource_id,
            result=result,
            details=details
        )
    
    def log_data_access(self, action: str, resource_id: str = None, details: Dict[str, Any] = None):
        """Log data access events."""
        self.log_event(
            category=AuditCategory.DATA_ACCESS,
            action=action,
            resource_id=resource_id,
            details=details
        )
    
    def log_data_modification(self, action: str, resource_id: str = None, details: Dict[str, Any] = None):
        """Log data modification events."""
        self.log_event(
            category=AuditCategory.DATA_MODIFICATION,
            action=action,
            level=AuditLevel.WARNING,
            resource_id=resource_id,
            details=details
        )
    
    def log_workflow_event(self, action: str, workflow_id: str = None, details: Dict[str, Any] = None):
        """Log workflow events."""
        self.log_event(
            category=AuditCategory.WORKFLOW,
            action=action,
            resource_id=workflow_id,
            details=details
        )
    
    def log_integration_event(self, action: str, integration_id: str = None, details: Dict[str, Any] = None):
        """Log integration events."""
        self.log_event(
            category=AuditCategory.INTEGRATION,
            action=action,
            resource_id=integration_id,
            details=details
        )
    
    def log_security_event(self, action: str, details: Dict[str, Any] = None, level: AuditLevel = AuditLevel.SECURITY):
        """Log security events."""
        self.log_event(
            category=AuditCategory.SECURITY,
            action=action,
            level=level,
            details=details
        )
    
    def log_error(self, action: str, error: Exception, details: Dict[str, Any] = None):
        """Log error events."""
        error_details = {
            'error_type': type(error).__name__,
            'error_message': str(error),
            'traceback': traceback.format_exc()
        }
        
        if details:
            error_details.update(details)
        
        self.log_event(
            category=AuditCategory.ERROR,
            action=action,
            level=AuditLevel.ERROR,
            result='error',
            error_message=str(error),
            details=error_details
        )
    
    def get_audit_trail(self, 
                       user_id: str = None,
                       category: AuditCategory = None,
                       start_time: datetime = None,
                       end_time: datetime = None,
                       limit: int = 100) -> List[Dict[str, Any]]:
        """Get audit trail with optional filters."""
        filtered_trail = self.audit_trail
        
        if user_id:
            filtered_trail = [entry for entry in filtered_trail if entry.get('user_id') == user_id]
        
        if category:
            filtered_trail = [entry for entry in filtered_trail if entry.get('category') == category.value]
        
        if start_time:
            start_iso = start_time.isoformat()
            filtered_trail = [entry for entry in filtered_trail if entry.get('timestamp', '') >= start_iso]
        
        if end_time:
            end_iso = end_time.isoformat()
            filtered_trail = [entry for entry in filtered_trail if entry.get('timestamp', '') <= end_iso]
        
        return filtered_trail[-limit:] if limit else filtered_trail
    
    def clear_audit_trail(self):
        """Clear the in-memory audit trail."""
        self.audit_trail.clear()

# Global audit logger instance
audit_logger = AuditLogger()

def audit_log(category: AuditCategory, 
              action: str,
              level: AuditLevel = AuditLevel.INFO,
              log_request: bool = True,
              log_response: bool = False):
    """Decorator for automatic audit logging of endpoint access."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = datetime.utcnow()
            
            # Log request
            if log_request:
                request_details = {
                    'function': f.__name__,
                    'args': str(args) if args else None,
                    'kwargs': audit_logger._sanitize_data(kwargs) if kwargs else None
                }
                
                audit_logger.log_event(
                    category=category,
                    action=f"{action}_started",
                    level=level,
                    details=request_details
                )
            
            try:
                # Execute function
                result = f(*args, **kwargs)
                
                # Log successful completion
                end_time = datetime.utcnow()
                duration = (end_time - start_time).total_seconds()
                
                completion_details = {
                    'function': f.__name__,
                    'duration_seconds': duration,
                    'result_type': type(result).__name__ if result is not None else 'None'
                }
                
                if log_response and result is not None:
                    completion_details['response'] = audit_logger._sanitize_data(result)
                
                audit_logger.log_event(
                    category=category,
                    action=f"{action}_completed",
                    level=level,
                    result='success',
                    details=completion_details
                )
                
                return result
                
            except Exception as e:
                # Log error
                end_time = datetime.utcnow()
                duration = (end_time - start_time).total_seconds()
                
                audit_logger.log_error(
                    action=f"{action}_failed",
                    error=e,
                    details={
                        'function': f.__name__,
                        'duration_seconds': duration,
                        'args': str(args) if args else None,
                        'kwargs': audit_logger._sanitize_data(kwargs) if kwargs else None
                    }
                )
                
                raise e
                
        return decorated_function
    return decorator

# Predefined audit decorators for common use cases
def audit_authentication(action: str):
    """Audit decorator for authentication actions."""
    return audit_log(AuditCategory.AUTHENTICATION, action, AuditLevel.SECURITY)

def audit_authorization(action: str):
    """Audit decorator for authorization actions."""
    return audit_log(AuditCategory.AUTHORIZATION, action, AuditLevel.SECURITY)

def audit_data_access(action: str):
    """Audit decorator for data access actions."""
    return audit_log(AuditCategory.DATA_ACCESS, action)

def audit_data_modification(action: str):
    """Audit decorator for data modification actions."""
    return audit_log(AuditCategory.DATA_MODIFICATION, action, AuditLevel.WARNING)

def audit_workflow(action: str):
    """Audit decorator for workflow actions."""
    return audit_log(AuditCategory.WORKFLOW, action)

def audit_integration(action: str):
    """Audit decorator for integration actions."""
    return audit_log(AuditCategory.INTEGRATION, action)

def audit_security(action: str):
    """Audit decorator for security actions."""
    return audit_log(AuditCategory.SECURITY, action, AuditLevel.SECURITY)