# Connect by Snash - Agent Orchestrator
# Advanced Multi-Agent System Orchestration

"""
Agent Orchestrator Module

This module provides comprehensive orchestration capabilities for the multi-agent
system, including:

- Agent registry and discovery
- Inter-agent communication management
- Task distribution and load balancing
- Agent lifecycle coordination
- Performance monitoring and optimization
- Fault tolerance and recovery
- Dynamic scaling and resource management
- Security and access control
"""

import logging
import asyncio
import uuid
import time
from typing import Dict, Any, Optional, List, Set, Callable, Union, Type
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
import weakref
from collections import defaultdict, deque
import threading
from concurrent.futures import ThreadPoolExecutor

from . import (
    BaseAgent, WorkerAgent, CoordinatorAgent,
    AgentType, AgentStatus, TaskPriority, MessageType,
    AgentCapability, AgentTask, AgentMessage, AgentMetrics
)

logger = logging.getLogger(__name__)

class LoadBalancingStrategy(Enum):
    """Load balancing strategy enumeration"""
    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"
    CAPABILITY_BASED = "capability_based"
    PERFORMANCE_BASED = "performance_based"
    RANDOM = "random"

class ScalingPolicy(Enum):
    """Auto-scaling policy enumeration"""
    NONE = "none"
    REACTIVE = "reactive"
    PREDICTIVE = "predictive"
    SCHEDULED = "scheduled"

@dataclass
class AgentRegistration:
    """Agent registration information"""
    agent_id: str
    agent_type: AgentType
    capabilities: List[AgentCapability]
    status: AgentStatus
    last_heartbeat: datetime
    registration_time: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_healthy(self, timeout: int = 60) -> bool:
        """Check if agent is healthy based on heartbeat"""
        return (datetime.utcnow() - self.last_heartbeat).total_seconds() < timeout

@dataclass
class CommunicationChannel:
    """Communication channel between agents"""
    channel_id: str
    sender_id: str
    recipient_id: str
    protocol: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    message_count: int = 0
    last_activity: Optional[datetime] = None
    
    def update_activity(self):
        """Update channel activity"""
        self.message_count += 1
        self.last_activity = datetime.utcnow()

@dataclass
class TaskDistributionMetrics:
    """Task distribution metrics"""
    total_tasks: int = 0
    distributed_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    average_distribution_time: float = 0.0
    average_execution_time: float = 0.0
    queue_length: int = 0
    
    def update_distribution(self, distribution_time: float):
        """Update distribution metrics"""
        self.distributed_tasks += 1
        total_time = self.average_distribution_time * (self.distributed_tasks - 1)
        self.average_distribution_time = (total_time + distribution_time) / self.distributed_tasks
    
    def update_completion(self, execution_time: float, success: bool):
        """Update completion metrics"""
        if success:
            self.completed_tasks += 1
            total_time = self.average_execution_time * (self.completed_tasks - 1)
            self.average_execution_time = (total_time + execution_time) / self.completed_tasks
        else:
            self.failed_tasks += 1

class AgentRegistry:
    """Agent registry for discovery and management"""
    
    def __init__(self):
        self.agents: Dict[str, AgentRegistration] = {}
        self.agent_refs: Dict[str, weakref.ReferenceType] = {}
        self.capabilities_index: Dict[str, Set[str]] = defaultdict(set)
        self.type_index: Dict[AgentType, Set[str]] = defaultdict(set)
        self.status_index: Dict[AgentStatus, Set[str]] = defaultdict(set)
        self.logger = logging.getLogger(f"{__name__}.AgentRegistry")
        self._lock = threading.RLock()
    
    def register_agent(self, agent: BaseAgent) -> bool:
        """Register an agent"""
        with self._lock:
            try:
                registration = AgentRegistration(
                    agent_id=agent.agent_id,
                    agent_type=agent.agent_type,
                    capabilities=agent.capabilities.copy(),
                    status=agent.status,
                    last_heartbeat=datetime.utcnow()
                )
                
                self.agents[agent.agent_id] = registration
                self.agent_refs[agent.agent_id] = weakref.ref(agent)
                
                # Update indices
                self._update_indices_add(agent.agent_id, registration)
                
                self.logger.info(f"Registered agent: {agent.agent_id} ({agent.agent_type.value})")
                return True
                
            except Exception as e:
                self.logger.error(f"Failed to register agent {agent.agent_id}: {str(e)}")
                return False
    
    def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent"""
        with self._lock:
            try:
                if agent_id not in self.agents:
                    return False
                
                registration = self.agents[agent_id]
                
                # Update indices
                self._update_indices_remove(agent_id, registration)
                
                # Remove from registry
                del self.agents[agent_id]
                if agent_id in self.agent_refs:
                    del self.agent_refs[agent_id]
                
                self.logger.info(f"Unregistered agent: {agent_id}")
                return True
                
            except Exception as e:
                self.logger.error(f"Failed to unregister agent {agent_id}: {str(e)}")
                return False
    
    def update_agent_status(self, agent_id: str, status: AgentStatus) -> bool:
        """Update agent status"""
        with self._lock:
            if agent_id not in self.agents:
                return False
            
            registration = self.agents[agent_id]
            old_status = registration.status
            
            # Update status indices
            self.status_index[old_status].discard(agent_id)
            self.status_index[status].add(agent_id)
            
            registration.status = status
            registration.last_heartbeat = datetime.utcnow()
            
            return True
    
    def update_heartbeat(self, agent_id: str) -> bool:
        """Update agent heartbeat"""
        with self._lock:
            if agent_id not in self.agents:
                return False
            
            self.agents[agent_id].last_heartbeat = datetime.utcnow()
            return True
    
    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get agent instance by ID"""
        agent_ref = self.agent_refs.get(agent_id)
        if agent_ref:
            return agent_ref()
        return None
    
    def get_agent_registration(self, agent_id: str) -> Optional[AgentRegistration]:
        """Get agent registration by ID"""
        return self.agents.get(agent_id)
    
    def find_agents_by_type(self, agent_type: AgentType) -> List[str]:
        """Find agents by type"""
        return list(self.type_index[agent_type])
    
    def find_agents_by_status(self, status: AgentStatus) -> List[str]:
        """Find agents by status"""
        return list(self.status_index[status])
    
    def find_agents_by_capability(self, capability_name: str) -> List[str]:
        """Find agents by capability"""
        return list(self.capabilities_index[capability_name])
    
    def find_suitable_agents(self, requirements: Dict[str, Any]) -> List[str]:
        """Find agents suitable for requirements"""
        suitable_agents = []
        
        for agent_id, registration in self.agents.items():
            # Check if agent is available
            if registration.status != AgentStatus.IDLE:
                continue
            
            # Check if agent is healthy
            if not registration.is_healthy():
                continue
            
            # Check capabilities
            agent = self.get_agent(agent_id)
            if agent and agent.has_capability(requirements):
                suitable_agents.append(agent_id)
        
        return suitable_agents
    
    def get_healthy_agents(self) -> List[str]:
        """Get list of healthy agents"""
        healthy_agents = []
        
        for agent_id, registration in self.agents.items():
            if registration.is_healthy():
                healthy_agents.append(agent_id)
        
        return healthy_agents
    
    def cleanup_stale_agents(self, timeout: int = 120):
        """Remove stale agents that haven't sent heartbeat"""
        stale_agents = []
        
        for agent_id, registration in self.agents.items():
            if (datetime.utcnow() - registration.last_heartbeat).total_seconds() > timeout:
                stale_agents.append(agent_id)
        
        for agent_id in stale_agents:
            self.unregister_agent(agent_id)
            self.logger.warning(f"Removed stale agent: {agent_id}")
    
    def _update_indices_add(self, agent_id: str, registration: AgentRegistration):
        """Update indices when adding agent"""
        # Update type index
        self.type_index[registration.agent_type].add(agent_id)
        
        # Update status index
        self.status_index[registration.status].add(agent_id)
        
        # Update capabilities index
        for capability in registration.capabilities:
            self.capabilities_index[capability.name].add(agent_id)
    
    def _update_indices_remove(self, agent_id: str, registration: AgentRegistration):
        """Update indices when removing agent"""
        # Update type index
        self.type_index[registration.agent_type].discard(agent_id)
        
        # Update status index
        self.status_index[registration.status].discard(agent_id)
        
        # Update capabilities index
        for capability in registration.capabilities:
            self.capabilities_index[capability.name].discard(agent_id)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get registry statistics"""
        with self._lock:
            stats = {
                "total_agents": len(self.agents),
                "healthy_agents": len(self.get_healthy_agents()),
                "by_type": {agent_type.value: len(agents) for agent_type, agents in self.type_index.items()},
                "by_status": {status.value: len(agents) for status, agents in self.status_index.items()},
                "capabilities": list(self.capabilities_index.keys())
            }
            
            return stats

class AgentCommunication:
    """Agent communication management"""
    
    def __init__(self, registry: AgentRegistry):
        self.registry = registry
        self.channels: Dict[str, CommunicationChannel] = {}
        self.message_queue: asyncio.Queue = asyncio.Queue()
        self.broadcast_subscribers: Set[str] = set()
        self.logger = logging.getLogger(f"{__name__}.AgentCommunication")
        self._message_handlers: Dict[MessageType, List[Callable]] = defaultdict(list)
        self._running = False
    
    def add_message_handler(self, message_type: MessageType, handler: Callable):
        """Add message handler"""
        self._message_handlers[message_type].append(handler)
    
    def remove_message_handler(self, message_type: MessageType, handler: Callable):
        """Remove message handler"""
        if handler in self._message_handlers[message_type]:
            self._message_handlers[message_type].remove(handler)
    
    async def start(self):
        """Start communication system"""
        self._running = True
        asyncio.create_task(self._message_processor())
        self.logger.info("Agent communication started")
    
    async def stop(self):
        """Stop communication system"""
        self._running = False
        self.logger.info("Agent communication stopped")
    
    async def send_message(self, message: AgentMessage) -> bool:
        """Send message to agent(s)"""
        try:
            if message.recipient_id:
                # Direct message
                return await self._send_direct_message(message)
            else:
                # Broadcast message
                return await self._send_broadcast_message(message)
        
        except Exception as e:
            self.logger.error(f"Failed to send message: {str(e)}")
            return False
    
    async def _send_direct_message(self, message: AgentMessage) -> bool:
        """Send direct message to specific agent"""
        agent = self.registry.get_agent(message.recipient_id)
        if not agent:
            self.logger.warning(f"Agent not found: {message.recipient_id}")
            return False
        
        await agent.receive_message(message)
        
        # Update channel statistics
        channel_id = f"{message.sender_id}->{message.recipient_id}"
        if channel_id not in self.channels:
            self.channels[channel_id] = CommunicationChannel(
                channel_id=channel_id,
                sender_id=message.sender_id,
                recipient_id=message.recipient_id,
                protocol="direct"
            )
        
        self.channels[channel_id].update_activity()
        return True
    
    async def _send_broadcast_message(self, message: AgentMessage) -> bool:
        """Send broadcast message to all subscribers"""
        sent_count = 0
        
        for agent_id in self.broadcast_subscribers:
            if agent_id != message.sender_id:  # Don't send to sender
                agent = self.registry.get_agent(agent_id)
                if agent:
                    try:
                        await agent.receive_message(message)
                        sent_count += 1
                    except Exception as e:
                        self.logger.error(f"Failed to send broadcast to {agent_id}: {str(e)}")
        
        return sent_count > 0
    
    def subscribe_to_broadcasts(self, agent_id: str):
        """Subscribe agent to broadcast messages"""
        self.broadcast_subscribers.add(agent_id)
        self.logger.debug(f"Agent {agent_id} subscribed to broadcasts")
    
    def unsubscribe_from_broadcasts(self, agent_id: str):
        """Unsubscribe agent from broadcast messages"""
        self.broadcast_subscribers.discard(agent_id)
        self.logger.debug(f"Agent {agent_id} unsubscribed from broadcasts")
    
    async def _message_processor(self):
        """Process incoming messages"""
        while self._running:
            try:
                # Process messages from queue
                message = await asyncio.wait_for(
                    self.message_queue.get(),
                    timeout=1.0
                )
                
                # Handle message through registered handlers
                handlers = self._message_handlers.get(message.message_type, [])
                for handler in handlers:
                    try:
                        await handler(message)
                    except Exception as e:
                        self.logger.error(f"Message handler error: {str(e)}")
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Message processing error: {str(e)}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get communication statistics"""
        return {
            "active_channels": len(self.channels),
            "broadcast_subscribers": len(self.broadcast_subscribers),
            "total_messages": sum(channel.message_count for channel in self.channels.values())
        }

class TaskDistributor:
    """Task distribution and load balancing"""
    
    def __init__(self, registry: AgentRegistry, strategy: LoadBalancingStrategy = LoadBalancingStrategy.LEAST_LOADED):
        self.registry = registry
        self.strategy = strategy
        self.task_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.pending_tasks: Dict[str, AgentTask] = {}
        self.metrics = TaskDistributionMetrics()
        self.logger = logging.getLogger(f"{__name__}.TaskDistributor")
        self._round_robin_index = 0
    
    async def submit_task(self, task: AgentTask) -> bool:
        """Submit task for distribution"""
        try:
            # Add to queue with priority
            priority_value = -task.priority.value  # Negative for max priority queue
            await self.task_queue.put((priority_value, task.created_at, task))
            
            self.pending_tasks[task.task_id] = task
            self.metrics.total_tasks += 1
            self.metrics.queue_length = self.task_queue.qsize()
            
            self.logger.info(f"Task submitted: {task.task_id} (priority: {task.priority.value})")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to submit task {task.task_id}: {str(e)}")
            return False
    
    async def distribute_tasks(self) -> int:
        """Distribute pending tasks to available agents"""
        distributed_count = 0
        
        while not self.task_queue.empty():
            try:
                # Get next task
                priority_value, created_at, task = await asyncio.wait_for(
                    self.task_queue.get(),
                    timeout=0.1
                )
                
                # Find suitable agent
                start_time = time.time()
                agent_id = self._select_agent(task)
                
                if agent_id:
                    agent = self.registry.get_agent(agent_id)
                    if agent and await agent.assign_task(task):
                        # Task assigned successfully
                        distribution_time = time.time() - start_time
                        self.metrics.update_distribution(distribution_time)
                        distributed_count += 1
                        
                        self.logger.info(f"Task {task.task_id} assigned to agent {agent_id}")
                    else:
                        # Agent not available, put task back
                        await self.task_queue.put((priority_value, created_at, task))
                        break
                else:
                    # No suitable agent, put task back
                    await self.task_queue.put((priority_value, created_at, task))
                    break
                
            except asyncio.TimeoutError:
                break
            except Exception as e:
                self.logger.error(f"Error distributing task: {str(e)}")
                break
        
        self.metrics.queue_length = self.task_queue.qsize()
        return distributed_count
    
    def _select_agent(self, task: AgentTask) -> Optional[str]:
        """Select best agent for task based on strategy"""
        suitable_agents = self.registry.find_suitable_agents(task.requirements)
        
        if not suitable_agents:
            return None
        
        if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
            return self._select_round_robin(suitable_agents)
        elif self.strategy == LoadBalancingStrategy.LEAST_LOADED:
            return self._select_least_loaded(suitable_agents)
        elif self.strategy == LoadBalancingStrategy.PERFORMANCE_BASED:
            return self._select_performance_based(suitable_agents)
        elif self.strategy == LoadBalancingStrategy.RANDOM:
            import random
            return random.choice(suitable_agents)
        else:
            return suitable_agents[0] if suitable_agents else None
    
    def _select_round_robin(self, agents: List[str]) -> str:
        """Select agent using round-robin strategy"""
        if not agents:
            return None
        
        selected = agents[self._round_robin_index % len(agents)]
        self._round_robin_index += 1
        return selected
    
    def _select_least_loaded(self, agents: List[str]) -> str:
        """Select least loaded agent"""
        best_agent = None
        min_load = float('inf')
        
        for agent_id in agents:
            agent = self.registry.get_agent(agent_id)
            if agent:
                # Calculate load based on current task and metrics
                load = 0
                if agent.current_task:
                    load += 1
                
                # Add historical load factor
                if agent.metrics.tasks_completed > 0:
                    load += agent.metrics.average_execution_time / 10  # Normalize
                
                if load < min_load:
                    min_load = load
                    best_agent = agent_id
        
        return best_agent
    
    def _select_performance_based(self, agents: List[str]) -> str:
        """Select agent based on performance metrics"""
        best_agent = None
        best_score = -1
        
        for agent_id in agents:
            agent = self.registry.get_agent(agent_id)
            if agent:
                # Calculate performance score
                score = 0
                
                # Success rate
                total_tasks = agent.metrics.tasks_completed + agent.metrics.tasks_failed
                if total_tasks > 0:
                    success_rate = agent.metrics.tasks_completed / total_tasks
                    score += success_rate * 0.4
                
                # Speed (inverse of execution time)
                if agent.metrics.average_execution_time > 0:
                    speed_score = 1 / (1 + agent.metrics.average_execution_time)
                    score += speed_score * 0.3
                
                # Throughput
                score += min(agent.metrics.throughput / 100, 1) * 0.3
                
                if score > best_score:
                    best_score = score
                    best_agent = agent_id
        
        return best_agent
    
    def handle_task_completion(self, task_id: str, success: bool, execution_time: float):
        """Handle task completion notification"""
        if task_id in self.pending_tasks:
            del self.pending_tasks[task_id]
            self.metrics.update_completion(execution_time, success)
            
            if success:
                self.logger.info(f"Task {task_id} completed successfully")
            else:
                self.logger.warning(f"Task {task_id} failed")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get distribution statistics"""
        return {
            "strategy": self.strategy.value,
            "queue_length": self.metrics.queue_length,
            "total_tasks": self.metrics.total_tasks,
            "distributed_tasks": self.metrics.distributed_tasks,
            "completed_tasks": self.metrics.completed_tasks,
            "failed_tasks": self.metrics.failed_tasks,
            "average_distribution_time": self.metrics.average_distribution_time,
            "average_execution_time": self.metrics.average_execution_time,
            "pending_tasks": len(self.pending_tasks)
        }

class AgentOrchestrator:
    """Main agent orchestration system"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.registry = AgentRegistry()
        self.communication = AgentCommunication(self.registry)
        self.distributor = TaskDistributor(
            self.registry,
            LoadBalancingStrategy(config.get("load_balancing_strategy", "least_loaded"))
        )
        
        self.logger = logging.getLogger(f"{__name__}.AgentOrchestrator")
        self._running = False
        self._background_tasks: Set[asyncio.Task] = set()
        
        # Setup message handlers
        self._setup_message_handlers()
    
    def _setup_message_handlers(self):
        """Setup message handlers"""
        self.communication.add_message_handler(
            MessageType.HEARTBEAT,
            self._handle_heartbeat
        )
        
        self.communication.add_message_handler(
            MessageType.TASK_RESPONSE,
            self._handle_task_response
        )
        
        self.communication.add_message_handler(
            MessageType.STATUS_UPDATE,
            self._handle_status_update
        )
    
    async def initialize(self):
        """Initialize orchestrator"""
        self.logger.info("Initializing agent orchestrator")
        
        # Initialize communication
        await self.communication.start()
        
        self.logger.info("Agent orchestrator initialized")
    
    async def start(self):
        """Start orchestrator"""
        self._running = True
        
        # Start background tasks
        self._background_tasks.add(
            asyncio.create_task(self._task_distribution_loop())
        )
        self._background_tasks.add(
            asyncio.create_task(self._health_monitoring_loop())
        )
        self._background_tasks.add(
            asyncio.create_task(self._cleanup_loop())
        )
        
        self.logger.info("Agent orchestrator started")
    
    async def stop(self):
        """Stop orchestrator"""
        self._running = False
        
        # Cancel background tasks
        for task in self._background_tasks:
            task.cancel()
        
        if self._background_tasks:
            await asyncio.gather(*self._background_tasks, return_exceptions=True)
        
        # Stop communication
        await self.communication.stop()
        
        # Stop all agents
        for agent_id in list(self.registry.agents.keys()):
            agent = self.registry.get_agent(agent_id)
            if agent:
                await agent.stop()
        
        self.logger.info("Agent orchestrator stopped")
    
    async def create_agent(self, agent_type: AgentType, config: Dict[str, Any] = None) -> Optional[str]:
        """Create and register new agent"""
        try:
            agent_id = str(uuid.uuid4())
            
            # Create agent based on type
            if agent_type == AgentType.WORKER:
                agent = WorkerAgent(agent_id, config)
            elif agent_type == AgentType.COORDINATOR:
                agent = CoordinatorAgent(agent_id, config)
            else:
                # Default to worker agent
                agent = WorkerAgent(agent_id, config)
            
            # Set communication handler
            agent.communication_handler = self.communication.send_message
            
            # Register agent
            if self.registry.register_agent(agent):
                # Subscribe to broadcasts
                self.communication.subscribe_to_broadcasts(agent_id)
                
                # Start agent
                await agent.start()
                
                self.logger.info(f"Created and started agent: {agent_id}")
                return agent_id
            
        except Exception as e:
            self.logger.error(f"Failed to create agent: {str(e)}")
        
        return None
    
    async def remove_agent(self, agent_id: str) -> bool:
        """Remove agent from orchestrator"""
        try:
            agent = self.registry.get_agent(agent_id)
            if agent:
                # Stop agent
                await agent.stop()
                
                # Unsubscribe from broadcasts
                self.communication.unsubscribe_from_broadcasts(agent_id)
                
                # Unregister agent
                self.registry.unregister_agent(agent_id)
                
                self.logger.info(f"Removed agent: {agent_id}")
                return True
            
        except Exception as e:
            self.logger.error(f"Failed to remove agent {agent_id}: {str(e)}")
        
        return False
    
    async def submit_task(self, task_type: str, data: Dict[str, Any], 
                         priority: TaskPriority = TaskPriority.NORMAL,
                         requirements: Dict[str, Any] = None) -> str:
        """Submit task for execution"""
        task = AgentTask(
            task_id=str(uuid.uuid4()),
            task_type=task_type,
            priority=priority,
            data=data,
            requirements=requirements or {}
        )
        
        if await self.distributor.submit_task(task):
            return task.task_id
        else:
            raise Exception("Failed to submit task")
    
    async def _task_distribution_loop(self):
        """Background task distribution loop"""
        while self._running:
            try:
                distributed = await self.distributor.distribute_tasks()
                if distributed > 0:
                    self.logger.debug(f"Distributed {distributed} tasks")
                
                await asyncio.sleep(1)  # Check every second
                
            except Exception as e:
                self.logger.error(f"Task distribution error: {str(e)}")
                await asyncio.sleep(5)
    
    async def _health_monitoring_loop(self):
        """Background health monitoring loop"""
        while self._running:
            try:
                # Check agent health
                healthy_agents = self.registry.get_healthy_agents()
                total_agents = len(self.registry.agents)
                
                if total_agents > 0:
                    health_ratio = len(healthy_agents) / total_agents
                    if health_ratio < 0.8:  # Less than 80% healthy
                        self.logger.warning(
                            f"Low agent health: {len(healthy_agents)}/{total_agents} agents healthy"
                        )
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                self.logger.error(f"Health monitoring error: {str(e)}")
                await asyncio.sleep(10)
    
    async def _cleanup_loop(self):
        """Background cleanup loop"""
        while self._running:
            try:
                # Cleanup stale agents
                self.registry.cleanup_stale_agents()
                
                await asyncio.sleep(60)  # Cleanup every minute
                
            except Exception as e:
                self.logger.error(f"Cleanup error: {str(e)}")
                await asyncio.sleep(30)
    
    async def _handle_heartbeat(self, message: AgentMessage):
        """Handle heartbeat message"""
        self.registry.update_heartbeat(message.sender_id)
    
    async def _handle_task_response(self, message: AgentMessage):
        """Handle task response message"""
        data = message.data
        task_id = data.get("task_id")
        success = data.get("error") is None
        execution_time = data.get("execution_time", 0)
        
        if task_id:
            self.distributor.handle_task_completion(task_id, success, execution_time)
    
    async def _handle_status_update(self, message: AgentMessage):
        """Handle status update message"""
        data = message.data
        status_str = data.get("status")
        
        if status_str:
            try:
                status = AgentStatus(status_str)
                self.registry.update_agent_status(message.sender_id, status)
            except ValueError:
                self.logger.warning(f"Invalid status from agent {message.sender_id}: {status_str}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get orchestrator health status"""
        registry_stats = self.registry.get_statistics()
        communication_stats = self.communication.get_statistics()
        distribution_stats = self.distributor.get_statistics()
        
        return {
            "status": "healthy" if self._running else "stopped",
            "registry": registry_stats,
            "communication": communication_stats,
            "distribution": distribution_stats
        }

# Export main classes
__all__ = [
    "LoadBalancingStrategy",
    "ScalingPolicy",
    "AgentRegistration",
    "CommunicationChannel",
    "TaskDistributionMetrics",
    "AgentRegistry",
    "AgentCommunication",
    "TaskDistributor",
    "AgentOrchestrator"
]

logger.info("Agent Orchestrator module loaded")