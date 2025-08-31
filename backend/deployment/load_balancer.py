#!/usr/bin/env python3
"""Load Balancer Manager for Connect by Snash Framework.

This module provides comprehensive load balancing capabilities including
traffic distribution, health checks, auto-scaling, SSL termination,
and advanced routing strategies for deployed services.
"""

import asyncio
import json
import yaml
import time
import random
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
from collections import defaultdict, deque
import aiohttp
import ssl
from urllib.parse import urlparse

# Internal imports
from .deployment_manager import Environment
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..monitoring.health_checks import HealthCheckSystem
from ..utils.logger import get_logger

logger = get_logger(__name__)


class LoadBalancingAlgorithm(Enum):
    """Load balancing algorithms."""
    ROUND_ROBIN = "round_robin"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    LEAST_CONNECTIONS = "least_connections"
    WEIGHTED_LEAST_CONNECTIONS = "weighted_least_connections"
    IP_HASH = "ip_hash"
    CONSISTENT_HASH = "consistent_hash"
    RANDOM = "random"
    WEIGHTED_RANDOM = "weighted_random"
    LEAST_RESPONSE_TIME = "least_response_time"
    RESOURCE_BASED = "resource_based"
    GEOGRAPHIC = "geographic"
    CUSTOM = "custom"


class HealthStatus(Enum):
    """Backend health status."""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    MAINTENANCE = "maintenance"
    UNKNOWN = "unknown"


class ProtocolType(Enum):
    """Protocol types."""
    HTTP = "http"
    HTTPS = "https"
    TCP = "tcp"
    UDP = "udp"
    GRPC = "grpc"
    WEBSOCKET = "websocket"


class StickySessionType(Enum):
    """Sticky session types."""
    NONE = "none"
    COOKIE = "cookie"
    IP_HASH = "ip_hash"
    HEADER = "header"
    CUSTOM = "custom"


@dataclass
class BackendServer:
    """Backend server configuration."""
    id: str
    host: str
    port: int
    weight: int = 1
    max_connections: int = 1000
    current_connections: int = 0
    health_status: HealthStatus = HealthStatus.UNKNOWN
    response_time: float = 0.0
    success_rate: float = 100.0
    last_health_check: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    ssl_config: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @property
    def url(self) -> str:
        """Get server URL."""
        protocol = "https" if self.ssl_config else "http"
        return f"{protocol}://{self.host}:{self.port}"
    
    @property
    def is_healthy(self) -> bool:
        """Check if server is healthy."""
        return self.health_status == HealthStatus.HEALTHY
    
    @property
    def load_score(self) -> float:
        """Calculate load score for resource-based balancing."""
        connection_ratio = self.current_connections / self.max_connections
        response_time_factor = min(self.response_time / 1000, 1.0)  # Normalize to 0-1
        success_rate_factor = (100 - self.success_rate) / 100
        
        return (connection_ratio * 0.4 + response_time_factor * 0.4 + success_rate_factor * 0.2)


@dataclass
class RoutingRule:
    """Traffic routing rule."""
    id: str
    name: str
    priority: int
    conditions: Dict[str, Any]  # path, header, query, method, etc.
    target_pool: str
    weight: int = 100
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[datetime] = None


@dataclass
class ServerPool:
    """Server pool configuration."""
    id: str
    name: str
    algorithm: LoadBalancingAlgorithm
    servers: List[BackendServer] = field(default_factory=list)
    health_check_config: Dict[str, Any] = field(default_factory=dict)
    sticky_session: StickySessionType = StickySessionType.NONE
    sticky_session_config: Dict[str, Any] = field(default_factory=dict)
    circuit_breaker_config: Dict[str, Any] = field(default_factory=dict)
    retry_config: Dict[str, Any] = field(default_factory=dict)
    timeout_config: Dict[str, Any] = field(default_factory=dict)
    rate_limit_config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    # Runtime state
    _round_robin_index: int = 0
    _consistent_hash_ring: Dict[int, str] = field(default_factory=dict)
    _session_store: Dict[str, str] = field(default_factory=dict)


@dataclass
class LoadBalancerConfig:
    """Load balancer configuration."""
    id: str
    name: str
    listen_host: str
    listen_port: int
    protocol: ProtocolType
    server_pools: Dict[str, ServerPool] = field(default_factory=dict)
    routing_rules: List[RoutingRule] = field(default_factory=list)
    ssl_config: Optional[Dict[str, Any]] = None
    access_log_config: Dict[str, Any] = field(default_factory=dict)
    error_log_config: Dict[str, Any] = field(default_factory=dict)
    monitoring_config: Dict[str, Any] = field(default_factory=dict)
    security_config: Dict[str, Any] = field(default_factory=dict)
    compression_config: Dict[str, Any] = field(default_factory=dict)
    caching_config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class RequestMetrics:
    """Request metrics tracking."""
    timestamp: datetime
    client_ip: str
    method: str
    path: str
    backend_server: str
    response_time: float
    status_code: int
    bytes_sent: int
    bytes_received: int
    user_agent: Optional[str] = None
    referer: Optional[str] = None
    session_id: Optional[str] = None


@dataclass
class AutoScalingConfig:
    """Auto-scaling configuration."""
    enabled: bool = False
    min_servers: int = 1
    max_servers: int = 10
    target_cpu_utilization: float = 70.0
    target_memory_utilization: float = 80.0
    target_connections_per_server: int = 100
    scale_up_threshold: float = 80.0
    scale_down_threshold: float = 30.0
    scale_up_cooldown: timedelta = timedelta(minutes=5)
    scale_down_cooldown: timedelta = timedelta(minutes=10)
    metrics_window: timedelta = timedelta(minutes=5)


class LoadBalancerManager:
    """Comprehensive load balancer management system."""
    
    def __init__(self,
                 working_directory: str,
                 database_manager: Optional[DatabaseManager] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 health_check_system: Optional[HealthCheckSystem] = None):
        """Initialize load balancer manager.
        
        Args:
            working_directory: Base directory for load balancer files
            database_manager: Database manager instance
            metrics_collector: Metrics collector instance
            health_check_system: Health check system instance
        """
        self.working_directory = Path(working_directory)
        self.database_manager = database_manager
        self.metrics_collector = metrics_collector
        self.health_check_system = health_check_system
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Load balancer state
        self.load_balancers: Dict[str, LoadBalancerConfig] = {}
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.request_metrics: deque = deque(maxlen=10000)
        self.auto_scaling_configs: Dict[str, AutoScalingConfig] = {}
        
        # Custom algorithms
        self.custom_algorithms: Dict[str, Callable] = {}
        
        # Background tasks
        self.health_check_task: Optional[asyncio.Task] = None
        self.metrics_task: Optional[asyncio.Task] = None
        self.auto_scaling_task: Optional[asyncio.Task] = None
        
        # Statistics
        self.stats = {
            'load_balancers_created': 0,
            'server_pools_created': 0,
            'backend_servers_added': 0,
            'requests_processed': 0,
            'health_checks_performed': 0,
            'auto_scaling_events': 0,
            'ssl_terminations': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
        
        logger.info("LoadBalancerManager initialized")
    
    async def start(self):
        """Start load balancer manager."""
        logger.info("Starting LoadBalancerManager")
        
        # Start background tasks
        self.health_check_task = asyncio.create_task(self._health_check_loop())
        self.metrics_task = asyncio.create_task(self._metrics_collection_loop())
        self.auto_scaling_task = asyncio.create_task(self._auto_scaling_loop())
        
        logger.info("LoadBalancerManager started")
    
    async def stop(self):
        """Stop load balancer manager."""
        logger.info("Stopping LoadBalancerManager")
        
        # Cancel background tasks
        for task in [self.health_check_task, self.metrics_task, self.auto_scaling_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        logger.info("LoadBalancerManager stopped")
    
    async def create_load_balancer(self, config: LoadBalancerConfig) -> bool:
        """Create load balancer configuration.
        
        Args:
            config: Load balancer configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating load balancer: {config.name}")
        
        try:
            # Validate configuration
            validation_result = await self.validate_load_balancer_config(config)
            if not validation_result['valid']:
                raise Exception(f"Load balancer validation failed: {validation_result['errors']}")
            
            # Set timestamps
            config.created_at = datetime.utcnow()
            config.updated_at = config.created_at
            
            # Initialize server pools
            for pool in config.server_pools.values():
                await self._initialize_server_pool(pool)
            
            # Save configuration
            await self._save_load_balancer_config(config)
            
            # Store in memory
            self.load_balancers[config.id] = config
            
            # Update statistics
            self.stats['load_balancers_created'] += 1
            self.stats['server_pools_created'] += len(config.server_pools)
            self.stats['backend_servers_added'] += sum(len(pool.servers) for pool in config.server_pools.values())
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'load_balancer.{config.protocol.value}.created')
            
            logger.info(f"Load balancer created: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create load balancer {config.name}: {e}")
            return False
    
    async def validate_load_balancer_config(self, config: LoadBalancerConfig) -> Dict[str, Any]:
        """Validate load balancer configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not config.name:
            errors.append("Load balancer name is required")
        
        if not config.listen_host:
            errors.append("Listen host is required")
        
        if not (1 <= config.listen_port <= 65535):
            errors.append("Listen port must be between 1 and 65535")
        
        # Server pool validation
        if not config.server_pools:
            errors.append("At least one server pool is required")
        
        for pool_id, pool in config.server_pools.items():
            if not pool.servers:
                warnings.append(f"Server pool {pool_id} has no backend servers")
            
            for server in pool.servers:
                if not server.host:
                    errors.append(f"Backend server host is required in pool {pool_id}")
                
                if not (1 <= server.port <= 65535):
                    errors.append(f"Backend server port must be between 1 and 65535 in pool {pool_id}")
        
        # SSL validation
        if config.protocol == ProtocolType.HTTPS and not config.ssl_config:
            errors.append("SSL configuration required for HTTPS protocol")
        
        # Routing rules validation
        for rule in config.routing_rules:
            if rule.target_pool not in config.server_pools:
                errors.append(f"Routing rule {rule.id} targets non-existent pool: {rule.target_pool}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def _initialize_server_pool(self, pool: ServerPool):
        """Initialize server pool."""
        # Initialize consistent hash ring for consistent hashing
        if pool.algorithm == LoadBalancingAlgorithm.CONSISTENT_HASH:
            pool._consistent_hash_ring = {}
            for server in pool.servers:
                # Add multiple virtual nodes for better distribution
                for i in range(100):
                    virtual_node = f"{server.id}:{i}"
                    hash_value = int(hashlib.md5(virtual_node.encode()).hexdigest(), 16)
                    pool._consistent_hash_ring[hash_value] = server.id
        
        # Set server timestamps
        for server in pool.servers:
            if not server.created_at:
                server.created_at = datetime.utcnow()
            server.updated_at = datetime.utcnow()
        
        # Set pool timestamps
        if not pool.created_at:
            pool.created_at = datetime.utcnow()
        pool.updated_at = datetime.utcnow()
    
    async def _save_load_balancer_config(self, config: LoadBalancerConfig):
        """Save load balancer configuration to file."""
        lb_dir = self.working_directory / config.id
        lb_dir.mkdir(parents=True, exist_ok=True)
        
        # Prepare configuration data
        config_data = {
            'id': config.id,
            'name': config.name,
            'listen_host': config.listen_host,
            'listen_port': config.listen_port,
            'protocol': config.protocol.value,
            'ssl_config': config.ssl_config,
            'access_log_config': config.access_log_config,
            'error_log_config': config.error_log_config,
            'monitoring_config': config.monitoring_config,
            'security_config': config.security_config,
            'compression_config': config.compression_config,
            'caching_config': config.caching_config,
            'metadata': config.metadata,
            'tags': config.tags,
            'created_at': config.created_at.isoformat() if config.created_at else None,
            'updated_at': config.updated_at.isoformat() if config.updated_at else None
        }
        
        # Save main configuration
        config_file = lb_dir / "config.yml"
        config_file.write_text(yaml.dump(config_data, default_flow_style=False))
        
        # Save server pools
        pools_data = {}
        for pool_id, pool in config.server_pools.items():
            pools_data[pool_id] = {
                'id': pool.id,
                'name': pool.name,
                'algorithm': pool.algorithm.value,
                'health_check_config': pool.health_check_config,
                'sticky_session': pool.sticky_session.value,
                'sticky_session_config': pool.sticky_session_config,
                'circuit_breaker_config': pool.circuit_breaker_config,
                'retry_config': pool.retry_config,
                'timeout_config': pool.timeout_config,
                'rate_limit_config': pool.rate_limit_config,
                'metadata': pool.metadata,
                'tags': pool.tags,
                'servers': []
            }
            
            # Add servers
            for server in pool.servers:
                server_data = {
                    'id': server.id,
                    'host': server.host,
                    'port': server.port,
                    'weight': server.weight,
                    'max_connections': server.max_connections,
                    'metadata': server.metadata,
                    'tags': server.tags,
                    'ssl_config': server.ssl_config
                }
                pools_data[pool_id]['servers'].append(server_data)
        
        pools_file = lb_dir / "pools.yml"
        pools_file.write_text(yaml.dump(pools_data, default_flow_style=False))
        
        # Save routing rules
        rules_data = []
        for rule in config.routing_rules:
            rule_data = {
                'id': rule.id,
                'name': rule.name,
                'priority': rule.priority,
                'conditions': rule.conditions,
                'target_pool': rule.target_pool,
                'weight': rule.weight,
                'enabled': rule.enabled,
                'metadata': rule.metadata
            }
            rules_data.append(rule_data)
        
        rules_file = lb_dir / "routing_rules.yml"
        rules_file.write_text(yaml.dump(rules_data, default_flow_style=False))
    
    async def select_backend_server(self, load_balancer_id: str, pool_id: str, request_info: Dict[str, Any]) -> Optional[BackendServer]:
        """Select backend server using configured algorithm.
        
        Args:
            load_balancer_id: Load balancer ID
            pool_id: Server pool ID
            request_info: Request information (IP, headers, etc.)
            
        Returns:
            BackendServer: Selected backend server
        """
        lb_config = self.load_balancers.get(load_balancer_id)
        if not lb_config:
            return None
        
        pool = lb_config.server_pools.get(pool_id)
        if not pool:
            return None
        
        # Filter healthy servers
        healthy_servers = [s for s in pool.servers if s.is_healthy]
        if not healthy_servers:
            # Fallback to all servers if none are healthy
            healthy_servers = pool.servers
        
        if not healthy_servers:
            return None
        
        # Check sticky sessions
        if pool.sticky_session != StickySessionType.NONE:
            sticky_server = await self._get_sticky_server(pool, request_info)
            if sticky_server and sticky_server in healthy_servers:
                return sticky_server
        
        # Apply load balancing algorithm
        selected_server = None
        
        if pool.algorithm == LoadBalancingAlgorithm.ROUND_ROBIN:
            selected_server = await self._round_robin_select(pool, healthy_servers)
        
        elif pool.algorithm == LoadBalancingAlgorithm.WEIGHTED_ROUND_ROBIN:
            selected_server = await self._weighted_round_robin_select(pool, healthy_servers)
        
        elif pool.algorithm == LoadBalancingAlgorithm.LEAST_CONNECTIONS:
            selected_server = min(healthy_servers, key=lambda s: s.current_connections)
        
        elif pool.algorithm == LoadBalancingAlgorithm.WEIGHTED_LEAST_CONNECTIONS:
            selected_server = min(healthy_servers, key=lambda s: s.current_connections / s.weight)
        
        elif pool.algorithm == LoadBalancingAlgorithm.IP_HASH:
            selected_server = await self._ip_hash_select(pool, healthy_servers, request_info.get('client_ip', ''))
        
        elif pool.algorithm == LoadBalancingAlgorithm.CONSISTENT_HASH:
            selected_server = await self._consistent_hash_select(pool, healthy_servers, request_info.get('client_ip', ''))
        
        elif pool.algorithm == LoadBalancingAlgorithm.RANDOM:
            selected_server = random.choice(healthy_servers)
        
        elif pool.algorithm == LoadBalancingAlgorithm.WEIGHTED_RANDOM:
            selected_server = await self._weighted_random_select(pool, healthy_servers)
        
        elif pool.algorithm == LoadBalancingAlgorithm.LEAST_RESPONSE_TIME:
            selected_server = min(healthy_servers, key=lambda s: s.response_time)
        
        elif pool.algorithm == LoadBalancingAlgorithm.RESOURCE_BASED:
            selected_server = min(healthy_servers, key=lambda s: s.load_score)
        
        elif pool.algorithm == LoadBalancingAlgorithm.CUSTOM:
            custom_algorithm = self.custom_algorithms.get(pool.id)
            if custom_algorithm:
                selected_server = await custom_algorithm(pool, healthy_servers, request_info)
            else:
                selected_server = random.choice(healthy_servers)
        
        else:
            selected_server = random.choice(healthy_servers)
        
        # Update sticky session if configured
        if selected_server and pool.sticky_session != StickySessionType.NONE:
            await self._set_sticky_server(pool, request_info, selected_server)
        
        return selected_server
    
    async def _round_robin_select(self, pool: ServerPool, servers: List[BackendServer]) -> BackendServer:
        """Round robin server selection."""
        selected_server = servers[pool._round_robin_index % len(servers)]
        pool._round_robin_index = (pool._round_robin_index + 1) % len(servers)
        return selected_server
    
    async def _weighted_round_robin_select(self, pool: ServerPool, servers: List[BackendServer]) -> BackendServer:
        """Weighted round robin server selection."""
        total_weight = sum(s.weight for s in servers)
        if total_weight == 0:
            return random.choice(servers)
        
        # Create weighted list
        weighted_servers = []
        for server in servers:
            weighted_servers.extend([server] * server.weight)
        
        selected_server = weighted_servers[pool._round_robin_index % len(weighted_servers)]
        pool._round_robin_index = (pool._round_robin_index + 1) % len(weighted_servers)
        return selected_server
    
    async def _ip_hash_select(self, pool: ServerPool, servers: List[BackendServer], client_ip: str) -> BackendServer:
        """IP hash server selection."""
        hash_value = hash(client_ip)
        return servers[hash_value % len(servers)]
    
    async def _consistent_hash_select(self, pool: ServerPool, servers: List[BackendServer], client_ip: str) -> BackendServer:
        """Consistent hash server selection."""
        if not pool._consistent_hash_ring:
            return random.choice(servers)
        
        hash_value = int(hashlib.md5(client_ip.encode()).hexdigest(), 16)
        
        # Find the first server in the ring
        sorted_hashes = sorted(pool._consistent_hash_ring.keys())
        for ring_hash in sorted_hashes:
            if hash_value <= ring_hash:
                server_id = pool._consistent_hash_ring[ring_hash]
                for server in servers:
                    if server.id == server_id:
                        return server
        
        # Wrap around to the first server
        if sorted_hashes:
            server_id = pool._consistent_hash_ring[sorted_hashes[0]]
            for server in servers:
                if server.id == server_id:
                    return server
        
        return random.choice(servers)
    
    async def _weighted_random_select(self, pool: ServerPool, servers: List[BackendServer]) -> BackendServer:
        """Weighted random server selection."""
        total_weight = sum(s.weight for s in servers)
        if total_weight == 0:
            return random.choice(servers)
        
        random_value = random.uniform(0, total_weight)
        current_weight = 0
        
        for server in servers:
            current_weight += server.weight
            if random_value <= current_weight:
                return server
        
        return servers[-1]
    
    async def _get_sticky_server(self, pool: ServerPool, request_info: Dict[str, Any]) -> Optional[BackendServer]:
        """Get sticky session server."""
        session_key = None
        
        if pool.sticky_session == StickySessionType.COOKIE:
            cookie_name = pool.sticky_session_config.get('cookie_name', 'JSESSIONID')
            session_key = request_info.get('cookies', {}).get(cookie_name)
        
        elif pool.sticky_session == StickySessionType.IP_HASH:
            session_key = request_info.get('client_ip')
        
        elif pool.sticky_session == StickySessionType.HEADER:
            header_name = pool.sticky_session_config.get('header_name', 'X-Session-ID')
            session_key = request_info.get('headers', {}).get(header_name)
        
        if session_key and session_key in pool._session_store:
            server_id = pool._session_store[session_key]
            for server in pool.servers:
                if server.id == server_id:
                    return server
        
        return None
    
    async def _set_sticky_server(self, pool: ServerPool, request_info: Dict[str, Any], server: BackendServer):
        """Set sticky session server."""
        session_key = None
        
        if pool.sticky_session == StickySessionType.COOKIE:
            cookie_name = pool.sticky_session_config.get('cookie_name', 'JSESSIONID')
            session_key = request_info.get('cookies', {}).get(cookie_name)
        
        elif pool.sticky_session == StickySessionType.IP_HASH:
            session_key = request_info.get('client_ip')
        
        elif pool.sticky_session == StickySessionType.HEADER:
            header_name = pool.sticky_session_config.get('header_name', 'X-Session-ID')
            session_key = request_info.get('headers', {}).get(header_name)
        
        if session_key:
            pool._session_store[session_key] = server.id
    
    async def process_request(self, load_balancer_id: str, request_info: Dict[str, Any]) -> Dict[str, Any]:
        """Process incoming request through load balancer.
        
        Args:
            load_balancer_id: Load balancer ID
            request_info: Request information
            
        Returns:
            dict: Processing result
        """
        start_time = time.time()
        
        try:
            lb_config = self.load_balancers.get(load_balancer_id)
            if not lb_config:
                return {
                    'success': False,
                    'error': 'Load balancer not found',
                    'status_code': 404
                }
            
            # Apply routing rules
            target_pool_id = await self._apply_routing_rules(lb_config, request_info)
            if not target_pool_id:
                # Use default pool (first one)
                target_pool_id = next(iter(lb_config.server_pools.keys())) if lb_config.server_pools else None
            
            if not target_pool_id:
                return {
                    'success': False,
                    'error': 'No server pools available',
                    'status_code': 503
                }
            
            # Select backend server
            backend_server = await self.select_backend_server(load_balancer_id, target_pool_id, request_info)
            if not backend_server:
                return {
                    'success': False,
                    'error': 'No backend servers available',
                    'status_code': 503
                }
            
            # Update connection count
            backend_server.current_connections += 1
            
            try:
                # Forward request to backend
                response = await self._forward_request(backend_server, request_info)
                
                # Record metrics
                response_time = time.time() - start_time
                await self._record_request_metrics(request_info, backend_server, response, response_time)
                
                # Update server metrics
                backend_server.response_time = (backend_server.response_time * 0.9) + (response_time * 0.1)
                
                # Update statistics
                self.stats['requests_processed'] += 1
                
                return {
                    'success': True,
                    'response': response,
                    'backend_server': backend_server.id,
                    'response_time': response_time
                }
                
            finally:
                # Decrease connection count
                backend_server.current_connections = max(0, backend_server.current_connections - 1)
        
        except Exception as e:
            logger.error(f"Error processing request: {e}")
            return {
                'success': False,
                'error': str(e),
                'status_code': 500
            }
    
    async def _apply_routing_rules(self, lb_config: LoadBalancerConfig, request_info: Dict[str, Any]) -> Optional[str]:
        """Apply routing rules to determine target pool."""
        # Sort rules by priority
        sorted_rules = sorted(lb_config.routing_rules, key=lambda r: r.priority)
        
        for rule in sorted_rules:
            if not rule.enabled:
                continue
            
            if await self._match_routing_rule(rule, request_info):
                return rule.target_pool
        
        return None
    
    async def _match_routing_rule(self, rule: RoutingRule, request_info: Dict[str, Any]) -> bool:
        """Check if request matches routing rule."""
        conditions = rule.conditions
        
        # Path matching
        if 'path' in conditions:
            path_pattern = conditions['path']
            request_path = request_info.get('path', '')
            
            if isinstance(path_pattern, str):
                if path_pattern.startswith('/'):
                    if not request_path.startswith(path_pattern):
                        return False
                else:
                    import re
                    if not re.match(path_pattern, request_path):
                        return False
        
        # Method matching
        if 'method' in conditions:
            allowed_methods = conditions['method']
            request_method = request_info.get('method', 'GET')
            
            if isinstance(allowed_methods, str):
                allowed_methods = [allowed_methods]
            
            if request_method not in allowed_methods:
                return False
        
        # Header matching
        if 'headers' in conditions:
            header_conditions = conditions['headers']
            request_headers = request_info.get('headers', {})
            
            for header_name, expected_value in header_conditions.items():
                actual_value = request_headers.get(header_name)
                if actual_value != expected_value:
                    return False
        
        # Query parameter matching
        if 'query' in conditions:
            query_conditions = conditions['query']
            request_query = request_info.get('query', {})
            
            for param_name, expected_value in query_conditions.items():
                actual_value = request_query.get(param_name)
                if actual_value != expected_value:
                    return False
        
        # Host matching
        if 'host' in conditions:
            expected_host = conditions['host']
            request_host = request_info.get('host', '')
            
            if request_host != expected_host:
                return False
        
        return True
    
    async def _forward_request(self, backend_server: BackendServer, request_info: Dict[str, Any]) -> Dict[str, Any]:
        """Forward request to backend server."""
        # In a real implementation, this would make an HTTP request to the backend
        # For now, we'll simulate the response
        
        # Simulate network delay
        await asyncio.sleep(random.uniform(0.01, 0.1))
        
        # Simulate response
        return {
            'status_code': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': {'message': 'Response from backend', 'server': backend_server.id},
            'bytes_sent': 1024
        }
    
    async def _record_request_metrics(self, request_info: Dict[str, Any], backend_server: BackendServer, response: Dict[str, Any], response_time: float):
        """Record request metrics."""
        metrics = RequestMetrics(
            timestamp=datetime.utcnow(),
            client_ip=request_info.get('client_ip', ''),
            method=request_info.get('method', 'GET'),
            path=request_info.get('path', '/'),
            backend_server=backend_server.id,
            response_time=response_time,
            status_code=response.get('status_code', 200),
            bytes_sent=response.get('bytes_sent', 0),
            bytes_received=request_info.get('content_length', 0),
            user_agent=request_info.get('headers', {}).get('User-Agent'),
            referer=request_info.get('headers', {}).get('Referer'),
            session_id=request_info.get('session_id')
        )
        
        self.request_metrics.append(metrics)
        
        # Send metrics to collector
        if self.metrics_collector:
            self.metrics_collector.record_histogram('load_balancer.request.response_time', response_time)
            self.metrics_collector.increment_counter(f'load_balancer.request.status.{response.get("status_code", 200)}')
            self.metrics_collector.increment_counter(f'load_balancer.backend.{backend_server.id}.requests')
    
    async def _health_check_loop(self):
        """Background health check loop."""
        while True:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                
                for lb_config in self.load_balancers.values():
                    for pool in lb_config.server_pools.values():
                        for server in pool.servers:
                            await self._perform_health_check(server, pool.health_check_config)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
    
    async def _perform_health_check(self, server: BackendServer, health_config: Dict[str, Any]):
        """Perform health check on server."""
        try:
            # Default health check configuration
            check_path = health_config.get('path', '/health')
            timeout = health_config.get('timeout', 5)
            expected_status = health_config.get('expected_status', 200)
            
            # Perform HTTP health check
            url = f"{server.url}{check_path}"
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
                async with session.get(url) as response:
                    if response.status == expected_status:
                        server.health_status = HealthStatus.HEALTHY
                        # Update success rate
                        server.success_rate = min(100.0, server.success_rate + 1.0)
                    else:
                        server.health_status = HealthStatus.UNHEALTHY
                        server.success_rate = max(0.0, server.success_rate - 5.0)
            
            server.last_health_check = datetime.utcnow()
            self.stats['health_checks_performed'] += 1
            
        except Exception as e:
            logger.warning(f"Health check failed for server {server.id}: {e}")
            server.health_status = HealthStatus.UNHEALTHY
            server.success_rate = max(0.0, server.success_rate - 10.0)
            server.last_health_check = datetime.utcnow()
    
    async def _metrics_collection_loop(self):
        """Background metrics collection loop."""
        while True:
            try:
                await asyncio.sleep(60)  # Collect every minute
                
                # Collect and send metrics
                for lb_config in self.load_balancers.values():
                    await self._collect_load_balancer_metrics(lb_config)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection loop: {e}")
    
    async def _collect_load_balancer_metrics(self, lb_config: LoadBalancerConfig):
        """Collect metrics for load balancer."""
        if not self.metrics_collector:
            return
        
        # Collect server pool metrics
        for pool in lb_config.server_pools.values():
            healthy_servers = sum(1 for s in pool.servers if s.is_healthy)
            total_servers = len(pool.servers)
            total_connections = sum(s.current_connections for s in pool.servers)
            avg_response_time = sum(s.response_time for s in pool.servers) / len(pool.servers) if pool.servers else 0
            
            self.metrics_collector.record_gauge(f'load_balancer.pool.{pool.id}.healthy_servers', healthy_servers)
            self.metrics_collector.record_gauge(f'load_balancer.pool.{pool.id}.total_servers', total_servers)
            self.metrics_collector.record_gauge(f'load_balancer.pool.{pool.id}.total_connections', total_connections)
            self.metrics_collector.record_gauge(f'load_balancer.pool.{pool.id}.avg_response_time', avg_response_time)
    
    async def _auto_scaling_loop(self):
        """Background auto-scaling loop."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                
                for lb_id, auto_config in self.auto_scaling_configs.items():
                    if auto_config.enabled:
                        await self._check_auto_scaling(lb_id, auto_config)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in auto-scaling loop: {e}")
    
    async def _check_auto_scaling(self, lb_id: str, auto_config: AutoScalingConfig):
        """Check and perform auto-scaling."""
        lb_config = self.load_balancers.get(lb_id)
        if not lb_config:
            return
        
        for pool in lb_config.server_pools.values():
            # Calculate current metrics
            healthy_servers = [s for s in pool.servers if s.is_healthy]
            if not healthy_servers:
                continue
            
            avg_connections = sum(s.current_connections for s in healthy_servers) / len(healthy_servers)
            max_connections = max(s.current_connections for s in healthy_servers)
            
            # Check scale up conditions
            should_scale_up = (
                len(healthy_servers) < auto_config.max_servers and
                (avg_connections > auto_config.target_connections_per_server or
                 max_connections / healthy_servers[0].max_connections * 100 > auto_config.scale_up_threshold)
            )
            
            # Check scale down conditions
            should_scale_down = (
                len(healthy_servers) > auto_config.min_servers and
                avg_connections < auto_config.target_connections_per_server * 0.5 and
                max_connections / healthy_servers[0].max_connections * 100 < auto_config.scale_down_threshold
            )
            
            if should_scale_up:
                await self._scale_up_pool(pool, auto_config)
            elif should_scale_down:
                await self._scale_down_pool(pool, auto_config)
    
    async def _scale_up_pool(self, pool: ServerPool, auto_config: AutoScalingConfig):
        """Scale up server pool."""
        # In a real implementation, this would provision new servers
        logger.info(f"Auto-scaling up pool: {pool.id}")
        self.stats['auto_scaling_events'] += 1
    
    async def _scale_down_pool(self, pool: ServerPool, auto_config: AutoScalingConfig):
        """Scale down server pool."""
        # In a real implementation, this would decommission servers
        logger.info(f"Auto-scaling down pool: {pool.id}")
        self.stats['auto_scaling_events'] += 1
    
    def add_custom_algorithm(self, pool_id: str, algorithm: Callable):
        """Add custom load balancing algorithm.
        
        Args:
            pool_id: Server pool ID
            algorithm: Custom algorithm function
        """
        self.custom_algorithms[pool_id] = algorithm
        logger.info(f"Custom algorithm added for pool: {pool_id}")
    
    def get_load_balancer_statistics(self, lb_id: Optional[str] = None) -> Dict[str, Any]:
        """Get load balancer statistics."""
        if lb_id:
            # Load balancer-specific statistics
            lb_config = self.load_balancers.get(lb_id)
            if not lb_config:
                return {}
            
            total_servers = sum(len(pool.servers) for pool in lb_config.server_pools.values())
            healthy_servers = sum(len([s for s in pool.servers if s.is_healthy]) for pool in lb_config.server_pools.values())
            total_connections = sum(sum(s.current_connections for s in pool.servers) for pool in lb_config.server_pools.values())
            
            # Recent request metrics
            recent_requests = [m for m in self.request_metrics if m.timestamp > datetime.utcnow() - timedelta(hours=1)]
            avg_response_time = sum(m.response_time for m in recent_requests) / len(recent_requests) if recent_requests else 0
            
            return {
                'load_balancer_id': lb_id,
                'name': lb_config.name,
                'protocol': lb_config.protocol.value,
                'server_pools': len(lb_config.server_pools),
                'total_servers': total_servers,
                'healthy_servers': healthy_servers,
                'total_connections': total_connections,
                'routing_rules': len(lb_config.routing_rules),
                'recent_requests': len(recent_requests),
                'avg_response_time': avg_response_time,
                'created_at': lb_config.created_at.isoformat() if lb_config.created_at else None
            }
        else:
            # Global statistics
            return {
                'total_load_balancers': len(self.load_balancers),
                'total_server_pools': self.stats['server_pools_created'],
                'total_backend_servers': self.stats['backend_servers_added'],
                'requests_processed': self.stats['requests_processed'],
                'health_checks_performed': self.stats['health_checks_performed'],
                'auto_scaling_events': self.stats['auto_scaling_events'],
                'ssl_terminations': self.stats['ssl_terminations'],
                'cache_hit_rate': (self.stats['cache_hits'] / (self.stats['cache_hits'] + self.stats['cache_misses']) * 100) if (self.stats['cache_hits'] + self.stats['cache_misses']) > 0 else 0,
                'load_balancers_by_protocol': {protocol.value: len([lb for lb in self.load_balancers.values() if lb.protocol == protocol]) for protocol in ProtocolType},
                'algorithms_used': {alg.value: sum(1 for lb in self.load_balancers.values() for pool in lb.server_pools.values() if pool.algorithm == alg) for alg in LoadBalancingAlgorithm}
            }
    
    def export_load_balancer_data(self, lb_id: Optional[str] = None) -> Dict[str, Any]:
        """Export load balancer data.
        
        Args:
            lb_id: Optional load balancer ID filter
            
        Returns:
            dict: Exported load balancer data
        """
        data = {
            'timestamp': datetime.utcnow().isoformat(),
            'statistics': self.get_load_balancer_statistics(lb_id),
            'load_balancers': [],
            'request_metrics': []
        }
        
        # Export load balancers
        for lb_config in self.load_balancers.values():
            if lb_id is None or lb_config.id == lb_id:
                lb_data = {
                    'id': lb_config.id,
                    'name': lb_config.name,
                    'listen_host': lb_config.listen_host,
                    'listen_port': lb_config.listen_port,
                    'protocol': lb_config.protocol.value,
                    'server_pools': {},
                    'routing_rules': [],
                    'ssl_config': lb_config.ssl_config,
                    'tags': lb_config.tags,
                    'created_at': lb_config.created_at.isoformat() if lb_config.created_at else None
                }
                
                # Export server pools
                for pool_id, pool in lb_config.server_pools.items():
                    pool_data = {
                        'id': pool.id,
                        'name': pool.name,
                        'algorithm': pool.algorithm.value,
                        'sticky_session': pool.sticky_session.value,
                        'servers': []
                    }
                    
                    # Export servers
                    for server in pool.servers:
                        server_data = {
                            'id': server.id,
                            'host': server.host,
                            'port': server.port,
                            'weight': server.weight,
                            'health_status': server.health_status.value,
                            'current_connections': server.current_connections,
                            'response_time': server.response_time,
                            'success_rate': server.success_rate,
                            'last_health_check': server.last_health_check.isoformat() if server.last_health_check else None
                        }
                        pool_data['servers'].append(server_data)
                    
                    lb_data['server_pools'][pool_id] = pool_data
                
                # Export routing rules
                for rule in lb_config.routing_rules:
                    rule_data = {
                        'id': rule.id,
                        'name': rule.name,
                        'priority': rule.priority,
                        'conditions': rule.conditions,
                        'target_pool': rule.target_pool,
                        'enabled': rule.enabled
                    }
                    lb_data['routing_rules'].append(rule_data)
                
                data['load_balancers'].append(lb_data)
        
        # Export recent request metrics
        recent_metrics = [m for m in self.request_metrics if m.timestamp > datetime.utcnow() - timedelta(hours=24)]
        for metrics in recent_metrics[-1000:]:  # Last 1000 requests
            metrics_data = {
                'timestamp': metrics.timestamp.isoformat(),
                'client_ip': metrics.client_ip,
                'method': metrics.method,
                'path': metrics.path,
                'backend_server': metrics.backend_server,
                'response_time': metrics.response_time,
                'status_code': metrics.status_code,
                'bytes_sent': metrics.bytes_sent
            }
            data['request_metrics'].append(metrics_data)
        
        return data
    
    def __del__(self):
        """Cleanup on destruction."""
        # Cancel background tasks
        for task in [self.health_check_task, self.metrics_task, self.auto_scaling_task]:
            if task and not task.done():
                task.cancel()
        
        # Clear sensitive data
        for lb_config in self.load_balancers.values():
            for pool in lb_config.server_pools.values():
                pool._session_store.clear()