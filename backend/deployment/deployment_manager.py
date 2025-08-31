#!/usr/bin/env python3
"""Deployment Manager for Connect by Snash Framework.

This module provides comprehensive deployment orchestration capabilities including
multi-environment deployments, rollback mechanisms, health monitoring,
and integration with various deployment strategies.
"""

import asyncio
import json
import yaml
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import hashlib
import subprocess
from collections import defaultdict

# Internal imports
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..monitoring.alerting_system import AlertingSystem
from ..utils.logger import get_logger

logger = get_logger(__name__)


class DeploymentStatus(Enum):
    """Deployment status levels."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DEPLOYED = "deployed"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class DeploymentStrategy(Enum):
    """Deployment strategy types."""
    ROLLING_UPDATE = "rolling_update"
    BLUE_GREEN = "blue_green"
    CANARY = "canary"
    RECREATE = "recreate"
    A_B_TESTING = "a_b_testing"


class Environment(Enum):
    """Deployment environments."""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"
    PREVIEW = "preview"


class Platform(Enum):
    """Deployment platforms."""
    DOCKER = "docker"
    KUBERNETES = "kubernetes"
    AWS_ECS = "aws_ecs"
    AWS_LAMBDA = "aws_lambda"
    AZURE_CONTAINER = "azure_container"
    GCP_CLOUD_RUN = "gcp_cloud_run"
    HEROKU = "heroku"
    VERCEL = "vercel"
    NETLIFY = "netlify"


@dataclass
class ServiceConfig:
    """Configuration for a service deployment."""
    name: str
    image: str
    version: str
    port: int
    replicas: int = 1
    resources: Dict[str, Any] = field(default_factory=dict)
    environment_vars: Dict[str, str] = field(default_factory=dict)
    secrets: List[str] = field(default_factory=list)
    volumes: List[Dict[str, str]] = field(default_factory=list)
    health_check: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)


@dataclass
class DeploymentConfig:
    """Configuration for a deployment."""
    id: str
    name: str
    environment: Environment
    platform: Platform
    strategy: DeploymentStrategy
    services: List[ServiceConfig]
    namespace: str = "default"
    timeout: int = 600  # seconds
    rollback_on_failure: bool = True
    health_check_timeout: int = 300  # seconds
    pre_deploy_hooks: List[str] = field(default_factory=list)
    post_deploy_hooks: List[str] = field(default_factory=list)
    rollback_hooks: List[str] = field(default_factory=list)
    notifications: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class DeploymentResult:
    """Result of a deployment operation."""
    deployment_id: str
    status: DeploymentStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration: Optional[timedelta] = None
    services_deployed: List[str] = field(default_factory=list)
    services_failed: List[str] = field(default_factory=list)
    rollback_performed: bool = False
    error_message: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, str] = field(default_factory=dict)


@dataclass
class DeploymentHistory:
    """Historical record of deployments."""
    deployment_id: str
    config: DeploymentConfig
    result: DeploymentResult
    previous_version: Optional[str] = None
    rollback_target: Optional[str] = None
    triggered_by: Optional[str] = None
    commit_hash: Optional[str] = None
    build_number: Optional[str] = None


class DeploymentManager:
    """Comprehensive deployment orchestration system."""
    
    def __init__(self,
                 database_manager: Optional[DatabaseManager] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 alerting_system: Optional[AlertingSystem] = None,
                 config_path: Optional[str] = None):
        """Initialize deployment manager.
        
        Args:
            database_manager: Database manager instance
            metrics_collector: Metrics collector instance
            alerting_system: Alerting system instance
            config_path: Path to deployment configuration files
        """
        self.database_manager = database_manager
        self.metrics_collector = metrics_collector
        self.alerting_system = alerting_system
        self.config_path = Path(config_path) if config_path else Path('./deployments')
        
        # Deployment state
        self.active_deployments: Dict[str, DeploymentResult] = {}
        self.deployment_history: List[DeploymentHistory] = []
        self.deployment_configs: Dict[str, DeploymentConfig] = {}
        
        # Platform managers (will be injected)
        self.platform_managers: Dict[Platform, Any] = {}
        
        # Hooks and callbacks
        self.pre_deploy_hooks: List[Callable] = []
        self.post_deploy_hooks: List[Callable] = []
        self.rollback_hooks: List[Callable] = []
        
        # Statistics
        self.stats = {
            'total_deployments': 0,
            'successful_deployments': 0,
            'failed_deployments': 0,
            'rollbacks_performed': 0,
            'average_deployment_time': 0.0
        }
        
        # Ensure config directory exists
        self.config_path.mkdir(parents=True, exist_ok=True)
        
        logger.info("DeploymentManager initialized")
    
    def register_platform_manager(self, platform: Platform, manager: Any):
        """Register a platform-specific deployment manager."""
        self.platform_managers[platform] = manager
        logger.info(f"Platform manager registered: {platform.value}")
    
    def add_pre_deploy_hook(self, hook: Callable):
        """Add a pre-deployment hook."""
        self.pre_deploy_hooks.append(hook)
    
    def add_post_deploy_hook(self, hook: Callable):
        """Add a post-deployment hook."""
        self.post_deploy_hooks.append(hook)
    
    def add_rollback_hook(self, hook: Callable):
        """Add a rollback hook."""
        self.rollback_hooks.append(hook)
    
    async def deploy_application(self,
                               config: DeploymentConfig,
                               dry_run: bool = False,
                               force: bool = False) -> DeploymentResult:
        """Deploy an application using the specified configuration.
        
        Args:
            config: Deployment configuration
            dry_run: If True, validate configuration without deploying
            force: If True, force deployment even if validation fails
            
        Returns:
            DeploymentResult with deployment status and details
        """
        deployment_id = config.id
        logger.info(f"Starting deployment: {deployment_id}")
        
        # Create deployment result
        result = DeploymentResult(
            deployment_id=deployment_id,
            status=DeploymentStatus.PENDING,
            started_at=datetime.utcnow()
        )
        
        self.active_deployments[deployment_id] = result
        
        try:
            # Validate configuration
            validation_result = await self._validate_deployment_config(config)
            if not validation_result['valid'] and not force:
                result.status = DeploymentStatus.FAILED
                result.error_message = f"Configuration validation failed: {validation_result['errors']}"
                return result
            
            if dry_run:
                result.status = DeploymentStatus.DEPLOYED
                result.completed_at = datetime.utcnow()
                result.logs.append("Dry run completed successfully")
                return result
            
            # Update status
            result.status = DeploymentStatus.IN_PROGRESS
            
            # Execute pre-deployment hooks
            await self._execute_hooks(self.pre_deploy_hooks, config, result)
            await self._execute_config_hooks(config.pre_deploy_hooks, config, result)
            
            # Get platform manager
            platform_manager = self.platform_managers.get(config.platform)
            if not platform_manager:
                raise ValueError(f"No platform manager registered for {config.platform.value}")
            
            # Execute deployment strategy
            if config.strategy == DeploymentStrategy.ROLLING_UPDATE:
                await self._execute_rolling_deployment(config, result, platform_manager)
            elif config.strategy == DeploymentStrategy.BLUE_GREEN:
                await self._execute_blue_green_deployment(config, result, platform_manager)
            elif config.strategy == DeploymentStrategy.CANARY:
                await self._execute_canary_deployment(config, result, platform_manager)
            elif config.strategy == DeploymentStrategy.RECREATE:
                await self._execute_recreate_deployment(config, result, platform_manager)
            else:
                raise ValueError(f"Unsupported deployment strategy: {config.strategy.value}")
            
            # Wait for health checks
            await self._wait_for_health_checks(config, result)
            
            # Execute post-deployment hooks
            await self._execute_hooks(self.post_deploy_hooks, config, result)
            await self._execute_config_hooks(config.post_deploy_hooks, config, result)
            
            # Update final status
            result.status = DeploymentStatus.DEPLOYED
            result.completed_at = datetime.utcnow()
            result.duration = result.completed_at - result.started_at
            
            # Update statistics
            self.stats['total_deployments'] += 1
            self.stats['successful_deployments'] += 1
            self._update_average_deployment_time(result.duration.total_seconds())
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('deployments.successful')
                self.metrics_collector.record_histogram(
                    'deployments.duration',
                    result.duration.total_seconds()
                )
            
            logger.info(f"Deployment completed successfully: {deployment_id}")
            
        except Exception as e:
            logger.error(f"Deployment failed: {deployment_id} - {e}")
            result.status = DeploymentStatus.FAILED
            result.error_message = str(e)
            result.completed_at = datetime.utcnow()
            result.duration = result.completed_at - result.started_at
            
            # Update statistics
            self.stats['total_deployments'] += 1
            self.stats['failed_deployments'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('deployments.failed')
            
            # Attempt rollback if configured
            if config.rollback_on_failure:
                try:
                    await self._perform_rollback(config, result)
                except Exception as rollback_error:
                    logger.error(f"Rollback failed: {rollback_error}")
                    result.logs.append(f"Rollback failed: {rollback_error}")
        
        finally:
            # Store deployment history
            history = DeploymentHistory(
                deployment_id=deployment_id,
                config=config,
                result=result
            )
            self.deployment_history.append(history)
            
            # Remove from active deployments
            if deployment_id in self.active_deployments:
                del self.active_deployments[deployment_id]
        
        return result
    
    async def _validate_deployment_config(self, config: DeploymentConfig) -> Dict[str, Any]:
        """Validate deployment configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not config.services:
            errors.append("No services defined in deployment")
        
        # Validate services
        for service in config.services:
            if not service.name:
                errors.append("Service name is required")
            
            if not service.image:
                errors.append(f"Service {service.name}: image is required")
            
            if not service.version:
                warnings.append(f"Service {service.name}: version not specified")
            
            if service.replicas < 1:
                errors.append(f"Service {service.name}: replicas must be >= 1")
        
        # Platform-specific validation
        platform_manager = self.platform_managers.get(config.platform)
        if platform_manager and hasattr(platform_manager, 'validate_config'):
            platform_validation = await platform_manager.validate_config(config)
            errors.extend(platform_validation.get('errors', []))
            warnings.extend(platform_validation.get('warnings', []))
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def _execute_hooks(self, hooks: List[Callable], config: DeploymentConfig, result: DeploymentResult):
        """Execute deployment hooks."""
        for hook in hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(config, result)
                else:
                    hook(config, result)
                result.logs.append(f"Hook executed: {hook.__name__}")
            except Exception as e:
                logger.error(f"Hook execution failed: {hook.__name__} - {e}")
                result.logs.append(f"Hook failed: {hook.__name__} - {e}")
    
    async def _execute_config_hooks(self, hooks: List[str], config: DeploymentConfig, result: DeploymentResult):
        """Execute hooks defined in configuration."""
        for hook_command in hooks:
            try:
                process = await asyncio.create_subprocess_shell(
                    hook_command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                
                stdout, stderr = await process.communicate()
                
                if process.returncode == 0:
                    result.logs.append(f"Hook succeeded: {hook_command}")
                    if stdout:
                        result.logs.append(f"Hook output: {stdout.decode()}")
                else:
                    error_msg = f"Hook failed: {hook_command} (exit code: {process.returncode})"
                    if stderr:
                        error_msg += f" - {stderr.decode()}"
                    result.logs.append(error_msg)
                    raise Exception(error_msg)
                    
            except Exception as e:
                logger.error(f"Hook execution failed: {hook_command} - {e}")
                result.logs.append(f"Hook failed: {hook_command} - {e}")
                raise
    
    async def _execute_rolling_deployment(self, config: DeploymentConfig, result: DeploymentResult, platform_manager):
        """Execute rolling update deployment strategy."""
        result.logs.append("Starting rolling deployment")
        
        for service in config.services:
            try:
                result.logs.append(f"Deploying service: {service.name}")
                
                # Deploy service using platform manager
                service_result = await platform_manager.deploy_service(
                    service=service,
                    strategy='rolling_update',
                    namespace=config.namespace
                )
                
                if service_result.get('success'):
                    result.services_deployed.append(service.name)
                    result.logs.append(f"Service deployed successfully: {service.name}")
                else:
                    result.services_failed.append(service.name)
                    error_msg = service_result.get('error', 'Unknown error')
                    result.logs.append(f"Service deployment failed: {service.name} - {error_msg}")
                    raise Exception(f"Service deployment failed: {service.name} - {error_msg}")
                    
            except Exception as e:
                result.services_failed.append(service.name)
                raise Exception(f"Rolling deployment failed for service {service.name}: {e}")
    
    async def _execute_blue_green_deployment(self, config: DeploymentConfig, result: DeploymentResult, platform_manager):
        """Execute blue-green deployment strategy."""
        result.logs.append("Starting blue-green deployment")
        
        try:
            # Deploy to green environment
            green_namespace = f"{config.namespace}-green"
            
            for service in config.services:
                result.logs.append(f"Deploying service to green environment: {service.name}")
                
                service_result = await platform_manager.deploy_service(
                    service=service,
                    strategy='blue_green',
                    namespace=green_namespace
                )
                
                if not service_result.get('success'):
                    error_msg = service_result.get('error', 'Unknown error')
                    raise Exception(f"Green deployment failed for {service.name}: {error_msg}")
            
            # Wait for green environment to be healthy
            result.logs.append("Waiting for green environment health checks")
            await self._wait_for_environment_health(config, green_namespace)
            
            # Switch traffic to green
            result.logs.append("Switching traffic to green environment")
            await platform_manager.switch_traffic(
                from_namespace=config.namespace,
                to_namespace=green_namespace
            )
            
            # Clean up blue environment
            result.logs.append("Cleaning up blue environment")
            await platform_manager.cleanup_environment(config.namespace)
            
            # Rename green to blue
            await platform_manager.rename_environment(
                from_namespace=green_namespace,
                to_namespace=config.namespace
            )
            
            result.services_deployed = [s.name for s in config.services]
            result.logs.append("Blue-green deployment completed")
            
        except Exception as e:
            # Cleanup green environment on failure
            try:
                await platform_manager.cleanup_environment(green_namespace)
            except Exception:
                pass
            raise Exception(f"Blue-green deployment failed: {e}")
    
    async def _execute_canary_deployment(self, config: DeploymentConfig, result: DeploymentResult, platform_manager):
        """Execute canary deployment strategy."""
        result.logs.append("Starting canary deployment")
        
        try:
            canary_percentage = config.metadata.get('canary_percentage', 10)
            canary_namespace = f"{config.namespace}-canary"
            
            # Deploy canary version
            for service in config.services:
                result.logs.append(f"Deploying canary version: {service.name}")
                
                # Reduce replicas for canary
                canary_service = service
                canary_service.replicas = max(1, int(service.replicas * canary_percentage / 100))
                
                service_result = await platform_manager.deploy_service(
                    service=canary_service,
                    strategy='canary',
                    namespace=canary_namespace
                )
                
                if not service_result.get('success'):
                    error_msg = service_result.get('error', 'Unknown error')
                    raise Exception(f"Canary deployment failed for {service.name}: {error_msg}")
            
            # Configure traffic splitting
            result.logs.append(f"Configuring {canary_percentage}% traffic to canary")
            await platform_manager.configure_traffic_split(
                primary_namespace=config.namespace,
                canary_namespace=canary_namespace,
                canary_percentage=canary_percentage
            )
            
            # Monitor canary metrics
            result.logs.append("Monitoring canary metrics")
            canary_healthy = await self._monitor_canary_health(config, canary_namespace)
            
            if canary_healthy:
                # Promote canary to production
                result.logs.append("Promoting canary to production")
                await self._promote_canary(config, canary_namespace, platform_manager)
                result.services_deployed = [s.name for s in config.services]
            else:
                # Rollback canary
                result.logs.append("Canary metrics failed, rolling back")
                await platform_manager.cleanup_environment(canary_namespace)
                raise Exception("Canary deployment failed health checks")
            
        except Exception as e:
            # Cleanup canary environment on failure
            try:
                await platform_manager.cleanup_environment(canary_namespace)
            except Exception:
                pass
            raise Exception(f"Canary deployment failed: {e}")
    
    async def _execute_recreate_deployment(self, config: DeploymentConfig, result: DeploymentResult, platform_manager):
        """Execute recreate deployment strategy."""
        result.logs.append("Starting recreate deployment")
        
        try:
            # Stop all services
            for service in config.services:
                result.logs.append(f"Stopping service: {service.name}")
                await platform_manager.stop_service(
                    service_name=service.name,
                    namespace=config.namespace
                )
            
            # Deploy new versions
            for service in config.services:
                result.logs.append(f"Deploying new version: {service.name}")
                
                service_result = await platform_manager.deploy_service(
                    service=service,
                    strategy='recreate',
                    namespace=config.namespace
                )
                
                if service_result.get('success'):
                    result.services_deployed.append(service.name)
                else:
                    result.services_failed.append(service.name)
                    error_msg = service_result.get('error', 'Unknown error')
                    raise Exception(f"Recreate deployment failed for {service.name}: {error_msg}")
            
            result.logs.append("Recreate deployment completed")
            
        except Exception as e:
            raise Exception(f"Recreate deployment failed: {e}")
    
    async def _wait_for_health_checks(self, config: DeploymentConfig, result: DeploymentResult):
        """Wait for all services to pass health checks."""
        result.logs.append("Waiting for health checks")
        
        timeout = config.health_check_timeout
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < timeout:
            all_healthy = True
            
            for service in config.services:
                if not await self._check_service_health(service, config.namespace):
                    all_healthy = False
                    break
            
            if all_healthy:
                result.logs.append("All services are healthy")
                return
            
            await asyncio.sleep(10)  # Check every 10 seconds
        
        raise Exception(f"Health checks failed after {timeout} seconds")
    
    async def _check_service_health(self, service: ServiceConfig, namespace: str) -> bool:
        """Check if a service is healthy."""
        # This would integrate with the platform-specific health check mechanism
        # For now, return True as a placeholder
        return True
    
    async def _wait_for_environment_health(self, config: DeploymentConfig, namespace: str):
        """Wait for an entire environment to be healthy."""
        for service in config.services:
            if not await self._check_service_health(service, namespace):
                raise Exception(f"Environment {namespace} is not healthy")
    
    async def _monitor_canary_health(self, config: DeploymentConfig, canary_namespace: str) -> bool:
        """Monitor canary deployment health and metrics."""
        # Monitor for specified duration
        monitor_duration = config.metadata.get('canary_monitor_duration', 300)  # 5 minutes
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < monitor_duration:
            # Check error rates, response times, etc.
            # This would integrate with monitoring systems
            await asyncio.sleep(30)  # Check every 30 seconds
        
        # For now, return True as placeholder
        return True
    
    async def _promote_canary(self, config: DeploymentConfig, canary_namespace: str, platform_manager):
        """Promote canary deployment to production."""
        # Scale up canary to full production replicas
        for service in config.services:
            await platform_manager.scale_service(
                service_name=service.name,
                namespace=canary_namespace,
                replicas=service.replicas
            )
        
        # Switch all traffic to canary
        await platform_manager.configure_traffic_split(
            primary_namespace=config.namespace,
            canary_namespace=canary_namespace,
            canary_percentage=100
        )
        
        # Clean up old production
        await platform_manager.cleanup_environment(config.namespace)
        
        # Rename canary to production
        await platform_manager.rename_environment(
            from_namespace=canary_namespace,
            to_namespace=config.namespace
        )
    
    async def _perform_rollback(self, config: DeploymentConfig, result: DeploymentResult):
        """Perform deployment rollback."""
        result.logs.append("Starting rollback")
        result.status = DeploymentStatus.ROLLING_BACK
        
        try:
            # Execute rollback hooks
            await self._execute_hooks(self.rollback_hooks, config, result)
            await self._execute_config_hooks(config.rollback_hooks, config, result)
            
            # Get platform manager
            platform_manager = self.platform_managers.get(config.platform)
            if platform_manager and hasattr(platform_manager, 'rollback_deployment'):
                await platform_manager.rollback_deployment(
                    deployment_id=config.id,
                    namespace=config.namespace
                )
            
            result.status = DeploymentStatus.ROLLED_BACK
            result.rollback_performed = True
            result.logs.append("Rollback completed")
            
            # Update statistics
            self.stats['rollbacks_performed'] += 1
            
        except Exception as e:
            result.logs.append(f"Rollback failed: {e}")
            raise Exception(f"Rollback failed: {e}")
    
    def _update_average_deployment_time(self, duration_seconds: float):
        """Update average deployment time statistic."""
        total_deployments = self.stats['successful_deployments']
        current_avg = self.stats['average_deployment_time']
        
        self.stats['average_deployment_time'] = (
            (current_avg * (total_deployments - 1) + duration_seconds) / total_deployments
        )
    
    # Public API methods
    
    def get_deployment_status(self, deployment_id: str) -> Optional[DeploymentResult]:
        """Get current status of a deployment."""
        return self.active_deployments.get(deployment_id)
    
    def get_deployment_history(self, limit: int = 100) -> List[DeploymentHistory]:
        """Get deployment history."""
        return self.deployment_history[-limit:]
    
    def get_active_deployments(self) -> Dict[str, DeploymentResult]:
        """Get all active deployments."""
        return self.active_deployments.copy()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get deployment statistics."""
        return self.stats.copy()
    
    async def cancel_deployment(self, deployment_id: str) -> bool:
        """Cancel an active deployment."""
        if deployment_id not in self.active_deployments:
            return False
        
        result = self.active_deployments[deployment_id]
        result.status = DeploymentStatus.CANCELLED
        result.completed_at = datetime.utcnow()
        result.duration = result.completed_at - result.started_at
        
        # Attempt cleanup
        try:
            config = next(
                (h.config for h in self.deployment_history if h.deployment_id == deployment_id),
                None
            )
            if config:
                platform_manager = self.platform_managers.get(config.platform)
                if platform_manager and hasattr(platform_manager, 'cancel_deployment'):
                    await platform_manager.cancel_deployment(deployment_id)
        except Exception as e:
            logger.error(f"Error cancelling deployment {deployment_id}: {e}")
        
        del self.active_deployments[deployment_id]
        return True
    
    async def rollback_deployment(self, deployment_id: str, target_version: Optional[str] = None) -> DeploymentResult:
        """Rollback a deployment to a previous version."""
        # Find deployment in history
        deployment_history = next(
            (h for h in self.deployment_history if h.deployment_id == deployment_id),
            None
        )
        
        if not deployment_history:
            raise ValueError(f"Deployment not found: {deployment_id}")
        
        config = deployment_history.config
        
        # Create rollback deployment config
        rollback_config = DeploymentConfig(
            id=f"{deployment_id}-rollback-{int(datetime.utcnow().timestamp())}",
            name=f"Rollback {config.name}",
            environment=config.environment,
            platform=config.platform,
            strategy=DeploymentStrategy.ROLLING_UPDATE,  # Use rolling update for rollbacks
            services=config.services,  # This would be modified to use previous versions
            namespace=config.namespace,
            timeout=config.timeout,
            rollback_on_failure=False  # Don't rollback a rollback
        )
        
        # Execute rollback deployment
        return await self.deploy_application(rollback_config)
    
    def load_deployment_config(self, config_file: str) -> DeploymentConfig:
        """Load deployment configuration from file."""
        config_path = self.config_path / config_file
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, 'r') as f:
            if config_path.suffix.lower() == '.yaml' or config_path.suffix.lower() == '.yml':
                config_data = yaml.safe_load(f)
            else:
                config_data = json.load(f)
        
        # Convert to DeploymentConfig object
        return self._dict_to_deployment_config(config_data)
    
    def save_deployment_config(self, config: DeploymentConfig, filename: str):
        """Save deployment configuration to file."""
        config_path = self.config_path / filename
        config_dict = self._deployment_config_to_dict(config)
        
        with open(config_path, 'w') as f:
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                yaml.dump(config_dict, f, default_flow_style=False)
            else:
                json.dump(config_dict, f, indent=2, default=str)
    
    def _dict_to_deployment_config(self, data: Dict[str, Any]) -> DeploymentConfig:
        """Convert dictionary to DeploymentConfig object."""
        # Convert services
        services = []
        for service_data in data.get('services', []):
            service = ServiceConfig(
                name=service_data['name'],
                image=service_data['image'],
                version=service_data['version'],
                port=service_data['port'],
                replicas=service_data.get('replicas', 1),
                resources=service_data.get('resources', {}),
                environment_vars=service_data.get('environment_vars', {}),
                secrets=service_data.get('secrets', []),
                volumes=service_data.get('volumes', []),
                health_check=service_data.get('health_check', {}),
                dependencies=service_data.get('dependencies', []),
                labels=service_data.get('labels', {}),
                annotations=service_data.get('annotations', {})
            )
            services.append(service)
        
        return DeploymentConfig(
            id=data['id'],
            name=data['name'],
            environment=Environment(data['environment']),
            platform=Platform(data['platform']),
            strategy=DeploymentStrategy(data['strategy']),
            services=services,
            namespace=data.get('namespace', 'default'),
            timeout=data.get('timeout', 600),
            rollback_on_failure=data.get('rollback_on_failure', True),
            health_check_timeout=data.get('health_check_timeout', 300),
            pre_deploy_hooks=data.get('pre_deploy_hooks', []),
            post_deploy_hooks=data.get('post_deploy_hooks', []),
            rollback_hooks=data.get('rollback_hooks', []),
            notifications=data.get('notifications', {}),
            metadata=data.get('metadata', {})
        )
    
    def _deployment_config_to_dict(self, config: DeploymentConfig) -> Dict[str, Any]:
        """Convert DeploymentConfig object to dictionary."""
        return {
            'id': config.id,
            'name': config.name,
            'environment': config.environment.value,
            'platform': config.platform.value,
            'strategy': config.strategy.value,
            'services': [
                {
                    'name': service.name,
                    'image': service.image,
                    'version': service.version,
                    'port': service.port,
                    'replicas': service.replicas,
                    'resources': service.resources,
                    'environment_vars': service.environment_vars,
                    'secrets': service.secrets,
                    'volumes': service.volumes,
                    'health_check': service.health_check,
                    'dependencies': service.dependencies,
                    'labels': service.labels,
                    'annotations': service.annotations
                }
                for service in config.services
            ],
            'namespace': config.namespace,
            'timeout': config.timeout,
            'rollback_on_failure': config.rollback_on_failure,
            'health_check_timeout': config.health_check_timeout,
            'pre_deploy_hooks': config.pre_deploy_hooks,
            'post_deploy_hooks': config.post_deploy_hooks,
            'rollback_hooks': config.rollback_hooks,
            'notifications': config.notifications,
            'metadata': config.metadata,
            'created_at': config.created_at.isoformat(),
            'updated_at': config.updated_at.isoformat()
        }
    
    async def export_deployment_data(self, format_type: str = 'json') -> str:
        """Export deployment data in specified format."""
        try:
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'statistics': self.get_statistics(),
                'active_deployments': {
                    deployment_id: {
                        'deployment_id': result.deployment_id,
                        'status': result.status.value,
                        'started_at': result.started_at.isoformat(),
                        'services_deployed': result.services_deployed,
                        'services_failed': result.services_failed
                    }
                    for deployment_id, result in self.active_deployments.items()
                },
                'recent_history': [
                    {
                        'deployment_id': history.deployment_id,
                        'config_name': history.config.name,
                        'environment': history.config.environment.value,
                        'platform': history.config.platform.value,
                        'strategy': history.config.strategy.value,
                        'status': history.result.status.value,
                        'started_at': history.result.started_at.isoformat(),
                        'completed_at': history.result.completed_at.isoformat() if history.result.completed_at else None,
                        'duration': str(history.result.duration) if history.result.duration else None,
                        'rollback_performed': history.result.rollback_performed
                    }
                    for history in self.deployment_history[-50:]  # Last 50 deployments
                ]
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting deployment data: {e}")
            return json.dumps({'error': str(e)}, indent=2)