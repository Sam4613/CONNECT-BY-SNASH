# Connect by Snash - Agents Module
# Advanced Multi-Agent Orchestration System

"""
Connect by Snash Agents Module

This module provides the multi-agent orchestration infrastructure for the
Connect by Snash AI orchestration framework, including:

- Agent lifecycle management
- Multi-agent coordination and communication
- Task distribution and load balancing
- Agent capability discovery and matching
- Inter-agent messaging and protocols
- Agent performance monitoring
- Dynamic agent scaling
- Agent fault tolerance and recovery
- Agent security and isolation
- Agent plugin system

The agent system is designed to be:
- Highly scalable with distributed architecture
- Fault-tolerant with automatic recovery
- Secure with isolated execution environments
- Flexible with pluggable agent types
- Observable with comprehensive monitoring
"""

import logging
import asyncio
import uuid
import time
from typing import Dict, Any, Optional, List, Set, Callable, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import json
import threading
from concurrent.futures import ThreadPoolExecutor
import weakref

# Version information
__version__ = "1.0.0"
__author__ = "Snash.World Development Team"

logger = logging.getLogger(__name__)

class AgentType(Enum):
    """Agent type enumeration"""
    COORDINATOR = "coordinator"
    WORKER = "worker"
    SPECIALIST = "specialist"
    MONITOR = "monitor"
    GATEWAY = "gateway"
    ANALYZER = "analyzer"
    EXECUTOR = "executor"
    VALIDATOR = "validator"

class AgentStatus(Enum):
    """Agent status enumeration"""
    INITIALIZING = "initializing"
    IDLE = "idle"
    BUSY = "busy"
    PAUSED = "paused"
    ERROR = "error"
    STOPPING = "stopping"
    STOPPED = "stopped"

class TaskPriority(Enum):
    """Task priority enumeration"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4
    EMERGENCY = 5

class MessageType(Enum):
    """Inter-agent message type enumeration"""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    STATUS_UPDATE = "status_update"
    HEARTBEAT = "heartbeat"
    COORDINATION = "coordination"
    BROADCAST = "broadcast"
    ERROR_REPORT = "error_report"
    SHUTDOWN = "shutdown"

class CommunicationProtocol(Enum):
    """Agent communication protocol enumeration"""
    DIRECT = "direct"
    QUEUE = "queue"
    PUBSUB = "pubsub"
    RPC = "rpc"
    WEBSOCKET = "websocket"

@dataclass
class AgentCapability:
    """Agent capability definition"""
    name: str
    description: str
    input_types: List[str] = field(default_factory=list)
    output_types: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    resource_requirements: Dict[str, Any] = field(default_factory=dict)
    
    def matches_requirement(self, requirement: Dict[str, Any]) -> bool:
        """Check if capability matches requirement"""
        req_name = requirement.get("name")
        req_input_types = requirement.get("input_types", [])
        req_output_types = requirement.get("output_types", [])
        
        # Check name match
        if req_name and req_name != self.name:
            return False
        
        # Check input types
        if req_input_types and not all(t in self.input_types for t in req_input_types):
            return False
        
        # Check output types
        if req_output_types and not all(t in self.output_types for t in req_output_types):
            return False
        
        return True

@dataclass
class AgentTask:
    """Agent task definition"""
    task_id: str
    task_type: str
    priority: TaskPriority
    data: Dict[str, Any]
    requirements: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[int] = None
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    assigned_agent: Optional[str] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_expired(self) -> bool:
        """Check if task has expired"""
        if not self.timeout:
            return False
        
        start_time = self.started_at or self.created_at
        return datetime.utcnow() > start_time + timedelta(seconds=self.timeout)
    
    def can_retry(self) -> bool:
        """Check if task can be retried"""
        return self.retry_count < self.max_retries

@dataclass
class AgentMessage:
    """Inter-agent message"""
    message_id: str
    sender_id: str
    recipient_id: Optional[str]
    message_type: MessageType
    data: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    priority: TaskPriority = TaskPriority.NORMAL
    ttl: Optional[int] = None
    correlation_id: Optional[str] = None
    
    def is_expired(self) -> bool:
        """Check if message has expired"""
        if not self.ttl:
            return False
        return datetime.utcnow() > self.timestamp + timedelta(seconds=self.ttl)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary"""
        return {
            "message_id": self.message_id,
            "sender_id": self.sender_id,
            "recipient_id": self.recipient_id,
            "message_type": self.message_type.value,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "priority": self.priority.value,
            "ttl": self.ttl,
            "correlation_id": self.correlation_id
        }

@dataclass
class AgentMetrics:
    """Agent performance metrics"""
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_execution_time: float = 0.0
    average_execution_time: float = 0.0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    last_activity: Optional[datetime] = None
    uptime: float = 0.0
    error_rate: float = 0.0
    throughput: float = 0.0
    
    def update_task_completion(self, execution_time: float, success: bool):
        """Update metrics after task completion"""
        if success:
            self.tasks_completed += 1
        else:
            self.tasks_failed += 1
        
        self.total_execution_time += execution_time
        total_tasks = self.tasks_completed + self.tasks_failed
        
        if total_tasks > 0:
            self.average_execution_time = self.total_execution_time / total_tasks
            self.error_rate = self.tasks_failed / total_tasks
        
        self.last_activity = datetime.utcnow()

class BaseAgent(ABC):
    """Base agent class"""
    
    def __init__(self, agent_id: str, agent_type: AgentType, config: Dict[str, Any] = None):
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.config = config or {}
        self.status = AgentStatus.INITIALIZING
        self.capabilities: List[AgentCapability] = []
        self.metrics = AgentMetrics()
        self.logger = logging.getLogger(f"{__name__}.{agent_id}")
        
        # Communication
        self.message_queue: asyncio.Queue = asyncio.Queue()
        self.communication_handler: Optional[Callable] = None
        
        # Task management
        self.current_task: Optional[AgentTask] = None
        self.task_history: List[AgentTask] = []
        
        # Lifecycle
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.stopped_at: Optional[datetime] = None
        
        # Background tasks
        self._background_tasks: Set[asyncio.Task] = set()
        self._shutdown_event = asyncio.Event()
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize agent"""
        pass
    
    @abstractmethod
    async def execute_task(self, task: AgentTask) -> Any:
        """Execute a task"""
        pass
    
    @abstractmethod
    async def cleanup(self):
        """Cleanup agent resources"""
        pass
    
    def add_capability(self, capability: AgentCapability):
        """Add capability to agent"""
        self.capabilities.append(capability)
        self.logger.info(f"Added capability: {capability.name}")
    
    def has_capability(self, requirement: Dict[str, Any]) -> bool:
        """Check if agent has required capability"""
        return any(cap.matches_requirement(requirement) for cap in self.capabilities)
    
    def get_matching_capabilities(self, requirement: Dict[str, Any]) -> List[AgentCapability]:
        """Get capabilities matching requirement"""
        return [cap for cap in self.capabilities if cap.matches_requirement(requirement)]
    
    async def start(self):
        """Start agent"""
        try:
            self.logger.info(f"Starting agent {self.agent_id}")
            
            # Initialize agent
            if not await self.initialize():
                raise Exception("Agent initialization failed")
            
            self.status = AgentStatus.IDLE
            self.started_at = datetime.utcnow()
            
            # Start background tasks
            self._background_tasks.add(
                asyncio.create_task(self._message_processor())
            )
            self._background_tasks.add(
                asyncio.create_task(self._heartbeat_sender())
            )
            self._background_tasks.add(
                asyncio.create_task(self._metrics_updater())
            )
            
            self.logger.info(f"Agent {self.agent_id} started successfully")
            
        except Exception as e:
            self.status = AgentStatus.ERROR
            self.logger.error(f"Failed to start agent {self.agent_id}: {str(e)}")
            raise
    
    async def stop(self):
        """Stop agent"""
        try:
            self.logger.info(f"Stopping agent {self.agent_id}")
            self.status = AgentStatus.STOPPING
            
            # Signal shutdown
            self._shutdown_event.set()
            
            # Cancel background tasks
            for task in self._background_tasks:
                task.cancel()
            
            # Wait for tasks to complete
            if self._background_tasks:
                await asyncio.gather(*self._background_tasks, return_exceptions=True)
            
            # Cleanup resources
            await self.cleanup()
            
            self.status = AgentStatus.STOPPED
            self.stopped_at = datetime.utcnow()
            
            self.logger.info(f"Agent {self.agent_id} stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping agent {self.agent_id}: {str(e)}")
    
    async def send_message(self, message: AgentMessage):
        """Send message to another agent"""
        if self.communication_handler:
            await self.communication_handler(message)
        else:
            self.logger.warning("No communication handler set")
    
    async def receive_message(self, message: AgentMessage):
        """Receive message from another agent"""
        await self.message_queue.put(message)
    
    async def assign_task(self, task: AgentTask) -> bool:
        """Assign task to agent"""
        if self.status != AgentStatus.IDLE:
            return False
        
        # Check if agent has required capabilities
        if task.requirements and not self.has_capability(task.requirements):
            return False
        
        self.current_task = task
        self.status = AgentStatus.BUSY
        task.assigned_agent = self.agent_id
        task.started_at = datetime.utcnow()
        
        # Execute task in background
        asyncio.create_task(self._execute_task_wrapper(task))
        
        return True
    
    async def _execute_task_wrapper(self, task: AgentTask):
        """Wrapper for task execution with error handling"""
        start_time = time.time()
        
        try:
            self.logger.info(f"Executing task {task.task_id}")
            
            # Execute task
            result = await self.execute_task(task)
            
            # Update task
            task.result = result
            task.completed_at = datetime.utcnow()
            
            # Update metrics
            execution_time = time.time() - start_time
            self.metrics.update_task_completion(execution_time, True)
            
            self.logger.info(f"Task {task.task_id} completed successfully")
            
        except Exception as e:
            # Handle task error
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            
            # Update metrics
            execution_time = time.time() - start_time
            self.metrics.update_task_completion(execution_time, False)
            
            self.logger.error(f"Task {task.task_id} failed: {str(e)}")
        
        finally:
            # Add to history and reset current task
            self.task_history.append(task)
            self.current_task = None
            self.status = AgentStatus.IDLE
            
            # Send task completion message
            completion_message = AgentMessage(
                message_id=str(uuid.uuid4()),
                sender_id=self.agent_id,
                recipient_id=None,  # Broadcast
                message_type=MessageType.TASK_RESPONSE,
                data={
                    "task_id": task.task_id,
                    "result": task.result,
                    "error": task.error,
                    "execution_time": time.time() - start_time
                }
            )
            await self.send_message(completion_message)
    
    async def _message_processor(self):
        """Process incoming messages"""
        while not self._shutdown_event.is_set():
            try:
                # Wait for message with timeout
                message = await asyncio.wait_for(
                    self.message_queue.get(),
                    timeout=1.0
                )
                
                await self._handle_message(message)
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Error processing message: {str(e)}")
    
    async def _handle_message(self, message: AgentMessage):
        """Handle incoming message"""
        self.logger.debug(f"Received message: {message.message_type.value} from {message.sender_id}")
        
        if message.message_type == MessageType.HEARTBEAT:
            # Respond to heartbeat
            response = AgentMessage(
                message_id=str(uuid.uuid4()),
                sender_id=self.agent_id,
                recipient_id=message.sender_id,
                message_type=MessageType.STATUS_UPDATE,
                data={
                    "status": self.status.value,
                    "metrics": self.get_status_info()
                },
                correlation_id=message.message_id
            )
            await self.send_message(response)
        
        elif message.message_type == MessageType.SHUTDOWN:
            # Graceful shutdown
            await self.stop()
    
    async def _heartbeat_sender(self):
        """Send periodic heartbeat messages"""
        while not self._shutdown_event.is_set():
            try:
                heartbeat = AgentMessage(
                    message_id=str(uuid.uuid4()),
                    sender_id=self.agent_id,
                    recipient_id=None,  # Broadcast
                    message_type=MessageType.HEARTBEAT,
                    data={
                        "status": self.status.value,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )
                await self.send_message(heartbeat)
                
                # Wait for next heartbeat
                await asyncio.sleep(30)  # 30 second intervals
                
            except Exception as e:
                self.logger.error(f"Error sending heartbeat: {str(e)}")
                await asyncio.sleep(5)
    
    async def _metrics_updater(self):
        """Update agent metrics periodically"""
        while not self._shutdown_event.is_set():
            try:
                # Update uptime
                if self.started_at:
                    self.metrics.uptime = (datetime.utcnow() - self.started_at).total_seconds()
                
                # Calculate throughput
                if self.metrics.uptime > 0:
                    self.metrics.throughput = self.metrics.tasks_completed / (self.metrics.uptime / 3600)
                
                # Wait for next update
                await asyncio.sleep(60)  # Update every minute
                
            except Exception as e:
                self.logger.error(f"Error updating metrics: {str(e)}")
                await asyncio.sleep(10)
    
    def get_status_info(self) -> Dict[str, Any]:
        """Get agent status information"""
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type.value,
            "status": self.status.value,
            "capabilities": [cap.name for cap in self.capabilities],
            "current_task": self.current_task.task_id if self.current_task else None,
            "metrics": {
                "tasks_completed": self.metrics.tasks_completed,
                "tasks_failed": self.metrics.tasks_failed,
                "average_execution_time": self.metrics.average_execution_time,
                "error_rate": self.metrics.error_rate,
                "uptime": self.metrics.uptime,
                "throughput": self.metrics.throughput
            },
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None
        }

class WorkerAgent(BaseAgent):
    """Generic worker agent for task execution"""
    
    def __init__(self, agent_id: str, config: Dict[str, Any] = None):
        super().__init__(agent_id, AgentType.WORKER, config)
    
    async def initialize(self) -> bool:
        """Initialize worker agent"""
        # Add basic capabilities
        self.add_capability(AgentCapability(
            name="generic_processing",
            description="Generic data processing capability",
            input_types=["dict", "list", "str"],
            output_types=["dict", "list", "str"]
        ))
        
        return True
    
    async def execute_task(self, task: AgentTask) -> Any:
        """Execute generic task"""
        # Simulate task processing
        await asyncio.sleep(0.1)
        
        # Process based on task type
        if task.task_type == "data_processing":
            return self._process_data(task.data)
        elif task.task_type == "computation":
            return self._perform_computation(task.data)
        else:
            return {"status": "completed", "task_type": task.task_type}
    
    def _process_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process data"""
        return {
            "processed": True,
            "input_size": len(str(data)),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _perform_computation(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Perform computation"""
        numbers = data.get("numbers", [])
        operation = data.get("operation", "sum")
        
        if operation == "sum":
            result = sum(numbers)
        elif operation == "product":
            result = 1
            for num in numbers:
                result *= num
        elif operation == "average":
            result = sum(numbers) / len(numbers) if numbers else 0
        else:
            result = 0
        
        return {
            "operation": operation,
            "result": result,
            "input_count": len(numbers)
        }
    
    async def cleanup(self):
        """Cleanup worker agent"""
        pass

class CoordinatorAgent(BaseAgent):
    """Coordinator agent for task distribution and management"""
    
    def __init__(self, agent_id: str, config: Dict[str, Any] = None):
        super().__init__(agent_id, AgentType.COORDINATOR, config)
        self.managed_agents: Dict[str, weakref.ReferenceType] = {}
        self.task_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.pending_tasks: Dict[str, AgentTask] = {}
    
    async def initialize(self) -> bool:
        """Initialize coordinator agent"""
        # Add coordination capabilities
        self.add_capability(AgentCapability(
            name="task_coordination",
            description="Task distribution and coordination",
            input_types=["task"],
            output_types=["assignment"]
        ))
        
        self.add_capability(AgentCapability(
            name="agent_management",
            description="Agent lifecycle management",
            input_types=["agent"],
            output_types=["status"]
        ))
        
        return True
    
    async def execute_task(self, task: AgentTask) -> Any:
        """Execute coordination task"""
        if task.task_type == "distribute_tasks":
            return await self._distribute_tasks(task.data)
        elif task.task_type == "manage_agents":
            return await self._manage_agents(task.data)
        else:
            return {"status": "unknown_task_type"}
    
    async def _distribute_tasks(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Distribute tasks to available agents"""
        tasks = data.get("tasks", [])
        distributed = 0
        
        for task_data in tasks:
            task = AgentTask(
                task_id=str(uuid.uuid4()),
                task_type=task_data.get("type", "generic"),
                priority=TaskPriority(task_data.get("priority", 2)),
                data=task_data.get("data", {}),
                requirements=task_data.get("requirements", {})
            )
            
            # Find suitable agent
            suitable_agent = self._find_suitable_agent(task)
            if suitable_agent:
                agent_ref = self.managed_agents.get(suitable_agent)
                if agent_ref:
                    agent = agent_ref()
                    if agent and await agent.assign_task(task):
                        self.pending_tasks[task.task_id] = task
                        distributed += 1
        
        return {
            "total_tasks": len(tasks),
            "distributed": distributed,
            "pending": len(tasks) - distributed
        }
    
    async def _manage_agents(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Manage agent lifecycle"""
        action = data.get("action")
        agent_id = data.get("agent_id")
        
        if action == "status":
            return self._get_agent_status(agent_id)
        elif action == "stop":
            return await self._stop_agent(agent_id)
        else:
            return {"status": "unknown_action"}
    
    def _find_suitable_agent(self, task: AgentTask) -> Optional[str]:
        """Find suitable agent for task"""
        for agent_id, agent_ref in self.managed_agents.items():
            agent = agent_ref()
            if agent and agent.status == AgentStatus.IDLE:
                if not task.requirements or agent.has_capability(task.requirements):
                    return agent_id
        return None
    
    def _get_agent_status(self, agent_id: Optional[str]) -> Dict[str, Any]:
        """Get agent status"""
        if agent_id:
            agent_ref = self.managed_agents.get(agent_id)
            if agent_ref:
                agent = agent_ref()
                if agent:
                    return agent.get_status_info()
            return {"error": "Agent not found"}
        else:
            # Return status of all agents
            statuses = {}
            for aid, agent_ref in self.managed_agents.items():
                agent = agent_ref()
                if agent:
                    statuses[aid] = agent.get_status_info()
            return statuses
    
    async def _stop_agent(self, agent_id: str) -> Dict[str, Any]:
        """Stop managed agent"""
        agent_ref = self.managed_agents.get(agent_id)
        if agent_ref:
            agent = agent_ref()
            if agent:
                await agent.stop()
                del self.managed_agents[agent_id]
                return {"status": "stopped", "agent_id": agent_id}
        return {"error": "Agent not found"}
    
    def register_agent(self, agent: BaseAgent):
        """Register agent for management"""
        self.managed_agents[agent.agent_id] = weakref.ref(agent)
        self.logger.info(f"Registered agent: {agent.agent_id}")
    
    def unregister_agent(self, agent_id: str):
        """Unregister agent"""
        if agent_id in self.managed_agents:
            del self.managed_agents[agent_id]
            self.logger.info(f"Unregistered agent: {agent_id}")
    
    async def cleanup(self):
        """Cleanup coordinator agent"""
        # Stop all managed agents
        for agent_id in list(self.managed_agents.keys()):
            await self._stop_agent(agent_id)

class AgentRegistry:
    """Central registry for managing all agents in the system"""
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.agent_capabilities: Dict[str, List[AgentCapability]] = {}
        self.agent_metrics: Dict[str, AgentMetrics] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def register_agent(self, agent: BaseAgent) -> bool:
        """Register a new agent"""
        try:
            self.agents[agent.agent_id] = agent
            self.agent_capabilities[agent.agent_id] = agent.capabilities
            self.agent_metrics[agent.agent_id] = agent.metrics
            self.logger.info(f"Agent registered: {agent.agent_id}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to register agent {agent.agent_id}: {e}")
            return False
    
    def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent"""
        try:
            if agent_id in self.agents:
                del self.agents[agent_id]
                del self.agent_capabilities[agent_id]
                del self.agent_metrics[agent_id]
                self.logger.info(f"Agent unregistered: {agent_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to unregister agent {agent_id}: {e}")
            return False
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get agent by ID"""
        return self.agents.get(agent_id)
    
    def find_agents_by_capability(self, requirement: Dict[str, Any]) -> List[BaseAgent]:
        """Find agents that match capability requirements"""
        matching_agents = []
        for agent_id, capabilities in self.agent_capabilities.items():
            for capability in capabilities:
                if capability.matches_requirement(requirement):
                    agent = self.agents.get(agent_id)
                    if agent and agent not in matching_agents:
                        matching_agents.append(agent)
                    break
        return matching_agents
    
    def get_all_agents(self) -> List[BaseAgent]:
        """Get all registered agents"""
        return list(self.agents.values())
    
    def get_agent_count(self) -> int:
        """Get total number of registered agents"""
        return len(self.agents)

class AgentCommunication:
    """Handles communication between agents"""
    
    def __init__(self):
        self.message_queue: asyncio.Queue = asyncio.Queue()
        self.subscribers: Dict[str, List[Callable]] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        self._running = False
        self._processor_task: Optional[asyncio.Task] = None
    
    async def start(self):
        """Start the communication system"""
        self._running = True
        self._processor_task = asyncio.create_task(self._process_messages())
        self.logger.info("Agent communication system started")
    
    async def stop(self):
        """Stop the communication system"""
        self._running = False
        if self._processor_task:
            self._processor_task.cancel()
            try:
                await self._processor_task
            except asyncio.CancelledError:
                pass
        self.logger.info("Agent communication system stopped")
    
    async def send_message(self, message: AgentMessage):
        """Send a message through the communication system"""
        await self.message_queue.put(message)
    
    def subscribe(self, message_type: MessageType, callback: Callable):
        """Subscribe to specific message types"""
        if message_type.value not in self.subscribers:
            self.subscribers[message_type.value] = []
        self.subscribers[message_type.value].append(callback)
    
    def unsubscribe(self, message_type: MessageType, callback: Callable):
        """Unsubscribe from message types"""
        if message_type.value in self.subscribers:
            try:
                self.subscribers[message_type.value].remove(callback)
            except ValueError:
                pass
    
    async def _process_messages(self):
        """Process messages from the queue"""
        while self._running:
            try:
                message = await asyncio.wait_for(self.message_queue.get(), timeout=1.0)
                await self._deliver_message(message)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Error processing message: {e}")
    
    async def _deliver_message(self, message: AgentMessage):
        """Deliver message to subscribers"""
        message_type = message.message_type.value
        if message_type in self.subscribers:
            for callback in self.subscribers[message_type]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(message)
                    else:
                        callback(message)
                except Exception as e:
                    self.logger.error(f"Error in message callback: {e}")

class AgentOrchestrator:
    """Main orchestrator for managing the multi-agent system"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.registry = AgentRegistry()
        self.communication = AgentCommunication()
        self.task_queue: asyncio.Queue = asyncio.Queue()
        self.running_tasks: Dict[str, asyncio.Task] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        self._running = False
        self._orchestrator_task: Optional[asyncio.Task] = None
    
    async def initialize(self) -> bool:
        """Initialize the orchestrator"""
        try:
            await self.communication.start()
            self.logger.info("Agent orchestrator initialized")
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize orchestrator: {e}")
            return False
    
    async def start(self):
        """Start the orchestrator"""
        self._running = True
        self._orchestrator_task = asyncio.create_task(self._orchestrate())
        self.logger.info("Agent orchestrator started")
    
    async def stop(self):
        """Stop the orchestrator"""
        self._running = False
        
        # Cancel all running tasks
        for task_id, task in self.running_tasks.items():
            task.cancel()
        
        # Wait for tasks to complete
        if self.running_tasks:
            await asyncio.gather(*self.running_tasks.values(), return_exceptions=True)
        
        # Stop orchestrator task
        if self._orchestrator_task:
            self._orchestrator_task.cancel()
            try:
                await self._orchestrator_task
            except asyncio.CancelledError:
                pass
        
        await self.communication.stop()
        self.logger.info("Agent orchestrator stopped")
    
    def register_agent(self, agent: BaseAgent) -> bool:
        """Register an agent with the orchestrator"""
        return self.registry.register_agent(agent)
    
    def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent"""
        return self.registry.unregister_agent(agent_id)
    
    async def submit_task(self, task: AgentTask) -> str:
        """Submit a task for execution"""
        await self.task_queue.put(task)
        self.logger.info(f"Task submitted: {task.task_id}")
        return task.task_id
    
    async def _orchestrate(self):
        """Main orchestration loop"""
        while self._running:
            try:
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)
                await self._assign_and_execute_task(task)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Error in orchestration: {e}")
    
    async def _assign_and_execute_task(self, task: AgentTask):
        """Assign and execute a task"""
        # Find suitable agents
        suitable_agents = self.registry.find_agents_by_capability(task.requirements)
        
        if not suitable_agents:
            self.logger.warning(f"No suitable agents found for task: {task.task_id}")
            return
        
        # Select best agent (simple selection for now)
        selected_agent = suitable_agents[0]
        
        # Assign and execute task
        task.assigned_agent = selected_agent.agent_id
        execution_task = asyncio.create_task(selected_agent.assign_task(task))
        self.running_tasks[task.task_id] = execution_task
        
        # Clean up completed task
        def cleanup_task(future):
            if task.task_id in self.running_tasks:
                del self.running_tasks[task.task_id]
        
        execution_task.add_done_callback(cleanup_task)
    
    def get_status(self) -> Dict[str, Any]:
        """Get orchestrator status"""
        return {
            "running": self._running,
            "registered_agents": self.registry.get_agent_count(),
            "running_tasks": len(self.running_tasks),
            "queued_tasks": self.task_queue.qsize()
        }

# Export main classes
__all__ = [
    "AgentType",
    "AgentStatus",
    "TaskPriority",
    "MessageType",
    "CommunicationProtocol",
    "AgentCapability",
    "AgentTask",
    "AgentMessage",
    "AgentMetrics",
    "BaseAgent",
    "WorkerAgent",
    "CoordinatorAgent",
    "AgentRegistry",
    "AgentCommunication",
    "AgentOrchestrator"
]

logger.info(f"Connect by Snash Agents v{__version__} loaded")