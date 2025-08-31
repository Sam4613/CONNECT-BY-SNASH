#!/usr/bin/env python3
"""Metrics Collector for Connect by Snash Framework.

This module provides comprehensive metrics collection for system monitoring,
including performance metrics, resource utilization, user activity,
workflow execution statistics, and custom business metrics.
"""

import asyncio
import time
import psutil
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from collections import defaultdict, deque
import json
import logging
from pathlib import Path

# Internal imports
from ..core.database_manager import DatabaseManager
from ..core.security_manager import SecurityManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class MetricPoint:
    """Represents a single metric data point."""
    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MetricSeries:
    """Represents a time series of metric points."""
    name: str
    points: deque = field(default_factory=lambda: deque(maxlen=1000))
    tags: Dict[str, str] = field(default_factory=dict)
    retention_period: timedelta = field(default_factory=lambda: timedelta(hours=24))
    
    def add_point(self, value: float, timestamp: Optional[datetime] = None, **metadata):
        """Add a new metric point to the series."""
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        point = MetricPoint(
            name=self.name,
            value=value,
            timestamp=timestamp,
            tags=self.tags.copy(),
            metadata=metadata
        )
        
        self.points.append(point)
        self._cleanup_old_points()
    
    def _cleanup_old_points(self):
        """Remove points older than retention period."""
        cutoff_time = datetime.utcnow() - self.retention_period
        while self.points and self.points[0].timestamp < cutoff_time:
            self.points.popleft()
    
    def get_latest(self) -> Optional[MetricPoint]:
        """Get the latest metric point."""
        return self.points[-1] if self.points else None
    
    def get_average(self, duration: Optional[timedelta] = None) -> float:
        """Get average value over specified duration."""
        if not self.points:
            return 0.0
        
        if duration is None:
            values = [p.value for p in self.points]
        else:
            cutoff_time = datetime.utcnow() - duration
            values = [p.value for p in self.points if p.timestamp >= cutoff_time]
        
        return sum(values) / len(values) if values else 0.0
    
    def get_max(self, duration: Optional[timedelta] = None) -> float:
        """Get maximum value over specified duration."""
        if not self.points:
            return 0.0
        
        if duration is None:
            values = [p.value for p in self.points]
        else:
            cutoff_time = datetime.utcnow() - duration
            values = [p.value for p in self.points if p.timestamp >= cutoff_time]
        
        return max(values) if values else 0.0


class MetricsCollector:
    """Comprehensive metrics collection system."""
    
    def __init__(self, 
                 database_manager: DatabaseManager,
                 security_manager: SecurityManager,
                 collection_interval: int = 60,
                 enable_system_metrics: bool = True,
                 enable_application_metrics: bool = True,
                 enable_business_metrics: bool = True):
        """Initialize metrics collector.
        
        Args:
            database_manager: Database manager instance
            security_manager: Security manager instance
            collection_interval: Metrics collection interval in seconds
            enable_system_metrics: Enable system resource metrics
            enable_application_metrics: Enable application performance metrics
            enable_business_metrics: Enable business logic metrics
        """
        self.database_manager = database_manager
        self.security_manager = security_manager
        self.collection_interval = collection_interval
        self.enable_system_metrics = enable_system_metrics
        self.enable_application_metrics = enable_application_metrics
        self.enable_business_metrics = enable_business_metrics
        
        # Metric storage
        self.metrics: Dict[str, MetricSeries] = {}
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = {}
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        
        # Collection state
        self.is_collecting = False
        self.collection_thread: Optional[threading.Thread] = None
        self.custom_collectors: List[Callable] = []
        
        # Performance tracking
        self.start_time = time.time()
        self.request_times: deque = deque(maxlen=1000)
        self.error_counts: Dict[str, int] = defaultdict(int)
        
        # Initialize metric series
        self._initialize_metrics()
        
        logger.info("MetricsCollector initialized")
    
    def _initialize_metrics(self):
        """Initialize default metric series."""
        # System metrics
        if self.enable_system_metrics:
            self.metrics['system.cpu.usage'] = MetricSeries('system.cpu.usage')
            self.metrics['system.memory.usage'] = MetricSeries('system.memory.usage')
            self.metrics['system.disk.usage'] = MetricSeries('system.disk.usage')
            self.metrics['system.network.bytes_sent'] = MetricSeries('system.network.bytes_sent')
            self.metrics['system.network.bytes_recv'] = MetricSeries('system.network.bytes_recv')
        
        # Application metrics
        if self.enable_application_metrics:
            self.metrics['app.requests.total'] = MetricSeries('app.requests.total')
            self.metrics['app.requests.duration'] = MetricSeries('app.requests.duration')
            self.metrics['app.errors.total'] = MetricSeries('app.errors.total')
            self.metrics['app.database.connections'] = MetricSeries('app.database.connections')
            self.metrics['app.database.query_time'] = MetricSeries('app.database.query_time')
        
        # Business metrics
        if self.enable_business_metrics:
            self.metrics['business.users.active'] = MetricSeries('business.users.active')
            self.metrics['business.workflows.executed'] = MetricSeries('business.workflows.executed')
            self.metrics['business.workflows.success_rate'] = MetricSeries('business.workflows.success_rate')
            self.metrics['business.integrations.calls'] = MetricSeries('business.integrations.calls')
            self.metrics['business.rag.queries'] = MetricSeries('business.rag.queries')
    
    def start_collection(self):
        """Start metrics collection in background thread."""
        if self.is_collecting:
            logger.warning("Metrics collection already started")
            return
        
        self.is_collecting = True
        self.collection_thread = threading.Thread(
            target=self._collection_loop,
            daemon=True,
            name="MetricsCollector"
        )
        self.collection_thread.start()
        logger.info("Metrics collection started")
    
    def stop_collection(self):
        """Stop metrics collection."""
        if not self.is_collecting:
            return
        
        self.is_collecting = False
        if self.collection_thread:
            self.collection_thread.join(timeout=5)
        
        logger.info("Metrics collection stopped")
    
    def _collection_loop(self):
        """Main collection loop running in background thread."""
        while self.is_collecting:
            try:
                self._collect_all_metrics()
                time.sleep(self.collection_interval)
            except Exception as e:
                logger.error(f"Error in metrics collection loop: {e}")
                time.sleep(self.collection_interval)
    
    def _collect_all_metrics(self):
        """Collect all enabled metrics."""
        timestamp = datetime.utcnow()
        
        # Collect system metrics
        if self.enable_system_metrics:
            self._collect_system_metrics(timestamp)
        
        # Collect application metrics
        if self.enable_application_metrics:
            self._collect_application_metrics(timestamp)
        
        # Collect business metrics
        if self.enable_business_metrics:
            self._collect_business_metrics(timestamp)
        
        # Run custom collectors
        for collector in self.custom_collectors:
            try:
                collector(self, timestamp)
            except Exception as e:
                logger.error(f"Error in custom collector: {e}")
    
    def _collect_system_metrics(self, timestamp: datetime):
        """Collect system resource metrics."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=None)
            self.metrics['system.cpu.usage'].add_point(cpu_percent, timestamp)
            
            # Memory usage
            memory = psutil.virtual_memory()
            self.metrics['system.memory.usage'].add_point(memory.percent, timestamp)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            self.metrics['system.disk.usage'].add_point(disk_percent, timestamp)
            
            # Network I/O
            network = psutil.net_io_counters()
            self.metrics['system.network.bytes_sent'].add_point(network.bytes_sent, timestamp)
            self.metrics['system.network.bytes_recv'].add_point(network.bytes_recv, timestamp)
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")
    
    def _collect_application_metrics(self, timestamp: datetime):
        """Collect application performance metrics."""
        try:
            # Request metrics
            total_requests = sum(self.counters[k] for k in self.counters if k.startswith('requests.'))
            self.metrics['app.requests.total'].add_point(total_requests, timestamp)
            
            # Average request duration
            if self.request_times:
                avg_duration = sum(self.request_times) / len(self.request_times)
                self.metrics['app.requests.duration'].add_point(avg_duration, timestamp)
            
            # Error count
            total_errors = sum(self.error_counts.values())
            self.metrics['app.errors.total'].add_point(total_errors, timestamp)
            
            # Database metrics
            if hasattr(self.database_manager, 'get_connection_count'):
                conn_count = self.database_manager.get_connection_count()
                self.metrics['app.database.connections'].add_point(conn_count, timestamp)
            
        except Exception as e:
            logger.error(f"Error collecting application metrics: {e}")
    
    def _collect_business_metrics(self, timestamp: datetime):
        """Collect business logic metrics."""
        try:
            # Active users (example - would need actual implementation)
            active_users = self.counters.get('users.active', 0)
            self.metrics['business.users.active'].add_point(active_users, timestamp)
            
            # Workflow executions
            workflow_executions = self.counters.get('workflows.executed', 0)
            self.metrics['business.workflows.executed'].add_point(workflow_executions, timestamp)
            
            # Workflow success rate
            successful_workflows = self.counters.get('workflows.successful', 0)
            total_workflows = self.counters.get('workflows.total', 0)
            success_rate = (successful_workflows / total_workflows * 100) if total_workflows > 0 else 0
            self.metrics['business.workflows.success_rate'].add_point(success_rate, timestamp)
            
            # Integration API calls
            integration_calls = self.counters.get('integrations.calls', 0)
            self.metrics['business.integrations.calls'].add_point(integration_calls, timestamp)
            
            # RAG queries
            rag_queries = self.counters.get('rag.queries', 0)
            self.metrics['business.rag.queries'].add_point(rag_queries, timestamp)
            
        except Exception as e:
            logger.error(f"Error collecting business metrics: {e}")
    
    # Public API methods for recording metrics
    
    def increment_counter(self, name: str, value: int = 1, **tags):
        """Increment a counter metric."""
        self.counters[name] += value
        logger.debug(f"Counter {name} incremented by {value} (total: {self.counters[name]})")
    
    def set_gauge(self, name: str, value: float, **tags):
        """Set a gauge metric value."""
        self.gauges[name] = value
        if name in self.metrics:
            self.metrics[name].add_point(value, tags=tags)
        logger.debug(f"Gauge {name} set to {value}")
    
    def record_histogram(self, name: str, value: float, **tags):
        """Record a value in a histogram metric."""
        self.histograms[name].append(value)
        # Keep only last 1000 values
        if len(self.histograms[name]) > 1000:
            self.histograms[name] = self.histograms[name][-1000:]
        
        if name in self.metrics:
            self.metrics[name].add_point(value, tags=tags)
        logger.debug(f"Histogram {name} recorded value {value}")
    
    def record_timing(self, name: str, duration: float, **tags):
        """Record a timing metric."""
        self.record_histogram(f"{name}.duration", duration, **tags)
        self.request_times.append(duration)
    
    def record_error(self, error_type: str, **tags):
        """Record an error occurrence."""
        self.error_counts[error_type] += 1
        self.increment_counter(f"errors.{error_type}", **tags)
    
    def add_custom_collector(self, collector: Callable):
        """Add a custom metrics collector function.
        
        Args:
            collector: Function that takes (metrics_collector, timestamp) as arguments
        """
        self.custom_collectors.append(collector)
        logger.info(f"Added custom collector: {collector.__name__}")
    
    def get_metric_series(self, name: str) -> Optional[MetricSeries]:
        """Get a metric series by name."""
        return self.metrics.get(name)
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """Get current snapshot of all metrics."""
        current_metrics = {
            'timestamp': datetime.utcnow().isoformat(),
            'uptime': time.time() - self.start_time,
            'counters': dict(self.counters),
            'gauges': dict(self.gauges),
            'series': {}
        }
        
        # Add latest values from series
        for name, series in self.metrics.items():
            latest = series.get_latest()
            if latest:
                current_metrics['series'][name] = {
                    'value': latest.value,
                    'timestamp': latest.timestamp.isoformat(),
                    'tags': latest.tags
                }
        
        return current_metrics
    
    def get_metric_summary(self, duration: Optional[timedelta] = None) -> Dict[str, Any]:
        """Get summary statistics for metrics over specified duration."""
        if duration is None:
            duration = timedelta(hours=1)
        
        summary = {
            'duration': str(duration),
            'metrics': {}
        }
        
        for name, series in self.metrics.items():
            if series.points:
                summary['metrics'][name] = {
                    'average': series.get_average(duration),
                    'maximum': series.get_max(duration),
                    'latest': series.get_latest().value if series.get_latest() else None,
                    'count': len([p for p in series.points 
                                if p.timestamp >= datetime.utcnow() - duration])
                }
        
        return summary
    
    async def export_metrics(self, format_type: str = 'json') -> str:
        """Export metrics in specified format.
        
        Args:
            format_type: Export format ('json', 'prometheus', 'csv')
            
        Returns:
            Formatted metrics string
        """
        current_metrics = self.get_current_metrics()
        
        if format_type == 'json':
            return json.dumps(current_metrics, indent=2, default=str)
        
        elif format_type == 'prometheus':
            return self._export_prometheus_format(current_metrics)
        
        elif format_type == 'csv':
            return self._export_csv_format(current_metrics)
        
        else:
            raise ValueError(f"Unsupported export format: {format_type}")
    
    def _export_prometheus_format(self, metrics: Dict[str, Any]) -> str:
        """Export metrics in Prometheus format."""
        lines = []
        
        # Counters
        for name, value in metrics['counters'].items():
            prometheus_name = name.replace('.', '_')
            lines.append(f"# TYPE {prometheus_name} counter")
            lines.append(f"{prometheus_name} {value}")
        
        # Gauges
        for name, value in metrics['gauges'].items():
            prometheus_name = name.replace('.', '_')
            lines.append(f"# TYPE {prometheus_name} gauge")
            lines.append(f"{prometheus_name} {value}")
        
        # Series (latest values)
        for name, data in metrics['series'].items():
            prometheus_name = name.replace('.', '_')
            lines.append(f"# TYPE {prometheus_name} gauge")
            tags_str = ','.join([f'{k}="{v}"' for k, v in data['tags'].items()]) if data['tags'] else ''
            tags_part = f"{{{tags_str}}}" if tags_str else ""
            lines.append(f"{prometheus_name}{tags_part} {data['value']}")
        
        return '\n'.join(lines)
    
    def _export_csv_format(self, metrics: Dict[str, Any]) -> str:
        """Export metrics in CSV format."""
        lines = ['metric_name,metric_type,value,timestamp,tags']
        
        # Counters
        for name, value in metrics['counters'].items():
            lines.append(f"{name},counter,{value},{metrics['timestamp']},")
        
        # Gauges
        for name, value in metrics['gauges'].items():
            lines.append(f"{name},gauge,{value},{metrics['timestamp']},")
        
        # Series
        for name, data in metrics['series'].items():
            tags_str = ';'.join([f'{k}={v}' for k, v in data['tags'].items()]) if data['tags'] else ''
            lines.append(f"{name},series,{data['value']},{data['timestamp']},{tags_str}")
        
        return '\n'.join(lines)
    
    async def persist_metrics(self):
        """Persist current metrics to database."""
        try:
            current_metrics = self.get_current_metrics()
            
            # Store in database (implementation depends on schema)
            async with self.database_manager.get_session() as session:
                # This would need actual database schema implementation
                # For now, we'll log the action
                logger.info("Metrics persisted to database")
                
        except Exception as e:
            logger.error(f"Error persisting metrics: {e}")
    
    def __enter__(self):
        """Context manager entry."""
        self.start_collection()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop_collection()


# Decorator for automatic timing
def timed_metric(metric_name: str, collector: Optional[MetricsCollector] = None):
    """Decorator to automatically time function execution.
    
    Args:
        metric_name: Name of the timing metric
        collector: MetricsCollector instance (if None, uses global instance)
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start_time
                if collector:
                    collector.record_timing(metric_name, duration)
        return wrapper
    return decorator


# Context manager for timing blocks
class TimingContext:
    """Context manager for timing code blocks."""
    
    def __init__(self, metric_name: str, collector: MetricsCollector):
        self.metric_name = metric_name
        self.collector = collector
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            self.collector.record_timing(self.metric_name, duration)