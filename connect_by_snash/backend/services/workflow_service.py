# -*- coding: utf-8 -*-
"""
Connect by Snash - Workflow Service

Comprehensive workflow management service providing:
- Workflow creation and management
- Visual workflow builder support
- Workflow execution and monitoring
- Template management
- Version control and rollback
- Scheduling and automation
- Performance analytics

Author: Snash World Team
Version: 1.0.0
"""

import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

# Import our models and managers
from ..database.models import User, Workflow, WorkflowExecution
from ..database.manager import get_database_manager
from ..workflow.engine import WorkflowEngine, WorkflowStatus, NodeType
from ..monitoring.metrics import get_metrics_collector
from ..security.manager import get_security_manager, Permission

logger = logging.getLogger(__name__)

class WorkflowTemplate(Enum):
    """Pre-built workflow templates"""
    DATA_PROCESSING = "data_processing"
    EMAIL_AUTOMATION = "email_automation"
    API_INTEGRATION = "api_integration"
    CONTENT_GENERATION = "content_generation"
    CUSTOMER_SUPPORT = "customer_support"
    SOCIAL_MEDIA = "social_media"
    DOCUMENT_PROCESSING = "document_processing"
    NOTIFICATION_SYSTEM = "notification_system"

class ScheduleType(Enum):
    """Workflow schedule types"""
    MANUAL = "manual"
    CRON = "cron"
    INTERVAL = "interval"
    EVENT_DRIVEN = "event_driven"
    WEBHOOK = "webhook"

@dataclass
class WorkflowSchedule:
    """Workflow scheduling configuration"""
    schedule_type: ScheduleType
    expression: str  # Cron expression or interval
    timezone: str = "UTC"
    enabled: bool = True
    next_run: Optional[datetime] = None
    last_run: Optional[datetime] = None

@dataclass
class WorkflowMetrics:
    """Workflow performance metrics"""
    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    average_duration: float = 0.0
    last_execution: Optional[datetime] = None
    success_rate: float = 0.0

@dataclass
class WorkflowVersion:
    """Workflow version information"""
    version: str
    definition: Dict[str, Any]
    created_at: datetime
    created_by: str
    changelog: str = ""
    is_active: bool = False

class WorkflowService:
    """
    Comprehensive workflow management service handling workflow lifecycle,
    execution, monitoring, and analytics.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.db_manager = get_database_manager()
        self.workflow_engine = WorkflowEngine()
        self.metrics_collector = get_metrics_collector()
        self.security_manager = get_security_manager()
        
        # Execution configuration
        self.max_concurrent_executions = self.config.get('max_concurrent_executions', 10)
        self.execution_timeout = self.config.get('execution_timeout_seconds', 3600)
        
        # Thread pool for async execution
        self._executor = ThreadPoolExecutor(max_workers=self.max_concurrent_executions)
        
        # Active executions tracking
        self._active_executions: Dict[str, threading.Thread] = {}
        self._execution_lock = threading.RLock()
        
        # Workflow templates
        self._templates = self._initialize_templates()
        
        # Scheduled workflows
        self._scheduled_workflows: Dict[str, WorkflowSchedule] = {}
        self._scheduler_running = False
        self._scheduler_thread = None
        
        # Start scheduler
        self._start_scheduler()
        
        logger.info("Workflow Service initialized")
    
    def create_workflow(self, user_id: str, name: str, description: str,
                       definition: Dict[str, Any],
                       tags: Optional[List[str]] = None,
                       is_public: bool = False) -> Dict[str, Any]:
        """Create a new workflow"""
        
        # Validate workflow definition
        self._validate_workflow_definition(definition)
        
        with self.db_manager.get_session() as session:
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if not self.security_manager.check_permission(user.role, Permission.WORKFLOW_CREATE):
                raise PermissionError("Insufficient permissions to create workflow")
            
            # Create workflow
            workflow = Workflow(
                name=name,
                description=description,
                definition=definition,
                owner_id=user_id,
                status=WorkflowStatus.DRAFT.value,
                tags=tags or [],
                is_public=is_public,
                version="1.0.0"
            )
            
            session.add(workflow)
            session.commit()
            session.refresh(workflow)
            
            # Register with workflow engine
            self.workflow_engine.create_workflow(
                workflow_id=workflow.id,
                definition=definition,
                metadata={
                    'name': name,
                    'owner_id': user_id,
                    'created_at': workflow.created_at.isoformat()
                }
            )
            
            # Track metrics
            self.metrics_collector.increment('workflows.created')
            
            logger.info(f"Workflow created: {workflow.id} by user {user_id}")
            
            return {
                'workflow_id': workflow.id,
                'name': workflow.name,
                'description': workflow.description,
                'status': workflow.status,
                'version': workflow.version,
                'created_at': workflow.created_at.isoformat()
            }
    
    def get_workflow(self, workflow_id: str, user_id: str) -> Dict[str, Any]:
        """Get workflow by ID"""
        
        with self.db_manager.get_session() as session:
            workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
            
            if not workflow:
                raise ValueError("Workflow not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            # Check if user can access workflow
            if (workflow.owner_id != user_id and 
                not workflow.is_public and 
                not self.security_manager.check_permission(user.role, Permission.WORKFLOW_READ)):
                raise PermissionError("Insufficient permissions to access workflow")
            
            # Get execution statistics
            execution_stats = self._get_workflow_stats(session, workflow_id)
            
            return {
                'workflow_id': workflow.id,
                'name': workflow.name,
                'description': workflow.description,
                'definition': workflow.definition,
                'status': workflow.status,
                'version': workflow.version,
                'owner_id': workflow.owner_id,
                'tags': workflow.tags,
                'is_public': workflow.is_public,
                'created_at': workflow.created_at.isoformat(),
                'updated_at': workflow.updated_at.isoformat(),
                'stats': execution_stats
            }
    
    def update_workflow(self, workflow_id: str, user_id: str,
                       name: Optional[str] = None,
                       description: Optional[str] = None,
                       definition: Optional[Dict[str, Any]] = None,
                       tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """Update workflow"""
        
        with self.db_manager.get_session() as session:
            workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
            
            if not workflow:
                raise ValueError("Workflow not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (workflow.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.WORKFLOW_UPDATE)):
                raise PermissionError("Insufficient permissions to update workflow")
            
            # Update fields
            if name is not None:
                workflow.name = name
            if description is not None:
                workflow.description = description
            if tags is not None:
                workflow.tags = tags
            
            if definition is not None:
                # Validate new definition
                self._validate_workflow_definition(definition)
                
                # Create new version
                old_version = workflow.version
                workflow.definition = definition
                workflow.version = self._increment_version(old_version)
                
                # Update in workflow engine
                self.workflow_engine.update_workflow(workflow_id, definition)
            
            workflow.updated_at = datetime.utcnow()
            session.commit()
            
            logger.info(f"Workflow updated: {workflow_id} by user {user_id}")
            
            return {
                'workflow_id': workflow.id,
                'name': workflow.name,
                'description': workflow.description,
                'status': workflow.status,
                'version': workflow.version,
                'updated_at': workflow.updated_at.isoformat()
            }
    
    def delete_workflow(self, workflow_id: str, user_id: str) -> bool:
        """Delete workflow"""
        
        with self.db_manager.get_session() as session:
            workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
            
            if not workflow:
                raise ValueError("Workflow not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (workflow.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.WORKFLOW_DELETE)):
                raise PermissionError("Insufficient permissions to delete workflow")
            
            # Check if workflow has active executions
            active_executions = session.query(WorkflowExecution).filter(
                and_(
                    WorkflowExecution.workflow_id == workflow_id,
                    WorkflowExecution.status.in_(['running', 'pending'])
                )
            ).count()
            
            if active_executions > 0:
                raise ValueError("Cannot delete workflow with active executions")
            
            # Delete from workflow engine
            self.workflow_engine.delete_workflow(workflow_id)
            
            # Soft delete (mark as deleted)
            workflow.is_deleted = True
            workflow.deleted_at = datetime.utcnow()
            session.commit()
            
            # Track metrics
            self.metrics_collector.increment('workflows.deleted')
            
            logger.info(f"Workflow deleted: {workflow_id} by user {user_id}")
            
            return True
    
    def execute_workflow(self, workflow_id: str, user_id: str,
                        input_data: Optional[Dict[str, Any]] = None,
                        async_execution: bool = True) -> Dict[str, Any]:
        """Execute workflow"""
        
        with self.db_manager.get_session() as session:
            workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
            
            if not workflow:
                raise ValueError("Workflow not found")
            
            # Check permissions
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (workflow.owner_id != user_id and 
                not workflow.is_public and 
                not self.security_manager.check_permission(user.role, Permission.WORKFLOW_EXECUTE)):
                raise PermissionError("Insufficient permissions to execute workflow")
            
            # Check workflow status
            if workflow.status not in [WorkflowStatus.ACTIVE.value, WorkflowStatus.DRAFT.value]:
                raise ValueError(f"Cannot execute workflow in status: {workflow.status}")
            
            # Create execution record
            execution = WorkflowExecution(
                workflow_id=workflow_id,
                user_id=user_id,
                input_data=input_data or {},
                status='pending'
            )
            
            session.add(execution)
            session.commit()
            session.refresh(execution)
            
            execution_id = execution.id
            
            # Track metrics
            self.metrics_collector.increment('workflows.executed')
            
            if async_execution:
                # Execute asynchronously
                future = self._executor.submit(
                    self._execute_workflow_async,
                    execution_id, workflow_id, input_data or {}
                )
                
                return {
                    'execution_id': execution_id,
                    'status': 'pending',
                    'async': True,
                    'started_at': execution.started_at.isoformat() if execution.started_at else None
                }
            else:
                # Execute synchronously
                result = self._execute_workflow_sync(execution_id, workflow_id, input_data or {})
                return result
    
    def _execute_workflow_async(self, execution_id: str, workflow_id: str, input_data: Dict[str, Any]):
        """Execute workflow asynchronously"""
        try:
            with self.db_manager.get_session() as session:
                execution = session.query(WorkflowExecution).filter(
                    WorkflowExecution.id == execution_id
                ).first()
                
                if not execution:
                    logger.error(f"Execution not found: {execution_id}")
                    return
                
                # Update status to running
                execution.status = 'running'
                execution.started_at = datetime.utcnow()
                session.commit()
                
                # Execute workflow
                result = self.workflow_engine.execute_workflow(workflow_id, input_data)
                
                # Update execution with results
                execution.status = 'completed' if result.get('success') else 'failed'
                execution.completed_at = datetime.utcnow()
                execution.output_data = result.get('output', {})
                execution.error_message = result.get('error')
                execution.node_results = result.get('node_results', {})
                
                session.commit()
                
                # Track metrics
                duration = (execution.completed_at - execution.started_at).total_seconds()
                self.metrics_collector.histogram('workflow.execution.duration', duration)
                
                if execution.status == 'completed':
                    self.metrics_collector.increment('workflows.completed')
                else:
                    self.metrics_collector.increment('workflows.failed')
                
                logger.info(f"Workflow execution completed: {execution_id}")
                
        except Exception as e:
            logger.error(f"Workflow execution failed: {execution_id} - {str(e)}")
            
            # Update execution with error
            with self.db_manager.get_session() as session:
                execution = session.query(WorkflowExecution).filter(
                    WorkflowExecution.id == execution_id
                ).first()
                
                if execution:
                    execution.status = 'failed'
                    execution.completed_at = datetime.utcnow()
                    execution.error_message = str(e)
                    session.commit()
                    
                    self.metrics_collector.increment('workflows.failed')
    
    def _execute_workflow_sync(self, execution_id: str, workflow_id: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute workflow synchronously"""
        
        with self.db_manager.get_session() as session:
            execution = session.query(WorkflowExecution).filter(
                WorkflowExecution.id == execution_id
            ).first()
            
            if not execution:
                raise ValueError("Execution not found")
            
            try:
                # Update status to running
                execution.status = 'running'
                execution.started_at = datetime.utcnow()
                session.commit()
                
                # Execute workflow
                result = self.workflow_engine.execute_workflow(workflow_id, input_data)
                
                # Update execution with results
                execution.status = 'completed' if result.get('success') else 'failed'
                execution.completed_at = datetime.utcnow()
                execution.output_data = result.get('output', {})
                execution.error_message = result.get('error')
                execution.node_results = result.get('node_results', {})
                
                session.commit()
                
                # Track metrics
                duration = (execution.completed_at - execution.started_at).total_seconds()
                self.metrics_collector.histogram('workflow.execution.duration', duration)
                
                if execution.status == 'completed':
                    self.metrics_collector.increment('workflows.completed')
                else:
                    self.metrics_collector.increment('workflows.failed')
                
                return {
                    'execution_id': execution_id,
                    'status': execution.status,
                    'output_data': execution.output_data,
                    'error_message': execution.error_message,
                    'started_at': execution.started_at.isoformat(),
                    'completed_at': execution.completed_at.isoformat(),
                    'duration': duration
                }
                
            except Exception as e:
                # Update execution with error
                execution.status = 'failed'
                execution.completed_at = datetime.utcnow()
                execution.error_message = str(e)
                session.commit()
                
                self.metrics_collector.increment('workflows.failed')
                
                raise e
    
    def get_execution_status(self, execution_id: str, user_id: str) -> Dict[str, Any]:
        """Get workflow execution status"""
        
        with self.db_manager.get_session() as session:
            execution = session.query(WorkflowExecution).filter(
                WorkflowExecution.id == execution_id
            ).first()
            
            if not execution:
                raise ValueError("Execution not found")
            
            # Check permissions
            workflow = session.query(Workflow).filter(
                Workflow.id == execution.workflow_id
            ).first()
            
            if not workflow:
                raise ValueError("Workflow not found")
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (execution.user_id != user_id and 
                workflow.owner_id != user_id and 
                not self.security_manager.check_permission(user.role, Permission.WORKFLOW_READ)):
                raise PermissionError("Insufficient permissions to view execution")
            
            result = {
                'execution_id': execution.id,
                'workflow_id': execution.workflow_id,
                'status': execution.status,
                'input_data': execution.input_data,
                'created_at': execution.created_at.isoformat()
            }
            
            if execution.started_at:
                result['started_at'] = execution.started_at.isoformat()
            
            if execution.completed_at:
                result['completed_at'] = execution.completed_at.isoformat()
                result['duration'] = (execution.completed_at - execution.started_at).total_seconds()
            
            if execution.output_data:
                result['output_data'] = execution.output_data
            
            if execution.error_message:
                result['error_message'] = execution.error_message
            
            if execution.node_results:
                result['node_results'] = execution.node_results
            
            return result
    
    def list_workflows(self, user_id: str, page: int = 1, page_size: int = 20,
                      status: Optional[str] = None,
                      tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """List workflows for user"""
        
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            # Build query
            query = session.query(Workflow).filter(
                or_(
                    Workflow.owner_id == user_id,
                    Workflow.is_public == True
                )
            ).filter(Workflow.is_deleted != True)
            
            # Apply filters
            if status:
                query = query.filter(Workflow.status == status)
            
            if tags:
                for tag in tags:
                    query = query.filter(Workflow.tags.contains([tag]))
            
            # Get total count
            total_count = query.count()
            
            # Apply pagination
            offset = (page - 1) * page_size
            workflows = query.order_by(desc(Workflow.updated_at)).offset(offset).limit(page_size).all()
            
            # Format results
            workflow_list = []
            for workflow in workflows:
                stats = self._get_workflow_stats(session, workflow.id)
                
                workflow_list.append({
                    'workflow_id': workflow.id,
                    'name': workflow.name,
                    'description': workflow.description,
                    'status': workflow.status,
                    'version': workflow.version,
                    'owner_id': workflow.owner_id,
                    'tags': workflow.tags,
                    'is_public': workflow.is_public,
                    'created_at': workflow.created_at.isoformat(),
                    'updated_at': workflow.updated_at.isoformat(),
                    'stats': stats
                })
            
            return {
                'workflows': workflow_list,
                'total_count': total_count,
                'page': page,
                'page_size': page_size,
                'total_pages': (total_count + page_size - 1) // page_size
            }
    
    def _get_workflow_stats(self, session: Session, workflow_id: str) -> Dict[str, Any]:
        """Get workflow execution statistics"""
        
        # Get execution counts
        total_executions = session.query(WorkflowExecution).filter(
            WorkflowExecution.workflow_id == workflow_id
        ).count()
        
        successful_executions = session.query(WorkflowExecution).filter(
            and_(
                WorkflowExecution.workflow_id == workflow_id,
                WorkflowExecution.status == 'completed'
            )
        ).count()
        
        failed_executions = session.query(WorkflowExecution).filter(
            and_(
                WorkflowExecution.workflow_id == workflow_id,
                WorkflowExecution.status == 'failed'
            )
        ).count()
        
        # Get last execution
        last_execution = session.query(WorkflowExecution).filter(
            WorkflowExecution.workflow_id == workflow_id
        ).order_by(desc(WorkflowExecution.created_at)).first()
        
        # Calculate success rate
        success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
        
        return {
            'total_executions': total_executions,
            'successful_executions': successful_executions,
            'failed_executions': failed_executions,
            'success_rate': round(success_rate, 2),
            'last_execution': last_execution.created_at.isoformat() if last_execution else None
        }
    
    def _validate_workflow_definition(self, definition: Dict[str, Any]):
        """Validate workflow definition structure"""
        
        required_fields = ['nodes', 'connections']
        for field in required_fields:
            if field not in definition:
                raise ValueError(f"Missing required field: {field}")
        
        # Validate nodes
        nodes = definition.get('nodes', [])
        if not isinstance(nodes, list):
            raise ValueError("Nodes must be a list")
        
        node_ids = set()
        for node in nodes:
            if not isinstance(node, dict):
                raise ValueError("Each node must be a dictionary")
            
            if 'id' not in node:
                raise ValueError("Each node must have an 'id' field")
            
            if node['id'] in node_ids:
                raise ValueError(f"Duplicate node ID: {node['id']}")
            
            node_ids.add(node['id'])
            
            if 'type' not in node:
                raise ValueError(f"Node {node['id']} must have a 'type' field")
        
        # Validate connections
        connections = definition.get('connections', [])
        if not isinstance(connections, list):
            raise ValueError("Connections must be a list")
        
        for connection in connections:
            if not isinstance(connection, dict):
                raise ValueError("Each connection must be a dictionary")
            
            required_conn_fields = ['source', 'target']
            for field in required_conn_fields:
                if field not in connection:
                    raise ValueError(f"Connection must have '{field}' field")
                
                if connection[field] not in node_ids:
                    raise ValueError(f"Connection references unknown node: {connection[field]}")
    
    def _increment_version(self, current_version: str) -> str:
        """Increment version number"""
        try:
            parts = current_version.split('.')
            if len(parts) == 3:
                major, minor, patch = map(int, parts)
                return f"{major}.{minor}.{patch + 1}"
            else:
                return "1.0.1"
        except ValueError:
            return "1.0.1"
    
    def _initialize_templates(self) -> Dict[str, Dict[str, Any]]:
        """Initialize workflow templates"""
        
        templates = {
            WorkflowTemplate.DATA_PROCESSING.value: {
                'name': 'Data Processing Pipeline',
                'description': 'Process and transform data from various sources',
                'definition': {
                    'nodes': [
                        {
                            'id': 'input',
                            'type': NodeType.TRIGGER.value,
                            'config': {'trigger_type': 'manual'}
                        },
                        {
                            'id': 'process',
                            'type': NodeType.ACTION.value,
                            'config': {'action_type': 'data_transform'}
                        },
                        {
                            'id': 'output',
                            'type': NodeType.ACTION.value,
                            'config': {'action_type': 'save_data'}
                        }
                    ],
                    'connections': [
                        {'source': 'input', 'target': 'process'},
                        {'source': 'process', 'target': 'output'}
                    ]
                }
            },
            WorkflowTemplate.EMAIL_AUTOMATION.value: {
                'name': 'Email Automation',
                'description': 'Automated email sending and processing',
                'definition': {
                    'nodes': [
                        {
                            'id': 'trigger',
                            'type': NodeType.TRIGGER.value,
                            'config': {'trigger_type': 'schedule'}
                        },
                        {
                            'id': 'compose',
                            'type': NodeType.ACTION.value,
                            'config': {'action_type': 'compose_email'}
                        },
                        {
                            'id': 'send',
                            'type': NodeType.ACTION.value,
                            'config': {'action_type': 'send_email'}
                        }
                    ],
                    'connections': [
                        {'source': 'trigger', 'target': 'compose'},
                        {'source': 'compose', 'target': 'send'}
                    ]
                }
            }
        }
        
        return templates
    
    def get_templates(self) -> List[Dict[str, Any]]:
        """Get available workflow templates"""
        
        return [
            {
                'template_id': template_id,
                'name': template_data['name'],
                'description': template_data['description']
            }
            for template_id, template_data in self._templates.items()
        ]
    
    def create_from_template(self, user_id: str, template_id: str,
                           name: str, description: Optional[str] = None) -> Dict[str, Any]:
        """Create workflow from template"""
        
        if template_id not in self._templates:
            raise ValueError("Template not found")
        
        template = self._templates[template_id]
        
        return self.create_workflow(
            user_id=user_id,
            name=name,
            description=description or template['description'],
            definition=template['definition']
        )
    
    def _start_scheduler(self):
        """Start workflow scheduler"""
        if not self._scheduler_running:
            self._scheduler_running = True
            self._scheduler_thread = threading.Thread(
                target=self._scheduler_loop,
                daemon=True
            )
            self._scheduler_thread.start()
            logger.info("Workflow scheduler started")
    
    def _scheduler_loop(self):
        """Scheduler main loop"""
        while self._scheduler_running:
            try:
                # Check for scheduled workflows
                # This is a simplified implementation
                # In production, use a proper scheduler like Celery
                
                # Sleep for 60 seconds before next check
                threading.Event().wait(60)
                
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                threading.Event().wait(60)
    
    def stop(self):
        """Stop workflow service"""
        self._scheduler_running = False
        
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=5)
        
        self._executor.shutdown(wait=True)
        logger.info("Workflow Service stopped")

# Global workflow service instance
_workflow_service = None

def get_workflow_service(config: Optional[Dict[str, Any]] = None) -> WorkflowService:
    """Get singleton workflow service instance"""
    global _workflow_service
    
    if _workflow_service is None:
        _workflow_service = WorkflowService(config)
    
    return _workflow_service