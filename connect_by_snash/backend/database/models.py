# -*- coding: utf-8 -*-
"""
Connect by Snash - Database Models

SQLAlchemy models for the Connect by Snash platform:
- User management and authentication
- Workflow definitions and executions
- AI agent configurations and conversations
- Audit logging and security
- Performance metrics and analytics

Author: Snash World Team
Version: 1.0.0
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates
from sqlalchemy.dialects.postgresql import UUID
from werkzeug.security import generate_password_hash, check_password_hash
import json

Base = declarative_base()

class TimestampMixin:
    """Mixin for created_at and updated_at timestamps"""
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class User(Base, TimestampMixin):
    """User model for authentication and authorization"""
    __tablename__ = 'users'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    role = Column(String(50), nullable=False, default='user')
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    last_login = Column(DateTime)
    login_count = Column(Integer, default=0)
    preferences = Column(JSON, default=dict)
    avatar_url = Column(String(500))
    timezone = Column(String(50), default='UTC')
    language = Column(String(10), default='en')
    
    # Relationships
    workflows = relationship('Workflow', back_populates='owner', cascade='all, delete-orphan')
    agents = relationship('Agent', back_populates='owner', cascade='all, delete-orphan')
    conversations = relationship('Conversation', back_populates='user', cascade='all, delete-orphan')
    audit_logs = relationship('AuditLog', back_populates='user')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('role IN ("admin", "user", "viewer")', name='valid_role'),
        Index('idx_user_email_active', 'email', 'is_active'),
    )
    
    def set_password(self, password: str):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password: str) -> bool:
        """Check password against hash"""
        return check_password_hash(self.password_hash, password)
    
    @validates('email')
    def validate_email(self, key, email):
        """Validate email format"""
        import re
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            raise ValueError('Invalid email format')
        return email.lower()
    
    def to_dict(self, include_sensitive=False) -> Dict[str, Any]:
        """Convert to dictionary"""
        data = {
            'id': str(self.id),
            'email': self.email,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'role': self.role,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'login_count': self.login_count,
            'preferences': self.preferences,
            'avatar_url': self.avatar_url,
            'timezone': self.timezone,
            'language': self.language,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
        
        if include_sensitive:
            data['password_hash'] = self.password_hash
        
        return data

class Workflow(Base, TimestampMixin):
    """Workflow model for workflow definitions"""
    __tablename__ = 'workflows'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    version = Column(String(20), default='1.0.0')
    status = Column(String(20), default='draft', nullable=False)
    definition = Column(JSON, nullable=False)  # Workflow nodes and connections
    variables = Column(JSON, default=dict)
    settings = Column(JSON, default=dict)
    tags = Column(JSON, default=list)
    is_template = Column(Boolean, default=False)
    is_public = Column(Boolean, default=False)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    
    # Relationships
    owner = relationship('User', back_populates='workflows')
    executions = relationship('WorkflowExecution', back_populates='workflow', cascade='all, delete-orphan')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('status IN ("draft", "active", "inactive", "archived")', name='valid_status'),
        Index('idx_workflow_owner_status', 'owner_id', 'status'),
        Index('idx_workflow_name', 'name'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'version': self.version,
            'status': self.status,
            'definition': self.definition,
            'variables': self.variables,
            'settings': self.settings,
            'tags': self.tags,
            'is_template': self.is_template,
            'is_public': self.is_public,
            'owner_id': str(self.owner_id),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class WorkflowExecution(Base, TimestampMixin):
    """Workflow execution model for tracking workflow runs"""
    __tablename__ = 'workflow_executions'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey('workflows.id'), nullable=False)
    status = Column(String(20), default='running', nullable=False)
    input_data = Column(JSON, default=dict)
    output_data = Column(JSON, default=dict)
    error_log = Column(JSON, default=list)
    node_results = Column(JSON, default=dict)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime)
    duration = Column(Float)  # Duration in seconds
    triggered_by = Column(String(100))  # manual, schedule, webhook, etc.
    
    # Relationships
    workflow = relationship('Workflow', back_populates='executions')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('status IN ("running", "completed", "failed", "cancelled", "timeout")', name='valid_status'),
        Index('idx_execution_workflow_status', 'workflow_id', 'status'),
        Index('idx_execution_start_time', 'start_time'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'workflow_id': str(self.workflow_id),
            'status': self.status,
            'input_data': self.input_data,
            'output_data': self.output_data,
            'error_log': self.error_log,
            'node_results': self.node_results,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration': self.duration,
            'triggered_by': self.triggered_by,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class Agent(Base, TimestampMixin):
    """AI Agent model for agent configurations"""
    __tablename__ = 'agents'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    type = Column(String(50), nullable=False)
    status = Column(String(20), default='inactive', nullable=False)
    system_prompt = Column(Text, nullable=False)
    model_provider = Column(String(50), nullable=False)
    model_name = Column(String(100), nullable=False)
    configuration = Column(JSON, default=dict)  # Model parameters
    capabilities = Column(JSON, default=list)  # Agent capabilities
    metrics = Column(JSON, default=dict)  # Performance metrics
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    
    # Relationships
    owner = relationship('User', back_populates='agents')
    conversations = relationship('Conversation', back_populates='agent', cascade='all, delete-orphan')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('status IN ("inactive", "active", "busy", "error", "maintenance")', name='valid_status'),
        CheckConstraint('type IN ("general", "specialist", "coordinator", "analyzer", "creator", "reviewer", "assistant", "researcher")', name='valid_type'),
        Index('idx_agent_owner_status', 'owner_id', 'status'),
        Index('idx_agent_name', 'name'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'type': self.type,
            'status': self.status,
            'system_prompt': self.system_prompt,
            'model_provider': self.model_provider,
            'model_name': self.model_name,
            'configuration': self.configuration,
            'capabilities': self.capabilities,
            'metrics': self.metrics,
            'owner_id': str(self.owner_id),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class Conversation(Base, TimestampMixin):
    """Conversation model for agent interactions"""
    __tablename__ = 'conversations'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey('agents.id'), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    title = Column(String(255))
    context = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)
    message_count = Column(Integer, default=0)
    
    # Relationships
    agent = relationship('Agent', back_populates='conversations')
    user = relationship('User', back_populates='conversations')
    messages = relationship('Message', back_populates='conversation', cascade='all, delete-orphan')
    
    # Constraints
    __table_args__ = (
        Index('idx_conversation_agent_user', 'agent_id', 'user_id'),
        Index('idx_conversation_active', 'is_active'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'agent_id': str(self.agent_id),
            'user_id': str(self.user_id),
            'title': self.title,
            'context': self.context,
            'is_active': self.is_active,
            'message_count': self.message_count,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class Message(Base, TimestampMixin):
    """Message model for conversation messages"""
    __tablename__ = 'messages'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey('conversations.id'), nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    meta_data = Column(JSON, default=dict)
    tokens_used = Column(Integer)
    response_time = Column(Float)  # Response time in seconds
    
    # Relationships
    conversation = relationship('Conversation', back_populates='messages')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('role IN ("user", "assistant", "system")', name='valid_role'),
        Index('idx_message_conversation_created', 'conversation_id', 'created_at'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'conversation_id': str(self.conversation_id),
            'role': self.role,
            'content': self.content,
            'metadata': self.meta_data,
            'tokens_used': self.tokens_used,
            'response_time': self.response_time,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class AuditLog(Base, TimestampMixin):
    """Audit log model for security and compliance"""
    __tablename__ = 'audit_logs'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'))
    action = Column(String(100), nullable=False)
    resource_type = Column(String(50))
    resource_id = Column(String(100))
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    details = Column(JSON, default=dict)
    severity = Column(String(20), default='info')
    
    # Relationships
    user = relationship('User', back_populates='audit_logs')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('severity IN ("debug", "info", "warning", "error", "critical")', name='valid_severity'),
        Index('idx_audit_user_action', 'user_id', 'action'),
        Index('idx_audit_created_at', 'created_at'),
        Index('idx_audit_severity', 'severity'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'user_id': str(self.user_id) if self.user_id else None,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'details': self.details,
            'severity': self.severity,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class Integration(Base, TimestampMixin):
    """Integration model for external service connections"""
    __tablename__ = 'integrations'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    type = Column(String(50), nullable=False)  # api, database, webhook, etc.
    provider = Column(String(100), nullable=False)
    status = Column(String(20), default='inactive', nullable=False)
    configuration = Column(JSON, nullable=False)
    credentials = Column(JSON, default=dict)  # Encrypted credentials
    meta_data = Column(JSON, default=dict)
    owner_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    
    # Constraints
    __table_args__ = (
        CheckConstraint('status IN ("inactive", "active", "error", "maintenance")', name='valid_status'),
        Index('idx_integration_owner_type', 'owner_id', 'type'),
        Index('idx_integration_provider', 'provider'),
    )
    
    def to_dict(self, include_credentials=False) -> Dict[str, Any]:
        """Convert to dictionary"""
        data = {
            'id': str(self.id),
            'name': self.name,
            'type': self.type,
            'provider': self.provider,
            'status': self.status,
            'configuration': self.configuration,
            'metadata': self.meta_data,
            'owner_id': str(self.owner_id),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
        
        if include_credentials:
            data['credentials'] = self.credentials
        
        return data

class SystemMetric(Base, TimestampMixin):
    """System metrics model for monitoring and analytics"""
    __tablename__ = 'system_metrics'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    metric_name = Column(String(100), nullable=False)
    metric_type = Column(String(50), nullable=False)  # counter, gauge, histogram
    value = Column(Float, nullable=False)
    labels = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Constraints
    __table_args__ = (
        CheckConstraint('metric_type IN ("counter", "gauge", "histogram")', name='valid_metric_type'),
        Index('idx_metric_name_timestamp', 'metric_name', 'timestamp'),
        Index('idx_metric_timestamp', 'timestamp'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'metric_name': self.metric_name,
            'metric_type': self.metric_type,
            'value': self.value,
            'labels': self.labels,
            'timestamp': self.timestamp.isoformat(),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class APIKey(Base, TimestampMixin):
    """API Key model for API authentication"""
    __tablename__ = 'api_keys'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    key_hash = Column(String(255), nullable=False, unique=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    permissions = Column(JSON, default=list)
    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime)
    last_used = Column(DateTime)
    usage_count = Column(Integer, default=0)
    
    # Constraints
    __table_args__ = (
        Index('idx_apikey_user_active', 'user_id', 'is_active'),
        Index('idx_apikey_hash', 'key_hash'),
    )
    
    def to_dict(self, include_hash=False) -> Dict[str, Any]:
        """Convert to dictionary"""
        data = {
            'id': str(self.id),
            'name': self.name,
            'user_id': str(self.user_id),
            'permissions': self.permissions,
            'is_active': self.is_active,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'last_used': self.last_used.isoformat() if self.last_used else None,
            'usage_count': self.usage_count,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
        
        if include_hash:
            data['key_hash'] = self.key_hash
        
        return data

# Create all tables
def create_tables(engine):
    """Create all database tables"""
    Base.metadata.create_all(engine)

# Drop all tables
def drop_tables(engine):
    """Drop all database tables"""
    Base.metadata.drop_all(engine)