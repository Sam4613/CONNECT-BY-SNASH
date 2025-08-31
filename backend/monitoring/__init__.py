"""Monitoring and Analytics Module for Connect by Snash Framework.

This module provides comprehensive monitoring, analytics, and observability
for the Connect by Snash framework, including:

- System performance monitoring
- User activity tracking
- Workflow execution analytics
- Security event monitoring
- Resource utilization tracking
- Real-time alerting
- Dashboard and reporting

Components:
- MetricsCollector: Collects and aggregates system metrics
- AnalyticsEngine: Processes and analyzes collected data
- AlertManager: Handles alerting and notifications
- DashboardService: Provides monitoring dashboards
- LogAggregator: Centralizes log collection and analysis
"""

from .metrics_collector import MetricsCollector
from .analytics_engine import AnalyticsEngine
from .alert_manager import AlertManager
from .dashboard_service import DashboardService
from .log_aggregator import LogAggregator
from .performance_monitor import PerformanceMonitor
from .security_monitor import SecurityMonitor
from .health_checker import HealthChecker

__version__ = "1.0.0"
__author__ = "Connect by Snash Team"

__all__ = [
    "MetricsCollector",
    "AnalyticsEngine",
    "AlertManager",
    "DashboardService",
    "LogAggregator",
    "PerformanceMonitor",
    "SecurityMonitor",
    "HealthChecker"
]