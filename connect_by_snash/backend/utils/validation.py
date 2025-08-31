"""Validation utilities for backend operations."""

import re
import json
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from email_validator import validate_email, EmailNotValidError


class ValidationUtils:
    """Utility class for data validation."""
    
    # Common regex patterns
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    UUID_PATTERN = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.IGNORECASE)
    URL_PATTERN = re.compile(r'^https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:[\w.])*)?)?$')
    
    @staticmethod
    def is_valid_email(email: str) -> bool:
        """Validate email address."""
        if not email or not isinstance(email, str):
            return False
        
        try:
            validate_email(email)
            return True
        except EmailNotValidError:
            return False
    
    @staticmethod
    def is_valid_uuid(uuid_str: str) -> bool:
        """Validate UUID string."""
        if not uuid_str or not isinstance(uuid_str, str):
            return False
        return bool(ValidationUtils.UUID_PATTERN.match(uuid_str))
    
    @staticmethod
    def is_valid_url(url: str) -> bool:
        """Validate URL string."""
        if not url or not isinstance(url, str):
            return False
        return bool(ValidationUtils.URL_PATTERN.match(url))
    
    @staticmethod
    def is_valid_json(json_str: str) -> bool:
        """Validate JSON string."""
        if not json_str or not isinstance(json_str, str):
            return False
        
        try:
            json.loads(json_str)
            return True
        except (json.JSONDecodeError, ValueError):
            return False
    
    @staticmethod
    def validate_required_fields(data: Dict[str, Any], required_fields: List[str]) -> List[str]:
        """Validate that all required fields are present and not empty."""
        missing_fields = []
        
        for field in required_fields:
            if field not in data or data[field] is None or data[field] == '':
                missing_fields.append(field)
        
        return missing_fields
    
    @staticmethod
    def validate_field_types(data: Dict[str, Any], field_types: Dict[str, type]) -> List[str]:
        """Validate field types."""
        invalid_fields = []
        
        for field, expected_type in field_types.items():
            if field in data and not isinstance(data[field], expected_type):
                invalid_fields.append(f"{field} must be of type {expected_type.__name__}")
        
        return invalid_fields
    
    @staticmethod
    def validate_string_length(value: str, min_length: int = 0, max_length: int = None) -> bool:
        """Validate string length."""
        if not isinstance(value, str):
            return False
        
        if len(value) < min_length:
            return False
        
        if max_length is not None and len(value) > max_length:
            return False
        
        return True
    
    @staticmethod
    def validate_numeric_range(value: Union[int, float], min_value: Union[int, float] = None, 
                             max_value: Union[int, float] = None) -> bool:
        """Validate numeric range."""
        if not isinstance(value, (int, float)):
            return False
        
        if min_value is not None and value < min_value:
            return False
        
        if max_value is not None and value > max_value:
            return False
        
        return True
    
    @staticmethod
    def sanitize_string(value: str, max_length: int = None) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            return str(value)
        
        # Remove null bytes and control characters
        sanitized = ''.join(char for char in value if ord(char) >= 32 or char in '\t\n\r')
        
        # Trim whitespace
        sanitized = sanitized.strip()
        
        # Truncate if necessary
        if max_length and len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        return sanitized
    
    @staticmethod
    def validate_password_strength(password: str) -> Dict[str, Any]:
        """Validate password strength."""
        if not isinstance(password, str):
            return {'valid': False, 'errors': ['Password must be a string']}
        
        errors = []
        
        if len(password) < 8:
            errors.append('Password must be at least 8 characters long')
        
        if not re.search(r'[A-Z]', password):
            errors.append('Password must contain at least one uppercase letter')
        
        if not re.search(r'[a-z]', password):
            errors.append('Password must contain at least one lowercase letter')
        
        if not re.search(r'\d', password):
            errors.append('Password must contain at least one digit')
        
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            errors.append('Password must contain at least one special character')
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'strength': 'strong' if len(errors) == 0 else 'weak'
        }
    
    @staticmethod
    def validate_workflow_definition(definition: Dict[str, Any]) -> Dict[str, Any]:
        """Validate workflow definition structure."""
        errors = []
        
        # Check required top-level fields
        required_fields = ['nodes', 'connections']
        missing_fields = ValidationUtils.validate_required_fields(definition, required_fields)
        if missing_fields:
            errors.extend([f"Missing required field: {field}" for field in missing_fields])
        
        # Validate nodes
        if 'nodes' in definition:
            if not isinstance(definition['nodes'], list):
                errors.append('Nodes must be a list')
            else:
                for i, node in enumerate(definition['nodes']):
                    node_errors = ValidationUtils._validate_workflow_node(node, i)
                    errors.extend(node_errors)
        
        # Validate connections
        if 'connections' in definition:
            if not isinstance(definition['connections'], list):
                errors.append('Connections must be a list')
            else:
                for i, connection in enumerate(definition['connections']):
                    conn_errors = ValidationUtils._validate_workflow_connection(connection, i)
                    errors.extend(conn_errors)
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    @staticmethod
    def _validate_workflow_node(node: Dict[str, Any], index: int) -> List[str]:
        """Validate individual workflow node."""
        errors = []
        
        required_fields = ['id', 'type', 'name']
        missing_fields = ValidationUtils.validate_required_fields(node, required_fields)
        if missing_fields:
            errors.extend([f"Node {index}: Missing required field: {field}" for field in missing_fields])
        
        # Validate node ID
        if 'id' in node and not ValidationUtils.is_valid_uuid(str(node['id'])):
            errors.append(f"Node {index}: Invalid ID format")
        
        # Validate node type
        valid_types = ['start', 'end', 'task', 'decision', 'api_call', 'data_transform', 'delay']
        if 'type' in node and node['type'] not in valid_types:
            errors.append(f"Node {index}: Invalid node type '{node['type']}'")
        
        return errors
    
    @staticmethod
    def _validate_workflow_connection(connection: Dict[str, Any], index: int) -> List[str]:
        """Validate individual workflow connection."""
        errors = []
        
        required_fields = ['source', 'target']
        missing_fields = ValidationUtils.validate_required_fields(connection, required_fields)
        if missing_fields:
            errors.extend([f"Connection {index}: Missing required field: {field}" for field in missing_fields])
        
        return errors