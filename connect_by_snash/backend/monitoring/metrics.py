# -*- coding: utf-8 -*-
"""
Connect by Snash - Metrics Collection System

Advanced monitoring and metrics collection for the Connect by Snash platform:
- Performance metrics tracking
- System health monitoring
- Real-time analytics
- Custom metric definitions
- Alerting and notifications

Author: Snash World Team
Version: 1.0.0
"""

import logging
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
import statistics
import json
import psutil
import asyncio
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

class MetricType(Enum):
    """Types of metrics that can be collected"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"
    SET = "set"

class AlertSeverity(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class MetricValue:
    """Individual metric value with timestamp"""
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)

@dataclass
class MetricDefinition:
    """Metric definition with metadata"""
    name: str
    type: MetricType
    description: str
    unit: str = ""
    labels: List[str] = field(default_factory=list)
    retention_period: timedelta = field(default_factory=lambda: timedelta(hours=24))

@dataclass
class Alert:
    """Alert definition"""
    name: str
    metric_name: str
    condition: str  # e.g., "> 100", "< 0.5"
    severity: AlertSeverity
    description: str
    cooldown: timedelta = field(default_factory=lambda: timedelta(minutes=5))
    last_triggered: Optional[datetime] = None

class MetricsCollector:
    """
    Advanced metrics collection system with real-time monitoring,
    alerting, and analytics capabilities.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._metrics: Dict[str, List[MetricValue]] = defaultdict(list)
        self._metric_definitions: Dict[str, MetricDefinition] = {}
        self._alerts: Dict[str, Alert] = {}
        self._counters: Dict[str, float] = defaultdict(float)
        self._gauges: Dict[str, float] = defaultdict(float)
        self._histograms: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self._sets: Dict[str, set] = defaultdict(set)
        
        # Threading and async support
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._running = False
        self._cleanup_thread = None
        
        # System metrics collection
        self._system_metrics_enabled = self.config.get('system_metrics', True)
        self._collection_interval = self.config.get('collection_interval', 30)
        
        # Alert callbacks
        self._alert_callbacks: List[Callable[[Alert, float], None]] = []
        
        self._initialize_default_metrics()
        self._start_background_tasks()
    
    def _initialize_default_metrics(self):
        """Initialize default system metrics"""
        default_metrics = [
            MetricDefinition(
                name="system.cpu.usage",
                type=MetricType.GAUGE,
                description="CPU usage percentage",
                unit="percent"
            ),
            MetricDefinition(
                name="system.memory.usage",
                type=MetricType.GAUGE,
                description="Memory usage percentage",
                unit="percent"
            ),
            MetricDefinition(
                name="system.disk.usage",
                type=MetricType.GAUGE,
                description="Disk usage percentage",
                unit="percent",
                labels=["device"]
            ),
            MetricDefinition(
                name="database.connections.active",
                type=MetricType.GAUGE,
                description="Active database connections",
                unit="count"
            ),
            MetricDefinition(
                name="database.query.duration",
                type=MetricType.HISTOGRAM,
                description="Database query execution time",
                unit="seconds"
            ),
            MetricDefinition(
                name="api.requests.total",
                type=MetricType.COUNTER,
                description="Total API requests",
                unit="count",
                labels=["method", "endpoint", "status"]
            ),
            MetricDefinition(
                name="api.response.duration",
                type=MetricType.HISTOGRAM,
                description="API response time",
                unit="seconds",
                labels=["endpoint"]
            ),
            MetricDefinition(
                name="workflows.executed",
                type=MetricType.COUNTER,
                description="Total workflows executed",
                unit="count"
            ),
            MetricDefinition(
                name="agents.messages",
                type=MetricType.COUNTER,
                description="Total agent messages processed",
                unit="count"
            ),
            MetricDefinition(
                name="auth.login.attempts",
                type=MetricType.COUNTER,
                description="Login attempts",
                unit="count",
                labels=["status"]
            )
        ]
        
        for metric_def in default_metrics:
            self._metric_definitions[metric_def.name] = metric_def
    
    def _start_background_tasks(self):
        """Start background tasks for metrics collection and cleanup"""
        self._running = True
        
        # Start cleanup thread
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_old_metrics,
            daemon=True
        )
        self._cleanup_thread.start()
        
        # Start system metrics collection if enabled
        if self._system_metrics_enabled:
            self._executor.submit(self._collect_system_metrics)
    
    def register_metric(self, metric_def: MetricDefinition):
        """Register a new metric definition"""
        with self._lock:
            self._metric_definitions[metric_def.name] = metric_def
            logger.info(f"Registered metric: {metric_def.name}")
    
    def register_alert(self, alert: Alert):
        """Register a new alert"""
        with self._lock:
            self._alerts[alert.name] = alert
            logger.info(f"Registered alert: {alert.name}")
    
    def add_alert_callback(self, callback: Callable[[Alert, float], None]):
        """Add callback function for alert notifications"""
        self._alert_callbacks.append(callback)
    
    def increment(self, metric_name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            self._counters[key] += value
            
            # Store historical data
            self._store_metric_value(metric_name, value, labels)
            
            # Check alerts
            self._check_alerts(metric_name, self._counters[key])
    
    def gauge(self, metric_name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric value"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            self._gauges[key] = value
            
            # Store historical data
            self._store_metric_value(metric_name, value, labels)
            
            # Check alerts
            self._check_alerts(metric_name, value)
    
    def histogram(self, metric_name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Add value to histogram metric"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            self._histograms[key].append(value)
            
            # Store historical data
            self._store_metric_value(metric_name, value, labels)
    
    def timer(self, metric_name: str, labels: Optional[Dict[str, str]] = None):
        """Context manager for timing operations"""
        return TimerContext(self, metric_name, labels)
    
    def set_add(self, metric_name: str, value: str, labels: Optional[Dict[str, str]] = None):
        """Add value to set metric"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            self._sets[key].add(value)
    
    def _build_metric_key(self, metric_name: str, labels: Optional[Dict[str, str]] = None) -> str:
        """Build unique key for metric with labels"""
        if not labels:
            return metric_name
        
        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{metric_name}[{label_str}]"
    
    def _store_metric_value(self, metric_name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Store metric value with timestamp"""
        metric_value = MetricValue(
            value=value,
            timestamp=datetime.utcnow(),
            labels=labels or {}
        )
        self._metrics[metric_name].append(metric_value)
    
    def _check_alerts(self, metric_name: str, value: float):
        """Check if any alerts should be triggered"""
        for alert in self._alerts.values():
            if alert.metric_name == metric_name:
                # Check cooldown period
                if (alert.last_triggered and 
                    datetime.utcnow() - alert.last_triggered < alert.cooldown):
                    continue
                
                # Evaluate condition
                if self._evaluate_alert_condition(alert.condition, value):
                    alert.last_triggered = datetime.utcnow()
                    
                    # Trigger alert callbacks
                    for callback in self._alert_callbacks:
                        try:
                            callback(alert, value)
                        except Exception as e:
                            logger.error(f"Alert callback error: {e}")
    
    def _evaluate_alert_condition(self, condition: str, value: float) -> bool:
        """Evaluate alert condition"""
        try:
            # Simple condition evaluation (in production, use a safer parser)
            return eval(f"{value} {condition}")
        except Exception as e:
            logger.error(f"Alert condition evaluation error: {e}")
            return False
    
    def get_metric_value(self, metric_name: str, labels: Optional[Dict[str, str]] = None) -> Optional[float]:
        """Get current metric value"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            
            # Check different metric types
            if key in self._counters:
                return self._counters[key]
            elif key in self._gauges:
                return self._gauges[key]
            elif key in self._histograms and self._histograms[key]:
                return list(self._histograms[key])[-1]
            elif key in self._sets:
                return len(self._sets[key])
            
            return None
    
    def get_histogram_stats(self, metric_name: str, labels: Optional[Dict[str, str]] = None) -> Dict[str, float]:
        """Get histogram statistics"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            values = list(self._histograms.get(key, []))
            
            if not values:
                return {}
            
            return {
                'count': len(values),
                'sum': sum(values),
                'min': min(values),
                'max': max(values),
                'mean': statistics.mean(values),
                'median': statistics.median(values),
                'p95': self._percentile(values, 95),
                'p99': self._percentile(values, 99)
            }
    
    def _percentile(self, values: List[float], percentile: float) -> float:
        """Calculate percentile value"""
        if not values:
            return 0.0
        
        sorted_values = sorted(values)
        index = (percentile / 100) * (len(sorted_values) - 1)
        
        if index.is_integer():
            return sorted_values[int(index)]
        else:
            lower = sorted_values[int(index)]
            upper = sorted_values[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all current metric values"""
        with self._lock:
            result = {
                'counters': dict(self._counters),
                'gauges': dict(self._gauges),
                'histograms': {},
                'sets': {k: len(v) for k, v in self._sets.items()},
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # Add histogram statistics
            for key, values in self._histograms.items():
                if values:
                    result['histograms'][key] = self.get_histogram_stats(
                        key.split('[')[0],  # Extract metric name
                        self._parse_labels_from_key(key)
                    )
            
            return result
    
    def _parse_labels_from_key(self, key: str) -> Optional[Dict[str, str]]:
        """Parse labels from metric key"""
        if '[' not in key:
            return None
        
        label_str = key.split('[')[1].rstrip(']')
        labels = {}
        
        for pair in label_str.split(','):
            if '=' in pair:
                k, v = pair.split('=', 1)
                labels[k] = v
        
        return labels if labels else None
    
    def get_metric_history(self, metric_name: str, 
                          start_time: Optional[datetime] = None,
                          end_time: Optional[datetime] = None) -> List[MetricValue]:
        """Get metric history within time range"""
        with self._lock:
            values = self._metrics.get(metric_name, [])
            
            if start_time or end_time:
                filtered_values = []
                for value in values:
                    if start_time and value.timestamp < start_time:
                        continue
                    if end_time and value.timestamp > end_time:
                        continue
                    filtered_values.append(value)
                return filtered_values
            
            return values.copy()
    
    def _collect_system_metrics(self):
        """Collect system metrics in background"""
        while self._running:
            try:
                # CPU usage
                cpu_percent = psutil.cpu_percent(interval=1)
                self.gauge('system.cpu.usage', cpu_percent)
                
                # Memory usage
                memory = psutil.virtual_memory()
                self.gauge('system.memory.usage', memory.percent)
                
                # Disk usage
                for partition in psutil.disk_partitions():
                    try:
                        usage = psutil.disk_usage(partition.mountpoint)
                        self.gauge('system.disk.usage', usage.percent, 
                                 {'device': partition.device})
                    except (PermissionError, FileNotFoundError):
                        continue
                
                # Network I/O
                net_io = psutil.net_io_counters()
                if net_io:
                    self.gauge('system.network.bytes_sent', net_io.bytes_sent)
                    self.gauge('system.network.bytes_recv', net_io.bytes_recv)
                
                time.sleep(self._collection_interval)
                
            except Exception as e:
                logger.error(f"System metrics collection error: {e}")
                time.sleep(self._collection_interval)
    
    def _cleanup_old_metrics(self):
        """Clean up old metric data based on retention policies"""
        while self._running:
            try:
                current_time = datetime.utcnow()
                
                with self._lock:
                    for metric_name, values in list(self._metrics.items()):
                        metric_def = self._metric_definitions.get(metric_name)
                        if not metric_def:
                            continue
                        
                        # Remove old values
                        cutoff_time = current_time - metric_def.retention_period
                        self._metrics[metric_name] = [
                            v for v in values if v.timestamp > cutoff_time
                        ]
                
                # Sleep for 1 hour before next cleanup
                time.sleep(3600)
                
            except Exception as e:
                logger.error(f"Metrics cleanup error: {e}")
                time.sleep(3600)
    
    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format"""
        lines = []
        
        with self._lock:
            # Export counters
            for key, value in self._counters.items():
                metric_name, labels = self._parse_metric_key(key)
                label_str = self._format_prometheus_labels(labels)
                lines.append(f'{metric_name.replace(".", "_")}{label_str} {value}')
            
            # Export gauges
            for key, value in self._gauges.items():
                metric_name, labels = self._parse_metric_key(key)
                label_str = self._format_prometheus_labels(labels)
                lines.append(f'{metric_name.replace(".", "_")}{label_str} {value}')
        
        return '\n'.join(lines)
    
    def _parse_metric_key(self, key: str) -> tuple:
        """Parse metric key into name and labels"""
        if '[' in key:
            name = key.split('[')[0]
            labels = self._parse_labels_from_key(key)
            return name, labels
        return key, {}
    
    def _format_prometheus_labels(self, labels: Optional[Dict[str, str]]) -> str:
        """Format labels for Prometheus export"""
        if not labels:
            return ''
        
        label_pairs = [f'{k}="{v}"' for k, v in labels.items()]
        return '{' + ','.join(label_pairs) + '}'
    
    def reset_metric(self, metric_name: str, labels: Optional[Dict[str, str]] = None):
        """Reset a specific metric"""
        with self._lock:
            key = self._build_metric_key(metric_name, labels)
            
            if key in self._counters:
                self._counters[key] = 0.0
            elif key in self._gauges:
                self._gauges[key] = 0.0
            elif key in self._histograms:
                self._histograms[key].clear()
            elif key in self._sets:
                self._sets[key].clear()
    
    def stop(self):
        """Stop metrics collection"""
        self._running = False
        
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            self._cleanup_thread.join(timeout=5)
        
        self._executor.shutdown(wait=True)
        logger.info("Metrics collector stopped")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()

class TimerContext:
    """Context manager for timing operations"""
    
    def __init__(self, collector: MetricsCollector, metric_name: str, labels: Optional[Dict[str, str]] = None):
        self.collector = collector
        self.metric_name = metric_name
        self.labels = labels
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            self.collector.histogram(self.metric_name, duration, self.labels)

# Global metrics collector instance
_metrics_collector = None

def get_metrics_collector(config: Optional[Dict[str, Any]] = None) -> MetricsCollector:
    """Get singleton metrics collector instance"""
    global _metrics_collector
    
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector(config)
    
    return _metrics_collector

def stop_metrics_collector():
    """Stop singleton metrics collector"""
    global _metrics_collector
    
    if _metrics_collector:
        _metrics_collector.stop()
        _metrics_collector = None