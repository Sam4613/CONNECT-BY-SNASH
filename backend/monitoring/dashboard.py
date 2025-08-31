#!/usr/bin/env python3
"""Dashboard System for Connect by Snash Framework.

This module provides comprehensive dashboard capabilities including
real-time metrics visualization, system health monitoring,
analytics insights display, and customizable dashboard layouts.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import statistics
import numpy as np
from collections import defaultdict, deque

# Internal imports
from .metrics_collector import MetricsCollector, MetricSeries
from .analytics_engine import AnalyticsEngine, AnalyticsInsight, TrendAnalysis
from .alerting_system import AlertingSystem, Alert, AlertSeverity
from ..core.database_manager import DatabaseManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class WidgetType(Enum):
    """Dashboard widget types."""
    METRIC_GAUGE = "metric_gauge"
    METRIC_CHART = "metric_chart"
    ALERT_LIST = "alert_list"
    SYSTEM_STATUS = "system_status"
    INSIGHT_FEED = "insight_feed"
    TREND_ANALYSIS = "trend_analysis"
    PERFORMANCE_SUMMARY = "performance_summary"
    RESOURCE_UTILIZATION = "resource_utilization"
    ERROR_RATE = "error_rate"
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    CUSTOM_QUERY = "custom_query"
    HEATMAP = "heatmap"
    TOP_METRICS = "top_metrics"
    ANOMALY_DETECTION = "anomaly_detection"


class ChartType(Enum):
    """Chart types for visualization."""
    LINE = "line"
    BAR = "bar"
    AREA = "area"
    PIE = "pie"
    DONUT = "donut"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    GAUGE = "gauge"
    HEATMAP = "heatmap"


@dataclass
class WidgetConfig:
    """Configuration for dashboard widgets."""
    id: str
    title: str
    widget_type: WidgetType
    position: Dict[str, int]  # {"x": 0, "y": 0, "width": 4, "height": 3}
    config: Dict[str, Any] = field(default_factory=dict)
    refresh_interval: int = 30  # seconds
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class DashboardLayout:
    """Dashboard layout configuration."""
    id: str
    name: str
    description: str
    widgets: List[WidgetConfig]
    is_default: bool = False
    created_by: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class DashboardData:
    """Real-time dashboard data."""
    timestamp: datetime
    widget_data: Dict[str, Any]
    system_status: Dict[str, Any]
    alerts_summary: Dict[str, Any]
    performance_metrics: Dict[str, Any]


class DashboardSystem:
    """Comprehensive dashboard system for monitoring and visualization."""
    
    def __init__(self,
                 metrics_collector: MetricsCollector,
                 analytics_engine: AnalyticsEngine,
                 alerting_system: AlertingSystem,
                 database_manager: DatabaseManager,
                 update_interval: int = 30):  # 30 seconds
        """Initialize dashboard system.
        
        Args:
            metrics_collector: MetricsCollector instance
            analytics_engine: AnalyticsEngine instance
            alerting_system: AlertingSystem instance
            database_manager: Database manager instance
            update_interval: Dashboard update interval in seconds
        """
        self.metrics_collector = metrics_collector
        self.analytics_engine = analytics_engine
        self.alerting_system = alerting_system
        self.database_manager = database_manager
        self.update_interval = update_interval
        
        # Dashboard state
        self.is_running = False
        self.update_task: Optional[asyncio.Task] = None
        
        # Storage
        self.layouts: Dict[str, DashboardLayout] = {}
        self.current_data: Optional[DashboardData] = None
        self.data_history: deque = deque(maxlen=1000)  # Keep last 1000 updates
        
        # WebSocket connections for real-time updates
        self.websocket_connections: List[Any] = []
        
        # Initialize default layouts
        self._setup_default_layouts()
        
        logger.info("DashboardSystem initialized")
    
    def _setup_default_layouts(self):
        """Setup default dashboard layouts."""
        # System Overview Dashboard
        system_overview = DashboardLayout(
            id="system_overview",
            name="System Overview",
            description="High-level system health and performance metrics",
            widgets=[
                WidgetConfig(
                    id="system_status",
                    title="System Status",
                    widget_type=WidgetType.SYSTEM_STATUS,
                    position={"x": 0, "y": 0, "width": 6, "height": 3}
                ),
                WidgetConfig(
                    id="active_alerts",
                    title="Active Alerts",
                    widget_type=WidgetType.ALERT_LIST,
                    position={"x": 6, "y": 0, "width": 6, "height": 3},
                    config={"max_alerts": 10}
                ),
                WidgetConfig(
                    id="cpu_usage",
                    title="CPU Usage",
                    widget_type=WidgetType.METRIC_CHART,
                    position={"x": 0, "y": 3, "width": 4, "height": 3},
                    config={
                        "metric": "system.cpu.usage",
                        "chart_type": ChartType.LINE.value,
                        "time_range": "1h"
                    }
                ),
                WidgetConfig(
                    id="memory_usage",
                    title="Memory Usage",
                    widget_type=WidgetType.METRIC_CHART,
                    position={"x": 4, "y": 3, "width": 4, "height": 3},
                    config={
                        "metric": "system.memory.usage",
                        "chart_type": ChartType.LINE.value,
                        "time_range": "1h"
                    }
                ),
                WidgetConfig(
                    id="disk_usage",
                    title="Disk Usage",
                    widget_type=WidgetType.METRIC_GAUGE,
                    position={"x": 8, "y": 3, "width": 4, "height": 3},
                    config={
                        "metric": "system.disk.usage",
                        "min_value": 0,
                        "max_value": 100,
                        "warning_threshold": 80,
                        "critical_threshold": 90
                    }
                ),
                WidgetConfig(
                    id="response_time",
                    title="Response Time",
                    widget_type=WidgetType.RESPONSE_TIME,
                    position={"x": 0, "y": 6, "width": 6, "height": 3},
                    config={
                        "metric": "app.requests.duration",
                        "chart_type": ChartType.LINE.value,
                        "time_range": "1h"
                    }
                ),
                WidgetConfig(
                    id="error_rate",
                    title="Error Rate",
                    widget_type=WidgetType.ERROR_RATE,
                    position={"x": 6, "y": 6, "width": 6, "height": 3},
                    config={
                        "metric": "app.errors.total",
                        "chart_type": ChartType.BAR.value,
                        "time_range": "1h"
                    }
                )
            ],
            is_default=True
        )
        
        # Performance Dashboard
        performance_dashboard = DashboardLayout(
            id="performance",
            name="Performance Monitoring",
            description="Detailed performance metrics and analysis",
            widgets=[
                WidgetConfig(
                    id="performance_summary",
                    title="Performance Summary",
                    widget_type=WidgetType.PERFORMANCE_SUMMARY,
                    position={"x": 0, "y": 0, "width": 12, "height": 2}
                ),
                WidgetConfig(
                    id="throughput",
                    title="Request Throughput",
                    widget_type=WidgetType.THROUGHPUT,
                    position={"x": 0, "y": 2, "width": 6, "height": 4},
                    config={
                        "metric": "app.requests.total",
                        "chart_type": ChartType.AREA.value,
                        "time_range": "4h"
                    }
                ),
                WidgetConfig(
                    id="resource_utilization",
                    title="Resource Utilization",
                    widget_type=WidgetType.RESOURCE_UTILIZATION,
                    position={"x": 6, "y": 2, "width": 6, "height": 4},
                    config={
                        "metrics": ["system.cpu.usage", "system.memory.usage", "system.disk.usage"],
                        "chart_type": ChartType.LINE.value,
                        "time_range": "4h"
                    }
                ),
                WidgetConfig(
                    id="trend_analysis",
                    title="Trend Analysis",
                    widget_type=WidgetType.TREND_ANALYSIS,
                    position={"x": 0, "y": 6, "width": 12, "height": 4}
                )
            ]
        )
        
        # Analytics Dashboard
        analytics_dashboard = DashboardLayout(
            id="analytics",
            name="Analytics & Insights",
            description="AI-powered analytics and insights",
            widgets=[
                WidgetConfig(
                    id="insight_feed",
                    title="Latest Insights",
                    widget_type=WidgetType.INSIGHT_FEED,
                    position={"x": 0, "y": 0, "width": 8, "height": 6},
                    config={"max_insights": 20}
                ),
                WidgetConfig(
                    id="anomaly_detection",
                    title="Anomaly Detection",
                    widget_type=WidgetType.ANOMALY_DETECTION,
                    position={"x": 8, "y": 0, "width": 4, "height": 6},
                    config={"max_anomalies": 15}
                ),
                WidgetConfig(
                    id="top_metrics",
                    title="Top Metrics",
                    widget_type=WidgetType.TOP_METRICS,
                    position={"x": 0, "y": 6, "width": 6, "height": 4},
                    config={"metric_count": 10}
                ),
                WidgetConfig(
                    id="performance_heatmap",
                    title="Performance Heatmap",
                    widget_type=WidgetType.HEATMAP,
                    position={"x": 6, "y": 6, "width": 6, "height": 4},
                    config={
                        "metrics": ["system.cpu.usage", "system.memory.usage", "app.requests.duration"],
                        "time_range": "24h"
                    }
                )
            ]
        )
        
        self.layouts["system_overview"] = system_overview
        self.layouts["performance"] = performance_dashboard
        self.layouts["analytics"] = analytics_dashboard
    
    async def start_dashboard(self):
        """Start the dashboard system."""
        if self.is_running:
            logger.warning("Dashboard system already running")
            return
        
        self.is_running = True
        self.update_task = asyncio.create_task(self._update_loop())
        logger.info("Dashboard system started")
    
    async def stop_dashboard(self):
        """Stop the dashboard system."""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.update_task:
            self.update_task.cancel()
            try:
                await self.update_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Dashboard system stopped")
    
    async def _update_loop(self):
        """Main dashboard update loop."""
        while self.is_running:
            try:
                await self._update_dashboard_data()
                await self._broadcast_updates()
                await asyncio.sleep(self.update_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in dashboard update loop: {e}")
                await asyncio.sleep(self.update_interval)
    
    async def _update_dashboard_data(self):
        """Update dashboard data from all sources."""
        try:
            timestamp = datetime.utcnow()
            
            # Collect data for all widget types
            widget_data = {}
            
            # System status data
            widget_data['system_status'] = await self._get_system_status_data()
            
            # Alerts data
            widget_data['alerts'] = await self._get_alerts_data()
            
            # Metrics data
            widget_data['metrics'] = await self._get_metrics_data()
            
            # Analytics data
            widget_data['analytics'] = await self._get_analytics_data()
            
            # Performance data
            widget_data['performance'] = await self._get_performance_data()
            
            # Create dashboard data object
            dashboard_data = DashboardData(
                timestamp=timestamp,
                widget_data=widget_data,
                system_status=widget_data['system_status'],
                alerts_summary=widget_data['alerts']['summary'],
                performance_metrics=widget_data['performance']
            )
            
            self.current_data = dashboard_data
            self.data_history.append(dashboard_data)
            
        except Exception as e:
            logger.error(f"Error updating dashboard data: {e}")
    
    async def _get_system_status_data(self) -> Dict[str, Any]:
        """Get system status data."""
        try:
            # Get current system metrics
            cpu_series = self.metrics_collector.get_metric_series('system.cpu.usage')
            memory_series = self.metrics_collector.get_metric_series('system.memory.usage')
            disk_series = self.metrics_collector.get_metric_series('system.disk.usage')
            
            cpu_current = cpu_series.get_latest().value if cpu_series and cpu_series.get_latest() else 0
            memory_current = memory_series.get_latest().value if memory_series and memory_series.get_latest() else 0
            disk_current = disk_series.get_latest().value if disk_series and disk_series.get_latest() else 0
            
            # Determine overall system health
            health_score = 100
            status = "healthy"
            
            if cpu_current > 90 or memory_current > 95 or disk_current > 95:
                health_score = 25
                status = "critical"
            elif cpu_current > 70 or memory_current > 80 or disk_current > 85:
                health_score = 60
                status = "warning"
            elif cpu_current > 50 or memory_current > 60 or disk_current > 70:
                health_score = 80
                status = "good"
            
            # Get active alerts count
            active_alerts = self.alerting_system.get_active_alerts()
            critical_alerts = len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL])
            
            if critical_alerts > 0:
                health_score = min(health_score, 30)
                status = "critical"
            
            return {
                'status': status,
                'health_score': health_score,
                'cpu_usage': cpu_current,
                'memory_usage': memory_current,
                'disk_usage': disk_current,
                'active_alerts': len(active_alerts),
                'critical_alerts': critical_alerts,
                'uptime': self._get_system_uptime(),
                'last_updated': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting system status data: {e}")
            return {
                'status': 'unknown',
                'health_score': 0,
                'error': str(e)
            }
    
    async def _get_alerts_data(self) -> Dict[str, Any]:
        """Get alerts data."""
        try:
            active_alerts = self.alerting_system.get_active_alerts()
            
            # Group alerts by severity
            alerts_by_severity = {
                'critical': [a for a in active_alerts if a.severity == AlertSeverity.CRITICAL],
                'high': [a for a in active_alerts if a.severity == AlertSeverity.HIGH],
                'medium': [a for a in active_alerts if a.severity == AlertSeverity.MEDIUM],
                'low': [a for a in active_alerts if a.severity == AlertSeverity.LOW]
            }
            
            # Get recent alerts (last 24 hours)
            recent_cutoff = datetime.utcnow() - timedelta(hours=24)
            recent_alerts = [a for a in active_alerts if a.triggered_at >= recent_cutoff]
            
            # Format alerts for display
            formatted_alerts = []
            for alert in active_alerts[:20]:  # Limit to 20 most recent
                formatted_alerts.append({
                    'id': alert.id,
                    'title': alert.title,
                    'description': alert.description,
                    'severity': alert.severity.value,
                    'source_metric': alert.source_metric,
                    'current_value': alert.current_value,
                    'threshold_value': alert.threshold_value,
                    'triggered_at': alert.triggered_at.isoformat(),
                    'duration': str(alert.duration),
                    'is_acknowledged': alert.is_acknowledged,
                    'acknowledged_by': alert.acknowledged_by
                })
            
            return {
                'summary': {
                    'total': len(active_alerts),
                    'critical': len(alerts_by_severity['critical']),
                    'high': len(alerts_by_severity['high']),
                    'medium': len(alerts_by_severity['medium']),
                    'low': len(alerts_by_severity['low']),
                    'recent_24h': len(recent_alerts)
                },
                'alerts': formatted_alerts,
                'by_severity': {
                    severity: [{
                        'id': a.id,
                        'title': a.title,
                        'triggered_at': a.triggered_at.isoformat(),
                        'duration': str(a.duration)
                    } for a in alerts[:10]]  # Limit to 10 per severity
                    for severity, alerts in alerts_by_severity.items()
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting alerts data: {e}")
            return {'summary': {'total': 0}, 'alerts': [], 'error': str(e)}
    
    async def _get_metrics_data(self) -> Dict[str, Any]:
        """Get metrics data for charts and gauges."""
        try:
            metrics_data = {}
            
            # Get data for common metrics
            common_metrics = [
                'system.cpu.usage',
                'system.memory.usage',
                'system.disk.usage',
                'app.requests.total',
                'app.requests.duration',
                'app.errors.total'
            ]
            
            for metric_name in common_metrics:
                series = self.metrics_collector.get_metric_series(metric_name)
                if series and series.points:
                    # Get data for different time ranges
                    metrics_data[metric_name] = {
                        'current': series.get_latest().value if series.get_latest() else 0,
                        'history_1h': self._get_metric_history(series, hours=1),
                        'history_4h': self._get_metric_history(series, hours=4),
                        'history_24h': self._get_metric_history(series, hours=24),
                        'statistics': self._calculate_metric_statistics(series)
                    }
            
            return metrics_data
            
        except Exception as e:
            logger.error(f"Error getting metrics data: {e}")
            return {}
    
    def _get_metric_history(self, series: MetricSeries, hours: int) -> List[Dict[str, Any]]:
        """Get metric history for specified time range."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        recent_points = [p for p in series.points if p.timestamp >= cutoff_time]
        
        return [{
            'timestamp': p.timestamp.isoformat(),
            'value': p.value
        } for p in recent_points]
    
    def _calculate_metric_statistics(self, series: MetricSeries) -> Dict[str, float]:
        """Calculate statistics for a metric series."""
        if not series.points:
            return {}
        
        values = [p.value for p in series.points]
        
        return {
            'min': min(values),
            'max': max(values),
            'mean': statistics.mean(values),
            'median': statistics.median(values),
            'std_dev': statistics.stdev(values) if len(values) > 1 else 0,
            'percentile_95': np.percentile(values, 95),
            'percentile_99': np.percentile(values, 99)
        }
    
    async def _get_analytics_data(self) -> Dict[str, Any]:
        """Get analytics and insights data."""
        try:
            # Get recent insights
            insights = self.analytics_engine.get_insights()
            
            # Format insights for display
            formatted_insights = []
            for insight in insights[:20]:  # Limit to 20 most recent
                formatted_insights.append({
                    'title': insight.title,
                    'description': insight.description,
                    'severity': insight.severity,
                    'category': insight.category,
                    'metric_name': insight.metric_name,
                    'value': insight.value,
                    'timestamp': insight.timestamp.isoformat(),
                    'recommendations': insight.recommendations
                })
            
            # Get trend analyses
            trend_data = {}
            for metric_name, trend in self.analytics_engine.trend_analyses.items():
                trend_data[metric_name] = {
                    'direction': trend.trend_direction,
                    'strength': trend.trend_strength,
                    'slope': trend.slope,
                    'r_squared': trend.r_squared,
                    'prediction_7d': trend.prediction_7d,
                    'prediction_30d': trend.prediction_30d
                }
            
            # Get anomalies
            anomalies = self.analytics_engine.get_anomalies()
            formatted_anomalies = []
            for anomaly in anomalies[:15]:  # Limit to 15 most recent
                formatted_anomalies.append({
                    'metric_name': anomaly.metric_name,
                    'anomaly_type': anomaly.anomaly_type,
                    'anomaly_score': anomaly.anomaly_score,
                    'detected_at': anomaly.detected_at.isoformat(),
                    'value': anomaly.value,
                    'expected_range': anomaly.expected_range,
                    'severity': anomaly.severity
                })
            
            return {
                'insights': formatted_insights,
                'trends': trend_data,
                'anomalies': formatted_anomalies,
                'summary': self.analytics_engine.get_analytics_summary()
            }
            
        except Exception as e:
            logger.error(f"Error getting analytics data: {e}")
            return {'insights': [], 'trends': {}, 'anomalies': [], 'error': str(e)}
    
    async def _get_performance_data(self) -> Dict[str, Any]:
        """Get performance metrics data."""
        try:
            # Calculate performance scores
            response_time_series = self.metrics_collector.get_metric_series('app.requests.duration')
            error_rate_series = self.metrics_collector.get_metric_series('app.errors.total')
            throughput_series = self.metrics_collector.get_metric_series('app.requests.total')
            
            performance_data = {
                'response_time': {
                    'current': 0,
                    'average_1h': 0,
                    'p95_1h': 0,
                    'p99_1h': 0
                },
                'error_rate': {
                    'current': 0,
                    'average_1h': 0,
                    'total_1h': 0
                },
                'throughput': {
                    'current': 0,
                    'average_1h': 0,
                    'peak_1h': 0
                }
            }
            
            # Response time metrics
            if response_time_series and response_time_series.points:
                current_rt = response_time_series.get_latest().value if response_time_series.get_latest() else 0
                recent_rt = [p.value for p in response_time_series.points[-60:]]  # Last 60 points
                
                performance_data['response_time'] = {
                    'current': current_rt,
                    'average_1h': statistics.mean(recent_rt) if recent_rt else 0,
                    'p95_1h': np.percentile(recent_rt, 95) if recent_rt else 0,
                    'p99_1h': np.percentile(recent_rt, 99) if recent_rt else 0
                }
            
            # Error rate metrics
            if error_rate_series and error_rate_series.points:
                current_errors = error_rate_series.get_latest().value if error_rate_series.get_latest() else 0
                recent_errors = [p.value for p in error_rate_series.points[-60:]]  # Last 60 points
                
                performance_data['error_rate'] = {
                    'current': current_errors,
                    'average_1h': statistics.mean(recent_errors) if recent_errors else 0,
                    'total_1h': sum(recent_errors) if recent_errors else 0
                }
            
            # Throughput metrics
            if throughput_series and throughput_series.points:
                current_throughput = throughput_series.get_latest().value if throughput_series.get_latest() else 0
                recent_throughput = [p.value for p in throughput_series.points[-60:]]  # Last 60 points
                
                performance_data['throughput'] = {
                    'current': current_throughput,
                    'average_1h': statistics.mean(recent_throughput) if recent_throughput else 0,
                    'peak_1h': max(recent_throughput) if recent_throughput else 0
                }
            
            # Calculate overall performance score
            performance_score = self._calculate_performance_score(performance_data)
            performance_data['overall_score'] = performance_score
            
            return performance_data
            
        except Exception as e:
            logger.error(f"Error getting performance data: {e}")
            return {}
    
    def _calculate_performance_score(self, performance_data: Dict[str, Any]) -> int:
        """Calculate overall performance score (0-100)."""
        try:
            score = 100
            
            # Response time impact
            avg_response_time = performance_data.get('response_time', {}).get('average_1h', 0)
            if avg_response_time > 5.0:
                score -= 30
            elif avg_response_time > 2.0:
                score -= 15
            elif avg_response_time > 1.0:
                score -= 5
            
            # Error rate impact
            avg_error_rate = performance_data.get('error_rate', {}).get('average_1h', 0)
            if avg_error_rate > 50:
                score -= 40
            elif avg_error_rate > 10:
                score -= 20
            elif avg_error_rate > 1:
                score -= 10
            
            return max(0, score)
            
        except Exception:
            return 50  # Default score if calculation fails
    
    def _get_system_uptime(self) -> str:
        """Get system uptime (simplified implementation)."""
        # This would typically read from system metrics or process start time
        # For now, return a placeholder
        return "24h 15m"
    
    async def _broadcast_updates(self):
        """Broadcast updates to connected WebSocket clients."""
        if not self.websocket_connections or not self.current_data:
            return
        
        try:
            update_message = {
                'type': 'dashboard_update',
                'timestamp': self.current_data.timestamp.isoformat(),
                'data': {
                    'system_status': self.current_data.system_status,
                    'alerts_summary': self.current_data.alerts_summary,
                    'performance_metrics': self.current_data.performance_metrics
                }
            }
            
            # Send to all connected clients
            disconnected_clients = []
            for websocket in self.websocket_connections:
                try:
                    await websocket.send_text(json.dumps(update_message, default=str))
                except Exception:
                    disconnected_clients.append(websocket)
            
            # Remove disconnected clients
            for client in disconnected_clients:
                self.websocket_connections.remove(client)
                
        except Exception as e:
            logger.error(f"Error broadcasting updates: {e}")
    
    # Public API methods
    
    def add_layout(self, layout: DashboardLayout):
        """Add a new dashboard layout."""
        self.layouts[layout.id] = layout
        logger.info(f"Dashboard layout added: {layout.name}")
    
    def get_layout(self, layout_id: str) -> Optional[DashboardLayout]:
        """Get a dashboard layout by ID."""
        return self.layouts.get(layout_id)
    
    def get_all_layouts(self) -> List[DashboardLayout]:
        """Get all dashboard layouts."""
        return list(self.layouts.values())
    
    def get_current_data(self) -> Optional[DashboardData]:
        """Get current dashboard data."""
        return self.current_data
    
    def get_widget_data(self, widget_id: str, layout_id: str = None) -> Dict[str, Any]:
        """Get data for a specific widget."""
        if not self.current_data:
            return {}
        
        # Find widget configuration
        widget_config = None
        if layout_id and layout_id in self.layouts:
            layout = self.layouts[layout_id]
            widget_config = next((w for w in layout.widgets if w.id == widget_id), None)
        
        if not widget_config:
            return {}
        
        # Return appropriate data based on widget type
        widget_type = widget_config.widget_type
        
        if widget_type == WidgetType.SYSTEM_STATUS:
            return self.current_data.system_status
        elif widget_type == WidgetType.ALERT_LIST:
            return self.current_data.widget_data.get('alerts', {})
        elif widget_type == WidgetType.METRIC_CHART or widget_type == WidgetType.METRIC_GAUGE:
            metric_name = widget_config.config.get('metric')
            if metric_name:
                return self.current_data.widget_data.get('metrics', {}).get(metric_name, {})
        elif widget_type == WidgetType.INSIGHT_FEED:
            return self.current_data.widget_data.get('analytics', {}).get('insights', [])
        elif widget_type == WidgetType.TREND_ANALYSIS:
            return self.current_data.widget_data.get('analytics', {}).get('trends', {})
        elif widget_type == WidgetType.PERFORMANCE_SUMMARY:
            return self.current_data.performance_metrics
        
        return {}
    
    def add_websocket_connection(self, websocket):
        """Add a WebSocket connection for real-time updates."""
        self.websocket_connections.append(websocket)
        logger.info("WebSocket connection added to dashboard")
    
    def remove_websocket_connection(self, websocket):
        """Remove a WebSocket connection."""
        if websocket in self.websocket_connections:
            self.websocket_connections.remove(websocket)
            logger.info("WebSocket connection removed from dashboard")
    
    async def export_dashboard_data(self, format_type: str = 'json', time_range: str = '1h') -> str:
        """Export dashboard data in specified format."""
        try:
            # Determine time range
            if time_range == '1h':
                cutoff_time = datetime.utcnow() - timedelta(hours=1)
            elif time_range == '4h':
                cutoff_time = datetime.utcnow() - timedelta(hours=4)
            elif time_range == '24h':
                cutoff_time = datetime.utcnow() - timedelta(hours=24)
            else:
                cutoff_time = datetime.utcnow() - timedelta(hours=1)
            
            # Filter historical data
            filtered_history = [d for d in self.data_history if d.timestamp >= cutoff_time]
            
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'time_range': time_range,
                'current_data': {
                    'timestamp': self.current_data.timestamp.isoformat() if self.current_data else None,
                    'system_status': self.current_data.system_status if self.current_data else {},
                    'alerts_summary': self.current_data.alerts_summary if self.current_data else {},
                    'performance_metrics': self.current_data.performance_metrics if self.current_data else {}
                },
                'historical_data': [{
                    'timestamp': d.timestamp.isoformat(),
                    'system_status': d.system_status,
                    'alerts_summary': d.alerts_summary,
                    'performance_metrics': d.performance_metrics
                } for d in filtered_history],
                'layouts': [{
                    'id': layout.id,
                    'name': layout.name,
                    'description': layout.description,
                    'widget_count': len(layout.widgets)
                } for layout in self.layouts.values()]
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting dashboard data: {e}")
            return json.dumps({'error': str(e)}, indent=2)
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start_dashboard()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop_dashboard()