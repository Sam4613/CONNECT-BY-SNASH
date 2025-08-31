from functools import wraps
from flask import request, jsonify, g
from typing import List, Dict, Any, Optional, Callable
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class PermissionManager:
    """Advanced permission management system with role-based access control."""
    
    def __init__(self):
        self.permissions = {}
        self.roles = {}
        self.user_roles = {}
        self.resource_permissions = {}
        
    def define_permission(self, permission: str, description: str = ""):
        """Define a new permission."""
        self.permissions[permission] = {
            'description': description,
            'created_at': datetime.utcnow()
        }
        
    def define_role(self, role: str, permissions: List[str], description: str = ""):
        """Define a role with associated permissions."""
        self.roles[role] = {
            'permissions': permissions,
            'description': description,
            'created_at': datetime.utcnow()
        }
        
    def assign_role_to_user(self, user_id: str, role: str):
        """Assign a role to a user."""
        if user_id not in self.user_roles:
            self.user_roles[user_id] = []
        if role not in self.user_roles[user_id]:
            self.user_roles[user_id].append(role)
            
    def revoke_role_from_user(self, user_id: str, role: str):
        """Revoke a role from a user."""
        if user_id in self.user_roles and role in self.user_roles[user_id]:
            self.user_roles[user_id].remove(role)
            
    def user_has_permission(self, user_id: str, permission: str) -> bool:
        """Check if user has a specific permission."""
        if user_id not in self.user_roles:
            return False
            
        for role in self.user_roles[user_id]:
            if role in self.roles and permission in self.roles[role]['permissions']:
                return True
        return False
        
    def user_has_role(self, user_id: str, role: str) -> bool:
        """Check if user has a specific role."""
        return user_id in self.user_roles and role in self.user_roles[user_id]
        
    def get_user_permissions(self, user_id: str) -> List[str]:
        """Get all permissions for a user."""
        permissions = set()
        if user_id in self.user_roles:
            for role in self.user_roles[user_id]:
                if role in self.roles:
                    permissions.update(self.roles[role]['permissions'])
        return list(permissions)
        
    def get_user_roles(self, user_id: str) -> List[str]:
        """Get all roles for a user."""
        return self.user_roles.get(user_id, [])
        
    def set_resource_permission(self, resource_id: str, user_id: str, permissions: List[str]):
        """Set specific permissions for a user on a resource."""
        if resource_id not in self.resource_permissions:
            self.resource_permissions[resource_id] = {}
        self.resource_permissions[resource_id][user_id] = permissions
        
    def user_has_resource_permission(self, user_id: str, resource_id: str, permission: str) -> bool:
        """Check if user has permission on a specific resource."""
        if resource_id in self.resource_permissions:
            if user_id in self.resource_permissions[resource_id]:
                return permission in self.resource_permissions[resource_id][user_id]
        return self.user_has_permission(user_id, permission)

# Global permission manager instance
permission_manager = PermissionManager()

# Initialize default permissions and roles
permission_manager.define_permission('read', 'Read access to resources')
permission_manager.define_permission('write', 'Write access to resources')
permission_manager.define_permission('delete', 'Delete access to resources')
permission_manager.define_permission('admin', 'Administrative access')
permission_manager.define_permission('workflow.create', 'Create workflows')
permission_manager.define_permission('workflow.execute', 'Execute workflows')
permission_manager.define_permission('workflow.manage', 'Manage workflows')
permission_manager.define_permission('integration.create', 'Create integrations')
permission_manager.define_permission('integration.manage', 'Manage integrations')
permission_manager.define_permission('user.manage', 'Manage users')

# Define default roles
permission_manager.define_role('viewer', ['read'], 'Read-only access')
permission_manager.define_role('editor', ['read', 'write'], 'Read and write access')
permission_manager.define_role('workflow_creator', ['read', 'write', 'workflow.create', 'workflow.execute'], 'Can create and execute workflows')
permission_manager.define_role('integration_manager', ['read', 'write', 'integration.create', 'integration.manage'], 'Can manage integrations')
permission_manager.define_role('admin', ['read', 'write', 'delete', 'admin', 'workflow.create', 'workflow.execute', 'workflow.manage', 'integration.create', 'integration.manage', 'user.manage'], 'Full administrative access')

def require_permission(permission: str, resource_id: Optional[str] = None):
    """Decorator to require specific permission for endpoint access."""
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get current user from request context
            user_id = getattr(g, 'user_id', None)
            if not user_id:
                return jsonify({'error': 'Authentication required'}), 401
                
            # Check permission
            has_permission = False
            if resource_id:
                has_permission = permission_manager.user_has_resource_permission(user_id, resource_id, permission)
            else:
                has_permission = permission_manager.user_has_permission(user_id, permission)
                
            if not has_permission:
                logger.warning(f"User {user_id} denied access to {f.__name__} - missing permission: {permission}")
                return jsonify({'error': 'Insufficient permissions'}), 403
                
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def require_role(role: str):
    """Decorator to require specific role for endpoint access."""
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get current user from request context
            user_id = getattr(g, 'user_id', None)
            if not user_id:
                return jsonify({'error': 'Authentication required'}), 401
                
            # Check role
            if not permission_manager.user_has_role(user_id, role):
                logger.warning(f"User {user_id} denied access to {f.__name__} - missing role: {role}")
                return jsonify({'error': 'Insufficient permissions'}), 403
                
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def require_admin():
    """Decorator to require admin role for endpoint access."""
    return require_role('admin')

def get_current_user_permissions() -> List[str]:
    """Get permissions for the current user."""
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return []
    return permission_manager.get_user_permissions(user_id)

def get_current_user_roles() -> List[str]:
    """Get roles for the current user."""
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return []
    return permission_manager.get_user_roles(user_id)

def check_permission(permission: str, resource_id: Optional[str] = None) -> bool:
    """Check if current user has a specific permission."""
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return False
        
    if resource_id:
        return permission_manager.user_has_resource_permission(user_id, resource_id, permission)
    else:
        return permission_manager.user_has_permission(user_id, permission)

def check_role(role: str) -> bool:
    """Check if current user has a specific role."""
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return False
    return permission_manager.user_has_role(user_id, role)

def is_admin() -> bool:
    """Check if current user is an admin."""
    return check_role('admin')