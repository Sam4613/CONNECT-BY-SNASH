# Connect by Snash - Deployment Management
# Containerization, Orchestration & Scalable Infrastructure

"""
Deployment Management Module

This module provides comprehensive deployment capabilities including:

- Docker containerization and image management
- Kubernetes orchestration and scaling
- Cloud deployment (AWS, Azure, GCP)
- Infrastructure as Code (Terraform, CloudFormation)
- CI/CD pipeline integration
- Environment management (dev, staging, prod)
- Load balancing and auto-scaling
- Service mesh and networking
- Monitoring and logging integration
- Blue-green and canary deployments
- Rollback and disaster recovery
- Security and compliance automation
"""

import logging
import asyncio
import os
import json
import yaml
import subprocess
import tempfile
import shutil
from typing import Dict, Any, Optional, List, Union, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
from pathlib import Path
import uuid
import base64
import hashlib
import tarfile
import zipfile
from urllib.parse import urlparse
import requests
import docker
from kubernetes import client, config
from kubernetes.client.rest import ApiException

logger = logging.getLogger(__name__)

class DeploymentStatus(Enum):
    """Deployment status enumeration"""
    PENDING = "pending"
    BUILDING = "building"
    DEPLOYING = "deploying"
    RUNNING = "running"
    FAILED = "failed"
    STOPPED = "stopped"
    UPDATING = "updating"
    ROLLING_BACK = "rolling_back"

class DeploymentStrategy(Enum):
    """Deployment strategy enumeration"""
    RECREATE = "recreate"
    ROLLING_UPDATE = "rolling_update"
    BLUE_GREEN = "blue_green"
    CANARY = "canary"
    A_B_TESTING = "a_b_testing"

class CloudProvider(Enum):
    """Cloud provider enumeration"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"
    DIGITAL_OCEAN = "digitalocean"
    LOCAL = "local"
    KUBERNETES = "kubernetes"

class EnvironmentType(Enum):
    """Environment type enumeration"""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"
    PREVIEW = "preview"

class ContainerStatus(Enum):
    """Container status enumeration"""
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    RESTARTING = "restarting"
    REMOVING = "removing"
    EXITED = "exited"
    DEAD = "dead"

class ServiceType(Enum):
    """Kubernetes service type enumeration"""
    CLUSTER_IP = "ClusterIP"
    NODE_PORT = "NodePort"
    LOAD_BALANCER = "LoadBalancer"
    EXTERNAL_NAME = "ExternalName"

@dataclass
class ContainerConfig:
    """Container configuration"""
    name: str
    image: str
    tag: str = "latest"
    ports: List[int] = field(default_factory=list)
    environment: Dict[str, str] = field(default_factory=dict)
    volumes: Dict[str, str] = field(default_factory=dict)
    command: Optional[List[str]] = None
    args: Optional[List[str]] = None
    working_dir: Optional[str] = None
    user: Optional[str] = None
    memory_limit: Optional[str] = None
    cpu_limit: Optional[str] = None
    memory_request: Optional[str] = None
    cpu_request: Optional[str] = None
    health_check: Optional[Dict[str, Any]] = None
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)

@dataclass
class DeploymentConfig:
    """Deployment configuration"""
    name: str
    namespace: str = "default"
    replicas: int = 1
    containers: List[ContainerConfig] = field(default_factory=list)
    strategy: DeploymentStrategy = DeploymentStrategy.ROLLING_UPDATE
    environment: EnvironmentType = EnvironmentType.DEVELOPMENT
    cloud_provider: CloudProvider = CloudProvider.LOCAL
    service_type: ServiceType = ServiceType.CLUSTER_IP
    ingress_enabled: bool = False
    ingress_host: Optional[str] = None
    ssl_enabled: bool = False
    auto_scaling: bool = False
    min_replicas: int = 1
    max_replicas: int = 10
    target_cpu_utilization: int = 70
    labels: Dict[str, str] = field(default_factory=dict)
    annotations: Dict[str, str] = field(default_factory=dict)
    secrets: Dict[str, str] = field(default_factory=dict)
    config_maps: Dict[str, Dict[str, str]] = field(default_factory=dict)
    persistent_volumes: List[Dict[str, Any]] = field(default_factory=list)
    network_policies: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class BuildConfig:
    """Build configuration"""
    source_path: str
    dockerfile_path: str = "Dockerfile"
    build_context: str = "."
    build_args: Dict[str, str] = field(default_factory=dict)
    target_stage: Optional[str] = None
    no_cache: bool = False
    pull: bool = True
    squash: bool = False
    labels: Dict[str, str] = field(default_factory=dict)
    registry_url: Optional[str] = None
    registry_username: Optional[str] = None
    registry_password: Optional[str] = None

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
    logs: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    rollback_available: bool = False
    previous_version: Optional[str] = None

@dataclass
class ScalingMetrics:
    """Scaling metrics"""
    current_replicas: int
    desired_replicas: int
    cpu_utilization: float
    memory_utilization: float
    request_rate: float
    response_time: float
    error_rate: float
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class InfrastructureTemplate:
    """Infrastructure template"""
    template_id: str
    name: str
    description: str
    provider: CloudProvider
    template_type: str  # terraform, cloudformation, arm, etc.
    template_content: str
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, str] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    tags: Dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)

class ContainerManager:
    """Docker container management"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.ContainerManager")
        self.docker_client = None
        self._initialize_docker()
    
    def _initialize_docker(self):
        """Initialize Docker client"""
        try:
            self.docker_client = docker.from_env()
            self.logger.info("Docker client initialized")
        except Exception as e:
            self.logger.error(f"Failed to initialize Docker client: {str(e)}")
            self.docker_client = None
    
    async def build_image(self, build_config: BuildConfig, image_name: str, tag: str = "latest") -> bool:
        """Build Docker image"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            self.logger.info(f"Building image {image_name}:{tag}")
            
            # Prepare build context
            build_path = Path(build_config.source_path)
            dockerfile_path = build_path / build_config.dockerfile_path
            
            if not dockerfile_path.exists():
                raise FileNotFoundError(f"Dockerfile not found: {dockerfile_path}")
            
            # Build image
            image, build_logs = self.docker_client.images.build(
                path=str(build_path),
                dockerfile=build_config.dockerfile_path,
                tag=f"{image_name}:{tag}",
                buildargs=build_config.build_args,
                nocache=build_config.no_cache,
                pull=build_config.pull,
                squash=build_config.squash,
                labels=build_config.labels,
                target=build_config.target_stage
            )
            
            # Log build output
            for log in build_logs:
                if 'stream' in log:
                    self.logger.debug(log['stream'].strip())
            
            self.logger.info(f"Successfully built image {image_name}:{tag}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to build image {image_name}:{tag}: {str(e)}")
            return False
    
    async def push_image(self, image_name: str, tag: str = "latest", registry_config: Optional[Dict[str, str]] = None) -> bool:
        """Push image to registry"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            full_image_name = f"{image_name}:{tag}"
            
            # Login to registry if credentials provided
            if registry_config:
                self.docker_client.login(
                    username=registry_config.get('username'),
                    password=registry_config.get('password'),
                    registry=registry_config.get('registry')
                )
            
            # Push image
            self.logger.info(f"Pushing image {full_image_name}")
            
            push_logs = self.docker_client.images.push(
                repository=image_name,
                tag=tag,
                stream=True,
                decode=True
            )
            
            # Log push output
            for log in push_logs:
                if 'status' in log:
                    self.logger.debug(f"Push status: {log['status']}")
                if 'error' in log:
                    raise RuntimeError(f"Push error: {log['error']}")
            
            self.logger.info(f"Successfully pushed image {full_image_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to push image {image_name}:{tag}: {str(e)}")
            return False
    
    async def run_container(self, container_config: ContainerConfig) -> Optional[str]:
        """Run container"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            self.logger.info(f"Running container {container_config.name}")
            
            # Prepare port bindings
            port_bindings = {}
            exposed_ports = {}
            
            for port in container_config.ports:
                port_bindings[f"{port}/tcp"] = port
                exposed_ports[f"{port}/tcp"] = {}
            
            # Prepare volume bindings
            volumes = {}
            binds = []
            
            for host_path, container_path in container_config.volumes.items():
                volumes[container_path] = {}
                binds.append(f"{host_path}:{container_path}")
            
            # Create and start container
            container = self.docker_client.containers.run(
                image=f"{container_config.image}:{container_config.tag}",
                name=container_config.name,
                command=container_config.command,
                environment=container_config.environment,
                ports=port_bindings,
                volumes=volumes,
                working_dir=container_config.working_dir,
                user=container_config.user,
                mem_limit=container_config.memory_limit,
                cpu_count=container_config.cpu_limit,
                labels=container_config.labels,
                detach=True,
                remove=False
            )
            
            self.logger.info(f"Container {container_config.name} started with ID: {container.id}")
            return container.id
            
        except Exception as e:
            self.logger.error(f"Failed to run container {container_config.name}: {str(e)}")
            return None
    
    async def stop_container(self, container_name: str) -> bool:
        """Stop container"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            container = self.docker_client.containers.get(container_name)
            container.stop()
            self.logger.info(f"Container {container_name} stopped")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to stop container {container_name}: {str(e)}")
            return False
    
    async def remove_container(self, container_name: str, force: bool = False) -> bool:
        """Remove container"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            container = self.docker_client.containers.get(container_name)
            container.remove(force=force)
            self.logger.info(f"Container {container_name} removed")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to remove container {container_name}: {str(e)}")
            return False
    
    async def get_container_logs(self, container_name: str, tail: int = 100) -> List[str]:
        """Get container logs"""
        if not self.docker_client:
            raise RuntimeError("Docker client not available")
        
        try:
            container = self.docker_client.containers.get(container_name)
            logs = container.logs(tail=tail, timestamps=True).decode('utf-8')
            return logs.split('\n')
            
        except Exception as e:
            self.logger.error(f"Failed to get logs for container {container_name}: {str(e)}")
            return []

class CloudDeploymentManager:
    """Cloud deployment management for multiple providers"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.CloudDeploymentManager")
        self.providers = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize cloud providers"""
        # Initialize AWS
        try:
            import boto3
            self.providers[CloudProvider.AWS] = {
                'ec2': boto3.client('ec2'),
                'ecs': boto3.client('ecs'),
                'eks': boto3.client('eks'),
                'lambda': boto3.client('lambda'),
                'cloudformation': boto3.client('cloudformation')
            }
            self.logger.info("AWS provider initialized")
        except Exception as e:
            self.logger.warning(f"Failed to initialize AWS provider: {str(e)}")
        
        # Initialize Azure
        try:
            from azure.identity import DefaultAzureCredential
            from azure.mgmt.containerinstance import ContainerInstanceManagementClient
            from azure.mgmt.resource import ResourceManagementClient
            
            credential = DefaultAzureCredential()
            subscription_id = os.getenv('AZURE_SUBSCRIPTION_ID')
            
            if subscription_id:
                self.providers[CloudProvider.AZURE] = {
                    'container': ContainerInstanceManagementClient(credential, subscription_id),
                    'resource': ResourceManagementClient(credential, subscription_id)
                }
                self.logger.info("Azure provider initialized")
        except Exception as e:
            self.logger.warning(f"Failed to initialize Azure provider: {str(e)}")
        
        # Initialize GCP
        try:
            from google.cloud import container_v1
            from google.cloud import compute_v1
            
            self.providers[CloudProvider.GCP] = {
                'container': container_v1.ClusterManagerClient(),
                'compute': compute_v1.InstancesClient()
            }
            self.logger.info("GCP provider initialized")
        except Exception as e:
            self.logger.warning(f"Failed to initialize GCP provider: {str(e)}")
    
    async def deploy_to_cloud(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any]) -> DeploymentResult:
        """Deploy to cloud provider"""
        deployment_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        try:
            provider = deployment_config.cloud_provider
            
            if provider == CloudProvider.AWS:
                return await self._deploy_to_aws(deployment_config, cloud_config, deployment_id, start_time)
            elif provider == CloudProvider.AZURE:
                return await self._deploy_to_azure(deployment_config, cloud_config, deployment_id, start_time)
            elif provider == CloudProvider.GCP:
                return await self._deploy_to_gcp(deployment_config, cloud_config, deployment_id, start_time)
            else:
                raise ValueError(f"Unsupported cloud provider: {provider}")
                
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="Cloud deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )
    
    async def _deploy_to_aws(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any], 
                           deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to AWS"""
        try:
            aws_clients = self.providers.get(CloudProvider.AWS)
            if not aws_clients:
                raise RuntimeError("AWS provider not initialized")
            
            # Deploy using ECS or EKS based on configuration
            if cloud_config.get('service_type') == 'ecs':
                return await self._deploy_to_ecs(deployment_config, cloud_config, aws_clients, deployment_id, start_time)
            elif cloud_config.get('service_type') == 'eks':
                return await self._deploy_to_eks(deployment_config, cloud_config, aws_clients, deployment_id, start_time)
            elif cloud_config.get('service_type') == 'lambda':
                return await self._deploy_to_lambda(deployment_config, cloud_config, aws_clients, deployment_id, start_time)
            else:
                raise ValueError("AWS service type not specified or unsupported")
                
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="AWS deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )
    
    async def _deploy_to_ecs(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any],
                           aws_clients: Dict[str, Any], deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to AWS ECS"""
        try:
            ecs_client = aws_clients['ecs']
            
            # Create task definition
            container_definitions = []
            for container_config in deployment_config.containers:
                container_def = {
                    'name': container_config.name,
                    'image': f"{container_config.image}:{container_config.tag}",
                    'memory': int(container_config.memory_limit.replace('Mi', '')) if container_config.memory_limit else 512,
                    'cpu': int(float(container_config.cpu_limit) * 1024) if container_config.cpu_limit else 256,
                    'essential': True,
                    'portMappings': [
                        {
                            'containerPort': port,
                            'hostPort': port,
                            'protocol': 'tcp'
                        }
                        for port in container_config.ports
                    ],
                    'environment': [
                        {'name': key, 'value': value}
                        for key, value in container_config.environment.items()
                    ]
                }
                container_definitions.append(container_def)
            
            # Register task definition
            task_def_response = ecs_client.register_task_definition(
                family=deployment_config.name,
                containerDefinitions=container_definitions,
                requiresCompatibilities=['FARGATE'],
                networkMode='awsvpc',
                cpu='256',
                memory='512'
            )
            
            task_definition_arn = task_def_response['taskDefinition']['taskDefinitionArn']
            
            # Create or update service
            cluster_name = cloud_config.get('cluster_name', 'default')
            subnet_ids = cloud_config.get('subnet_ids', [])
            security_group_ids = cloud_config.get('security_group_ids', [])
            
            service_response = ecs_client.create_service(
                cluster=cluster_name,
                serviceName=deployment_config.name,
                taskDefinition=task_definition_arn,
                desiredCount=deployment_config.replicas,
                launchType='FARGATE',
                networkConfiguration={
                    'awsvpcConfiguration': {
                        'subnets': subnet_ids,
                        'securityGroups': security_group_ids,
                        'assignPublicIp': 'ENABLED'
                    }
                }
            )
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.RUNNING,
                message="ECS deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                metadata={
                    'service_arn': service_response['service']['serviceArn'],
                    'task_definition_arn': task_definition_arn,
                    'cluster': cluster_name
                }
            )
            
        except Exception as e:
            raise RuntimeError(f"ECS deployment failed: {str(e)}")
    
    async def _deploy_to_eks(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any],
                           aws_clients: Dict[str, Any], deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to AWS EKS"""
        try:
            # For EKS, we use the Kubernetes manager with EKS cluster configuration
            k8s_manager = KubernetesManager()
            
            # Configure kubectl for EKS cluster
            cluster_name = cloud_config.get('cluster_name')
            region = cloud_config.get('region', 'us-west-2')
            
            if cluster_name:
                # Update kubeconfig for EKS
                subprocess.run([
                    'aws', 'eks', 'update-kubeconfig',
                    '--region', region,
                    '--name', cluster_name
                ], check=True)
            
            # Deploy using Kubernetes manager
            return await k8s_manager.deploy_application(deployment_config)
            
        except Exception as e:
            raise RuntimeError(f"EKS deployment failed: {str(e)}")
    
    async def _deploy_to_lambda(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any],
                              aws_clients: Dict[str, Any], deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to AWS Lambda"""
        try:
            lambda_client = aws_clients['lambda']
            
            # Package code for Lambda
            code_path = cloud_config.get('code_path')
            if not code_path:
                raise ValueError("Code path required for Lambda deployment")
            
            # Create deployment package
            with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as temp_file:
                with zipfile.ZipFile(temp_file.name, 'w') as zip_file:
                    for root, dirs, files in os.walk(code_path):
                        for file in files:
                            file_path = os.path.join(root, file)
                            arc_name = os.path.relpath(file_path, code_path)
                            zip_file.write(file_path, arc_name)
                
                # Read zip file
                with open(temp_file.name, 'rb') as zip_file:
                    zip_content = zip_file.read()
            
            # Create or update Lambda function
            function_name = deployment_config.name
            runtime = cloud_config.get('runtime', 'python3.9')
            handler = cloud_config.get('handler', 'lambda_function.lambda_handler')
            role_arn = cloud_config.get('role_arn')
            
            if not role_arn:
                raise ValueError("IAM role ARN required for Lambda deployment")
            
            try:
                # Try to update existing function
                lambda_client.update_function_code(
                    FunctionName=function_name,
                    ZipFile=zip_content
                )
                
                lambda_client.update_function_configuration(
                    FunctionName=function_name,
                    Runtime=runtime,
                    Handler=handler,
                    Role=role_arn,
                    Environment={
                        'Variables': deployment_config.containers[0].environment if deployment_config.containers else {}
                    }
                )
                
            except lambda_client.exceptions.ResourceNotFoundException:
                # Create new function
                lambda_client.create_function(
                    FunctionName=function_name,
                    Runtime=runtime,
                    Role=role_arn,
                    Handler=handler,
                    Code={'ZipFile': zip_content},
                    Environment={
                        'Variables': deployment_config.containers[0].environment if deployment_config.containers else {}
                    }
                )
            
            # Clean up temp file
            os.unlink(temp_file.name)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.RUNNING,
                message="Lambda deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                metadata={
                    'function_name': function_name,
                    'runtime': runtime,
                    'handler': handler
                }
            )
            
        except Exception as e:
            raise RuntimeError(f"Lambda deployment failed: {str(e)}")
    
    async def _deploy_to_azure(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any],
                             deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to Azure"""
        try:
            azure_clients = self.providers.get(CloudProvider.AZURE)
            if not azure_clients:
                raise RuntimeError("Azure provider not initialized")
            
            # Deploy using Azure Container Instances
            container_client = azure_clients['container']
            resource_client = azure_clients['resource']
            
            resource_group = cloud_config.get('resource_group')
            location = cloud_config.get('location', 'East US')
            
            if not resource_group:
                raise ValueError("Resource group required for Azure deployment")
            
            # Prepare container configuration
            containers = []
            for container_config in deployment_config.containers:
                container = {
                    'name': container_config.name,
                    'image': f"{container_config.image}:{container_config.tag}",
                    'resources': {
                        'requests': {
                            'memory_in_gb': float(container_config.memory_limit.replace('Gi', '')) if container_config.memory_limit else 1.0,
                            'cpu': float(container_config.cpu_limit) if container_config.cpu_limit else 1.0
                        }
                    },
                    'ports': [
                        {'port': port, 'protocol': 'TCP'}
                        for port in container_config.ports
                    ],
                    'environment_variables': [
                        {'name': key, 'value': value}
                        for key, value in container_config.environment.items()
                    ]
                }
                containers.append(container)
            
            # Create container group
            container_group = {
                'location': location,
                'containers': containers,
                'os_type': 'Linux',
                'restart_policy': 'Always'
            }
            
            # Add IP configuration if ports are exposed
            if any(container_config.ports for container_config in deployment_config.containers):
                all_ports = []
                for container_config in deployment_config.containers:
                    all_ports.extend([{'port': port, 'protocol': 'TCP'} for port in container_config.ports])
                
                container_group['ip_address'] = {
                    'type': 'Public',
                    'ports': all_ports
                }
            
            # Deploy container group
            operation = container_client.container_groups.begin_create_or_update(
                resource_group_name=resource_group,
                container_group_name=deployment_config.name,
                container_group=container_group
            )
            
            # Wait for deployment to complete
            result = operation.result()
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            endpoints = []
            if result.ip_address and result.ip_address.ip:
                for port_info in result.ip_address.ports:
                    endpoints.append(f"http://{result.ip_address.ip}:{port_info.port}")
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.RUNNING,
                message="Azure deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                endpoints=endpoints,
                metadata={
                    'resource_group': resource_group,
                    'container_group_name': deployment_config.name,
                    'location': location
                }
            )
            
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="Azure deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )
    
    async def _deploy_to_gcp(self, deployment_config: DeploymentConfig, cloud_config: Dict[str, Any],
                           deployment_id: str, start_time: datetime) -> DeploymentResult:
        """Deploy to Google Cloud Platform"""
        try:
            gcp_clients = self.providers.get(CloudProvider.GCP)
            if not gcp_clients:
                raise RuntimeError("GCP provider not initialized")
            
            # For GCP, we typically use GKE (Google Kubernetes Engine)
            # This would involve similar steps to EKS deployment
            
            project_id = cloud_config.get('project_id')
            cluster_name = cloud_config.get('cluster_name')
            zone = cloud_config.get('zone', 'us-central1-a')
            
            if not project_id or not cluster_name:
                raise ValueError("Project ID and cluster name required for GCP deployment")
            
            # Configure kubectl for GKE cluster
            subprocess.run([
                'gcloud', 'container', 'clusters', 'get-credentials',
                cluster_name,
                '--zone', zone,
                '--project', project_id
            ], check=True)
            
            # Deploy using Kubernetes manager
            k8s_manager = KubernetesManager()
            return await k8s_manager.deploy_application(deployment_config)
            
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="GCP deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )

class InfrastructureManager:
    """Infrastructure as Code management"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.InfrastructureManager")
        self.templates = {}
        self.deployments = {}
    
    def add_template(self, template: InfrastructureTemplate):
        """Add infrastructure template"""
        self.templates[template.template_id] = template
        self.logger.info(f"Added infrastructure template: {template.name}")
    
    def get_template(self, template_id: str) -> Optional[InfrastructureTemplate]:
        """Get infrastructure template"""
        return self.templates.get(template_id)
    
    def list_templates(self) -> List[InfrastructureTemplate]:
        """List all templates"""
        return list(self.templates.values())
    
    async def deploy_infrastructure(self, template_id: str, variables: Dict[str, Any] = None) -> Dict[str, Any]:
        """Deploy infrastructure using template"""
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Template not found: {template_id}")
        
        try:
            self.logger.info(f"Deploying infrastructure: {template.name}")
            
            # Merge variables
            all_variables = template.variables.copy()
            if variables:
                all_variables.update(variables)
            
            # Deploy based on template type
            if template.template_type.lower() == 'terraform':
                return await self._deploy_terraform(template, all_variables)
            elif template.template_type.lower() == 'cloudformation':
                return await self._deploy_cloudformation(template, all_variables)
            elif template.template_type.lower() == 'arm':
                return await self._deploy_arm_template(template, all_variables)
            else:
                raise ValueError(f"Unsupported template type: {template.template_type}")
                
        except Exception as e:
            self.logger.error(f"Infrastructure deployment failed: {str(e)}")
            raise
    
    async def _deploy_terraform(self, template: InfrastructureTemplate, variables: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy using Terraform"""
        try:
            # Create temporary directory for Terraform files
            with tempfile.TemporaryDirectory() as temp_dir:
                # Write main.tf file
                tf_file = os.path.join(temp_dir, 'main.tf')
                with open(tf_file, 'w') as f:
                    f.write(template.template_content)
                
                # Write variables file
                if variables:
                    vars_file = os.path.join(temp_dir, 'terraform.tfvars')
                    with open(vars_file, 'w') as f:
                        for key, value in variables.items():
                            if isinstance(value, str):
                                f.write(f'{key} = "{value}"\n')
                            else:
                                f.write(f'{key} = {json.dumps(value)}\n')
                
                # Initialize Terraform
                subprocess.run(['terraform', 'init'], cwd=temp_dir, check=True)
                
                # Plan deployment
                plan_result = subprocess.run(
                    ['terraform', 'plan', '-out=tfplan'],
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    check=True
                )
                
                # Apply deployment
                apply_result = subprocess.run(
                    ['terraform', 'apply', '-auto-approve', 'tfplan'],
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    check=True
                )
                
                # Get outputs
                output_result = subprocess.run(
                    ['terraform', 'output', '-json'],
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    check=True
                )
                
                outputs = json.loads(output_result.stdout) if output_result.stdout else {}
                
                deployment_info = {
                    'template_id': template.template_id,
                    'status': 'deployed',
                    'outputs': outputs,
                    'plan_output': plan_result.stdout,
                    'apply_output': apply_result.stdout,
                    'deployed_at': datetime.utcnow().isoformat()
                }
                
                self.deployments[template.template_id] = deployment_info
                return deployment_info
                
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Terraform deployment failed: {e.stderr}")
        except Exception as e:
            raise RuntimeError(f"Terraform deployment error: {str(e)}")
    
    async def _deploy_cloudformation(self, template: InfrastructureTemplate, variables: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy using AWS CloudFormation"""
        try:
            import boto3
            
            cf_client = boto3.client('cloudformation')
            stack_name = f"{template.name}-{int(datetime.utcnow().timestamp())}"
            
            # Prepare parameters
            parameters = []
            for key, value in variables.items():
                parameters.append({
                    'ParameterKey': key,
                    'ParameterValue': str(value)
                })
            
            # Create stack
            response = cf_client.create_stack(
                StackName=stack_name,
                TemplateBody=template.template_content,
                Parameters=parameters,
                Capabilities=['CAPABILITY_IAM', 'CAPABILITY_NAMED_IAM']
            )
            
            # Wait for stack creation to complete
            waiter = cf_client.get_waiter('stack_create_complete')
            waiter.wait(StackName=stack_name)
            
            # Get stack outputs
            stack_info = cf_client.describe_stacks(StackName=stack_name)
            outputs = {}
            
            if stack_info['Stacks'][0].get('Outputs'):
                for output in stack_info['Stacks'][0]['Outputs']:
                    outputs[output['OutputKey']] = output['OutputValue']
            
            deployment_info = {
                'template_id': template.template_id,
                'stack_name': stack_name,
                'stack_id': response['StackId'],
                'status': 'deployed',
                'outputs': outputs,
                'deployed_at': datetime.utcnow().isoformat()
            }
            
            self.deployments[template.template_id] = deployment_info
            return deployment_info
            
        except Exception as e:
            raise RuntimeError(f"CloudFormation deployment failed: {str(e)}")
    
    async def _deploy_arm_template(self, template: InfrastructureTemplate, variables: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy using Azure ARM template"""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.mgmt.resource import ResourceManagementClient
            
            credential = DefaultAzureCredential()
            subscription_id = os.getenv('AZURE_SUBSCRIPTION_ID')
            
            if not subscription_id:
                raise ValueError("Azure subscription ID not configured")
            
            resource_client = ResourceManagementClient(credential, subscription_id)
            
            resource_group = variables.get('resource_group')
            deployment_name = f"{template.name}-{int(datetime.utcnow().timestamp())}"
            
            if not resource_group:
                raise ValueError("Resource group required for ARM template deployment")
            
            # Prepare deployment properties
            deployment_properties = {
                'template': json.loads(template.template_content),
                'parameters': {key: {'value': value} for key, value in variables.items()},
                'mode': 'Incremental'
            }
            
            # Start deployment
            operation = resource_client.deployments.begin_create_or_update(
                resource_group_name=resource_group,
                deployment_name=deployment_name,
                parameters={'properties': deployment_properties}
            )
            
            # Wait for deployment to complete
            result = operation.result()
            
            # Get outputs
            outputs = result.properties.outputs if result.properties.outputs else {}
            
            deployment_info = {
                'template_id': template.template_id,
                'deployment_name': deployment_name,
                'resource_group': resource_group,
                'status': 'deployed',
                'outputs': outputs,
                'deployed_at': datetime.utcnow().isoformat()
            }
            
            self.deployments[template.template_id] = deployment_info
            return deployment_info
            
        except Exception as e:
            raise RuntimeError(f"ARM template deployment failed: {str(e)}")
    
    async def destroy_infrastructure(self, template_id: str) -> bool:
        """Destroy deployed infrastructure"""
        deployment_info = self.deployments.get(template_id)
        if not deployment_info:
            self.logger.warning(f"No deployment found for template: {template_id}")
            return False
        
        template = self.get_template(template_id)
        if not template:
            self.logger.error(f"Template not found: {template_id}")
            return False
        
        try:
            if template.template_type.lower() == 'terraform':
                return await self._destroy_terraform(template)
            elif template.template_type.lower() == 'cloudformation':
                return await self._destroy_cloudformation(deployment_info)
            elif template.template_type.lower() == 'arm':
                return await self._destroy_arm_deployment(deployment_info)
            else:
                self.logger.error(f"Unsupported template type for destruction: {template.template_type}")
                return False
                
        except Exception as e:
            self.logger.error(f"Infrastructure destruction failed: {str(e)}")
            return False
    
    async def _destroy_terraform(self, template: InfrastructureTemplate) -> bool:
        """Destroy Terraform infrastructure"""
        try:
            # This would require maintaining Terraform state
            # For now, we'll log a warning
            self.logger.warning("Terraform destruction requires state management - not implemented")
            return False
            
        except Exception as e:
            self.logger.error(f"Terraform destruction failed: {str(e)}")
            return False
    
    async def _destroy_cloudformation(self, deployment_info: Dict[str, Any]) -> bool:
        """Destroy CloudFormation stack"""
        try:
            import boto3
            
            cf_client = boto3.client('cloudformation')
            stack_name = deployment_info['stack_name']
            
            # Delete stack
            cf_client.delete_stack(StackName=stack_name)
            
            # Wait for deletion to complete
            waiter = cf_client.get_waiter('stack_delete_complete')
            waiter.wait(StackName=stack_name)
            
            # Remove from deployments
            del self.deployments[deployment_info['template_id']]
            
            self.logger.info(f"CloudFormation stack deleted: {stack_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"CloudFormation destruction failed: {str(e)}")
            return False
    
    async def _destroy_arm_deployment(self, deployment_info: Dict[str, Any]) -> bool:
        """Destroy ARM deployment"""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.mgmt.resource import ResourceManagementClient
            
            credential = DefaultAzureCredential()
            subscription_id = os.getenv('AZURE_SUBSCRIPTION_ID')
            
            resource_client = ResourceManagementClient(credential, subscription_id)
            
            # Delete resource group (this will delete all resources)
            resource_group = deployment_info['resource_group']
            
            operation = resource_client.resource_groups.begin_delete(
                resource_group_name=resource_group
            )
            
            # Wait for deletion to complete
            operation.result()
            
            # Remove from deployments
            del self.deployments[deployment_info['template_id']]
            
            self.logger.info(f"ARM deployment destroyed: {deployment_info['deployment_name']}")
            return True
            
        except Exception as e:
            self.logger.error(f"ARM deployment destruction failed: {str(e)}")
            return False
    
    def get_deployment_status(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get deployment status"""
        return self.deployments.get(template_id)
    
    def list_deployments(self) -> List[Dict[str, Any]]:
        """List all deployments"""
        return list(self.deployments.values())

class CIPipelineManager:
    """CI/CD Pipeline management"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.CIPipelineManager")
        self.pipelines = {}
        self.builds = {}
    
    def create_pipeline(self, pipeline_config: Dict[str, Any]) -> str:
        """Create CI/CD pipeline"""
        pipeline_id = str(uuid.uuid4())
        
        pipeline = {
            'id': pipeline_id,
            'name': pipeline_config['name'],
            'repository': pipeline_config.get('repository'),
            'branch': pipeline_config.get('branch', 'main'),
            'build_steps': pipeline_config.get('build_steps', []),
            'test_steps': pipeline_config.get('test_steps', []),
            'deploy_steps': pipeline_config.get('deploy_steps', []),
            'environment_variables': pipeline_config.get('environment_variables', {}),
            'triggers': pipeline_config.get('triggers', ['push', 'pull_request']),
            'created_at': datetime.utcnow().isoformat(),
            'status': 'active'
        }
        
        self.pipelines[pipeline_id] = pipeline
        self.logger.info(f"Created pipeline: {pipeline['name']}")
        
        return pipeline_id
    
    async def trigger_build(self, pipeline_id: str, trigger_data: Dict[str, Any] = None) -> str:
        """Trigger pipeline build"""
        pipeline = self.pipelines.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")
        
        build_id = str(uuid.uuid4())
        build_info = {
            'id': build_id,
            'pipeline_id': pipeline_id,
            'pipeline_name': pipeline['name'],
            'status': 'running',
            'start_time': datetime.utcnow().isoformat(),
            'trigger_data': trigger_data or {},
            'steps': [],
            'logs': []
        }
        
        self.builds[build_id] = build_info
        
        try:
            self.logger.info(f"Starting build {build_id} for pipeline {pipeline['name']}")
            
            # Execute build steps
            await self._execute_build_steps(build_id, pipeline['build_steps'])
            
            # Execute test steps
            await self._execute_test_steps(build_id, pipeline['test_steps'])
            
            # Execute deploy steps
            await self._execute_deploy_steps(build_id, pipeline['deploy_steps'])
            
            # Mark build as successful
            build_info['status'] = 'success'
            build_info['end_time'] = datetime.utcnow().isoformat()
            
            self.logger.info(f"Build {build_id} completed successfully")
            
        except Exception as e:
            build_info['status'] = 'failed'
            build_info['end_time'] = datetime.utcnow().isoformat()
            build_info['error'] = str(e)
            
            self.logger.error(f"Build {build_id} failed: {str(e)}")
        
        return build_id
    
    async def _execute_build_steps(self, build_id: str, build_steps: List[Dict[str, Any]]):
        """Execute build steps"""
        build_info = self.builds[build_id]
        
        for i, step in enumerate(build_steps):
            step_info = {
                'name': step.get('name', f'Build Step {i+1}'),
                'command': step.get('command'),
                'status': 'running',
                'start_time': datetime.utcnow().isoformat()
            }
            
            build_info['steps'].append(step_info)
            
            try:
                if step.get('command'):
                    # Execute command
                    result = subprocess.run(
                        step['command'],
                        shell=True,
                        capture_output=True,
                        text=True,
                        cwd=step.get('working_directory')
                    )
                    
                    step_info['exit_code'] = result.returncode
                    step_info['stdout'] = result.stdout
                    step_info['stderr'] = result.stderr
                    
                    if result.returncode != 0:
                        step_info['status'] = 'failed'
                        raise RuntimeError(f"Build step failed: {result.stderr}")
                    else:
                        step_info['status'] = 'success'
                
                step_info['end_time'] = datetime.utcnow().isoformat()
                
            except Exception as e:
                step_info['status'] = 'failed'
                step_info['error'] = str(e)
                step_info['end_time'] = datetime.utcnow().isoformat()
                raise
    
    async def _execute_test_steps(self, build_id: str, test_steps: List[Dict[str, Any]]):
        """Execute test steps"""
        build_info = self.builds[build_id]
        
        for i, step in enumerate(test_steps):
            step_info = {
                'name': step.get('name', f'Test Step {i+1}'),
                'command': step.get('command'),
                'status': 'running',
                'start_time': datetime.utcnow().isoformat()
            }
            
            build_info['steps'].append(step_info)
            
            try:
                if step.get('command'):
                    # Execute test command
                    result = subprocess.run(
                        step['command'],
                        shell=True,
                        capture_output=True,
                        text=True,
                        cwd=step.get('working_directory')
                    )
                    
                    step_info['exit_code'] = result.returncode
                    step_info['stdout'] = result.stdout
                    step_info['stderr'] = result.stderr
                    
                    if result.returncode != 0:
                        step_info['status'] = 'failed'
                        raise RuntimeError(f"Test step failed: {result.stderr}")
                    else:
                        step_info['status'] = 'success'
                
                step_info['end_time'] = datetime.utcnow().isoformat()
                
            except Exception as e:
                step_info['status'] = 'failed'
                step_info['error'] = str(e)
                step_info['end_time'] = datetime.utcnow().isoformat()
                raise
    
    async def _execute_deploy_steps(self, build_id: str, deploy_steps: List[Dict[str, Any]]):
        """Execute deployment steps"""
        build_info = self.builds[build_id]
        
        for i, step in enumerate(deploy_steps):
            step_info = {
                'name': step.get('name', f'Deploy Step {i+1}'),
                'command': step.get('command'),
                'status': 'running',
                'start_time': datetime.utcnow().isoformat()
            }
            
            build_info['steps'].append(step_info)
            
            try:
                if step.get('command'):
                    # Execute deploy command
                    result = subprocess.run(
                        step['command'],
                        shell=True,
                        capture_output=True,
                        text=True,
                        cwd=step.get('working_directory')
                    )
                    
                    step_info['exit_code'] = result.returncode
                    step_info['stdout'] = result.stdout
                    step_info['stderr'] = result.stderr
                    
                    if result.returncode != 0:
                        step_info['status'] = 'failed'
                        raise RuntimeError(f"Deploy step failed: {result.stderr}")
                    else:
                        step_info['status'] = 'success'
                
                step_info['end_time'] = datetime.utcnow().isoformat()
                
            except Exception as e:
                step_info['status'] = 'failed'
                step_info['error'] = str(e)
                step_info['end_time'] = datetime.utcnow().isoformat()
                raise
    
    def get_build_status(self, build_id: str) -> Optional[Dict[str, Any]]:
        """Get build status"""
        return self.builds.get(build_id)
    
    def get_pipeline(self, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """Get pipeline configuration"""
        return self.pipelines.get(pipeline_id)
    
    def list_pipelines(self) -> List[Dict[str, Any]]:
        """List all pipelines"""
        return list(self.pipelines.values())
    
    def list_builds(self, pipeline_id: str = None) -> List[Dict[str, Any]]:
        """List builds"""
        if pipeline_id:
            return [build for build in self.builds.values() if build['pipeline_id'] == pipeline_id]
        return list(self.builds.values())
    
    def delete_pipeline(self, pipeline_id: str) -> bool:
        """Delete pipeline"""
        if pipeline_id in self.pipelines:
            del self.pipelines[pipeline_id]
            self.logger.info(f"Deleted pipeline: {pipeline_id}")
            return True
        return False
    
    async def get_container_status(self, container_name: str) -> Optional[ContainerStatus]:
        """Get container status"""
        if not self.docker_client:
            return None
        
        try:
            container = self.docker_client.containers.get(container_name)
            status = container.status.lower()
            
            status_mapping = {
                'created': ContainerStatus.CREATED,
                'running': ContainerStatus.RUNNING,
                'paused': ContainerStatus.PAUSED,
                'restarting': ContainerStatus.RESTARTING,
                'removing': ContainerStatus.REMOVING,
                'exited': ContainerStatus.EXITED,
                'dead': ContainerStatus.DEAD
            }
            
            return status_mapping.get(status, ContainerStatus.EXITED)
            
        except Exception as e:
            self.logger.error(f"Failed to get status for container {container_name}: {str(e)}")
            return None
    
    def list_containers(self, all_containers: bool = False) -> List[Dict[str, Any]]:
        """List containers"""
        if not self.docker_client:
            return []
        
        try:
            containers = self.docker_client.containers.list(all=all_containers)
            
            container_list = []
            for container in containers:
                container_info = {
                    'id': container.id,
                    'name': container.name,
                    'image': container.image.tags[0] if container.image.tags else 'unknown',
                    'status': container.status,
                    'created': container.attrs['Created'],
                    'ports': container.ports,
                    'labels': container.labels
                }
                container_list.append(container_info)
            
            return container_list
            
        except Exception as e:
            self.logger.error(f"Failed to list containers: {str(e)}")
            return []

class KubernetesManager:
    """Kubernetes orchestration management"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.KubernetesManager")
        self.k8s_client = None
        self.apps_v1 = None
        self.core_v1 = None
        self.networking_v1 = None
        self.autoscaling_v1 = None
        self._initialize_kubernetes()
    
    def _initialize_kubernetes(self):
        """Initialize Kubernetes client"""
        try:
            # Try to load in-cluster config first, then local config
            try:
                config.load_incluster_config()
                self.logger.info("Loaded in-cluster Kubernetes config")
            except config.ConfigException:
                config.load_kube_config()
                self.logger.info("Loaded local Kubernetes config")
            
            # Initialize API clients
            self.apps_v1 = client.AppsV1Api()
            self.core_v1 = client.CoreV1Api()
            self.networking_v1 = client.NetworkingV1Api()
            self.autoscaling_v1 = client.AutoscalingV1Api()
            
            self.logger.info("Kubernetes client initialized")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Kubernetes client: {str(e)}")
    
    async def create_namespace(self, namespace: str) -> bool:
        """Create Kubernetes namespace"""
        if not self.core_v1:
            return False
        
        try:
            # Check if namespace exists
            try:
                self.core_v1.read_namespace(name=namespace)
                self.logger.info(f"Namespace {namespace} already exists")
                return True
            except ApiException as e:
                if e.status != 404:
                    raise e
            
            # Create namespace
            namespace_manifest = client.V1Namespace(
                metadata=client.V1ObjectMeta(name=namespace)
            )
            
            self.core_v1.create_namespace(body=namespace_manifest)
            self.logger.info(f"Created namespace: {namespace}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create namespace {namespace}: {str(e)}")
            return False
    
    async def deploy_application(self, deployment_config: DeploymentConfig) -> DeploymentResult:
        """Deploy application to Kubernetes"""
        deployment_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        try:
            self.logger.info(f"Deploying application {deployment_config.name}")
            
            # Create namespace if it doesn't exist
            await self.create_namespace(deployment_config.namespace)
            
            # Create secrets
            await self._create_secrets(deployment_config)
            
            # Create config maps
            await self._create_config_maps(deployment_config)
            
            # Create persistent volumes
            await self._create_persistent_volumes(deployment_config)
            
            # Create deployment
            deployment_created = await self._create_deployment(deployment_config)
            if not deployment_created:
                raise RuntimeError("Failed to create deployment")
            
            # Create service
            service_created = await self._create_service(deployment_config)
            if not service_created:
                raise RuntimeError("Failed to create service")
            
            # Create ingress if enabled
            if deployment_config.ingress_enabled:
                await self._create_ingress(deployment_config)
            
            # Create HPA if auto-scaling enabled
            if deployment_config.auto_scaling:
                await self._create_hpa(deployment_config)
            
            # Wait for deployment to be ready
            await self._wait_for_deployment_ready(deployment_config.name, deployment_config.namespace)
            
            # Get service endpoints
            endpoints = await self._get_service_endpoints(deployment_config.name, deployment_config.namespace)
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.RUNNING,
                message="Deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                endpoints=endpoints
            )
            
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            self.logger.error(f"Deployment failed: {str(e)}")
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="Deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )
    
    async def _create_secrets(self, deployment_config: DeploymentConfig) -> bool:
        """Create Kubernetes secrets"""
        if not deployment_config.secrets or not self.core_v1:
            return True
        
        try:
            secret_data = {}
            for key, value in deployment_config.secrets.items():
                secret_data[key] = base64.b64encode(value.encode()).decode()
            
            secret_manifest = client.V1Secret(
                metadata=client.V1ObjectMeta(
                    name=f"{deployment_config.name}-secrets",
                    namespace=deployment_config.namespace
                ),
                data=secret_data
            )
            
            # Try to update existing secret, create if not exists
            try:
                self.core_v1.patch_namespaced_secret(
                    name=f"{deployment_config.name}-secrets",
                    namespace=deployment_config.namespace,
                    body=secret_manifest
                )
            except ApiException as e:
                if e.status == 404:
                    self.core_v1.create_namespaced_secret(
                        namespace=deployment_config.namespace,
                        body=secret_manifest
                    )
                else:
                    raise e
            
            self.logger.info(f"Created/updated secrets for {deployment_config.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create secrets: {str(e)}")
            return False
    
    async def _create_config_maps(self, deployment_config: DeploymentConfig) -> bool:
        """Create Kubernetes config maps"""
        if not deployment_config.config_maps or not self.core_v1:
            return True
        
        try:
            for config_name, config_data in deployment_config.config_maps.items():
                config_map_manifest = client.V1ConfigMap(
                    metadata=client.V1ObjectMeta(
                        name=f"{deployment_config.name}-{config_name}",
                        namespace=deployment_config.namespace
                    ),
                    data=config_data
                )
                
                # Try to update existing config map, create if not exists
                try:
                    self.core_v1.patch_namespaced_config_map(
                        name=f"{deployment_config.name}-{config_name}",
                        namespace=deployment_config.namespace,
                        body=config_map_manifest
                    )
                except ApiException as e:
                    if e.status == 404:
                        self.core_v1.create_namespaced_config_map(
                            namespace=deployment_config.namespace,
                            body=config_map_manifest
                        )
                    else:
                        raise e
            
            self.logger.info(f"Created/updated config maps for {deployment_config.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create config maps: {str(e)}")
            return False
    
    async def _create_persistent_volumes(self, deployment_config: DeploymentConfig) -> bool:
        """Create persistent volumes"""
        if not deployment_config.persistent_volumes or not self.core_v1:
            return True
        
        try:
            for pv_config in deployment_config.persistent_volumes:
                # Create PVC
                pvc_manifest = client.V1PersistentVolumeClaim(
                    metadata=client.V1ObjectMeta(
                        name=pv_config['name'],
                        namespace=deployment_config.namespace
                    ),
                    spec=client.V1PersistentVolumeClaimSpec(
                        access_modes=pv_config.get('access_modes', ['ReadWriteOnce']),
                        resources=client.V1ResourceRequirements(
                            requests={'storage': pv_config.get('size', '1Gi')}
                        ),
                        storage_class_name=pv_config.get('storage_class')
                    )
                )
                
                # Try to create PVC if not exists
                try:
                    self.core_v1.create_namespaced_persistent_volume_claim(
                        namespace=deployment_config.namespace,
                        body=pvc_manifest
                    )
                except ApiException as e:
                    if e.status != 409:  # Ignore if already exists
                        raise e
            
            self.logger.info(f"Created persistent volumes for {deployment_config.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create persistent volumes: {str(e)}")
            return False
    
    async def _create_deployment(self, deployment_config: DeploymentConfig) -> bool:
        """Create Kubernetes deployment"""
        if not self.apps_v1:
            return False
        
        try:
            # Prepare containers
            containers = []
            for container_config in deployment_config.containers:
                # Prepare environment variables
                env_vars = []
                for key, value in container_config.environment.items():
                    env_vars.append(client.V1EnvVar(name=key, value=value))
                
                # Prepare ports
                ports = []
                for port in container_config.ports:
                    ports.append(client.V1ContainerPort(container_port=port))
                
                # Prepare volume mounts
                volume_mounts = []
                for host_path, container_path in container_config.volumes.items():
                    volume_mounts.append(
                        client.V1VolumeMount(
                            name=f"volume-{len(volume_mounts)}",
                            mount_path=container_path
                        )
                    )
                
                # Prepare resource requirements
                resources = None
                if any([container_config.memory_limit, container_config.cpu_limit,
                       container_config.memory_request, container_config.cpu_request]):
                    limits = {}
                    requests = {}
                    
                    if container_config.memory_limit:
                        limits['memory'] = container_config.memory_limit
                    if container_config.cpu_limit:
                        limits['cpu'] = container_config.cpu_limit
                    if container_config.memory_request:
                        requests['memory'] = container_config.memory_request
                    if container_config.cpu_request:
                        requests['cpu'] = container_config.cpu_request
                    
                    resources = client.V1ResourceRequirements(
                        limits=limits if limits else None,
                        requests=requests if requests else None
                    )
                
                # Prepare health checks
                liveness_probe = None
                readiness_probe = None
                
                if container_config.health_check:
                    health_config = container_config.health_check
                    
                    if health_config.get('http_get'):
                        http_get = client.V1HTTPGetAction(
                            path=health_config['http_get'].get('path', '/health'),
                            port=health_config['http_get'].get('port', 8080)
                        )
                        
                        liveness_probe = client.V1Probe(
                            http_get=http_get,
                            initial_delay_seconds=health_config.get('initial_delay', 30),
                            period_seconds=health_config.get('period', 10),
                            timeout_seconds=health_config.get('timeout', 5),
                            failure_threshold=health_config.get('failure_threshold', 3)
                        )
                        
                        readiness_probe = client.V1Probe(
                            http_get=http_get,
                            initial_delay_seconds=health_config.get('readiness_delay', 5),
                            period_seconds=health_config.get('period', 10),
                            timeout_seconds=health_config.get('timeout', 5)
                        )
                
                container = client.V1Container(
                    name=container_config.name,
                    image=f"{container_config.image}:{container_config.tag}",
                    ports=ports,
                    env=env_vars,
                    volume_mounts=volume_mounts,
                    command=container_config.command,
                    args=container_config.args,
                    working_dir=container_config.working_dir,
                    resources=resources,
                    liveness_probe=liveness_probe,
                    readiness_probe=readiness_probe
                )
                
                containers.append(container)
            
            # Prepare volumes
            volumes = []
            for i, container_config in enumerate(deployment_config.containers):
                for j, (host_path, container_path) in enumerate(container_config.volumes.items()):
                    volumes.append(
                        client.V1Volume(
                            name=f"volume-{j}",
                            host_path=client.V1HostPathVolumeSource(path=host_path)
                        )
                    )
            
            # Prepare deployment strategy
            strategy = None
            if deployment_config.strategy == DeploymentStrategy.ROLLING_UPDATE:
                strategy = client.V1DeploymentStrategy(
                    type="RollingUpdate",
                    rolling_update=client.V1RollingUpdateDeployment(
                        max_surge="25%",
                        max_unavailable="25%"
                    )
                )
            elif deployment_config.strategy == DeploymentStrategy.RECREATE:
                strategy = client.V1DeploymentStrategy(type="Recreate")
            
            # Create deployment manifest
            deployment_manifest = client.V1Deployment(
                metadata=client.V1ObjectMeta(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    labels=deployment_config.labels,
                    annotations=deployment_config.annotations
                ),
                spec=client.V1DeploymentSpec(
                    replicas=deployment_config.replicas,
                    selector=client.V1LabelSelector(
                        match_labels={'app': deployment_config.name}
                    ),
                    template=client.V1PodTemplateSpec(
                        metadata=client.V1ObjectMeta(
                            labels={'app': deployment_config.name}
                        ),
                        spec=client.V1PodSpec(
                            containers=containers,
                            volumes=volumes
                        )
                    ),
                    strategy=strategy
                )
            )
            
            # Try to update existing deployment, create if not exists
            try:
                self.apps_v1.patch_namespaced_deployment(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    body=deployment_manifest
                )
                self.logger.info(f"Updated deployment: {deployment_config.name}")
            except ApiException as e:
                if e.status == 404:
                    self.apps_v1.create_namespaced_deployment(
                        namespace=deployment_config.namespace,
                        body=deployment_manifest
                    )
                    self.logger.info(f"Created deployment: {deployment_config.name}")
                else:
                    raise e
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create deployment: {str(e)}")
            return False
    
    async def _create_service(self, deployment_config: DeploymentConfig) -> bool:
        """Create Kubernetes service"""
        if not self.core_v1:
            return False
        
        try:
            # Prepare service ports
            ports = []
            for container_config in deployment_config.containers:
                for port in container_config.ports:
                    ports.append(
                        client.V1ServicePort(
                            port=port,
                            target_port=port,
                            protocol="TCP"
                        )
                    )
            
            if not ports:
                self.logger.warning(f"No ports defined for service {deployment_config.name}")
                return True
            
            # Create service manifest
            service_manifest = client.V1Service(
                metadata=client.V1ObjectMeta(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    labels=deployment_config.labels
                ),
                spec=client.V1ServiceSpec(
                    selector={'app': deployment_config.name},
                    ports=ports,
                    type=deployment_config.service_type.value
                )
            )
            
            # Try to update existing service, create if not exists
            try:
                self.core_v1.patch_namespaced_service(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    body=service_manifest
                )
                self.logger.info(f"Updated service: {deployment_config.name}")
            except ApiException as e:
                if e.status == 404:
                    self.core_v1.create_namespaced_service(
                        namespace=deployment_config.namespace,
                        body=service_manifest
                    )
                    self.logger.info(f"Created service: {deployment_config.name}")
                else:
                    raise e
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create service: {str(e)}")
            return False
    
    async def _create_ingress(self, deployment_config: DeploymentConfig) -> bool:
        """Create Kubernetes ingress"""
        if not self.networking_v1 or not deployment_config.ingress_host:
            return False
        
        try:
            # Prepare ingress rules
            rules = []
            
            # Get first container port for ingress
            service_port = 80
            if deployment_config.containers and deployment_config.containers[0].ports:
                service_port = deployment_config.containers[0].ports[0]
            
            rule = client.V1IngressRule(
                host=deployment_config.ingress_host,
                http=client.V1HTTPIngressRuleValue(
                    paths=[
                        client.V1HTTPIngressPath(
                            path="/",
                            path_type="Prefix",
                            backend=client.V1IngressBackend(
                                service=client.V1IngressServiceBackend(
                                    name=deployment_config.name,
                                    port=client.V1ServiceBackendPort(number=service_port)
                                )
                            )
                        )
                    ]
                )
            )
            rules.append(rule)
            
            # Prepare TLS if SSL enabled
            tls = None
            if deployment_config.ssl_enabled:
                tls = [
                    client.V1IngressTLS(
                        hosts=[deployment_config.ingress_host],
                        secret_name=f"{deployment_config.name}-tls"
                    )
                ]
            
            # Create ingress manifest
            ingress_manifest = client.V1Ingress(
                metadata=client.V1ObjectMeta(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    labels=deployment_config.labels,
                    annotations={
                        "kubernetes.io/ingress.class": "nginx",
                        "nginx.ingress.kubernetes.io/rewrite-target": "/"
                    }
                ),
                spec=client.V1IngressSpec(
                    rules=rules,
                    tls=tls
                )
            )
            
            # Try to update existing ingress, create if not exists
            try:
                self.networking_v1.patch_namespaced_ingress(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    body=ingress_manifest
                )
                self.logger.info(f"Updated ingress: {deployment_config.name}")
            except ApiException as e:
                if e.status == 404:
                    self.networking_v1.create_namespaced_ingress(
                        namespace=deployment_config.namespace,
                        body=ingress_manifest
                    )
                    self.logger.info(f"Created ingress: {deployment_config.name}")
                else:
                    raise e
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create ingress: {str(e)}")
            return False
    
    async def _create_hpa(self, deployment_config: DeploymentConfig) -> bool:
        """Create Horizontal Pod Autoscaler"""
        if not self.autoscaling_v1:
            return False
        
        try:
            hpa_manifest = client.V1HorizontalPodAutoscaler(
                metadata=client.V1ObjectMeta(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace
                ),
                spec=client.V1HorizontalPodAutoscalerSpec(
                    scale_target_ref=client.V1CrossVersionObjectReference(
                        api_version="apps/v1",
                        kind="Deployment",
                        name=deployment_config.name
                    ),
                    min_replicas=deployment_config.min_replicas,
                    max_replicas=deployment_config.max_replicas,
                    target_cpu_utilization_percentage=deployment_config.target_cpu_utilization
                )
            )
            
            # Try to update existing HPA, create if not exists
            try:
                self.autoscaling_v1.patch_namespaced_horizontal_pod_autoscaler(
                    name=deployment_config.name,
                    namespace=deployment_config.namespace,
                    body=hpa_manifest
                )
                self.logger.info(f"Updated HPA: {deployment_config.name}")
            except ApiException as e:
                if e.status == 404:
                    self.autoscaling_v1.create_namespaced_horizontal_pod_autoscaler(
                        namespace=deployment_config.namespace,
                        body=hpa_manifest
                    )
                    self.logger.info(f"Created HPA: {deployment_config.name}")
                else:
                    raise e
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create HPA: {str(e)}")
            return False
    
    async def _wait_for_deployment_ready(self, deployment_name: str, namespace: str, timeout: int = 300):
        """Wait for deployment to be ready"""
        if not self.apps_v1:
            return
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                deployment = self.apps_v1.read_namespaced_deployment(
                    name=deployment_name,
                    namespace=namespace
                )
                
                if (deployment.status.ready_replicas and 
                    deployment.status.ready_replicas == deployment.spec.replicas):
                    self.logger.info(f"Deployment {deployment_name} is ready")
                    return
                
                await asyncio.sleep(5)
                
            except Exception as e:
                self.logger.error(f"Error checking deployment status: {str(e)}")
                await asyncio.sleep(5)
        
        raise TimeoutError(f"Deployment {deployment_name} did not become ready within {timeout} seconds")
    
    async def _get_service_endpoints(self, service_name: str, namespace: str) -> List[str]:
        """Get service endpoints"""
        if not self.core_v1:
            return []
        
        try:
            service = self.core_v1.read_namespaced_service(
                name=service_name,
                namespace=namespace
            )
            
            endpoints = []
            
            if service.spec.type == "LoadBalancer":
                if service.status.load_balancer.ingress:
                    for ingress in service.status.load_balancer.ingress:
                        ip = ingress.ip or ingress.hostname
                        if ip:
                            for port in service.spec.ports:
                                endpoints.append(f"http://{ip}:{port.port}")
            
            elif service.spec.type == "NodePort":
                nodes = self.core_v1.list_node()
                for node in nodes.items:
                    for address in node.status.addresses:
                        if address.type == "ExternalIP":
                            for port in service.spec.ports:
                                if port.node_port:
                                    endpoints.append(f"http://{address.address}:{port.node_port}")
            
            elif service.spec.type == "ClusterIP":
                for port in service.spec.ports:
                    endpoints.append(f"http://{service.spec.cluster_ip}:{port.port}")
            
            return endpoints
            
        except Exception as e:
            self.logger.error(f"Failed to get service endpoints: {str(e)}")
            return []
    
    async def scale_deployment(self, deployment_name: str, namespace: str, replicas: int) -> bool:
        """Scale deployment"""
        if not self.apps_v1:
            return False
        
        try:
            # Get current deployment
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            # Update replicas
            deployment.spec.replicas = replicas
            
            # Patch deployment
            self.apps_v1.patch_namespaced_deployment(
                name=deployment_name,
                namespace=namespace,
                body=deployment
            )
            
            self.logger.info(f"Scaled deployment {deployment_name} to {replicas} replicas")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to scale deployment {deployment_name}: {str(e)}")
            return False
    
    async def delete_deployment(self, deployment_name: str, namespace: str) -> bool:
        """Delete deployment and associated resources"""
        if not self.apps_v1 or not self.core_v1:
            return False
        
        try:
            # Delete deployment
            try:
                self.apps_v1.delete_namespaced_deployment(
                    name=deployment_name,
                    namespace=namespace
                )
                self.logger.info(f"Deleted deployment: {deployment_name}")
            except ApiException as e:
                if e.status != 404:
                    raise e
            
            # Delete service
            try:
                self.core_v1.delete_namespaced_service(
                    name=deployment_name,
                    namespace=namespace
                )
                self.logger.info(f"Deleted service: {deployment_name}")
            except ApiException as e:
                if e.status != 404:
                    raise e
            
            # Delete ingress
            try:
                self.networking_v1.delete_namespaced_ingress(
                    name=deployment_name,
                    namespace=namespace
                )
                self.logger.info(f"Deleted ingress: {deployment_name}")
            except ApiException as e:
                if e.status != 404:
                    raise e
            
            # Delete HPA
            try:
                self.autoscaling_v1.delete_namespaced_horizontal_pod_autoscaler(
                    name=deployment_name,
                    namespace=namespace
                )
                self.logger.info(f"Deleted HPA: {deployment_name}")
            except ApiException as e:
                if e.status != 404:
                    raise e
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to delete deployment {deployment_name}: {str(e)}")
            return False
    
    def get_deployment_status(self, deployment_name: str, namespace: str) -> Optional[Dict[str, Any]]:
        """Get deployment status"""
        if not self.apps_v1:
            return None
        
        try:
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            return {
                'name': deployment.metadata.name,
                'namespace': deployment.metadata.namespace,
                'replicas': deployment.spec.replicas,
                'ready_replicas': deployment.status.ready_replicas or 0,
                'available_replicas': deployment.status.available_replicas or 0,
                'unavailable_replicas': deployment.status.unavailable_replicas or 0,
                'updated_replicas': deployment.status.updated_replicas or 0,
                'conditions': [
                    {
                        'type': condition.type,
                        'status': condition.status,
                        'reason': condition.reason,
                        'message': condition.message
                    }
                    for condition in (deployment.status.conditions or [])
                ],
                'created_at': deployment.metadata.creation_timestamp.isoformat() if deployment.metadata.creation_timestamp else None
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get deployment status: {str(e)}")
            return None
    
    def list_deployments(self, namespace: str = None) -> List[Dict[str, Any]]:
        """List deployments"""
        if not self.apps_v1:
            return []
        
        try:
            if namespace:
                deployments = self.apps_v1.list_namespaced_deployment(namespace=namespace)
            else:
                deployments = self.apps_v1.list_deployment_for_all_namespaces()
            
            deployment_list = []
            for deployment in deployments.items:
                deployment_info = {
                    'name': deployment.metadata.name,
                    'namespace': deployment.metadata.namespace,
                    'replicas': deployment.spec.replicas,
                    'ready_replicas': deployment.status.ready_replicas or 0,
                    'available_replicas': deployment.status.available_replicas or 0,
                    'created_at': deployment.metadata.creation_timestamp.isoformat() if deployment.metadata.creation_timestamp else None,
                    'labels': deployment.metadata.labels or {},
                    'annotations': deployment.metadata.annotations or {}
                }
                deployment_list.append(deployment_info)
            
            return []
            
        except Exception as e:
            self.logger.error(f"Failed to list deployments: {str(e)}")
            return []

class DeploymentManager:
    """Main deployment management orchestrator"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.DeploymentManager")
        self.container_manager = ContainerManager()
        self.k8s_manager = KubernetesManager()
        self.cloud_manager = CloudDeploymentManager()
        self.infrastructure_manager = InfrastructureManager()
        self.pipeline_manager = CIPipelineManager()
        self.deployments = {}
        self.scaling_metrics = {}
        
        self.logger.info("Deployment Manager initialized")
    
    async def initialize(self):
        """Initialize deployment manager"""
        try:
            # Initialize container manager
            await self.container_manager.initialize()
            
            # Load default infrastructure templates
            await self._load_default_templates()
            
            # Setup default pipelines
            await self._setup_default_pipelines()
            
            self.logger.info("Deployment Manager initialization completed")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Deployment Manager: {str(e)}")
            raise
    
    async def shutdown(self):
        """Shutdown deployment manager"""
        try:
            self.logger.info("Shutting down Deployment Manager")
            
            # Stop all running deployments
            for deployment_id in list(self.deployments.keys()):
                await self.stop_deployment(deployment_id)
            
            # Cleanup container manager
            await self.container_manager.cleanup()
            
            self.logger.info("Deployment Manager shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during Deployment Manager shutdown: {str(e)}")
    
    async def deploy_application(self, deployment_config: DeploymentConfig, 
                               cloud_config: Dict[str, Any] = None) -> DeploymentResult:
        """Deploy application using specified configuration"""
        try:
            self.logger.info(f"Starting deployment: {deployment_config.name}")
            
            # Validate deployment configuration
            self._validate_deployment_config(deployment_config)
            
            # Choose deployment strategy
            if deployment_config.cloud_provider and cloud_config:
                # Cloud deployment
                result = await self.cloud_manager.deploy_to_cloud(deployment_config, cloud_config)
            elif deployment_config.environment == EnvironmentType.KUBERNETES:
                # Kubernetes deployment
                result = await self.k8s_manager.deploy_application(deployment_config)
            else:
                # Container deployment
                result = await self._deploy_containers(deployment_config)
            
            # Store deployment info
            self.deployments[result.deployment_id] = {
                'config': deployment_config,
                'result': result,
                'created_at': datetime.utcnow().isoformat()
            }
            
            # Setup monitoring and scaling
            if result.status == DeploymentStatus.RUNNING:
                await self._setup_monitoring(result.deployment_id, deployment_config)
            
            self.logger.info(f"Deployment completed: {deployment_config.name} ({result.deployment_id})")
            return result
            
        except Exception as e:
            self.logger.error(f"Deployment failed: {str(e)}")
            raise
    
    async def _deploy_containers(self, deployment_config: DeploymentConfig) -> DeploymentResult:
        """Deploy using container manager"""
        deployment_id = str(uuid.uuid4())
        start_time = datetime.utcnow()
        
        try:
            endpoints = []
            
            # Deploy each container
            for container_config in deployment_config.containers:
                # Build container if build config provided
                if deployment_config.build_config:
                    build_result = await self.container_manager.build_image(
                        container_config.image,
                        container_config.tag,
                        deployment_config.build_config.dockerfile_path,
                        deployment_config.build_config.context_path,
                        deployment_config.build_config.build_args
                    )
                    
                    if not build_result:
                        raise RuntimeError(f"Failed to build container: {container_config.name}")
                
                # Run container
                container_id = await self.container_manager.run_container(
                    f"{container_config.image}:{container_config.tag}",
                    container_config.name,
                    container_config.ports,
                    container_config.environment,
                    container_config.volumes,
                    container_config.memory_limit,
                    container_config.cpu_limit
                )
                
                if not container_id:
                    raise RuntimeError(f"Failed to run container: {container_config.name}")
                
                # Add endpoints
                for port in container_config.ports:
                    endpoints.append(f"http://localhost:{port}")
            
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.RUNNING,
                message="Container deployment successful",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                endpoints=endpoints
            )
            
        except Exception as e:
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            
            return DeploymentResult(
                deployment_id=deployment_id,
                status=DeploymentStatus.FAILED,
                message="Container deployment failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                error=str(e)
            )
    
    def _validate_deployment_config(self, config: DeploymentConfig):
        """Validate deployment configuration"""
        if not config.name:
            raise ValueError("Deployment name is required")
        
        if not config.containers:
            raise ValueError("At least one container configuration is required")
        
        for container in config.containers:
            if not container.name or not container.image:
                raise ValueError("Container name and image are required")
    
    async def _setup_monitoring(self, deployment_id: str, config: DeploymentConfig):
        """Setup monitoring for deployment"""
        try:
            # Initialize scaling metrics
            self.scaling_metrics[deployment_id] = ScalingMetrics(
                current_replicas=config.replicas,
                desired_replicas=config.replicas,
                cpu_utilization=0.0,
                memory_utilization=0.0,
                request_rate=0.0,
                last_scaled=datetime.utcnow()
            )
            
            self.logger.info(f"Monitoring setup completed for deployment: {deployment_id}")
            
        except Exception as e:
            self.logger.error(f"Failed to setup monitoring: {str(e)}")
    
    async def scale_deployment(self, deployment_id: str, replicas: int) -> bool:
        """Scale deployment to specified number of replicas"""
        try:
            deployment_info = self.deployments.get(deployment_id)
            if not deployment_info:
                self.logger.error(f"Deployment not found: {deployment_id}")
                return False
            
            config = deployment_info['config']
            
            if config.environment == EnvironmentType.KUBERNETES:
                # Scale Kubernetes deployment
                success = await self.k8s_manager.scale_deployment(config.name, replicas)
            else:
                # Scale container deployment (simplified)
                success = await self._scale_containers(deployment_id, replicas)
            
            if success:
                # Update scaling metrics
                if deployment_id in self.scaling_metrics:
                    self.scaling_metrics[deployment_id].desired_replicas = replicas
                    self.scaling_metrics[deployment_id].last_scaled = datetime.utcnow()
                
                self.logger.info(f"Scaled deployment {deployment_id} to {replicas} replicas")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to scale deployment: {str(e)}")
            return False
    
    async def _scale_containers(self, deployment_id: str, replicas: int) -> bool:
        """Scale container deployment (simplified implementation)"""
        try:
            # This is a simplified implementation
            # In a real scenario, you'd need container orchestration
            self.logger.info(f"Container scaling to {replicas} replicas (simplified)")
            return True
            
        except Exception as e:
            self.logger.error(f"Container scaling failed: {str(e)}")
            return False
    
    async def stop_deployment(self, deployment_id: str) -> bool:
        """Stop deployment"""
        try:
            deployment_info = self.deployments.get(deployment_id)
            if not deployment_info:
                self.logger.error(f"Deployment not found: {deployment_id}")
                return False
            
            config = deployment_info['config']
            
            if config.environment == EnvironmentType.KUBERNETES:
                # Delete Kubernetes deployment
                success = await self.k8s_manager.delete_deployment(config.name)
            else:
                # Stop containers
                success = await self._stop_containers(config)
            
            if success:
                # Remove from deployments
                del self.deployments[deployment_id]
                
                # Remove scaling metrics
                if deployment_id in self.scaling_metrics:
                    del self.scaling_metrics[deployment_id]
                
                self.logger.info(f"Stopped deployment: {deployment_id}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to stop deployment: {str(e)}")
            return False
    
    async def _stop_containers(self, config: DeploymentConfig) -> bool:
        """Stop containers for deployment"""
        try:
            success = True
            
            for container_config in config.containers:
                container_stopped = await self.container_manager.stop_container(container_config.name)
                if not container_stopped:
                    success = False
                    self.logger.error(f"Failed to stop container: {container_config.name}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to stop containers: {str(e)}")
            return False
    
    def get_deployment_status(self, deployment_id: str) -> Optional[Dict[str, Any]]:
        """Get deployment status"""
        deployment_info = self.deployments.get(deployment_id)
        if not deployment_info:
            return None
        
        status = {
            'deployment_id': deployment_id,
            'name': deployment_info['config'].name,
            'status': deployment_info['result'].status.value,
            'created_at': deployment_info['created_at'],
            'endpoints': deployment_info['result'].endpoints,
            'replicas': deployment_info['config'].replicas
        }
        
        # Add scaling metrics if available
        if deployment_id in self.scaling_metrics:
            metrics = self.scaling_metrics[deployment_id]
            status['scaling'] = {
                'current_replicas': metrics.current_replicas,
                'desired_replicas': metrics.desired_replicas,
                'cpu_utilization': metrics.cpu_utilization,
                'memory_utilization': metrics.memory_utilization,
                'request_rate': metrics.request_rate,
                'last_scaled': metrics.last_scaled.isoformat()
            }
        
        return status
    
    def list_deployments(self) -> List[Dict[str, Any]]:
        """List all deployments"""
        deployments = []
        
        for deployment_id in self.deployments:
            status = self.get_deployment_status(deployment_id)
            if status:
                deployments.append(status)
        
        return deployments
    
    async def _load_default_templates(self):
        """Load default infrastructure templates"""
        try:
            # Example Terraform template for AWS ECS
            aws_ecs_template = InfrastructureTemplate(
                template_id="aws-ecs-basic",
                name="AWS ECS Basic Setup",
                description="Basic AWS ECS cluster with Fargate",
                template_type="terraform",
                template_content="""
# AWS ECS Terraform Template
resource "aws_ecs_cluster" "main" {
  name = var.cluster_name
}

resource "aws_ecs_service" "app" {
  name            = var.service_name
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.app.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = var.subnet_ids
    security_groups = var.security_group_ids
  }
}

variable "cluster_name" {
  description = "ECS cluster name"
  type        = string
}

variable "service_name" {
  description = "ECS service name"
  type        = string
}

variable "desired_count" {
  description = "Desired number of tasks"
  type        = number
  default     = 2
}

variable "subnet_ids" {
  description = "Subnet IDs"
  type        = list(string)
}

variable "security_group_ids" {
  description = "Security group IDs"
  type        = list(string)
}
""",
                variables={
                    "cluster_name": "connect-by-snash",
                    "service_name": "connect-app",
                    "desired_count": 2
                },
                created_at=datetime.utcnow()
            )
            
            self.infrastructure_manager.add_template(aws_ecs_template)
            
            # Example Kubernetes template
            k8s_template = InfrastructureTemplate(
                template_id="k8s-basic",
                name="Kubernetes Basic Deployment",
                description="Basic Kubernetes deployment with service",
                template_type="kubernetes",
                template_content="""
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ app_name }}
spec:
  replicas: {{ replicas }}
  selector:
    matchLabels:
      app: {{ app_name }}
  template:
    metadata:
      labels:
        app: {{ app_name }}
    spec:
      containers:
      - name: {{ app_name }}
        image: {{ image }}
        ports:
        - containerPort: {{ port }}
---
apiVersion: v1
kind: Service
metadata:
  name: {{ app_name }}-service
spec:
  selector:
    app: {{ app_name }}
  ports:
  - port: 80
    targetPort: {{ port }}
  type: LoadBalancer
""",
                variables={
                    "app_name": "connect-app",
                    "replicas": 3,
                    "image": "connect-by-snash:latest",
                    "port": 8000
                },
                created_at=datetime.utcnow()
            )
            
            self.infrastructure_manager.add_template(k8s_template)
            
            self.logger.info("Default infrastructure templates loaded")
            
        except Exception as e:
            self.logger.error(f"Failed to load default templates: {str(e)}")
    
    async def _setup_default_pipelines(self):
        """Setup default CI/CD pipelines"""
        try:
            # Python application pipeline
            python_pipeline_config = {
                'name': 'Python Application Pipeline',
                'repository': 'https://github.com/example/connect-by-snash.git',
                'branch': 'main',
                'build_steps': [
                    {
                        'name': 'Install Dependencies',
                        'command': 'pip install -r requirements.txt'
                    },
                    {
                        'name': 'Build Application',
                        'command': 'python setup.py build'
                    }
                ],
                'test_steps': [
                    {
                        'name': 'Run Unit Tests',
                        'command': 'python -m pytest tests/unit/'
                    },
                    {
                        'name': 'Run Integration Tests',
                        'command': 'python -m pytest tests/integration/'
                    },
                    {
                        'name': 'Code Quality Check',
                        'command': 'flake8 . && black --check .'
                    }
                ],
                'deploy_steps': [
                    {
                        'name': 'Build Docker Image',
                        'command': 'docker build -t connect-by-snash:latest .'
                    },
                    {
                        'name': 'Push to Registry',
                        'command': 'docker push connect-by-snash:latest'
                    },
                    {
                        'name': 'Deploy to Kubernetes',
                        'command': 'kubectl apply -f k8s/'
                    }
                ],
                'environment_variables': {
                    'PYTHON_VERSION': '3.9',
                    'ENVIRONMENT': 'production'
                },
                'triggers': ['push', 'pull_request']
            }
            
            pipeline_id = self.pipeline_manager.create_pipeline(python_pipeline_config)
            
            self.logger.info(f"Default pipeline created: {pipeline_id}")
            
        except Exception as e:
            self.logger.error(f"Failed to setup default pipelines: {str(e)}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get deployment statistics"""
        total_deployments = len(self.deployments)
        running_deployments = sum(1 for d in self.deployments.values() 
                                if d['result'].status == DeploymentStatus.RUNNING)
        failed_deployments = sum(1 for d in self.deployments.values() 
                               if d['result'].status == DeploymentStatus.FAILED)
        
        return {
            'total_deployments': total_deployments,
            'running_deployments': running_deployments,
            'failed_deployments': failed_deployments,
            'success_rate': (running_deployments / total_deployments * 100) if total_deployments > 0 else 0,
            'infrastructure_templates': len(self.infrastructure_manager.list_templates()),
            'pipelines': len(self.pipeline_manager.list_pipelines()),
            'scaling_enabled_deployments': len(self.scaling_metrics)
        }

# Example usage and testing
if __name__ == "__main__":
    async def test_deployment_manager():
        """Test deployment manager functionality"""
        
        # Initialize deployment manager
        deployment_manager = DeploymentManager()
        
        try:
            # Initialize the manager
            await deployment_manager.initialize()
            
            # Create a sample deployment configuration
            container_config = ContainerConfig(
                name="connect-app",
                image="python",
                tag="3.9-slim",
                ports=[8000],
                environment={
                    "ENVIRONMENT": "development",
                    "DEBUG": "true"
                },
                volumes={"/app": "/usr/src/app"},
                memory_limit="512m",
                cpu_limit="0.5"
            )
            
            build_config = BuildConfig(
                dockerfile_path="./Dockerfile",
                context_path=".",
                build_args={"PYTHON_VERSION": "3.9"}
            )
            
            deployment_config = DeploymentConfig(
                name="connect-by-snash-app",
                containers=[container_config],
                replicas=2,
                environment=EnvironmentType.DOCKER,
                strategy=DeploymentStrategy.ROLLING_UPDATE,
                build_config=build_config
            )
            
            print("\n=== Deployment Manager Test ===")
            print(f"Configuration: {deployment_config.name}")
            print(f"Environment: {deployment_config.environment.value}")
            print(f"Strategy: {deployment_config.strategy.value}")
            print(f"Replicas: {deployment_config.replicas}")
            
            # Deploy application (simulation)
            print("\n--- Deploying Application ---")
            try:
                result = await deployment_manager.deploy_application(deployment_config)
                print(f"Deployment ID: {result.deployment_id}")
                print(f"Status: {result.status.value}")
                print(f"Message: {result.message}")
                print(f"Duration: {result.duration:.2f} seconds")
                print(f"Endpoints: {result.endpoints}")
                
                if result.status == DeploymentStatus.RUNNING:
                    # Test scaling
                    print("\n--- Testing Scaling ---")
                    scale_success = await deployment_manager.scale_deployment(result.deployment_id, 3)
                    print(f"Scaling to 3 replicas: {'Success' if scale_success else 'Failed'}")
                    
                    # Get deployment status
                    print("\n--- Deployment Status ---")
                    status = deployment_manager.get_deployment_status(result.deployment_id)
                    if status:
                        print(f"Name: {status['name']}")
                        print(f"Status: {status['status']}")
                        print(f"Replicas: {status['replicas']}")
                        print(f"Created: {status['created_at']}")
                        
                        if 'scaling' in status:
                            scaling = status['scaling']
                            print(f"Current Replicas: {scaling['current_replicas']}")
                            print(f"Desired Replicas: {scaling['desired_replicas']}")
                    
                    # List all deployments
                    print("\n--- All Deployments ---")
                    deployments = deployment_manager.list_deployments()
                    for i, dep in enumerate(deployments, 1):
                        print(f"{i}. {dep['name']} - {dep['status']} ({dep['replicas']} replicas)")
                    
                    # Get statistics
                    print("\n--- Deployment Statistics ---")
                    stats = deployment_manager.get_statistics()
                    print(f"Total Deployments: {stats['total_deployments']}")
                    print(f"Running Deployments: {stats['running_deployments']}")
                    print(f"Failed Deployments: {stats['failed_deployments']}")
                    print(f"Success Rate: {stats['success_rate']:.1f}%")
                    print(f"Infrastructure Templates: {stats['infrastructure_templates']}")
                    print(f"CI/CD Pipelines: {stats['pipelines']}")
                    
                    # Stop deployment
                    print("\n--- Stopping Deployment ---")
                    stop_success = await deployment_manager.stop_deployment(result.deployment_id)
                    print(f"Stop deployment: {'Success' if stop_success else 'Failed'}")
                
            except Exception as e:
                print(f"Deployment failed: {str(e)}")
            
            # Test cloud deployment configuration
            print("\n--- Cloud Deployment Configuration ---")
            cloud_config = {
                'provider': 'aws',
                'region': 'us-west-2',
                'cluster_name': 'connect-by-snash-cluster',
                'service_name': 'connect-app-service',
                'task_definition': 'connect-app-task',
                'subnets': ['subnet-12345', 'subnet-67890'],
                'security_groups': ['sg-abcdef']
            }
            
            deployment_config.cloud_provider = CloudProvider.AWS
            deployment_config.environment = EnvironmentType.CLOUD
            
            print(f"Cloud Provider: {deployment_config.cloud_provider.value}")
            print(f"Region: {cloud_config['region']}")
            print(f"Cluster: {cloud_config['cluster_name']}")
            
            # Test Kubernetes deployment configuration
            print("\n--- Kubernetes Deployment Configuration ---")
            deployment_config.environment = EnvironmentType.KUBERNETES
            deployment_config.cloud_provider = None
            
            print(f"Environment: {deployment_config.environment.value}")
            print(f"Namespace: default")
            print(f"Service Type: LoadBalancer")
            
        except Exception as e:
            print(f"Test failed: {str(e)}")
            
        finally:
            # Cleanup
            await deployment_manager.shutdown()
            print("\n=== Test Completed ===")
    
    # Run the test
    print("Connect by Snash - Deployment Management System")
    print("=" * 50)
    
    try:
        asyncio.run(test_deployment_manager())
    except KeyboardInterrupt:
        print("\nTest interrupted by user")
    except Exception as e:
        print(f"Test error: {str(e)}")