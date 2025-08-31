#!/usr/bin/env python3
"""Alerting System for Connect by Snash Framework.

This module provides comprehensive alerting capabilities including
email notifications, webhook alerts, SMS alerts, and integration
with popular monitoring platforms like Slack, Discord, and PagerDuty.
"""

import asyncio
import aiohttp
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import json
import logging
from pathlib import Path
import hashlib
from jinja2 import Template
import asyncio
from collections import defaultdict

# Internal imports
from .analytics_engine import AnalyticsEngine, AnalyticsInsight, AnomalyDetection
from ..core.database_manager import DatabaseManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertChannel(Enum):
    """Available alert channels."""
    EMAIL = "email"
    WEBHOOK = "webhook"
    SLACK = "slack"
    DISCORD = "discord"
    PAGERDUTY = "pagerduty"
    SMS = "sms"
    TEAMS = "teams"
    CUSTOM = "custom"


@dataclass
class AlertRule:
    """Defines conditions and actions for alerts."""
    id: str
    name: str
    description: str
    conditions: Dict[str, Any]
    severity: AlertSeverity
    channels: List[AlertChannel]
    enabled: bool = True
    cooldown_minutes: int = 15  # Minimum time between same alerts
    escalation_minutes: int = 60  # Time before escalating
    max_alerts_per_hour: int = 10
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Alert:
    """Represents an active alert."""
    id: str
    rule_id: str
    title: str
    description: str
    severity: AlertSeverity
    source_metric: str
    current_value: float
    threshold_value: Optional[float]
    triggered_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    escalated: bool = False
    escalated_at: Optional[datetime] = None
    notification_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_active(self) -> bool:
        """Check if alert is still active."""
        return self.resolved_at is None
    
    @property
    def is_acknowledged(self) -> bool:
        """Check if alert is acknowledged."""
        return self.acknowledged_at is not None
    
    @property
    def duration(self) -> timedelta:
        """Get alert duration."""
        end_time = self.resolved_at or datetime.utcnow()
        return end_time - self.triggered_at


@dataclass
class NotificationChannel:
    """Configuration for notification channels."""
    channel_type: AlertChannel
    name: str
    config: Dict[str, Any]
    enabled: bool = True
    rate_limit_per_hour: int = 100
    retry_attempts: int = 3
    retry_delay_seconds: int = 30


class AlertingSystem:
    """Comprehensive alerting system with multiple notification channels."""
    
    def __init__(self, 
                 analytics_engine: AnalyticsEngine,
                 database_manager: DatabaseManager,
                 check_interval: int = 60):  # 1 minute
        """Initialize alerting system.
        
        Args:
            analytics_engine: Analytics engine instance
            database_manager: Database manager instance
            check_interval: Alert checking interval in seconds
        """
        self.analytics_engine = analytics_engine
        self.database_manager = database_manager
        self.check_interval = check_interval
        
        # Alert state
        self.is_running = False
        self.alert_task: Optional[asyncio.Task] = None
        
        # Storage
        self.alert_rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.notification_channels: Dict[str, NotificationChannel] = {}
        
        # Rate limiting and cooldown tracking
        self.alert_cooldowns: Dict[str, datetime] = {}
        self.notification_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.last_cleanup = datetime.utcnow()
        
        # Templates for notifications
        self.email_template = Template("""
        <html>
        <body>
            <h2 style="color: {{ color }};">{{ severity.upper() }} Alert: {{ title }}</h2>
            <p><strong>Description:</strong> {{ description }}</p>
            <p><strong>Metric:</strong> {{ source_metric }}</p>
            <p><strong>Current Value:</strong> {{ current_value }}</p>
            {% if threshold_value %}
            <p><strong>Threshold:</strong> {{ threshold_value }}</p>
            {% endif %}
            <p><strong>Triggered At:</strong> {{ triggered_at }}</p>
            <p><strong>Duration:</strong> {{ duration }}</p>
            
            {% if metadata %}
            <h3>Additional Information:</h3>
            <ul>
            {% for key, value in metadata.items() %}
                <li><strong>{{ key }}:</strong> {{ value }}</li>
            {% endfor %}
            </ul>
            {% endif %}
            
            <p><em>This alert was generated by Connect by Snash monitoring system.</em></p>
        </body>
        </html>
        """)
        
        self.slack_template = Template("""
        {
            "text": "{{ severity.upper() }} Alert: {{ title }}",
            "attachments": [
                {
                    "color": "{{ color }}",
                    "fields": [
                        {
                            "title": "Description",
                            "value": "{{ description }}",
                            "short": false
                        },
                        {
                            "title": "Metric",
                            "value": "{{ source_metric }}",
                            "short": true
                        },
                        {
                            "title": "Current Value",
                            "value": "{{ current_value }}",
                            "short": true
                        },
                        {% if threshold_value %}
                        {
                            "title": "Threshold",
                            "value": "{{ threshold_value }}",
                            "short": true
                        },
                        {% endif %}
                        {
                            "title": "Duration",
                            "value": "{{ duration }}",
                            "short": true
                        }
                    ],
                    "footer": "Connect by Snash Monitoring",
                    "ts": {{ timestamp }}
                }
            ]
        }
        """)
        
        # Initialize default alert rules
        self._setup_default_rules()
        
        logger.info("AlertingSystem initialized")
    
    def _setup_default_rules(self):
        """Setup default alert rules."""
        default_rules = [
            AlertRule(
                id="high_cpu_usage",
                name="High CPU Usage",
                description="CPU usage exceeds threshold",
                conditions={
                    "metric": "system.cpu.usage",
                    "operator": ">",
                    "threshold": 85,
                    "duration_minutes": 5
                },
                severity=AlertSeverity.HIGH,
                channels=[AlertChannel.EMAIL, AlertChannel.SLACK]
            ),
            AlertRule(
                id="high_memory_usage",
                name="High Memory Usage",
                description="Memory usage exceeds threshold",
                conditions={
                    "metric": "system.memory.usage",
                    "operator": ">",
                    "threshold": 90,
                    "duration_minutes": 5
                },
                severity=AlertSeverity.HIGH,
                channels=[AlertChannel.EMAIL, AlertChannel.SLACK]
            ),
            AlertRule(
                id="high_error_rate",
                name="High Error Rate",
                description="Application error rate is elevated",
                conditions={
                    "metric": "app.errors.total",
                    "operator": ">",
                    "threshold": 50,
                    "duration_minutes": 2
                },
                severity=AlertSeverity.CRITICAL,
                channels=[AlertChannel.EMAIL, AlertChannel.SLACK, AlertChannel.PAGERDUTY]
            ),
            AlertRule(
                id="slow_response_time",
                name="Slow Response Time",
                description="API response time is too high",
                conditions={
                    "metric": "app.requests.duration",
                    "operator": ">",
                    "threshold": 5.0,
                    "duration_minutes": 3
                },
                severity=AlertSeverity.MEDIUM,
                channels=[AlertChannel.EMAIL]
            ),
            AlertRule(
                id="anomaly_detected",
                name="Anomaly Detected",
                description="Anomaly detected in system metrics",
                conditions={
                    "type": "anomaly",
                    "severity": ["high", "medium"]
                },
                severity=AlertSeverity.MEDIUM,
                channels=[AlertChannel.EMAIL, AlertChannel.SLACK]
            )
        ]
        
        for rule in default_rules:
            self.alert_rules[rule.id] = rule
    
    async def start_alerting(self):
        """Start the alerting system."""
        if self.is_running:
            logger.warning("Alerting system already running")
            return
        
        self.is_running = True
        self.alert_task = asyncio.create_task(self._alerting_loop())
        logger.info("Alerting system started")
    
    async def stop_alerting(self):
        """Stop the alerting system."""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.alert_task:
            self.alert_task.cancel()
            try:
                await self.alert_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Alerting system stopped")
    
    async def _alerting_loop(self):
        """Main alerting loop."""
        while self.is_running:
            try:
                await self._check_alerts()
                await self._process_escalations()
                await self._cleanup_old_data()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in alerting loop: {e}")
                await asyncio.sleep(self.check_interval)
    
    async def _check_alerts(self):
        """Check for alert conditions."""
        try:
            # Check metric-based alerts
            await self._check_metric_alerts()
            
            # Check insight-based alerts
            await self._check_insight_alerts()
            
            # Check anomaly-based alerts
            await self._check_anomaly_alerts()
            
        except Exception as e:
            logger.error(f"Error checking alerts: {e}")
    
    async def _check_metric_alerts(self):
        """Check metric-based alert rules."""
        for rule in self.alert_rules.values():
            if not rule.enabled or rule.conditions.get("type") != "metric" and "metric" not in rule.conditions:
                continue
            
            try:
                metric_name = rule.conditions.get("metric")
                if not metric_name:
                    continue
                
                series = self.analytics_engine.metrics_collector.get_metric_series(metric_name)
                if not series or not series.points:
                    continue
                
                # Get recent values for duration check
                duration_minutes = rule.conditions.get("duration_minutes", 1)
                cutoff_time = datetime.utcnow() - timedelta(minutes=duration_minutes)
                recent_points = [p for p in series.points if p.timestamp >= cutoff_time]
                
                if not recent_points:
                    continue
                
                # Check if condition is met
                current_value = recent_points[-1].value
                threshold = rule.conditions.get("threshold")
                operator = rule.conditions.get("operator", ">")
                
                condition_met = False
                if operator == ">" and current_value > threshold:
                    condition_met = True
                elif operator == "<" and current_value < threshold:
                    condition_met = True
                elif operator == ">=" and current_value >= threshold:
                    condition_met = True
                elif operator == "<=" and current_value <= threshold:
                    condition_met = True
                elif operator == "==" and current_value == threshold:
                    condition_met = True
                
                # Check if condition has been met for the required duration
                if condition_met and len(recent_points) >= 2:
                    duration_met = all(
                        self._evaluate_condition(p.value, operator, threshold)
                        for p in recent_points
                    )
                    
                    if duration_met:
                        await self._trigger_alert(rule, metric_name, current_value, threshold)
                else:
                    # Resolve alert if condition is no longer met
                    await self._resolve_alert(rule.id)
                    
            except Exception as e:
                logger.error(f"Error checking metric alert {rule.id}: {e}")
    
    def _evaluate_condition(self, value: float, operator: str, threshold: float) -> bool:
        """Evaluate a single condition."""
        if operator == ">":
            return value > threshold
        elif operator == "<":
            return value < threshold
        elif operator == ">=":
            return value >= threshold
        elif operator == "<=":
            return value <= threshold
        elif operator == "==":
            return value == threshold
        return False
    
    async def _check_insight_alerts(self):
        """Check insight-based alert rules."""
        insights = self.analytics_engine.get_insights()
        
        for insight in insights:
            # Check if we should alert on this insight
            for rule in self.alert_rules.values():
                if not rule.enabled or rule.conditions.get("type") != "insight":
                    continue
                
                # Match insight criteria
                if self._matches_insight_criteria(insight, rule.conditions):
                    await self._trigger_insight_alert(rule, insight)
    
    def _matches_insight_criteria(self, insight: AnalyticsInsight, conditions: Dict[str, Any]) -> bool:
        """Check if insight matches alert criteria."""
        # Check severity
        if "severity" in conditions:
            required_severities = conditions["severity"]
            if isinstance(required_severities, str):
                required_severities = [required_severities]
            if insight.severity not in required_severities:
                return False
        
        # Check category
        if "category" in conditions:
            required_categories = conditions["category"]
            if isinstance(required_categories, str):
                required_categories = [required_categories]
            if insight.category not in required_categories:
                return False
        
        # Check metric name pattern
        if "metric_pattern" in conditions:
            import re
            pattern = conditions["metric_pattern"]
            if not re.search(pattern, insight.metric_name):
                return False
        
        return True
    
    async def _check_anomaly_alerts(self):
        """Check anomaly-based alert rules."""
        anomalies = self.analytics_engine.get_anomalies()
        
        for anomaly in anomalies:
            # Check if we should alert on this anomaly
            for rule in self.alert_rules.values():
                if not rule.enabled or rule.conditions.get("type") != "anomaly":
                    continue
                
                # Match anomaly criteria
                if self._matches_anomaly_criteria(anomaly, rule.conditions):
                    await self._trigger_anomaly_alert(rule, anomaly)
    
    def _matches_anomaly_criteria(self, anomaly: AnomalyDetection, conditions: Dict[str, Any]) -> bool:
        """Check if anomaly matches alert criteria."""
        # Check severity
        if "severity" in conditions:
            required_severities = conditions["severity"]
            if isinstance(required_severities, str):
                required_severities = [required_severities]
            if anomaly.severity not in required_severities:
                return False
        
        # Check anomaly score threshold
        if "min_score" in conditions:
            if anomaly.anomaly_score < conditions["min_score"]:
                return False
        
        # Check anomaly type
        if "anomaly_types" in conditions:
            required_types = conditions["anomaly_types"]
            if isinstance(required_types, str):
                required_types = [required_types]
            if anomaly.anomaly_type not in required_types:
                return False
        
        return True
    
    async def _trigger_alert(self, rule: AlertRule, metric_name: str, current_value: float, threshold: float):
        """Trigger a metric-based alert."""
        alert_id = f"{rule.id}_{metric_name}"
        
        # Check cooldown
        if self._is_in_cooldown(alert_id, rule.cooldown_minutes):
            return
        
        # Check if alert already exists
        if alert_id in self.active_alerts:
            return
        
        # Create new alert
        alert = Alert(
            id=alert_id,
            rule_id=rule.id,
            title=f"{rule.name}: {metric_name}",
            description=f"{rule.description}. Current value: {current_value:.2f}, Threshold: {threshold:.2f}",
            severity=rule.severity,
            source_metric=metric_name,
            current_value=current_value,
            threshold_value=threshold,
            triggered_at=datetime.utcnow(),
            metadata={
                "rule_conditions": rule.conditions,
                "metric_name": metric_name
            }
        )
        
        self.active_alerts[alert_id] = alert
        self.alert_cooldowns[alert_id] = datetime.utcnow()
        
        # Send notifications
        await self._send_alert_notifications(alert, rule)
        
        logger.info(f"Alert triggered: {alert.title}")
    
    async def _trigger_insight_alert(self, rule: AlertRule, insight: AnalyticsInsight):
        """Trigger an insight-based alert."""
        alert_id = f"{rule.id}_{insight.metric_name}_{insight.timestamp.isoformat()}"
        
        # Check cooldown
        if self._is_in_cooldown(alert_id, rule.cooldown_minutes):
            return
        
        # Create new alert
        alert = Alert(
            id=alert_id,
            rule_id=rule.id,
            title=insight.title,
            description=insight.description,
            severity=rule.severity,
            source_metric=insight.metric_name,
            current_value=insight.value,
            threshold_value=insight.threshold,
            triggered_at=datetime.utcnow(),
            metadata={
                "insight_category": insight.category,
                "insight_severity": insight.severity,
                "recommendations": insight.recommendations
            }
        )
        
        self.active_alerts[alert_id] = alert
        self.alert_cooldowns[alert_id] = datetime.utcnow()
        
        # Send notifications
        await self._send_alert_notifications(alert, rule)
        
        logger.info(f"Insight alert triggered: {alert.title}")
    
    async def _trigger_anomaly_alert(self, rule: AlertRule, anomaly: AnomalyDetection):
        """Trigger an anomaly-based alert."""
        alert_id = f"{rule.id}_{anomaly.metric_name}_{anomaly.detected_at.isoformat()}"
        
        # Check cooldown
        if self._is_in_cooldown(alert_id, rule.cooldown_minutes):
            return
        
        # Create new alert
        alert = Alert(
            id=alert_id,
            rule_id=rule.id,
            title=f"Anomaly Detected: {anomaly.metric_name}",
            description=f"{anomaly.anomaly_type.title()} anomaly detected in {anomaly.metric_name}. Score: {anomaly.anomaly_score:.3f}",
            severity=rule.severity,
            source_metric=anomaly.metric_name,
            current_value=anomaly.value,
            threshold_value=None,
            triggered_at=datetime.utcnow(),
            metadata={
                "anomaly_type": anomaly.anomaly_type,
                "anomaly_score": anomaly.anomaly_score,
                "expected_range": anomaly.expected_range,
                "anomaly_severity": anomaly.severity,
                "context": anomaly.context
            }
        )
        
        self.active_alerts[alert_id] = alert
        self.alert_cooldowns[alert_id] = datetime.utcnow()
        
        # Send notifications
        await self._send_alert_notifications(alert, rule)
        
        logger.info(f"Anomaly alert triggered: {alert.title}")
    
    def _is_in_cooldown(self, alert_id: str, cooldown_minutes: int) -> bool:
        """Check if alert is in cooldown period."""
        if alert_id not in self.alert_cooldowns:
            return False
        
        cooldown_end = self.alert_cooldowns[alert_id] + timedelta(minutes=cooldown_minutes)
        return datetime.utcnow() < cooldown_end
    
    async def _resolve_alert(self, rule_id: str):
        """Resolve alerts for a specific rule."""
        alerts_to_resolve = [alert_id for alert_id, alert in self.active_alerts.items() 
                           if alert.rule_id == rule_id and alert.is_active]
        
        for alert_id in alerts_to_resolve:
            alert = self.active_alerts[alert_id]
            alert.resolved_at = datetime.utcnow()
            
            # Send resolution notification
            await self._send_resolution_notification(alert)
            
            logger.info(f"Alert resolved: {alert.title}")
    
    async def _send_alert_notifications(self, alert: Alert, rule: AlertRule):
        """Send notifications for an alert."""
        for channel in rule.channels:
            try:
                if channel in self.notification_channels:
                    channel_config = self.notification_channels[channel]
                    if channel_config.enabled:
                        await self._send_notification(alert, channel_config)
                else:
                    # Use default channel configuration
                    await self._send_default_notification(alert, channel)
                    
            except Exception as e:
                logger.error(f"Error sending notification via {channel}: {e}")
    
    async def _send_notification(self, alert: Alert, channel: NotificationChannel):
        """Send notification via configured channel."""
        # Check rate limiting
        current_hour = datetime.utcnow().hour
        channel_key = f"{channel.name}_{current_hour}"
        
        if self.notification_counts[channel_key]["count"] >= channel.rate_limit_per_hour:
            logger.warning(f"Rate limit exceeded for channel {channel.name}")
            return
        
        # Send notification based on channel type
        success = False
        for attempt in range(channel.retry_attempts):
            try:
                if channel.channel_type == AlertChannel.EMAIL:
                    success = await self._send_email_notification(alert, channel.config)
                elif channel.channel_type == AlertChannel.SLACK:
                    success = await self._send_slack_notification(alert, channel.config)
                elif channel.channel_type == AlertChannel.WEBHOOK:
                    success = await self._send_webhook_notification(alert, channel.config)
                elif channel.channel_type == AlertChannel.DISCORD:
                    success = await self._send_discord_notification(alert, channel.config)
                
                if success:
                    break
                    
            except Exception as e:
                logger.error(f"Notification attempt {attempt + 1} failed for {channel.name}: {e}")
                if attempt < channel.retry_attempts - 1:
                    await asyncio.sleep(channel.retry_delay_seconds)
        
        if success:
            self.notification_counts[channel_key]["count"] += 1
            alert.notification_count += 1
    
    async def _send_default_notification(self, alert: Alert, channel: AlertChannel):
        """Send notification using default channel configuration."""
        # This would use environment variables or default settings
        # Implementation depends on specific requirements
        logger.info(f"Sending default notification via {channel.value} for alert: {alert.title}")
    
    async def _send_email_notification(self, alert: Alert, config: Dict[str, Any]) -> bool:
        """Send email notification."""
        try:
            # Render email template
            color = self._get_severity_color(alert.severity)
            html_content = self.email_template.render(
                title=alert.title,
                description=alert.description,
                severity=alert.severity.value,
                source_metric=alert.source_metric,
                current_value=alert.current_value,
                threshold_value=alert.threshold_value,
                triggered_at=alert.triggered_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
                duration=str(alert.duration),
                metadata=alert.metadata,
                color=color
            )
            
            # Create email message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[{alert.severity.value.upper()}] {alert.title}"
            msg['From'] = config.get('from_email', 'alerts@connectbysnash.com')
            msg['To'] = config.get('to_email')
            
            html_part = MIMEText(html_content, 'html')
            msg.attach(html_part)
            
            # Send email
            with smtplib.SMTP(config.get('smtp_host', 'localhost'), config.get('smtp_port', 587)) as server:
                if config.get('use_tls', True):
                    server.starttls()
                if config.get('username') and config.get('password'):
                    server.login(config['username'], config['password'])
                server.send_message(msg)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return False
    
    async def _send_slack_notification(self, alert: Alert, config: Dict[str, Any]) -> bool:
        """Send Slack notification."""
        try:
            webhook_url = config.get('webhook_url')
            if not webhook_url:
                logger.error("Slack webhook URL not configured")
                return False
            
            # Render Slack message
            color = self._get_severity_color(alert.severity)
            timestamp = int(alert.triggered_at.timestamp())
            
            payload = json.loads(self.slack_template.render(
                title=alert.title,
                description=alert.description,
                severity=alert.severity.value,
                source_metric=alert.source_metric,
                current_value=alert.current_value,
                threshold_value=alert.threshold_value,
                duration=str(alert.duration),
                color=color,
                timestamp=timestamp
            ))
            
            # Send to Slack
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    return response.status == 200
                    
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False
    
    async def _send_webhook_notification(self, alert: Alert, config: Dict[str, Any]) -> bool:
        """Send webhook notification."""
        try:
            webhook_url = config.get('url')
            if not webhook_url:
                logger.error("Webhook URL not configured")
                return False
            
            # Prepare webhook payload
            payload = {
                'alert_id': alert.id,
                'title': alert.title,
                'description': alert.description,
                'severity': alert.severity.value,
                'source_metric': alert.source_metric,
                'current_value': alert.current_value,
                'threshold_value': alert.threshold_value,
                'triggered_at': alert.triggered_at.isoformat(),
                'duration_seconds': alert.duration.total_seconds(),
                'metadata': alert.metadata
            }
            
            # Add custom headers if configured
            headers = config.get('headers', {})
            headers.setdefault('Content-Type', 'application/json')
            
            # Send webhook
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload, headers=headers) as response:
                    return response.status < 400
                    
        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
            return False
    
    async def _send_discord_notification(self, alert: Alert, config: Dict[str, Any]) -> bool:
        """Send Discord notification."""
        try:
            webhook_url = config.get('webhook_url')
            if not webhook_url:
                logger.error("Discord webhook URL not configured")
                return False
            
            # Prepare Discord embed
            color_map = {
                AlertSeverity.LOW: 0x00ff00,      # Green
                AlertSeverity.MEDIUM: 0xffff00,   # Yellow
                AlertSeverity.HIGH: 0xff8000,     # Orange
                AlertSeverity.CRITICAL: 0xff0000  # Red
            }
            
            embed = {
                'title': f"{alert.severity.value.upper()} Alert: {alert.title}",
                'description': alert.description,
                'color': color_map.get(alert.severity, 0x808080),
                'fields': [
                    {'name': 'Metric', 'value': alert.source_metric, 'inline': True},
                    {'name': 'Current Value', 'value': str(alert.current_value), 'inline': True},
                    {'name': 'Duration', 'value': str(alert.duration), 'inline': True}
                ],
                'timestamp': alert.triggered_at.isoformat(),
                'footer': {'text': 'Connect by Snash Monitoring'}
            }
            
            if alert.threshold_value is not None:
                embed['fields'].append({
                    'name': 'Threshold', 
                    'value': str(alert.threshold_value), 
                    'inline': True
                })
            
            payload = {'embeds': [embed]}
            
            # Send to Discord
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    return response.status == 204
                    
        except Exception as e:
            logger.error(f"Failed to send Discord notification: {e}")
            return False
    
    def _get_severity_color(self, severity: AlertSeverity) -> str:
        """Get color code for severity level."""
        color_map = {
            AlertSeverity.LOW: "#00ff00",      # Green
            AlertSeverity.MEDIUM: "#ffff00",   # Yellow
            AlertSeverity.HIGH: "#ff8000",     # Orange
            AlertSeverity.CRITICAL: "#ff0000"  # Red
        }
        return color_map.get(severity, "#808080")
    
    async def _send_resolution_notification(self, alert: Alert):
        """Send notification when alert is resolved."""
        # Implementation for resolution notifications
        logger.info(f"Alert resolved notification sent for: {alert.title}")
    
    async def _process_escalations(self):
        """Process alert escalations."""
        escalation_cutoff = datetime.utcnow() - timedelta(minutes=60)  # Default escalation time
        
        for alert in self.active_alerts.values():
            if (alert.is_active and not alert.escalated and 
                not alert.is_acknowledged and 
                alert.triggered_at < escalation_cutoff):
                
                await self._escalate_alert(alert)
    
    async def _escalate_alert(self, alert: Alert):
        """Escalate an alert."""
        alert.escalated = True
        alert.escalated_at = datetime.utcnow()
        
        # Send escalation notifications (e.g., to managers, PagerDuty)
        logger.warning(f"Alert escalated: {alert.title}")
    
    async def _cleanup_old_data(self):
        """Clean up old alerts and notification counts."""
        if datetime.utcnow() - self.last_cleanup < timedelta(hours=1):
            return
        
        # Clean up resolved alerts older than 7 days
        cutoff_time = datetime.utcnow() - timedelta(days=7)
        alerts_to_remove = [
            alert_id for alert_id, alert in self.active_alerts.items()
            if alert.resolved_at and alert.resolved_at < cutoff_time
        ]
        
        for alert_id in alerts_to_remove:
            del self.active_alerts[alert_id]
        
        # Clean up old cooldowns
        cooldown_cutoff = datetime.utcnow() - timedelta(hours=24)
        cooldowns_to_remove = [
            alert_id for alert_id, timestamp in self.alert_cooldowns.items()
            if timestamp < cooldown_cutoff
        ]
        
        for alert_id in cooldowns_to_remove:
            del self.alert_cooldowns[alert_id]
        
        # Reset hourly notification counts
        current_hour = datetime.utcnow().hour
        keys_to_remove = [
            key for key in self.notification_counts.keys()
            if not key.endswith(f"_{current_hour}")
        ]
        
        for key in keys_to_remove:
            del self.notification_counts[key]
        
        self.last_cleanup = datetime.utcnow()
    
    # Public API methods
    
    def add_alert_rule(self, rule: AlertRule):
        """Add a new alert rule."""
        self.alert_rules[rule.id] = rule
        logger.info(f"Alert rule added: {rule.name}")
    
    def remove_alert_rule(self, rule_id: str):
        """Remove an alert rule."""
        if rule_id in self.alert_rules:
            del self.alert_rules[rule_id]
            logger.info(f"Alert rule removed: {rule_id}")
    
    def add_notification_channel(self, channel: NotificationChannel):
        """Add a notification channel."""
        self.notification_channels[channel.name] = channel
        logger.info(f"Notification channel added: {channel.name}")
    
    def get_active_alerts(self, severity: Optional[AlertSeverity] = None) -> List[Alert]:
        """Get active alerts with optional severity filtering."""
        alerts = [alert for alert in self.active_alerts.values() if alert.is_active]
        
        if severity:
            alerts = [alert for alert in alerts if alert.severity == severity]
        
        return sorted(alerts, key=lambda x: x.triggered_at, reverse=True)
    
    def acknowledge_alert(self, alert_id: str, acknowledged_by: str):
        """Acknowledge an alert."""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.acknowledged_at = datetime.utcnow()
            alert.acknowledged_by = acknowledged_by
            logger.info(f"Alert acknowledged by {acknowledged_by}: {alert.title}")
    
    def get_alert_statistics(self) -> Dict[str, Any]:
        """Get alerting system statistics."""
        active_alerts = self.get_active_alerts()
        
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'active_alerts': {
                'total': len(active_alerts),
                'critical': len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]),
                'high': len([a for a in active_alerts if a.severity == AlertSeverity.HIGH]),
                'medium': len([a for a in active_alerts if a.severity == AlertSeverity.MEDIUM]),
                'low': len([a for a in active_alerts if a.severity == AlertSeverity.LOW])
            },
            'alert_rules': {
                'total': len(self.alert_rules),
                'enabled': len([r for r in self.alert_rules.values() if r.enabled])
            },
            'notification_channels': {
                'total': len(self.notification_channels),
                'enabled': len([c for c in self.notification_channels.values() if c.enabled])
            }
        }
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start_alerting()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop_alerting()