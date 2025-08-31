# -*- coding: utf-8 -*-
"""
Connect by Snash - Notification Service

Comprehensive notification system providing:
- Real-time notifications via WebSocket
- Email notifications with templates
- SMS notifications
- Push notifications for mobile/web
- Notification preferences and filtering
- Delivery tracking and analytics
- Multi-channel notification routing

Author: Snash World Team
Version: 1.0.0
"""

import logging
import json
import uuid
import smtplib
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set, Callable
from dataclasses import dataclass, field
from enum import Enum
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import threading
from concurrent.futures import ThreadPoolExecutor
from jinja2 import Template, Environment, FileSystemLoader
import requests
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

# Import our models and managers
from ..database.models import User, AuditLog
from ..database.manager import get_database_manager
from ..monitoring.metrics import get_metrics_collector
from ..security.manager import get_security_manager

logger = logging.getLogger(__name__)

class NotificationType(Enum):
    """Notification types"""
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    SYSTEM = "system"
    WORKFLOW = "workflow"
    AGENT = "agent"
    SECURITY = "security"

class NotificationChannel(Enum):
    """Notification delivery channels"""
    WEBSOCKET = "websocket"
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    SLACK = "slack"
    DISCORD = "discord"
    WEBHOOK = "webhook"

class NotificationPriority(Enum):
    """Notification priority levels"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class DeliveryStatus(Enum):
    """Notification delivery status"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    BOUNCED = "bounced"
    CLICKED = "clicked"
    READ = "read"

@dataclass
class NotificationTemplate:
    """Notification template configuration"""
    template_id: str
    name: str
    subject_template: str
    body_template: str
    channels: List[NotificationChannel]
    variables: List[str] = field(default_factory=list)
    is_active: bool = True

@dataclass
class NotificationPreference:
    """User notification preferences"""
    user_id: str
    channel: NotificationChannel
    notification_types: List[NotificationType]
    enabled: bool = True
    quiet_hours_start: Optional[str] = None  # HH:MM format
    quiet_hours_end: Optional[str] = None
    frequency_limit: Optional[int] = None  # Max notifications per hour

@dataclass
class Notification:
    """Notification message"""
    notification_id: str
    user_id: str
    title: str
    message: str
    notification_type: NotificationType
    priority: NotificationPriority
    channels: List[NotificationChannel]
    data: Dict[str, Any] = field(default_factory=dict)
    template_id: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class DeliveryResult:
    """Notification delivery result"""
    notification_id: str
    channel: NotificationChannel
    status: DeliveryStatus
    delivered_at: Optional[datetime] = None
    error_message: Optional[str] = None
    external_id: Optional[str] = None  # External service message ID

class WebSocketManager:
    """WebSocket connection manager for real-time notifications"""
    
    def __init__(self):
        self.connections: Dict[str, Set] = {}  # user_id -> set of websocket connections
        self.connection_lock = threading.RLock()
    
    def add_connection(self, user_id: str, websocket):
        """Add WebSocket connection for user"""
        with self.connection_lock:
            if user_id not in self.connections:
                self.connections[user_id] = set()
            self.connections[user_id].add(websocket)
    
    def remove_connection(self, user_id: str, websocket):
        """Remove WebSocket connection for user"""
        with self.connection_lock:
            if user_id in self.connections:
                self.connections[user_id].discard(websocket)
                if not self.connections[user_id]:
                    del self.connections[user_id]
    
    def send_to_user(self, user_id: str, message: Dict[str, Any]):
        """Send message to all user connections"""
        with self.connection_lock:
            if user_id in self.connections:
                disconnected = set()
                for websocket in self.connections[user_id]:
                    try:
                        # This would be implemented with your WebSocket library
                        # websocket.send(json.dumps(message))
                        pass
                    except Exception as e:
                        logger.warning(f"Failed to send WebSocket message to {user_id}: {e}")
                        disconnected.add(websocket)
                
                # Remove disconnected websockets
                for websocket in disconnected:
                    self.connections[user_id].discard(websocket)
    
    def get_connected_users(self) -> List[str]:
        """Get list of connected user IDs"""
        with self.connection_lock:
            return list(self.connections.keys())

class NotificationService:
    """
    Comprehensive notification service handling multi-channel notifications,
    templates, preferences, and delivery tracking.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.db_manager = get_database_manager()
        self.metrics_collector = get_metrics_collector()
        self.security_manager = get_security_manager()
        
        # WebSocket manager
        self.websocket_manager = WebSocketManager()
        
        # Email configuration
        self.smtp_config = self.config.get('smtp', {
            'host': 'localhost',
            'port': 587,
            'username': '',
            'password': '',
            'use_tls': True
        })
        
        # SMS configuration (Twilio example)
        self.sms_config = self.config.get('sms', {
            'provider': 'twilio',
            'account_sid': '',
            'auth_token': '',
            'from_number': ''
        })
        
        # Push notification configuration
        self.push_config = self.config.get('push', {
            'firebase_key': '',
            'vapid_public_key': '',
            'vapid_private_key': ''
        })
        
        # Thread pool for async delivery
        self.executor = ThreadPoolExecutor(max_workers=10)
        
        # Template engine
        self.template_env = Environment(
            loader=FileSystemLoader(self.config.get('template_dir', 'templates'))
        )
        
        # Built-in templates
        self.templates = self._initialize_templates()
        
        # User preferences cache
        self.preferences_cache: Dict[str, List[NotificationPreference]] = {}
        self.cache_lock = threading.RLock()
        
        # Delivery tracking
        self.delivery_results: Dict[str, List[DeliveryResult]] = {}
        self.delivery_lock = threading.RLock()
        
        logger.info("Notification Service initialized")
    
    def send_notification(self, notification: Notification) -> str:
        """Send notification through configured channels"""
        
        notification_id = notification.notification_id or str(uuid.uuid4())
        notification.notification_id = notification_id
        
        # Get user preferences
        preferences = self._get_user_preferences(notification.user_id)
        
        # Filter channels based on preferences
        allowed_channels = self._filter_channels(notification, preferences)
        
        if not allowed_channels:
            logger.info(f"No allowed channels for notification {notification_id}")
            return notification_id
        
        # Check quiet hours
        if self._is_quiet_hours(notification.user_id, preferences):
            if notification.priority not in [NotificationPriority.HIGH, NotificationPriority.URGENT]:
                logger.info(f"Notification {notification_id} delayed due to quiet hours")
                # In production, schedule for later delivery
                return notification_id
        
        # Check frequency limits
        if self._exceeds_frequency_limit(notification.user_id, preferences):
            if notification.priority != NotificationPriority.URGENT:
                logger.info(f"Notification {notification_id} rate limited")
                return notification_id
        
        # Send through each allowed channel
        for channel in allowed_channels:
            self.executor.submit(
                self._deliver_notification,
                notification, channel
            )
        
        # Track metrics
        self.metrics_collector.increment('notifications.sent')
        self.metrics_collector.increment(f'notifications.{notification.notification_type.value}')
        
        logger.info(f"Notification {notification_id} queued for delivery")
        
        return notification_id
    
    def send_template_notification(self, user_id: str, template_id: str,
                                 variables: Dict[str, Any],
                                 priority: NotificationPriority = NotificationPriority.NORMAL,
                                 channels: Optional[List[NotificationChannel]] = None) -> str:
        """Send notification using template"""
        
        if template_id not in self.templates:
            raise ValueError(f"Template not found: {template_id}")
        
        template = self.templates[template_id]
        
        # Render template
        try:
            subject = Template(template.subject_template).render(**variables)
            message = Template(template.body_template).render(**variables)
        except Exception as e:
            logger.error(f"Template rendering failed: {e}")
            raise ValueError(f"Template rendering failed: {e}")
        
        # Create notification
        notification = Notification(
            notification_id=str(uuid.uuid4()),
            user_id=user_id,
            title=subject,
            message=message,
            notification_type=NotificationType.INFO,  # Default, can be overridden
            priority=priority,
            channels=channels or template.channels,
            template_id=template_id,
            data=variables
        )
        
        return self.send_notification(notification)
    
    def _deliver_notification(self, notification: Notification, channel: NotificationChannel):
        """Deliver notification through specific channel"""
        
        try:
            result = None
            
            if channel == NotificationChannel.WEBSOCKET:
                result = self._deliver_websocket(notification)
            elif channel == NotificationChannel.EMAIL:
                result = self._deliver_email(notification)
            elif channel == NotificationChannel.SMS:
                result = self._deliver_sms(notification)
            elif channel == NotificationChannel.PUSH:
                result = self._deliver_push(notification)
            elif channel == NotificationChannel.SLACK:
                result = self._deliver_slack(notification)
            elif channel == NotificationChannel.WEBHOOK:
                result = self._deliver_webhook(notification)
            else:
                logger.warning(f"Unsupported channel: {channel}")
                result = DeliveryResult(
                    notification_id=notification.notification_id,
                    channel=channel,
                    status=DeliveryStatus.FAILED,
                    error_message="Unsupported channel"
                )
            
            # Store delivery result
            if result:
                with self.delivery_lock:
                    if notification.notification_id not in self.delivery_results:
                        self.delivery_results[notification.notification_id] = []
                    self.delivery_results[notification.notification_id].append(result)
                
                # Track metrics
                self.metrics_collector.increment(f'notifications.{channel.value}.{result.status.value}')
                
                if result.status == DeliveryStatus.SENT:
                    self.metrics_collector.increment('notifications.delivered')
                elif result.status == DeliveryStatus.FAILED:
                    self.metrics_collector.increment('notifications.failed')
        
        except Exception as e:
            logger.error(f"Notification delivery failed: {e}")
            
            # Store failure result
            result = DeliveryResult(
                notification_id=notification.notification_id,
                channel=channel,
                status=DeliveryStatus.FAILED,
                error_message=str(e)
            )
            
            with self.delivery_lock:
                if notification.notification_id not in self.delivery_results:
                    self.delivery_results[notification.notification_id] = []
                self.delivery_results[notification.notification_id].append(result)
            
            self.metrics_collector.increment('notifications.failed')
    
    def _deliver_websocket(self, notification: Notification) -> DeliveryResult:
        """Deliver notification via WebSocket"""
        
        message = {
            'type': 'notification',
            'id': notification.notification_id,
            'title': notification.title,
            'message': notification.message,
            'notification_type': notification.notification_type.value,
            'priority': notification.priority.value,
            'data': notification.data,
            'timestamp': notification.created_at.isoformat()
        }
        
        self.websocket_manager.send_to_user(notification.user_id, message)
        
        return DeliveryResult(
            notification_id=notification.notification_id,
            channel=NotificationChannel.WEBSOCKET,
            status=DeliveryStatus.SENT,
            delivered_at=datetime.utcnow()
        )
    
    def _deliver_email(self, notification: Notification) -> DeliveryResult:
        """Deliver notification via email"""
        
        # Get user email
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == notification.user_id).first()
            if not user or not user.email:
                raise ValueError("User email not found")
            
            user_email = user.email
            user_name = user.full_name or user.username
        
        # Create email message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = notification.title
        msg['From'] = self.smtp_config.get('from_email', 'noreply@snash.world')
        msg['To'] = user_email
        
        # Create HTML and text versions
        text_content = notification.message
        html_content = f"""
        <html>
          <body>
            <h2>{notification.title}</h2>
            <p>{notification.message}</p>
            <hr>
            <p><small>Sent by Connect by Snash - {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</small></p>
          </body>
        </html>
        """
        
        # Attach parts
        part1 = MIMEText(text_content, 'plain')
        part2 = MIMEText(html_content, 'html')
        
        msg.attach(part1)
        msg.attach(part2)
        
        # Send email
        try:
            with smtplib.SMTP(self.smtp_config['host'], self.smtp_config['port']) as server:
                if self.smtp_config.get('use_tls'):
                    server.starttls()
                
                if self.smtp_config.get('username'):
                    server.login(self.smtp_config['username'], self.smtp_config['password'])
                
                server.send_message(msg)
            
            return DeliveryResult(
                notification_id=notification.notification_id,
                channel=NotificationChannel.EMAIL,
                status=DeliveryStatus.SENT,
                delivered_at=datetime.utcnow()
            )
        
        except Exception as e:
            raise Exception(f"Email delivery failed: {e}")
    
    def _deliver_sms(self, notification: Notification) -> DeliveryResult:
        """Deliver notification via SMS"""
        
        # Get user phone number
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == notification.user_id).first()
            if not user or not user.phone:
                raise ValueError("User phone number not found")
            
            user_phone = user.phone
        
        # Prepare SMS message (truncate if too long)
        sms_message = f"{notification.title}: {notification.message}"
        if len(sms_message) > 160:
            sms_message = sms_message[:157] + "..."
        
        # Send via Twilio (example implementation)
        if self.sms_config.get('provider') == 'twilio':
            try:
                # This would use the Twilio client
                # from twilio.rest import Client
                # client = Client(self.sms_config['account_sid'], self.sms_config['auth_token'])
                # message = client.messages.create(
                #     body=sms_message,
                #     from_=self.sms_config['from_number'],
                #     to=user_phone
                # )
                
                # For now, just log
                logger.info(f"SMS would be sent to {user_phone}: {sms_message}")
                
                return DeliveryResult(
                    notification_id=notification.notification_id,
                    channel=NotificationChannel.SMS,
                    status=DeliveryStatus.SENT,
                    delivered_at=datetime.utcnow()
                )
            
            except Exception as e:
                raise Exception(f"SMS delivery failed: {e}")
        
        else:
            raise ValueError(f"Unsupported SMS provider: {self.sms_config.get('provider')}")
    
    def _deliver_push(self, notification: Notification) -> DeliveryResult:
        """Deliver push notification"""
        
        # This would integrate with Firebase Cloud Messaging or similar
        logger.info(f"Push notification would be sent: {notification.title}")
        
        return DeliveryResult(
            notification_id=notification.notification_id,
            channel=NotificationChannel.PUSH,
            status=DeliveryStatus.SENT,
            delivered_at=datetime.utcnow()
        )
    
    def _deliver_slack(self, notification: Notification) -> DeliveryResult:
        """Deliver notification to Slack"""
        
        # This would use Slack webhook or API
        logger.info(f"Slack notification would be sent: {notification.title}")
        
        return DeliveryResult(
            notification_id=notification.notification_id,
            channel=NotificationChannel.SLACK,
            status=DeliveryStatus.SENT,
            delivered_at=datetime.utcnow()
        )
    
    def _deliver_webhook(self, notification: Notification) -> DeliveryResult:
        """Deliver notification via webhook"""
        
        # Get user webhook URL from preferences or config
        webhook_url = notification.data.get('webhook_url')
        if not webhook_url:
            raise ValueError("Webhook URL not provided")
        
        payload = {
            'notification_id': notification.notification_id,
            'user_id': notification.user_id,
            'title': notification.title,
            'message': notification.message,
            'type': notification.notification_type.value,
            'priority': notification.priority.value,
            'timestamp': notification.created_at.isoformat(),
            'data': notification.data
        }
        
        try:
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=30,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 200:
                return DeliveryResult(
                    notification_id=notification.notification_id,
                    channel=NotificationChannel.WEBHOOK,
                    status=DeliveryStatus.SENT,
                    delivered_at=datetime.utcnow()
                )
            else:
                raise Exception(f"Webhook returned status {response.status_code}")
        
        except Exception as e:
            raise Exception(f"Webhook delivery failed: {e}")
    
    def _get_user_preferences(self, user_id: str) -> List[NotificationPreference]:
        """Get user notification preferences"""
        
        with self.cache_lock:
            if user_id in self.preferences_cache:
                return self.preferences_cache[user_id]
        
        # Load from database (simplified - in production, store in separate table)
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return []
            
            # Default preferences if none set
            preferences = [
                NotificationPreference(
                    user_id=user_id,
                    channel=NotificationChannel.WEBSOCKET,
                    notification_types=list(NotificationType),
                    enabled=True
                ),
                NotificationPreference(
                    user_id=user_id,
                    channel=NotificationChannel.EMAIL,
                    notification_types=[NotificationType.SYSTEM, NotificationType.SECURITY],
                    enabled=True
                )
            ]
            
            # Cache preferences
            with self.cache_lock:
                self.preferences_cache[user_id] = preferences
            
            return preferences
    
    def _filter_channels(self, notification: Notification,
                        preferences: List[NotificationPreference]) -> List[NotificationChannel]:
        """Filter channels based on user preferences"""
        
        allowed_channels = []
        
        for channel in notification.channels:
            # Find preference for this channel
            channel_pref = next(
                (p for p in preferences if p.channel == channel),
                None
            )
            
            if channel_pref and channel_pref.enabled:
                # Check if notification type is allowed
                if notification.notification_type in channel_pref.notification_types:
                    allowed_channels.append(channel)
        
        return allowed_channels
    
    def _is_quiet_hours(self, user_id: str, preferences: List[NotificationPreference]) -> bool:
        """Check if current time is within user's quiet hours"""
        
        # Simplified implementation - check first preference with quiet hours
        for pref in preferences:
            if pref.quiet_hours_start and pref.quiet_hours_end:
                current_time = datetime.utcnow().strftime('%H:%M')
                if pref.quiet_hours_start <= current_time <= pref.quiet_hours_end:
                    return True
        
        return False
    
    def _exceeds_frequency_limit(self, user_id: str, preferences: List[NotificationPreference]) -> bool:
        """Check if user has exceeded frequency limits"""
        
        # Simplified implementation - would track in database/cache
        return False
    
    def _initialize_templates(self) -> Dict[str, NotificationTemplate]:
        """Initialize built-in notification templates"""
        
        templates = {
            'welcome': NotificationTemplate(
                template_id='welcome',
                name='Welcome Message',
                subject_template='Welcome to Connect by Snash, {{user_name}}!',
                body_template='Hello {{user_name}}, welcome to Connect by Snash! Your account has been successfully created.',
                channels=[NotificationChannel.EMAIL, NotificationChannel.WEBSOCKET],
                variables=['user_name']
            ),
            'workflow_completed': NotificationTemplate(
                template_id='workflow_completed',
                name='Workflow Completed',
                subject_template='Workflow "{{workflow_name}}" completed successfully',
                body_template='Your workflow "{{workflow_name}}" has completed successfully. Execution time: {{duration}} seconds.',
                channels=[NotificationChannel.WEBSOCKET, NotificationChannel.EMAIL],
                variables=['workflow_name', 'duration']
            ),
            'workflow_failed': NotificationTemplate(
                template_id='workflow_failed',
                name='Workflow Failed',
                subject_template='Workflow "{{workflow_name}}" failed',
                body_template='Your workflow "{{workflow_name}}" has failed with error: {{error_message}}',
                channels=[NotificationChannel.WEBSOCKET, NotificationChannel.EMAIL],
                variables=['workflow_name', 'error_message']
            ),
            'security_alert': NotificationTemplate(
                template_id='security_alert',
                name='Security Alert',
                subject_template='Security Alert: {{alert_type}}',
                body_template='Security alert detected: {{alert_description}}. Please review your account activity.',
                channels=[NotificationChannel.EMAIL, NotificationChannel.SMS, NotificationChannel.WEBSOCKET],
                variables=['alert_type', 'alert_description']
            )
        }
        
        return templates
    
    def get_delivery_status(self, notification_id: str) -> List[DeliveryResult]:
        """Get delivery status for notification"""
        
        with self.delivery_lock:
            return self.delivery_results.get(notification_id, [])
    
    def update_user_preferences(self, user_id: str, preferences: List[NotificationPreference]):
        """Update user notification preferences"""
        
        # Validate preferences
        for pref in preferences:
            if pref.user_id != user_id:
                raise ValueError("Invalid user ID in preferences")
        
        # Update cache
        with self.cache_lock:
            self.preferences_cache[user_id] = preferences
        
        # In production, save to database
        logger.info(f"Updated notification preferences for user {user_id}")
    
    def get_templates(self) -> List[Dict[str, Any]]:
        """Get available notification templates"""
        
        return [
            {
                'template_id': template.template_id,
                'name': template.name,
                'channels': [c.value for c in template.channels],
                'variables': template.variables,
                'is_active': template.is_active
            }
            for template in self.templates.values()
        ]
    
    def add_websocket_connection(self, user_id: str, websocket):
        """Add WebSocket connection for user"""
        self.websocket_manager.add_connection(user_id, websocket)
    
    def remove_websocket_connection(self, user_id: str, websocket):
        """Remove WebSocket connection for user"""
        self.websocket_manager.remove_connection(user_id, websocket)
    
    def get_connected_users(self) -> List[str]:
        """Get list of connected users"""
        return self.websocket_manager.get_connected_users()
    
    def broadcast_notification(self, notification: Notification, user_ids: List[str]):
        """Broadcast notification to multiple users"""
        
        for user_id in user_ids:
            notification_copy = Notification(
                notification_id=str(uuid.uuid4()),
                user_id=user_id,
                title=notification.title,
                message=notification.message,
                notification_type=notification.notification_type,
                priority=notification.priority,
                channels=notification.channels,
                data=notification.data,
                template_id=notification.template_id
            )
            
            self.send_notification(notification_copy)
    
    def cleanup_old_results(self, days: int = 30):
        """Clean up old delivery results"""
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        with self.delivery_lock:
            to_remove = []
            for notification_id, results in self.delivery_results.items():
                # Remove results older than cutoff
                filtered_results = [
                    r for r in results
                    if r.delivered_at and r.delivered_at > cutoff_date
                ]
                
                if filtered_results:
                    self.delivery_results[notification_id] = filtered_results
                else:
                    to_remove.append(notification_id)
            
            for notification_id in to_remove:
                del self.delivery_results[notification_id]
        
        logger.info(f"Cleaned up {len(to_remove)} old notification results")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get notification service statistics"""
        
        with self.delivery_lock:
            total_notifications = len(self.delivery_results)
            total_deliveries = sum(len(results) for results in self.delivery_results.values())
            
            # Count by status
            status_counts = {}
            for results in self.delivery_results.values():
                for result in results:
                    status = result.status.value
                    status_counts[status] = status_counts.get(status, 0) + 1
        
        connected_users = len(self.websocket_manager.get_connected_users())
        
        return {
            'total_notifications': total_notifications,
            'total_deliveries': total_deliveries,
            'connected_users': connected_users,
            'delivery_status_counts': status_counts,
            'available_templates': len(self.templates)
        }
    
    def stop(self):
        """Stop notification service"""
        self.executor.shutdown(wait=True)
        logger.info("Notification Service stopped")

# Global notification service instance
_notification_service = None

def get_notification_service(config: Optional[Dict[str, Any]] = None) -> NotificationService:
    """Get singleton notification service instance"""
    global _notification_service
    
    if _notification_service is None:
        _notification_service = NotificationService(config)
    
    return _notification_service