#!/usr/bin/env python3
"""Auto-Scaling Manager for Connect by Snash Framework.

This module provides comprehensive auto-scaling capabilities including
metrics-based scaling, predictive scaling, custom scaling policies,
and integration with cloud providers and container orchestrators.
"""

import asyncio
import json
import yaml
import time
import math
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
from collections import defaultdict, deque
import statistics
from abc import ABC, abstractmethod

# Internal imports
from .deployment_manager import DeploymentManager, Environment
from .docker_manager import DockerManager
from .kubernetes_manager import KubernetesManager
from .cloud_manager import CloudManager
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..monitoring.health_checks import HealthCheckSystem
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ScalingDirection(Enum):
    """Scaling direction."""
    UP = "up"
    DOWN = "down"
    NONE = "none"


class ScalingTrigger(Enum):
    """Scaling trigger types."""
    METRIC_BASED = "metric_based"
    SCHEDULE_BASED = "schedule_based"
    PREDICTIVE = "predictive"
    EVENT_BASED = "event_based"
    CUSTOM = "custom"


class MetricType(Enum):
    """Metric types for scaling."""
    CPU_UTILIZATION = "cpu_utilization"
    MEMORY_UTILIZATION = "memory_utilization"
    DISK_UTILIZATION = "disk_utilization"
    NETWORK_IO = "network_io"
    REQUEST_RATE = "request_rate"
    RESPONSE_TIME = "response_time"
    ERROR_RATE = "error_rate"
    QUEUE_LENGTH = "queue_length"
    ACTIVE_CONNECTIONS = "active_connections"
    CUSTOM = "custom"


class ScalingPolicy(Enum):
    """Scaling policy types."""
    TARGET_TRACKING = "target_tracking"
    STEP_SCALING = "step_scaling"
    SIMPLE_SCALING = "simple_scaling"
    PREDICTIVE_SCALING = "predictive_scaling"
    CUSTOM = "custom"


class ScalingStatus(Enum):
    """Scaling operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class MetricThreshold:
    """Metric threshold configuration."""
    metric_type: MetricType
    threshold_value: float
    comparison_operator: str  # >, <, >=, <=, ==
    evaluation_periods: int = 2
    datapoints_to_alarm: int = 2
    statistic: str = "Average"  # Average, Maximum, Minimum, Sum
    unit: Optional[str] = None
    dimensions: Dict[str, str] = field(default_factory=dict)


@dataclass
class ScalingAction:
    """Scaling action configuration."""
    scaling_adjustment: int  # Number of instances to add/remove
    adjustment_type: str = "ChangeInCapacity"  # ChangeInCapacity, ExactCapacity, PercentChangeInCapacity
    cooldown_period: timedelta = timedelta(minutes=5)
    min_adjustment_magnitude: int = 1
    metric_interval_lower_bound: Optional[float] = None
    metric_interval_upper_bound: Optional[float] = None


@dataclass
class ScalingRule:
    """Scaling rule configuration."""
    id: str
    name: str
    trigger: ScalingTrigger
    policy: ScalingPolicy
    enabled: bool = True
    priority: int = 100
    
    # Metric-based scaling
    metric_thresholds: List[MetricThreshold] = field(default_factory=list)
    scaling_actions: List[ScalingAction] = field(default_factory=list)
    
    # Schedule-based scaling
    schedule_expression: Optional[str] = None  # Cron expression
    target_capacity: Optional[int] = None
    
    # Predictive scaling
    prediction_model: Optional[str] = None
    prediction_horizon: timedelta = timedelta(hours=1)
    
    # Event-based scaling
    event_source: Optional[str] = None
    event_pattern: Optional[Dict[str, Any]] = None
    
    # Custom scaling
    custom_function: Optional[str] = None
    custom_parameters: Dict[str, Any] = field(default_factory=dict)
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class ScalingTarget:
    """Scaling target configuration."""
    id: str
    name: str
    resource_type: str  # deployment, service, function, etc.
    resource_id: str
    namespace: Optional[str] = None
    
    # Capacity constraints
    min_capacity: int = 1
    max_capacity: int = 100
    desired_capacity: int = 1
    
    # Scaling configuration
    scale_out_cooldown: timedelta = timedelta(minutes=5)
    scale_in_cooldown: timedelta = timedelta(minutes=10)
    scale_in_protection: bool = False
    
    # Health check configuration
    health_check_grace_period: timedelta = timedelta(minutes=5)
    health_check_type: str = "ELB"  # ELB, EC2
    
    # Termination policies
    termination_policies: List[str] = field(default_factory=lambda: ["Default"])
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class ScalingEvent:
    """Scaling event record."""
    id: str
    target_id: str
    rule_id: str
    direction: ScalingDirection
    trigger: ScalingTrigger
    status: ScalingStatus
    
    # Scaling details
    old_capacity: int
    new_capacity: int
    scaling_adjustment: int
    
    # Metrics and reasons
    trigger_metrics: Dict[str, float] = field(default_factory=dict)
    reason: str = ""
    description: str = ""
    
    # Timing
    triggered_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Error handling
    error_message: Optional[str] = None
    retry_count: int = 0
    
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PredictionModel:
    """Prediction model configuration."""
    id: str
    name: str
    model_type: str  # linear_regression, arima, lstm, prophet
    target_metric: MetricType
    features: List[str] = field(default_factory=list)
    training_window: timedelta = timedelta(days=7)
    prediction_horizon: timedelta = timedelta(hours=1)
    accuracy_threshold: float = 0.8
    model_parameters: Dict[str, Any] = field(default_factory=dict)
    last_trained: Optional[datetime] = None
    accuracy_score: Optional[float] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ScalingProvider(ABC):
    """Abstract base class for scaling providers."""
    
    @abstractmethod
    async def scale_resource(self, target: ScalingTarget, new_capacity: int) -> bool:
        """Scale resource to new capacity."""
        pass
    
    @abstractmethod
    async def get_current_capacity(self, target: ScalingTarget) -> int:
        """Get current resource capacity."""
        pass
    
    @abstractmethod
    async def get_resource_metrics(self, target: ScalingTarget, metric_type: MetricType, 
                                 start_time: datetime, end_time: datetime) -> List[Tuple[datetime, float]]:
        """Get resource metrics."""
        pass


class DockerScalingProvider(ScalingProvider):
    """Docker scaling provider."""
    
    def __init__(self, docker_manager: DockerManager):
        self.docker_manager = docker_manager
    
    async def scale_resource(self, target: ScalingTarget, new_capacity: int) -> bool:
        """Scale Docker service."""
        try:
            # Scale Docker service
            result = await self.docker_manager.scale_service(
                service_name=target.resource_id,
                replicas=new_capacity
            )
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to scale Docker resource {target.resource_id}: {e}")
            return False
    
    async def get_current_capacity(self, target: ScalingTarget) -> int:
        """Get current Docker service capacity."""
        try:
            containers = await self.docker_manager.list_containers(
                filters={'label': f'com.docker.swarm.service.name={target.resource_id}'}
            )
            return len(containers)
        except Exception as e:
            logger.error(f"Failed to get Docker capacity for {target.resource_id}: {e}")
            return 0
    
    async def get_resource_metrics(self, target: ScalingTarget, metric_type: MetricType,
                                 start_time: datetime, end_time: datetime) -> List[Tuple[datetime, float]]:
        """Get Docker resource metrics."""
        # Implementation would collect metrics from Docker stats API
        return []


class KubernetesScalingProvider(ScalingProvider):
    """Kubernetes scaling provider."""
    
    def __init__(self, kubernetes_manager: KubernetesManager):
        self.kubernetes_manager = kubernetes_manager
    
    async def scale_resource(self, target: ScalingTarget, new_capacity: int) -> bool:
        """Scale Kubernetes deployment."""
        try:
            result = await self.kubernetes_manager.scale_deployment(
                deployment_name=target.resource_id,
                namespace=target.namespace or 'default',
                replicas=new_capacity
            )
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to scale Kubernetes resource {target.resource_id}: {e}")
            return False
    
    async def get_current_capacity(self, target: ScalingTarget) -> int:
        """Get current Kubernetes deployment capacity."""
        try:
            deployment = await self.kubernetes_manager.get_deployment_status(
                deployment_name=target.resource_id,
                namespace=target.namespace or 'default'
            )
            return deployment.get('replicas', 0)
        except Exception as e:
            logger.error(f"Failed to get Kubernetes capacity for {target.resource_id}: {e}")
            return 0
    
    async def get_resource_metrics(self, target: ScalingTarget, metric_type: MetricType,
                                 start_time: datetime, end_time: datetime) -> List[Tuple[datetime, float]]:
        """Get Kubernetes resource metrics."""
        # Implementation would collect metrics from Kubernetes metrics API
        return []


class CloudScalingProvider(ScalingProvider):
    """Cloud scaling provider."""
    
    def __init__(self, cloud_manager: CloudManager):
        self.cloud_manager = cloud_manager
    
    async def scale_resource(self, target: ScalingTarget, new_capacity: int) -> bool:
        """Scale cloud resource."""
        try:
            result = await self.cloud_manager.scale_service(
                service_id=target.resource_id,
                desired_capacity=new_capacity
            )
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to scale cloud resource {target.resource_id}: {e}")
            return False
    
    async def get_current_capacity(self, target: ScalingTarget) -> int:
        """Get current cloud resource capacity."""
        try:
            status = await self.cloud_manager.get_service_status(target.resource_id)
            return status.get('current_capacity', 0)
        except Exception as e:
            logger.error(f"Failed to get cloud capacity for {target.resource_id}: {e}")
            return 0
    
    async def get_resource_metrics(self, target: ScalingTarget, metric_type: MetricType,
                                 start_time: datetime, end_time: datetime) -> List[Tuple[datetime, float]]:
        """Get cloud resource metrics."""
        # Implementation would collect metrics from cloud provider APIs
        return []


class AutoScalerManager:
    """Comprehensive auto-scaling management system."""
    
    def __init__(self,
                 working_directory: str,
                 deployment_manager: Optional[DeploymentManager] = None,
                 docker_manager: Optional[DockerManager] = None,
                 kubernetes_manager: Optional[KubernetesManager] = None,
                 cloud_manager: Optional[CloudManager] = None,
                 database_manager: Optional[DatabaseManager] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 health_check_system: Optional[HealthCheckSystem] = None):
        """Initialize auto-scaler manager.
        
        Args:
            working_directory: Base directory for auto-scaler files
            deployment_manager: Deployment manager instance
            docker_manager: Docker manager instance
            kubernetes_manager: Kubernetes manager instance
            cloud_manager: Cloud manager instance
            database_manager: Database manager instance
            metrics_collector: Metrics collector instance
            health_check_system: Health check system instance
        """
        self.working_directory = Path(working_directory)
        self.deployment_manager = deployment_manager
        self.database_manager = database_manager
        self.metrics_collector = metrics_collector
        self.health_check_system = health_check_system
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize scaling providers
        self.scaling_providers: Dict[str, ScalingProvider] = {}
        if docker_manager:
            self.scaling_providers['docker'] = DockerScalingProvider(docker_manager)
        if kubernetes_manager:
            self.scaling_providers['kubernetes'] = KubernetesScalingProvider(kubernetes_manager)
        if cloud_manager:
            self.scaling_providers['cloud'] = CloudScalingProvider(cloud_manager)
        
        # Auto-scaler state
        self.scaling_targets: Dict[str, ScalingTarget] = {}
        self.scaling_rules: Dict[str, ScalingRule] = {}
        self.scaling_events: deque = deque(maxlen=10000)
        self.prediction_models: Dict[str, PredictionModel] = {}
        
        # Metrics history for predictions
        self.metrics_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=10000))
        
        # Custom scaling functions
        self.custom_scaling_functions: Dict[str, Callable] = {}
        
        # Background tasks
        self.scaling_task: Optional[asyncio.Task] = None
        self.metrics_collection_task: Optional[asyncio.Task] = None
        self.prediction_task: Optional[asyncio.Task] = None
        
        # Cooldown tracking
        self.last_scaling_actions: Dict[str, datetime] = {}
        
        # Statistics
        self.stats = {
            'scaling_targets_created': 0,
            'scaling_rules_created': 0,
            'scaling_events_triggered': 0,
            'scale_up_events': 0,
            'scale_down_events': 0,
            'failed_scaling_events': 0,
            'prediction_models_trained': 0,
            'custom_scaling_executions': 0
        }
        
        logger.info("AutoScalerManager initialized")
    
    async def start(self):
        """Start auto-scaler manager."""
        logger.info("Starting AutoScalerManager")
        
        # Start background tasks
        self.scaling_task = asyncio.create_task(self._scaling_loop())
        self.metrics_collection_task = asyncio.create_task(self._metrics_collection_loop())
        self.prediction_task = asyncio.create_task(self._prediction_loop())
        
        logger.info("AutoScalerManager started")
    
    async def stop(self):
        """Stop auto-scaler manager."""
        logger.info("Stopping AutoScalerManager")
        
        # Cancel background tasks
        for task in [self.scaling_task, self.metrics_collection_task, self.prediction_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        logger.info("AutoScalerManager stopped")
    
    async def create_scaling_target(self, target: ScalingTarget) -> bool:
        """Create scaling target.
        
        Args:
            target: Scaling target configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating scaling target: {target.name}")
        
        try:
            # Validate target
            validation_result = await self.validate_scaling_target(target)
            if not validation_result['valid']:
                raise Exception(f"Scaling target validation failed: {validation_result['errors']}")
            
            # Set timestamps
            target.created_at = datetime.utcnow()
            target.updated_at = target.created_at
            
            # Save target
            await self._save_scaling_target(target)
            
            # Store in memory
            self.scaling_targets[target.id] = target
            
            # Update statistics
            self.stats['scaling_targets_created'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('auto_scaler.target.created')
            
            logger.info(f"Scaling target created: {target.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create scaling target {target.name}: {e}")
            return False
    
    async def validate_scaling_target(self, target: ScalingTarget) -> Dict[str, Any]:
        """Validate scaling target configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not target.name:
            errors.append("Scaling target name is required")
        
        if not target.resource_id:
            errors.append("Resource ID is required")
        
        if target.min_capacity < 0:
            errors.append("Minimum capacity must be non-negative")
        
        if target.max_capacity < target.min_capacity:
            errors.append("Maximum capacity must be greater than or equal to minimum capacity")
        
        if not (target.min_capacity <= target.desired_capacity <= target.max_capacity):
            errors.append("Desired capacity must be between minimum and maximum capacity")
        
        # Check if resource exists
        provider = self.scaling_providers.get(target.resource_type)
        if not provider:
            warnings.append(f"No scaling provider available for resource type: {target.resource_type}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def create_scaling_rule(self, rule: ScalingRule) -> bool:
        """Create scaling rule.
        
        Args:
            rule: Scaling rule configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating scaling rule: {rule.name}")
        
        try:
            # Validate rule
            validation_result = await self.validate_scaling_rule(rule)
            if not validation_result['valid']:
                raise Exception(f"Scaling rule validation failed: {validation_result['errors']}")
            
            # Set timestamps
            rule.created_at = datetime.utcnow()
            rule.updated_at = rule.created_at
            
            # Save rule
            await self._save_scaling_rule(rule)
            
            # Store in memory
            self.scaling_rules[rule.id] = rule
            
            # Update statistics
            self.stats['scaling_rules_created'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'auto_scaler.rule.{rule.trigger.value}.created')
            
            logger.info(f"Scaling rule created: {rule.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create scaling rule {rule.name}: {e}")
            return False
    
    async def validate_scaling_rule(self, rule: ScalingRule) -> Dict[str, Any]:
        """Validate scaling rule configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not rule.name:
            errors.append("Scaling rule name is required")
        
        # Metric-based validation
        if rule.trigger == ScalingTrigger.METRIC_BASED:
            if not rule.metric_thresholds:
                errors.append("Metric thresholds are required for metric-based scaling")
            
            if not rule.scaling_actions:
                errors.append("Scaling actions are required for metric-based scaling")
        
        # Schedule-based validation
        elif rule.trigger == ScalingTrigger.SCHEDULE_BASED:
            if not rule.schedule_expression:
                errors.append("Schedule expression is required for schedule-based scaling")
            
            if rule.target_capacity is None:
                errors.append("Target capacity is required for schedule-based scaling")
        
        # Predictive validation
        elif rule.trigger == ScalingTrigger.PREDICTIVE:
            if not rule.prediction_model:
                errors.append("Prediction model is required for predictive scaling")
        
        # Custom validation
        elif rule.trigger == ScalingTrigger.CUSTOM:
            if not rule.custom_function:
                errors.append("Custom function is required for custom scaling")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def _save_scaling_target(self, target: ScalingTarget):
        """Save scaling target to file."""
        target_file = self.working_directory / f"target_{target.id}.yml"
        
        target_data = {
            'id': target.id,
            'name': target.name,
            'resource_type': target.resource_type,
            'resource_id': target.resource_id,
            'namespace': target.namespace,
            'min_capacity': target.min_capacity,
            'max_capacity': target.max_capacity,
            'desired_capacity': target.desired_capacity,
            'scale_out_cooldown': target.scale_out_cooldown.total_seconds(),
            'scale_in_cooldown': target.scale_in_cooldown.total_seconds(),
            'scale_in_protection': target.scale_in_protection,
            'health_check_grace_period': target.health_check_grace_period.total_seconds(),
            'health_check_type': target.health_check_type,
            'termination_policies': target.termination_policies,
            'metadata': target.metadata,
            'tags': target.tags,
            'created_at': target.created_at.isoformat() if target.created_at else None,
            'updated_at': target.updated_at.isoformat() if target.updated_at else None
        }
        
        target_file.write_text(yaml.dump(target_data, default_flow_style=False))
    
    async def _save_scaling_rule(self, rule: ScalingRule):
        """Save scaling rule to file."""
        rule_file = self.working_directory / f"rule_{rule.id}.yml"
        
        rule_data = {
            'id': rule.id,
            'name': rule.name,
            'trigger': rule.trigger.value,
            'policy': rule.policy.value,
            'enabled': rule.enabled,
            'priority': rule.priority,
            'schedule_expression': rule.schedule_expression,
            'target_capacity': rule.target_capacity,
            'prediction_model': rule.prediction_model,
            'prediction_horizon': rule.prediction_horizon.total_seconds() if rule.prediction_horizon else None,
            'event_source': rule.event_source,
            'event_pattern': rule.event_pattern,
            'custom_function': rule.custom_function,
            'custom_parameters': rule.custom_parameters,
            'metadata': rule.metadata,
            'tags': rule.tags,
            'created_at': rule.created_at.isoformat() if rule.created_at else None,
            'updated_at': rule.updated_at.isoformat() if rule.updated_at else None
        }
        
        # Save metric thresholds
        if rule.metric_thresholds:
            rule_data['metric_thresholds'] = []
            for threshold in rule.metric_thresholds:
                threshold_data = {
                    'metric_type': threshold.metric_type.value,
                    'threshold_value': threshold.threshold_value,
                    'comparison_operator': threshold.comparison_operator,
                    'evaluation_periods': threshold.evaluation_periods,
                    'datapoints_to_alarm': threshold.datapoints_to_alarm,
                    'statistic': threshold.statistic,
                    'unit': threshold.unit,
                    'dimensions': threshold.dimensions
                }
                rule_data['metric_thresholds'].append(threshold_data)
        
        # Save scaling actions
        if rule.scaling_actions:
            rule_data['scaling_actions'] = []
            for action in rule.scaling_actions:
                action_data = {
                    'scaling_adjustment': action.scaling_adjustment,
                    'adjustment_type': action.adjustment_type,
                    'cooldown_period': action.cooldown_period.total_seconds(),
                    'min_adjustment_magnitude': action.min_adjustment_magnitude,
                    'metric_interval_lower_bound': action.metric_interval_lower_bound,
                    'metric_interval_upper_bound': action.metric_interval_upper_bound
                }
                rule_data['scaling_actions'].append(action_data)
        
        rule_file.write_text(yaml.dump(rule_data, default_flow_style=False))
    
    async def _scaling_loop(self):
        """Main scaling evaluation loop."""
        while True:
            try:
                await asyncio.sleep(30)  # Evaluate every 30 seconds
                
                # Evaluate all scaling rules
                for rule in self.scaling_rules.values():
                    if rule.enabled:
                        await self._evaluate_scaling_rule(rule)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in scaling loop: {e}")
    
    async def _evaluate_scaling_rule(self, rule: ScalingRule):
        """Evaluate scaling rule and trigger scaling if needed."""
        try:
            scaling_decision = None
            
            if rule.trigger == ScalingTrigger.METRIC_BASED:
                scaling_decision = await self._evaluate_metric_based_rule(rule)
            
            elif rule.trigger == ScalingTrigger.SCHEDULE_BASED:
                scaling_decision = await self._evaluate_schedule_based_rule(rule)
            
            elif rule.trigger == ScalingTrigger.PREDICTIVE:
                scaling_decision = await self._evaluate_predictive_rule(rule)
            
            elif rule.trigger == ScalingTrigger.EVENT_BASED:
                scaling_decision = await self._evaluate_event_based_rule(rule)
            
            elif rule.trigger == ScalingTrigger.CUSTOM:
                scaling_decision = await self._evaluate_custom_rule(rule)
            
            if scaling_decision:
                await self._execute_scaling_decision(rule, scaling_decision)
        
        except Exception as e:
            logger.error(f"Error evaluating scaling rule {rule.id}: {e}")
    
    async def _evaluate_metric_based_rule(self, rule: ScalingRule) -> Optional[Dict[str, Any]]:
        """Evaluate metric-based scaling rule."""
        # Get current metrics for all thresholds
        threshold_breaches = []
        
        for threshold in rule.metric_thresholds:
            # Get recent metric values
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=threshold.evaluation_periods)
            
            # Collect metrics from all targets (simplified)
            metric_values = []
            for target in self.scaling_targets.values():
                provider = self.scaling_providers.get(target.resource_type)
                if provider:
                    values = await provider.get_resource_metrics(
                        target, threshold.metric_type, start_time, end_time
                    )
                    metric_values.extend([v[1] for v in values])
            
            if not metric_values:
                continue
            
            # Calculate statistic
            if threshold.statistic == "Average":
                metric_value = statistics.mean(metric_values)
            elif threshold.statistic == "Maximum":
                metric_value = max(metric_values)
            elif threshold.statistic == "Minimum":
                metric_value = min(metric_values)
            elif threshold.statistic == "Sum":
                metric_value = sum(metric_values)
            else:
                metric_value = statistics.mean(metric_values)
            
            # Check threshold breach
            breach = False
            if threshold.comparison_operator == ">":
                breach = metric_value > threshold.threshold_value
            elif threshold.comparison_operator == "<":
                breach = metric_value < threshold.threshold_value
            elif threshold.comparison_operator == ">=":
                breach = metric_value >= threshold.threshold_value
            elif threshold.comparison_operator == "<=":
                breach = metric_value <= threshold.threshold_value
            elif threshold.comparison_operator == "==":
                breach = metric_value == threshold.threshold_value
            
            if breach:
                threshold_breaches.append({
                    'threshold': threshold,
                    'metric_value': metric_value,
                    'breach_magnitude': abs(metric_value - threshold.threshold_value)
                })
        
        # Determine scaling action
        if threshold_breaches:
            # Find the most appropriate scaling action
            for action in rule.scaling_actions:
                # Check if action applies to current breach
                applicable = True
                
                for breach in threshold_breaches:
                    breach_magnitude = breach['breach_magnitude']
                    
                    if action.metric_interval_lower_bound is not None:
                        if breach_magnitude < action.metric_interval_lower_bound:
                            applicable = False
                            break
                    
                    if action.metric_interval_upper_bound is not None:
                        if breach_magnitude > action.metric_interval_upper_bound:
                            applicable = False
                            break
                
                if applicable:
                    direction = ScalingDirection.UP if action.scaling_adjustment > 0 else ScalingDirection.DOWN
                    
                    return {
                        'direction': direction,
                        'adjustment': action.scaling_adjustment,
                        'adjustment_type': action.adjustment_type,
                        'cooldown_period': action.cooldown_period,
                        'trigger_metrics': {breach['threshold'].metric_type.value: breach['metric_value'] for breach in threshold_breaches},
                        'reason': f"Metric threshold breached: {', '.join([f'{b["threshold"].metric_type.value}={b["metric_value"]}' for b in threshold_breaches])}"
                    }
        
        return None
    
    async def _evaluate_schedule_based_rule(self, rule: ScalingRule) -> Optional[Dict[str, Any]]:
        """Evaluate schedule-based scaling rule."""
        # Implementation would parse cron expression and check if it's time to scale
        # For now, return None (no scaling needed)
        return None
    
    async def _evaluate_predictive_rule(self, rule: ScalingRule) -> Optional[Dict[str, Any]]:
        """Evaluate predictive scaling rule."""
        # Implementation would use prediction models to forecast scaling needs
        # For now, return None (no scaling needed)
        return None
    
    async def _evaluate_event_based_rule(self, rule: ScalingRule) -> Optional[Dict[str, Any]]:
        """Evaluate event-based scaling rule."""
        # Implementation would check for specific events
        # For now, return None (no scaling needed)
        return None
    
    async def _evaluate_custom_rule(self, rule: ScalingRule) -> Optional[Dict[str, Any]]:
        """Evaluate custom scaling rule."""
        custom_function = self.custom_scaling_functions.get(rule.custom_function)
        if custom_function:
            try:
                result = await custom_function(rule, self.scaling_targets, rule.custom_parameters)
                self.stats['custom_scaling_executions'] += 1
                return result
            except Exception as e:
                logger.error(f"Error executing custom scaling function {rule.custom_function}: {e}")
        
        return None
    
    async def _execute_scaling_decision(self, rule: ScalingRule, decision: Dict[str, Any]):
        """Execute scaling decision."""
        # Find applicable targets (simplified - would use rule target selectors)
        applicable_targets = list(self.scaling_targets.values())
        
        for target in applicable_targets:
            # Check cooldown period
            last_scaling = self.last_scaling_actions.get(target.id)
            if last_scaling:
                cooldown = decision.get('cooldown_period', target.scale_out_cooldown)
                if datetime.utcnow() - last_scaling < cooldown:
                    continue
            
            # Get current capacity
            provider = self.scaling_providers.get(target.resource_type)
            if not provider:
                continue
            
            current_capacity = await provider.get_current_capacity(target)
            
            # Calculate new capacity
            adjustment = decision['adjustment']
            adjustment_type = decision.get('adjustment_type', 'ChangeInCapacity')
            
            if adjustment_type == 'ChangeInCapacity':
                new_capacity = current_capacity + adjustment
            elif adjustment_type == 'ExactCapacity':
                new_capacity = adjustment
            elif adjustment_type == 'PercentChangeInCapacity':
                new_capacity = current_capacity + int(current_capacity * adjustment / 100)
            else:
                new_capacity = current_capacity + adjustment
            
            # Apply capacity constraints
            new_capacity = max(target.min_capacity, min(target.max_capacity, new_capacity))
            
            # Skip if no change needed
            if new_capacity == current_capacity:
                continue
            
            # Create scaling event
            event = ScalingEvent(
                id=f"scale_{target.id}_{int(time.time())}",
                target_id=target.id,
                rule_id=rule.id,
                direction=decision['direction'],
                trigger=rule.trigger,
                status=ScalingStatus.PENDING,
                old_capacity=current_capacity,
                new_capacity=new_capacity,
                scaling_adjustment=new_capacity - current_capacity,
                trigger_metrics=decision.get('trigger_metrics', {}),
                reason=decision.get('reason', ''),
                description=f"Scaling {target.name} from {current_capacity} to {new_capacity} instances"
            )
            
            # Execute scaling
            await self._execute_scaling_event(event, target, provider)
    
    async def _execute_scaling_event(self, event: ScalingEvent, target: ScalingTarget, provider: ScalingProvider):
        """Execute scaling event."""
        logger.info(f"Executing scaling event: {event.description}")
        
        try:
            # Update event status
            event.status = ScalingStatus.IN_PROGRESS
            event.started_at = datetime.utcnow()
            
            # Perform scaling
            success = await provider.scale_resource(target, event.new_capacity)
            
            if success:
                # Update event status
                event.status = ScalingStatus.COMPLETED
                event.completed_at = datetime.utcnow()
                
                # Update target desired capacity
                target.desired_capacity = event.new_capacity
                target.updated_at = datetime.utcnow()
                
                # Record last scaling action
                self.last_scaling_actions[target.id] = datetime.utcnow()
                
                # Update statistics
                self.stats['scaling_events_triggered'] += 1
                if event.direction == ScalingDirection.UP:
                    self.stats['scale_up_events'] += 1
                else:
                    self.stats['scale_down_events'] += 1
                
                # Send metrics
                if self.metrics_collector:
                    self.metrics_collector.increment_counter(f'auto_scaler.scaling.{event.direction.value}')
                    self.metrics_collector.record_histogram('auto_scaler.scaling.adjustment', abs(event.scaling_adjustment))
                
                logger.info(f"Scaling event completed: {event.description}")
            else:
                # Update event status
                event.status = ScalingStatus.FAILED
                event.error_message = "Scaling operation failed"
                event.completed_at = datetime.utcnow()
                
                # Update statistics
                self.stats['failed_scaling_events'] += 1
                
                logger.error(f"Scaling event failed: {event.description}")
        
        except Exception as e:
            # Update event status
            event.status = ScalingStatus.FAILED
            event.error_message = str(e)
            event.completed_at = datetime.utcnow()
            
            # Update statistics
            self.stats['failed_scaling_events'] += 1
            
            logger.error(f"Error executing scaling event {event.id}: {e}")
        
        finally:
            # Store event
            self.scaling_events.append(event)
    
    async def _metrics_collection_loop(self):
        """Background metrics collection loop."""
        while True:
            try:
                await asyncio.sleep(60)  # Collect every minute
                
                # Collect metrics for all targets
                for target in self.scaling_targets.values():
                    await self._collect_target_metrics(target)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection loop: {e}")
    
    async def _collect_target_metrics(self, target: ScalingTarget):
        """Collect metrics for scaling target."""
        provider = self.scaling_providers.get(target.resource_type)
        if not provider:
            return
        
        try:
            # Collect various metrics
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=5)
            
            for metric_type in MetricType:
                if metric_type == MetricType.CUSTOM:
                    continue
                
                metrics = await provider.get_resource_metrics(target, metric_type, start_time, end_time)
                
                # Store metrics in history
                metric_key = f"{target.id}:{metric_type.value}"
                for timestamp, value in metrics:
                    self.metrics_history[metric_key].append((timestamp, value))
        
        except Exception as e:
            logger.error(f"Error collecting metrics for target {target.id}: {e}")
    
    async def _prediction_loop(self):
        """Background prediction model training and execution loop."""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Train and update prediction models
                for model in self.prediction_models.values():
                    await self._train_prediction_model(model)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in prediction loop: {e}")
    
    async def _train_prediction_model(self, model: PredictionModel):
        """Train prediction model."""
        try:
            # Implementation would train ML models using historical metrics
            # For now, just update last trained timestamp
            model.last_trained = datetime.utcnow()
            model.accuracy_score = 0.85  # Simulated accuracy
            
            self.stats['prediction_models_trained'] += 1
            
            logger.info(f"Prediction model trained: {model.name}")
        
        except Exception as e:
            logger.error(f"Error training prediction model {model.id}: {e}")
    
    def add_custom_scaling_function(self, function_name: str, function: Callable):
        """Add custom scaling function.
        
        Args:
            function_name: Function name
            function: Custom scaling function
        """
        self.custom_scaling_functions[function_name] = function
        logger.info(f"Custom scaling function added: {function_name}")
    
    def get_scaling_statistics(self, target_id: Optional[str] = None) -> Dict[str, Any]:
        """Get scaling statistics."""
        if target_id:
            # Target-specific statistics
            target = self.scaling_targets.get(target_id)
            if not target:
                return {}
            
            target_events = [e for e in self.scaling_events if e.target_id == target_id]
            successful_events = [e for e in target_events if e.status == ScalingStatus.COMPLETED]
            failed_events = [e for e in target_events if e.status == ScalingStatus.FAILED]
            
            return {
                'target_id': target_id,
                'target_name': target.name,
                'resource_type': target.resource_type,
                'current_capacity': target.desired_capacity,
                'min_capacity': target.min_capacity,
                'max_capacity': target.max_capacity,
                'total_scaling_events': len(target_events),
                'successful_events': len(successful_events),
                'failed_events': len(failed_events),
                'success_rate': (len(successful_events) / len(target_events) * 100) if target_events else 0,
                'scale_up_events': len([e for e in target_events if e.direction == ScalingDirection.UP]),
                'scale_down_events': len([e for e in target_events if e.direction == ScalingDirection.DOWN]),
                'avg_scaling_adjustment': statistics.mean([abs(e.scaling_adjustment) for e in successful_events]) if successful_events else 0,
                'last_scaling_event': max([e.triggered_at for e in target_events]) if target_events else None,
                'created_at': target.created_at.isoformat() if target.created_at else None
            }
        else:
            # Global statistics
            total_events = len(self.scaling_events)
            successful_events = len([e for e in self.scaling_events if e.status == ScalingStatus.COMPLETED])
            failed_events = len([e for e in self.scaling_events if e.status == ScalingStatus.FAILED])
            
            return {
                'total_scaling_targets': len(self.scaling_targets),
                'total_scaling_rules': len(self.scaling_rules),
                'total_scaling_events': total_events,
                'successful_events': successful_events,
                'failed_events': failed_events,
                'success_rate': (successful_events / total_events * 100) if total_events else 0,
                'scale_up_events': self.stats['scale_up_events'],
                'scale_down_events': self.stats['scale_down_events'],
                'prediction_models': len(self.prediction_models),
                'custom_scaling_functions': len(self.custom_scaling_functions),
                'scaling_providers': list(self.scaling_providers.keys()),
                'triggers_used': {trigger.value: len([r for r in self.scaling_rules.values() if r.trigger == trigger]) for trigger in ScalingTrigger},
                'policies_used': {policy.value: len([r for r in self.scaling_rules.values() if r.policy == policy]) for policy in ScalingPolicy}
            }
    
    def export_auto_scaler_data(self, target_id: Optional[str] = None) -> Dict[str, Any]:
        """Export auto-scaler data.
        
        Args:
            target_id: Optional target ID filter
            
        Returns:
            dict: Exported auto-scaler data
        """
        data = {
            'timestamp': datetime.utcnow().isoformat(),
            'statistics': self.get_scaling_statistics(target_id),
            'scaling_targets': [],
            'scaling_rules': [],
            'scaling_events': [],
            'prediction_models': []
        }
        
        # Export scaling targets
        for target in self.scaling_targets.values():
            if target_id is None or target.id == target_id:
                target_data = {
                    'id': target.id,
                    'name': target.name,
                    'resource_type': target.resource_type,
                    'resource_id': target.resource_id,
                    'namespace': target.namespace,
                    'min_capacity': target.min_capacity,
                    'max_capacity': target.max_capacity,
                    'desired_capacity': target.desired_capacity,
                    'scale_out_cooldown': target.scale_out_cooldown.total_seconds(),
                    'scale_in_cooldown': target.scale_in_cooldown.total_seconds(),
                    'scale_in_protection': target.scale_in_protection,
                    'tags': target.tags,
                    'created_at': target.created_at.isoformat() if target.created_at else None
                }
                data['scaling_targets'].append(target_data)
        
        # Export scaling rules
        for rule in self.scaling_rules.values():
            rule_data = {
                'id': rule.id,
                'name': rule.name,
                'trigger': rule.trigger.value,
                'policy': rule.policy.value,
                'enabled': rule.enabled,
                'priority': rule.priority,
                'metric_thresholds': len(rule.metric_thresholds),
                'scaling_actions': len(rule.scaling_actions),
                'tags': rule.tags,
                'created_at': rule.created_at.isoformat() if rule.created_at else None
            }
            data['scaling_rules'].append(rule_data)
        
        # Export recent scaling events
        recent_events = [e for e in self.scaling_events if e.triggered_at > datetime.utcnow() - timedelta(days=7)]
        for event in recent_events[-1000:]:  # Last 1000 events
            if target_id is None or event.target_id == target_id:
                event_data = {
                    'id': event.id,
                    'target_id': event.target_id,
                    'rule_id': event.rule_id,
                    'direction': event.direction.value,
                    'trigger': event.trigger.value,
                    'status': event.status.value,
                    'old_capacity': event.old_capacity,
                    'new_capacity': event.new_capacity,
                    'scaling_adjustment': event.scaling_adjustment,
                    'reason': event.reason,
                    'triggered_at': event.triggered_at.isoformat(),
                    'completed_at': event.completed_at.isoformat() if event.completed_at else None,
                    'error_message': event.error_message
                }
                data['scaling_events'].append(event_data)
        
        # Export prediction models
        for model in self.prediction_models.values():
            model_data = {
                'id': model.id,
                'name': model.name,
                'model_type': model.model_type,
                'target_metric': model.target_metric.value,
                'accuracy_score': model.accuracy_score,
                'last_trained': model.last_trained.isoformat() if model.last_trained else None,
                'created_at': model.created_at.isoformat() if model.created_at else None
            }
            data['prediction_models'].append(model_data)
        
        return data
    
    def __del__(self):
        """Cleanup on destruction."""
        # Cancel background tasks
        for task in [self.scaling_task, self.metrics_collection_task, self.prediction_task]:
            if task and not task.done():
                task.cancel()
        
        # Clear sensitive data
        self.custom_scaling_functions.clear()
        self.metrics_history.clear()