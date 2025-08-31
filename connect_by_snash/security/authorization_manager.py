# Connect by Snash - Authorization Manager
# Advanced Role-Based Access Control and Permission Management System

import asyncio
import json
import logging
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable
from functools import wraps

# Import authentication components
from .authentication_manager import AuthenticationSession, UserRole

class PermissionType(str, Enum):
    """Permission types"""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXECUTE = "execute"
    ADMIN = "admin"
    CREATE = "create"
    UPDATE = "update"
    MANAGE = "manage"
    VIEW = "view"
    CONFIGURE = "configure"

class ResourceType(str, Enum):
    """Resource types"""
    USER = "user"
    WORKFLOW = "workflow"
    AGENT = "agent"
    DATA = "data"
    API = "api"
    SYSTEM = "system"
    SECURITY = "security"
    ANALYTICS = "analytics"
    INTEGRATION = "integration"
    PLUGIN = "plugin"
    FILE = "file"
    DATABASE = "database"
    SERVICE = "service"
    CONFIGURATION = "configuration"

class AccessDecision(str, Enum):
    """Access control decisions"""
    ALLOW = "allow"
    DENY = "deny"
    ABSTAIN = "abstain"

class PolicyEffect(str, Enum):
    """Policy effects"""
    ALLOW = "allow"
    DENY = "deny"

class ConditionOperator(str, Enum):
    """Condition operators"""
    EQUALS = "eq"
    NOT_EQUALS = "ne"
    GREATER_THAN = "gt"
    LESS_THAN = "lt"
    GREATER_EQUAL = "ge"
    LESS_EQUAL = "le"
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS = "contains"
    STARTS_WITH = "starts_with"
    ENDS_WITH = "ends_with"
    REGEX = "regex"
    EXISTS = "exists"
    NOT_EXISTS = "not_exists"

@dataclass
class Permission:
    """Permission definition"""
    permission_id: str
    name: str
    description: str
    resource_type: ResourceType
    permission_type: PermissionType
    
    # Scope and constraints
    scope: Optional[str] = None  # e.g., "own", "team", "organization", "global"
    constraints: Dict[str, Any] = field(default_factory=dict)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    is_active: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "permission_id": self.permission_id,
            "name": self.name,
            "description": self.description,
            "resource_type": self.resource_type,
            "permission_type": self.permission_type,
            "scope": self.scope,
            "constraints": self.constraints,
            "created_at": self.created_at.isoformat(),
            "created_by": self.created_by,
            "is_active": self.is_active
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Permission':
        return cls(
            permission_id=data["permission_id"],
            name=data["name"],
            description=data["description"],
            resource_type=ResourceType(data["resource_type"]),
            permission_type=PermissionType(data["permission_type"]),
            scope=data.get("scope"),
            constraints=data.get("constraints", {}),
            created_at=datetime.fromisoformat(data["created_at"]),
            created_by=data.get("created_by"),
            is_active=data.get("is_active", True)
        )

@dataclass
class Role:
    """Role definition with permissions"""
    role_id: str
    name: str
    description: str
    
    # Permissions
    permissions: Set[str] = field(default_factory=set)  # Permission IDs
    
    # Role hierarchy
    parent_roles: Set[str] = field(default_factory=set)  # Parent role IDs
    child_roles: Set[str] = field(default_factory=set)   # Child role IDs
    
    # Role properties
    is_system_role: bool = False
    is_assignable: bool = True
    max_assignments: Optional[int] = None
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    updated_at: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = True
    
    def add_permission(self, permission_id: str):
        """Add permission to role"""
        self.permissions.add(permission_id)
        self.updated_at = datetime.utcnow()
    
    def remove_permission(self, permission_id: str) -> bool:
        """Remove permission from role"""
        if permission_id in self.permissions:
            self.permissions.remove(permission_id)
            self.updated_at = datetime.utcnow()
            return True
        return False
    
    def add_parent_role(self, role_id: str):
        """Add parent role"""
        self.parent_roles.add(role_id)
        self.updated_at = datetime.utcnow()
    
    def add_child_role(self, role_id: str):
        """Add child role"""
        self.child_roles.add(role_id)
        self.updated_at = datetime.utcnow()
    
    def get_all_permissions(self, role_manager: 'RoleManager') -> Set[str]:
        """Get all permissions including inherited from parent roles"""
        all_permissions = self.permissions.copy()
        
        # Add permissions from parent roles
        for parent_role_id in self.parent_roles:
            parent_role = role_manager.get_role(parent_role_id)
            if parent_role:
                all_permissions.update(parent_role.get_all_permissions(role_manager))
        
        return all_permissions
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "role_id": self.role_id,
            "name": self.name,
            "description": self.description,
            "permissions": list(self.permissions),
            "parent_roles": list(self.parent_roles),
            "child_roles": list(self.child_roles),
            "is_system_role": self.is_system_role,
            "is_assignable": self.is_assignable,
            "max_assignments": self.max_assignments,
            "created_at": self.created_at.isoformat(),
            "created_by": self.created_by,
            "updated_at": self.updated_at.isoformat(),
            "is_active": self.is_active
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Role':
        return cls(
            role_id=data["role_id"],
            name=data["name"],
            description=data["description"],
            permissions=set(data.get("permissions", [])),
            parent_roles=set(data.get("parent_roles", [])),
            child_roles=set(data.get("child_roles", [])),
            is_system_role=data.get("is_system_role", False),
            is_assignable=data.get("is_assignable", True),
            max_assignments=data.get("max_assignments"),
            created_at=datetime.fromisoformat(data["created_at"]),
            created_by=data.get("created_by"),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            is_active=data.get("is_active", True)
        )

@dataclass
class PolicyCondition:
    """Policy condition for attribute-based access control"""
    attribute: str
    operator: ConditionOperator
    value: Any
    
    def evaluate(self, context: Dict[str, Any]) -> bool:
        """Evaluate condition against context"""
        
        try:
            # Get attribute value from context
            attr_value = self._get_nested_value(context, self.attribute)
            
            if self.operator == ConditionOperator.EQUALS:
                return attr_value == self.value
            elif self.operator == ConditionOperator.NOT_EQUALS:
                return attr_value != self.value
            elif self.operator == ConditionOperator.GREATER_THAN:
                return attr_value > self.value
            elif self.operator == ConditionOperator.LESS_THAN:
                return attr_value < self.value
            elif self.operator == ConditionOperator.GREATER_EQUAL:
                return attr_value >= self.value
            elif self.operator == ConditionOperator.LESS_EQUAL:
                return attr_value <= self.value
            elif self.operator == ConditionOperator.IN:
                return attr_value in self.value
            elif self.operator == ConditionOperator.NOT_IN:
                return attr_value not in self.value
            elif self.operator == ConditionOperator.CONTAINS:
                return self.value in str(attr_value)
            elif self.operator == ConditionOperator.STARTS_WITH:
                return str(attr_value).startswith(str(self.value))
            elif self.operator == ConditionOperator.ENDS_WITH:
                return str(attr_value).endswith(str(self.value))
            elif self.operator == ConditionOperator.EXISTS:
                return attr_value is not None
            elif self.operator == ConditionOperator.NOT_EXISTS:
                return attr_value is None
            elif self.operator == ConditionOperator.REGEX:
                import re
                return bool(re.match(str(self.value), str(attr_value)))
            else:
                return False
                
        except Exception:
            return False
    
    def _get_nested_value(self, data: Dict[str, Any], key: str) -> Any:
        """Get nested value from dictionary using dot notation"""
        
        keys = key.split('.')
        value = data
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return None
        
        return value
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "attribute": self.attribute,
            "operator": self.operator,
            "value": self.value
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PolicyCondition':
        return cls(
            attribute=data["attribute"],
            operator=ConditionOperator(data["operator"]),
            value=data["value"]
        )

@dataclass
class AccessPolicy:
    """Access control policy"""
    policy_id: str
    name: str
    description: str
    
    # Policy rules
    effect: PolicyEffect
    subjects: List[str] = field(default_factory=list)  # User IDs, role IDs, or patterns
    resources: List[str] = field(default_factory=list)  # Resource patterns
    actions: List[str] = field(default_factory=list)   # Action patterns
    
    # Conditions for ABAC
    conditions: List[PolicyCondition] = field(default_factory=list)
    
    # Policy properties
    priority: int = 0  # Higher priority policies are evaluated first
    is_active: bool = True
    
    # Time-based constraints
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def is_applicable(
        self,
        subject: str,
        resource: str,
        action: str,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Check if policy is applicable to the request"""
        
        # Check if policy is active
        if not self.is_active:
            return False
        
        # Check time constraints
        now = datetime.utcnow()
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        
        # Check subject match
        if self.subjects and not self._matches_pattern(subject, self.subjects):
            return False
        
        # Check resource match
        if self.resources and not self._matches_pattern(resource, self.resources):
            return False
        
        # Check action match
        if self.actions and not self._matches_pattern(action, self.actions):
            return False
        
        # Check conditions
        if self.conditions and context:
            for condition in self.conditions:
                if not condition.evaluate(context):
                    return False
        
        return True
    
    def _matches_pattern(self, value: str, patterns: List[str]) -> bool:
        """Check if value matches any of the patterns"""
        
        import fnmatch
        
        for pattern in patterns:
            if fnmatch.fnmatch(value, pattern):
                return True
        
        return False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "name": self.name,
            "description": self.description,
            "effect": self.effect,
            "subjects": self.subjects,
            "resources": self.resources,
            "actions": self.actions,
            "conditions": [c.to_dict() for c in self.conditions],
            "priority": self.priority,
            "is_active": self.is_active,
            "valid_from": self.valid_from.isoformat() if self.valid_from else None,
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "created_at": self.created_at.isoformat(),
            "created_by": self.created_by,
            "updated_at": self.updated_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AccessPolicy':
        return cls(
            policy_id=data["policy_id"],
            name=data["name"],
            description=data["description"],
            effect=PolicyEffect(data["effect"]),
            subjects=data.get("subjects", []),
            resources=data.get("resources", []),
            actions=data.get("actions", []),
            conditions=[PolicyCondition.from_dict(c) for c in data.get("conditions", [])],
            priority=data.get("priority", 0),
            is_active=data.get("is_active", True),
            valid_from=datetime.fromisoformat(data["valid_from"]) if data.get("valid_from") else None,
            valid_until=datetime.fromisoformat(data["valid_until"]) if data.get("valid_until") else None,
            created_at=datetime.fromisoformat(data["created_at"]),
            created_by=data.get("created_by"),
            updated_at=datetime.fromisoformat(data["updated_at"])
        )

@dataclass
class AccessRequest:
    """Access control request"""
    request_id: str
    subject: str  # User ID or role
    resource: str  # Resource identifier
    action: str   # Action to perform
    
    # Request context
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Request metadata
    timestamp: datetime = field(default_factory=datetime.utcnow)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    session_id: Optional[str] = None

@dataclass
class AccessDecisionResult:
    """Access control decision result"""
    request_id: str
    decision: AccessDecision
    
    # Decision details
    applicable_policies: List[str] = field(default_factory=list)
    deny_reasons: List[str] = field(default_factory=list)
    
    # Decision metadata
    timestamp: datetime = field(default_factory=datetime.utcnow)
    evaluation_time_ms: float = 0.0

class RoleManager:
    """Role management system"""
    
    def __init__(self, storage_path: str = "./roles"):
        self.logger = logging.getLogger(__name__)
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Storage
        self.roles: Dict[str, Role] = {}
        self.permissions: Dict[str, Permission] = {}
        
        # Load existing data
        self._load_roles()
        self._load_permissions()
        
        # Initialize default roles and permissions
        self._initialize_defaults()
        
        self.logger.info("RoleManager initialized")
    
    def create_permission(
        self,
        name: str,
        description: str,
        resource_type: ResourceType,
        permission_type: PermissionType,
        scope: Optional[str] = None,
        constraints: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> str:
        """Create new permission
        
        Args:
            name: Permission name
            description: Permission description
            resource_type: Resource type
            permission_type: Permission type
            scope: Permission scope
            constraints: Permission constraints
            created_by: Creator user ID
            
        Returns:
            str: Permission ID
        """
        
        try:
            permission_id = f"perm_{uuid.uuid4().hex}"
            
            permission = Permission(
                permission_id=permission_id,
                name=name,
                description=description,
                resource_type=resource_type,
                permission_type=permission_type,
                scope=scope,
                constraints=constraints or {},
                created_by=created_by
            )
            
            self.permissions[permission_id] = permission
            self._save_permission(permission)
            
            self.logger.info(f"Created permission: {name} ({permission_id})")
            return permission_id
            
        except Exception as e:
            self.logger.error(f"Permission creation failed: {str(e)}")
            raise
    
    def create_role(
        self,
        name: str,
        description: str,
        permissions: Optional[List[str]] = None,
        parent_roles: Optional[List[str]] = None,
        is_system_role: bool = False,
        created_by: Optional[str] = None
    ) -> str:
        """Create new role
        
        Args:
            name: Role name
            description: Role description
            permissions: Permission IDs
            parent_roles: Parent role IDs
            is_system_role: Whether this is a system role
            created_by: Creator user ID
            
        Returns:
            str: Role ID
        """
        
        try:
            role_id = f"role_{uuid.uuid4().hex}"
            
            role = Role(
                role_id=role_id,
                name=name,
                description=description,
                permissions=set(permissions or []),
                parent_roles=set(parent_roles or []),
                is_system_role=is_system_role,
                created_by=created_by
            )
            
            # Update parent roles' child_roles
            for parent_role_id in role.parent_roles:
                parent_role = self.roles.get(parent_role_id)
                if parent_role:
                    parent_role.add_child_role(role_id)
                    self._save_role(parent_role)
            
            self.roles[role_id] = role
            self._save_role(role)
            
            self.logger.info(f"Created role: {name} ({role_id})")
            return role_id
            
        except Exception as e:
            self.logger.error(f"Role creation failed: {str(e)}")
            raise
    
    def get_role(self, role_id: str) -> Optional[Role]:
        """Get role by ID"""
        return self.roles.get(role_id)
    
    def get_permission(self, permission_id: str) -> Optional[Permission]:
        """Get permission by ID"""
        return self.permissions.get(permission_id)
    
    def assign_permission_to_role(self, role_id: str, permission_id: str) -> bool:
        """Assign permission to role"""
        
        role = self.roles.get(role_id)
        permission = self.permissions.get(permission_id)
        
        if role and permission:
            role.add_permission(permission_id)
            self._save_role(role)
            self.logger.info(f"Assigned permission {permission_id} to role {role_id}")
            return True
        
        return False
    
    def remove_permission_from_role(self, role_id: str, permission_id: str) -> bool:
        """Remove permission from role"""
        
        role = self.roles.get(role_id)
        
        if role and role.remove_permission(permission_id):
            self._save_role(role)
            self.logger.info(f"Removed permission {permission_id} from role {role_id}")
            return True
        
        return False
    
    def get_role_permissions(self, role_id: str, include_inherited: bool = True) -> Set[str]:
        """Get role permissions
        
        Args:
            role_id: Role ID
            include_inherited: Include permissions from parent roles
            
        Returns:
            Set[str]: Permission IDs
        """
        
        role = self.roles.get(role_id)
        if not role:
            return set()
        
        if include_inherited:
            return role.get_all_permissions(self)
        else:
            return role.permissions.copy()
    
    def list_roles(self, include_system: bool = True) -> List[Dict[str, Any]]:
        """List all roles
        
        Args:
            include_system: Include system roles
            
        Returns:
            List[Dict[str, Any]]: Role information
        """
        
        roles = []
        
        for role in self.roles.values():
            if role.is_active and (include_system or not role.is_system_role):
                roles.append(role.to_dict())
        
        return sorted(roles, key=lambda x: x["name"])
    
    def list_permissions(self, resource_type: Optional[ResourceType] = None) -> List[Dict[str, Any]]:
        """List all permissions
        
        Args:
            resource_type: Filter by resource type
            
        Returns:
            List[Dict[str, Any]]: Permission information
        """
        
        permissions = []
        
        for permission in self.permissions.values():
            if permission.is_active and (resource_type is None or permission.resource_type == resource_type):
                permissions.append(permission.to_dict())
        
        return sorted(permissions, key=lambda x: (x["resource_type"], x["name"]))
    
    def _initialize_defaults(self):
        """Initialize default roles and permissions"""
        
        # Create default permissions if they don't exist
        default_permissions = [
            # User management
            ("user.read", "Read user information", ResourceType.USER, PermissionType.READ),
            ("user.write", "Modify user information", ResourceType.USER, PermissionType.WRITE),
            ("user.create", "Create new users", ResourceType.USER, PermissionType.CREATE),
            ("user.delete", "Delete users", ResourceType.USER, PermissionType.DELETE),
            ("user.manage", "Manage users", ResourceType.USER, PermissionType.MANAGE),
            
            # Workflow management
            ("workflow.read", "Read workflows", ResourceType.WORKFLOW, PermissionType.READ),
            ("workflow.write", "Modify workflows", ResourceType.WORKFLOW, PermissionType.WRITE),
            ("workflow.create", "Create workflows", ResourceType.WORKFLOW, PermissionType.CREATE),
            ("workflow.delete", "Delete workflows", ResourceType.WORKFLOW, PermissionType.DELETE),
            ("workflow.execute", "Execute workflows", ResourceType.WORKFLOW, PermissionType.EXECUTE),
            
            # Agent management
            ("agent.read", "Read agent information", ResourceType.AGENT, PermissionType.READ),
            ("agent.write", "Modify agents", ResourceType.AGENT, PermissionType.WRITE),
            ("agent.create", "Create agents", ResourceType.AGENT, PermissionType.CREATE),
            ("agent.delete", "Delete agents", ResourceType.AGENT, PermissionType.DELETE),
            ("agent.manage", "Manage agents", ResourceType.AGENT, PermissionType.MANAGE),
            
            # System administration
            ("system.read", "Read system information", ResourceType.SYSTEM, PermissionType.READ),
            ("system.configure", "Configure system", ResourceType.SYSTEM, PermissionType.CONFIGURE),
            ("system.admin", "System administration", ResourceType.SYSTEM, PermissionType.ADMIN),
            
            # Security management
            ("security.read", "Read security information", ResourceType.SECURITY, PermissionType.READ),
            ("security.configure", "Configure security", ResourceType.SECURITY, PermissionType.CONFIGURE),
            ("security.admin", "Security administration", ResourceType.SECURITY, PermissionType.ADMIN),
            
            # API access
            ("api.read", "Read API access", ResourceType.API, PermissionType.READ),
            ("api.write", "Write API access", ResourceType.API, PermissionType.WRITE),
            ("api.admin", "API administration", ResourceType.API, PermissionType.ADMIN),
        ]
        
        for name, description, resource_type, permission_type in default_permissions:
            # Check if permission already exists
            existing = any(p.name == name for p in self.permissions.values())
            if not existing:
                self.create_permission(
                    name=name,
                    description=description,
                    resource_type=resource_type,
                    permission_type=permission_type,
                    created_by="system"
                )
        
        # Create default roles if they don't exist
        default_roles = [
            ("admin", "System Administrator", [
                "user.manage", "workflow.create", "workflow.read", "workflow.write", "workflow.delete", "workflow.execute",
                "agent.manage", "system.admin", "security.admin", "api.admin"
            ]),
            ("user", "Regular User", [
                "user.read", "workflow.read", "workflow.create", "workflow.execute", "agent.read", "api.read"
            ]),
            ("guest", "Guest User", [
                "workflow.read", "agent.read"
            ]),
            ("api", "API Access", [
                "api.read", "api.write", "workflow.read", "workflow.execute"
            ])
        ]
        
        for name, description, permission_names in default_roles:
            # Check if role already exists
            existing = any(r.name == name for r in self.roles.values())
            if not existing:
                # Get permission IDs
                permission_ids = []
                for perm_name in permission_names:
                    for perm_id, perm in self.permissions.items():
                        if perm.name == perm_name:
                            permission_ids.append(perm_id)
                            break
                
                self.create_role(
                    name=name,
                    description=description,
                    permissions=permission_ids,
                    is_system_role=True,
                    created_by="system"
                )
    
    def _save_role(self, role: Role):
        """Save role to storage"""
        
        try:
            role_file = self.storage_path / f"role_{role.role_id}.json"
            
            with open(role_file, "w") as f:
                json.dump(role.to_dict(), f, indent=2)
            
        except Exception as e:
            self.logger.error(f"Failed to save role {role.role_id}: {str(e)}")
    
    def _save_permission(self, permission: Permission):
        """Save permission to storage"""
        
        try:
            perm_file = self.storage_path / f"perm_{permission.permission_id}.json"
            
            with open(perm_file, "w") as f:
                json.dump(permission.to_dict(), f, indent=2)
            
        except Exception as e:
            self.logger.error(f"Failed to save permission {permission.permission_id}: {str(e)}")
    
    def _load_roles(self):
        """Load roles from storage"""
        
        try:
            role_files = list(self.storage_path.glob("role_*.json"))
            
            for role_file in role_files:
                try:
                    with open(role_file, "r") as f:
                        role_data = json.load(f)
                    
                    role = Role.from_dict(role_data)
                    self.roles[role.role_id] = role
                    
                except Exception as e:
                    self.logger.error(f"Failed to load role from {role_file}: {str(e)}")
            
            self.logger.info(f"Loaded {len(self.roles)} roles from storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load roles: {str(e)}")
    
    def _load_permissions(self):
        """Load permissions from storage"""
        
        try:
            perm_files = list(self.storage_path.glob("perm_*.json"))
            
            for perm_file in perm_files:
                try:
                    with open(perm_file, "r") as f:
                        perm_data = json.load(f)
                    
                    permission = Permission.from_dict(perm_data)
                    self.permissions[permission.permission_id] = permission
                    
                except Exception as e:
                    self.logger.error(f"Failed to load permission from {perm_file}: {str(e)}")
            
            self.logger.info(f"Loaded {len(self.permissions)} permissions from storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load permissions: {str(e)}")

class AuthorizationManager:
    """Advanced Authorization Manager for Snash.World Security Framework
    
    Provides comprehensive role-based access control (RBAC),
    attribute-based access control (ABAC), and policy-based authorization.
    """
    
    def __init__(self, storage_path: str = "./authorization"):
        self.logger = logging.getLogger(__name__)
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize role manager
        self.role_manager = RoleManager(str(self.storage_path / "roles"))
        
        # Storage
        self.policies: Dict[str, AccessPolicy] = {}
        self.access_logs: List[AccessDecisionResult] = []
        
        # User role assignments
        self.user_roles: Dict[str, Set[str]] = defaultdict(set)  # user_id -> role_ids
        
        # Caching
        self._permission_cache: Dict[str, Set[str]] = {}  # user_id -> permissions
        self._cache_ttl = timedelta(minutes=15)
        self._cache_timestamps: Dict[str, datetime] = {}
        
        # Load existing data
        self._load_policies()
        self._load_user_roles()
        
        # Initialize default policies
        self._initialize_default_policies()
        
        # Start background tasks
        self._start_background_tasks()
        
        self.logger.info("AuthorizationManager initialized")
    
    def assign_role_to_user(self, user_id: str, role_id: str) -> bool:
        """Assign role to user
        
        Args:
            user_id: User identifier
            role_id: Role identifier
            
        Returns:
            bool: Assignment success
        """
        
        try:
            role = self.role_manager.get_role(role_id)
            if not role or not role.is_assignable:
                return False
            
            # Check max assignments
            if role.max_assignments:
                current_assignments = sum(1 for roles in self.user_roles.values() if role_id in roles)
                if current_assignments >= role.max_assignments:
                    return False
            
            self.user_roles[user_id].add(role_id)
            self._save_user_roles()
            
            # Invalidate cache
            self._invalidate_user_cache(user_id)
            
            self.logger.info(f"Assigned role {role_id} to user {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Role assignment failed: {str(e)}")
            return False
    
    def remove_role_from_user(self, user_id: str, role_id: str) -> bool:
        """Remove role from user
        
        Args:
            user_id: User identifier
            role_id: Role identifier
            
        Returns:
            bool: Removal success
        """
        
        try:
            if role_id in self.user_roles[user_id]:
                self.user_roles[user_id].remove(role_id)
                self._save_user_roles()
                
                # Invalidate cache
                self._invalidate_user_cache(user_id)
                
                self.logger.info(f"Removed role {role_id} from user {user_id}")
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Role removal failed: {str(e)}")
            return False
    
    def get_user_roles(self, user_id: str) -> Set[str]:
        """Get user roles
        
        Args:
            user_id: User identifier
            
        Returns:
            Set[str]: Role IDs
        """
        
        return self.user_roles[user_id].copy()
    
    def get_user_permissions(self, user_id: str) -> Set[str]:
        """Get user permissions (including inherited from roles)
        
        Args:
            user_id: User identifier
            
        Returns:
            Set[str]: Permission IDs
        """
        
        # Check cache
        if user_id in self._permission_cache:
            cache_time = self._cache_timestamps.get(user_id)
            if cache_time and datetime.utcnow() - cache_time < self._cache_ttl:
                return self._permission_cache[user_id].copy()
        
        # Calculate permissions
        permissions = set()
        
        for role_id in self.user_roles[user_id]:
            role_permissions = self.role_manager.get_role_permissions(role_id, include_inherited=True)
            permissions.update(role_permissions)
        
        # Cache result
        self._permission_cache[user_id] = permissions
        self._cache_timestamps[user_id] = datetime.utcnow()
        
        return permissions.copy()
    
    def check_permission(
        self,
        user_id: str,
        resource: str,
        action: str,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Check if user has permission for resource and action
        
        Args:
            user_id: User identifier
            resource: Resource identifier
            action: Action to perform
            context: Additional context
            
        Returns:
            bool: Permission granted
        """
        
        try:
            # Create access request
            request = AccessRequest(
                request_id=f"req_{uuid.uuid4().hex}",
                subject=user_id,
                resource=resource,
                action=action,
                context=context or {}
            )
            
            # Make access decision
            decision = self.make_access_decision(request)
            
            return decision.decision == AccessDecision.ALLOW
            
        except Exception as e:
            self.logger.error(f"Permission check failed: {str(e)}")
            return False
    
    def make_access_decision(self, request: AccessRequest) -> AccessDecisionResult:
        """Make access control decision
        
        Args:
            request: Access request
            
        Returns:
            AccessDecisionResult: Decision result
        """
        
        start_time = time.time()
        
        try:
            # Initialize result
            result = AccessDecisionResult(
                request_id=request.request_id,
                decision=AccessDecision.DENY
            )
            
            # Get user permissions
            user_permissions = self.get_user_permissions(request.subject)
            
            # Check RBAC permissions first
            rbac_allowed = self._check_rbac_permissions(
                user_permissions, request.resource, request.action
            )
            
            if rbac_allowed:
                result.decision = AccessDecision.ALLOW
            
            # Evaluate policies (ABAC)
            policy_decision = self._evaluate_policies(request)
            
            # Combine decisions (policies can override RBAC)
            if policy_decision == AccessDecision.DENY:
                result.decision = AccessDecision.DENY
                result.deny_reasons.append("Denied by access policy")
            elif policy_decision == AccessDecision.ALLOW:
                result.decision = AccessDecision.ALLOW
            
            # Log decision
            result.evaluation_time_ms = (time.time() - start_time) * 1000
            self.access_logs.append(result)
            
            # Keep only recent logs
            cutoff = datetime.utcnow() - timedelta(days=30)
            self.access_logs = [log for log in self.access_logs if log.timestamp > cutoff]
            
            self.logger.debug(
                f"Access decision: {result.decision} for {request.subject} -> {request.resource}:{request.action}"
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"Access decision failed: {str(e)}")
            
            result = AccessDecisionResult(
                request_id=request.request_id,
                decision=AccessDecision.DENY,
                deny_reasons=[f"System error: {str(e)}"],
                evaluation_time_ms=(time.time() - start_time) * 1000
            )
            
            return result
    
    def create_policy(
        self,
        name: str,
        description: str,
        effect: PolicyEffect,
        subjects: Optional[List[str]] = None,
        resources: Optional[List[str]] = None,
        actions: Optional[List[str]] = None,
        conditions: Optional[List[PolicyCondition]] = None,
        priority: int = 0,
        created_by: Optional[str] = None
    ) -> str:
        """Create access policy
        
        Args:
            name: Policy name
            description: Policy description
            effect: Policy effect (allow/deny)
            subjects: Subject patterns
            resources: Resource patterns
            actions: Action patterns
            conditions: Policy conditions
            priority: Policy priority
            created_by: Creator user ID
            
        Returns:
            str: Policy ID
        """
        
        try:
            policy_id = f"policy_{uuid.uuid4().hex}"
            
            policy = AccessPolicy(
                policy_id=policy_id,
                name=name,
                description=description,
                effect=effect,
                subjects=subjects or [],
                resources=resources or [],
                actions=actions or [],
                conditions=conditions or [],
                priority=priority,
                created_by=created_by
            )
            
            self.policies[policy_id] = policy
            self._save_policy(policy)
            
            self.logger.info(f"Created policy: {name} ({policy_id})")
            return policy_id
            
        except Exception as e:
            self.logger.error(f"Policy creation failed: {str(e)}")
            raise
    
    def get_policy(self, policy_id: str) -> Optional[AccessPolicy]:
        """Get policy by ID"""
        return self.policies.get(policy_id)
    
    def list_policies(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """List all policies
        
        Args:
            active_only: Only return active policies
            
        Returns:
            List[Dict[str, Any]]: Policy information
        """
        
        policies = []
        
        for policy in self.policies.values():
            if not active_only or policy.is_active:
                policies.append(policy.to_dict())
        
        return sorted(policies, key=lambda x: (-x["priority"], x["name"]))
    
    def get_access_statistics(self) -> Dict[str, Any]:
        """Get access control statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        now = datetime.utcnow()
        last_24h = now - timedelta(hours=24)
        last_7d = now - timedelta(days=7)
        
        # Filter recent logs
        recent_logs_24h = [log for log in self.access_logs if log.timestamp >= last_24h]
        recent_logs_7d = [log for log in self.access_logs if log.timestamp >= last_7d]
        
        # Count by decision
        decision_counts_24h = defaultdict(int)
        decision_counts_7d = defaultdict(int)
        
        for log in recent_logs_24h:
            decision_counts_24h[log.decision] += 1
        
        for log in recent_logs_7d:
            decision_counts_7d[log.decision] += 1
        
        # Calculate average evaluation time
        avg_eval_time_24h = 0.0
        if recent_logs_24h:
            avg_eval_time_24h = sum(log.evaluation_time_ms for log in recent_logs_24h) / len(recent_logs_24h)
        
        return {
            "total_policies": len(self.policies),
            "active_policies": len([p for p in self.policies.values() if p.is_active]),
            "total_roles": len(self.role_manager.roles),
            "total_permissions": len(self.role_manager.permissions),
            "user_role_assignments": sum(len(roles) for roles in self.user_roles.values()),
            "access_decisions": {
                "last_24h": {
                    "total": len(recent_logs_24h),
                    "by_decision": dict(decision_counts_24h),
                    "avg_evaluation_time_ms": round(avg_eval_time_24h, 2)
                },
                "last_7d": {
                    "total": len(recent_logs_7d),
                    "by_decision": dict(decision_counts_7d)
                }
            }
        }
    
    def _check_rbac_permissions(
        self,
        user_permissions: Set[str],
        resource: str,
        action: str
    ) -> bool:
        """Check RBAC permissions"""
        
        # Build required permission patterns
        permission_patterns = [
            f"{resource}.{action}",
            f"{resource}.*",
            f"*.{action}",
            "*.*"
        ]
        
        # Check if user has any matching permission
        for permission_id in user_permissions:
            permission = self.role_manager.get_permission(permission_id)
            if permission and permission.is_active:
                perm_name = permission.name
                
                for pattern in permission_patterns:
                    if self._matches_permission_pattern(perm_name, pattern):
                        return True
        
        return False
    
    def _matches_permission_pattern(self, permission: str, pattern: str) -> bool:
        """Check if permission matches pattern"""
        
        import fnmatch
        return fnmatch.fnmatch(permission, pattern)
    
    def _evaluate_policies(self, request: AccessRequest) -> AccessDecision:
        """Evaluate access policies"""
        
        # Get applicable policies sorted by priority
        applicable_policies = []
        
        for policy in self.policies.values():
            if policy.is_applicable(
                request.subject, request.resource, request.action, request.context
            ):
                applicable_policies.append(policy)
        
        # Sort by priority (higher first)
        applicable_policies.sort(key=lambda p: p.priority, reverse=True)
        
        # Evaluate policies
        for policy in applicable_policies:
            if policy.effect == PolicyEffect.DENY:
                return AccessDecision.DENY
            elif policy.effect == PolicyEffect.ALLOW:
                return AccessDecision.ALLOW
        
        return AccessDecision.ABSTAIN
    
    def _invalidate_user_cache(self, user_id: str):
        """Invalidate user permission cache"""
        
        if user_id in self._permission_cache:
            del self._permission_cache[user_id]
        
        if user_id in self._cache_timestamps:
            del self._cache_timestamps[user_id]
    
    def _initialize_default_policies(self):
        """Initialize default access policies"""
        
        # Admin access policy
        if not any(p.name == "admin_full_access" for p in self.policies.values()):
            self.create_policy(
                name="admin_full_access",
                description="Full access for administrators",
                effect=PolicyEffect.ALLOW,
                subjects=["role:admin"],
                resources=["*"],
                actions=["*"],
                priority=1000,
                created_by="system"
            )
        
        # Deny guest write access
        if not any(p.name == "guest_write_deny" for p in self.policies.values()):
            self.create_policy(
                name="guest_write_deny",
                description="Deny write access for guests",
                effect=PolicyEffect.DENY,
                subjects=["role:guest"],
                resources=["*"],
                actions=["write", "create", "delete", "update", "manage"],
                priority=900,
                created_by="system"
            )
    
    def _save_policy(self, policy: AccessPolicy):
        """Save policy to storage"""
        
        try:
            policy_file = self.storage_path / f"policy_{policy.policy_id}.json"
            
            with open(policy_file, "w") as f:
                json.dump(policy.to_dict(), f, indent=2)
            
        except Exception as e:
            self.logger.error(f"Failed to save policy {policy.policy_id}: {str(e)}")
    
    def _save_user_roles(self):
        """Save user role assignments"""
        
        try:
            user_roles_file = self.storage_path / "user_roles.json"
            
            # Convert sets to lists for JSON serialization
            user_roles_data = {
                user_id: list(roles) for user_id, roles in self.user_roles.items()
            }
            
            with open(user_roles_file, "w") as f:
                json.dump(user_roles_data, f, indent=2)
            
        except Exception as e:
            self.logger.error(f"Failed to save user roles: {str(e)}")
    
    def _load_policies(self):
        """Load policies from storage"""
        
        try:
            policy_files = list(self.storage_path.glob("policy_*.json"))
            
            for policy_file in policy_files:
                try:
                    with open(policy_file, "r") as f:
                        policy_data = json.load(f)
                    
                    policy = AccessPolicy.from_dict(policy_data)
                    self.policies[policy.policy_id] = policy
                    
                except Exception as e:
                    self.logger.error(f"Failed to load policy from {policy_file}: {str(e)}")
            
            self.logger.info(f"Loaded {len(self.policies)} policies from storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load policies: {str(e)}")
    
    def _load_user_roles(self):
        """Load user role assignments"""
        
        try:
            user_roles_file = self.storage_path / "user_roles.json"
            
            if user_roles_file.exists():
                with open(user_roles_file, "r") as f:
                    user_roles_data = json.load(f)
                
                # Convert lists back to sets
                for user_id, roles in user_roles_data.items():
                    self.user_roles[user_id] = set(roles)
                
                self.logger.info(f"Loaded user role assignments for {len(self.user_roles)} users")
            
        except Exception as e:
            self.logger.error(f"Failed to load user roles: {str(e)}")
    
    def _start_background_tasks(self):
        """Start background maintenance tasks"""
        
        def cleanup_task():
            """Background cleanup task"""
            while True:
                try:
                    # Clean expired cache entries
                    now = datetime.utcnow()
                    expired_users = []
                    
                    for user_id, timestamp in self._cache_timestamps.items():
                        if now - timestamp > self._cache_ttl:
                            expired_users.append(user_id)
                    
                    for user_id in expired_users:
                        self._invalidate_user_cache(user_id)
                    
                    if expired_users:
                        self.logger.debug(f"Cleaned up {len(expired_users)} expired cache entries")
                    
                    # Clean old access logs
                    cutoff = datetime.utcnow() - timedelta(days=30)
                    old_count = len(self.access_logs)
                    self.access_logs = [log for log in self.access_logs if log.timestamp > cutoff]
                    
                    if len(self.access_logs) < old_count:
                        self.logger.info(f"Cleaned up {old_count - len(self.access_logs)} old access logs")
                    
                    # Sleep for 10 minutes
                    time.sleep(600)
                    
                except Exception as e:
                    self.logger.error(f"Background cleanup task error: {str(e)}")
                    time.sleep(60)  # Sleep for 1 minute on error
        
        # Start cleanup thread
        cleanup_thread = threading.Thread(target=cleanup_task, daemon=True)
        cleanup_thread.start()
        
        self.logger.info("Background tasks started")

# Authorization decorators

def require_permission(auth_manager: AuthorizationManager, resource: str, action: str):
    """Decorator to require specific permission"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Get user ID from session or kwargs
            user_id = None
            session = kwargs.get('session')
            if session:
                user_id = session.user_id
            else:
                user_id = kwargs.get('user_id')
            
            if not user_id:
                raise ValueError("User authentication required")
            
            # Check permission
            context = kwargs.get('context', {})
            if not auth_manager.check_permission(user_id, resource, action, context):
                raise ValueError(f"Permission denied: {resource}:{action}")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

def require_role_permission(auth_manager: AuthorizationManager, role_name: str):
    """Decorator to require specific role"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Get user ID from session or kwargs
            user_id = None
            session = kwargs.get('session')
            if session:
                user_id = session.user_id
            else:
                user_id = kwargs.get('user_id')
            
            if not user_id:
                raise ValueError("User authentication required")
            
            # Get user roles
            user_roles = auth_manager.get_user_roles(user_id)
            
            # Check if user has required role
            has_role = False
            for role_id in user_roles:
                role = auth_manager.role_manager.get_role(role_id)
                if role and role.name == role_name:
                    has_role = True
                    break
            
            if not has_role:
                raise ValueError(f"Role required: {role_name}")
            
            return func(*args, **kwargs)
        
        return wrapper
    return decorator

# Example usage and testing
if __name__ == "__main__":
    # Initialize authorization manager
    auth_manager = AuthorizationManager()
    
    # Create test user and assign role
    user_id = "test_user_123"
    
    # Find admin role
    admin_role_id = None
    for role_id, role in auth_manager.role_manager.roles.items():
        if role.name == "admin":
            admin_role_id = role_id
            break
    
    if admin_role_id:
        auth_manager.assign_role_to_user(user_id, admin_role_id)
        print(f"Assigned admin role to user {user_id}")
    
    # Test permission check
    has_permission = auth_manager.check_permission(
        user_id, "system", "admin"
    )
    print(f"User has system admin permission: {has_permission}")
    
    # Get user permissions
    permissions = auth_manager.get_user_permissions(user_id)
    print(f"User permissions: {len(permissions)}")
    
    # Get statistics
    stats = auth_manager.get_access_statistics()
    print(f"Authorization statistics: {stats}")