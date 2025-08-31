#!/usr/bin/env python3
"""Deployment Module for Connect by Snash Framework.

This module provides comprehensive deployment capabilities including:
- Docker containerization and orchestration
- Kubernetes deployment and scaling
- Cloud provider integrations (AWS, Azure, GCP)
- Infrastructure as Code (Terraform, Pulumi)
- CI/CD pipeline automation
- Environment management and configuration
- Load balancing and service discovery
- Auto-scaling and resource optimization
- Blue-green and canary deployments
- Monitoring and observability integration

Components:
- deployment_manager: Core deployment orchestration
- docker_manager: Docker container management
- kubernetes_manager: Kubernetes cluster operations
- cloud_providers: Multi-cloud deployment support
- infrastructure: Infrastructure as Code management
- pipeline_automation: CI/CD pipeline integration
- environment_config: Environment-specific configurations
- scaling_manager: Auto-scaling and resource management
- deployment_strategies: Advanced deployment patterns
- monitoring_integration: Deployment monitoring and alerts

Usage:
    from backend.deployment import DeploymentManager, DockerManager
    
    # Initialize deployment system
    deployment_manager = DeploymentManager()
    
    # Deploy application
    await deployment_manager.deploy_application(
        app_config=app_config,
        environment='production',
        strategy='blue_green'
    )
    
    # Scale services
    await deployment_manager.scale_service(
        service_name='api-server',
        replicas=5
    )
"""

from .deployment_manager import DeploymentManager, DeploymentConfig, DeploymentStatus
from .docker_manager import DockerManager, ContainerConfig, ImageConfig
from .kubernetes_manager import KubernetesManager, K8sDeploymentConfig, K8sServiceConfig
from .cloud_providers import CloudProviderManager, AWSProvider, AzureProvider, GCPProvider
from .infrastructure import InfrastructureManager, TerraformManager, PulumiManager
from .pipeline_automation import PipelineManager, CIPipeline, CDPipeline
from .environment_config import EnvironmentManager, EnvironmentConfig
from .scaling_manager import ScalingManager, AutoScalingConfig, ResourceMetrics
from .deployment_strategies import (
    DeploymentStrategy,
    BlueGreenDeployment,
    CanaryDeployment,
    RollingDeployment
)
from .monitoring_integration import DeploymentMonitoring, DeploymentMetrics

__all__ = [
    # Core deployment
    'DeploymentManager',
    'DeploymentConfig',
    'DeploymentStatus',
    
    # Container management
    'DockerManager',
    'ContainerConfig',
    'ImageConfig',
    
    # Kubernetes
    'KubernetesManager',
    'K8sDeploymentConfig',
    'K8sServiceConfig',
    
    # Cloud providers
    'CloudProviderManager',
    'AWSProvider',
    'AzureProvider',
    'GCPProvider',
    
    # Infrastructure
    'InfrastructureManager',
    'TerraformManager',
    'PulumiManager',
    
    # Pipeline automation
    'PipelineManager',
    'CIPipeline',
    'CDPipeline',
    
    # Environment management
    'EnvironmentManager',
    'EnvironmentConfig',
    
    # Scaling
    'ScalingManager',
    'AutoScalingConfig',
    'ResourceMetrics',
    
    # Deployment strategies
    'DeploymentStrategy',
    'BlueGreenDeployment',
    'CanaryDeployment',
    'RollingDeployment',
    
    # Monitoring
    'DeploymentMonitoring',
    'DeploymentMetrics'
]

# Version information
__version__ = '1.0.0'
__author__ = 'Connect by Snash Framework Team'
__description__ = 'Enterprise-grade deployment and infrastructure management system'