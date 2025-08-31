import asyncio
import uuid
import json
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import logging
from pathlib import Path

class WorkflowType(str, Enum):
    """Workflow type enumeration"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    LOOP = "loop"
    HYBRID = "hybrid"

class NodeType(str, Enum):
    """Workflow node type enumeration"""
    START = "start"
    END = "end"
    TASK = "task"
    DECISION = "decision"
    LOOP = "loop"
    PARALLEL_SPLIT = "parallel_split"
    PARALLEL_JOIN = "parallel_join"
    SUBPROCESS = "subprocess"
    API_CALL = "api_call"
    DATA_TRANSFORM = "data_transform"
    AI_AGENT = "ai_agent"

@dataclass
class WorkflowNode:
    """Individual workflow node definition"""
    id: str
    type: NodeType
    name: str
    description: Optional[str] = None
    properties: Dict[str, Any] = field(default_factory=dict)
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    position: Dict[str, float] = field(default_factory=dict)
    conditions: Optional[Dict[str, Any]] = None
    error_handling: Optional[Dict[str, Any]] = None
    timeout: Optional[int] = None
    retry_config: Optional[Dict[str, Any]] = None

@dataclass
class WorkflowConnection:
    """Connection between workflow nodes"""
    id: str
    source_node: str
    target_node: str
    source_port: Optional[str] = None
    target_port: Optional[str] = None
    condition: Optional[str] = None
    label: Optional[str] = None
    properties: Dict[str, Any] = field(default_factory=dict)

@dataclass
class WorkflowDefinition:
    """Complete workflow definition"""
    id: str
    name: str
    description: Optional[str] = None
    version: str = "1.0.0"
    type: WorkflowType = WorkflowType.SEQUENTIAL
    nodes: List[WorkflowNode] = field(default_factory=list)
    connections: List[WorkflowConnection] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    tags: List[str] = field(default_factory=list)

class WorkflowManager:
    """Advanced Workflow Management System
    
    Handles visual workflow creation, validation, execution planning,
    and provides low-code/no-code workflow building capabilities.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Workflow storage
        self.workflows: Dict[str, WorkflowDefinition] = {}
        self.workflow_templates: Dict[str, WorkflowDefinition] = {}
        
        # Execution tracking
        self.active_workflows: Dict[str, Dict[str, Any]] = {}
        
        # Node type handlers
        self.node_handlers: Dict[NodeType, Any] = {}
        self._register_default_handlers()
        
        # Validation rules
        self.validation_rules: List[Any] = []
        self._setup_validation_rules()
        
        self.logger.info("WorkflowManager initialized successfully")
    
    async def create_workflow(
        self,
        name: str,
        description: Optional[str] = None,
        workflow_type: WorkflowType = WorkflowType.SEQUENTIAL,
        created_by: Optional[str] = None
    ) -> WorkflowDefinition:
        """Create a new workflow definition
        
        Args:
            name: Workflow name
            description: Optional workflow description
            workflow_type: Type of workflow
            created_by: User who created the workflow
            
        Returns:
            WorkflowDefinition: New workflow definition
        """
        
        workflow_id = str(uuid.uuid4())
        
        workflow = WorkflowDefinition(
            id=workflow_id,
            name=name,
            description=description,
            type=workflow_type,
            created_by=created_by
        )
        
        # Add default start and end nodes
        start_node = WorkflowNode(
            id=f"{workflow_id}_start",
            type=NodeType.START,
            name="Start",
            description="Workflow start point",
            position={"x": 100, "y": 100}
        )
        
        end_node = WorkflowNode(
            id=f"{workflow_id}_end",
            type=NodeType.END,
            name="End",
            description="Workflow end point",
            position={"x": 500, "y": 100}
        )
        
        workflow.nodes = [start_node, end_node]
        
        self.workflows[workflow_id] = workflow
        
        self.logger.info(f"Created workflow: {name} ({workflow_id})")
        return workflow
    
    async def add_node(
        self,
        workflow_id: str,
        node_type: NodeType,
        name: str,
        properties: Optional[Dict[str, Any]] = None,
        position: Optional[Dict[str, float]] = None
    ) -> WorkflowNode:
        """Add a node to an existing workflow
        
        Args:
            workflow_id: Target workflow ID
            node_type: Type of node to add
            name: Node name
            properties: Node-specific properties
            position: Visual position in workflow builder
            
        Returns:
            WorkflowNode: Created node
        """
        
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        workflow = self.workflows[workflow_id]
        
        node_id = f"{workflow_id}_{len(workflow.nodes)}"
        
        node = WorkflowNode(
            id=node_id,
            type=node_type,
            name=name,
            properties=properties or {},
            position=position or {"x": 300, "y": 200}
        )
        
        # Set default properties based on node type
        await self._set_default_node_properties(node)
        
        workflow.nodes.append(node)
        workflow.updated_at = datetime.utcnow()
        
        self.logger.info(f"Added {node_type} node '{name}' to workflow {workflow_id}")
        return node
    
    async def connect_nodes(
        self,
        workflow_id: str,
        source_node_id: str,
        target_node_id: str,
        condition: Optional[str] = None,
        label: Optional[str] = None
    ) -> WorkflowConnection:
        """Connect two nodes in a workflow
        
        Args:
            workflow_id: Target workflow ID
            source_node_id: Source node ID
            target_node_id: Target node ID
            condition: Optional connection condition
            label: Optional connection label
            
        Returns:
            WorkflowConnection: Created connection
        """
        
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        workflow = self.workflows[workflow_id]
        
        # Validate nodes exist
        source_node = self._find_node(workflow, source_node_id)
        target_node = self._find_node(workflow, target_node_id)
        
        if not source_node or not target_node:
            raise ValueError("Source or target node not found")
        
        connection_id = f"{source_node_id}_to_{target_node_id}"
        
        connection = WorkflowConnection(
            id=connection_id,
            source_node=source_node_id,
            target_node=target_node_id,
            condition=condition,
            label=label
        )
        
        workflow.connections.append(connection)
        workflow.updated_at = datetime.utcnow()
        
        self.logger.info(f"Connected nodes {source_node_id} -> {target_node_id}")
        return connection
    
    async def validate_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Validate workflow definition for execution
        
        Args:
            workflow_id: Workflow ID to validate
            
        Returns:
            Dict containing validation results
        """
        
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        workflow = self.workflows[workflow_id]
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "suggestions": []
        }
        
        # Run validation rules
        for rule in self.validation_rules:
            try:
                rule_result = await rule.validate(workflow)
                
                if rule_result.get("errors"):
                    validation_result["errors"].extend(rule_result["errors"])
                    validation_result["valid"] = False
                
                if rule_result.get("warnings"):
                    validation_result["warnings"].extend(rule_result["warnings"])
                
                if rule_result.get("suggestions"):
                    validation_result["suggestions"].extend(rule_result["suggestions"])
                    
            except Exception as e:
                self.logger.error(f"Validation rule failed: {str(e)}")
                validation_result["errors"].append(f"Validation error: {str(e)}")
                validation_result["valid"] = False
        
        return validation_result
    
    async def parse_workflow(self, workflow_definition: Dict[str, Any]) -> Any:
        """Parse workflow definition into executable format
        
        Args:
            workflow_definition: Raw workflow definition
            
        Returns:
            Parsed workflow object ready for execution
        """
        
        # Convert dictionary to WorkflowDefinition object
        if isinstance(workflow_definition, dict):
            workflow = self._dict_to_workflow(workflow_definition)
        else:
            workflow = workflow_definition
        
        # Validate workflow
        validation_result = await self.validate_workflow(workflow.id)
        if not validation_result["valid"]:
            raise ValueError(f"Invalid workflow: {validation_result['errors']}")
        
        # Create execution plan
        execution_plan = await self._create_execution_plan(workflow)
        
        return execution_plan
    
    async def _create_execution_plan(self, workflow: WorkflowDefinition) -> Any:
        """Create optimized execution plan from workflow definition"""
        
        # Analyze workflow structure
        graph = self._build_execution_graph(workflow)
        
        # Determine execution order
        execution_order = self._calculate_execution_order(graph)
        
        # Identify parallel execution opportunities
        parallel_groups = self._identify_parallel_groups(graph, execution_order)
        
        # Create execution steps
        execution_steps = []
        
        for step_nodes in execution_order:
            if len(step_nodes) == 1:
                # Single node execution
                node = step_nodes[0]
                step = await self._create_execution_step(node, workflow)
                execution_steps.append(step)
            else:
                # Parallel execution
                parallel_step = await self._create_parallel_execution_step(
                    step_nodes, workflow
                )
                execution_steps.append(parallel_step)
        
        # Create execution plan object
        execution_plan = ExecutionPlan(
            workflow_id=workflow.id,
            steps=execution_steps,
            required_capabilities=self._extract_required_capabilities(workflow),
            estimated_duration=self._estimate_execution_duration(execution_steps),
            resource_requirements=self._calculate_resource_requirements(workflow)
        )
        
        return execution_plan
    
    def _build_execution_graph(self, workflow: WorkflowDefinition) -> Dict[str, Any]:
        """Build directed graph representation of workflow"""
        
        graph = {
            "nodes": {node.id: node for node in workflow.nodes},
            "edges": {},
            "incoming": {node.id: [] for node in workflow.nodes},
            "outgoing": {node.id: [] for node in workflow.nodes}
        }
        
        for connection in workflow.connections:
            source = connection.source_node
            target = connection.target_node
            
            graph["edges"][connection.id] = connection
            graph["outgoing"][source].append(target)
            graph["incoming"][target].append(source)
        
        return graph
    
    def _calculate_execution_order(self, graph: Dict[str, Any]) -> List[List[str]]:
        """Calculate topological execution order with parallel opportunities"""
        
        # Topological sort with level detection
        in_degree = {node_id: len(predecessors) 
                    for node_id, predecessors in graph["incoming"].items()}
        
        execution_levels = []
        
        while any(degree == 0 for degree in in_degree.values()):
            # Find all nodes with no incoming edges (can execute in parallel)
            current_level = [node_id for node_id, degree in in_degree.items() 
                           if degree == 0]
            
            if not current_level:
                break
            
            execution_levels.append(current_level)
            
            # Remove processed nodes and update in-degrees
            for node_id in current_level:
                del in_degree[node_id]
                
                for successor in graph["outgoing"][node_id]:
                    if successor in in_degree:
                        in_degree[successor] -= 1
        
        return execution_levels
    
    def _identify_parallel_groups(self, graph: Dict[str, Any], execution_order: List[List[str]]) -> List[List[str]]:
        """Identify nodes that can be executed in parallel"""
        
        parallel_groups = []
        
        for level in execution_order:
            if len(level) > 1:
                # Check if nodes in this level can truly run in parallel
                independent_groups = self._find_independent_groups(level, graph)
                parallel_groups.extend(independent_groups)
            else:
                parallel_groups.append(level)
        
        return parallel_groups
    
    def _find_independent_groups(self, nodes: List[str], graph: Dict[str, Any]) -> List[List[str]]:
        """Find groups of nodes that have no dependencies between them"""
        
        # For now, assume all nodes in the same level can run in parallel
        # This can be enhanced with more sophisticated dependency analysis
        return [nodes]
    
    async def _create_execution_step(self, node: WorkflowNode, workflow: WorkflowDefinition) -> Any:
        """Create execution step for a single node"""
        
        step_config = {
            "id": node.id,
            "type": node.type,
            "name": node.name,
            "properties": node.properties,
            "execution_type": "single",
            "timeout": node.timeout or 300,
            "retry_config": node.retry_config or {"max_retries": 3, "delay": 1.0}
        }
        
        # Add node-specific configuration
        if node.type == NodeType.AI_AGENT:
            step_config["agent_requirements"] = node.properties.get("agent_requirements", {})
        elif node.type == NodeType.API_CALL:
            step_config["api_config"] = node.properties.get("api_config", {})
        elif node.type == NodeType.DATA_TRANSFORM:
            step_config["transform_config"] = node.properties.get("transform_config", {})
        
        return ExecutionStep(**step_config)
    
    async def _create_parallel_execution_step(self, nodes: List[WorkflowNode], workflow: WorkflowDefinition) -> Any:
        """Create parallel execution step for multiple nodes"""
        
        tasks = []
        for node in nodes:
            task_config = {
                "id": node.id,
                "type": node.type,
                "properties": node.properties,
                "requirements": self._extract_node_requirements(node)
            }
            tasks.append(ExecutionTask(**task_config))
        
        step_config = {
            "id": f"parallel_{len(nodes)}_tasks",
            "type": "parallel",
            "name": f"Parallel execution of {len(nodes)} tasks",
            "execution_type": "parallel",
            "tasks": tasks,
            "timeout": max(node.timeout or 300 for node in nodes)
        }
        
        return ExecutionStep(**step_config)
    
    def _extract_required_capabilities(self, workflow: WorkflowDefinition) -> List[str]:
        """Extract required agent capabilities from workflow"""
        
        capabilities = set()
        
        for node in workflow.nodes:
            if node.type == NodeType.AI_AGENT:
                node_capabilities = node.properties.get("required_capabilities", [])
                capabilities.update(node_capabilities)
            elif node.type == NodeType.API_CALL:
                capabilities.add("api_integration")
            elif node.type == NodeType.DATA_TRANSFORM:
                capabilities.add("data_processing")
        
        return list(capabilities)
    
    def _estimate_execution_duration(self, steps: List[Any]) -> float:
        """Estimate total execution duration in seconds"""
        
        total_duration = 0.0
        
        for step in steps:
            if step.execution_type == "parallel":
                # Parallel steps take time of longest task
                max_task_duration = max(
                    task.estimated_duration or 30.0 for task in step.tasks
                )
                total_duration += max_task_duration
            else:
                # Sequential steps add to total time
                total_duration += step.estimated_duration or 30.0
        
        return total_duration
    
    def _calculate_resource_requirements(self, workflow: WorkflowDefinition) -> Dict[str, Any]:
        """Calculate resource requirements for workflow execution"""
        
        requirements = {
            "cpu_cores": 1,
            "memory_mb": 512,
            "storage_mb": 100,
            "network_bandwidth": "1Mbps",
            "gpu_required": False
        }
        
        # Analyze nodes for resource requirements
        for node in workflow.nodes:
            node_requirements = node.properties.get("resource_requirements", {})
            
            # Aggregate requirements
            requirements["cpu_cores"] = max(
                requirements["cpu_cores"],
                node_requirements.get("cpu_cores", 1)
            )
            
            requirements["memory_mb"] += node_requirements.get("memory_mb", 0)
            requirements["storage_mb"] += node_requirements.get("storage_mb", 0)
            
            if node_requirements.get("gpu_required", False):
                requirements["gpu_required"] = True
        
        return requirements
    
    def _extract_node_requirements(self, node: WorkflowNode) -> Dict[str, Any]:
        """Extract execution requirements for a specific node"""
        
        base_requirements = {
            "node_type": node.type,
            "timeout": node.timeout or 300
        }
        
        # Add type-specific requirements
        if node.type == NodeType.AI_AGENT:
            base_requirements.update({
                "capabilities": node.properties.get("required_capabilities", []),
                "model_requirements": node.properties.get("model_requirements", {})
            })
        
        return base_requirements
    
    async def _set_default_node_properties(self, node: WorkflowNode):
        """Set default properties based on node type"""
        
        if node.type == NodeType.AI_AGENT:
            node.properties.setdefault("required_capabilities", ["general"])
            node.properties.setdefault("model_requirements", {"min_context": 4000})
        elif node.type == NodeType.API_CALL:
            node.properties.setdefault("method", "GET")
            node.properties.setdefault("timeout", 30)
        elif node.type == NodeType.DATA_TRANSFORM:
            node.properties.setdefault("transform_type", "json")
        elif node.type == NodeType.DECISION:
            node.properties.setdefault("decision_logic", "simple")
    
    def _find_node(self, workflow: WorkflowDefinition, node_id: str) -> Optional[WorkflowNode]:
        """Find node by ID in workflow"""
        
        for node in workflow.nodes:
            if node.id == node_id:
                return node
        return None
    
    def _dict_to_workflow(self, workflow_dict: Dict[str, Any]) -> WorkflowDefinition:
        """Convert dictionary to WorkflowDefinition object"""
        
        # Convert nodes
        nodes = []
        for node_dict in workflow_dict.get("nodes", []):
            node = WorkflowNode(
                id=node_dict["id"],
                type=NodeType(node_dict["type"]),
                name=node_dict["name"],
                description=node_dict.get("description"),
                properties=node_dict.get("properties", {}),
                position=node_dict.get("position", {})
            )
            nodes.append(node)
        
        # Convert connections
        connections = []
        for conn_dict in workflow_dict.get("connections", []):
            connection = WorkflowConnection(
                id=conn_dict["id"],
                source_node=conn_dict["source_node"],
                target_node=conn_dict["target_node"],
                condition=conn_dict.get("condition"),
                label=conn_dict.get("label")
            )
            connections.append(connection)
        
        # Create workflow definition
        workflow = WorkflowDefinition(
            id=workflow_dict["id"],
            name=workflow_dict["name"],
            description=workflow_dict.get("description"),
            version=workflow_dict.get("version", "1.0.0"),
            type=WorkflowType(workflow_dict.get("type", "sequential")),
            nodes=nodes,
            connections=connections,
            variables=workflow_dict.get("variables", {}),
            metadata=workflow_dict.get("metadata", {})
        )
        
        return workflow
    
    def _register_default_handlers(self):
        """Register default node type handlers"""
        
        # This would be implemented with actual handler classes
        self.node_handlers = {
            NodeType.START: None,  # StartNodeHandler(),
            NodeType.END: None,    # EndNodeHandler(),
            NodeType.TASK: None,   # TaskNodeHandler(),
            # ... other handlers
        }
    
    def _setup_validation_rules(self):
        """Setup workflow validation rules"""
        
        # This would be implemented with actual validation rule classes
        self.validation_rules = [
            # ConnectivityValidationRule(),
            # NodeConfigurationValidationRule(),
            # CircularDependencyValidationRule(),
            # ... other rules
        ]
    
    async def export_workflow(self, workflow_id: str, format: str = "json") -> str:
        """Export workflow definition to specified format"""
        
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        workflow = self.workflows[workflow_id]
        
        if format == "json":
            return json.dumps(workflow.__dict__, default=str, indent=2)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    async def import_workflow(self, workflow_data: str, format: str = "json") -> WorkflowDefinition:
        """Import workflow definition from specified format"""
        
        if format == "json":
            workflow_dict = json.loads(workflow_data)
            workflow = self._dict_to_workflow(workflow_dict)
            self.workflows[workflow.id] = workflow
            return workflow
        else:
            raise ValueError(f"Unsupported import format: {format}")
    
    async def clone_workflow(self, workflow_id: str, new_name: str) -> WorkflowDefinition:
        """Clone an existing workflow with a new name"""
        
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        original = self.workflows[workflow_id]
        
        # Export and re-import to create deep copy
        workflow_json = await self.export_workflow(workflow_id)
        cloned = await self.import_workflow(workflow_json)
        
        # Update with new details
        cloned.id = str(uuid.uuid4())
        cloned.name = new_name
        cloned.created_at = datetime.utcnow()
        cloned.updated_at = datetime.utcnow()
        
        self.workflows[cloned.id] = cloned
        return cloned
    
    def get_workflow_list(self) -> List[Dict[str, Any]]:
        """Get list of all workflows with basic information"""
        
        workflow_list = []
        
        for workflow in self.workflows.values():
            workflow_info = {
                "id": workflow.id,
                "name": workflow.name,
                "description": workflow.description,
                "type": workflow.type,
                "version": workflow.version,
                "created_at": workflow.created_at,
                "updated_at": workflow.updated_at,
                "created_by": workflow.created_by,
                "node_count": len(workflow.nodes),
                "connection_count": len(workflow.connections)
            }
            workflow_list.append(workflow_info)
        
        return workflow_list
    
    async def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow definition"""
        
        if workflow_id in self.workflows:
            del self.workflows[workflow_id]
            self.logger.info(f"Deleted workflow {workflow_id}")
            return True
        
        return False
    
    async def shutdown(self):
        """Shutdown workflow manager"""
        
        self.logger.info("Shutting down WorkflowManager...")
        
        # Cancel any active workflow operations
        for workflow_id in list(self.active_workflows.keys()):
            # Cancel workflow operations
            pass
        
        self.logger.info("WorkflowManager shutdown complete")

# Supporting classes for execution planning
@dataclass
class ExecutionTask:
    """Individual task within an execution step"""
    id: str
    type: str
    properties: Dict[str, Any]
    requirements: Dict[str, Any]
    estimated_duration: Optional[float] = None

@dataclass
class ExecutionStep:
    """Individual step in workflow execution plan"""
    id: str
    type: str
    name: str
    execution_type: str = "single"  # single, parallel, conditional
    properties: Dict[str, Any] = field(default_factory=dict)
    tasks: List[ExecutionTask] = field(default_factory=list)
    timeout: int = 300
    retry_config: Dict[str, Any] = field(default_factory=dict)
    failure_strategy: str = "abort"  # abort, retry, continue
    estimated_duration: Optional[float] = None
    requirements: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ExecutionPlan:
    """Complete execution plan for a workflow"""
    workflow_id: str
    steps: List[ExecutionStep]
    required_capabilities: List[str]
    estimated_duration: float
    resource_requirements: Dict[str, Any]
    created_at: datetime = field(default_factory=datetime.utcnow)