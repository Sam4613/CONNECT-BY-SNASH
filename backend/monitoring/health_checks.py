#!/usr/bin/env python3
"""Health Check System for Connect by Snash Framework.

This module provides comprehensive health monitoring capabilities including
service health checks, dependency monitoring, circuit breaker patterns,
and automated recovery mechanisms.
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import aiohttp
import psutil
from collections import defaultdict, deque

# Internal imports
from ..core.database_manager import DatabaseManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class HealthStatus(Enum):
    """Health check status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"
    MAINTENANCE = "maintenance"


class CheckType(Enum):
    """Types of health checks."""
    HTTP = "http"
    DATABASE = "database"
    REDIS = "redis"
    FILESYSTEM = "filesystem"
    MEMORY = "memory"
    CPU = "cpu"
    DISK = "disk"
    NETWORK = "network"
    CUSTOM = "custom"
    DEPENDENCY = "dependency"
    SERVICE = "service"


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"      # Failing, requests blocked
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class HealthCheckResult:
    """Result of a health check."""
    check_name: str
    status: HealthStatus
    response_time: float
    timestamp: datetime
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthCheckConfig:
    """Configuration for a health check."""
    name: str
    check_type: CheckType
    enabled: bool = True
    interval: int = 30  # seconds
    timeout: int = 10   # seconds
    retries: int = 3
    retry_delay: float = 1.0  # seconds
    critical: bool = False  # If true, failure affects overall system health
    tags: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds
    success_threshold: int = 3  # successes needed to close circuit
    timeout: int = 30  # seconds


@dataclass
class CircuitBreaker:
    """Circuit breaker for health checks."""
    name: str
    config: CircuitBreakerConfig
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    state_changed_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class SystemHealth:
    """Overall system health status."""
    status: HealthStatus
    timestamp: datetime
    overall_score: int  # 0-100
    healthy_checks: int
    degraded_checks: int
    unhealthy_checks: int
    total_checks: int
    critical_failures: List[str]
    response_time_avg: float
    uptime_percentage: float
    details: Dict[str, Any] = field(default_factory=dict)


class HealthCheckSystem:
    """Comprehensive health check and monitoring system."""
    
    def __init__(self,
                 database_manager: Optional[DatabaseManager] = None,
                 check_interval: int = 30,
                 history_retention: int = 1000):
        """Initialize health check system.
        
        Args:
            database_manager: Database manager instance
            check_interval: Default check interval in seconds
            history_retention: Number of check results to retain
        """
        self.database_manager = database_manager
        self.check_interval = check_interval
        self.history_retention = history_retention
        
        # Health check state
        self.is_running = False
        self.check_tasks: Dict[str, asyncio.Task] = {}
        
        # Storage
        self.health_checks: Dict[str, HealthCheckConfig] = {}
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.check_results: Dict[str, deque] = defaultdict(lambda: deque(maxlen=history_retention))
        self.current_health: Optional[SystemHealth] = None
        
        # Statistics
        self.stats = {
            'total_checks_run': 0,
            'successful_checks': 0,
            'failed_checks': 0,
            'average_response_time': 0.0,
            'uptime_start': datetime.utcnow()
        }
        
        # Setup default health checks
        self._setup_default_checks()
        
        logger.info("HealthCheckSystem initialized")
    
    def _setup_default_checks(self):
        """Setup default system health checks."""
        # System resource checks
        self.add_health_check(HealthCheckConfig(
            name="system_memory",
            check_type=CheckType.MEMORY,
            interval=30,
            critical=True,
            config={
                'warning_threshold': 80,  # %
                'critical_threshold': 95  # %
            }
        ))
        
        self.add_health_check(HealthCheckConfig(
            name="system_cpu",
            check_type=CheckType.CPU,
            interval=30,
            critical=True,
            config={
                'warning_threshold': 80,  # %
                'critical_threshold': 95  # %
            }
        ))
        
        self.add_health_check(HealthCheckConfig(
            name="system_disk",
            check_type=CheckType.DISK,
            interval=60,
            critical=True,
            config={
                'warning_threshold': 85,  # %
                'critical_threshold': 95,  # %
                'path': '/'
            }
        ))
        
        # Database health check (if database manager available)
        if self.database_manager:
            self.add_health_check(HealthCheckConfig(
                name="database_connection",
                check_type=CheckType.DATABASE,
                interval=30,
                critical=True,
                config={
                    'query': 'SELECT 1',
                    'timeout': 5
                }
            ))
        
        # Filesystem checks
        self.add_health_check(HealthCheckConfig(
            name="filesystem_access",
            check_type=CheckType.FILESYSTEM,
            interval=60,
            critical=False,
            config={
                'paths': ['/tmp', './logs', './data'],
                'check_write': True
            }
        ))
    
    def add_health_check(self, config: HealthCheckConfig):
        """Add a new health check."""
        self.health_checks[config.name] = config
        
        # Create circuit breaker if needed
        if config.check_type in [CheckType.HTTP, CheckType.DATABASE, CheckType.DEPENDENCY]:
            self.circuit_breakers[config.name] = CircuitBreaker(
                name=config.name,
                config=CircuitBreakerConfig()
            )
        
        logger.info(f"Health check added: {config.name}")
    
    def remove_health_check(self, check_name: str):
        """Remove a health check."""
        if check_name in self.health_checks:
            del self.health_checks[check_name]
            
            # Stop check task if running
            if check_name in self.check_tasks:
                self.check_tasks[check_name].cancel()
                del self.check_tasks[check_name]
            
            # Remove circuit breaker
            if check_name in self.circuit_breakers:
                del self.circuit_breakers[check_name]
            
            # Clear history
            if check_name in self.check_results:
                del self.check_results[check_name]
            
            logger.info(f"Health check removed: {check_name}")
    
    async def start_health_checks(self):
        """Start all health check monitoring."""
        if self.is_running:
            logger.warning("Health checks already running")
            return
        
        self.is_running = True
        
        # Start individual check tasks
        for check_name, config in self.health_checks.items():
            if config.enabled:
                self.check_tasks[check_name] = asyncio.create_task(
                    self._run_health_check_loop(config)
                )
        
        # Start system health aggregation task
        self.check_tasks['_system_health'] = asyncio.create_task(
            self._system_health_loop()
        )
        
        logger.info("Health check system started")
    
    async def stop_health_checks(self):
        """Stop all health check monitoring."""
        if not self.is_running:
            return
        
        self.is_running = False
        
        # Cancel all check tasks
        for task in self.check_tasks.values():
            task.cancel()
        
        # Wait for tasks to complete
        if self.check_tasks:
            await asyncio.gather(*self.check_tasks.values(), return_exceptions=True)
        
        self.check_tasks.clear()
        logger.info("Health check system stopped")
    
    async def _run_health_check_loop(self, config: HealthCheckConfig):
        """Run a single health check in a loop."""
        while self.is_running:
            try:
                # Check circuit breaker
                if config.name in self.circuit_breakers:
                    circuit = self.circuit_breakers[config.name]
                    if circuit.state == CircuitState.OPEN:
                        # Check if we should try half-open
                        if (circuit.last_failure_time and 
                            datetime.utcnow() - circuit.last_failure_time > 
                            timedelta(seconds=circuit.config.recovery_timeout)):
                            circuit.state = CircuitState.HALF_OPEN
                            circuit.state_changed_at = datetime.utcnow()
                            logger.info(f"Circuit breaker {config.name} moved to HALF_OPEN")
                        else:
                            # Skip check while circuit is open
                            await asyncio.sleep(config.interval)
                            continue
                
                # Run the health check
                result = await self._execute_health_check(config)
                
                # Update circuit breaker
                if config.name in self.circuit_breakers:
                    await self._update_circuit_breaker(config.name, result)
                
                # Store result
                self.check_results[config.name].append(result)
                
                # Update statistics
                self.stats['total_checks_run'] += 1
                if result.status == HealthStatus.HEALTHY:
                    self.stats['successful_checks'] += 1
                else:
                    self.stats['failed_checks'] += 1
                
                # Update average response time
                total_checks = self.stats['total_checks_run']
                current_avg = self.stats['average_response_time']
                self.stats['average_response_time'] = (
                    (current_avg * (total_checks - 1) + result.response_time) / total_checks
                )
                
                await asyncio.sleep(config.interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop for {config.name}: {e}")
                await asyncio.sleep(config.interval)
    
    async def _execute_health_check(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Execute a single health check."""
        start_time = time.time()
        
        try:
            # Execute check based on type
            if config.check_type == CheckType.HTTP:
                result = await self._check_http(config)
            elif config.check_type == CheckType.DATABASE:
                result = await self._check_database(config)
            elif config.check_type == CheckType.MEMORY:
                result = await self._check_memory(config)
            elif config.check_type == CheckType.CPU:
                result = await self._check_cpu(config)
            elif config.check_type == CheckType.DISK:
                result = await self._check_disk(config)
            elif config.check_type == CheckType.FILESYSTEM:
                result = await self._check_filesystem(config)
            elif config.check_type == CheckType.CUSTOM:
                result = await self._check_custom(config)
            else:
                result = HealthCheckResult(
                    check_name=config.name,
                    status=HealthStatus.UNKNOWN,
                    response_time=0,
                    timestamp=datetime.utcnow(),
                    error=f"Unsupported check type: {config.check_type}"
                )
            
            result.response_time = time.time() - start_time
            return result
            
        except Exception as e:
            return HealthCheckResult(
                check_name=config.name,
                status=HealthStatus.UNHEALTHY,
                response_time=time.time() - start_time,
                timestamp=datetime.utcnow(),
                error=str(e)
            )
    
    async def _check_http(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform HTTP health check."""
        url = config.config.get('url')
        method = config.config.get('method', 'GET')
        expected_status = config.config.get('expected_status', 200)
        expected_content = config.config.get('expected_content')
        headers = config.config.get('headers', {})
        
        if not url:
            raise ValueError("HTTP check requires 'url' in config")
        
        timeout = aiohttp.ClientTimeout(total=config.timeout)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.request(method, url, headers=headers) as response:
                response_text = await response.text()
                
                # Check status code
                if response.status != expected_status:
                    return HealthCheckResult(
                        check_name=config.name,
                        status=HealthStatus.UNHEALTHY,
                        response_time=0,
                        timestamp=datetime.utcnow(),
                        message=f"HTTP {response.status} != {expected_status}",
                        details={
                            'status_code': response.status,
                            'expected_status': expected_status,
                            'response_size': len(response_text)
                        }
                    )
                
                # Check content if specified
                if expected_content and expected_content not in response_text:
                    return HealthCheckResult(
                        check_name=config.name,
                        status=HealthStatus.DEGRADED,
                        response_time=0,
                        timestamp=datetime.utcnow(),
                        message="Expected content not found in response",
                        details={
                            'expected_content': expected_content,
                            'response_size': len(response_text)
                        }
                    )
                
                return HealthCheckResult(
                    check_name=config.name,
                    status=HealthStatus.HEALTHY,
                    response_time=0,
                    timestamp=datetime.utcnow(),
                    message="HTTP check successful",
                    details={
                        'status_code': response.status,
                        'response_size': len(response_text)
                    }
                )
    
    async def _check_database(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform database health check."""
        if not self.database_manager:
            raise ValueError("Database check requires database_manager")
        
        query = config.config.get('query', 'SELECT 1')
        
        try:
            # Execute test query
            async with self.database_manager.get_connection() as conn:
                result = await conn.execute(query)
                
                return HealthCheckResult(
                    check_name=config.name,
                    status=HealthStatus.HEALTHY,
                    response_time=0,
                    timestamp=datetime.utcnow(),
                    message="Database connection successful",
                    details={
                        'query': query,
                        'result_count': len(result) if result else 0
                    }
                )
                
        except Exception as e:
            return HealthCheckResult(
                check_name=config.name,
                status=HealthStatus.UNHEALTHY,
                response_time=0,
                timestamp=datetime.utcnow(),
                message="Database connection failed",
                error=str(e)
            )
    
    async def _check_memory(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform memory usage health check."""
        warning_threshold = config.config.get('warning_threshold', 80)
        critical_threshold = config.config.get('critical_threshold', 95)
        
        memory = psutil.virtual_memory()
        usage_percent = memory.percent
        
        if usage_percent >= critical_threshold:
            status = HealthStatus.UNHEALTHY
            message = f"Memory usage critical: {usage_percent:.1f}%"
        elif usage_percent >= warning_threshold:
            status = HealthStatus.DEGRADED
            message = f"Memory usage high: {usage_percent:.1f}%"
        else:
            status = HealthStatus.HEALTHY
            message = f"Memory usage normal: {usage_percent:.1f}%"
        
        return HealthCheckResult(
            check_name=config.name,
            status=status,
            response_time=0,
            timestamp=datetime.utcnow(),
            message=message,
            details={
                'usage_percent': usage_percent,
                'total_gb': round(memory.total / (1024**3), 2),
                'available_gb': round(memory.available / (1024**3), 2),
                'used_gb': round(memory.used / (1024**3), 2)
            }
        )
    
    async def _check_cpu(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform CPU usage health check."""
        warning_threshold = config.config.get('warning_threshold', 80)
        critical_threshold = config.config.get('critical_threshold', 95)
        
        # Get CPU usage over a short interval
        cpu_percent = psutil.cpu_percent(interval=1)
        
        if cpu_percent >= critical_threshold:
            status = HealthStatus.UNHEALTHY
            message = f"CPU usage critical: {cpu_percent:.1f}%"
        elif cpu_percent >= warning_threshold:
            status = HealthStatus.DEGRADED
            message = f"CPU usage high: {cpu_percent:.1f}%"
        else:
            status = HealthStatus.HEALTHY
            message = f"CPU usage normal: {cpu_percent:.1f}%"
        
        return HealthCheckResult(
            check_name=config.name,
            status=status,
            response_time=0,
            timestamp=datetime.utcnow(),
            message=message,
            details={
                'usage_percent': cpu_percent,
                'cpu_count': psutil.cpu_count(),
                'load_average': psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            }
        )
    
    async def _check_disk(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform disk usage health check."""
        warning_threshold = config.config.get('warning_threshold', 85)
        critical_threshold = config.config.get('critical_threshold', 95)
        path = config.config.get('path', '/')
        
        try:
            disk = psutil.disk_usage(path)
            usage_percent = (disk.used / disk.total) * 100
            
            if usage_percent >= critical_threshold:
                status = HealthStatus.UNHEALTHY
                message = f"Disk usage critical: {usage_percent:.1f}%"
            elif usage_percent >= warning_threshold:
                status = HealthStatus.DEGRADED
                message = f"Disk usage high: {usage_percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Disk usage normal: {usage_percent:.1f}%"
            
            return HealthCheckResult(
                check_name=config.name,
                status=status,
                response_time=0,
                timestamp=datetime.utcnow(),
                message=message,
                details={
                    'path': path,
                    'usage_percent': usage_percent,
                    'total_gb': round(disk.total / (1024**3), 2),
                    'free_gb': round(disk.free / (1024**3), 2),
                    'used_gb': round(disk.used / (1024**3), 2)
                }
            )
            
        except Exception as e:
            return HealthCheckResult(
                check_name=config.name,
                status=HealthStatus.UNHEALTHY,
                response_time=0,
                timestamp=datetime.utcnow(),
                message=f"Disk check failed for {path}",
                error=str(e)
            )
    
    async def _check_filesystem(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform filesystem access health check."""
        paths = config.config.get('paths', ['/tmp'])
        check_write = config.config.get('check_write', False)
        
        results = []
        overall_status = HealthStatus.HEALTHY
        
        for path in paths:
            try:
                path_obj = Path(path)
                
                # Check if path exists and is accessible
                if not path_obj.exists():
                    results.append(f"{path}: does not exist")
                    overall_status = HealthStatus.DEGRADED
                    continue
                
                # Check read access
                if not path_obj.is_dir():
                    results.append(f"{path}: not a directory")
                    overall_status = HealthStatus.DEGRADED
                    continue
                
                # Try to list directory
                list(path_obj.iterdir())
                results.append(f"{path}: read OK")
                
                # Check write access if requested
                if check_write:
                    test_file = path_obj / f"health_check_{int(time.time())}.tmp"
                    try:
                        test_file.write_text("health check")
                        test_file.unlink()
                        results.append(f"{path}: write OK")
                    except Exception as e:
                        results.append(f"{path}: write failed - {e}")
                        overall_status = HealthStatus.DEGRADED
                
            except Exception as e:
                results.append(f"{path}: error - {e}")
                overall_status = HealthStatus.UNHEALTHY
        
        return HealthCheckResult(
            check_name=config.name,
            status=overall_status,
            response_time=0,
            timestamp=datetime.utcnow(),
            message="; ".join(results),
            details={
                'paths_checked': paths,
                'check_write': check_write,
                'results': results
            }
        )
    
    async def _check_custom(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Perform custom health check using provided function."""
        check_function = config.config.get('function')
        
        if not check_function or not callable(check_function):
            raise ValueError("Custom check requires callable 'function' in config")
        
        try:
            # Call custom function
            if asyncio.iscoroutinefunction(check_function):
                result = await check_function(config)
            else:
                result = check_function(config)
            
            # Ensure result is HealthCheckResult
            if not isinstance(result, HealthCheckResult):
                raise ValueError("Custom check function must return HealthCheckResult")
            
            return result
            
        except Exception as e:
            return HealthCheckResult(
                check_name=config.name,
                status=HealthStatus.UNHEALTHY,
                response_time=0,
                timestamp=datetime.utcnow(),
                message="Custom check failed",
                error=str(e)
            )
    
    async def _update_circuit_breaker(self, check_name: str, result: HealthCheckResult):
        """Update circuit breaker state based on check result."""
        circuit = self.circuit_breakers.get(check_name)
        if not circuit:
            return
        
        if result.status == HealthStatus.HEALTHY:
            circuit.success_count += 1
            circuit.failure_count = 0
            circuit.last_success_time = datetime.utcnow()
            
            # Close circuit if enough successes in half-open state
            if (circuit.state == CircuitState.HALF_OPEN and 
                circuit.success_count >= circuit.config.success_threshold):
                circuit.state = CircuitState.CLOSED
                circuit.state_changed_at = datetime.utcnow()
                circuit.success_count = 0
                logger.info(f"Circuit breaker {check_name} CLOSED")
        
        else:
            circuit.failure_count += 1
            circuit.success_count = 0
            circuit.last_failure_time = datetime.utcnow()
            
            # Open circuit if too many failures
            if (circuit.state == CircuitState.CLOSED and 
                circuit.failure_count >= circuit.config.failure_threshold):
                circuit.state = CircuitState.OPEN
                circuit.state_changed_at = datetime.utcnow()
                logger.warning(f"Circuit breaker {check_name} OPENED")
            
            # Return to open if failure in half-open state
            elif circuit.state == CircuitState.HALF_OPEN:
                circuit.state = CircuitState.OPEN
                circuit.state_changed_at = datetime.utcnow()
                logger.warning(f"Circuit breaker {check_name} returned to OPEN")
    
    async def _system_health_loop(self):
        """Calculate and update overall system health."""
        while self.is_running:
            try:
                await self._calculate_system_health()
                await asyncio.sleep(30)  # Update every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in system health loop: {e}")
                await asyncio.sleep(30)
    
    async def _calculate_system_health(self):
        """Calculate overall system health status."""
        if not self.check_results:
            return
        
        timestamp = datetime.utcnow()
        healthy_checks = 0
        degraded_checks = 0
        unhealthy_checks = 0
        total_checks = 0
        critical_failures = []
        response_times = []
        
        # Analyze latest results for each check
        for check_name, results in self.check_results.items():
            if not results:
                continue
            
            latest_result = results[-1]
            total_checks += 1
            response_times.append(latest_result.response_time)
            
            if latest_result.status == HealthStatus.HEALTHY:
                healthy_checks += 1
            elif latest_result.status == HealthStatus.DEGRADED:
                degraded_checks += 1
            else:
                unhealthy_checks += 1
                
                # Check if this is a critical failure
                check_config = self.health_checks.get(check_name)
                if check_config and check_config.critical:
                    critical_failures.append(check_name)
        
        # Calculate overall status
        if critical_failures:
            overall_status = HealthStatus.UNHEALTHY
        elif unhealthy_checks > 0:
            overall_status = HealthStatus.DEGRADED
        elif degraded_checks > 0:
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY
        
        # Calculate health score (0-100)
        if total_checks == 0:
            health_score = 0
        else:
            health_score = int((healthy_checks / total_checks) * 100)
            
            # Penalize for critical failures
            if critical_failures:
                health_score = min(health_score, 25)
        
        # Calculate average response time
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        
        # Calculate uptime percentage
        uptime_duration = datetime.utcnow() - self.stats['uptime_start']
        total_seconds = uptime_duration.total_seconds()
        
        # Simple uptime calculation based on successful checks
        if self.stats['total_checks_run'] > 0:
            uptime_percentage = (self.stats['successful_checks'] / self.stats['total_checks_run']) * 100
        else:
            uptime_percentage = 100.0
        
        # Create system health object
        self.current_health = SystemHealth(
            status=overall_status,
            timestamp=timestamp,
            overall_score=health_score,
            healthy_checks=healthy_checks,
            degraded_checks=degraded_checks,
            unhealthy_checks=unhealthy_checks,
            total_checks=total_checks,
            critical_failures=critical_failures,
            response_time_avg=avg_response_time,
            uptime_percentage=uptime_percentage,
            details={
                'circuit_breakers': {
                    name: {
                        'state': cb.state.value,
                        'failure_count': cb.failure_count,
                        'success_count': cb.success_count
                    }
                    for name, cb in self.circuit_breakers.items()
                },
                'statistics': self.stats.copy()
            }
        )
    
    # Public API methods
    
    def get_system_health(self) -> Optional[SystemHealth]:
        """Get current system health status."""
        return self.current_health
    
    def get_check_results(self, check_name: str, limit: int = 100) -> List[HealthCheckResult]:
        """Get recent results for a specific health check."""
        results = self.check_results.get(check_name, deque())
        return list(results)[-limit:]
    
    def get_all_check_results(self, limit: int = 10) -> Dict[str, List[HealthCheckResult]]:
        """Get recent results for all health checks."""
        return {
            check_name: list(results)[-limit:]
            for check_name, results in self.check_results.items()
        }
    
    def get_health_check_config(self, check_name: str) -> Optional[HealthCheckConfig]:
        """Get configuration for a specific health check."""
        return self.health_checks.get(check_name)
    
    def get_all_health_checks(self) -> Dict[str, HealthCheckConfig]:
        """Get all health check configurations."""
        return self.health_checks.copy()
    
    def get_circuit_breaker_status(self, check_name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker status for a specific check."""
        return self.circuit_breakers.get(check_name)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get health check system statistics."""
        stats = self.stats.copy()
        stats['uptime_duration'] = str(datetime.utcnow() - stats['uptime_start'])
        return stats
    
    async def run_check_now(self, check_name: str) -> HealthCheckResult:
        """Run a specific health check immediately."""
        config = self.health_checks.get(check_name)
        if not config:
            raise ValueError(f"Health check not found: {check_name}")
        
        result = await self._execute_health_check(config)
        self.check_results[check_name].append(result)
        
        # Update circuit breaker
        if check_name in self.circuit_breakers:
            await self._update_circuit_breaker(check_name, result)
        
        return result
    
    async def export_health_data(self, format_type: str = 'json') -> str:
        """Export health check data in specified format."""
        try:
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'system_health': {
                    'status': self.current_health.status.value if self.current_health else 'unknown',
                    'overall_score': self.current_health.overall_score if self.current_health else 0,
                    'healthy_checks': self.current_health.healthy_checks if self.current_health else 0,
                    'degraded_checks': self.current_health.degraded_checks if self.current_health else 0,
                    'unhealthy_checks': self.current_health.unhealthy_checks if self.current_health else 0,
                    'total_checks': self.current_health.total_checks if self.current_health else 0,
                    'critical_failures': self.current_health.critical_failures if self.current_health else [],
                    'uptime_percentage': self.current_health.uptime_percentage if self.current_health else 0
                },
                'health_checks': {
                    name: {
                        'name': config.name,
                        'check_type': config.check_type.value,
                        'enabled': config.enabled,
                        'interval': config.interval,
                        'critical': config.critical,
                        'tags': config.tags
                    }
                    for name, config in self.health_checks.items()
                },
                'recent_results': {
                    check_name: [{
                        'status': result.status.value,
                        'response_time': result.response_time,
                        'timestamp': result.timestamp.isoformat(),
                        'message': result.message,
                        'error': result.error
                    } for result in list(results)[-10:]]  # Last 10 results
                    for check_name, results in self.check_results.items()
                },
                'circuit_breakers': {
                    name: {
                        'state': cb.state.value,
                        'failure_count': cb.failure_count,
                        'success_count': cb.success_count,
                        'last_failure_time': cb.last_failure_time.isoformat() if cb.last_failure_time else None,
                        'last_success_time': cb.last_success_time.isoformat() if cb.last_success_time else None
                    }
                    for name, cb in self.circuit_breakers.items()
                },
                'statistics': self.get_statistics()
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting health data: {e}")
            return json.dumps({'error': str(e)}, indent=2)
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start_health_checks()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop_health_checks()