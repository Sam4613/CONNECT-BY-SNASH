# Connect by Snash - Workflow Engine
# Advanced Workflow Management and Orchestration

"""
Workflow Engine Module

This module provides comprehensive workflow management capabilities including:

- Visual workflow builder and designer
- Multi-step workflow execution
- State management and persistence
- Conditional branching and loops
- Error handling and recovery
- Parallel and sequential execution
- Workflow templates and reusability
- Real-time monitoring and analytics
- Integration with external systems
- Event-driven workflow triggers
"""

import logging
import asyncio
import uuid
import json
import time
from typing import Dict, Any, Optional, List, Set, Callable, Union, Type
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import threading
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

class WorkflowStatus(Enum):
    """Workflow execution status"""
    DRAFT = "draft"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"

class NodeType(Enum):
    """Workflow node types"""
    START = "start"
    END = "end"
    TASK = "task"
    DECISION = "decision"
    PARALLEL = "parallel"
    MERGE = "merge"
    LOOP = "loop"
    DELAY = "delay"
    WEBHOOK = "webhook"
    API_CALL = "api_call"
    DATA_TRANSFORM = "data_transform"
    CONDITION = "condition"
    SCRIPT = "script"
    HUMAN_TASK = "human_task"

class ExecutionMode(Enum):
    """Workflow execution modes"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    LOOP = "loop"

class TriggerType(Enum):
    """Workflow trigger types"""
    MANUAL = "manual"
    SCHEDULED = "scheduled"
    EVENT = "event"
    WEBHOOK = "webhook"
    API = "api"
    FILE_WATCH = "file_watch"
    DATABASE = "database"

@dataclass
class WorkflowVariable:
    """Workflow variable definition"""
    name: str
    value: Any
    type: str = "string"
    description: str = ""
    required: bool = False
    default_value: Any = None
    
    def validate(self) -> bool:
        """Validate variable value"""
        if self.required and self.value is None:
            return False
        
        # Type validation
        if self.type == "string" and not isinstance(self.value, str):
            return False
        elif self.type == "number" and not isinstance(self.value, (int, float)):
            return False
        elif self.type == "boolean" and not isinstance(self.value, bool):
            return False
        elif self.type == "list" and not isinstance(self.value, list):
            return False
        elif self.type == "dict" and not isinstance(self.value, dict):
            return False
        
        return True

@dataclass
class WorkflowConnection:
    """Connection between workflow nodes"""
    connection_id: str
    source_node_id: str
    target_node_id: str
    condition: Optional[str] = None
    label: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class WorkflowNode:
    """Workflow node definition"""
    node_id: str
    node_type: NodeType
    name: str
    description: str = ""
    config: Dict[str, Any] = field(default_factory=dict)
    position: Dict[str, float] = field(default_factory=dict)
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def validate(self) -> bool:
        """Validate node configuration"""
        # Basic validation
        if not self.node_id or not self.name:
            return False
        
        # Type-specific validation
        if self.node_type == NodeType.START and self.inputs:
            return False
        elif self.node_type == NodeType.END and self.outputs:
            return False
        
        return True

@dataclass
class WorkflowExecution:
    """Workflow execution instance"""
    execution_id: str
    workflow_id: str
    status: WorkflowStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    variables: Dict[str, WorkflowVariable] = field(default_factory=dict)
    current_nodes: Set[str] = field(default_factory=set)
    completed_nodes: Set[str] = field(default_factory=set)
    failed_nodes: Set[str] = field(default_factory=set)
    execution_log: List[Dict[str, Any]] = field(default_factory=list)
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_log_entry(self, level: str, message: str, node_id: str = None, data: Dict[str, Any] = None):
        """Add execution log entry"""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "node_id": node_id,
            "data": data or {}
        }
        self.execution_log.append(entry)

@dataclass
class WorkflowTemplate:
    """Workflow template definition"""
    template_id: str
    name: str
    description: str
    category: str
    version: str
    nodes: List[WorkflowNode]
    connections: List[WorkflowConnection]
    variables: List[WorkflowVariable]
    triggers: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def validate(self) -> bool:
        """Validate workflow template"""
        # Check for start and end nodes
        start_nodes = [n for n in self.nodes if n.node_type == NodeType.START]
        end_nodes = [n for n in self.nodes if n.node_type == NodeType.END]
        
        if len(start_nodes) != 1 or len(end_nodes) < 1:
            return False
        
        # Validate all nodes
        for node in self.nodes:
            if not node.validate():
                return False
        
        # Validate connections
        node_ids = {node.node_id for node in self.nodes}
        for connection in self.connections:
            if (connection.source_node_id not in node_ids or 
                connection.target_node_id not in node_ids):
                return False
        
        return True

class WorkflowNodeExecutor(ABC):
    """Abstract base class for node executors"""
    
    def __init__(self, node: WorkflowNode):
        self.node = node
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the node"""
        pass
    
    def validate_inputs(self, context: Dict[str, Any]) -> bool:
        """Validate node inputs"""
        return True
    
    def prepare_outputs(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare node outputs"""
        return result

class TaskNodeExecutor(WorkflowNodeExecutor):
    """Task node executor"""
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute task node"""
        task_type = self.node.config.get("task_type")
        task_config = self.node.config.get("config", {})
        
        # Simulate task execution
        await asyncio.sleep(task_config.get("duration", 1))
        
        return {
            "success": True,
            "result": f"Task {task_type} completed",
            "data": task_config.get("output_data", {})
        }

class DecisionNodeExecutor(WorkflowNodeExecutor):
    """Decision node executor"""
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute decision node"""
        condition = self.node.config.get("condition")
        
        if not condition:
            return {"success": False, "error": "No condition specified"}
        
        # Evaluate condition
        try:
            # Simple condition evaluation (in production, use safe evaluation)
            variables = context.get("variables", {})
            result = eval(condition, {"__builtins__": {}}, variables)
            
            return {
                "success": True,
                "decision": bool(result),
                "condition": condition
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"Condition evaluation failed: {str(e)}"
            }

class APICallNodeExecutor(WorkflowNodeExecutor):
    """API call node executor"""
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute API call node"""
        import aiohttp
        
        url = self.node.config.get("url")
        method = self.node.config.get("method", "GET")
        headers = self.node.config.get("headers", {})
        data = self.node.config.get("data")
        
        if not url:
            return {"success": False, "error": "No URL specified"}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data
                ) as response:
                    result_data = await response.text()
                    
                    return {
                        "success": response.status < 400,
                        "status_code": response.status,
                        "data": result_data,
                        "headers": dict(response.headers)
                    }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"API call failed: {str(e)}"
            }

class DataTransformNodeExecutor(WorkflowNodeExecutor):
    """Data transformation node executor"""
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute data transformation node"""
        transform_type = self.node.config.get("transform_type")
        source_field = self.node.config.get("source_field")
        target_field = self.node.config.get("target_field")
        
        variables = context.get("variables", {})
        
        if source_field not in variables:
            return {"success": False, "error": f"Source field '{source_field}' not found"}
        
        source_value = variables[source_field]
        
        try:
            if transform_type == "uppercase":
                result = str(source_value).upper()
            elif transform_type == "lowercase":
                result = str(source_value).lower()
            elif transform_type == "json_parse":
                result = json.loads(source_value)
            elif transform_type == "json_stringify":
                result = json.dumps(source_value)
            elif transform_type == "length":
                result = len(source_value)
            else:
                return {"success": False, "error": f"Unknown transform type: {transform_type}"}
            
            return {
                "success": True,
                "result": result,
                "target_field": target_field
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"Transformation failed: {str(e)}"
            }

class DelayNodeExecutor(WorkflowNodeExecutor):
    """Delay node executor"""
    
    async def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute delay node"""
        delay_seconds = self.node.config.get("delay_seconds", 1)
        
        await asyncio.sleep(delay_seconds)
        
        return {
            "success": True,
            "delay_seconds": delay_seconds
        }

class WorkflowExecutor:
    """Workflow execution engine"""
    
    def __init__(self):
        self.node_executors = {
            NodeType.TASK: TaskNodeExecutor,
            NodeType.DECISION: DecisionNodeExecutor,
            NodeType.API_CALL: APICallNodeExecutor,
            NodeType.DATA_TRANSFORM: DataTransformNodeExecutor,
            NodeType.DELAY: DelayNodeExecutor
        }
        self.logger = logging.getLogger(f"{__name__}.WorkflowExecutor")
    
    def register_executor(self, node_type: NodeType, executor_class: Type[WorkflowNodeExecutor]):
        """Register custom node executor"""
        self.node_executors[node_type] = executor_class
    
    async def execute_workflow(self, template: WorkflowTemplate, 
                              variables: Dict[str, Any] = None) -> WorkflowExecution:
        """Execute workflow from template"""
        execution = WorkflowExecution(
            execution_id=str(uuid.uuid4()),
            workflow_id=template.template_id,
            status=WorkflowStatus.RUNNING,
            started_at=datetime.utcnow()
        )
        
        # Initialize variables
        if variables:
            for name, value in variables.items():
                execution.variables[name] = WorkflowVariable(name=name, value=value)
        
        # Add template variables
        for var in template.variables:
            if var.name not in execution.variables:
                execution.variables[var.name] = var
        
        execution.add_log_entry("INFO", "Workflow execution started")
        
        try:
            # Find start node
            start_nodes = [n for n in template.nodes if n.node_type == NodeType.START]
            if not start_nodes:
                raise Exception("No start node found")
            
            # Execute workflow
            await self._execute_from_node(template, execution, start_nodes[0])
            
            # Check final status
            if execution.status == WorkflowStatus.RUNNING:
                execution.status = WorkflowStatus.COMPLETED
                execution.completed_at = datetime.utcnow()
                execution.add_log_entry("INFO", "Workflow execution completed successfully")
        
        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.error_message = str(e)
            execution.completed_at = datetime.utcnow()
            execution.add_log_entry("ERROR", f"Workflow execution failed: {str(e)}")
            self.logger.error(f"Workflow execution failed: {str(e)}")
        
        return execution
    
    async def _execute_from_node(self, template: WorkflowTemplate, 
                                execution: WorkflowExecution, node: WorkflowNode):
        """Execute workflow from specific node"""
        if node.node_id in execution.completed_nodes:
            return
        
        execution.current_nodes.add(node.node_id)
        execution.add_log_entry("INFO", f"Executing node: {node.name}", node.node_id)
        
        try:
            # Execute node
            result = await self._execute_node(node, execution)
            
            if result.get("success", False):
                execution.completed_nodes.add(node.node_id)
                execution.add_log_entry("INFO", f"Node completed: {node.name}", node.node_id, result)
                
                # Update variables if needed
                if "target_field" in result and "result" in result:
                    field_name = result["target_field"]
                    execution.variables[field_name] = WorkflowVariable(
                        name=field_name,
                        value=result["result"]
                    )
                
                # Find next nodes
                next_nodes = self._get_next_nodes(template, node, result)
                
                # Execute next nodes
                for next_node in next_nodes:
                    await self._execute_from_node(template, execution, next_node)
            
            else:
                execution.failed_nodes.add(node.node_id)
                error_msg = result.get("error", "Unknown error")
                execution.add_log_entry("ERROR", f"Node failed: {node.name} - {error_msg}", node.node_id)
                raise Exception(f"Node {node.name} failed: {error_msg}")
        
        finally:
            execution.current_nodes.discard(node.node_id)
    
    async def _execute_node(self, node: WorkflowNode, execution: WorkflowExecution) -> Dict[str, Any]:
        """Execute individual node"""
        # Handle special node types
        if node.node_type == NodeType.START:
            return {"success": True}
        elif node.node_type == NodeType.END:
            return {"success": True}
        
        # Get executor for node type
        executor_class = self.node_executors.get(node.node_type)
        if not executor_class:
            return {"success": False, "error": f"No executor for node type: {node.node_type.value}"}
        
        # Create executor and execute
        executor = executor_class(node)
        
        # Prepare context
        context = {
            "variables": {name: var.value for name, var in execution.variables.items()},
            "execution_id": execution.execution_id,
            "node_id": node.node_id
        }
        
        # Execute node
        return await executor.execute(context)
    
    def _get_next_nodes(self, template: WorkflowTemplate, current_node: WorkflowNode, 
                       result: Dict[str, Any]) -> List[WorkflowNode]:
        """Get next nodes to execute"""
        next_nodes = []
        
        # Find connections from current node
        connections = [
            conn for conn in template.connections 
            if conn.source_node_id == current_node.node_id
        ]
        
        for connection in connections:
            # Check connection condition
            if connection.condition:
                # For decision nodes, check the decision result
                if current_node.node_type == NodeType.DECISION:
                    decision = result.get("decision", False)
                    if connection.condition == "true" and not decision:
                        continue
                    elif connection.condition == "false" and decision:
                        continue
            
            # Find target node
            target_node = next(
                (node for node in template.nodes if node.node_id == connection.target_node_id),
                None
            )
            
            if target_node:
                next_nodes.append(target_node)
        
        return next_nodes

class WorkflowScheduler:
    """Scheduler for managing workflow execution timing and triggers"""
    
    def __init__(self, workflow_engine):
        self.workflow_engine = workflow_engine
        self.scheduled_jobs = {}
        self.running = False
        self.logger = logging.getLogger(f"{__name__}.WorkflowScheduler")
    
    def schedule_workflow(self, template_id: str, cron_expression: str, variables: Dict[str, Any] = None):
        """Schedule a workflow to run based on cron expression"""
        job_id = f"{template_id}_{len(self.scheduled_jobs)}"
        self.scheduled_jobs[job_id] = {
            'template_id': template_id,
            'cron': cron_expression,
            'variables': variables or {},
            'active': True
        }
        self.logger.info(f"Scheduled workflow {template_id} with job ID {job_id}")
        return job_id
    
    def unschedule_workflow(self, job_id: str):
        """Remove a scheduled workflow"""
        if job_id in self.scheduled_jobs:
            del self.scheduled_jobs[job_id]
            self.logger.info(f"Unscheduled workflow job {job_id}")
            return True
        return False

class WorkflowMonitor:
    """Monitor for tracking workflow execution metrics and health"""
    
    def __init__(self, workflow_engine):
        self.workflow_engine = workflow_engine
        self.metrics = {
            'total_executions': 0,
            'successful_executions': 0,
            'failed_executions': 0,
            'average_execution_time': 0
        }
        self.logger = logging.getLogger(f"{__name__}.WorkflowMonitor")
    
    def record_execution(self, execution: WorkflowExecution):
        """Record execution metrics"""
        self.metrics['total_executions'] += 1
        if execution.status == WorkflowStatus.COMPLETED:
            self.metrics['successful_executions'] += 1
        elif execution.status == WorkflowStatus.FAILED:
            self.metrics['failed_executions'] += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current monitoring metrics"""
        return self.metrics.copy()

class WorkflowEngine:
    """Main workflow engine"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.templates: Dict[str, WorkflowTemplate] = {}
        self.executions: Dict[str, WorkflowExecution] = {}
        self.executor = WorkflowExecutor()
        self.scheduler = WorkflowScheduler(self)
        self.monitor = WorkflowMonitor(self)
        self.logger = logging.getLogger(f"{__name__}.WorkflowEngine")
        self._running = False
        self._background_tasks: Set[asyncio.Task] = set()
    
    async def initialize(self):
        """Initialize workflow engine"""
        self.logger.info("Initializing workflow engine")
        
        # Load default templates
        await self._load_default_templates()
        
        self.logger.info("Workflow engine initialized")
    
    async def start(self):
        """Start workflow engine"""
        self._running = True
        
        # Start background tasks
        self._background_tasks.add(
            asyncio.create_task(self._cleanup_executions())
        )
        
        self.logger.info("Workflow engine started")
    
    async def stop(self):
        """Stop workflow engine"""
        self._running = False
        
        # Cancel background tasks
        for task in self._background_tasks:
            task.cancel()
        
        if self._background_tasks:
            await asyncio.gather(*self._background_tasks, return_exceptions=True)
        
        self.logger.info("Workflow engine stopped")
    
    def create_template(self, name: str, description: str, category: str = "general") -> WorkflowTemplate:
        """Create new workflow template"""
        template = WorkflowTemplate(
            template_id=str(uuid.uuid4()),
            name=name,
            description=description,
            category=category,
            version="1.0",
            nodes=[],
            connections=[],
            variables=[]
        )
        
        self.templates[template.template_id] = template
        self.logger.info(f"Created workflow template: {name}")
        
        return template
    
    def add_node_to_template(self, template_id: str, node: WorkflowNode) -> bool:
        """Add node to workflow template"""
        if template_id not in self.templates:
            return False
        
        template = self.templates[template_id]
        template.nodes.append(node)
        
        return True
    
    def add_connection_to_template(self, template_id: str, connection: WorkflowConnection) -> bool:
        """Add connection to workflow template"""
        if template_id not in self.templates:
            return False
        
        template = self.templates[template_id]
        template.connections.append(connection)
        
        return True
    
    async def execute_template(self, template_id: str, variables: Dict[str, Any] = None) -> str:
        """Execute workflow template"""
        if template_id not in self.templates:
            raise Exception(f"Template not found: {template_id}")
        
        template = self.templates[template_id]
        
        if not template.validate():
            raise Exception("Invalid workflow template")
        
        # Execute workflow
        execution = await self.executor.execute_workflow(template, variables)
        
        # Store execution
        self.executions[execution.execution_id] = execution
        
        self.logger.info(f"Executed workflow: {template.name} (execution: {execution.execution_id})")
        
        return execution.execution_id
    
    def get_execution(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get workflow execution"""
        return self.executions.get(execution_id)
    
    def get_template(self, template_id: str) -> Optional[WorkflowTemplate]:
        """Get workflow template"""
        return self.templates.get(template_id)
    
    def list_templates(self, category: str = None) -> List[WorkflowTemplate]:
        """List workflow templates"""
        templates = list(self.templates.values())
        
        if category:
            templates = [t for t in templates if t.category == category]
        
        return templates
    
    def list_executions(self, status: WorkflowStatus = None) -> List[WorkflowExecution]:
        """List workflow executions"""
        executions = list(self.executions.values())
        
        if status:
            executions = [e for e in executions if e.status == status]
        
        return executions
    
    async def _load_default_templates(self):
        """Load default workflow templates"""
        # Create a simple example template
        template = self.create_template(
            "Simple API Workflow",
            "A simple workflow that makes an API call and transforms the data",
            "examples"
        )
        
        # Add start node
        start_node = WorkflowNode(
            node_id="start",
            node_type=NodeType.START,
            name="Start",
            position={"x": 100, "y": 100}
        )
        self.add_node_to_template(template.template_id, start_node)
        
        # Add API call node
        api_node = WorkflowNode(
            node_id="api_call",
            node_type=NodeType.API_CALL,
            name="Fetch Data",
            config={
                "url": "https://jsonplaceholder.typicode.com/posts/1",
                "method": "GET"
            },
            position={"x": 300, "y": 100}
        )
        self.add_node_to_template(template.template_id, api_node)
        
        # Add transform node
        transform_node = WorkflowNode(
            node_id="transform",
            node_type=NodeType.DATA_TRANSFORM,
            name="Transform Data",
            config={
                "transform_type": "json_parse",
                "source_field": "api_data",
                "target_field": "parsed_data"
            },
            position={"x": 500, "y": 100}
        )
        self.add_node_to_template(template.template_id, transform_node)
        
        # Add end node
        end_node = WorkflowNode(
            node_id="end",
            node_type=NodeType.END,
            name="End",
            position={"x": 700, "y": 100}
        )
        self.add_node_to_template(template.template_id, end_node)
        
        # Add connections
        connections = [
            WorkflowConnection("conn1", "start", "api_call"),
            WorkflowConnection("conn2", "api_call", "transform"),
            WorkflowConnection("conn3", "transform", "end")
        ]
        
        for connection in connections:
            self.add_connection_to_template(template.template_id, connection)
    
    async def _cleanup_executions(self):
        """Cleanup old executions"""
        while self._running:
            try:
                # Remove executions older than 24 hours
                cutoff_time = datetime.utcnow() - timedelta(hours=24)
                
                to_remove = []
                for execution_id, execution in self.executions.items():
                    if (execution.completed_at and 
                        execution.completed_at < cutoff_time and
                        execution.status in [WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED]):
                        to_remove.append(execution_id)
                
                for execution_id in to_remove:
                    del self.executions[execution_id]
                    self.logger.debug(f"Cleaned up execution: {execution_id}")
                
                await asyncio.sleep(3600)  # Check every hour
                
            except Exception as e:
                self.logger.error(f"Cleanup error: {str(e)}")
                await asyncio.sleep(300)  # Wait 5 minutes on error
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get workflow engine statistics"""
        total_executions = len(self.executions)
        completed_executions = len([e for e in self.executions.values() if e.status == WorkflowStatus.COMPLETED])
        failed_executions = len([e for e in self.executions.values() if e.status == WorkflowStatus.FAILED])
        running_executions = len([e for e in self.executions.values() if e.status == WorkflowStatus.RUNNING])
        
        return {
            "templates": len(self.templates),
            "total_executions": total_executions,
            "completed_executions": completed_executions,
            "failed_executions": failed_executions,
            "running_executions": running_executions,
            "success_rate": completed_executions / total_executions if total_executions > 0 else 0
        }

# Export main classes
__all__ = [
    "WorkflowStatus",
    "NodeType",
    "ExecutionMode",
    "TriggerType",
    "WorkflowVariable",
    "WorkflowConnection",
    "WorkflowNode",
    "WorkflowExecution",
    "WorkflowTemplate",
    "WorkflowNodeExecutor",
    "TaskNodeExecutor",
    "DecisionNodeExecutor",
    "APICallNodeExecutor",
    "DataTransformNodeExecutor",
    "DelayNodeExecutor",
    "WorkflowExecutor",
    "WorkflowScheduler",
    "WorkflowMonitor",
    "WorkflowEngine"
]

logger.info("Workflow Engine module loaded")

# Example usage and testing
if __name__ == "__main__":
    async def test_workflow_engine():
        """Test workflow engine functionality"""
        print("Testing Workflow Engine...")
        
        # Create workflow engine
        engine = WorkflowEngine()
        await engine.initialize()
        await engine.start()
        
        try:
            # List available templates
            templates = engine.list_templates()
            print(f"Available templates: {len(templates)}")
            
            if templates:
                # Execute first template
                template = templates[0]
                print(f"Executing template: {template.name}")
                
                execution_id = await engine.execute_template(template.template_id)
                
                # Wait a bit for execution
                await asyncio.sleep(2)
                
                # Get execution result
                execution = engine.get_execution(execution_id)
                if execution:
                    print(f"Execution status: {execution.status.value}")
                    print(f"Completed nodes: {len(execution.completed_nodes)}")
                    print(f"Failed nodes: {len(execution.failed_nodes)}")
                    
                    if execution.execution_log:
                        print("Execution log:")
                        for entry in execution.execution_log[-5:]:  # Last 5 entries
                            print(f"  {entry['timestamp']}: {entry['level']} - {entry['message']}")
            
            # Get statistics
            stats = engine.get_statistics()
            print(f"\nEngine statistics: {stats}")
            
        finally:
            await engine.stop()
        
        print("Workflow Engine test completed!")
    
    # Run test
    asyncio.run(test_workflow_engine())