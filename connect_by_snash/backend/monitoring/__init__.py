# Connect by Snash - Performance Monitoring & Analytics
# System Performance Tracking and Optimization

"""
Performance Monitoring Module

This module provides comprehensive performance monitoring capabilities including:

- Real-time system metrics collection
- Resource usage tracking (CPU, Memory, Disk, Network)
- Application performance monitoring (APM)
- Custom metrics and KPIs
- Alert management and notifications
- Performance analytics and reporting
- Bottleneck detection and optimization suggestions
- Distributed tracing and profiling
- Health checks and status monitoring
- Performance benchmarking and testing
"""

import logging
import asyncio
import time
import psutil
import threading
from typing import Dict, Any, Optional, List, Callable, Union, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
from collections import defaultdict, deque
import json
import statistics
import uuid
import gc
import tracemalloc
from contextlib import contextmanager
import functools
import inspect

logger = logging.getLogger(__name__)

class MetricType(Enum):
    """Metric type enumeration"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"
    RATE = "rate"
    PERCENTAGE = "percentage"

class AlertSeverity(Enum):
    """Alert severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class AlertStatus(Enum):
    """Alert status enumeration"""
    ACTIVE = "active"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"
    SUPPRESSED = "suppressed"

class HealthStatus(Enum):
    """Health status enumeration"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

class ResourceType(Enum):
    """Resource type enumeration"""
    CPU = "cpu"
    MEMORY = "memory"
    DISK = "disk"
    NETWORK = "network"
    DATABASE = "database"
    CACHE = "cache"
    QUEUE = "queue"
    API = "api"

@dataclass
class MetricValue:
    """Metric value data structure"""
    value: Union[int, float]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Metric:
    """Metric definition and data"""
    name: str
    metric_type: MetricType
    description: str = ""
    unit: str = ""
    tags: Dict[str, str] = field(default_factory=dict)
    values: deque = field(default_factory=lambda: deque(maxlen=1000))
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def add_value(self, value: Union[int, float], tags: Dict[str, str] = None, metadata: Dict[str, Any] = None):
        """Add metric value"""
        metric_value = MetricValue(
            value=value,
            tags=tags or {},
            metadata=metadata or {}
        )
        self.values.append(metric_value)
    
    def get_latest_value(self) -> Optional[MetricValue]:
        """Get latest metric value"""
        return self.values[-1] if self.values else None
    
    def get_average(self, duration_minutes: int = 5) -> Optional[float]:
        """Get average value over duration"""
        cutoff_time = datetime.utcnow() - timedelta(minutes=duration_minutes)
        recent_values = [v.value for v in self.values if v.timestamp >= cutoff_time]
        return statistics.mean(recent_values) if recent_values else None
    
    def get_percentile(self, percentile: float, duration_minutes: int = 5) -> Optional[float]:
        """Get percentile value over duration"""
        cutoff_time = datetime.utcnow() - timedelta(minutes=duration_minutes)
        recent_values = [v.value for v in self.values if v.timestamp >= cutoff_time]
        if not recent_values:
            return None
        
        sorted_values = sorted(recent_values)
        index = int((percentile / 100) * len(sorted_values))
        return sorted_values[min(index, len(sorted_values) - 1)]

@dataclass
class SystemMetrics:
    """System resource metrics"""
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float
    memory_available_gb: float
    disk_usage_percent: float
    disk_free_gb: float
    network_bytes_sent: int
    network_bytes_recv: int
    load_average: Tuple[float, float, float]
    process_count: int
    thread_count: int
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class ApplicationMetrics:
    """Application-specific metrics"""
    request_count: int = 0
    response_time_avg: float = 0.0
    response_time_p95: float = 0.0
    response_time_p99: float = 0.0
    error_rate: float = 0.0
    active_connections: int = 0
    queue_size: int = 0
    cache_hit_rate: float = 0.0
    database_connections: int = 0
    memory_usage_mb: float = 0.0
    gc_collections: int = 0
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class AlertRule:
    """Alert rule configuration"""
    rule_id: str
    name: str
    metric_name: str
    condition: str  # e.g., "> 80", "< 0.95", "== 0"
    threshold: Union[int, float]
    severity: AlertSeverity
    duration_minutes: int = 5
    cooldown_minutes: int = 15
    enabled: bool = True
    tags: Dict[str, str] = field(default_factory=dict)
    notification_channels: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class Alert:
    """Alert instance"""
    alert_id: str
    rule_id: str
    metric_name: str
    current_value: Union[int, float]
    threshold: Union[int, float]
    severity: AlertSeverity
    status: AlertStatus
    message: str
    triggered_at: datetime
    resolved_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PerformanceProfile:
    """Performance profiling data"""
    profile_id: str
    function_name: str
    module_name: str
    execution_time: float
    memory_usage: int
    call_count: int
    cpu_time: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    stack_trace: Optional[str] = None
    arguments: Dict[str, Any] = field(default_factory=dict)

@dataclass
class HealthCheck:
    """Health check configuration and result"""
    check_id: str
    name: str
    check_function: Callable
    interval_seconds: int = 60
    timeout_seconds: int = 30
    enabled: bool = True
    last_check: Optional[datetime] = None
    last_status: HealthStatus = HealthStatus.UNKNOWN
    last_message: str = ""
    consecutive_failures: int = 0
    tags: Dict[str, str] = field(default_factory=dict)

class MetricsCollector:
    """Metrics collection and storage"""
    
    def __init__(self):
        self.metrics: Dict[str, Metric] = {}
        self.logger = logging.getLogger(f"{__name__}.MetricsCollector")
        self._lock = threading.RLock()
    
    def create_metric(self, name: str, metric_type: MetricType, description: str = "",
                     unit: str = "", tags: Dict[str, str] = None) -> Metric:
        """Create new metric"""
        with self._lock:
            if name in self.metrics:
                return self.metrics[name]
            
            metric = Metric(
                name=name,
                metric_type=metric_type,
                description=description,
                unit=unit,
                tags=tags or {}
            )
            
            self.metrics[name] = metric
            self.logger.debug(f"Created metric: {name} ({metric_type.value})")
            return metric
    
    def record_value(self, metric_name: str, value: Union[int, float],
                    tags: Dict[str, str] = None, metadata: Dict[str, Any] = None):
        """Record metric value"""
        with self._lock:
            if metric_name not in self.metrics:
                # Auto-create gauge metric
                self.create_metric(metric_name, MetricType.GAUGE)
            
            self.metrics[metric_name].add_value(value, tags, metadata)
    
    def increment_counter(self, metric_name: str, value: Union[int, float] = 1,
                         tags: Dict[str, str] = None):
        """Increment counter metric"""
        with self._lock:
            if metric_name not in self.metrics:
                self.create_metric(metric_name, MetricType.COUNTER)
            
            metric = self.metrics[metric_name]
            current_value = metric.get_latest_value()
            new_value = (current_value.value if current_value else 0) + value
            metric.add_value(new_value, tags)
    
    def set_gauge(self, metric_name: str, value: Union[int, float],
                 tags: Dict[str, str] = None):
        """Set gauge metric value"""
        self.record_value(metric_name, value, tags)
    
    def record_timer(self, metric_name: str, duration: float,
                    tags: Dict[str, str] = None):
        """Record timer metric"""
        with self._lock:
            if metric_name not in self.metrics:
                self.create_metric(metric_name, MetricType.TIMER, unit="seconds")
            
            self.metrics[metric_name].add_value(duration, tags)
    
    def get_metric(self, metric_name: str) -> Optional[Metric]:
        """Get metric by name"""
        with self._lock:
            return self.metrics.get(metric_name)
    
    def get_all_metrics(self) -> Dict[str, Metric]:
        """Get all metrics"""
        with self._lock:
            return self.metrics.copy()
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get metrics summary"""
        with self._lock:
            summary = {}
            
            for name, metric in self.metrics.items():
                latest_value = metric.get_latest_value()
                avg_value = metric.get_average()
                
                summary[name] = {
                    "type": metric.metric_type.value,
                    "description": metric.description,
                    "unit": metric.unit,
                    "latest_value": latest_value.value if latest_value else None,
                    "latest_timestamp": latest_value.timestamp.isoformat() if latest_value else None,
                    "average_5min": avg_value,
                    "data_points": len(metric.values),
                    "tags": metric.tags
                }
            
            return summary

class SystemMonitor:
    """System resource monitoring"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.logger = logging.getLogger(f"{__name__}.SystemMonitor")
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._last_network_stats = None
    
    async def start_monitoring(self, interval_seconds: int = 30):
        """Start system monitoring"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval_seconds))
        self.logger.info(f"Started system monitoring (interval: {interval_seconds}s)")
    
    async def stop_monitoring(self):
        """Stop system monitoring"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Stopped system monitoring")
    
    async def _monitor_loop(self, interval_seconds: int):
        """Main monitoring loop"""
        while self._monitoring:
            try:
                await self._collect_system_metrics()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"System monitoring error: {str(e)}")
                await asyncio.sleep(interval_seconds)
    
    async def _collect_system_metrics(self):
        """Collect system metrics"""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            self.metrics_collector.set_gauge("system.cpu.percent", cpu_percent)
            
            # Memory metrics
            memory = psutil.virtual_memory()
            self.metrics_collector.set_gauge("system.memory.percent", memory.percent)
            self.metrics_collector.set_gauge("system.memory.used_gb", memory.used / (1024**3))
            self.metrics_collector.set_gauge("system.memory.available_gb", memory.available / (1024**3))
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            self.metrics_collector.set_gauge("system.disk.percent", (disk.used / disk.total) * 100)
            self.metrics_collector.set_gauge("system.disk.free_gb", disk.free / (1024**3))
            
            # Network metrics
            network = psutil.net_io_counters()
            if self._last_network_stats:
                bytes_sent_delta = network.bytes_sent - self._last_network_stats.bytes_sent
                bytes_recv_delta = network.bytes_recv - self._last_network_stats.bytes_recv
                
                self.metrics_collector.set_gauge("system.network.bytes_sent_rate", bytes_sent_delta)
                self.metrics_collector.set_gauge("system.network.bytes_recv_rate", bytes_recv_delta)
            
            self._last_network_stats = network
            
            # Load average (Unix-like systems)
            try:
                load_avg = psutil.getloadavg()
                self.metrics_collector.set_gauge("system.load.1min", load_avg[0])
                self.metrics_collector.set_gauge("system.load.5min", load_avg[1])
                self.metrics_collector.set_gauge("system.load.15min", load_avg[2])
            except AttributeError:
                # Windows doesn't have load average
                pass
            
            # Process metrics
            process_count = len(psutil.pids())
            self.metrics_collector.set_gauge("system.processes.count", process_count)
            
            # Current process metrics
            current_process = psutil.Process()
            self.metrics_collector.set_gauge("process.memory.rss_mb", current_process.memory_info().rss / (1024**2))
            self.metrics_collector.set_gauge("process.memory.vms_mb", current_process.memory_info().vms / (1024**2))
            self.metrics_collector.set_gauge("process.cpu.percent", current_process.cpu_percent())
            self.metrics_collector.set_gauge("process.threads.count", current_process.num_threads())
            
        except Exception as e:
            self.logger.error(f"Failed to collect system metrics: {str(e)}")
    
    def get_current_system_metrics(self) -> SystemMetrics:
        """Get current system metrics snapshot"""
        try:
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            network = psutil.net_io_counters()
            
            try:
                load_avg = psutil.getloadavg()
            except AttributeError:
                load_avg = (0.0, 0.0, 0.0)
            
            return SystemMetrics(
                cpu_percent=psutil.cpu_percent(),
                memory_percent=memory.percent,
                memory_used_gb=memory.used / (1024**3),
                memory_available_gb=memory.available / (1024**3),
                disk_usage_percent=(disk.used / disk.total) * 100,
                disk_free_gb=disk.free / (1024**3),
                network_bytes_sent=network.bytes_sent,
                network_bytes_recv=network.bytes_recv,
                load_average=load_avg,
                process_count=len(psutil.pids()),
                thread_count=threading.active_count()
            )
        except Exception as e:
            self.logger.error(f"Failed to get system metrics: {str(e)}")
            raise e

class ApplicationMonitor:
    """Application performance monitoring"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.logger = logging.getLogger(f"{__name__}.ApplicationMonitor")
        self.request_times: deque = deque(maxlen=1000)
        self.error_count = 0
        self.total_requests = 0
        self._lock = threading.RLock()
    
    @contextmanager
    def measure_request(self, endpoint: str = "", method: str = ""):
        """Context manager to measure request performance"""
        start_time = time.time()
        tags = {"endpoint": endpoint, "method": method} if endpoint or method else {}
        
        try:
            yield
            # Success
            duration = time.time() - start_time
            with self._lock:
                self.request_times.append(duration)
                self.total_requests += 1
            
            self.metrics_collector.record_timer("app.request.duration", duration, tags)
            self.metrics_collector.increment_counter("app.request.count", tags=tags)
            
        except Exception as e:
            # Error
            duration = time.time() - start_time
            with self._lock:
                self.error_count += 1
                self.total_requests += 1
            
            error_tags = tags.copy()
            error_tags["error_type"] = type(e).__name__
            
            self.metrics_collector.record_timer("app.request.duration", duration, tags)
            self.metrics_collector.increment_counter("app.request.error", tags=error_tags)
            raise
    
    def record_custom_metric(self, name: str, value: Union[int, float], tags: Dict[str, str] = None):
        """Record custom application metric"""
        self.metrics_collector.record_value(f"app.{name}", value, tags)
    
    def get_application_metrics(self) -> ApplicationMetrics:
        """Get current application metrics"""
        with self._lock:
            if not self.request_times:
                return ApplicationMetrics()
            
            recent_times = list(self.request_times)
            avg_response_time = statistics.mean(recent_times)
            
            sorted_times = sorted(recent_times)
            p95_index = int(0.95 * len(sorted_times))
            p99_index = int(0.99 * len(sorted_times))
            
            p95_response_time = sorted_times[min(p95_index, len(sorted_times) - 1)]
            p99_response_time = sorted_times[min(p99_index, len(sorted_times) - 1)]
            
            error_rate = (self.error_count / self.total_requests * 100) if self.total_requests > 0 else 0
            
            # Get memory usage
            current_process = psutil.Process()
            memory_usage_mb = current_process.memory_info().rss / (1024**2)
            
            # Get GC stats
            gc_stats = gc.get_stats()
            gc_collections = sum(stat['collections'] for stat in gc_stats)
            
            return ApplicationMetrics(
                request_count=self.total_requests,
                response_time_avg=avg_response_time,
                response_time_p95=p95_response_time,
                response_time_p99=p99_response_time,
                error_rate=error_rate,
                memory_usage_mb=memory_usage_mb,
                gc_collections=gc_collections
            )

class AlertManager:
    """Alert management and notification"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.alert_rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: deque = deque(maxlen=1000)
        self.notification_handlers: List[Callable] = []
        self.logger = logging.getLogger(f"{__name__}.AlertManager")
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._lock = threading.RLock()
    
    def add_alert_rule(self, rule: AlertRule):
        """Add alert rule"""
        with self._lock:
            self.alert_rules[rule.rule_id] = rule
            self.logger.info(f"Added alert rule: {rule.name} ({rule.rule_id})")
    
    def remove_alert_rule(self, rule_id: str):
        """Remove alert rule"""
        with self._lock:
            if rule_id in self.alert_rules:
                del self.alert_rules[rule_id]
                self.logger.info(f"Removed alert rule: {rule_id}")
    
    def add_notification_handler(self, handler: Callable[[Alert], None]):
        """Add notification handler"""
        self.notification_handlers.append(handler)
        self.logger.info("Added notification handler")
    
    async def start_monitoring(self, check_interval_seconds: int = 60):
        """Start alert monitoring"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop(check_interval_seconds))
        self.logger.info(f"Started alert monitoring (interval: {check_interval_seconds}s)")
    
    async def stop_monitoring(self):
        """Stop alert monitoring"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Stopped alert monitoring")
    
    async def _monitor_loop(self, check_interval_seconds: int):
        """Alert monitoring loop"""
        while self._monitoring:
            try:
                await self._check_alert_rules()
                await asyncio.sleep(check_interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Alert monitoring error: {str(e)}")
                await asyncio.sleep(check_interval_seconds)
    
    async def _check_alert_rules(self):
        """Check all alert rules"""
        with self._lock:
            for rule in self.alert_rules.values():
                if not rule.enabled:
                    continue
                
                try:
                    await self._evaluate_rule(rule)
                except Exception as e:
                    self.logger.error(f"Failed to evaluate rule {rule.rule_id}: {str(e)}")
    
    async def _evaluate_rule(self, rule: AlertRule):
        """Evaluate single alert rule"""
        metric = self.metrics_collector.get_metric(rule.metric_name)
        if not metric:
            return
        
        # Get average value over duration
        avg_value = metric.get_average(rule.duration_minutes)
        if avg_value is None:
            return
        
        # Evaluate condition
        is_triggered = self._evaluate_condition(avg_value, rule.condition, rule.threshold)
        
        # Check if alert should be triggered or resolved
        existing_alert = self._get_active_alert_for_rule(rule.rule_id)
        
        if is_triggered and not existing_alert:
            # Trigger new alert
            alert = Alert(
                alert_id=str(uuid.uuid4()),
                rule_id=rule.rule_id,
                metric_name=rule.metric_name,
                current_value=avg_value,
                threshold=rule.threshold,
                severity=rule.severity,
                status=AlertStatus.ACTIVE,
                message=f"{rule.name}: {rule.metric_name} is {avg_value} (threshold: {rule.threshold})",
                triggered_at=datetime.utcnow(),
                tags=rule.tags
            )
            
            self.active_alerts[alert.alert_id] = alert
            self.alert_history.append(alert)
            
            # Send notifications
            await self._send_notifications(alert)
            
            self.logger.warning(f"Alert triggered: {alert.message}")
        
        elif not is_triggered and existing_alert:
            # Resolve alert
            existing_alert.status = AlertStatus.RESOLVED
            existing_alert.resolved_at = datetime.utcnow()
            
            del self.active_alerts[existing_alert.alert_id]
            
            # Send resolution notification
            await self._send_notifications(existing_alert)
            
            self.logger.info(f"Alert resolved: {existing_alert.message}")
    
    def _evaluate_condition(self, value: float, condition: str, threshold: Union[int, float]) -> bool:
        """Evaluate alert condition"""
        try:
            if condition.startswith(">="):
                return value >= threshold
            elif condition.startswith("<="):
                return value <= threshold
            elif condition.startswith(">"):
                return value > threshold
            elif condition.startswith("<"):
                return value < threshold
            elif condition.startswith("=="):
                return abs(value - threshold) < 0.001  # Float comparison
            elif condition.startswith("!="):
                return abs(value - threshold) >= 0.001
            else:
                return False
        except Exception:
            return False
    
    def _get_active_alert_for_rule(self, rule_id: str) -> Optional[Alert]:
        """Get active alert for rule"""
        for alert in self.active_alerts.values():
            if alert.rule_id == rule_id and alert.status == AlertStatus.ACTIVE:
                return alert
        return None
    
    async def _send_notifications(self, alert: Alert):
        """Send alert notifications"""
        for handler in self.notification_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(alert)
                else:
                    handler(alert)
            except Exception as e:
                self.logger.error(f"Notification handler failed: {str(e)}")
    
    def acknowledge_alert(self, alert_id: str, acknowledged_by: str = "system"):
        """Acknowledge alert"""
        with self._lock:
            if alert_id in self.active_alerts:
                alert = self.active_alerts[alert_id]
                alert.status = AlertStatus.ACKNOWLEDGED
                alert.acknowledged_at = datetime.utcnow()
                alert.acknowledged_by = acknowledged_by
                
                self.logger.info(f"Alert acknowledged: {alert_id} by {acknowledged_by}")
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        with self._lock:
            return list(self.active_alerts.values())
    
    def get_alert_history(self, limit: int = 100) -> List[Alert]:
        """Get alert history"""
        with self._lock:
            return list(self.alert_history)[-limit:]

class PerformanceProfiler:
    """Performance profiling and analysis"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.profiles: deque = deque(maxlen=1000)
        self.logger = logging.getLogger(f"{__name__}.PerformanceProfiler")
        self._profiling_enabled = False
        self._lock = threading.RLock()
    
    def enable_profiling(self):
        """Enable performance profiling"""
        self._profiling_enabled = True
        tracemalloc.start()
        self.logger.info("Performance profiling enabled")
    
    def disable_profiling(self):
        """Disable performance profiling"""
        self._profiling_enabled = False
        if tracemalloc.is_tracing():
            tracemalloc.stop()
        self.logger.info("Performance profiling disabled")
    
    def profile_function(self, func: Callable) -> Callable:
        """Decorator to profile function performance"""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not self._profiling_enabled:
                return func(*args, **kwargs)
            
            start_time = time.time()
            start_memory = 0
            
            if tracemalloc.is_tracing():
                current, peak = tracemalloc.get_traced_memory()
                start_memory = current
            
            try:
                result = func(*args, **kwargs)
                
                # Record successful execution
                end_time = time.time()
                execution_time = end_time - start_time
                
                end_memory = 0
                if tracemalloc.is_tracing():
                    current, peak = tracemalloc.get_traced_memory()
                    end_memory = current
                
                memory_usage = end_memory - start_memory
                
                profile = PerformanceProfile(
                    profile_id=str(uuid.uuid4()),
                    function_name=func.__name__,
                    module_name=func.__module__,
                    execution_time=execution_time,
                    memory_usage=memory_usage,
                    call_count=1,
                    cpu_time=execution_time,  # Simplified
                    arguments={k: str(v) for k, v in kwargs.items()}
                )
                
                with self._lock:
                    self.profiles.append(profile)
                
                # Record metrics
                tags = {"function": func.__name__, "module": func.__module__}
                self.metrics_collector.record_timer("profiler.execution_time", execution_time, tags)
                self.metrics_collector.record_value("profiler.memory_usage", memory_usage, tags)
                
                return result
                
            except Exception as e:
                # Record failed execution
                end_time = time.time()
                execution_time = end_time - start_time
                
                tags = {"function": func.__name__, "module": func.__module__, "error": type(e).__name__}
                self.metrics_collector.record_timer("profiler.execution_time", execution_time, tags)
                self.metrics_collector.increment_counter("profiler.errors", tags=tags)
                
                raise
        
        return wrapper
    
    @contextmanager
    def profile_block(self, block_name: str):
        """Context manager to profile code block"""
        if not self._profiling_enabled:
            yield
            return
        
        start_time = time.time()
        start_memory = 0
        
        if tracemalloc.is_tracing():
            current, peak = tracemalloc.get_traced_memory()
            start_memory = current
        
        try:
            yield
            
            # Record successful execution
            end_time = time.time()
            execution_time = end_time - start_time
            
            end_memory = 0
            if tracemalloc.is_tracing():
                current, peak = tracemalloc.get_traced_memory()
                end_memory = current
            
            memory_usage = end_memory - start_memory
            
            profile = PerformanceProfile(
                profile_id=str(uuid.uuid4()),
                function_name=block_name,
                module_name="__main__",
                execution_time=execution_time,
                memory_usage=memory_usage,
                call_count=1,
                cpu_time=execution_time
            )
            
            with self._lock:
                self.profiles.append(profile)
            
            # Record metrics
            tags = {"block": block_name}
            self.metrics_collector.record_timer("profiler.block_time", execution_time, tags)
            self.metrics_collector.record_value("profiler.block_memory", memory_usage, tags)
            
        except Exception as e:
            # Record failed execution
            end_time = time.time()
            execution_time = end_time - start_time
            
            tags = {"block": block_name, "error": type(e).__name__}
            self.metrics_collector.record_timer("profiler.block_time", execution_time, tags)
            self.metrics_collector.increment_counter("profiler.block_errors", tags=tags)
            
            raise
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance profiling summary"""
        with self._lock:
            if not self.profiles:
                return {}
            
            # Group by function
            function_stats = defaultdict(list)
            for profile in self.profiles:
                key = f"{profile.module_name}.{profile.function_name}"
                function_stats[key].append(profile)
            
            summary = {}
            for func_name, profiles in function_stats.items():
                execution_times = [p.execution_time for p in profiles]
                memory_usages = [p.memory_usage for p in profiles]
                
                summary[func_name] = {
                    "call_count": len(profiles),
                    "total_time": sum(execution_times),
                    "avg_time": statistics.mean(execution_times),
                    "min_time": min(execution_times),
                    "max_time": max(execution_times),
                    "total_memory": sum(memory_usages),
                    "avg_memory": statistics.mean(memory_usages) if memory_usages else 0,
                    "last_called": max(p.timestamp for p in profiles).isoformat()
                }
            
            return summary
    
    def get_slowest_functions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get slowest functions"""
        summary = self.get_performance_summary()
        
        # Sort by average execution time
        sorted_functions = sorted(
            summary.items(),
            key=lambda x: x[1]['avg_time'],
            reverse=True
        )
        
        return [
            {"function": func_name, **stats}
            for func_name, stats in sorted_functions[:limit]
        ]

class HealthChecker:
    """Health check management"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.health_checks: Dict[str, HealthCheck] = {}
        self.logger = logging.getLogger(f"{__name__}.HealthChecker")
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._lock = threading.RLock()
    
    def add_health_check(self, check: HealthCheck):
        """Add health check"""
        with self._lock:
            self.health_checks[check.check_id] = check
            self.logger.info(f"Added health check: {check.name} ({check.check_id})")
    
    def remove_health_check(self, check_id: str):
        """Remove health check"""
        with self._lock:
            if check_id in self.health_checks:
                del self.health_checks[check_id]
                self.logger.info(f"Removed health check: {check_id}")
    
    async def start_monitoring(self):
        """Start health check monitoring"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())
        self.logger.info("Started health check monitoring")
    
    async def stop_monitoring(self):
        """Stop health check monitoring"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Stopped health check monitoring")
    
    async def _monitor_loop(self):
        """Health check monitoring loop"""
        while self._monitoring:
            try:
                await self._run_health_checks()
                await asyncio.sleep(30)  # Check every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Health check monitoring error: {str(e)}")
                await asyncio.sleep(30)
    
    async def _run_health_checks(self):
        """Run all health checks"""
        with self._lock:
            checks_to_run = []
            now = datetime.utcnow()
            
            for check in self.health_checks.values():
                if not check.enabled:
                    continue
                
                if (not check.last_check or 
                    (now - check.last_check).total_seconds() >= check.interval_seconds):
                    checks_to_run.append(check)
        
        # Run checks concurrently
        if checks_to_run:
            await asyncio.gather(*[self._run_single_check(check) for check in checks_to_run])
    
    async def _run_single_check(self, check: HealthCheck):
        """Run single health check"""
        try:
            start_time = time.time()
            
            # Run check with timeout
            if asyncio.iscoroutinefunction(check.check_function):
                result = await asyncio.wait_for(
                    check.check_function(),
                    timeout=check.timeout_seconds
                )
            else:
                result = await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(None, check.check_function),
                    timeout=check.timeout_seconds
                )
            
            execution_time = time.time() - start_time
            
            # Update check status
            with self._lock:
                check.last_check = datetime.utcnow()
                check.last_status = HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY
                check.last_message = "Check passed" if result else "Check failed"
                check.consecutive_failures = 0 if result else check.consecutive_failures + 1
            
            # Record metrics
            tags = {"check_id": check.check_id, "check_name": check.name}
            self.metrics_collector.record_timer("health_check.duration", execution_time, tags)
            self.metrics_collector.set_gauge("health_check.status", 1 if result else 0, tags)
            
            if result:
                self.logger.debug(f"Health check passed: {check.name}")
            else:
                self.logger.warning(f"Health check failed: {check.name}")
        
        except asyncio.TimeoutError:
            with self._lock:
                check.last_check = datetime.utcnow()
                check.last_status = HealthStatus.UNHEALTHY
                check.last_message = "Check timed out"
                check.consecutive_failures += 1
            
            tags = {"check_id": check.check_id, "check_name": check.name}
            self.metrics_collector.set_gauge("health_check.status", 0, tags)
            
            self.logger.error(f"Health check timed out: {check.name}")
        
        except Exception as e:
            with self._lock:
                check.last_check = datetime.utcnow()
                check.last_status = HealthStatus.UNHEALTHY
                check.last_message = f"Check error: {str(e)}"
                check.consecutive_failures += 1
            
            tags = {"check_id": check.check_id, "check_name": check.name}
            self.metrics_collector.set_gauge("health_check.status", 0, tags)
            
            self.logger.error(f"Health check error: {check.name} - {str(e)}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get overall health status"""
        with self._lock:
            if not self.health_checks:
                return {
                    "status": HealthStatus.UNKNOWN.value,
                    "message": "No health checks configured",
                    "checks": []
                }
            
            check_results = []
            healthy_count = 0
            total_count = len(self.health_checks)
            
            for check in self.health_checks.values():
                check_result = {
                    "check_id": check.check_id,
                    "name": check.name,
                    "status": check.last_status.value,
                    "message": check.last_message,
                    "last_check": check.last_check.isoformat() if check.last_check else None,
                    "consecutive_failures": check.consecutive_failures,
                    "enabled": check.enabled
                }
                
                check_results.append(check_result)
                
                if check.last_status == HealthStatus.HEALTHY:
                    healthy_count += 1
            
            # Determine overall status
            if healthy_count == total_count:
                overall_status = HealthStatus.HEALTHY
                message = "All health checks passing"
            elif healthy_count > total_count * 0.5:
                overall_status = HealthStatus.DEGRADED
                message = f"{healthy_count}/{total_count} health checks passing"
            else:
                overall_status = HealthStatus.UNHEALTHY
                message = f"Only {healthy_count}/{total_count} health checks passing"
            
            return {
                "status": overall_status.value,
                "message": message,
                "healthy_checks": healthy_count,
                "total_checks": total_count,
                "checks": check_results
            }

class PerformanceMonitor:
    """Main performance monitoring system"""
    
    def __init__(self):
        self.metrics_collector = MetricsCollector()
        self.system_monitor = SystemMonitor(self.metrics_collector)
        self.app_monitor = ApplicationMonitor(self.metrics_collector)
        self.alert_manager = AlertManager(self.metrics_collector)
        self.profiler = PerformanceProfiler(self.metrics_collector)
        self.health_checker = HealthChecker(self.metrics_collector)
        self.logger = logging.getLogger(f"{__name__}.PerformanceMonitor")
        self._initialized = False
    
    async def initialize(self):
        """Initialize performance monitoring"""
        if self._initialized:
            return
        
        self.logger.info("Initializing performance monitoring")
        
        # Start system monitoring
        await self.system_monitor.start_monitoring()
        
        # Start alert monitoring
        await self.alert_manager.start_monitoring()
        
        # Start health check monitoring
        await self.health_checker.start_monitoring()
        
        # Add default alert rules
        self._add_default_alert_rules()
        
        # Add default health checks
        self._add_default_health_checks()
        
        self._initialized = True
        self.logger.info("Performance monitoring initialized")
    
    async def shutdown(self):
        """Shutdown performance monitoring"""
        if not self._initialized:
            return
        
        self.logger.info("Shutting down performance monitoring")
        
        # Stop monitoring components
        await self.system_monitor.stop_monitoring()
        await self.alert_manager.stop_monitoring()
        await self.health_checker.stop_monitoring()
        
        # Disable profiling
        self.profiler.disable_profiling()
        
        self._initialized = False
        self.logger.info("Performance monitoring shutdown complete")
    
    def _add_default_alert_rules(self):
        """Add default alert rules"""
        default_rules = [
            AlertRule(
                rule_id="high_cpu_usage",
                name="High CPU Usage",
                metric_name="system.cpu.percent",
                condition=">",
                threshold=80.0,
                severity=AlertSeverity.HIGH,
                duration_minutes=5
            ),
            AlertRule(
                rule_id="high_memory_usage",
                name="High Memory Usage",
                metric_name="system.memory.percent",
                condition=">",
                threshold=85.0,
                severity=AlertSeverity.HIGH,
                duration_minutes=5
            ),
            AlertRule(
                rule_id="high_disk_usage",
                name="High Disk Usage",
                metric_name="system.disk.percent",
                condition=">",
                threshold=90.0,
                severity=AlertSeverity.CRITICAL,
                duration_minutes=10
            ),
            AlertRule(
                rule_id="high_error_rate",
                name="High Error Rate",
                metric_name="app.request.error",
                condition=">",
                threshold=5.0,
                severity=AlertSeverity.MEDIUM,
                duration_minutes=3
            )
        ]
        
        for rule in default_rules:
            self.alert_manager.add_alert_rule(rule)
    
    def _add_default_health_checks(self):
        """Add default health checks"""
        def memory_check():
            """Check if memory usage is reasonable"""
            memory = psutil.virtual_memory()
            return memory.percent < 95.0
        
        def disk_check():
            """Check if disk space is available"""
            disk = psutil.disk_usage('/')
            return (disk.used / disk.total) < 0.95
        
        def process_check():
            """Check if current process is responsive"""
            try:
                current_process = psutil.Process()
                return current_process.is_running()
            except Exception:
                return False
        
        default_checks = [
            HealthCheck(
                check_id="memory_health",
                name="Memory Health Check",
                check_function=memory_check,
                interval_seconds=60
            ),
            HealthCheck(
                check_id="disk_health",
                name="Disk Health Check",
                check_function=disk_check,
                interval_seconds=300
            ),
            HealthCheck(
                check_id="process_health",
                name="Process Health Check",
                check_function=process_check,
                interval_seconds=30
            )
        ]
        
        for check in default_checks:
            self.health_checker.add_health_check(check)
    
    def get_performance_dashboard(self) -> Dict[str, Any]:
        """Get comprehensive performance dashboard data"""
        try:
            # System metrics
            system_metrics = self.system_monitor.get_current_system_metrics()
            
            # Application metrics
            app_metrics = self.app_monitor.get_application_metrics()
            
            # Alert status
            active_alerts = self.alert_manager.get_active_alerts()
            
            # Health status
            health_status = self.health_checker.get_health_status()
            
            # Performance summary
            perf_summary = self.profiler.get_performance_summary()
            
            # Metrics summary
            metrics_summary = self.metrics_collector.get_metrics_summary()
            
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "system_metrics": {
                    "cpu_percent": system_metrics.cpu_percent,
                    "memory_percent": system_metrics.memory_percent,
                    "memory_used_gb": system_metrics.memory_used_gb,
                    "disk_usage_percent": system_metrics.disk_usage_percent,
                    "disk_free_gb": system_metrics.disk_free_gb,
                    "process_count": system_metrics.process_count,
                    "thread_count": system_metrics.thread_count
                },
                "application_metrics": {
                    "request_count": app_metrics.request_count,
                    "response_time_avg": app_metrics.response_time_avg,
                    "response_time_p95": app_metrics.response_time_p95,
                    "response_time_p99": app_metrics.response_time_p99,
                    "error_rate": app_metrics.error_rate,
                    "memory_usage_mb": app_metrics.memory_usage_mb,
                    "gc_collections": app_metrics.gc_collections
                },
                "alerts": {
                    "active_count": len(active_alerts),
                    "active_alerts": [
                        {
                            "alert_id": alert.alert_id,
                            "severity": alert.severity.value,
                            "message": alert.message,
                            "triggered_at": alert.triggered_at.isoformat()
                        }
                        for alert in active_alerts
                    ]
                },
                "health": health_status,
                "performance": {
                    "profiling_enabled": self.profiler._profiling_enabled,
                    "function_count": len(perf_summary),
                    "slowest_functions": self.profiler.get_slowest_functions(5)
                },
                "metrics": {
                    "total_metrics": len(metrics_summary),
                    "custom_metrics": [name for name in metrics_summary.keys() if name.startswith("app.")]
                }
            }
        
        except Exception as e:
            self.logger.error(f"Failed to get performance dashboard: {str(e)}")
            return {
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    def add_custom_metric(self, name: str, metric_type: MetricType, description: str = "",
                         unit: str = "", tags: Dict[str, str] = None) -> Metric:
        """Add custom metric"""
        return self.metrics_collector.create_metric(name, metric_type, description, unit, tags)
    
    def record_custom_metric(self, name: str, value: Union[int, float], tags: Dict[str, str] = None):
        """Record custom metric value"""
        self.app_monitor.record_custom_metric(name, value, tags)
    
    def add_alert_rule(self, rule: AlertRule):
        """Add custom alert rule"""
        self.alert_manager.add_alert_rule(rule)
    
    def add_health_check(self, check: HealthCheck):
        """Add custom health check"""
        self.health_checker.add_health_check(check)
    
    def enable_profiling(self):
        """Enable performance profiling"""
        self.profiler.enable_profiling()
    
    def disable_profiling(self):
        """Disable performance profiling"""
        self.profiler.disable_profiling()
    
    def profile_function(self, func: Callable) -> Callable:
        """Decorator to profile function"""
        return self.profiler.profile_function(func)
    
    def measure_request(self, endpoint: str = "", method: str = ""):
        """Context manager to measure request performance"""
        return self.app_monitor.measure_request(endpoint, method)
    
    def profile_block(self, block_name: str):
        """Context manager to profile code block"""
        return self.profiler.profile_block(block_name)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get system health status"""
        return {
            "monitoring_initialized": self._initialized,
            "system_health": self.health_checker.get_health_status(),
            "active_alerts": len(self.alert_manager.get_active_alerts()),
            "metrics_count": len(self.metrics_collector.get_all_metrics())
        }

# Export main classes
__all__ = [
    "MetricType",
    "AlertSeverity",
    "AlertStatus",
    "HealthStatus",
    "ResourceType",
    "MetricValue",
    "Metric",
    "SystemMetrics",
    "ApplicationMetrics",
    "AlertRule",
    "Alert",
    "PerformanceProfile",
    "HealthCheck",
    "MetricsCollector",
    "SystemMonitor",
    "ApplicationMonitor",
    "AlertManager",
    "PerformanceProfiler",
    "HealthChecker",
    "PerformanceMonitor"
]

logger.info("Performance Monitoring module loaded")

# Example usage and testing
if __name__ == "__main__":
    async def test_performance_monitor():
        """Test performance monitoring functionality"""
        print("Testing Performance Monitor...")
        
        # Create performance monitor
        perf_monitor = PerformanceMonitor()
        
        try:
            # Initialize monitoring
            await perf_monitor.initialize()
            
            # Enable profiling
            perf_monitor.enable_profiling()
            
            # Test custom metrics
            perf_monitor.record_custom_metric("test.counter", 1)
            perf_monitor.record_custom_metric("test.gauge", 42.5)
            
            # Test request measurement
            with perf_monitor.measure_request("/api/test", "GET"):
                await asyncio.sleep(0.1)  # Simulate request processing
            
            # Test function profiling
            @perf_monitor.profile_function
            def test_function(x, y):
                time.sleep(0.05)  # Simulate work
                return x + y
            
            result = test_function(1, 2)
            print(f"Test function result: {result}")
            
            # Test block profiling
            with perf_monitor.profile_block("test_block"):
                time.sleep(0.02)
                print("Block execution completed")
            
            # Wait for some monitoring data
            await asyncio.sleep(2)
            
            # Get performance dashboard
            dashboard = perf_monitor.get_performance_dashboard()
            print(f"\nPerformance Dashboard:")
            print(f"CPU Usage: {dashboard['system_metrics']['cpu_percent']:.1f}%")
            print(f"Memory Usage: {dashboard['system_metrics']['memory_percent']:.1f}%")
            print(f"Request Count: {dashboard['application_metrics']['request_count']}")
            print(f"Active Alerts: {dashboard['alerts']['active_count']}")
            print(f"Health Status: {dashboard['health']['status']}")
            
            # Get health status
            health_status = perf_monitor.get_health_status()
            print(f"\nHealth Status:")
            print(f"Monitoring Initialized: {health_status['monitoring_initialized']}")
            print(f"System Health: {health_status['system_health']['status']}")
            print(f"Active Alerts: {health_status['active_alerts']}")
            print(f"Metrics Count: {health_status['metrics_count']}")
            
            # Get performance summary
            perf_summary = perf_monitor.profiler.get_performance_summary()
            print(f"\nPerformance Summary:")
            for func_name, stats in perf_summary.items():
                print(f"  {func_name}: {stats['call_count']} calls, avg {stats['avg_time']:.4f}s")
            
            # Get slowest functions
            slowest = perf_monitor.profiler.get_slowest_functions(3)
            print(f"\nSlowest Functions:")
            for func_info in slowest:
                print(f"  {func_info['function']}: {func_info['avg_time']:.4f}s avg")
            
            print("\nPerformance monitoring test completed successfully!")
            
        except Exception as e:
            print(f"Performance monitoring test failed: {str(e)}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Cleanup
            await perf_monitor.shutdown()
    
    # Run test if module is executed directly
    asyncio.run(test_performance_monitor())