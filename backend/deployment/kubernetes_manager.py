#!/usr/bin/env python3
"""Kubernetes Deployment Manager for Connect by Snash Framework.

This module provides comprehensive Kubernetes deployment capabilities including
deployment orchestration, service management, ingress configuration,
namespace management, and advanced deployment strategies.
"""

import asyncio
import json
import yaml
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import base64
import tempfile
from collections import defaultdict

try:
    from kubernetes import client, config, watch
    from kubernetes.client.rest import ApiException
    KUBERNETES_AVAILABLE = True
except ImportError:
    KUBERNETES_AVAILABLE = False
    client = None
    config = None
    watch = None
    ApiException = Exception

# Internal imports
from .deployment_manager import ServiceConfig, DeploymentConfig, Platform
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..utils.logger import get_logger

logger = get_logger(__name__)


class KubernetesResourceType(Enum):
    """Kubernetes resource types."""
    DEPLOYMENT = "Deployment"
    SERVICE = "Service"
    INGRESS = "Ingress"
    CONFIGMAP = "ConfigMap"
    SECRET = "Secret"
    PERSISTENT_VOLUME = "PersistentVolume"
    PERSISTENT_VOLUME_CLAIM = "PersistentVolumeClaim"
    HORIZONTAL_POD_AUTOSCALER = "HorizontalPodAutoscaler"
    NETWORK_POLICY = "NetworkPolicy"
    SERVICE_ACCOUNT = "ServiceAccount"
    ROLE = "Role"
    ROLE_BINDING = "RoleBinding"
    CLUSTER_ROLE = "ClusterRole"
    CLUSTER_ROLE_BINDING = "ClusterRoleBinding"


class ServiceType(Enum):
    """Kubernetes service types."""
    CLUSTER_IP = "ClusterIP"
    NODE_PORT = "NodePort"
    LOAD_BALANCER = "LoadBalancer"
    EXTERNAL_NAME = "ExternalName"


class IngressClass(Enum):
    """Kubernetes ingress classes."""
    NGINX = "nginx"
    TRAEFIK = "traefik"
    ISTIO = "istio"
    AMBASSADOR = "ambassador"
    CONTOUR = "contour"


@dataclass
class KubernetesResource:
    """Base Kubernetes resource configuration."""
    api_version: str
    kind: str
    metadata: Dict[str, Any]
    spec: Dict[str, Any]
    status: Optional[Dict[str, Any]] = None


@dataclass
class KubernetesDeployment:
    """Kubernetes deployment configuration."""
    name: str
    namespace: str
    image: str
    tag: str = "latest"
    replicas: int = 1
    ports: List[Dict[str, Any]] = field(default_factory=list)
    environment: Dict[str, str] = field(default_factory=dict)
    secrets: List[str] = field(default_factory=list)
    config_maps: List[str] = field(default_factory=list)
    volumes: List[Dict[str, Any]] = field(default_factory=list)
    volume_mounts: List[Dict[str, Any]] = field(default_factory=list)
    resources: Dict[str, Any] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    selector: Dict[str, str] = field(default_factory=dict)
    strategy: Dict[str, Any] = field(default_factory=dict)
    readiness_probe: Optional[Dict[str, Any]] = None
    liveness_probe: Optional[Dict[str, Any]] = None
    startup_probe: Optional[Dict[str, Any]] = None
    security_context: Optional[Dict[str, Any]] = None
    service_account: Optional[str] = None
    node_selector: Dict[str, str] = field(default_factory=dict)
    tolerations: List[Dict[str, Any]] = field(default_factory=list)
    affinity: Optional[Dict[str, Any]] = None
    priority_class: Optional[str] = None
    restart_policy: str = "Always"
    termination_grace_period: int = 30


@dataclass
class KubernetesService:
    """Kubernetes service configuration."""
    name: str
    namespace: str
    service_type: ServiceType = ServiceType.CLUSTER_IP
    ports: List[Dict[str, Any]] = field(default_factory=list)
    selector: Dict[str, str] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    external_ips: List[str] = field(default_factory=list)
    load_balancer_ip: Optional[str] = None
    load_balancer_source_ranges: List[str] = field(default_factory=list)
    external_name: Optional[str] = None
    session_affinity: str = "None"
    external_traffic_policy: str = "Cluster"


@dataclass
class KubernetesIngress:
    """Kubernetes ingress configuration."""
    name: str
    namespace: str
    ingress_class: IngressClass = IngressClass.NGINX
    rules: List[Dict[str, Any]] = field(default_factory=list)
    tls: List[Dict[str, Any]] = field(default_factory=list)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    default_backend: Optional[Dict[str, Any]] = None


@dataclass
class KubernetesSecret:
    """Kubernetes secret configuration."""
    name: str
    namespace: str
    secret_type: str = "Opaque"
    data: Dict[str, str] = field(default_factory=dict)
    string_data: Dict[str, str] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)


@dataclass
class KubernetesConfigMap:
    """Kubernetes ConfigMap configuration."""
    name: str
    namespace: str
    data: Dict[str, str] = field(default_factory=dict)
    binary_data: Dict[str, bytes] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)


@dataclass
class KubernetesDeploymentResult:
    """Result of Kubernetes deployment operation."""
    success: bool
    resources_created: List[str] = field(default_factory=list)
    resources_updated: List[str] = field(default_factory=list)
    resources_failed: List[str] = field(default_factory=list)
    deployments_ready: List[str] = field(default_factory=list)
    services_created: List[str] = field(default_factory=list)
    ingresses_created: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    deployment_time: Optional[timedelta] = None
    rollout_status: Dict[str, str] = field(default_factory=dict)


class KubernetesManager:
    """Comprehensive Kubernetes deployment management system."""
    
    def __init__(self,
                 kubeconfig_path: Optional[str] = None,
                 context: Optional[str] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 default_namespace: str = "default"):
        """Initialize Kubernetes manager.
        
        Args:
            kubeconfig_path: Path to kubeconfig file
            context: Kubernetes context to use
            metrics_collector: Metrics collector instance
            default_namespace: Default namespace for deployments
        """
        if not KUBERNETES_AVAILABLE:
            raise ImportError("Kubernetes client library not available. Install with: pip install kubernetes")
        
        self.metrics_collector = metrics_collector
        self.default_namespace = default_namespace
        
        # Initialize Kubernetes client
        try:
            if kubeconfig_path:
                config.load_kube_config(config_file=kubeconfig_path, context=context)
            else:
                try:
                    config.load_incluster_config()
                except config.ConfigException:
                    config.load_kube_config(context=context)
        except Exception as e:
            logger.error(f"Failed to load Kubernetes configuration: {e}")
            raise
        
        # Initialize API clients
        self.apps_v1 = client.AppsV1Api()
        self.core_v1 = client.CoreV1Api()
        self.networking_v1 = client.NetworkingV1Api()
        self.autoscaling_v1 = client.AutoscalingV1Api()
        self.rbac_v1 = client.RbacAuthorizationV1Api()
        
        # Deployment state
        self.active_deployments: Dict[str, Any] = {}
        self.managed_resources: Dict[str, List[str]] = defaultdict(list)
        self.deployment_history: List[Dict[str, Any]] = []
        
        # Statistics
        self.stats = {
            'deployments_created': 0,
            'deployments_updated': 0,
            'deployments_failed': 0,
            'services_created': 0,
            'ingresses_created': 0,
            'secrets_created': 0,
            'configmaps_created': 0
        }
        
        logger.info("KubernetesManager initialized")
    
    async def validate_config(self, config: DeploymentConfig) -> Dict[str, Any]:
        """Validate Kubernetes deployment configuration."""
        errors = []
        warnings = []
        
        try:
            # Test cluster connectivity
            version = self.core_v1.get_api_resources()
            logger.debug(f"Connected to Kubernetes cluster")
        except Exception as e:
            errors.append(f"Cannot connect to Kubernetes cluster: {e}")
            return {'valid': False, 'errors': errors, 'warnings': warnings}
        
        # Validate namespace
        try:
            self.core_v1.read_namespace(name=config.namespace)
        except ApiException as e:
            if e.status == 404:
                warnings.append(f"Namespace does not exist and will be created: {config.namespace}")
            else:
                errors.append(f"Error accessing namespace {config.namespace}: {e}")
        
        # Validate services
        for service in config.services:
            # Validate image format
            if not service.image or ':' not in service.image:
                warnings.append(f"Service {service.name}: image tag not specified, using 'latest'")
            
            # Validate replicas
            if service.replicas < 1:
                errors.append(f"Service {service.name}: replicas must be >= 1")
            
            # Validate resources
            if hasattr(service, 'resources') and service.resources:
                memory = service.resources.get('memory')
                if memory and not self._validate_kubernetes_resource_format(memory):
                    errors.append(f"Service {service.name}: invalid memory format: {memory}")
                
                cpu = service.resources.get('cpu')
                if cpu and not self._validate_kubernetes_resource_format(cpu):
                    errors.append(f"Service {service.name}: invalid CPU format: {cpu}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def _validate_kubernetes_resource_format(self, resource: str) -> bool:
        """Validate Kubernetes resource format (e.g., '100m', '1Gi', '2')."""
        import re
        # CPU: can be integer, decimal, or with 'm' suffix
        # Memory: can be integer or with Ki, Mi, Gi, Ti, Pi, Ei, K, M, G, T, P, E suffix
        cpu_pattern = r'^\d+(\.\d+)?m?$'
        memory_pattern = r'^\d+(\.\d+)?([KMGTPE]i?)?$'
        
        return bool(re.match(cpu_pattern, str(resource)) or re.match(memory_pattern, str(resource)))
    
    async def deploy_service(self,
                           service: ServiceConfig,
                           strategy: str = 'rolling_update',
                           namespace: str = 'default') -> Dict[str, Any]:
        """Deploy a service to Kubernetes.
        
        Args:
            service: Service configuration
            strategy: Deployment strategy
            namespace: Kubernetes namespace
            
        Returns:
            Dictionary with deployment result
        """
        logger.info(f"Deploying Kubernetes service: {service.name}")
        
        result = KubernetesDeploymentResult(success=False)
        start_time = datetime.utcnow()
        
        try:
            # Ensure namespace exists
            await self._ensure_namespace_exists(namespace, result)
            
            # Convert ServiceConfig to Kubernetes resources
            k8s_deployment = self._service_config_to_k8s_deployment(service, namespace)
            k8s_service = self._service_config_to_k8s_service(service, namespace)
            
            # Create secrets and configmaps if needed
            await self._create_secrets_and_configmaps(service, namespace, result)
            
            # Deploy based on strategy
            if strategy == 'rolling_update':
                await self._deploy_rolling_update(k8s_deployment, k8s_service, result)
            elif strategy == 'blue_green':
                await self._deploy_blue_green(k8s_deployment, k8s_service, result)
            elif strategy == 'canary':
                await self._deploy_canary(k8s_deployment, k8s_service, result)
            elif strategy == 'recreate':
                await self._deploy_recreate(k8s_deployment, k8s_service, result)
            else:
                await self._deploy_simple(k8s_deployment, k8s_service, result)
            
            # Wait for deployment to be ready
            await self._wait_for_deployment_ready(k8s_deployment.name, namespace, result)
            
            result.success = True
            result.deployment_time = datetime.utcnow() - start_time
            
            # Update statistics
            self.stats['deployments_created'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('kubernetes.deployments.created')
                self.metrics_collector.record_histogram(
                    'kubernetes.deployment.duration',
                    result.deployment_time.total_seconds()
                )
            
            logger.info(f"Kubernetes service deployed successfully: {service.name}")
            
        except Exception as e:
            logger.error(f"Kubernetes service deployment failed: {service.name} - {e}")
            result.success = False
            result.error_message = str(e)
            result.logs.append(f"Deployment failed: {e}")
            
            # Update statistics
            self.stats['deployments_failed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('kubernetes.deployments.failed')
        
        return {
            'success': result.success,
            'error': result.error_message,
            'resources_created': result.resources_created,
            'logs': result.logs
        }
    
    async def _ensure_namespace_exists(self, namespace: str, result: KubernetesDeploymentResult):
        """Ensure Kubernetes namespace exists."""
        try:
            self.core_v1.read_namespace(name=namespace)
            result.logs.append(f"Namespace exists: {namespace}")
        except ApiException as e:
            if e.status == 404:
                # Create namespace
                namespace_body = client.V1Namespace(
                    metadata=client.V1ObjectMeta(
                        name=namespace,
                        labels={'snash.managed': 'true'}
                    )
                )
                
                self.core_v1.create_namespace(body=namespace_body)
                result.logs.append(f"Namespace created: {namespace}")
                result.resources_created.append(f"namespace/{namespace}")
            else:
                raise Exception(f"Error accessing namespace {namespace}: {e}")
    
    def _service_config_to_k8s_deployment(self, service: ServiceConfig, namespace: str) -> KubernetesDeployment:
        """Convert ServiceConfig to KubernetesDeployment."""
        # Extract image and tag
        image_parts = service.image.split(':')
        image_name = image_parts[0]
        image_tag = image_parts[1] if len(image_parts) > 1 else service.version or 'latest'
        
        # Create deployment configuration
        deployment = KubernetesDeployment(
            name=service.name,
            namespace=namespace,
            image=image_name,
            tag=image_tag,
            replicas=service.replicas,
            environment=service.environment_vars,
            labels={
                'app': service.name,
                'version': image_tag,
                'snash.service': service.name,
                'snash.namespace': namespace,
                **service.labels
            },
            selector={'app': service.name}
        )
        
        # Configure ports
        if hasattr(service, 'port') and service.port:
            deployment.ports = [{
                'name': 'http',
                'containerPort': service.port,
                'protocol': 'TCP'
            }]
        
        # Configure resources
        if hasattr(service, 'resources') and service.resources:
            deployment.resources = {
                'requests': {},
                'limits': {}
            }
            
            for resource_type in ['cpu', 'memory']:
                if resource_type in service.resources:
                    value = service.resources[resource_type]
                    deployment.resources['requests'][resource_type] = value
                    deployment.resources['limits'][resource_type] = value
        
        # Configure volumes
        if hasattr(service, 'volumes') and service.volumes:
            for volume in service.volumes:
                volume_name = volume.get('name', f"{service.name}-volume")
                
                # Add volume to deployment
                deployment.volumes.append({
                    'name': volume_name,
                    'persistentVolumeClaim': {
                        'claimName': volume.get('claim_name', volume_name)
                    }
                })
                
                # Add volume mount
                deployment.volume_mounts.append({
                    'name': volume_name,
                    'mountPath': volume.get('mount_path', '/data')
                })
        
        # Configure health checks
        if hasattr(service, 'health_check') and service.health_check:
            health_check = service.health_check
            
            if 'readiness' in health_check:
                deployment.readiness_probe = self._create_probe(health_check['readiness'])
            
            if 'liveness' in health_check:
                deployment.liveness_probe = self._create_probe(health_check['liveness'])
            
            if 'startup' in health_check:
                deployment.startup_probe = self._create_probe(health_check['startup'])
        
        return deployment
    
    def _service_config_to_k8s_service(self, service: ServiceConfig, namespace: str) -> KubernetesService:
        """Convert ServiceConfig to KubernetesService."""
        k8s_service = KubernetesService(
            name=service.name,
            namespace=namespace,
            selector={'app': service.name},
            labels={
                'app': service.name,
                'snash.service': service.name,
                'snash.namespace': namespace,
                **service.labels
            }
        )
        
        # Configure ports
        if hasattr(service, 'port') and service.port:
            k8s_service.ports = [{
                'name': 'http',
                'port': service.port,
                'targetPort': service.port,
                'protocol': 'TCP'
            }]
        
        return k8s_service
    
    def _create_probe(self, probe_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create Kubernetes probe configuration."""
        probe = {
            'initialDelaySeconds': probe_config.get('initial_delay', 30),
            'periodSeconds': probe_config.get('period', 10),
            'timeoutSeconds': probe_config.get('timeout', 5),
            'successThreshold': probe_config.get('success_threshold', 1),
            'failureThreshold': probe_config.get('failure_threshold', 3)
        }
        
        # Configure probe type
        if 'http' in probe_config:
            http_config = probe_config['http']
            probe['httpGet'] = {
                'path': http_config.get('path', '/health'),
                'port': http_config.get('port', 8080),
                'scheme': http_config.get('scheme', 'HTTP')
            }
        elif 'tcp' in probe_config:
            tcp_config = probe_config['tcp']
            probe['tcpSocket'] = {
                'port': tcp_config.get('port', 8080)
            }
        elif 'exec' in probe_config:
            exec_config = probe_config['exec']
            probe['exec'] = {
                'command': exec_config.get('command', [])
            }
        
        return probe
    
    async def _create_secrets_and_configmaps(self, service: ServiceConfig, namespace: str, result: KubernetesDeploymentResult):
        """Create secrets and configmaps for the service."""
        # Create secrets
        if hasattr(service, 'secrets') and service.secrets:
            for secret_name in service.secrets:
                await self._create_secret(secret_name, namespace, {}, result)
        
        # Create configmaps (if any configuration data is provided)
        # This would be extended based on actual configuration requirements
        pass
    
    async def _create_secret(self, name: str, namespace: str, data: Dict[str, str], result: KubernetesDeploymentResult):
        """Create Kubernetes secret."""
        try:
            # Check if secret already exists
            self.core_v1.read_namespaced_secret(name=name, namespace=namespace)
            result.logs.append(f"Secret already exists: {name}")
        except ApiException as e:
            if e.status == 404:
                # Create secret
                secret_body = client.V1Secret(
                    metadata=client.V1ObjectMeta(
                        name=name,
                        namespace=namespace,
                        labels={'snash.managed': 'true'}
                    ),
                    type='Opaque',
                    data={k: base64.b64encode(v.encode()).decode() for k, v in data.items()}
                )
                
                self.core_v1.create_namespaced_secret(namespace=namespace, body=secret_body)
                result.logs.append(f"Secret created: {name}")
                result.resources_created.append(f"secret/{name}")
                self.stats['secrets_created'] += 1
            else:
                raise Exception(f"Error accessing secret {name}: {e}")
    
    async def _deploy_simple(self, deployment: KubernetesDeployment, service: KubernetesService, result: KubernetesDeploymentResult):
        """Deploy using simple strategy."""
        # Create or update deployment
        await self._create_or_update_deployment(deployment, result)
        
        # Create or update service
        await self._create_or_update_service(service, result)
    
    async def _deploy_rolling_update(self, deployment: KubernetesDeployment, service: KubernetesService, result: KubernetesDeploymentResult):
        """Deploy using rolling update strategy."""
        # Configure rolling update strategy
        deployment.strategy = {
            'type': 'RollingUpdate',
            'rollingUpdate': {
                'maxUnavailable': '25%',
                'maxSurge': '25%'
            }
        }
        
        await self._deploy_simple(deployment, service, result)
    
    async def _deploy_blue_green(self, deployment: KubernetesDeployment, service: KubernetesService, result: KubernetesDeploymentResult):
        """Deploy using blue-green strategy."""
        # Create green deployment
        green_deployment = deployment
        green_deployment.name = f"{deployment.name}-green"
        green_deployment.labels['version'] = 'green'
        green_deployment.selector = {'app': deployment.name, 'version': 'green'}
        
        # Deploy green version
        await self._create_or_update_deployment(green_deployment, result)
        
        # Wait for green deployment to be ready
        await self._wait_for_deployment_ready(green_deployment.name, deployment.namespace, result)
        
        # Update service to point to green version
        service.selector = {'app': deployment.name, 'version': 'green'}
        await self._create_or_update_service(service, result)
        
        # Clean up blue deployment
        try:
            self.apps_v1.delete_namespaced_deployment(
                name=deployment.name,
                namespace=deployment.namespace
            )
            result.logs.append(f"Blue deployment removed: {deployment.name}")
        except ApiException as e:
            if e.status != 404:
                result.logs.append(f"Warning: Failed to remove blue deployment: {e}")
        
        # Rename green deployment to original name
        # Note: Kubernetes doesn't support renaming, so we create a new deployment
        final_deployment = deployment
        final_deployment.labels['version'] = deployment.tag
        final_deployment.selector = {'app': deployment.name}
        
        await self._create_or_update_deployment(final_deployment, result)
        
        # Update service selector
        service.selector = {'app': deployment.name}
        await self._create_or_update_service(service, result)
        
        # Clean up green deployment
        try:
            self.apps_v1.delete_namespaced_deployment(
                name=green_deployment.name,
                namespace=deployment.namespace
            )
            result.logs.append(f"Green deployment removed: {green_deployment.name}")
        except ApiException as e:
            if e.status != 404:
                result.logs.append(f"Warning: Failed to remove green deployment: {e}")
    
    async def _deploy_canary(self, deployment: KubernetesDeployment, service: KubernetesService, result: KubernetesDeploymentResult):
        """Deploy using canary strategy."""
        canary_percentage = 10  # 10% canary traffic
        
        # Create canary deployment with reduced replicas
        canary_deployment = deployment
        canary_deployment.name = f"{deployment.name}-canary"
        canary_deployment.labels['version'] = 'canary'
        canary_deployment.selector = {'app': deployment.name, 'version': 'canary'}
        canary_deployment.replicas = max(1, int(deployment.replicas * canary_percentage / 100))
        
        # Deploy canary version
        await self._create_or_update_deployment(canary_deployment, result)
        
        # Wait for canary deployment to be ready
        await self._wait_for_deployment_ready(canary_deployment.name, deployment.namespace, result)
        
        # Update service selector to include both versions
        # Note: This is a simplified approach. In practice, you'd use a service mesh or ingress controller
        service.selector = {'app': deployment.name}
        await self._create_or_update_service(service, result)
        
        # Monitor canary metrics (simplified)
        canary_healthy = await self._monitor_canary_health(canary_deployment.name, deployment.namespace)
        
        if canary_healthy:
            # Promote canary to production
            result.logs.append("Promoting canary to production")
            
            # Scale up canary to full replicas
            canary_deployment.replicas = deployment.replicas
            await self._create_or_update_deployment(canary_deployment, result)
            
            # Remove old deployment
            try:
                self.apps_v1.delete_namespaced_deployment(
                    name=deployment.name,
                    namespace=deployment.namespace
                )
                result.logs.append(f"Old deployment removed: {deployment.name}")
            except ApiException as e:
                if e.status != 404:
                    result.logs.append(f"Warning: Failed to remove old deployment: {e}")
            
            # Rename canary to original name
            final_deployment = deployment
            final_deployment.labels['version'] = deployment.tag
            final_deployment.selector = {'app': deployment.name}
            
            await self._create_or_update_deployment(final_deployment, result)
            
            # Clean up canary deployment
            try:
                self.apps_v1.delete_namespaced_deployment(
                    name=canary_deployment.name,
                    namespace=deployment.namespace
                )
                result.logs.append(f"Canary deployment removed: {canary_deployment.name}")
            except ApiException as e:
                if e.status != 404:
                    result.logs.append(f"Warning: Failed to remove canary deployment: {e}")
        else:
            # Rollback canary
            result.logs.append("Canary failed health checks, rolling back")
            try:
                self.apps_v1.delete_namespaced_deployment(
                    name=canary_deployment.name,
                    namespace=deployment.namespace
                )
                result.logs.append(f"Canary deployment removed: {canary_deployment.name}")
            except ApiException as e:
                if e.status != 404:
                    result.logs.append(f"Warning: Failed to remove canary deployment: {e}")
            
            raise Exception("Canary deployment failed health checks")
    
    async def _deploy_recreate(self, deployment: KubernetesDeployment, service: KubernetesService, result: KubernetesDeploymentResult):
        """Deploy using recreate strategy."""
        # Configure recreate strategy
        deployment.strategy = {'type': 'Recreate'}
        
        await self._deploy_simple(deployment, service, result)
    
    async def _create_or_update_deployment(self, deployment: KubernetesDeployment, result: KubernetesDeploymentResult):
        """Create or update Kubernetes deployment."""
        # Build deployment body
        deployment_body = self._build_deployment_body(deployment)
        
        try:
            # Try to get existing deployment
            existing_deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment.name,
                namespace=deployment.namespace
            )
            
            # Update existing deployment
            self.apps_v1.patch_namespaced_deployment(
                name=deployment.name,
                namespace=deployment.namespace,
                body=deployment_body
            )
            
            result.logs.append(f"Deployment updated: {deployment.name}")
            result.resources_updated.append(f"deployment/{deployment.name}")
            self.stats['deployments_updated'] += 1
            
        except ApiException as e:
            if e.status == 404:
                # Create new deployment
                self.apps_v1.create_namespaced_deployment(
                    namespace=deployment.namespace,
                    body=deployment_body
                )
                
                result.logs.append(f"Deployment created: {deployment.name}")
                result.resources_created.append(f"deployment/{deployment.name}")
                self.stats['deployments_created'] += 1
            else:
                raise Exception(f"Error creating/updating deployment {deployment.name}: {e}")
    
    def _build_deployment_body(self, deployment: KubernetesDeployment) -> client.V1Deployment:
        """Build Kubernetes deployment body."""
        # Container specification
        container = client.V1Container(
            name=deployment.name,
            image=f"{deployment.image}:{deployment.tag}",
            ports=[client.V1ContainerPort(**port) for port in deployment.ports],
            env=[client.V1EnvVar(name=k, value=v) for k, v in deployment.environment.items()],
            resources=client.V1ResourceRequirements(**deployment.resources) if deployment.resources else None,
            volume_mounts=[client.V1VolumeMount(**vm) for vm in deployment.volume_mounts],
            readiness_probe=client.V1Probe(**deployment.readiness_probe) if deployment.readiness_probe else None,
            liveness_probe=client.V1Probe(**deployment.liveness_probe) if deployment.liveness_probe else None,
            startup_probe=client.V1Probe(**deployment.startup_probe) if deployment.startup_probe else None,
            security_context=client.V1SecurityContext(**deployment.security_context) if deployment.security_context else None
        )
        
        # Pod template specification
        pod_template = client.V1PodTemplateSpec(
            metadata=client.V1ObjectMeta(
                labels=deployment.labels,
                annotations=deployment.annotations
            ),
            spec=client.V1PodSpec(
                containers=[container],
                volumes=[client.V1Volume(**vol) for vol in deployment.volumes],
                service_account_name=deployment.service_account,
                node_selector=deployment.node_selector,
                tolerations=[client.V1Toleration(**tol) for tol in deployment.tolerations],
                affinity=client.V1Affinity(**deployment.affinity) if deployment.affinity else None,
                priority_class_name=deployment.priority_class,
                restart_policy=deployment.restart_policy,
                termination_grace_period_seconds=deployment.termination_grace_period
            )
        )
        
        # Deployment specification
        deployment_spec = client.V1DeploymentSpec(
            replicas=deployment.replicas,
            selector=client.V1LabelSelector(match_labels=deployment.selector),
            template=pod_template,
            strategy=client.V1DeploymentStrategy(**deployment.strategy) if deployment.strategy else None
        )
        
        # Deployment body
        return client.V1Deployment(
            api_version="apps/v1",
            kind="Deployment",
            metadata=client.V1ObjectMeta(
                name=deployment.name,
                namespace=deployment.namespace,
                labels=deployment.labels,
                annotations=deployment.annotations
            ),
            spec=deployment_spec
        )
    
    async def _create_or_update_service(self, service: KubernetesService, result: KubernetesDeploymentResult):
        """Create or update Kubernetes service."""
        # Build service body
        service_body = self._build_service_body(service)
        
        try:
            # Try to get existing service
            existing_service = self.core_v1.read_namespaced_service(
                name=service.name,
                namespace=service.namespace
            )
            
            # Update existing service
            self.core_v1.patch_namespaced_service(
                name=service.name,
                namespace=service.namespace,
                body=service_body
            )
            
            result.logs.append(f"Service updated: {service.name}")
            result.resources_updated.append(f"service/{service.name}")
            
        except ApiException as e:
            if e.status == 404:
                # Create new service
                self.core_v1.create_namespaced_service(
                    namespace=service.namespace,
                    body=service_body
                )
                
                result.logs.append(f"Service created: {service.name}")
                result.services_created.append(service.name)
                result.resources_created.append(f"service/{service.name}")
                self.stats['services_created'] += 1
            else:
                raise Exception(f"Error creating/updating service {service.name}: {e}")
    
    def _build_service_body(self, service: KubernetesService) -> client.V1Service:
        """Build Kubernetes service body."""
        service_spec = client.V1ServiceSpec(
            selector=service.selector,
            ports=[client.V1ServicePort(**port) for port in service.ports],
            type=service.service_type.value,
            external_i_ps=service.external_ips if service.external_ips else None,
            load_balancer_ip=service.load_balancer_ip,
            load_balancer_source_ranges=service.load_balancer_source_ranges if service.load_balancer_source_ranges else None,
            external_name=service.external_name,
            session_affinity=service.session_affinity,
            external_traffic_policy=service.external_traffic_policy
        )
        
        return client.V1Service(
            api_version="v1",
            kind="Service",
            metadata=client.V1ObjectMeta(
                name=service.name,
                namespace=service.namespace,
                labels=service.labels,
                annotations=service.annotations
            ),
            spec=service_spec
        )
    
    async def _wait_for_deployment_ready(self, deployment_name: str, namespace: str, result: KubernetesDeploymentResult, timeout: int = 600):
        """Wait for deployment to be ready."""
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < timeout:
            try:
                deployment = self.apps_v1.read_namespaced_deployment(
                    name=deployment_name,
                    namespace=namespace
                )
                
                # Check if deployment is ready
                status = deployment.status
                if (status.ready_replicas and 
                    status.replicas and 
                    status.ready_replicas == status.replicas):
                    result.logs.append(f"Deployment ready: {deployment_name}")
                    result.deployments_ready.append(deployment_name)
                    result.rollout_status[deployment_name] = "ready"
                    return
                
                # Log current status
                ready = status.ready_replicas or 0
                total = status.replicas or 0
                result.logs.append(f"Deployment {deployment_name}: {ready}/{total} replicas ready")
                
                await asyncio.sleep(10)
                
            except ApiException as e:
                if e.status == 404:
                    raise Exception(f"Deployment not found: {deployment_name}")
                else:
                    raise Exception(f"Error checking deployment status: {e}")
        
        raise Exception(f"Deployment {deployment_name} not ready after {timeout} seconds")
    
    async def _monitor_canary_health(self, deployment_name: str, namespace: str, duration: int = 300) -> bool:
        """Monitor canary deployment health."""
        # This is a simplified health check
        # In practice, you would integrate with monitoring systems
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < duration:
            try:
                deployment = self.apps_v1.read_namespaced_deployment(
                    name=deployment_name,
                    namespace=namespace
                )
                
                # Check if all replicas are ready and healthy
                status = deployment.status
                if (status.ready_replicas and 
                    status.replicas and 
                    status.ready_replicas == status.replicas and
                    not status.unavailable_replicas):
                    # Additional health checks would go here
                    # For now, assume healthy if all replicas are ready
                    pass
                else:
                    return False
                
                await asyncio.sleep(30)
                
            except ApiException as e:
                logger.error(f"Error monitoring canary health: {e}")
                return False
        
        return True
    
    # Management methods
    
    async def stop_service(self, service_name: str, namespace: str = 'default'):
        """Stop a service by scaling deployment to 0."""
        try:
            # Scale deployment to 0 replicas
            deployment = self.apps_v1.read_namespaced_deployment(
                name=service_name,
                namespace=namespace
            )
            
            deployment.spec.replicas = 0
            
            self.apps_v1.patch_namespaced_deployment(
                name=service_name,
                namespace=namespace,
                body=deployment
            )
            
            logger.info(f"Service stopped: {service_name}")
            
        except ApiException as e:
            if e.status != 404:
                raise Exception(f"Error stopping service {service_name}: {e}")
    
    async def scale_service(self, service_name: str, namespace: str, replicas: int):
        """Scale a service to specified number of replicas."""
        try:
            # Update deployment replicas
            deployment = self.apps_v1.read_namespaced_deployment(
                name=service_name,
                namespace=namespace
            )
            
            deployment.spec.replicas = replicas
            
            self.apps_v1.patch_namespaced_deployment(
                name=service_name,
                namespace=namespace,
                body=deployment
            )
            
            logger.info(f"Service scaled: {service_name} to {replicas} replicas")
            
        except ApiException as e:
            if e.status == 404:
                raise Exception(f"Service not found: {service_name}")
            else:
                raise Exception(f"Error scaling service {service_name}: {e}")
    
    async def cancel_deployment(self, deployment_id: str):
        """Cancel a deployment."""
        # This would involve stopping rollout and potentially rolling back
        logger.info(f"Cancelling deployment: {deployment_id}")
    
    async def rollback_deployment(self, deployment_id: str, namespace: str):
        """Rollback a deployment."""
        try:
            # Use kubectl rollout undo equivalent
            # This is a simplified version
            deployment_name = deployment_id.split('-')[0]  # Extract deployment name
            
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            # Trigger rollback by updating deployment annotation
            if not deployment.metadata.annotations:
                deployment.metadata.annotations = {}
            
            deployment.metadata.annotations['deployment.kubernetes.io/revision'] = 'rollback'
            
            self.apps_v1.patch_namespaced_deployment(
                name=deployment_name,
                namespace=namespace,
                body=deployment
            )
            
            logger.info(f"Deployment rollback initiated: {deployment_name}")
            
        except ApiException as e:
            raise Exception(f"Error rolling back deployment: {e}")
    
    def get_deployment_logs(self, deployment_name: str, namespace: str, lines: int = 100) -> List[str]:
        """Get deployment logs."""
        try:
            # Get pods for deployment
            pods = self.core_v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=f'app={deployment_name}'
            )
            
            logs = []
            for pod in pods.items:
                try:
                    pod_logs = self.core_v1.read_namespaced_pod_log(
                        name=pod.metadata.name,
                        namespace=namespace,
                        tail_lines=lines
                    )
                    logs.extend(pod_logs.split('\n'))
                except ApiException as e:
                    logs.append(f"Error getting logs for pod {pod.metadata.name}: {e}")
            
            return logs
            
        except ApiException as e:
            return [f"Error getting deployment logs: {e}"]
    
    def get_deployment_status(self, deployment_name: str, namespace: str) -> Dict[str, Any]:
        """Get deployment status."""
        try:
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            status = deployment.status
            return {
                'name': deployment_name,
                'namespace': namespace,
                'replicas': status.replicas or 0,
                'ready_replicas': status.ready_replicas or 0,
                'available_replicas': status.available_replicas or 0,
                'unavailable_replicas': status.unavailable_replicas or 0,
                'updated_replicas': status.updated_replicas or 0,
                'conditions': [
                    {
                        'type': condition.type,
                        'status': condition.status,
                        'reason': condition.reason,
                        'message': condition.message
                    }
                    for condition in (status.conditions or [])
                ]
            }
            
        except ApiException as e:
            return {'error': f"Error getting deployment status: {e}"}
    
    def list_deployments(self, namespace: Optional[str] = None) -> List[Dict[str, Any]]:
        """List deployments."""
        try:
            if namespace:
                deployments = self.apps_v1.list_namespaced_deployment(namespace=namespace)
            else:
                deployments = self.apps_v1.list_deployment_for_all_namespaces()
            
            return [
                {
                    'name': deployment.metadata.name,
                    'namespace': deployment.metadata.namespace,
                    'replicas': deployment.status.replicas or 0,
                    'ready_replicas': deployment.status.ready_replicas or 0,
                    'created': deployment.metadata.creation_timestamp.isoformat(),
                    'labels': deployment.metadata.labels or {}
                }
                for deployment in deployments.items
            ]
            
        except ApiException as e:
            logger.error(f"Error listing deployments: {e}")
            return []
    
    def cleanup_resources(self, namespace: Optional[str] = None):
        """Clean up Kubernetes resources."""
        try:
            target_namespace = namespace or self.default_namespace
            
            # Delete deployments with snash.managed label
            deployments = self.apps_v1.list_namespaced_deployment(
                namespace=target_namespace,
                label_selector='snash.managed=true'
            )
            
            for deployment in deployments.items:
                self.apps_v1.delete_namespaced_deployment(
                    name=deployment.metadata.name,
                    namespace=target_namespace
                )
            
            # Delete services with snash.managed label
            services = self.core_v1.list_namespaced_service(
                namespace=target_namespace,
                label_selector='snash.managed=true'
            )
            
            for service in services.items:
                self.core_v1.delete_namespaced_service(
                    name=service.metadata.name,
                    namespace=target_namespace
                )
            
            logger.info(f"Kubernetes resources cleaned up in namespace: {target_namespace}")
            
        except ApiException as e:
            logger.error(f"Error cleaning up Kubernetes resources: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get Kubernetes manager statistics."""
        return {
            **self.stats,
            'active_deployments': len(self.active_deployments),
            'managed_resources': {k: len(v) for k, v in self.managed_resources.items()}
        }
    
    async def export_deployment_data(self, format_type: str = 'json') -> str:
        """Export Kubernetes deployment data."""
        try:
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'statistics': self.get_statistics(),
                'deployments': self.list_deployments(),
                'managed_resources': dict(self.managed_resources)
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            elif format_type == 'yaml':
                return yaml.dump(export_data, default_flow_style=False)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting Kubernetes deployment data: {e}")
            return json.dumps({'error': str(e)}, indent=2)