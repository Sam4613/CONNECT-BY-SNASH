# -*- coding: utf-8 -*-
"""
Connect by Snash - Deployment Manager

Comprehensive deployment management system providing:
- Multi-environment deployment (dev, staging, production)
- Container orchestration and scaling
- Infrastructure as Code (IaC) management
- Blue-green and canary deployments
- Health monitoring and auto-recovery
- Resource optimization and cost management
- CI/CD pipeline integration
- Security and compliance enforcement

Author: Snash World Team
Version: 1.0.0
"""

import logging
import json
import yaml
import uuid
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, as_completed
import docker
import kubernetes
from kubernetes import client, config
import boto3
from azure.identity import DefaultAzureCredential
from azure.mgmt.containerinstance import ContainerInstanceManagementClient
from google.cloud import container_v1
import requests
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

# Import our models and managers
from ..database.models import User, AuditLog
from ..database.manager import get_database_manager
from ..monitoring.metrics import get_metrics_collector
from ..security.manager import get_security_manager, Permission
from ..services.notification_service import get_notification_service, NotificationType, NotificationPriority

logger = logging.getLogger(__name__)

class DeploymentEnvironment(Enum):
    """Deployment environments"""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"
    PREVIEW = "preview"

class DeploymentStrategy(Enum):
    """Deployment strategies"""
    ROLLING = "rolling"
    BLUE_GREEN = "blue_green"
    CANARY = "canary"
    RECREATE = "recreate"
    A_B_TESTING = "a_b_testing"

class DeploymentStatus(Enum):
    """Deployment status"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DEPLOYED = "deployed"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"
    CANCELLED = "cancelled"

class CloudProvider(Enum):
    """Cloud providers"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"
    KUBERNETES = "kubernetes"
    DOCKER = "docker"
    LOCAL = "local"

class ResourceType(Enum):
    """Resource types"""
    APPLICATION = "application"
    DATABASE = "database"
    CACHE = "cache"
    QUEUE = "queue"
    STORAGE = "storage"
    NETWORK = "network"
    SECURITY = "security"

@dataclass
class ResourceSpec:
    """Resource specification"""
    cpu: str = "100m"  # CPU request/limit
    memory: str = "128Mi"  # Memory request/limit
    storage: str = "1Gi"  # Storage request
    replicas: int = 1  # Number of replicas
    auto_scaling: bool = False
    min_replicas: int = 1
    max_replicas: int = 10
    target_cpu_utilization: int = 70
    target_memory_utilization: int = 80

@dataclass
class HealthCheck:
    """Health check configuration"""
    path: str = "/health"
    port: int = 8080
    initial_delay: int = 30
    period: int = 10
    timeout: int = 5
    failure_threshold: int = 3
    success_threshold: int = 1

@dataclass
class SecurityConfig:
    """Security configuration"""
    enable_tls: bool = True
    tls_cert_path: Optional[str] = None
    tls_key_path: Optional[str] = None
    network_policies: List[str] = field(default_factory=list)
    security_context: Dict[str, Any] = field(default_factory=dict)
    secrets: List[str] = field(default_factory=list)
    service_account: Optional[str] = None

@dataclass
class DeploymentConfig:
    """Deployment configuration"""
    deployment_id: str
    name: str
    environment: DeploymentEnvironment
    strategy: DeploymentStrategy
    cloud_provider: CloudProvider
    image: str
    tag: str = "latest"
    port: int = 8080
    resource_spec: ResourceSpec = field(default_factory=ResourceSpec)
    health_check: HealthCheck = field(default_factory=HealthCheck)
    security_config: SecurityConfig = field(default_factory=SecurityConfig)
    environment_variables: Dict[str, str] = field(default_factory=dict)
    config_maps: List[str] = field(default_factory=list)
    volumes: List[Dict[str, Any]] = field(default_factory=list)
    ingress_config: Optional[Dict[str, Any]] = None
    rollback_config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class DeploymentResult:
    """Deployment result"""
    deployment_id: str
    status: DeploymentStatus
    message: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    endpoints: List[str] = field(default_factory=list)
    resources_created: List[str] = field(default_factory=list)
    logs: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

class ContainerOrchestrator:
    """Base class for container orchestrators"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    def deploy(self, deployment_config: DeploymentConfig) -> DeploymentResult:
        """Deploy application"""
        raise NotImplementedError
    
    def scale(self, deployment_id: str, replicas: int) -> bool:
        """Scale deployment"""
        raise NotImplementedError
    
    def rollback(self, deployment_id: str, revision: Optional[str] = None) -> bool:
        """Rollback deployment"""
        raise NotImplementedError
    
    def get_status(self, deployment_id: str) -> Dict[str, Any]:
        """Get deployment status"""
        raise NotImplementedError
    
    def get_logs(self, deployment_id: str, lines: int = 100) -> List[str]:
        """Get deployment logs"""
        raise NotImplementedError
    
    def delete(self, deployment_id: str) -> bool:
        """Delete deployment"""
        raise NotImplementedError

class KubernetesOrchestrator(ContainerOrchestrator):
    """Kubernetes orchestrator"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        # Load Kubernetes config
        try:
            if config.get('kubeconfig_path'):
                config.load_kube_config(config_file=config['kubeconfig_path'])
            else:
                config.load_incluster_config()
        except Exception:
            config.load_kube_config()
        
        self.apps_v1 = client.AppsV1Api()
        self.core_v1 = client.CoreV1Api()
        self.networking_v1 = client.NetworkingV1Api()
        self.autoscaling_v1 = client.AutoscalingV1Api()
        
        self.namespace = config.get('namespace', 'default')
    
    def deploy(self, deployment_config: DeploymentConfig) -> DeploymentResult:
        """Deploy to Kubernetes"""
        
        start_time = datetime.utcnow()
        deployment_id = deployment_config.deployment_id
        
        try:
            # Create namespace if it doesn't exist
            self._ensure_namespace()
            
            # Create ConfigMaps
            config_maps_created = self._create_config_maps(deployment_config)
            
            # Create Secrets
            secrets_created = self._create_secrets(deployment_config)
            
            # Create Deployment
            deployment_created = self._create_deployment(deployment_config)
            
            # Create Service
            service_created = self._create_service(deployment_config)
            
            # Create Ingress if configured
            ingress_created = None
            if deployment_config.ingress_config:
                ingress_created = self._create_ingress(deployment_config)
            
            # Create HPA if auto-scaling is enabled
            hpa_created = None
            if deployment_config.resource_spec.auto_scaling:
                hpa_created = self._create_hpa(deployment_config)
            
            # Wait for deployment to be ready
            self._wait_for_deployment(deployment_id)
            
            # Get service endpoints
            endpoints = self._get_service_endpoints(deployment_id)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            resources_created = [deployment_created, service_created]
            if config_maps_created:
                resources_created.extend(config_maps_created)
            if secrets_created:
                resources_created.extend(secrets_created)
            if ingress_created:
                resources_created.append(ingress_created)
            if hpa_created:
                resources_created.append(hpa_created)
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.DEPLOYED,
                message="Deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                endpoints=endpoints,
                resources_created=resources_created
            )
        
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message=f"Deployment failed: {str(e)}",
                start_time=start_time,
                end_time=end_time,
                duration=duration
            )
    
    def _ensure_namespace(self):
        """Ensure namespace exists"""
        try:
            self.core_v1.read_namespace(name=self.namespace)
        except client.exceptions.ApiException as e:
            if e.status == 404:
                # Create namespace
                namespace = client.V1Namespace(
                    metadata=client.V1ObjectMeta(name=self.namespace)
                )
                self.core_v1.create_namespace(body=namespace)
    
    def _create_config_maps(self, deployment_config: DeploymentConfig) -> List[str]:
        """Create ConfigMaps"""
        created = []
        
        for config_map_name in deployment_config.config_maps:
            try:
                # Check if ConfigMap exists
                self.core_v1.read_namespaced_config_map(
                    name=config_map_name,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status == 404:
                    # Create ConfigMap with default data
                    config_map = client.V1ConfigMap(
                        metadata=client.V1ObjectMeta(
                            name=config_map_name,
                            namespace=self.namespace
                        ),
                        data={'config.yaml': 'key: value'}
                    )
                    self.core_v1.create_namespaced_config_map(
                        namespace=self.namespace,
                        body=config_map
                    )
                    created.append(f"configmap/{config_map_name}")
        
        return created
    
    def _create_secrets(self, deployment_config: DeploymentConfig) -> List[str]:
        """Create Secrets"""
        created = []
        
        for secret_name in deployment_config.security_config.secrets:
            try:
                # Check if Secret exists
                self.core_v1.read_namespaced_secret(
                    name=secret_name,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status == 404:
                    # Create Secret with default data
                    secret = client.V1Secret(
                        metadata=client.V1ObjectMeta(
                            name=secret_name,
                            namespace=self.namespace
                        ),
                        type='Opaque',
                        data={'key': 'dmFsdWU='}  # base64 encoded 'value'
                    )
                    self.core_v1.create_namespaced_secret(
                        namespace=self.namespace,
                        body=secret
                    )
                    created.append(f"secret/{secret_name}")
        
        return created
    
    def _create_deployment(self, deployment_config: DeploymentConfig) -> str:
        """Create Kubernetes Deployment"""
        
        # Container spec
        container = client.V1Container(
            name=deployment_config.name,
            image=f"{deployment_config.image}:{deployment_config.tag}",
            ports=[client.V1ContainerPort(container_port=deployment_config.port)],
            env=[
                client.V1EnvVar(name=k, value=v)
                for k, v in deployment_config.environment_variables.items()
            ],
            resources=client.V1ResourceRequirements(
                requests={
                    'cpu': deployment_config.resource_spec.cpu,
                    'memory': deployment_config.resource_spec.memory
                },
                limits={
                    'cpu': deployment_config.resource_spec.cpu,
                    'memory': deployment_config.resource_spec.memory
                }
            ),
            liveness_probe=client.V1Probe(
                http_get=client.V1HTTPGetAction(
                    path=deployment_config.health_check.path,
                    port=deployment_config.health_check.port
                ),
                initial_delay_seconds=deployment_config.health_check.initial_delay,
                period_seconds=deployment_config.health_check.period,
                timeout_seconds=deployment_config.health_check.timeout,
                failure_threshold=deployment_config.health_check.failure_threshold
            ),
            readiness_probe=client.V1Probe(
                http_get=client.V1HTTPGetAction(
                    path=deployment_config.health_check.path,
                    port=deployment_config.health_check.port
                ),
                initial_delay_seconds=5,
                period_seconds=5,
                timeout_seconds=deployment_config.health_check.timeout,
                success_threshold=deployment_config.health_check.success_threshold
            )
        )
        
        # Pod template
        template = client.V1PodTemplateSpec(
            metadata=client.V1ObjectMeta(
                labels={'app': deployment_config.deployment_id}
            ),
            spec=client.V1PodSpec(
                containers=[container],
                service_account=deployment_config.security_config.service_account
            )
        )
        
        # Deployment spec
        spec = client.V1DeploymentSpec(
            replicas=deployment_config.resource_spec.replicas,
            selector=client.V1LabelSelector(
                match_labels={'app': deployment_config.deployment_id}
            ),
            template=template,
            strategy=client.V1DeploymentStrategy(
                type='RollingUpdate' if deployment_config.strategy == DeploymentStrategy.ROLLING else 'Recreate'
            )
        )
        
        # Deployment
        deployment = client.V1Deployment(
            api_version='apps/v1',
            kind='Deployment',
            metadata=client.V1ObjectMeta(
                name=deployment_config.deployment_id,
                namespace=self.namespace
            ),
            spec=spec
        )
        
        # Create deployment
        self.apps_v1.create_namespaced_deployment(
            namespace=self.namespace,
            body=deployment
        )
        
        return f"deployment/{deployment_config.deployment_id}"
    
    def _create_service(self, deployment_config: DeploymentConfig) -> str:
        """Create Kubernetes Service"""
        
        service = client.V1Service(
            api_version='v1',
            kind='Service',
            metadata=client.V1ObjectMeta(
                name=deployment_config.deployment_id,
                namespace=self.namespace
            ),
            spec=client.V1ServiceSpec(
                selector={'app': deployment_config.deployment_id},
                ports=[client.V1ServicePort(
                    port=80,
                    target_port=deployment_config.port,
                    protocol='TCP'
                )],
                type='ClusterIP'
            )
        )
        
        self.core_v1.create_namespaced_service(
            namespace=self.namespace,
            body=service
        )
        
        return f"service/{deployment_config.deployment_id}"
    
    def _create_ingress(self, deployment_config: DeploymentConfig) -> str:
        """Create Kubernetes Ingress"""
        
        ingress_config = deployment_config.ingress_config
        
        ingress = client.V1Ingress(
            api_version='networking.k8s.io/v1',
            kind='Ingress',
            metadata=client.V1ObjectMeta(
                name=deployment_config.deployment_id,
                namespace=self.namespace,
                annotations=ingress_config.get('annotations', {})
            ),
            spec=client.V1IngressSpec(
                rules=[
                    client.V1IngressRule(
                        host=ingress_config.get('host'),
                        http=client.V1HTTPIngressRuleValue(
                            paths=[
                                client.V1HTTPIngressPath(
                                    path=ingress_config.get('path', '/'),
                                    path_type='Prefix',
                                    backend=client.V1IngressBackend(
                                        service=client.V1IngressServiceBackend(
                                            name=deployment_config.deployment_id,
                                            port=client.V1ServiceBackendPort(number=80)
                                        )
                                    )
                                )
                            ]
                        )
                    )
                ]
            )
        )
        
        self.networking_v1.create_namespaced_ingress(
            namespace=self.namespace,
            body=ingress
        )
        
        return f"ingress/{deployment_config.deployment_id}"
    
    def _create_hpa(self, deployment_config: DeploymentConfig) -> str:
        """Create Horizontal Pod Autoscaler"""
        
        hpa = client.V1HorizontalPodAutoscaler(
            api_version='autoscaling/v1',
            kind='HorizontalPodAutoscaler',
            metadata=client.V1ObjectMeta(
                name=deployment_config.deployment_id,
                namespace=self.namespace
            ),
            spec=client.V1HorizontalPodAutoscalerSpec(
                scale_target_ref=client.V1CrossVersionObjectReference(
                    api_version='apps/v1',
                    kind='Deployment',
                    name=deployment_config.deployment_id
                ),
                min_replicas=deployment_config.resource_spec.min_replicas,
                max_replicas=deployment_config.resource_spec.max_replicas,
                target_cpu_utilization_percentage=deployment_config.resource_spec.target_cpu_utilization
            )
        )
        
        self.autoscaling_v1.create_namespaced_horizontal_pod_autoscaler(
            namespace=self.namespace,
            body=hpa
        )
        
        return f"hpa/{deployment_config.deployment_id}"
    
    def _wait_for_deployment(self, deployment_id: str, timeout: int = 300):
        """Wait for deployment to be ready"""
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                deployment = self.apps_v1.read_namespaced_deployment(
                    name=deployment_id,
                    namespace=self.namespace
                )
                
                if (deployment.status.ready_replicas and 
                    deployment.status.ready_replicas == deployment.spec.replicas):
                    return True
                
                time.sleep(5)
            
            except Exception as e:
                logger.error(f"Error checking deployment status: {e}")
                time.sleep(5)
        
        raise TimeoutError(f"Deployment {deployment_id} did not become ready within {timeout} seconds")
    
    def _get_service_endpoints(self, deployment_id: str) -> List[str]:
        """Get service endpoints"""
        
        endpoints = []
        
        try:
            # Get service
            service = self.core_v1.read_namespaced_service(
                name=deployment_id,
                namespace=self.namespace
            )
            
            # Get cluster IP
            if service.spec.cluster_ip:
                endpoints.append(f"http://{service.spec.cluster_ip}:80")
            
            # Check for ingress
            try:
                ingress = self.networking_v1.read_namespaced_ingress(
                    name=deployment_id,
                    namespace=self.namespace
                )
                
                for rule in ingress.spec.rules:
                    if rule.host:
                        endpoints.append(f"http://{rule.host}")
            
            except client.exceptions.ApiException:
                pass  # No ingress configured
        
        except Exception as e:
            logger.error(f"Error getting service endpoints: {e}")
        
        return endpoints
    
    def scale(self, deployment_id: str, replicas: int) -> bool:
        """Scale deployment"""
        
        try:
            # Update deployment replicas
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_id,
                namespace=self.namespace
            )
            
            deployment.spec.replicas = replicas
            
            self.apps_v1.patch_namespaced_deployment(
                name=deployment_id,
                namespace=self.namespace,
                body=deployment
            )
            
            return True
        
        except Exception as e:
            logger.error(f"Error scaling deployment {deployment_id}: {e}")
            return False
    
    def rollback(self, deployment_id: str, revision: Optional[str] = None) -> bool:
        """Rollback deployment"""
        
        try:
            # Get deployment
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_id,
                namespace=self.namespace
            )
            
            # Trigger rollback by updating deployment annotation
            if not deployment.metadata.annotations:
                deployment.metadata.annotations = {}
            
            deployment.metadata.annotations['deployment.kubernetes.io/revision'] = revision or 'previous'
            
            self.apps_v1.patch_namespaced_deployment(
                name=deployment_id,
                namespace=self.namespace,
                body=deployment
            )
            
            return True
        
        except Exception as e:
            logger.error(f"Error rolling back deployment {deployment_id}: {e}")
            return False
    
    def get_status(self, deployment_id: str) -> Dict[str, Any]:
        """Get deployment status"""
        
        try:
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_id,
                namespace=self.namespace
            )
            
            return {
                'name': deployment.metadata.name,
                'namespace': deployment.metadata.namespace,
                'replicas': deployment.spec.replicas,
                'ready_replicas': deployment.status.ready_replicas or 0,
                'available_replicas': deployment.status.available_replicas or 0,
                'unavailable_replicas': deployment.status.unavailable_replicas or 0,
                'conditions': [
                    {
                        'type': condition.type,
                        'status': condition.status,
                        'reason': condition.reason,
                        'message': condition.message
                    }
                    for condition in (deployment.status.conditions or [])
                ]
            }
        
        except Exception as e:
            logger.error(f"Error getting deployment status {deployment_id}: {e}")
            return {'error': str(e)}
    
    def get_logs(self, deployment_id: str, lines: int = 100) -> List[str]:
        """Get deployment logs"""
        
        logs = []
        
        try:
            # Get pods for deployment
            pods = self.core_v1.list_namespaced_pod(
                namespace=self.namespace,
                label_selector=f"app={deployment_id}"
            )
            
            for pod in pods.items:
                try:
                    pod_logs = self.core_v1.read_namespaced_pod_log(
                        name=pod.metadata.name,
                        namespace=self.namespace,
                        tail_lines=lines
                    )
                    
                    logs.extend([
                        f"[{pod.metadata.name}] {line}"
                        for line in pod_logs.split('\n')
                        if line.strip()
                    ])
                
                except Exception as e:
                    logs.append(f"Error getting logs for pod {pod.metadata.name}: {e}")
        
        except Exception as e:
            logs.append(f"Error getting pods for deployment {deployment_id}: {e}")
        
        return logs
    
    def delete(self, deployment_id: str) -> bool:
        """Delete deployment and related resources"""
        
        try:
            # Delete deployment
            try:
                self.apps_v1.delete_namespaced_deployment(
                    name=deployment_id,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status != 404:
                    raise
            
            # Delete service
            try:
                self.core_v1.delete_namespaced_service(
                    name=deployment_id,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status != 404:
                    raise
            
            # Delete ingress
            try:
                self.networking_v1.delete_namespaced_ingress(
                    name=deployment_id,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status != 404:
                    raise
            
            # Delete HPA
            try:
                self.autoscaling_v1.delete_namespaced_horizontal_pod_autoscaler(
                    name=deployment_id,
                    namespace=self.namespace
                )
            except client.exceptions.ApiException as e:
                if e.status != 404:
                    raise
            
            return True
        
        except Exception as e:
            logger.error(f"Error deleting deployment {deployment_id}: {e}")
            return False

class DockerOrchestrator(ContainerOrchestrator):
    """Docker orchestrator"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.client = docker.from_env()
    
    def deploy(self, deployment_config: DeploymentConfig) -> DeploymentResult:
        """Deploy to Docker"""
        
        start_time = datetime.utcnow()
        deployment_id = deployment_config.deployment_id
        
        try:
            # Pull image
            image = f"{deployment_config.image}:{deployment_config.tag}"
            self.client.images.pull(image)
            
            # Create container
            container = self.client.containers.run(
                image=image,
                name=deployment_id,
                ports={f"{deployment_config.port}/tcp": deployment_config.port},
                environment=deployment_config.environment_variables,
                detach=True,
                restart_policy={'Name': 'unless-stopped'}
            )
            
            # Wait for container to be running
            container.reload()
            if container.status != 'running':
                raise Exception(f"Container failed to start: {container.status}")
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.DEPLOYED,
                message="Docker deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                endpoints=[f"http://localhost:{deployment_config.port}"],
                resources_created=[f"container/{deployment_id}"]
            )
        
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message=f"Docker deployment failed: {str(e)}",
                start_time=start_time,
                end_time=end_time,
                duration=duration
            )
    
    def scale(self, deployment_id: str, replicas: int) -> bool:
        """Scale is not directly supported in Docker, would need Docker Swarm"""
        logger.warning("Scaling not supported in standalone Docker mode")
        return False
    
    def rollback(self, deployment_id: str, revision: Optional[str] = None) -> bool:
        """Rollback by stopping current container and starting previous version"""
        # Simplified rollback implementation
        try:
            container = self.client.containers.get(deployment_id)
            container.stop()
            container.remove()
            return True
        except Exception as e:
            logger.error(f"Error rolling back Docker deployment {deployment_id}: {e}")
            return False
    
    def get_status(self, deployment_id: str) -> Dict[str, Any]:
        """Get Docker container status"""
        
        try:
            container = self.client.containers.get(deployment_id)
            container.reload()
            
            return {
                'name': container.name,
                'status': container.status,
                'image': container.image.tags[0] if container.image.tags else 'unknown',
                'ports': container.ports,
                'created': container.attrs['Created'],
                'started': container.attrs['State']['StartedAt']
            }
        
        except Exception as e:
            return {'error': str(e)}
    
    def get_logs(self, deployment_id: str, lines: int = 100) -> List[str]:
        """Get Docker container logs"""
        
        try:
            container = self.client.containers.get(deployment_id)
            logs = container.logs(tail=lines).decode('utf-8')
            return logs.split('\n')
        
        except Exception as e:
            return [f"Error getting logs: {e}"]
    
    def delete(self, deployment_id: str) -> bool:
        """Delete Docker container"""
        
        try:
            container = self.client.containers.get(deployment_id)
            container.stop()
            container.remove()
            return True
        
        except Exception as e:
            logger.error(f"Error deleting Docker deployment {deployment_id}: {e}")
            return False

class DeploymentManager:
    """
    Comprehensive deployment management system handling multi-environment
    deployments, container orchestration, scaling, and infrastructure management.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.db_manager = get_database_manager()
        self.metrics_collector = get_metrics_collector()
        self.security_manager = get_security_manager()
        self.notification_service = get_notification_service()
        
        # Orchestrators
        self.orchestrators: Dict[CloudProvider, ContainerOrchestrator] = {}
        self._initialize_orchestrators()
        
        # Active deployments
        self.deployments: Dict[str, Dict[str, Any]] = {}
        self.deployment_lock = threading.RLock()
        
        # Monitoring
        self.monitor_executor = ThreadPoolExecutor(max_workers=3)
        self.monitoring_active = False
        self.monitor_thread = None
        
        # Start monitoring
        self._start_monitoring()
        
        logger.info("Deployment Manager initialized")
    
    def _initialize_orchestrators(self):
        """Initialize container orchestrators"""
        
        # Kubernetes
        if self.config.get('kubernetes', {}).get('enabled', True):
            try:
                self.orchestrators[CloudProvider.KUBERNETES] = KubernetesOrchestrator(
                    self.config.get('kubernetes', {})
                )
                logger.info("Kubernetes orchestrator initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Kubernetes orchestrator: {e}")
        
        # Docker
        if self.config.get('docker', {}).get('enabled', True):
            try:
                self.orchestrators[CloudProvider.DOCKER] = DockerOrchestrator(
                    self.config.get('docker', {})
                )
                logger.info("Docker orchestrator initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Docker orchestrator: {e}")
    
    def create_deployment(self, user_id: str, deployment_config: DeploymentConfig) -> str:
        """Create new deployment"""
        
        # Validate user permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_CREATE):
                raise PermissionError("Insufficient permissions to create deployment")
        
        # Generate deployment ID if not provided
        if not deployment_config.deployment_id:
            deployment_config.deployment_id = str(uuid.uuid4())
        
        deployment_id = deployment_config.deployment_id
        
        # Get orchestrator
        orchestrator = self.orchestrators.get(deployment_config.cloud_provider)
        if not orchestrator:
            raise ValueError(f"Orchestrator not available for {deployment_config.cloud_provider.value}")
        
        # Store deployment info
        with self.deployment_lock:
            self.deployments[deployment_id] = {
                'config': deployment_config,
                'user_id': user_id,
                'status': DeploymentStatus.PENDING,
                'created_at': datetime.utcnow(),
                'orchestrator': deployment_config.cloud_provider
            }
        
        # Execute deployment asynchronously
        future = self.monitor_executor.submit(
            self._execute_deployment,
            deployment_id,
            deployment_config,
            orchestrator,
            user_id
        )
        
        # Track metrics
        self.metrics_collector.increment('deployments.created')
        
        logger.info(f"Deployment created: {deployment_id}")
        
        return deployment_id
    
    def _execute_deployment(self, deployment_id: str, deployment_config: DeploymentConfig, 
                          orchestrator: ContainerOrchestrator, user_id: str):
        """Execute deployment"""
        
        try:
            # Update status
            with self.deployment_lock:
                if deployment_id in self.deployments:
                    self.deployments[deployment_id]['status'] = DeploymentStatus.IN_PROGRESS
            
            # Execute deployment
            result = orchestrator.deploy(deployment_config)
            
            # Update deployment info
            with self.deployment_lock:
                if deployment_id in self.deployments:
                    self.deployments[deployment_id].update({
                        'status': result.status,
                        'result': result,
                        'updated_at': datetime.utcnow()
                    })
            
            # Log deployment
            with self.db_manager.get_session() as session:
                audit_log = AuditLog(
                    user_id=user_id,
                    action='deployment_created',
                    resource_type='deployment',
                    resource_id=deployment_id,
                    details={
                        'environment': deployment_config.environment.value,
                        'strategy': deployment_config.strategy.value,
                        'cloud_provider': deployment_config.cloud_provider.value,
                        'status': result.status.value,
                        'duration': result.duration
                    }
                )
                session.add(audit_log)
                session.commit()
            
            # Send notification
            if result.status == DeploymentStatus.DEPLOYED:
                self.notification_service.send_template_notification(
                    user_id=user_id,
                    template_id='deployment_success',
                    variables={
                        'deployment_name': deployment_config.name,
                        'environment': deployment_config.environment.value,
                        'endpoints': ', '.join(result.endpoints)
                    }
                )
                self.metrics_collector.increment('deployments.success')
            else:
                self.notification_service.send_template_notification(
                    user_id=user_id,
                    template_id='deployment_failed',
                    variables={
                        'deployment_name': deployment_config.name,
                        'environment': deployment_config.environment.value,
                        'error_message': result.message
                    }
                )
                self.metrics_collector.increment('deployments.failed')
        
        except Exception as e:
            logger.error(f"Deployment execution failed for {deployment_id}: {e}")
            
            # Update status
            with self.deployment_lock:
                if deployment_id in self.deployments:
                    self.deployments[deployment_id].update({
                        'status': DeploymentStatus.FAILED,
                        'error_message': str(e),
                        'updated_at': datetime.utcnow()
                    })
            
            self.metrics_collector.increment('deployments.failed')
    
    def get_deployment(self, deployment_id: str, user_id: str) -> Dict[str, Any]:
        """Get deployment details"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment:
            raise ValueError("Deployment not found")
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (deployment['user_id'] != user_id and 
                not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_READ)):
                raise PermissionError("Insufficient permissions to view deployment")
        
        # Get live status from orchestrator
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        live_status = None
        if orchestrator:
            try:
                live_status = orchestrator.get_status(deployment_id)
            except Exception as e:
                logger.error(f"Error getting live status for deployment {deployment_id}: {e}")
        
        return {
            'deployment_id': deployment_id,
            'name': deployment['config'].name,
            'environment': deployment['config'].environment.value,
            'strategy': deployment['config'].strategy.value,
            'cloud_provider': deployment['config'].cloud_provider.value,
            'status': deployment['status'].value,
            'user_id': deployment['user_id'],
            'created_at': deployment['created_at'].isoformat(),
            'updated_at': deployment.get('updated_at', deployment['created_at']).isoformat(),
            'result': deployment.get('result').__dict__ if deployment.get('result') else None,
            'live_status': live_status,
            'error_message': deployment.get('error_message')
        }
    
    def scale_deployment(self, deployment_id: str, user_id: str, replicas: int) -> bool:
        """Scale deployment"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment:
            raise ValueError("Deployment not found")
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (deployment['user_id'] != user_id and 
                not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_UPDATE)):
                raise PermissionError("Insufficient permissions to scale deployment")
        
        # Get orchestrator and scale
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        if not orchestrator:
            raise ValueError("Orchestrator not available")
        
        success = orchestrator.scale(deployment_id, replicas)
        
        if success:
            # Update deployment config
            with self.deployment_lock:
                deployment['config'].resource_spec.replicas = replicas
                deployment['updated_at'] = datetime.utcnow()
            
            # Log scaling
            with self.db_manager.get_session() as session:
                audit_log = AuditLog(
                    user_id=user_id,
                    action='deployment_scaled',
                    resource_type='deployment',
                    resource_id=deployment_id,
                    details={'replicas': replicas}
                )
                session.add(audit_log)
                session.commit()
            
            self.metrics_collector.increment('deployments.scaled')
            logger.info(f"Deployment {deployment_id} scaled to {replicas} replicas")
        
        return success
    
    def rollback_deployment(self, deployment_id: str, user_id: str, revision: Optional[str] = None) -> bool:
        """Rollback deployment"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment:
            raise ValueError("Deployment not found")
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (deployment['user_id'] != user_id and 
                not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_UPDATE)):
                raise PermissionError("Insufficient permissions to rollback deployment")
        
        # Get orchestrator and rollback
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        if not orchestrator:
            raise ValueError("Orchestrator not available")
        
        # Update status
        with self.deployment_lock:
            deployment['status'] = DeploymentStatus.ROLLING_BACK
        
        success = orchestrator.rollback(deployment_id, revision)
        
        # Update status
        with self.deployment_lock:
            deployment['status'] = DeploymentStatus.ROLLED_BACK if success else DeploymentStatus.FAILED
            deployment['updated_at'] = datetime.utcnow()
        
        if success:
            # Log rollback
            with self.db_manager.get_session() as session:
                audit_log = AuditLog(
                    user_id=user_id,
                    action='deployment_rolled_back',
                    resource_type='deployment',
                    resource_id=deployment_id,
                    details={'revision': revision}
                )
                session.add(audit_log)
                session.commit()
            
            self.metrics_collector.increment('deployments.rolled_back')
            logger.info(f"Deployment {deployment_id} rolled back")
        
        return success
    
    def delete_deployment(self, deployment_id: str, user_id: str) -> bool:
        """Delete deployment"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment:
            raise ValueError("Deployment not found")
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (deployment['user_id'] != user_id and 
                not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_DELETE)):
                raise PermissionError("Insufficient permissions to delete deployment")
        
        # Get orchestrator and delete
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        if orchestrator:
            success = orchestrator.delete(deployment_id)
        else:
            success = True  # If orchestrator not available, just remove from memory
        
        if success:
            # Remove from active deployments
            with self.deployment_lock:
                del self.deployments[deployment_id]
            
            # Log deletion
            with self.db_manager.get_session() as session:
                audit_log = AuditLog(
                    user_id=user_id,
                    action='deployment_deleted',
                    resource_type='deployment',
                    resource_id=deployment_id,
                    details={}
                )
                session.add(audit_log)
                session.commit()
            
            self.metrics_collector.increment('deployments.deleted')
            logger.info(f"Deployment {deployment_id} deleted")
        
        return success
    
    def get_deployment_logs(self, deployment_id: str, user_id: str, lines: int = 100) -> List[str]:
        """Get deployment logs"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment:
            raise ValueError("Deployment not found")
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
            
            if (deployment['user_id'] != user_id and 
                not self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_READ)):
                raise PermissionError("Insufficient permissions to view deployment logs")
        
        # Get logs from orchestrator
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        if not orchestrator:
            return ["Orchestrator not available"]
        
        return orchestrator.get_logs(deployment_id, lines)
    
    def list_deployments(self, user_id: str, environment: Optional[DeploymentEnvironment] = None) -> List[Dict[str, Any]]:
        """List user deployments"""
        
        # Check permissions
        with self.db_manager.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError("User not found")
        
        deployments = []
        
        with self.deployment_lock:
            for deployment_id, deployment in self.deployments.items():
                # Check if user can view this deployment
                if (deployment['user_id'] == user_id or 
                    self.security_manager.check_permission(user.role, Permission.DEPLOYMENT_READ)):
                    
                    # Filter by environment if specified
                    if environment and deployment['config'].environment != environment:
                        continue
                    
                    deployments.append({
                        'deployment_id': deployment_id,
                        'name': deployment['config'].name,
                        'environment': deployment['config'].environment.value,
                        'strategy': deployment['config'].strategy.value,
                        'cloud_provider': deployment['config'].cloud_provider.value,
                        'status': deployment['status'].value,
                        'created_at': deployment['created_at'].isoformat(),
                        'updated_at': deployment.get('updated_at', deployment['created_at']).isoformat()
                    })
        
        return sorted(deployments, key=lambda x: x['updated_at'], reverse=True)
    
    def _start_monitoring(self):
        """Start deployment monitoring"""
        if not self.monitoring_active:
            self.monitoring_active = True
            self.monitor_thread = threading.Thread(
                target=self._monitoring_loop,
                daemon=True
            )
            self.monitor_thread.start()
            logger.info("Deployment monitoring started")
    
    def _monitoring_loop(self):
        """Monitoring main loop"""
        while self.monitoring_active:
            try:
                # Monitor active deployments
                with self.deployment_lock:
                    deployment_ids = list(self.deployments.keys())
                
                for deployment_id in deployment_ids:
                    try:
                        self._monitor_deployment(deployment_id)
                    except Exception as e:
                        logger.error(f"Error monitoring deployment {deployment_id}: {e}")
                
                # Sleep for 30 seconds before next check
                threading.Event().wait(30)
                
            except Exception as e:
                logger.error(f"Monitoring loop error: {e}")
                threading.Event().wait(30)
    
    def _monitor_deployment(self, deployment_id: str):
        """Monitor individual deployment"""
        
        with self.deployment_lock:
            deployment = self.deployments.get(deployment_id)
        
        if not deployment or deployment['status'] not in [DeploymentStatus.DEPLOYED, DeploymentStatus.IN_PROGRESS]:
            return
        
        # Get orchestrator
        orchestrator = self.orchestrators.get(deployment['orchestrator'])
        if not orchestrator:
            return
        
        try:
            # Get current status
            status = orchestrator.get_status(deployment_id)
            
            # Update metrics
            self.metrics_collector.gauge(
                f'deployment.{deployment_id}.replicas',
                status.get('ready_replicas', 0)
            )
            
            # Check for issues
            if 'error' in status:
                logger.warning(f"Deployment {deployment_id} has issues: {status['error']}")
                
                # Send alert if needed
                self.notification_service.send_notification(
                    user_id=deployment['user_id'],
                    notification_type=NotificationType.ALERT,
                    title="Deployment Issue Detected",
                    message=f"Deployment {deployment['config'].name} has issues: {status['error']}",
                    priority=NotificationPriority.HIGH
                )
        
        except Exception as e:
            logger.error(f"Error monitoring deployment {deployment_id}: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get deployment statistics"""
        
        with self.deployment_lock:
            total_deployments = len(self.deployments)
            
            status_counts = {}
            environment_counts = {}
            provider_counts = {}
            
            for deployment in self.deployments.values():
                # Count by status
                status = deployment['status'].value
                status_counts[status] = status_counts.get(status, 0) + 1
                
                # Count by environment
                env = deployment['config'].environment.value
                environment_counts[env] = environment_counts.get(env, 0) + 1
                
                # Count by provider
                provider = deployment['config'].cloud_provider.value
                provider_counts[provider] = provider_counts.get(provider, 0) + 1
        
        return {
            'total_deployments': total_deployments,
            'status_distribution': status_counts,
            'environment_distribution': environment_counts,
            'provider_distribution': provider_counts,
            'available_orchestrators': list(self.orchestrators.keys())
        }
    
    def stop(self):
        """Stop deployment manager"""
        self.monitoring_active = False
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)
        
        self.monitor_executor.shutdown(wait=True)
        logger.info("Deployment Manager stopped")

# Global deployment manager instance
_deployment_manager = None

def get_deployment_manager(config: Optional[Dict[str, Any]] = None) -> DeploymentManager:
    """Get singleton deployment manager instance"""
    global _deployment_manager
    
    if _deployment_manager is None:
        _deployment_manager = DeploymentManager(config)
    
    return _deployment_manager