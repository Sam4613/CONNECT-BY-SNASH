import asyncio
import uuid
from typing import Dict, List, Optional, Any, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import json
import logging
from concurrent.futures import ThreadPoolExecutor
import threading

class AgentStatus(str, Enum):
    """Agent status enumeration"""
    IDLE = "idle"
    BUSY = "busy"
    PAUSED = "paused"
    ERROR = "error"
    OFFLINE = "offline"
    INITIALIZING = "initializing"

class AgentCapability(str, Enum):
    """Agent capability enumeration"""
    GENERAL = "general"
    CODE_GENERATION = "code_generation"
    DATA_ANALYSIS = "data_analysis"
    API_INTEGRATION = "api_integration"
    NATURAL_LANGUAGE = "natural_language"
    DECISION_MAKING = "decision_making"
    WORKFLOW_COORDINATION = "workflow_coordination"
    SECURITY_ANALYSIS = "security_analysis"
    PERFORMANCE_OPTIMIZATION = "performance_optimization"
    TESTING = "testing"

@dataclass
class AgentConfiguration:
    """Agent configuration settings"""
    id: str
    name: str
    description: Optional[str] = None
    capabilities: List[AgentCapability] = field(default_factory=list)
    model_config: Dict[str, Any] = field(default_factory=dict)
    resource_limits: Dict[str, Any] = field(default_factory=dict)
    security_level: str = "standard"
    priority: int = 1
    max_concurrent_tasks: int = 1
    timeout_seconds: int = 300
    retry_config: Dict[str, Any] = field(default_factory=dict)
    custom_properties: Dict[str, Any] = field(default_factory=dict)

@dataclass
class TaskAssignment:
    """Task assignment to an agent"""
    task_id: str
    agent_id: str
    task_definition: Dict[str, Any]
    context: Dict[str, Any]
    assigned_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str = "assigned"
    result: Optional[Any] = None
    error: Optional[str] = None
    execution_metrics: Dict[str, Any] = field(default_factory=dict)

class AIAgent:
    """Individual AI Agent with specific capabilities
    
    Represents a single AI agent that can execute tasks autonomously
    with specific capabilities and resource constraints.
    """
    
    def __init__(self, config: AgentConfiguration):
        self.config = config
        self.id = config.id
        self.name = config.name
        self.capabilities = config.capabilities
        
        # Agent state
        self.status = AgentStatus.INITIALIZING
        self.current_tasks: Dict[str, TaskAssignment] = {}
        self.completed_tasks: List[TaskAssignment] = []
        self.performance_metrics: Dict[str, Any] = {
            "tasks_completed": 0,
            "tasks_failed": 0,
            "average_execution_time": 0.0,
            "success_rate": 0.0,
            "total_execution_time": 0.0
        }
        
        # Resource management
        self.resource_usage: Dict[str, Any] = {
            "cpu_percent": 0.0,
            "memory_mb": 0.0,
            "active_connections": 0
        }
        
        # Event handlers
        self.event_handlers: Dict[str, List[Callable]] = {
            "task_started": [],
            "task_completed": [],
            "task_failed": [],
            "status_changed": []
        }
        
        self.logger = logging.getLogger(f"Agent.{self.name}")
        self._lock = threading.Lock()
        
        # Initialize agent
        asyncio.create_task(self._initialize())
    
    async def _initialize(self):
        """Initialize agent with model and resources"""
        
        try:
            # Initialize AI model based on configuration
            await self._setup_model()
            
            # Setup resource monitoring
            await self._setup_resource_monitoring()
            
            # Validate capabilities
            await self._validate_capabilities()
            
            self.status = AgentStatus.IDLE
            await self._emit_event("status_changed", {
                "agent_id": self.id,
                "status": self.status
            })
            
            self.logger.info(f"Agent {self.name} initialized successfully")
            
        except Exception as e:
            self.status = AgentStatus.ERROR
            self.logger.error(f"Agent initialization failed: {str(e)}")
            raise
    
    async def execute_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Execute a task with the given definition and context
        
        Args:
            task_definition: Complete task specification
            context: Execution context and variables
            options: Optional execution parameters
            
        Returns:
            Task execution result
        """
        
        task_id = str(uuid.uuid4())
        
        # Check if agent can handle this task
        if not await self._can_execute_task(task_definition):
            raise ValueError(f"Agent {self.name} cannot execute this task type")
        
        # Check resource availability
        if len(self.current_tasks) >= self.config.max_concurrent_tasks:
            raise RuntimeError(f"Agent {self.name} is at maximum capacity")
        
        # Create task assignment
        assignment = TaskAssignment(
            task_id=task_id,
            agent_id=self.id,
            task_definition=task_definition,
            context=context
        )
        
        with self._lock:
            self.current_tasks[task_id] = assignment
            self.status = AgentStatus.BUSY
        
        try:
            await self._emit_event("task_started", {
                "agent_id": self.id,
                "task_id": task_id
            })
            
            assignment.started_at = datetime.utcnow()
            assignment.status = "running"
            
            # Execute the actual task
            result = await self._execute_task_implementation(
                task_definition,
                context,
                options or {}
            )
            
            # Record successful completion
            assignment.completed_at = datetime.utcnow()
            assignment.status = "completed"
            assignment.result = result
            
            # Update metrics
            await self._update_performance_metrics(assignment)
            
            await self._emit_event("task_completed", {
                "agent_id": self.id,
                "task_id": task_id,
                "result": result
            })
            
            return result
            
        except Exception as e:
            assignment.completed_at = datetime.utcnow()
            assignment.status = "failed"
            assignment.error = str(e)
            
            await self._emit_event("task_failed", {
                "agent_id": self.id,
                "task_id": task_id,
                "error": str(e)
            })
            
            self.logger.error(f"Task {task_id} failed: {str(e)}")
            raise
            
        finally:
            # Cleanup and update status
            with self._lock:
                if task_id in self.current_tasks:
                    completed_task = self.current_tasks.pop(task_id)
                    self.completed_tasks.append(completed_task)
                
                if not self.current_tasks:
                    self.status = AgentStatus.IDLE
    
    async def _execute_task_implementation(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Any:
        """Core task execution implementation"""
        
        task_type = task_definition.get("type", "general")
        
        if task_type == "code_generation":
            return await self._execute_code_generation_task(
                task_definition, context, options
            )
        elif task_type == "data_analysis":
            return await self._execute_data_analysis_task(
                task_definition, context, options
            )
        elif task_type == "api_integration":
            return await self._execute_api_integration_task(
                task_definition, context, options
            )
        elif task_type == "decision_making":
            return await self._execute_decision_making_task(
                task_definition, context, options
            )
        elif task_type == "natural_language":
            return await self._execute_natural_language_task(
                task_definition, context, options
            )
        else:
            return await self._execute_general_task(
                task_definition, context, options
            )
    
    async def _execute_code_generation_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute code generation task"""
        
        requirements = task_definition.get("requirements", "")
        language = task_definition.get("language", "python")
        framework = task_definition.get("framework", "")
        
        # Simulate code generation (replace with actual AI model call)
        await asyncio.sleep(2)  # Simulate processing time
        
        generated_code = f"""
# Generated {language} code for: {requirements}
# Framework: {framework}

def generated_function():
    # Implementation based on requirements
    pass
"""
        
        return {
            "code": generated_code,
            "language": language,
            "framework": framework,
            "documentation": f"Generated code for: {requirements}",
            "test_cases": ["test_case_1", "test_case_2"]
        }
    
    async def _execute_data_analysis_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute data analysis task"""
        
        data_source = task_definition.get("data_source", "")
        analysis_type = task_definition.get("analysis_type", "descriptive")
        
        # Simulate data analysis
        await asyncio.sleep(3)
        
        return {
            "analysis_results": {
                "summary_statistics": {"mean": 42.5, "std": 12.3},
                "insights": ["Key insight 1", "Key insight 2"],
                "recommendations": ["Recommendation 1", "Recommendation 2"]
            },
            "visualizations": ["chart1.png", "chart2.png"],
            "data_quality_report": {"completeness": 0.95, "accuracy": 0.98}
        }
    
    async def _execute_api_integration_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute API integration task"""
        
        api_endpoint = task_definition.get("endpoint", "")
        method = task_definition.get("method", "GET")
        parameters = task_definition.get("parameters", {})
        
        # Simulate API call
        await asyncio.sleep(1)
        
        return {
            "status_code": 200,
            "response_data": {"success": True, "data": "API response data"},
            "headers": {"Content-Type": "application/json"},
            "execution_time": 0.5
        }
    
    async def _execute_decision_making_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute decision making task"""
        
        decision_criteria = task_definition.get("criteria", [])
        options_list = task_definition.get("options", [])
        
        # Simulate decision making process
        await asyncio.sleep(2)
        
        return {
            "recommended_option": options_list[0] if options_list else "default",
            "confidence_score": 0.85,
            "reasoning": "Based on analysis of criteria and available options",
            "alternative_options": options_list[1:] if len(options_list) > 1 else []
        }
    
    async def _execute_natural_language_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute natural language processing task"""
        
        text_input = task_definition.get("input_text", "")
        task_type = task_definition.get("nl_task_type", "summarization")
        
        # Simulate NLP processing
        await asyncio.sleep(1.5)
        
        return {
            "processed_text": f"Processed: {text_input[:100]}...",
            "task_type": task_type,
            "confidence": 0.92,
            "metadata": {"word_count": len(text_input.split())}
        }
    
    async def _execute_general_task(
        self,
        task_definition: Dict[str, Any],
        context: Dict[str, Any],
        options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute general task"""
        
        # Simulate general task processing
        await asyncio.sleep(1)
        
        return {
            "status": "completed",
            "result": "General task completed successfully",
            "execution_details": task_definition
        }
    
    async def _can_execute_task(self, task_definition: Dict[str, Any]) -> bool:
        """Check if agent can execute the given task"""
        
        required_capabilities = task_definition.get("required_capabilities", [])
        
        # Check if agent has required capabilities
        for capability in required_capabilities:
            if AgentCapability(capability) not in self.capabilities:
                return False
        
        # Check resource requirements
        resource_requirements = task_definition.get("resource_requirements", {})
        if not await self._check_resource_availability(resource_requirements):
            return False
        
        return True
    
    async def _check_resource_availability(self, requirements: Dict[str, Any]) -> bool:
        """Check if required resources are available"""
        
        # Check CPU requirements
        required_cpu = requirements.get("cpu_percent", 0)
        if self.resource_usage["cpu_percent"] + required_cpu > 90:
            return False
        
        # Check memory requirements
        required_memory = requirements.get("memory_mb", 0)
        available_memory = self.config.resource_limits.get("max_memory_mb", 1024)
        if self.resource_usage["memory_mb"] + required_memory > available_memory:
            return False
        
        return True
    
    async def _setup_model(self):
        """Setup AI model based on configuration"""
        
        model_config = self.config.model_config
        
        # Initialize model based on configuration
        # This would integrate with actual AI models
        self.logger.info(f"Setting up model with config: {model_config}")
    
    async def _setup_resource_monitoring(self):
        """Setup resource monitoring for the agent"""
        
        # Start resource monitoring task
        asyncio.create_task(self._monitor_resources())
    
    async def _monitor_resources(self):
        """Monitor agent resource usage"""
        
        while self.status != AgentStatus.OFFLINE:
            try:
                # Update resource usage metrics
                # This would integrate with actual system monitoring
                await asyncio.sleep(10)  # Monitor every 10 seconds
                
            except Exception as e:
                self.logger.error(f"Resource monitoring error: {str(e)}")
                await asyncio.sleep(30)  # Retry after 30 seconds
    
    async def _validate_capabilities(self):
        """Validate agent capabilities"""
        
        for capability in self.capabilities:
            # Validate each capability
            self.logger.debug(f"Validating capability: {capability}")
    
    async def _update_performance_metrics(self, assignment: TaskAssignment):
        """Update agent performance metrics"""
        
        if assignment.started_at and assignment.completed_at:
            execution_time = (assignment.completed_at - assignment.started_at).total_seconds()
            
            with self._lock:
                if assignment.status == "completed":
                    self.performance_metrics["tasks_completed"] += 1
                else:
                    self.performance_metrics["tasks_failed"] += 1
                
                # Update average execution time
                total_tasks = (self.performance_metrics["tasks_completed"] + 
                             self.performance_metrics["tasks_failed"])
                
                if total_tasks > 0:
                    self.performance_metrics["total_execution_time"] += execution_time
                    self.performance_metrics["average_execution_time"] = (
                        self.performance_metrics["total_execution_time"] / total_tasks
                    )
                    
                    self.performance_metrics["success_rate"] = (
                        self.performance_metrics["tasks_completed"] / total_tasks
                    )
    
    async def _emit_event(self, event_type: str, data: Dict[str, Any]):
        """Emit event to registered handlers"""
        
        if event_type in self.event_handlers:
            for handler in self.event_handlers[event_type]:
                try:
                    await handler(data)
                except Exception as e:
                    self.logger.error(f"Event handler failed: {str(e)}")
    
    def register_event_handler(self, event_type: str, handler: Callable):
        """Register event handler"""
        
        if event_type not in self.event_handlers:
            self.event_handlers[event_type] = []
        
        self.event_handlers[event_type].append(handler)
    
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status and metrics"""
        
        return {
            "id": self.id,
            "name": self.name,
            "status": self.status,
            "capabilities": [cap.value for cap in self.capabilities],
            "current_tasks": len(self.current_tasks),
            "performance_metrics": self.performance_metrics.copy(),
            "resource_usage": self.resource_usage.copy()
        }
    
    def get_results(self) -> Dict[str, Any]:
        """Get agent execution results"""
        
        return {
            "completed_tasks": len(self.completed_tasks),
            "current_tasks": len(self.current_tasks),
            "performance_metrics": self.performance_metrics.copy(),
            "recent_results": [
                {
                    "task_id": task.task_id,
                    "status": task.status,
                    "result": task.result,
                    "execution_time": (
                        (task.completed_at - task.started_at).total_seconds()
                        if task.started_at and task.completed_at else None
                    )
                }
                for task in self.completed_tasks[-10:]  # Last 10 tasks
            ]
        }
    
    async def pause(self):
        """Pause agent execution"""
        
        self.status = AgentStatus.PAUSED
        await self._emit_event("status_changed", {
            "agent_id": self.id,
            "status": self.status
        })
    
    async def resume(self):
        """Resume agent execution"""
        
        if self.current_tasks:
            self.status = AgentStatus.BUSY
        else:
            self.status = AgentStatus.IDLE
        
        await self._emit_event("status_changed", {
            "agent_id": self.id,
            "status": self.status
        })
    
    async def shutdown(self):
        """Shutdown agent gracefully"""
        
        self.status = AgentStatus.OFFLINE
        
        # Cancel current tasks
        for task_id in list(self.current_tasks.keys()):
            assignment = self.current_tasks[task_id]
            assignment.status = "cancelled"
            assignment.completed_at = datetime.utcnow()
        
        await self._emit_event("status_changed", {
            "agent_id": self.id,
            "status": self.status
        })
        
        self.logger.info(f"Agent {self.name} shutdown complete")

class AgentManager:
    """Multi-Agent Coordination and Management System
    
    Manages multiple AI agents, handles task allocation, load balancing,
    and provides coordination for complex multi-agent workflows.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Agent management
        self.agents: Dict[str, AIAgent] = {}
        self.agent_pools: Dict[str, List[str]] = {}  # Capability-based pools
        
        # Task allocation
        self.task_queue: List[Dict[str, Any]] = []
        self.allocation_strategy = config.get("allocation_strategy", "round_robin")
        
        # Performance tracking
        self.allocation_metrics: Dict[str, Any] = {
            "total_allocations": 0,
            "successful_allocations": 0,
            "failed_allocations": 0,
            "average_allocation_time": 0.0
        }
        
        # Load balancing
        self.load_balancer = LoadBalancer(config.get("load_balancing", {}))
        
        self.logger.info("AgentManager initialized successfully")
    
    async def create_agent(
        self,
        name: str,
        capabilities: List[AgentCapability],
        model_config: Optional[Dict[str, Any]] = None,
        resource_limits: Optional[Dict[str, Any]] = None
    ) -> AIAgent:
        """Create a new AI agent with specified capabilities
        
        Args:
            name: Agent name
            capabilities: List of agent capabilities
            model_config: Optional model configuration
            resource_limits: Optional resource limits
            
        Returns:
            AIAgent: Created agent instance
        """
        
        agent_id = str(uuid.uuid4())
        
        config = AgentConfiguration(
            id=agent_id,
            name=name,
            capabilities=capabilities,
            model_config=model_config or {},
            resource_limits=resource_limits or {"max_memory_mb": 1024}
        )
        
        agent = AIAgent(config)
        self.agents[agent_id] = agent
        
        # Add to capability pools
        for capability in capabilities:
            if capability.value not in self.agent_pools:
                self.agent_pools[capability.value] = []
            self.agent_pools[capability.value].append(agent_id)
        
        self.logger.info(f"Created agent: {name} ({agent_id})")
        return agent
    
    async def allocate_agents(
        self,
        required_capabilities: List[str],
        context: Any
    ) -> List[AIAgent]:
        """Allocate agents based on required capabilities
        
        Args:
            required_capabilities: List of required capabilities
            context: Execution context
            
        Returns:
            List[AIAgent]: Allocated agents
        """
        
        allocated_agents = []
        
        for capability in required_capabilities:
            agent = await self.select_best_agent(
                {"required_capabilities": [capability]},
                list(self.agents.values())
            )
            
            if agent and agent not in allocated_agents:
                allocated_agents.append(agent)
        
        # If no specific capabilities required, allocate general agents
        if not required_capabilities:
            general_agents = await self._get_available_agents([AgentCapability.GENERAL])
            if general_agents:
                allocated_agents.append(general_agents[0])
        
        self.allocation_metrics["total_allocations"] += 1
        
        if allocated_agents:
            self.allocation_metrics["successful_allocations"] += 1
        else:
            self.allocation_metrics["failed_allocations"] += 1
        
        return allocated_agents
    
    async def select_best_agent(
        self,
        requirements: Dict[str, Any],
        available_agents: List[AIAgent]
    ) -> Optional[AIAgent]:
        """Select the best agent for a specific task
        
        Args:
            requirements: Task requirements
            available_agents: List of available agents
            
        Returns:
            Optional[AIAgent]: Best matching agent or None
        """
        
        required_capabilities = requirements.get("required_capabilities", [])
        
        # Filter agents by capabilities
        capable_agents = []
        for agent in available_agents:
            if agent.status in [AgentStatus.IDLE, AgentStatus.BUSY]:
                agent_capabilities = [cap.value for cap in agent.capabilities]
                
                if all(cap in agent_capabilities for cap in required_capabilities):
                    capable_agents.append(agent)
        
        if not capable_agents:
            return None
        
        # Select best agent based on strategy
        if self.allocation_strategy == "round_robin":
            return await self._select_round_robin(capable_agents)
        elif self.allocation_strategy == "least_loaded":
            return await self._select_least_loaded(capable_agents)
        elif self.allocation_strategy == "best_performance":
            return await self._select_best_performance(capable_agents)
        else:
            return capable_agents[0]  # Default to first available
    
    async def _select_round_robin(self, agents: List[AIAgent]) -> AIAgent:
        """Select agent using round-robin strategy"""
        
        # Simple round-robin based on agent ID
        return min(agents, key=lambda a: a.id)
    
    async def _select_least_loaded(self, agents: List[AIAgent]) -> AIAgent:
        """Select agent with least current load"""
        
        return min(agents, key=lambda a: len(a.current_tasks))
    
    async def _select_best_performance(self, agents: List[AIAgent]) -> AIAgent:
        """Select agent with best performance metrics"""
        
        return max(agents, key=lambda a: a.performance_metrics["success_rate"])
    
    async def _get_available_agents(self, capabilities: List[AgentCapability]) -> List[AIAgent]:
        """Get available agents with specified capabilities"""
        
        available_agents = []
        
        for capability in capabilities:
            if capability.value in self.agent_pools:
                for agent_id in self.agent_pools[capability.value]:
                    if agent_id in self.agents:
                        agent = self.agents[agent_id]
                        if agent.status in [AgentStatus.IDLE, AgentStatus.BUSY]:
                            available_agents.append(agent)
        
        return list(set(available_agents))  # Remove duplicates
    
    async def release_agents(self, execution_id: str):
        """Release agents after execution completion"""
        
        # In a real implementation, this would track which agents
        # were allocated to which execution and release them
        self.logger.info(f"Released agents for execution {execution_id}")
    
    async def cancel_agents(self, agent_ids: List[str]):
        """Cancel tasks for specified agents"""
        
        for agent_id in agent_ids:
            if agent_id in self.agents:
                agent = self.agents[agent_id]
                # Cancel current tasks
                for task_id in list(agent.current_tasks.keys()):
                    assignment = agent.current_tasks[task_id]
                    assignment.status = "cancelled"
                    assignment.completed_at = datetime.utcnow()
    
    async def pause_agents(self, agent_ids: List[str]):
        """Pause specified agents"""
        
        for agent_id in agent_ids:
            if agent_id in self.agents:
                await self.agents[agent_id].pause()
    
    async def resume_agents(self, agent_ids: List[str]):
        """Resume specified agents"""
        
        for agent_id in agent_ids:
            if agent_id in self.agents:
                await self.agents[agent_id].resume()
    
    def get_utilization_metrics(self) -> Dict[str, Any]:
        """Get agent utilization metrics"""
        
        total_agents = len(self.agents)
        busy_agents = sum(1 for agent in self.agents.values() 
                         if agent.status == AgentStatus.BUSY)
        idle_agents = sum(1 for agent in self.agents.values() 
                         if agent.status == AgentStatus.IDLE)
        
        return {
            "total_agents": total_agents,
            "busy_agents": busy_agents,
            "idle_agents": idle_agents,
            "utilization_rate": busy_agents / total_agents if total_agents > 0 else 0,
            "allocation_metrics": self.allocation_metrics.copy(),
            "capability_distribution": {
                capability: len(agent_ids) 
                for capability, agent_ids in self.agent_pools.items()
            }
        }
    
    def get_agent_status_summary(self) -> Dict[str, Any]:
        """Get summary of all agent statuses"""
        
        status_counts = {}
        for agent in self.agents.values():
            status = agent.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
        
        return {
            "total_agents": len(self.agents),
            "status_distribution": status_counts,
            "agents": [
                {
                    "id": agent.id,
                    "name": agent.name,
                    "status": agent.status.value,
                    "capabilities": [cap.value for cap in agent.capabilities],
                    "current_tasks": len(agent.current_tasks),
                    "success_rate": agent.performance_metrics["success_rate"]
                }
                for agent in self.agents.values()
            ]
        }
    
    async def shutdown(self):
        """Shutdown all agents gracefully"""
        
        self.logger.info("Shutting down AgentManager...")
        
        # Shutdown all agents
        shutdown_tasks = []
        for agent in self.agents.values():
            shutdown_tasks.append(agent.shutdown())
        
        if shutdown_tasks:
            await asyncio.gather(*shutdown_tasks)
        
        self.agents.clear()
        self.agent_pools.clear()
        
        self.logger.info("AgentManager shutdown complete")

class LoadBalancer:
    """Load balancer for agent task distribution"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.strategy = config.get("strategy", "round_robin")
        self.health_check_interval = config.get("health_check_interval", 30)
        
    async def distribute_task(self, task: Dict[str, Any], agents: List[AIAgent]) -> Optional[AIAgent]:
        """Distribute task to best available agent"""
        
        if not agents:
            return None
        
        # Filter healthy agents
        healthy_agents = [agent for agent in agents 
                         if agent.status in [AgentStatus.IDLE, AgentStatus.BUSY]]
        
        if not healthy_agents:
            return None
        
        if self.strategy == "round_robin":
            return healthy_agents[0]  # Simplified round-robin
        elif self.strategy == "least_connections":
            return min(healthy_agents, key=lambda a: len(a.current_tasks))
        elif self.strategy == "weighted_round_robin":
            # Implement weighted distribution based on agent performance
            return max(healthy_agents, key=lambda a: a.performance_metrics["success_rate"])
        else:
            return healthy_agents[0]