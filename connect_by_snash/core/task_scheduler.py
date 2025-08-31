import asyncio
import uuid
import heapq
from typing import Dict, List, Optional, Any, Union, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import threading
import logging
from collections import defaultdict, deque
import json
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import weakref

class TaskStatus(str, Enum):
    """Task status enumeration"""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"
    RETRYING = "retrying"
    TIMEOUT = "timeout"

class TaskPriority(str, Enum):
    """Task priority enumeration"""
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"
    BACKGROUND = "background"

class ExecutionMode(str, Enum):
    """Task execution mode"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    LOOP = "loop"
    BATCH = "batch"
    PIPELINE = "pipeline"

class ScheduleType(str, Enum):
    """Schedule type enumeration"""
    IMMEDIATE = "immediate"
    DELAYED = "delayed"
    RECURRING = "recurring"
    CRON = "cron"
    EVENT_DRIVEN = "event_driven"
    DEPENDENCY_BASED = "dependency_based"

@dataclass
class TaskDependency:
    """Task dependency specification"""
    task_id: str
    dependency_type: str = "completion"  # completion, success, failure, data
    condition: Optional[str] = None
    timeout: Optional[timedelta] = None
    required_result: Optional[Any] = None

@dataclass
class TaskRetryConfig:
    """Task retry configuration"""
    max_attempts: int = 3
    initial_delay: timedelta = timedelta(seconds=1)
    max_delay: timedelta = timedelta(minutes=5)
    backoff_multiplier: float = 2.0
    retry_on_exceptions: List[str] = field(default_factory=list)
    retry_condition: Optional[Callable] = None

@dataclass
class TaskResourceRequirements:
    """Task resource requirements"""
    cpu_cores: Optional[int] = None
    memory_mb: Optional[int] = None
    gpu_required: bool = False
    network_bandwidth: Optional[int] = None
    storage_mb: Optional[int] = None
    execution_time_limit: Optional[timedelta] = None
    concurrent_limit: Optional[int] = None

@dataclass
class ScheduleConfig:
    """Schedule configuration"""
    schedule_type: ScheduleType
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    interval: Optional[timedelta] = None
    cron_expression: Optional[str] = None
    max_executions: Optional[int] = None
    timezone: Optional[str] = None
    jitter: Optional[timedelta] = None

@dataclass
class TaskDefinition:
    """Complete task definition"""
    id: str
    name: str
    description: Optional[str] = None
    
    # Execution configuration
    function: Optional[Callable] = None
    function_name: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Scheduling
    priority: TaskPriority = TaskPriority.NORMAL
    schedule: Optional[ScheduleConfig] = None
    
    # Dependencies and execution
    dependencies: List[TaskDependency] = field(default_factory=list)
    execution_mode: ExecutionMode = ExecutionMode.SEQUENTIAL
    
    # Resource management
    resource_requirements: TaskResourceRequirements = field(default_factory=TaskResourceRequirements)
    retry_config: TaskRetryConfig = field(default_factory=TaskRetryConfig)
    
    # Metadata
    tags: Set[str] = field(default_factory=set)
    owner_id: Optional[str] = None
    workflow_id: Optional[str] = None
    agent_id: Optional[str] = None
    
    # Timing
    created_at: datetime = field(default_factory=datetime.utcnow)
    timeout: Optional[timedelta] = None
    
    # Callbacks
    on_success: Optional[Callable] = None
    on_failure: Optional[Callable] = None
    on_retry: Optional[Callable] = None
    on_timeout: Optional[Callable] = None

@dataclass
class TaskExecution:
    """Task execution instance"""
    execution_id: str
    task_id: str
    status: TaskStatus = TaskStatus.PENDING
    
    # Timing
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Results
    result: Optional[Any] = None
    error: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    
    # Execution metadata
    attempt_number: int = 1
    execution_time: Optional[timedelta] = None
    resource_usage: Dict[str, Any] = field(default_factory=dict)
    
    # Context
    execution_context: Dict[str, Any] = field(default_factory=dict)
    agent_id: Optional[str] = None
    worker_id: Optional[str] = None
    
    # Progress tracking
    progress_percentage: float = 0.0
    progress_message: Optional[str] = None
    checkpoints: List[Dict[str, Any]] = field(default_factory=list)

class TaskQueue:
    """Priority-based task queue with scheduling support"""
    
    def __init__(self):
        self._heap: List[tuple] = []  # (priority_score, timestamp, task_execution)
        self._task_map: Dict[str, TaskExecution] = {}
        self._lock = threading.RLock()
        self._priority_weights = {
            TaskPriority.CRITICAL: 1,
            TaskPriority.HIGH: 2,
            TaskPriority.NORMAL: 3,
            TaskPriority.LOW: 4,
            TaskPriority.BACKGROUND: 5
        }
    
    def add_task(self, task_execution: TaskExecution, priority: TaskPriority):
        """Add task to queue"""
        
        with self._lock:
            # Calculate priority score (lower is higher priority)
            priority_score = self._priority_weights[priority]
            timestamp = datetime.utcnow().timestamp()
            
            # Add to heap
            heapq.heappush(self._heap, (priority_score, timestamp, task_execution))
            
            # Add to map for quick lookup
            self._task_map[task_execution.execution_id] = task_execution
    
    def get_next_task(self) -> Optional[TaskExecution]:
        """Get next task from queue"""
        
        with self._lock:
            while self._heap:
                priority_score, timestamp, task_execution = heapq.heappop(self._heap)
                
                # Check if task is still valid
                if task_execution.execution_id in self._task_map:
                    del self._task_map[task_execution.execution_id]
                    return task_execution
            
            return None
    
    def remove_task(self, execution_id: str) -> bool:
        """Remove task from queue"""
        
        with self._lock:
            if execution_id in self._task_map:
                del self._task_map[execution_id]
                # Note: We don't remove from heap immediately for performance
                # Invalid entries are filtered out in get_next_task
                return True
            return False
    
    def get_task(self, execution_id: str) -> Optional[TaskExecution]:
        """Get task by execution ID"""
        
        with self._lock:
            return self._task_map.get(execution_id)
    
    def size(self) -> int:
        """Get queue size"""
        
        with self._lock:
            return len(self._task_map)
    
    def clear(self):
        """Clear queue"""
        
        with self._lock:
            self._heap.clear()
            self._task_map.clear()

class DependencyGraph:
    """Task dependency graph for execution ordering"""
    
    def __init__(self):
        self.graph: Dict[str, Set[str]] = defaultdict(set)  # task_id -> dependencies
        self.reverse_graph: Dict[str, Set[str]] = defaultdict(set)  # task_id -> dependents
        self.task_status: Dict[str, TaskStatus] = {}
        self._lock = threading.RLock()
    
    def add_task(self, task_id: str, dependencies: List[str]):
        """Add task with dependencies"""
        
        with self._lock:
            self.graph[task_id] = set(dependencies)
            self.task_status[task_id] = TaskStatus.PENDING
            
            # Update reverse graph
            for dep_id in dependencies:
                self.reverse_graph[dep_id].add(task_id)
    
    def update_task_status(self, task_id: str, status: TaskStatus):
        """Update task status"""
        
        with self._lock:
            self.task_status[task_id] = status
    
    def get_ready_tasks(self) -> List[str]:
        """Get tasks that are ready to execute (all dependencies completed)"""
        
        ready_tasks = []
        
        with self._lock:
            for task_id, dependencies in self.graph.items():
                if self.task_status[task_id] == TaskStatus.PENDING:
                    # Check if all dependencies are completed
                    if all(
                        self.task_status.get(dep_id) == TaskStatus.COMPLETED
                        for dep_id in dependencies
                    ):
                        ready_tasks.append(task_id)
        
        return ready_tasks
    
    def get_blocked_tasks(self, failed_task_id: str) -> List[str]:
        """Get tasks that are blocked by a failed task"""
        
        blocked_tasks = []
        
        with self._lock:
            # Find all tasks that depend on the failed task (directly or indirectly)
            to_check = deque([failed_task_id])
            visited = set()
            
            while to_check:
                current_task = to_check.popleft()
                
                if current_task in visited:
                    continue
                
                visited.add(current_task)
                
                # Add dependent tasks
                for dependent_task in self.reverse_graph[current_task]:
                    if self.task_status[dependent_task] in [TaskStatus.PENDING, TaskStatus.SCHEDULED]:
                        blocked_tasks.append(dependent_task)
                        to_check.append(dependent_task)
        
        return blocked_tasks
    
    def has_circular_dependencies(self) -> bool:
        """Check for circular dependencies using DFS"""
        
        with self._lock:
            visited = set()
            rec_stack = set()
            
            def dfs(task_id: str) -> bool:
                visited.add(task_id)
                rec_stack.add(task_id)
                
                for dep_id in self.graph[task_id]:
                    if dep_id not in visited:
                        if dfs(dep_id):
                            return True
                    elif dep_id in rec_stack:
                        return True
                
                rec_stack.remove(task_id)
                return False
            
            for task_id in self.graph:
                if task_id not in visited:
                    if dfs(task_id):
                        return True
            
            return False
    
    def get_execution_order(self) -> List[str]:
        """Get topological sort of tasks for execution order"""
        
        with self._lock:
            # Kahn's algorithm for topological sorting
            in_degree = {task_id: len(deps) for task_id, deps in self.graph.items()}
            queue = deque([task_id for task_id, degree in in_degree.items() if degree == 0])
            result = []
            
            while queue:
                current_task = queue.popleft()
                result.append(current_task)
                
                # Reduce in-degree for dependent tasks
                for dependent_task in self.reverse_graph[current_task]:
                    in_degree[dependent_task] -= 1
                    if in_degree[dependent_task] == 0:
                        queue.append(dependent_task)
            
            return result

class TaskScheduler:
    """Advanced Task Scheduling and Execution Coordination System
    
    Manages task scheduling, dependency resolution, resource allocation,
    and execution coordination for complex workflows.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Task management
        self.tasks: Dict[str, TaskDefinition] = {}
        self.executions: Dict[str, TaskExecution] = {}
        self.task_queue = TaskQueue()
        self.dependency_graph = DependencyGraph()
        
        # Scheduling
        self.scheduled_tasks: Dict[str, datetime] = {}  # execution_id -> next_run_time
        self.recurring_tasks: Dict[str, TaskDefinition] = {}
        
        # Execution management
        self.running_tasks: Dict[str, TaskExecution] = {}
        self.completed_tasks: Dict[str, TaskExecution] = {}
        self.failed_tasks: Dict[str, TaskExecution] = {}
        
        # Resource management
        self.resource_pools: Dict[str, Any] = {
            "cpu_cores": config.get("max_cpu_cores", 4),
            "memory_mb": config.get("max_memory_mb", 8192),
            "concurrent_tasks": config.get("max_concurrent_tasks", 10)
        }
        self.resource_usage: Dict[str, Any] = {
            "cpu_cores": 0,
            "memory_mb": 0,
            "concurrent_tasks": 0
        }
        
        # Execution pools
        self.thread_pool = ThreadPoolExecutor(
            max_workers=config.get("thread_pool_size", 10)
        )
        self.process_pool = ProcessPoolExecutor(
            max_workers=config.get("process_pool_size", 4)
        )
        
        # Event system
        self.event_handlers: Dict[str, List[Callable]] = defaultdict(list)
        
        # Performance metrics
        self.metrics: Dict[str, Any] = {
            "tasks_scheduled": 0,
            "tasks_completed": 0,
            "tasks_failed": 0,
            "average_execution_time": 0.0,
            "total_execution_time": 0.0,
            "resource_utilization": {}
        }
        
        # Synchronization
        self._lock = threading.RLock()
        
        # Background tasks
        self._scheduler_task = None
        self._executor_task = None
        self._monitor_task = None
        
        # Start background tasks
        asyncio.create_task(self._start_background_tasks())
        
        self.logger.info("TaskScheduler initialized successfully")
    
    async def _start_background_tasks(self):
        """Start background scheduler and executor tasks"""
        
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        self._executor_task = asyncio.create_task(self._executor_loop())
        self._monitor_task = asyncio.create_task(self._monitor_loop())
    
    async def schedule_task(
        self,
        task_definition: TaskDefinition,
        schedule_time: Optional[datetime] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Schedule a task for execution
        
        Args:
            task_definition: Complete task definition
            schedule_time: Optional specific schedule time
            context: Optional execution context
            
        Returns:
            str: Execution ID
        """
        
        execution_id = str(uuid.uuid4())
        
        # Create task execution
        execution = TaskExecution(
            execution_id=execution_id,
            task_id=task_definition.id,
            scheduled_at=schedule_time or datetime.utcnow(),
            execution_context=context or {}
        )
        
        # Store task and execution
        with self._lock:
            self.tasks[task_definition.id] = task_definition
            self.executions[execution_id] = execution
            
            # Add to dependency graph
            dependency_ids = [dep.task_id for dep in task_definition.dependencies]
            self.dependency_graph.add_task(task_definition.id, dependency_ids)
            
            # Schedule based on type
            if task_definition.schedule:
                await self._schedule_with_config(execution, task_definition.schedule)
            else:
                # Immediate scheduling
                self.task_queue.add_task(execution, task_definition.priority)
                execution.status = TaskStatus.SCHEDULED
        
        # Update metrics
        self.metrics["tasks_scheduled"] += 1
        
        # Emit event
        await self._emit_event("task_scheduled", {
            "execution_id": execution_id,
            "task_id": task_definition.id,
            "scheduled_at": execution.scheduled_at
        })
        
        self.logger.info(f"Scheduled task: {task_definition.name} ({execution_id})")
        return execution_id
    
    async def _schedule_with_config(
        self,
        execution: TaskExecution,
        schedule_config: ScheduleConfig
    ):
        """Schedule task with specific configuration"""
        
        if schedule_config.schedule_type == ScheduleType.IMMEDIATE:
            self.task_queue.add_task(execution, self.tasks[execution.task_id].priority)
            execution.status = TaskStatus.SCHEDULED
            
        elif schedule_config.schedule_type == ScheduleType.DELAYED:
            if schedule_config.start_time:
                self.scheduled_tasks[execution.execution_id] = schedule_config.start_time
            else:
                delay_time = datetime.utcnow() + (schedule_config.interval or timedelta(minutes=1))
                self.scheduled_tasks[execution.execution_id] = delay_time
            
        elif schedule_config.schedule_type == ScheduleType.RECURRING:
            # Add to recurring tasks
            self.recurring_tasks[execution.task_id] = self.tasks[execution.task_id]
            
            # Schedule first execution
            next_run = schedule_config.start_time or datetime.utcnow()
            self.scheduled_tasks[execution.execution_id] = next_run
            
        elif schedule_config.schedule_type == ScheduleType.CRON:
            # TODO: Implement cron scheduling
            self.logger.warning("CRON scheduling not yet implemented")
            
        elif schedule_config.schedule_type == ScheduleType.DEPENDENCY_BASED:
            # Task will be scheduled when dependencies are met
            pass
    
    async def cancel_task(self, execution_id: str) -> bool:
        """Cancel a scheduled or running task
        
        Args:
            execution_id: Execution ID to cancel
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                execution = self.executions.get(execution_id)
                
                if not execution:
                    return False
                
                if execution.status == TaskStatus.RUNNING:
                    # Cancel running task
                    execution.status = TaskStatus.CANCELLED
                    execution.completed_at = datetime.utcnow()
                    
                    # Move to completed tasks
                    self.running_tasks.pop(execution_id, None)
                    self.completed_tasks[execution_id] = execution
                    
                elif execution.status in [TaskStatus.PENDING, TaskStatus.SCHEDULED]:
                    # Remove from queue
                    self.task_queue.remove_task(execution_id)
                    execution.status = TaskStatus.CANCELLED
                    execution.completed_at = datetime.utcnow()
                    
                    # Remove from scheduled tasks
                    self.scheduled_tasks.pop(execution_id, None)
                    
                    # Move to completed tasks
                    self.completed_tasks[execution_id] = execution
                
                # Update dependency graph
                self.dependency_graph.update_task_status(
                    execution.task_id, TaskStatus.CANCELLED
                )
            
            # Emit event
            await self._emit_event("task_cancelled", {
                "execution_id": execution_id,
                "task_id": execution.task_id
            })
            
            self.logger.info(f"Cancelled task execution: {execution_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to cancel task {execution_id}: {str(e)}")
            return False
    
    async def pause_task(self, execution_id: str) -> bool:
        """Pause a running task
        
        Args:
            execution_id: Execution ID to pause
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                execution = self.executions.get(execution_id)
                
                if not execution or execution.status != TaskStatus.RUNNING:
                    return False
                
                execution.status = TaskStatus.PAUSED
            
            # Emit event
            await self._emit_event("task_paused", {
                "execution_id": execution_id,
                "task_id": execution.task_id
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to pause task {execution_id}: {str(e)}")
            return False
    
    async def resume_task(self, execution_id: str) -> bool:
        """Resume a paused task
        
        Args:
            execution_id: Execution ID to resume
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                execution = self.executions.get(execution_id)
                
                if not execution or execution.status != TaskStatus.PAUSED:
                    return False
                
                execution.status = TaskStatus.RUNNING
            
            # Emit event
            await self._emit_event("task_resumed", {
                "execution_id": execution_id,
                "task_id": execution.task_id
            })
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to resume task {execution_id}: {str(e)}")
            return False
    
    async def get_task_status(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get task execution status
        
        Args:
            execution_id: Execution ID
            
        Returns:
            Optional[Dict[str, Any]]: Task status or None
        """
        
        with self._lock:
            execution = self.executions.get(execution_id)
            
            if not execution:
                return None
            
            task_def = self.tasks.get(execution.task_id)
            
            return {
                "execution_id": execution_id,
                "task_id": execution.task_id,
                "task_name": task_def.name if task_def else "Unknown",
                "status": execution.status,
                "progress_percentage": execution.progress_percentage,
                "progress_message": execution.progress_message,
                "scheduled_at": execution.scheduled_at,
                "started_at": execution.started_at,
                "completed_at": execution.completed_at,
                "execution_time": execution.execution_time,
                "attempt_number": execution.attempt_number,
                "result": execution.result,
                "error": execution.error,
                "resource_usage": execution.resource_usage
            }
    
    async def get_queue_status(self) -> Dict[str, Any]:
        """Get task queue status
        
        Returns:
            Dict[str, Any]: Queue status information
        """
        
        with self._lock:
            return {
                "queued_tasks": self.task_queue.size(),
                "running_tasks": len(self.running_tasks),
                "completed_tasks": len(self.completed_tasks),
                "failed_tasks": len(self.failed_tasks),
                "scheduled_tasks": len(self.scheduled_tasks),
                "recurring_tasks": len(self.recurring_tasks),
                "resource_usage": self.resource_usage.copy(),
                "resource_pools": self.resource_pools.copy()
            }
    
    async def _scheduler_loop(self):
        """Background scheduler loop"""
        
        while True:
            try:
                await asyncio.sleep(1)  # Check every second
                
                current_time = datetime.utcnow()
                
                # Check scheduled tasks
                ready_executions = []
                with self._lock:
                    for execution_id, scheduled_time in list(self.scheduled_tasks.items()):
                        if scheduled_time <= current_time:
                            execution = self.executions.get(execution_id)
                            if execution:
                                ready_executions.append(execution)
                                del self.scheduled_tasks[execution_id]
                
                # Add ready tasks to queue
                for execution in ready_executions:
                    task_def = self.tasks[execution.task_id]
                    self.task_queue.add_task(execution, task_def.priority)
                    execution.status = TaskStatus.SCHEDULED
                
                # Check dependency-based tasks
                ready_task_ids = self.dependency_graph.get_ready_tasks()
                for task_id in ready_task_ids:
                    # Find pending executions for this task
                    pending_executions = [
                        exec for exec in self.executions.values()
                        if exec.task_id == task_id and exec.status == TaskStatus.PENDING
                    ]
                    
                    for execution in pending_executions:
                        task_def = self.tasks[execution.task_id]
                        self.task_queue.add_task(execution, task_def.priority)
                        execution.status = TaskStatus.SCHEDULED
                
                # Handle recurring tasks
                await self._handle_recurring_tasks(current_time)
                
            except Exception as e:
                self.logger.error(f"Scheduler loop error: {str(e)}")
                await asyncio.sleep(5)  # Wait before retrying
    
    async def _executor_loop(self):
        """Background executor loop"""
        
        while True:
            try:
                # Check if we can execute more tasks
                if self.resource_usage["concurrent_tasks"] >= self.resource_pools["concurrent_tasks"]:
                    await asyncio.sleep(0.1)
                    continue
                
                # Get next task from queue
                execution = self.task_queue.get_next_task()
                
                if not execution:
                    await asyncio.sleep(0.1)
                    continue
                
                # Check resource requirements
                task_def = self.tasks[execution.task_id]
                if not await self._check_resource_availability(task_def.resource_requirements):
                    # Put task back in queue
                    self.task_queue.add_task(execution, task_def.priority)
                    await asyncio.sleep(1)
                    continue
                
                # Execute task
                asyncio.create_task(self._execute_task(execution))
                
            except Exception as e:
                self.logger.error(f"Executor loop error: {str(e)}")
                await asyncio.sleep(1)
    
    async def _execute_task(self, execution: TaskExecution):
        """Execute a single task"""
        
        task_def = self.tasks[execution.task_id]
        
        try:
            # Update status and allocate resources
            with self._lock:
                execution.status = TaskStatus.RUNNING
                execution.started_at = datetime.utcnow()
                self.running_tasks[execution.execution_id] = execution
                
                # Allocate resources
                await self._allocate_resources(task_def.resource_requirements)
            
            # Update dependency graph
            self.dependency_graph.update_task_status(execution.task_id, TaskStatus.RUNNING)
            
            # Emit event
            await self._emit_event("task_started", {
                "execution_id": execution.execution_id,
                "task_id": execution.task_id
            })
            
            # Execute the actual task function
            if task_def.function:
                if asyncio.iscoroutinefunction(task_def.function):
                    result = await task_def.function(
                        execution.execution_context,
                        **task_def.parameters
                    )
                else:
                    # Run in thread pool for sync functions
                    result = await asyncio.get_event_loop().run_in_executor(
                        self.thread_pool,
                        lambda: task_def.function(
                            execution.execution_context,
                            **task_def.parameters
                        )
                    )
            else:
                # Placeholder execution
                await asyncio.sleep(0.1)
                result = {"status": "completed", "message": "Task executed successfully"}
            
            # Task completed successfully
            execution.result = result
            execution.status = TaskStatus.COMPLETED
            execution.completed_at = datetime.utcnow()
            execution.execution_time = execution.completed_at - execution.started_at
            
            # Update dependency graph
            self.dependency_graph.update_task_status(execution.task_id, TaskStatus.COMPLETED)
            
            # Call success callback
            if task_def.on_success:
                try:
                    await task_def.on_success(execution, result)
                except Exception as e:
                    self.logger.error(f"Success callback failed: {str(e)}")
            
            # Update metrics
            self.metrics["tasks_completed"] += 1
            self.metrics["total_execution_time"] += execution.execution_time.total_seconds()
            self.metrics["average_execution_time"] = (
                self.metrics["total_execution_time"] / self.metrics["tasks_completed"]
            )
            
            # Emit event
            await self._emit_event("task_completed", {
                "execution_id": execution.execution_id,
                "task_id": execution.task_id,
                "result": result,
                "execution_time": execution.execution_time.total_seconds()
            })
            
            self.logger.info(f"Task completed: {task_def.name} ({execution.execution_id})")
            
        except Exception as e:
            # Task failed
            execution.error = str(e)
            execution.status = TaskStatus.FAILED
            execution.completed_at = datetime.utcnow()
            
            if execution.started_at:
                execution.execution_time = execution.completed_at - execution.started_at
            
            # Check if we should retry
            if execution.attempt_number < task_def.retry_config.max_attempts:
                await self._schedule_retry(execution, task_def)
            else:
                # Update dependency graph
                self.dependency_graph.update_task_status(execution.task_id, TaskStatus.FAILED)
                
                # Handle dependent tasks
                blocked_tasks = self.dependency_graph.get_blocked_tasks(execution.task_id)
                for blocked_task_id in blocked_tasks:
                    self.dependency_graph.update_task_status(blocked_task_id, TaskStatus.CANCELLED)
                
                # Call failure callback
                if task_def.on_failure:
                    try:
                        await task_def.on_failure(execution, e)
                    except Exception as callback_error:
                        self.logger.error(f"Failure callback failed: {str(callback_error)}")
                
                # Update metrics
                self.metrics["tasks_failed"] += 1
                
                # Emit event
                await self._emit_event("task_failed", {
                    "execution_id": execution.execution_id,
                    "task_id": execution.task_id,
                    "error": str(e),
                    "attempt_number": execution.attempt_number
                })
            
            self.logger.error(f"Task failed: {task_def.name} ({execution.execution_id}) - {str(e)}")
            
        finally:
            # Cleanup and release resources
            with self._lock:
                self.running_tasks.pop(execution.execution_id, None)
                
                if execution.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
                    if execution.status == TaskStatus.FAILED:
                        self.failed_tasks[execution.execution_id] = execution
                    else:
                        self.completed_tasks[execution.execution_id] = execution
                
                # Release resources
                await self._release_resources(task_def.resource_requirements)
    
    async def _schedule_retry(self, execution: TaskExecution, task_def: TaskDefinition):
        """Schedule task retry"""
        
        retry_config = task_def.retry_config
        
        # Calculate retry delay with exponential backoff
        delay = min(
            retry_config.initial_delay * (retry_config.backoff_multiplier ** (execution.attempt_number - 1)),
            retry_config.max_delay
        )
        
        # Create new execution for retry
        retry_execution = TaskExecution(
            execution_id=str(uuid.uuid4()),
            task_id=execution.task_id,
            scheduled_at=datetime.utcnow() + delay,
            attempt_number=execution.attempt_number + 1,
            execution_context=execution.execution_context.copy()
        )
        
        # Store retry execution
        with self._lock:
            self.executions[retry_execution.execution_id] = retry_execution
            self.scheduled_tasks[retry_execution.execution_id] = retry_execution.scheduled_at
        
        # Call retry callback
        if task_def.on_retry:
            try:
                await task_def.on_retry(execution, retry_execution)
            except Exception as e:
                self.logger.error(f"Retry callback failed: {str(e)}")
        
        # Emit event
        await self._emit_event("task_retry_scheduled", {
            "original_execution_id": execution.execution_id,
            "retry_execution_id": retry_execution.execution_id,
            "attempt_number": retry_execution.attempt_number,
            "retry_delay": delay.total_seconds()
        })
        
        self.logger.info(
            f"Scheduled retry for task {task_def.name}: "
            f"attempt {retry_execution.attempt_number} in {delay.total_seconds()}s"
        )
    
    async def _handle_recurring_tasks(self, current_time: datetime):
        """Handle recurring task scheduling"""
        
        for task_id, task_def in list(self.recurring_tasks.items()):
            if not task_def.schedule or not task_def.schedule.interval:
                continue
            
            # Check if it's time for next execution
            last_execution_time = None
            for execution in self.executions.values():
                if (execution.task_id == task_id and 
                    execution.status == TaskStatus.COMPLETED and
                    execution.completed_at):
                    if not last_execution_time or execution.completed_at > last_execution_time:
                        last_execution_time = execution.completed_at
            
            if not last_execution_time:
                last_execution_time = task_def.schedule.start_time or task_def.created_at
            
            next_run_time = last_execution_time + task_def.schedule.interval
            
            if next_run_time <= current_time:
                # Schedule next execution
                await self.schedule_task(task_def, next_run_time)
    
    async def _check_resource_availability(self, requirements: TaskResourceRequirements) -> bool:
        """Check if required resources are available"""
        
        if requirements.cpu_cores:
            if self.resource_usage["cpu_cores"] + requirements.cpu_cores > self.resource_pools["cpu_cores"]:
                return False
        
        if requirements.memory_mb:
            if self.resource_usage["memory_mb"] + requirements.memory_mb > self.resource_pools["memory_mb"]:
                return False
        
        return True
    
    async def _allocate_resources(self, requirements: TaskResourceRequirements):
        """Allocate resources for task execution"""
        
        if requirements.cpu_cores:
            self.resource_usage["cpu_cores"] += requirements.cpu_cores
        
        if requirements.memory_mb:
            self.resource_usage["memory_mb"] += requirements.memory_mb
        
        self.resource_usage["concurrent_tasks"] += 1
    
    async def _release_resources(self, requirements: TaskResourceRequirements):
        """Release allocated resources"""
        
        if requirements.cpu_cores:
            self.resource_usage["cpu_cores"] = max(0, self.resource_usage["cpu_cores"] - requirements.cpu_cores)
        
        if requirements.memory_mb:
            self.resource_usage["memory_mb"] = max(0, self.resource_usage["memory_mb"] - requirements.memory_mb)
        
        self.resource_usage["concurrent_tasks"] = max(0, self.resource_usage["concurrent_tasks"] - 1)
    
    async def _monitor_loop(self):
        """Background monitoring loop"""
        
        while True:
            try:
                await asyncio.sleep(30)  # Monitor every 30 seconds
                
                current_time = datetime.utcnow()
                
                # Check for timed out tasks
                timed_out_executions = []
                with self._lock:
                    for execution in self.running_tasks.values():
                        task_def = self.tasks[execution.task_id]
                        
                        if (task_def.timeout and execution.started_at and
                            current_time - execution.started_at > task_def.timeout):
                            timed_out_executions.append(execution)
                
                # Handle timeouts
                for execution in timed_out_executions:
                    await self._handle_task_timeout(execution)
                
                # Update resource utilization metrics
                self.metrics["resource_utilization"] = {
                    "cpu_utilization": self.resource_usage["cpu_cores"] / self.resource_pools["cpu_cores"],
                    "memory_utilization": self.resource_usage["memory_mb"] / self.resource_pools["memory_mb"],
                    "task_utilization": self.resource_usage["concurrent_tasks"] / self.resource_pools["concurrent_tasks"]
                }
                
            except Exception as e:
                self.logger.error(f"Monitor loop error: {str(e)}")
                await asyncio.sleep(10)
    
    async def _handle_task_timeout(self, execution: TaskExecution):
        """Handle task timeout"""
        
        task_def = self.tasks[execution.task_id]
        
        execution.status = TaskStatus.TIMEOUT
        execution.completed_at = datetime.utcnow()
        execution.error = "Task execution timed out"
        
        # Call timeout callback
        if task_def.on_timeout:
            try:
                await task_def.on_timeout(execution)
            except Exception as e:
                self.logger.error(f"Timeout callback failed: {str(e)}")
        
        # Emit event
        await self._emit_event("task_timeout", {
            "execution_id": execution.execution_id,
            "task_id": execution.task_id,
            "timeout_duration": task_def.timeout.total_seconds() if task_def.timeout else None
        })
        
        self.logger.warning(f"Task timed out: {task_def.name} ({execution.execution_id})")
    
    def register_event_handler(self, event_type: str, handler: Callable):
        """Register event handler
        
        Args:
            event_type: Event type
            handler: Event handler function
        """
        
        self.event_handlers[event_type].append(handler)
        self.logger.debug(f"Registered event handler for: {event_type}")
    
    async def _emit_event(self, event_type: str, data: Dict[str, Any]):
        """Emit event to registered handlers"""
        
        handlers = self.event_handlers.get(event_type, [])
        
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(data)
                else:
                    handler(data)
            except Exception as e:
                self.logger.error(f"Event handler failed for {event_type}: {str(e)}")
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get scheduler metrics
        
        Returns:
            Dict[str, Any]: Performance metrics
        """
        
        return self.metrics.copy()
    
    async def shutdown(self):
        """Shutdown task scheduler gracefully"""
        
        self.logger.info("Shutting down TaskScheduler...")
        
        # Cancel background tasks
        if self._scheduler_task:
            self._scheduler_task.cancel()
        
        if self._executor_task:
            self._executor_task.cancel()
        
        if self._monitor_task:
            self._monitor_task.cancel()
        
        # Cancel all running tasks
        running_execution_ids = list(self.running_tasks.keys())
        for execution_id in running_execution_ids:
            await self.cancel_task(execution_id)
        
        # Shutdown thread pools
        self.thread_pool.shutdown(wait=True)
        self.process_pool.shutdown(wait=True)
        
        # Clear all data
        self.tasks.clear()
        self.executions.clear()
        self.task_queue.clear()
        
        self.logger.info("TaskScheduler shutdown complete")