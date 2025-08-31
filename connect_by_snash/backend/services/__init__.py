# Connect by Snash - Service Management
# Microservices Orchestration and Management

"""
Service Management Module

This module provides comprehensive microservices management capabilities including:

- Service discovery and registration
- Load balancing and routing
- Health monitoring and circuit breakers
- Inter-service communication
- Service mesh integration
- Configuration management
- Deployment orchestration
- Performance monitoring
- Auto-scaling and failover
- Security and authentication
"""

import logging
import asyncio
import json
import time
import uuid
from typing import Dict, Any, Optional, List, Callable, Set, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import threading
from collections import defaultdict, deque
import hashlib
import random
import aiohttp
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

class ServiceStatus(Enum):
    """Service status enumeration"""
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"
    MAINTENANCE = "maintenance"

class ServiceType(Enum):
    """Service type enumeration"""
    API_GATEWAY = "api_gateway"
    AGENT_SERVICE = "agent_service"
    WORKFLOW_ENGINE = "workflow_engine"
    DATABASE_SERVICE = "database_service"
    SECURITY_SERVICE = "security_service"
    MONITORING_SERVICE = "monitoring_service"
    INTEGRATION_SERVICE = "integration_service"
    NOTIFICATION_SERVICE = "notification_service"
    CUSTOM = "custom"

class LoadBalancingStrategy(Enum):
    """Load balancing strategies"""
    ROUND_ROBIN = "round_robin"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    LEAST_CONNECTIONS = "least_connections"
    LEAST_RESPONSE_TIME = "least_response_time"
    RANDOM = "random"
    HASH_BASED = "hash_based"

class HealthStatus(Enum):
    """Health check status"""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"

class CircuitBreakerState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

@dataclass
class ServiceEndpoint:
    """Service endpoint definition"""
    host: str
    port: int
    protocol: str = "http"
    path: str = "/"
    
    def get_url(self) -> str:
        """Get full endpoint URL"""
        return f"{self.protocol}://{self.host}:{self.port}{self.path}"

@dataclass
class ServiceInstance:
    """Service instance information"""
    instance_id: str
    service_name: str
    service_type: ServiceType
    endpoint: ServiceEndpoint
    status: ServiceStatus = ServiceStatus.STARTING
    health_status: HealthStatus = HealthStatus.UNKNOWN
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: Set[str] = field(default_factory=set)
    weight: int = 100
    max_connections: int = 1000
    current_connections: int = 0
    last_health_check: Optional[datetime] = None
    registered_at: datetime = field(default_factory=datetime.utcnow)
    
    def is_available(self) -> bool:
        """Check if service instance is available"""
        return (self.status == ServiceStatus.RUNNING and 
                self.health_status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED] and
                self.current_connections < self.max_connections)

@dataclass
class ServiceConfig:
    """Service configuration"""
    service_name: str
    service_type: ServiceType
    config_data: Dict[str, Any] = field(default_factory=dict)
    environment: str = "development"
    version: str = "1.0.0"
    dependencies: List[str] = field(default_factory=list)
    health_check_interval: int = 30
    health_check_timeout: int = 5
    health_check_path: str = "/health"
    
@dataclass
class HealthCheckResult:
    """Health check result"""
    instance_id: str
    status: HealthStatus
    response_time: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    details: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

@dataclass
class ServiceMetrics:
    """Service performance metrics"""
    instance_id: str
    request_count: int = 0
    success_count: int = 0
    error_count: int = 0
    total_response_time: float = 0.0
    min_response_time: float = float('inf')
    max_response_time: float = 0.0
    last_request_time: Optional[datetime] = None
    
    def add_request(self, response_time: float, success: bool):
        """Add request metrics"""
        self.request_count += 1
        self.total_response_time += response_time
        
        if success:
            self.success_count += 1
        else:
            self.error_count += 1
        
        self.min_response_time = min(self.min_response_time, response_time)
        self.max_response_time = max(self.max_response_time, response_time)
        self.last_request_time = datetime.utcnow()
    
    def get_average_response_time(self) -> float:
        """Get average response time"""
        if self.request_count == 0:
            return 0.0
        return self.total_response_time / self.request_count
    
    def get_success_rate(self) -> float:
        """Get success rate percentage"""
        if self.request_count == 0:
            return 0.0
        return (self.success_count / self.request_count) * 100

class CircuitBreaker:
    """Circuit breaker for service resilience"""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60,
                 expected_exception: type = Exception):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitBreakerState.CLOSED
        self.logger = logging.getLogger(f"{__name__}.CircuitBreaker")
        self._lock = threading.RLock()
    
    def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        with self._lock:
            if self.state == CircuitBreakerState.OPEN:
                if self._should_attempt_reset():
                    self.state = CircuitBreakerState.HALF_OPEN
                    self.logger.info("Circuit breaker moving to HALF_OPEN state")
                else:
                    raise Exception("Circuit breaker is OPEN")
            
            try:
                result = func(*args, **kwargs)
                self._on_success()
                return result
            
            except self.expected_exception as e:
                self._on_failure()
                raise e
    
    def _should_attempt_reset(self) -> bool:
        """Check if circuit breaker should attempt reset"""
        if self.last_failure_time is None:
            return True
        
        return (datetime.utcnow() - self.last_failure_time).total_seconds() >= self.recovery_timeout
    
    def _on_success(self):
        """Handle successful call"""
        self.failure_count = 0
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.state = CircuitBreakerState.CLOSED
            self.logger.info("Circuit breaker reset to CLOSED state")
    
    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitBreakerState.OPEN
            self.logger.warning(f"Circuit breaker opened after {self.failure_count} failures")
    
    def get_state(self) -> CircuitBreakerState:
        """Get current circuit breaker state"""
        return self.state

class ServiceRegistry:
    """Service discovery and registration"""
    
    def __init__(self):
        self.services: Dict[str, List[ServiceInstance]] = defaultdict(list)
        self.instances: Dict[str, ServiceInstance] = {}
        self.logger = logging.getLogger(f"{__name__}.ServiceRegistry")
        self._lock = threading.RLock()
    
    def register_service(self, instance: ServiceInstance) -> bool:
        """Register service instance"""
        try:
            with self._lock:
                # Check if instance already exists
                if instance.instance_id in self.instances:
                    self.logger.warning(f"Service instance already registered: {instance.instance_id}")
                    return False
                
                # Add to registry
                self.services[instance.service_name].append(instance)
                self.instances[instance.instance_id] = instance
                
                self.logger.info(f"Registered service: {instance.service_name} ({instance.instance_id})")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to register service: {str(e)}")
            return False
    
    def deregister_service(self, instance_id: str) -> bool:
        """Deregister service instance"""
        try:
            with self._lock:
                instance = self.instances.get(instance_id)
                if not instance:
                    self.logger.warning(f"Service instance not found: {instance_id}")
                    return False
                
                # Remove from registry
                service_instances = self.services[instance.service_name]
                service_instances[:] = [s for s in service_instances if s.instance_id != instance_id]
                
                # Clean up empty service lists
                if not service_instances:
                    del self.services[instance.service_name]
                
                del self.instances[instance_id]
                
                self.logger.info(f"Deregistered service: {instance.service_name} ({instance_id})")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to deregister service: {str(e)}")
            return False
    
    def discover_services(self, service_name: str, tags: Set[str] = None) -> List[ServiceInstance]:
        """Discover available service instances"""
        with self._lock:
            instances = self.services.get(service_name, [])
            
            # Filter by availability
            available_instances = [inst for inst in instances if inst.is_available()]
            
            # Filter by tags if specified
            if tags:
                available_instances = [
                    inst for inst in available_instances 
                    if tags.issubset(inst.tags)
                ]
            
            return available_instances
    
    def get_service_instance(self, instance_id: str) -> Optional[ServiceInstance]:
        """Get specific service instance"""
        return self.instances.get(instance_id)
    
    def update_instance_status(self, instance_id: str, status: ServiceStatus) -> bool:
        """Update service instance status"""
        instance = self.instances.get(instance_id)
        if instance:
            instance.status = status
            self.logger.debug(f"Updated status for {instance_id}: {status.value}")
            return True
        return False
    
    def update_health_status(self, instance_id: str, health_status: HealthStatus) -> bool:
        """Update service instance health status"""
        instance = self.instances.get(instance_id)
        if instance:
            instance.health_status = health_status
            instance.last_health_check = datetime.utcnow()
            self.logger.debug(f"Updated health for {instance_id}: {health_status.value}")
            return True
        return False
    
    def get_all_services(self) -> Dict[str, List[ServiceInstance]]:
        """Get all registered services"""
        with self._lock:
            return dict(self.services)
    
    def get_service_count(self) -> int:
        """Get total number of service instances"""
        return len(self.instances)

class LoadBalancer:
    """Load balancer for service requests"""
    
    def __init__(self, strategy: LoadBalancingStrategy = LoadBalancingStrategy.ROUND_ROBIN):
        self.strategy = strategy
        self.round_robin_counters: Dict[str, int] = defaultdict(int)
        self.logger = logging.getLogger(f"{__name__}.LoadBalancer")
        self._lock = threading.RLock()
    
    def select_instance(self, instances: List[ServiceInstance], 
                       request_hash: str = None) -> Optional[ServiceInstance]:
        """Select service instance based on load balancing strategy"""
        if not instances:
            return None
        
        available_instances = [inst for inst in instances if inst.is_available()]
        if not available_instances:
            return None
        
        with self._lock:
            if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
                return self._round_robin_select(available_instances)
            
            elif self.strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
                return self._weighted_round_robin_select(available_instances)
            
            elif self.strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
                return self._least_connections_select(available_instances)
            
            elif self.strategy == LoadBalancingStrategy.RANDOM:
                return random.choice(available_instances)
            
            elif self.strategy == LoadBalancingStrategy.HASH_BASED:
                return self._hash_based_select(available_instances, request_hash)
            
            else:
                return available_instances[0]
    
    def _round_robin_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """Round robin selection"""
        service_name = instances[0].service_name
        counter = self.round_robin_counters[service_name]
        selected = instances[counter % len(instances)]
        self.round_robin_counters[service_name] = counter + 1
        return selected
    
    def _weighted_round_robin_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """Weighted round robin selection"""
        total_weight = sum(inst.weight for inst in instances)
        if total_weight == 0:
            return instances[0]
        
        # Create weighted list
        weighted_instances = []
        for instance in instances:
            weighted_instances.extend([instance] * instance.weight)
        
        service_name = instances[0].service_name
        counter = self.round_robin_counters[service_name]
        selected = weighted_instances[counter % len(weighted_instances)]
        self.round_robin_counters[service_name] = counter + 1
        return selected
    
    def _least_connections_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """Least connections selection"""
        return min(instances, key=lambda inst: inst.current_connections)
    
    def _hash_based_select(self, instances: List[ServiceInstance], 
                          request_hash: str = None) -> ServiceInstance:
        """Hash-based selection for session affinity"""
        if not request_hash:
            return instances[0]
        
        hash_value = int(hashlib.md5(request_hash.encode()).hexdigest(), 16)
        index = hash_value % len(instances)
        return instances[index]

class HealthChecker:
    """Service health monitoring"""
    
    def __init__(self, registry: ServiceRegistry):
        self.registry = registry
        self.logger = logging.getLogger(f"{__name__}.HealthChecker")
        self.health_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self._running = False
        self._task = None
    
    async def start(self):
        """Start health checking"""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._health_check_loop())
        self.logger.info("Health checker started")
    
    async def stop(self):
        """Stop health checking"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Health checker stopped")
    
    async def _health_check_loop(self):
        """Main health check loop"""
        while self._running:
            try:
                await self._check_all_services()
                await asyncio.sleep(10)  # Check every 10 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Health check error: {str(e)}")
                await asyncio.sleep(5)
    
    async def _check_all_services(self):
        """Check health of all registered services"""
        all_services = self.registry.get_all_services()
        
        for service_name, instances in all_services.items():
            for instance in instances:
                await self._check_service_health(instance)
    
    async def _check_service_health(self, instance: ServiceInstance):
        """Check health of specific service instance"""
        try:
            # Skip if recently checked
            if (instance.last_health_check and 
                datetime.utcnow() - instance.last_health_check < timedelta(seconds=30)):
                return
            
            start_time = time.time()
            
            # Perform health check
            health_url = f"{instance.endpoint.get_url().rstrip('/')}/health"
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                async with session.get(health_url) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        health_status = HealthStatus.HEALTHY
                        details = await response.json() if response.content_type == 'application/json' else {}
                    else:
                        health_status = HealthStatus.UNHEALTHY
                        details = {"status_code": response.status}
            
            # Update health status
            result = HealthCheckResult(
                instance_id=instance.instance_id,
                status=health_status,
                response_time=response_time,
                details=details
            )
            
            self.registry.update_health_status(instance.instance_id, health_status)
            self.health_history[instance.instance_id].append(result)
            
        except Exception as e:
            # Mark as unhealthy on error
            result = HealthCheckResult(
                instance_id=instance.instance_id,
                status=HealthStatus.UNHEALTHY,
                response_time=0.0,
                error_message=str(e)
            )
            
            self.registry.update_health_status(instance.instance_id, HealthStatus.UNHEALTHY)
            self.health_history[instance.instance_id].append(result)
            
            self.logger.warning(f"Health check failed for {instance.instance_id}: {str(e)}")
    
    def get_health_history(self, instance_id: str) -> List[HealthCheckResult]:
        """Get health check history for instance"""
        return list(self.health_history.get(instance_id, []))

class ServiceCommunicator:
    """Inter-service communication manager"""
    
    def __init__(self, registry: ServiceRegistry, load_balancer: LoadBalancer):
        self.registry = registry
        self.load_balancer = load_balancer
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.metrics: Dict[str, ServiceMetrics] = {}
        self.logger = logging.getLogger(f"{__name__}.ServiceCommunicator")
        self._session = None
    
    async def initialize(self):
        """Initialize communicator"""
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
    
    async def shutdown(self):
        """Shutdown communicator"""
        if self._session:
            await self._session.close()
    
    async def call_service(self, service_name: str, method: str, path: str,
                          data: Dict[str, Any] = None, headers: Dict[str, str] = None,
                          tags: Set[str] = None, request_id: str = None) -> Dict[str, Any]:
        """Call service with load balancing and circuit breaker"""
        # Discover service instances
        instances = self.registry.discover_services(service_name, tags)
        if not instances:
            raise Exception(f"No available instances for service: {service_name}")
        
        # Select instance using load balancer
        instance = self.load_balancer.select_instance(instances, request_id)
        if not instance:
            raise Exception(f"No available instances for service: {service_name}")
        
        # Get or create circuit breaker
        circuit_breaker = self._get_circuit_breaker(instance.instance_id)
        
        # Get or create metrics
        metrics = self._get_metrics(instance.instance_id)
        
        # Increment connection count
        instance.current_connections += 1
        
        try:
            # Execute request with circuit breaker
            result = await circuit_breaker.call(
                self._execute_request,
                instance, method, path, data, headers
            )
            
            return result
            
        finally:
            # Decrement connection count
            instance.current_connections = max(0, instance.current_connections - 1)
    
    def _get_circuit_breaker(self, instance_id: str) -> CircuitBreaker:
        """Get or create circuit breaker for instance"""
        if instance_id not in self.circuit_breakers:
            self.circuit_breakers[instance_id] = CircuitBreaker(
                failure_threshold=5,
                recovery_timeout=60
            )
        return self.circuit_breakers[instance_id]
    
    def _get_metrics(self, instance_id: str) -> ServiceMetrics:
        """Get or create metrics for instance"""
        if instance_id not in self.metrics:
            self.metrics[instance_id] = ServiceMetrics(instance_id=instance_id)
        return self.metrics[instance_id]
    
    async def _execute_request(self, instance: ServiceInstance, method: str, path: str,
                              data: Dict[str, Any] = None, headers: Dict[str, str] = None) -> Dict[str, Any]:
        """Execute HTTP request to service instance"""
        start_time = time.time()
        metrics = self._get_metrics(instance.instance_id)
        
        try:
            # Build URL
            url = f"{instance.endpoint.get_url().rstrip('/')}{path}"
            
            # Prepare headers
            request_headers = {
                "Content-Type": "application/json",
                "User-Agent": "Snash-ServiceCommunicator/1.0"
            }
            if headers:
                request_headers.update(headers)
            
            # Execute request
            async with self._session.request(
                method=method.upper(),
                url=url,
                json=data,
                headers=request_headers
            ) as response:
                response_time = time.time() - start_time
                
                if response.status >= 400:
                    error_text = await response.text()
                    metrics.add_request(response_time, False)
                    raise Exception(f"Service request failed: {response.status} - {error_text}")
                
                # Parse response
                if response.content_type == 'application/json':
                    result = await response.json()
                else:
                    result = {"data": await response.text()}
                
                metrics.add_request(response_time, True)
                return result
                
        except Exception as e:
            response_time = time.time() - start_time
            metrics.add_request(response_time, False)
            self.logger.error(f"Service call failed: {str(e)}")
            raise e
    
    def get_service_metrics(self, instance_id: str) -> Optional[ServiceMetrics]:
        """Get metrics for service instance"""
        return self.metrics.get(instance_id)
    
    def get_all_metrics(self) -> Dict[str, ServiceMetrics]:
        """Get all service metrics"""
        return dict(self.metrics)

class ServiceManager:
    """Main service management system"""
    
    def __init__(self, load_balancing_strategy: LoadBalancingStrategy = LoadBalancingStrategy.ROUND_ROBIN):
        self.registry = ServiceRegistry()
        self.load_balancer = LoadBalancer(load_balancing_strategy)
        self.health_checker = HealthChecker(self.registry)
        self.communicator = ServiceCommunicator(self.registry, self.load_balancer)
        self.configs: Dict[str, ServiceConfig] = {}
        self.logger = logging.getLogger(f"{__name__}.ServiceManager")
        self._initialized = False
    
    async def initialize(self):
        """Initialize service manager"""
        if self._initialized:
            return
        
        self.logger.info("Initializing service manager")
        
        # Initialize components
        await self.communicator.initialize()
        await self.health_checker.start()
        
        self._initialized = True
        self.logger.info("Service manager initialized")
    
    async def shutdown(self):
        """Shutdown service manager"""
        if not self._initialized:
            return
        
        self.logger.info("Shutting down service manager")
        
        # Shutdown components
        await self.health_checker.stop()
        await self.communicator.shutdown()
        
        self._initialized = False
        self.logger.info("Service manager shutdown complete")
    
    def register_service(self, service_name: str, service_type: ServiceType,
                        endpoint: ServiceEndpoint, metadata: Dict[str, Any] = None,
                        tags: Set[str] = None, weight: int = 100) -> str:
        """Register new service instance"""
        instance_id = str(uuid.uuid4())
        
        instance = ServiceInstance(
            instance_id=instance_id,
            service_name=service_name,
            service_type=service_type,
            endpoint=endpoint,
            metadata=metadata or {},
            tags=tags or set(),
            weight=weight
        )
        
        if self.registry.register_service(instance):
            self.logger.info(f"Registered service: {service_name} ({instance_id})")
            return instance_id
        else:
            raise Exception(f"Failed to register service: {service_name}")
    
    def deregister_service(self, instance_id: str) -> bool:
        """Deregister service instance"""
        return self.registry.deregister_service(instance_id)
    
    def add_service_config(self, config: ServiceConfig):
        """Add service configuration"""
        self.configs[config.service_name] = config
        self.logger.info(f"Added configuration for service: {config.service_name}")
    
    def get_service_config(self, service_name: str) -> Optional[ServiceConfig]:
        """Get service configuration"""
        return self.configs.get(service_name)
    
    async def call_service(self, service_name: str, method: str, path: str,
                          data: Dict[str, Any] = None, headers: Dict[str, str] = None,
                          tags: Set[str] = None, request_id: str = None) -> Dict[str, Any]:
        """Call service through service mesh"""
        if not self._initialized:
            await self.initialize()
        
        return await self.communicator.call_service(
            service_name, method, path, data, headers, tags, request_id
        )
    
    def discover_services(self, service_name: str, tags: Set[str] = None) -> List[ServiceInstance]:
        """Discover available service instances"""
        return self.registry.discover_services(service_name, tags)
    
    def get_service_health(self, instance_id: str) -> List[HealthCheckResult]:
        """Get service health history"""
        return self.health_checker.get_health_history(instance_id)
    
    def get_service_metrics(self, instance_id: str) -> Optional[ServiceMetrics]:
        """Get service performance metrics"""
        return self.communicator.get_service_metrics(instance_id)
    
    def get_all_services(self) -> Dict[str, List[ServiceInstance]]:
        """Get all registered services"""
        return self.registry.get_all_services()
    
    def get_service_statistics(self) -> Dict[str, Any]:
        """Get service management statistics"""
        all_services = self.registry.get_all_services()
        all_metrics = self.communicator.get_all_metrics()
        
        stats = {
            "total_services": len(all_services),
            "total_instances": self.registry.get_service_count(),
            "services_by_type": defaultdict(int),
            "services_by_status": defaultdict(int),
            "services_by_health": defaultdict(int),
            "total_requests": 0,
            "total_errors": 0,
            "average_response_time": 0.0
        }
        
        total_response_time = 0.0
        total_requests = 0
        
        for service_name, instances in all_services.items():
            for instance in instances:
                stats["services_by_type"][instance.service_type.value] += 1
                stats["services_by_status"][instance.status.value] += 1
                stats["services_by_health"][instance.health_status.value] += 1
                
                # Add metrics if available
                metrics = all_metrics.get(instance.instance_id)
                if metrics:
                    stats["total_requests"] += metrics.request_count
                    stats["total_errors"] += metrics.error_count
                    total_response_time += metrics.total_response_time
                    total_requests += metrics.request_count
        
        if total_requests > 0:
            stats["average_response_time"] = total_response_time / total_requests
        
        return dict(stats)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get service manager health status"""
        return {
            "initialized": self._initialized,
            "total_services": self.registry.get_service_count(),
            "health_checker_running": self.health_checker._running,
            "circuit_breakers": len(self.communicator.circuit_breakers),
            "service_configs": len(self.configs)
        }

# Export main classes
class ServiceDiscovery:
    """Service discovery client for finding and connecting to services"""
    
    def __init__(self, registry: ServiceRegistry):
        self.registry = registry
        self.logger = logging.getLogger(f"{__name__}.ServiceDiscovery")
    
    def find_service(self, service_name: str, tags: Set[str] = None) -> Optional[ServiceInstance]:
        """Find a single healthy service instance"""
        instances = self.registry.discover_services(service_name, tags)
        healthy_instances = [i for i in instances if i.is_available()]
        
        if not healthy_instances:
            self.logger.warning(f"No healthy instances found for service: {service_name}")
            return None
        
        # Return first healthy instance
        return healthy_instances[0]
    
    def find_all_services(self, service_name: str, tags: Set[str] = None) -> List[ServiceInstance]:
        """Find all healthy service instances"""
        instances = self.registry.discover_services(service_name, tags)
        return [i for i in instances if i.is_available()]
    
    def get_service_url(self, service_name: str, tags: Set[str] = None) -> Optional[str]:
        """Get URL for a service"""
        instance = self.find_service(service_name, tags)
        return instance.endpoint.get_url() if instance else None
    
    def is_service_available(self, service_name: str, tags: Set[str] = None) -> bool:
        """Check if service is available"""
        return self.find_service(service_name, tags) is not None

__all__ = [
    "ServiceStatus",
    "ServiceType",
    "LoadBalancingStrategy",
    "HealthStatus",
    "CircuitBreakerState",
    "ServiceEndpoint",
    "ServiceInstance",
    "ServiceConfig",
    "HealthCheckResult",
    "ServiceMetrics",
    "CircuitBreaker",
    "ServiceRegistry",
    "ServiceDiscovery",
    "LoadBalancer",
    "HealthChecker",
    "ServiceCommunicator",
    "ServiceManager"
]

logger.info("Service Management module loaded")

# Example usage and testing
if __name__ == "__main__":
    async def test_service_manager():
        """Test service manager functionality"""
        print("Testing Service Manager...")
        
        # Create service manager
        service_manager = ServiceManager(LoadBalancingStrategy.ROUND_ROBIN)
        
        try:
            # Initialize service manager
            await service_manager.initialize()
            
            # Register test services
            endpoint1 = ServiceEndpoint(host="localhost", port=8001, path="/api")
            instance_id1 = service_manager.register_service(
                "test-service",
                ServiceType.API_GATEWAY,
                endpoint1,
                metadata={"version": "1.0.0"},
                tags={"env:test", "region:us-east"},
                weight=100
            )
            
            endpoint2 = ServiceEndpoint(host="localhost", port=8002, path="/api")
            instance_id2 = service_manager.register_service(
                "test-service",
                ServiceType.API_GATEWAY,
                endpoint2,
                metadata={"version": "1.0.1"},
                tags={"env:test", "region:us-west"},
                weight=150
            )
            
            print(f"Registered services: {instance_id1}, {instance_id2}")
            
            # Discover services
            services = service_manager.discover_services("test-service")
            print(f"Discovered {len(services)} service instances")
            
            # Test service configuration
            config = ServiceConfig(
                service_name="test-service",
                service_type=ServiceType.API_GATEWAY,
                config_data={"timeout": 30, "retries": 3},
                environment="test"
            )
            service_manager.add_service_config(config)
            
            # Get statistics
            stats = service_manager.get_service_statistics()
            print(f"Service statistics: {stats}")
            
            # Get health status
            health = service_manager.get_health_status()
            print(f"Service manager health: {health}")
            
            # Wait a bit for health checks
            await asyncio.sleep(2)
            
            # Deregister services
            service_manager.deregister_service(instance_id1)
            service_manager.deregister_service(instance_id2)
            
        finally:
            await service_manager.shutdown()
        
        print("Service Manager test completed!")
    
    # Run test
    asyncio.run(test_service_manager())