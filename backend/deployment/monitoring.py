#!/usr/bin/env python3
"""Monitoring and Alerting System for Connect by Snash Framework.

This module provides comprehensive monitoring, alerting, and observability
capabilities including metrics collection, log aggregation, health checks,
performance monitoring, and intelligent alerting.
"""

import asyncio
import json
import yaml
import time
import smtplib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
from collections import defaultdict, deque
import statistics
from abc import ABC, abstractmethod
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import psutil
import threading
from concurrent.futures import ThreadPoolExecutor

# Internal imports
from .deployment_manager import DeploymentManager, Environment
from .docker_manager import DockerManager
from .kubernetes_manager import KubernetesManager
from .cloud_manager import CloudManager
from ..core.database_manager import DatabaseManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AlertStatus(Enum):
    """Alert status."""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    SUPPRESSED = "suppressed"


class MetricType(Enum):
    """Metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"
    TIMER = "timer"


class NotificationChannel(Enum):
    """Notification channels."""
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"
    SMS = "sms"
    PAGERDUTY = "pagerduty"
    DISCORD = "discord"
    TEAMS = "teams"


class HealthStatus(Enum):
    """Health check status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class MonitoringScope(Enum):
    """Monitoring scope."""
    SYSTEM = "system"
    APPLICATION = "application"
    INFRASTRUCTURE = "infrastructure"
    NETWORK = "network"
    DATABASE = "database"
    CUSTOM = "custom"


@dataclass
class MetricPoint:
    """Metric data point."""
    timestamp: datetime
    value: Union[int, float]
    labels: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Metric:
    """Metric definition."""
    name: str
    metric_type: MetricType
    description: str
    unit: Optional[str] = None
    labels: Dict[str, str] = field(default_factory=dict)
    data_points: deque = field(default_factory=lambda: deque(maxlen=10000))
    retention_period: timedelta = timedelta(days=30)
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AlertRule:
    """Alert rule configuration."""
    id: str
    name: str
    description: str
    severity: AlertSeverity
    enabled: bool = True
    
    # Condition configuration
    metric_name: str
    condition: str  # >, <, >=, <=, ==, !=
    threshold: float
    evaluation_window: timedelta = timedelta(minutes=5)
    evaluation_interval: timedelta = timedelta(minutes=1)
    
    # Alert behavior
    for_duration: timedelta = timedelta(minutes=2)
    cooldown_period: timedelta = timedelta(minutes=10)
    max_alerts_per_hour: int = 10
    
    # Notification configuration
    notification_channels: List[NotificationChannel] = field(default_factory=list)
    notification_template: Optional[str] = None
    
    # Grouping and routing
    group_by: List[str] = field(default_factory=list)
    route_to: List[str] = field(default_factory=list)
    
    # Metadata
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class Alert:
    """Active alert instance."""
    id: str
    rule_id: str
    rule_name: str
    severity: AlertSeverity
    status: AlertStatus
    
    # Alert details
    metric_name: str
    current_value: float
    threshold: float
    condition: str
    
    # Timing
    triggered_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    
    # Context
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    
    # Notification tracking
    notifications_sent: List[Dict[str, Any]] = field(default_factory=list)
    escalation_level: int = 0
    
    # Resolution
    resolution_reason: Optional[str] = None
    acknowledged_by: Optional[str] = None
    resolved_by: Optional[str] = None


@dataclass
class HealthCheck:
    """Health check configuration."""
    id: str
    name: str
    description: str
    enabled: bool = True
    
    # Check configuration
    check_type: str  # http, tcp, command, custom
    target: str  # URL, host:port, command, function name
    timeout: timedelta = timedelta(seconds=30)
    interval: timedelta = timedelta(minutes=1)
    
    # HTTP-specific
    http_method: str = "GET"
    http_headers: Dict[str, str] = field(default_factory=dict)
    http_body: Optional[str] = None
    expected_status_codes: List[int] = field(default_factory=lambda: [200])
    expected_response_time: Optional[timedelta] = None
    
    # TCP-specific
    tcp_port: Optional[int] = None
    
    # Command-specific
    command_args: List[str] = field(default_factory=list)
    expected_exit_code: int = 0
    
    # Failure handling
    retry_count: int = 3
    retry_interval: timedelta = timedelta(seconds=10)
    failure_threshold: int = 3
    recovery_threshold: int = 2
    
    # Current state
    current_status: HealthStatus = HealthStatus.UNKNOWN
    last_check_time: Optional[datetime] = None
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    
    # Metadata
    labels: Dict[str, str] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class HealthCheckResult:
    """Health check result."""
    check_id: str
    status: HealthStatus
    response_time: Optional[timedelta] = None
    error_message: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class NotificationConfig:
    """Notification configuration."""
    channel: NotificationChannel
    enabled: bool = True
    
    # Email configuration
    smtp_server: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    email_from: Optional[str] = None
    email_to: List[str] = field(default_factory=list)
    
    # Slack configuration
    slack_webhook_url: Optional[str] = None
    slack_channel: Optional[str] = None
    slack_username: Optional[str] = None
    
    # Webhook configuration
    webhook_url: Optional[str] = None
    webhook_headers: Dict[str, str] = field(default_factory=dict)
    webhook_method: str = "POST"
    
    # SMS configuration
    sms_provider: Optional[str] = None
    sms_api_key: Optional[str] = None
    sms_numbers: List[str] = field(default_factory=list)
    
    # PagerDuty configuration
    pagerduty_integration_key: Optional[str] = None
    pagerduty_service_key: Optional[str] = None
    
    # Rate limiting
    rate_limit: int = 10  # Max notifications per hour
    rate_limit_window: timedelta = timedelta(hours=1)
    
    # Retry configuration
    retry_count: int = 3
    retry_interval: timedelta = timedelta(minutes=1)


@dataclass
class Dashboard:
    """Monitoring dashboard configuration."""
    id: str
    name: str
    description: str
    
    # Dashboard configuration
    panels: List[Dict[str, Any]] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    time_range: Dict[str, Any] = field(default_factory=dict)
    refresh_interval: timedelta = timedelta(seconds=30)
    
    # Access control
    public: bool = False
    allowed_users: List[str] = field(default_factory=list)
    allowed_roles: List[str] = field(default_factory=list)
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class NotificationProvider(ABC):
    """Abstract base class for notification providers."""
    
    @abstractmethod
    async def send_notification(self, alert: Alert, config: NotificationConfig) -> bool:
        """Send notification for alert."""
        pass


class EmailNotificationProvider(NotificationProvider):
    """Email notification provider."""
    
    async def send_notification(self, alert: Alert, config: NotificationConfig) -> bool:
        """Send email notification."""
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = config.email_from
            msg['To'] = ', '.join(config.email_to)
            msg['Subject'] = f"[{alert.severity.value.upper()}] {alert.rule_name}"
            
            # Create email body
            body = f"""
            Alert: {alert.rule_name}
            Severity: {alert.severity.value.upper()}
            Status: {alert.status.value}
            
            Metric: {alert.metric_name}
            Current Value: {alert.current_value}
            Threshold: {alert.threshold}
            Condition: {alert.condition}
            
            Triggered At: {alert.triggered_at.isoformat()}
            
            Labels: {json.dumps(alert.labels, indent=2)}
            Annotations: {json.dumps(alert.annotations, indent=2)}
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(config.smtp_server, config.smtp_port)
            server.starttls()
            server.login(config.smtp_username, config.smtp_password)
            server.send_message(msg)
            server.quit()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return False


class SlackNotificationProvider(NotificationProvider):
    """Slack notification provider."""
    
    async def send_notification(self, alert: Alert, config: NotificationConfig) -> bool:
        """Send Slack notification."""
        try:
            # Create Slack message
            color = {
                AlertSeverity.CRITICAL: "danger",
                AlertSeverity.HIGH: "warning",
                AlertSeverity.MEDIUM: "warning",
                AlertSeverity.LOW: "good",
                AlertSeverity.INFO: "good"
            }.get(alert.severity, "warning")
            
            payload = {
                "username": config.slack_username or "Connect by Snash Monitor",
                "channel": config.slack_channel,
                "attachments": [{
                    "color": color,
                    "title": f"[{alert.severity.value.upper()}] {alert.rule_name}",
                    "fields": [
                        {"title": "Metric", "value": alert.metric_name, "short": True},
                        {"title": "Current Value", "value": str(alert.current_value), "short": True},
                        {"title": "Threshold", "value": str(alert.threshold), "short": True},
                        {"title": "Status", "value": alert.status.value, "short": True},
                        {"title": "Triggered At", "value": alert.triggered_at.isoformat(), "short": False}
                    ],
                    "footer": "Connect by Snash Monitoring",
                    "ts": int(alert.triggered_at.timestamp())
                }]
            }
            
            # Send to Slack
            response = requests.post(config.slack_webhook_url, json=payload, timeout=30)
            response.raise_for_status()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False


class WebhookNotificationProvider(NotificationProvider):
    """Webhook notification provider."""
    
    async def send_notification(self, alert: Alert, config: NotificationConfig) -> bool:
        """Send webhook notification."""
        try:
            # Create webhook payload
            payload = {
                "alert_id": alert.id,
                "rule_id": alert.rule_id,
                "rule_name": alert.rule_name,
                "severity": alert.severity.value,
                "status": alert.status.value,
                "metric_name": alert.metric_name,
                "current_value": alert.current_value,
                "threshold": alert.threshold,
                "condition": alert.condition,
                "triggered_at": alert.triggered_at.isoformat(),
                "labels": alert.labels,
                "annotations": alert.annotations
            }
            
            # Send webhook
            response = requests.request(
                method=config.webhook_method,
                url=config.webhook_url,
                json=payload,
                headers=config.webhook_headers,
                timeout=30
            )
            response.raise_for_status()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
            return False


class MonitoringManager:
    """Comprehensive monitoring and alerting system."""
    
    def __init__(self,
                 working_directory: str,
                 deployment_manager: Optional[DeploymentManager] = None,
                 docker_manager: Optional[DockerManager] = None,
                 kubernetes_manager: Optional[KubernetesManager] = None,
                 cloud_manager: Optional[CloudManager] = None,
                 database_manager: Optional[DatabaseManager] = None):
        """Initialize monitoring manager.
        
        Args:
            working_directory: Base directory for monitoring files
            deployment_manager: Deployment manager instance
            docker_manager: Docker manager instance
            kubernetes_manager: Kubernetes manager instance
            cloud_manager: Cloud manager instance
            database_manager: Database manager instance
        """
        self.working_directory = Path(working_directory)
        self.deployment_manager = deployment_manager
        self.docker_manager = docker_manager
        self.kubernetes_manager = kubernetes_manager
        self.cloud_manager = cloud_manager
        self.database_manager = database_manager
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Monitoring state
        self.metrics: Dict[str, Metric] = {}
        self.alert_rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.health_checks: Dict[str, HealthCheck] = {}
        self.notification_configs: Dict[NotificationChannel, NotificationConfig] = {}
        self.dashboards: Dict[str, Dashboard] = {}
        
        # Notification providers
        self.notification_providers: Dict[NotificationChannel, NotificationProvider] = {
            NotificationChannel.EMAIL: EmailNotificationProvider(),
            NotificationChannel.SLACK: SlackNotificationProvider(),
            NotificationChannel.WEBHOOK: WebhookNotificationProvider()
        }
        
        # Background tasks
        self.metrics_collection_task: Optional[asyncio.Task] = None
        self.alert_evaluation_task: Optional[asyncio.Task] = None
        self.health_check_task: Optional[asyncio.Task] = None
        self.cleanup_task: Optional[asyncio.Task] = None
        
        # Thread pool for blocking operations
        self.thread_pool = ThreadPoolExecutor(max_workers=10)
        
        # Rate limiting for notifications
        self.notification_rate_limits: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        
        # Statistics
        self.stats = {
            'metrics_collected': 0,
            'alerts_triggered': 0,
            'alerts_resolved': 0,
            'notifications_sent': 0,
            'health_checks_performed': 0,
            'health_check_failures': 0,
            'dashboards_created': 0
        }
        
        logger.info("MonitoringManager initialized")
    
    async def start(self):
        """Start monitoring manager."""
        logger.info("Starting MonitoringManager")
        
        # Start background tasks
        self.metrics_collection_task = asyncio.create_task(self._metrics_collection_loop())
        self.alert_evaluation_task = asyncio.create_task(self._alert_evaluation_loop())
        self.health_check_task = asyncio.create_task(self._health_check_loop())
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        logger.info("MonitoringManager started")
    
    async def stop(self):
        """Stop monitoring manager."""
        logger.info("Stopping MonitoringManager")
        
        # Cancel background tasks
        for task in [self.metrics_collection_task, self.alert_evaluation_task, 
                    self.health_check_task, self.cleanup_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        # Shutdown thread pool
        self.thread_pool.shutdown(wait=True)
        
        logger.info("MonitoringManager stopped")
    
    def record_metric(self, name: str, value: Union[int, float], 
                     metric_type: MetricType = MetricType.GAUGE,
                     labels: Optional[Dict[str, str]] = None,
                     timestamp: Optional[datetime] = None):
        """Record metric value.
        
        Args:
            name: Metric name
            value: Metric value
            metric_type: Type of metric
            labels: Optional labels
            timestamp: Optional timestamp (defaults to now)
        """
        if name not in self.metrics:
            self.metrics[name] = Metric(
                name=name,
                metric_type=metric_type,
                description=f"Auto-generated metric: {name}"
            )
        
        metric = self.metrics[name]
        point = MetricPoint(
            timestamp=timestamp or datetime.utcnow(),
            value=value,
            labels=labels or {}
        )
        
        metric.data_points.append(point)
        self.stats['metrics_collected'] += 1
    
    def increment_counter(self, name: str, value: Union[int, float] = 1,
                         labels: Optional[Dict[str, str]] = None):
        """Increment counter metric."""
        current_value = 0
        if name in self.metrics and self.metrics[name].data_points:
            current_value = self.metrics[name].data_points[-1].value
        
        self.record_metric(name, current_value + value, MetricType.COUNTER, labels)
    
    def record_histogram(self, name: str, value: Union[int, float],
                        labels: Optional[Dict[str, str]] = None):
        """Record histogram metric."""
        self.record_metric(name, value, MetricType.HISTOGRAM, labels)
    
    def record_timer(self, name: str, duration: timedelta,
                    labels: Optional[Dict[str, str]] = None):
        """Record timer metric."""
        self.record_metric(name, duration.total_seconds(), MetricType.TIMER, labels)
    
    async def create_alert_rule(self, rule: AlertRule) -> bool:
        """Create alert rule.
        
        Args:
            rule: Alert rule configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating alert rule: {rule.name}")
        
        try:
            # Validate rule
            validation_result = await self.validate_alert_rule(rule)
            if not validation_result['valid']:
                raise Exception(f"Alert rule validation failed: {validation_result['errors']}")
            
            # Set timestamps
            rule.created_at = datetime.utcnow()
            rule.updated_at = rule.created_at
            
            # Save rule
            await self._save_alert_rule(rule)
            
            # Store in memory
            self.alert_rules[rule.id] = rule
            
            logger.info(f"Alert rule created: {rule.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create alert rule {rule.name}: {e}")
            return False
    
    async def validate_alert_rule(self, rule: AlertRule) -> Dict[str, Any]:
        """Validate alert rule configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not rule.name:
            errors.append("Alert rule name is required")
        
        if not rule.metric_name:
            errors.append("Metric name is required")
        
        if rule.condition not in ['>', '<', '>=', '<=', '==', '!=']:
            errors.append("Invalid condition operator")
        
        if rule.evaluation_window.total_seconds() <= 0:
            errors.append("Evaluation window must be positive")
        
        if rule.evaluation_interval.total_seconds() <= 0:
            errors.append("Evaluation interval must be positive")
        
        # Check if metric exists
        if rule.metric_name not in self.metrics:
            warnings.append(f"Metric '{rule.metric_name}' does not exist yet")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def create_health_check(self, health_check: HealthCheck) -> bool:
        """Create health check.
        
        Args:
            health_check: Health check configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating health check: {health_check.name}")
        
        try:
            # Validate health check
            validation_result = await self.validate_health_check(health_check)
            if not validation_result['valid']:
                raise Exception(f"Health check validation failed: {validation_result['errors']}")
            
            # Set timestamps
            health_check.created_at = datetime.utcnow()
            health_check.updated_at = health_check.created_at
            
            # Save health check
            await self._save_health_check(health_check)
            
            # Store in memory
            self.health_checks[health_check.id] = health_check
            
            logger.info(f"Health check created: {health_check.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create health check {health_check.name}: {e}")
            return False
    
    async def validate_health_check(self, health_check: HealthCheck) -> Dict[str, Any]:
        """Validate health check configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not health_check.name:
            errors.append("Health check name is required")
        
        if not health_check.target:
            errors.append("Health check target is required")
        
        if health_check.check_type not in ['http', 'tcp', 'command', 'custom']:
            errors.append("Invalid health check type")
        
        # Type-specific validation
        if health_check.check_type == 'http':
            if not health_check.target.startswith(('http://', 'https://')):
                errors.append("HTTP health check target must be a valid URL")
        
        elif health_check.check_type == 'tcp':
            if not health_check.tcp_port:
                errors.append("TCP health check requires port number")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def configure_notification(self, channel: NotificationChannel, config: NotificationConfig):
        """Configure notification channel.
        
        Args:
            channel: Notification channel
            config: Notification configuration
        """
        self.notification_configs[channel] = config
        logger.info(f"Notification channel configured: {channel.value}")
    
    async def _metrics_collection_loop(self):
        """Background metrics collection loop."""
        while True:
            try:
                await asyncio.sleep(30)  # Collect every 30 seconds
                
                # Collect system metrics
                await self._collect_system_metrics()
                
                # Collect application metrics
                await self._collect_application_metrics()
                
                # Collect infrastructure metrics
                await self._collect_infrastructure_metrics()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection loop: {e}")
    
    async def _collect_system_metrics(self):
        """Collect system metrics."""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            self.record_metric("system.cpu.utilization", cpu_percent, MetricType.GAUGE, {"unit": "percent"})
            
            # Memory metrics
            memory = psutil.virtual_memory()
            self.record_metric("system.memory.utilization", memory.percent, MetricType.GAUGE, {"unit": "percent"})
            self.record_metric("system.memory.available", memory.available, MetricType.GAUGE, {"unit": "bytes"})
            self.record_metric("system.memory.used", memory.used, MetricType.GAUGE, {"unit": "bytes"})
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            self.record_metric("system.disk.utilization", disk_percent, MetricType.GAUGE, {"unit": "percent"})
            self.record_metric("system.disk.free", disk.free, MetricType.GAUGE, {"unit": "bytes"})
            self.record_metric("system.disk.used", disk.used, MetricType.GAUGE, {"unit": "bytes"})
            
            # Network metrics
            network = psutil.net_io_counters()
            self.record_metric("system.network.bytes_sent", network.bytes_sent, MetricType.COUNTER, {"unit": "bytes"})
            self.record_metric("system.network.bytes_recv", network.bytes_recv, MetricType.COUNTER, {"unit": "bytes"})
            
            # Load average (Unix-like systems)
            try:
                load_avg = psutil.getloadavg()
                self.record_metric("system.load.1m", load_avg[0], MetricType.GAUGE)
                self.record_metric("system.load.5m", load_avg[1], MetricType.GAUGE)
                self.record_metric("system.load.15m", load_avg[2], MetricType.GAUGE)
            except AttributeError:
                pass  # Not available on Windows
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")
    
    async def _collect_application_metrics(self):
        """Collect application-specific metrics."""
        try:
            # Process metrics
            process = psutil.Process()
            self.record_metric("application.memory.rss", process.memory_info().rss, MetricType.GAUGE, {"unit": "bytes"})
            self.record_metric("application.memory.vms", process.memory_info().vms, MetricType.GAUGE, {"unit": "bytes"})
            self.record_metric("application.cpu.percent", process.cpu_percent(), MetricType.GAUGE, {"unit": "percent"})
            
            # Thread count
            self.record_metric("application.threads.count", threading.active_count(), MetricType.GAUGE)
            
            # File descriptors (Unix-like systems)
            try:
                self.record_metric("application.fd.count", process.num_fds(), MetricType.GAUGE)
            except AttributeError:
                pass  # Not available on Windows
            
        except Exception as e:
            logger.error(f"Error collecting application metrics: {e}")
    
    async def _collect_infrastructure_metrics(self):
        """Collect infrastructure metrics."""
        try:
            # Docker metrics
            if self.docker_manager:
                containers = await self.docker_manager.list_containers()
                self.record_metric("infrastructure.docker.containers.total", len(containers), MetricType.GAUGE)
                
                running_containers = [c for c in containers if c.get('State') == 'running']
                self.record_metric("infrastructure.docker.containers.running", len(running_containers), MetricType.GAUGE)
            
            # Kubernetes metrics
            if self.kubernetes_manager:
                # Would collect from Kubernetes API
                pass
            
            # Cloud metrics
            if self.cloud_manager:
                # Would collect from cloud provider APIs
                pass
            
        except Exception as e:
            logger.error(f"Error collecting infrastructure metrics: {e}")
    
    async def _alert_evaluation_loop(self):
        """Background alert evaluation loop."""
        while True:
            try:
                await asyncio.sleep(60)  # Evaluate every minute
                
                # Evaluate all alert rules
                for rule in self.alert_rules.values():
                    if rule.enabled:
                        await self._evaluate_alert_rule(rule)
                
                # Check for alert resolution
                await self._check_alert_resolution()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in alert evaluation loop: {e}")
    
    async def _evaluate_alert_rule(self, rule: AlertRule):
        """Evaluate alert rule."""
        try:
            # Get metric data
            metric = self.metrics.get(rule.metric_name)
            if not metric or not metric.data_points:
                return
            
            # Get recent data points within evaluation window
            now = datetime.utcnow()
            window_start = now - rule.evaluation_window
            
            recent_points = [
                point for point in metric.data_points
                if point.timestamp >= window_start
            ]
            
            if not recent_points:
                return
            
            # Calculate current value (average of recent points)
            current_value = statistics.mean([point.value for point in recent_points])
            
            # Evaluate condition
            condition_met = False
            if rule.condition == ">":
                condition_met = current_value > rule.threshold
            elif rule.condition == "<":
                condition_met = current_value < rule.threshold
            elif rule.condition == ">=":
                condition_met = current_value >= rule.threshold
            elif rule.condition == "<=":
                condition_met = current_value <= rule.threshold
            elif rule.condition == "==":
                condition_met = current_value == rule.threshold
            elif rule.condition == "!=":
                condition_met = current_value != rule.threshold
            
            # Check if alert should be triggered
            alert_id = f"{rule.id}_{rule.metric_name}"
            existing_alert = self.active_alerts.get(alert_id)
            
            if condition_met and not existing_alert:
                # Create new alert
                alert = Alert(
                    id=alert_id,
                    rule_id=rule.id,
                    rule_name=rule.name,
                    severity=rule.severity,
                    status=AlertStatus.ACTIVE,
                    metric_name=rule.metric_name,
                    current_value=current_value,
                    threshold=rule.threshold,
                    condition=rule.condition,
                    triggered_at=now,
                    labels=rule.labels.copy(),
                    annotations=rule.annotations.copy()
                )
                
                self.active_alerts[alert_id] = alert
                self.stats['alerts_triggered'] += 1
                
                # Send notifications
                await self._send_alert_notifications(alert, rule)
                
                logger.warning(f"Alert triggered: {rule.name} - {rule.metric_name} {rule.condition} {rule.threshold} (current: {current_value})")
            
        except Exception as e:
            logger.error(f"Error evaluating alert rule {rule.id}: {e}")
    
    async def _check_alert_resolution(self):
        """Check for alert resolution."""
        resolved_alerts = []
        
        for alert_id, alert in self.active_alerts.items():
            if alert.status != AlertStatus.ACTIVE:
                continue
            
            rule = self.alert_rules.get(alert.rule_id)
            if not rule:
                continue
            
            # Get current metric value
            metric = self.metrics.get(alert.metric_name)
            if not metric or not metric.data_points:
                continue
            
            # Get recent data points
            now = datetime.utcnow()
            window_start = now - rule.evaluation_window
            
            recent_points = [
                point for point in metric.data_points
                if point.timestamp >= window_start
            ]
            
            if not recent_points:
                continue
            
            # Calculate current value
            current_value = statistics.mean([point.value for point in recent_points])
            
            # Check if condition is no longer met
            condition_met = False
            if rule.condition == ">":
                condition_met = current_value > rule.threshold
            elif rule.condition == "<":
                condition_met = current_value < rule.threshold
            elif rule.condition == ">=":
                condition_met = current_value >= rule.threshold
            elif rule.condition == "<=":
                condition_met = current_value <= rule.threshold
            elif rule.condition == "==":
                condition_met = current_value == rule.threshold
            elif rule.condition == "!=":
                condition_met = current_value != rule.threshold
            
            if not condition_met:
                # Resolve alert
                alert.status = AlertStatus.RESOLVED
                alert.resolved_at = now
                alert.resolution_reason = "Condition no longer met"
                alert.current_value = current_value
                
                resolved_alerts.append(alert_id)
                self.stats['alerts_resolved'] += 1
                
                # Send resolution notification
                await self._send_resolution_notifications(alert, rule)
                
                logger.info(f"Alert resolved: {rule.name} - {alert.metric_name} (current: {current_value})")
        
        # Remove resolved alerts
        for alert_id in resolved_alerts:
            del self.active_alerts[alert_id]
    
    async def _send_alert_notifications(self, alert: Alert, rule: AlertRule):
        """Send alert notifications."""
        for channel in rule.notification_channels:
            config = self.notification_configs.get(channel)
            if not config or not config.enabled:
                continue
            
            # Check rate limiting
            rate_limit_key = f"{channel.value}:{rule.id}"
            now = datetime.utcnow()
            
            # Clean old entries
            cutoff = now - config.rate_limit_window
            rate_limit_queue = self.notification_rate_limits[rate_limit_key]
            while rate_limit_queue and rate_limit_queue[0] < cutoff:
                rate_limit_queue.popleft()
            
            # Check if rate limit exceeded
            if len(rate_limit_queue) >= config.rate_limit:
                logger.warning(f"Rate limit exceeded for {channel.value} notifications")
                continue
            
            # Send notification
            provider = self.notification_providers.get(channel)
            if provider:
                success = await provider.send_notification(alert, config)
                if success:
                    rate_limit_queue.append(now)
                    alert.notifications_sent.append({
                        'channel': channel.value,
                        'timestamp': now.isoformat(),
                        'success': True
                    })
                    self.stats['notifications_sent'] += 1
                else:
                    alert.notifications_sent.append({
                        'channel': channel.value,
                        'timestamp': now.isoformat(),
                        'success': False
                    })
    
    async def _send_resolution_notifications(self, alert: Alert, rule: AlertRule):
        """Send alert resolution notifications."""
        # Similar to _send_alert_notifications but for resolution
        for channel in rule.notification_channels:
            config = self.notification_configs.get(channel)
            if not config or not config.enabled:
                continue
            
            provider = self.notification_providers.get(channel)
            if provider:
                # Create resolution alert copy
                resolution_alert = Alert(
                    id=f"{alert.id}_resolved",
                    rule_id=alert.rule_id,
                    rule_name=f"[RESOLVED] {alert.rule_name}",
                    severity=AlertSeverity.INFO,
                    status=AlertStatus.RESOLVED,
                    metric_name=alert.metric_name,
                    current_value=alert.current_value,
                    threshold=alert.threshold,
                    condition=alert.condition,
                    triggered_at=alert.resolved_at or datetime.utcnow(),
                    labels=alert.labels,
                    annotations=alert.annotations
                )
                
                await provider.send_notification(resolution_alert, config)
    
    async def _health_check_loop(self):
        """Background health check loop."""
        while True:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                
                # Perform all health checks
                for health_check in self.health_checks.values():
                    if health_check.enabled:
                        await self._perform_health_check(health_check)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
    
    async def _perform_health_check(self, health_check: HealthCheck):
        """Perform individual health check."""
        # Check if it's time to run this health check
        now = datetime.utcnow()
        if (health_check.last_check_time and 
            now - health_check.last_check_time < health_check.interval):
            return
        
        try:
            result = None
            
            if health_check.check_type == "http":
                result = await self._perform_http_health_check(health_check)
            elif health_check.check_type == "tcp":
                result = await self._perform_tcp_health_check(health_check)
            elif health_check.check_type == "command":
                result = await self._perform_command_health_check(health_check)
            elif health_check.check_type == "custom":
                result = await self._perform_custom_health_check(health_check)
            
            if result:
                await self._process_health_check_result(health_check, result)
            
        except Exception as e:
            logger.error(f"Error performing health check {health_check.id}: {e}")
            
            # Create failure result
            result = HealthCheckResult(
                check_id=health_check.id,
                status=HealthStatus.UNHEALTHY,
                error_message=str(e)
            )
            await self._process_health_check_result(health_check, result)
    
    async def _perform_http_health_check(self, health_check: HealthCheck) -> HealthCheckResult:
        """Perform HTTP health check."""
        start_time = time.time()
        
        try:
            response = requests.request(
                method=health_check.http_method,
                url=health_check.target,
                headers=health_check.http_headers,
                data=health_check.http_body,
                timeout=health_check.timeout.total_seconds()
            )
            
            response_time = timedelta(seconds=time.time() - start_time)
            
            # Check status code
            if response.status_code in health_check.expected_status_codes:
                status = HealthStatus.HEALTHY
                
                # Check response time if specified
                if (health_check.expected_response_time and 
                    response_time > health_check.expected_response_time):
                    status = HealthStatus.DEGRADED
                
            else:
                status = HealthStatus.UNHEALTHY
            
            return HealthCheckResult(
                check_id=health_check.id,
                status=status,
                response_time=response_time,
                details={
                    'status_code': response.status_code,
                    'response_size': len(response.content),
                    'headers': dict(response.headers)
                }
            )
            
        except requests.RequestException as e:
            return HealthCheckResult(
                check_id=health_check.id,
                status=HealthStatus.UNHEALTHY,
                response_time=timedelta(seconds=time.time() - start_time),
                error_message=str(e)
            )
    
    async def _perform_tcp_health_check(self, health_check: HealthCheck) -> HealthCheckResult:
        """Perform TCP health check."""
        import socket
        
        start_time = time.time()
        
        try:
            # Parse host and port
            if ':' in health_check.target:
                host, port_str = health_check.target.rsplit(':', 1)
                port = int(port_str)
            else:
                host = health_check.target
                port = health_check.tcp_port
            
            # Create socket connection
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(health_check.timeout.total_seconds())
            
            result = sock.connect_ex((host, port))
            sock.close()
            
            response_time = timedelta(seconds=time.time() - start_time)
            
            if result == 0:
                status = HealthStatus.HEALTHY
            else:
                status = HealthStatus.UNHEALTHY
            
            return HealthCheckResult(
                check_id=health_check.id,
                status=status,
                response_time=response_time,
                details={'connection_result': result}
            )
            
        except Exception as e:
            return HealthCheckResult(
                check_id=health_check.id,
                status=HealthStatus.UNHEALTHY,
                response_time=timedelta(seconds=time.time() - start_time),
                error_message=str(e)
            )
    
    async def _perform_command_health_check(self, health_check: HealthCheck) -> HealthCheckResult:
        """Perform command health check."""
        import subprocess
        
        start_time = time.time()
        
        try:
            # Execute command
            result = subprocess.run(
                [health_check.target] + health_check.command_args,
                timeout=health_check.timeout.total_seconds(),
                capture_output=True,
                text=True
            )
            
            response_time = timedelta(seconds=time.time() - start_time)
            
            if result.returncode == health_check.expected_exit_code:
                status = HealthStatus.HEALTHY
            else:
                status = HealthStatus.UNHEALTHY
            
            return HealthCheckResult(
                check_id=health_check.id,
                status=status,
                response_time=response_time,
                details={
                    'exit_code': result.returncode,
                    'stdout': result.stdout,
                    'stderr': result.stderr
                }
            )
            
        except subprocess.TimeoutExpired:
            return HealthCheckResult(
                check_id=health_check.id,
                status=HealthStatus.UNHEALTHY,
                response_time=timedelta(seconds=time.time() - start_time),
                error_message="Command timed out"
            )
        except Exception as e:
            return HealthCheckResult(
                check_id=health_check.id,
                status=HealthStatus.UNHEALTHY,
                response_time=timedelta(seconds=time.time() - start_time),
                error_message=str(e)
            )
    
    async def _perform_custom_health_check(self, health_check: HealthCheck) -> HealthCheckResult:
        """Perform custom health check."""
        # Implementation would call custom health check functions
        return HealthCheckResult(
            check_id=health_check.id,
            status=HealthStatus.UNKNOWN,
            error_message="Custom health checks not implemented"
        )
    
    async def _process_health_check_result(self, health_check: HealthCheck, result: HealthCheckResult):
        """Process health check result."""
        health_check.last_check_time = datetime.utcnow()
        
        # Update consecutive counters
        if result.status == HealthStatus.HEALTHY:
            health_check.consecutive_successes += 1
            health_check.consecutive_failures = 0
        else:
            health_check.consecutive_failures += 1
            health_check.consecutive_successes = 0
            self.stats['health_check_failures'] += 1
        
        # Determine overall status
        old_status = health_check.current_status
        
        if health_check.consecutive_failures >= health_check.failure_threshold:
            health_check.current_status = result.status
        elif health_check.consecutive_successes >= health_check.recovery_threshold:
            health_check.current_status = HealthStatus.HEALTHY
        
        # Record metrics
        status_value = {
            HealthStatus.HEALTHY: 1,
            HealthStatus.DEGRADED: 0.5,
            HealthStatus.UNHEALTHY: 0,
            HealthStatus.UNKNOWN: -1
        }.get(result.status, -1)
        
        self.record_metric(
            f"health_check.{health_check.id}.status",
            status_value,
            MetricType.GAUGE,
            {'check_name': health_check.name, 'check_type': health_check.check_type}
        )
        
        if result.response_time:
            self.record_metric(
                f"health_check.{health_check.id}.response_time",
                result.response_time.total_seconds(),
                MetricType.HISTOGRAM,
                {'check_name': health_check.name, 'check_type': health_check.check_type}
            )
        
        self.stats['health_checks_performed'] += 1
        
        # Log status changes
        if old_status != health_check.current_status:
            logger.info(f"Health check {health_check.name} status changed: {old_status.value} -> {health_check.current_status.value}")
    
    async def _cleanup_loop(self):
        """Background cleanup loop."""
        while True:
            try:
                await asyncio.sleep(3600)  # Cleanup every hour
                
                # Clean up old metric data
                await self._cleanup_old_metrics()
                
                # Clean up resolved alerts
                await self._cleanup_resolved_alerts()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
    
    async def _cleanup_old_metrics(self):
        """Clean up old metric data."""
        cutoff_time = datetime.utcnow() - timedelta(days=30)  # Keep 30 days
        
        for metric in self.metrics.values():
            # Remove old data points
            while (metric.data_points and 
                   metric.data_points[0].timestamp < cutoff_time):
                metric.data_points.popleft()
    
    async def _cleanup_resolved_alerts(self):
        """Clean up old resolved alerts."""
        # Remove resolved alerts older than 24 hours
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        
        resolved_alerts = [
            alert_id for alert_id, alert in self.active_alerts.items()
            if (alert.status == AlertStatus.RESOLVED and 
                alert.resolved_at and alert.resolved_at < cutoff_time)
        ]
        
        for alert_id in resolved_alerts:
            del self.active_alerts[alert_id]
    
    async def _save_alert_rule(self, rule: AlertRule):
        """Save alert rule to file."""
        rule_file = self.working_directory / f"alert_rule_{rule.id}.yml"
        
        rule_data = {
            'id': rule.id,
            'name': rule.name,
            'description': rule.description,
            'severity': rule.severity.value,
            'enabled': rule.enabled,
            'metric_name': rule.metric_name,
            'condition': rule.condition,
            'threshold': rule.threshold,
            'evaluation_window': rule.evaluation_window.total_seconds(),
            'evaluation_interval': rule.evaluation_interval.total_seconds(),
            'for_duration': rule.for_duration.total_seconds(),
            'cooldown_period': rule.cooldown_period.total_seconds(),
            'max_alerts_per_hour': rule.max_alerts_per_hour,
            'notification_channels': [channel.value for channel in rule.notification_channels],
            'notification_template': rule.notification_template,
            'group_by': rule.group_by,
            'route_to': rule.route_to,
            'labels': rule.labels,
            'annotations': rule.annotations,
            'tags': rule.tags,
            'created_at': rule.created_at.isoformat() if rule.created_at else None,
            'updated_at': rule.updated_at.isoformat() if rule.updated_at else None
        }
        
        rule_file.write_text(yaml.dump(rule_data, default_flow_style=False))
    
    async def _save_health_check(self, health_check: HealthCheck):
        """Save health check to file."""
        check_file = self.working_directory / f"health_check_{health_check.id}.yml"
        
        check_data = {
            'id': health_check.id,
            'name': health_check.name,
            'description': health_check.description,
            'enabled': health_check.enabled,
            'check_type': health_check.check_type,
            'target': health_check.target,
            'timeout': health_check.timeout.total_seconds(),
            'interval': health_check.interval.total_seconds(),
            'http_method': health_check.http_method,
            'http_headers': health_check.http_headers,
            'http_body': health_check.http_body,
            'expected_status_codes': health_check.expected_status_codes,
            'expected_response_time': health_check.expected_response_time.total_seconds() if health_check.expected_response_time else None,
            'tcp_port': health_check.tcp_port,
            'command_args': health_check.command_args,
            'expected_exit_code': health_check.expected_exit_code,
            'retry_count': health_check.retry_count,
            'retry_interval': health_check.retry_interval.total_seconds(),
            'failure_threshold': health_check.failure_threshold,
            'recovery_threshold': health_check.recovery_threshold,
            'labels': health_check.labels,
            'tags': health_check.tags,
            'created_at': health_check.created_at.isoformat() if health_check.created_at else None,
            'updated_at': health_check.updated_at.isoformat() if health_check.updated_at else None
        }
        
        check_file.write_text(yaml.dump(check_data, default_flow_style=False))
    
    def get_monitoring_statistics(self) -> Dict[str, Any]:
        """Get monitoring statistics."""
        active_alerts_by_severity = defaultdict(int)
        for alert in self.active_alerts.values():
            if alert.status == AlertStatus.ACTIVE:
                active_alerts_by_severity[alert.severity.value] += 1
        
        health_checks_by_status = defaultdict(int)
        for health_check in self.health_checks.values():
            health_checks_by_status[health_check.current_status.value] += 1
        
        return {
            'metrics': {
                'total_metrics': len(self.metrics),
                'total_data_points': sum(len(metric.data_points) for metric in self.metrics.values()),
                'metrics_collected': self.stats['metrics_collected']
            },
            'alerts': {
                'total_alert_rules': len(self.alert_rules),
                'active_alerts': len([a for a in self.active_alerts.values() if a.status == AlertStatus.ACTIVE]),
                'total_alerts_triggered': self.stats['alerts_triggered'],
                'total_alerts_resolved': self.stats['alerts_resolved'],
                'alerts_by_severity': dict(active_alerts_by_severity),
                'notifications_sent': self.stats['notifications_sent']
            },
            'health_checks': {
                'total_health_checks': len(self.health_checks),
                'health_checks_performed': self.stats['health_checks_performed'],
                'health_check_failures': self.stats['health_check_failures'],
                'health_checks_by_status': dict(health_checks_by_status)
            },
            'dashboards': {
                'total_dashboards': len(self.dashboards),
                'dashboards_created': self.stats['dashboards_created']
            },
            'notification_channels': list(self.notification_configs.keys())
        }
    
    def export_monitoring_data(self) -> Dict[str, Any]:
        """Export monitoring data."""
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'statistics': self.get_monitoring_statistics(),
            'metrics': {
                name: {
                    'name': metric.name,
                    'type': metric.metric_type.value,
                    'description': metric.description,
                    'unit': metric.unit,
                    'data_points_count': len(metric.data_points),
                    'latest_value': metric.data_points[-1].value if metric.data_points else None,
                    'latest_timestamp': metric.data_points[-1].timestamp.isoformat() if metric.data_points else None
                }
                for name, metric in self.metrics.items()
            },
            'alert_rules': {
                rule.id: {
                    'id': rule.id,
                    'name': rule.name,
                    'description': rule.description,
                    'metric_name': rule.metric_name,
                    'condition': rule.condition,
                    'threshold': rule.threshold,
                    'severity': rule.severity.value,
                    'enabled': rule.enabled,
                    'tags': rule.tags
                }
                for rule in self.alert_rules.values()
            },
            'health_checks': {
                check.id: {
                    'id': check.id,
                    'name': check.name,
                    'description': check.description,
                    'check_type': check.check_type,
                    'target': check.target,
                    'interval': check.interval.total_seconds(),
                    'timeout': check.timeout.total_seconds(),
                    'enabled': check.enabled,
                    'current_status': check.current_status.value,
                    'tags': check.tags
                }
                for check in self.health_checks.values()
            },
            'dashboards': {
                dashboard.id: {
                    'id': dashboard.id,
                    'name': dashboard.name,
                    'description': dashboard.description,
                    'panels_count': len(dashboard.panels),
                    'tags': dashboard.tags
                }
                for dashboard in self.dashboards.values()
            }
        }

    def cleanup_old_data(self, retention_days: int = 7):
        """Clean up old monitoring data."""
        cutoff_time = datetime.utcnow() - timedelta(days=retention_days)
        
        # Clean up old metric data points
        for metric in self.metrics.values():
            metric.data_points = [
                point for point in metric.data_points
                if point.timestamp >= cutoff_time
            ]
        
        # Clean up resolved alerts
        resolved_alerts = [
            alert_id for alert_id, alert in self.active_alerts.items()
            if alert.status == AlertStatus.RESOLVED and alert.resolved_at and alert.resolved_at < cutoff_time
        ]
        
        for alert_id in resolved_alerts:
            del self.active_alerts[alert_id]
        
        logger.info(f"Cleaned up monitoring data: {len(resolved_alerts)} old alerts removed")

    def __del__(self):
        """Cleanup when manager is destroyed."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)