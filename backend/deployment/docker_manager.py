#!/usr/bin/env python3
"""Docker Deployment Manager for Connect by Snash Framework.

This module provides comprehensive Docker deployment capabilities including
container orchestration, image management, network configuration,
volume management, and Docker Compose integration.
"""

import asyncio
import json
import yaml
import docker
import docker.errors
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import tarfile
import tempfile
import shutil
import subprocess
from collections import defaultdict

# Internal imports
from .deployment_manager import ServiceConfig, DeploymentConfig, Platform
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ContainerStatus(Enum):
    """Container status levels."""
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    RESTARTING = "restarting"
    REMOVING = "removing"
    EXITED = "exited"
    DEAD = "dead"


class NetworkMode(Enum):
    """Docker network modes."""
    BRIDGE = "bridge"
    HOST = "host"
    NONE = "none"
    CONTAINER = "container"
    CUSTOM = "custom"


class RestartPolicy(Enum):
    """Container restart policies."""
    NO = "no"
    ON_FAILURE = "on-failure"
    ALWAYS = "always"
    UNLESS_STOPPED = "unless-stopped"


@dataclass
class DockerImage:
    """Docker image configuration."""
    name: str
    tag: str = "latest"
    registry: Optional[str] = None
    dockerfile_path: Optional[str] = None
    build_context: Optional[str] = None
    build_args: Dict[str, str] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    created_at: Optional[datetime] = None
    size: Optional[int] = None
    
    @property
    def full_name(self) -> str:
        """Get full image name with registry and tag."""
        parts = []
        if self.registry:
            parts.append(self.registry)
        parts.append(f"{self.name}:{self.tag}")
        return "/".join(parts)


@dataclass
class DockerContainer:
    """Docker container configuration."""
    name: str
    image: DockerImage
    command: Optional[List[str]] = None
    entrypoint: Optional[List[str]] = None
    environment: Dict[str, str] = field(default_factory=dict)
    ports: Dict[str, int] = field(default_factory=dict)  # container_port: host_port
    volumes: Dict[str, str] = field(default_factory=dict)  # host_path: container_path
    networks: List[str] = field(default_factory=list)
    network_mode: NetworkMode = NetworkMode.BRIDGE
    restart_policy: RestartPolicy = RestartPolicy.UNLESS_STOPPED
    max_restart_count: int = 3
    memory_limit: Optional[str] = None
    cpu_limit: Optional[float] = None
    labels: Dict[str, str] = field(default_factory=dict)
    health_check: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)
    privileged: bool = False
    user: Optional[str] = None
    working_dir: Optional[str] = None
    hostname: Optional[str] = None
    extra_hosts: Dict[str, str] = field(default_factory=dict)
    dns: List[str] = field(default_factory=list)
    security_opt: List[str] = field(default_factory=list)
    cap_add: List[str] = field(default_factory=list)
    cap_drop: List[str] = field(default_factory=list)
    devices: List[str] = field(default_factory=list)
    ulimits: List[Dict[str, Any]] = field(default_factory=list)
    log_driver: Optional[str] = None
    log_options: Dict[str, str] = field(default_factory=dict)


@dataclass
class DockerNetwork:
    """Docker network configuration."""
    name: str
    driver: str = "bridge"
    options: Dict[str, str] = field(default_factory=dict)
    ipam: Dict[str, Any] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    enable_ipv6: bool = False
    internal: bool = False
    attachable: bool = True


@dataclass
class DockerVolume:
    """Docker volume configuration."""
    name: str
    driver: str = "local"
    driver_opts: Dict[str, str] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class DockerComposeService:
    """Docker Compose service configuration."""
    name: str
    container: DockerContainer
    scale: int = 1
    deploy: Dict[str, Any] = field(default_factory=dict)
    profiles: List[str] = field(default_factory=list)


@dataclass
class DockerComposeConfig:
    """Docker Compose configuration."""
    version: str = "3.8"
    services: Dict[str, DockerComposeService] = field(default_factory=dict)
    networks: Dict[str, DockerNetwork] = field(default_factory=dict)
    volumes: Dict[str, DockerVolume] = field(default_factory=dict)
    secrets: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    configs: Dict[str, Dict[str, Any]] = field(default_factory=dict)


@dataclass
class DockerDeploymentResult:
    """Result of Docker deployment operation."""
    success: bool
    containers_created: List[str] = field(default_factory=list)
    containers_started: List[str] = field(default_factory=list)
    containers_failed: List[str] = field(default_factory=list)
    images_built: List[str] = field(default_factory=list)
    images_pulled: List[str] = field(default_factory=list)
    networks_created: List[str] = field(default_factory=list)
    volumes_created: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    deployment_time: Optional[timedelta] = None


class DockerManager:
    """Comprehensive Docker deployment management system."""
    
    def __init__(self,
                 docker_client: Optional[docker.DockerClient] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 registry_config: Optional[Dict[str, Any]] = None):
        """Initialize Docker manager.
        
        Args:
            docker_client: Docker client instance
            metrics_collector: Metrics collector instance
            registry_config: Docker registry configuration
        """
        self.docker_client = docker_client or docker.from_env()
        self.metrics_collector = metrics_collector
        self.registry_config = registry_config or {}
        
        # Deployment state
        self.active_containers: Dict[str, Any] = {}
        self.managed_networks: Dict[str, Any] = {}
        self.managed_volumes: Dict[str, Any] = {}
        self.deployment_history: List[Dict[str, Any]] = []
        
        # Statistics
        self.stats = {
            'containers_deployed': 0,
            'containers_failed': 0,
            'images_built': 0,
            'images_pulled': 0,
            'networks_created': 0,
            'volumes_created': 0
        }
        
        logger.info("DockerManager initialized")
    
    async def validate_config(self, config: DeploymentConfig) -> Dict[str, Any]:
        """Validate Docker deployment configuration."""
        errors = []
        warnings = []
        
        try:
            # Check Docker daemon connectivity
            self.docker_client.ping()
        except Exception as e:
            errors.append(f"Cannot connect to Docker daemon: {e}")
            return {'valid': False, 'errors': errors, 'warnings': warnings}
        
        # Validate services
        for service in config.services:
            # Check image availability
            try:
                self.docker_client.images.get(f"{service.image}:{service.version}")
            except docker.errors.ImageNotFound:
                warnings.append(f"Image not found locally: {service.image}:{service.version}")
            
            # Validate port mappings
            if hasattr(service, 'port') and service.port:
                if not (1 <= service.port <= 65535):
                    errors.append(f"Invalid port number for {service.name}: {service.port}")
            
            # Validate resource limits
            if hasattr(service, 'resources') and service.resources:
                memory = service.resources.get('memory')
                if memory and not self._validate_memory_format(memory):
                    errors.append(f"Invalid memory format for {service.name}: {memory}")
                
                cpu = service.resources.get('cpu')
                if cpu and not isinstance(cpu, (int, float)) or cpu <= 0:
                    errors.append(f"Invalid CPU limit for {service.name}: {cpu}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def _validate_memory_format(self, memory: str) -> bool:
        """Validate memory format (e.g., '512m', '1g', '2048')."""
        import re
        pattern = r'^\d+[bkmgtBKMGT]?$'
        return bool(re.match(pattern, str(memory)))
    
    async def deploy_service(self,
                           service: ServiceConfig,
                           strategy: str = 'rolling_update',
                           namespace: str = 'default') -> Dict[str, Any]:
        """Deploy a service using Docker.
        
        Args:
            service: Service configuration
            strategy: Deployment strategy
            namespace: Deployment namespace (used as label)
            
        Returns:
            Dictionary with deployment result
        """
        logger.info(f"Deploying Docker service: {service.name}")
        
        result = DockerDeploymentResult(success=False)
        start_time = datetime.utcnow()
        
        try:
            # Convert ServiceConfig to DockerContainer
            docker_container = self._service_config_to_docker_container(service, namespace)
            
            # Build or pull image if needed
            await self._ensure_image_available(docker_container.image, result)
            
            # Create networks if needed
            await self._ensure_networks_exist(docker_container.networks, result)
            
            # Create volumes if needed
            await self._ensure_volumes_exist(docker_container.volumes, result)
            
            # Deploy based on strategy
            if strategy == 'rolling_update':
                await self._deploy_rolling_update(docker_container, result)
            elif strategy == 'blue_green':
                await self._deploy_blue_green(docker_container, result)
            elif strategy == 'recreate':
                await self._deploy_recreate(docker_container, result)
            else:
                await self._deploy_simple(docker_container, result)
            
            result.success = True
            result.deployment_time = datetime.utcnow() - start_time
            
            # Update statistics
            self.stats['containers_deployed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('docker.containers.deployed')
                self.metrics_collector.record_histogram(
                    'docker.deployment.duration',
                    result.deployment_time.total_seconds()
                )
            
            logger.info(f"Docker service deployed successfully: {service.name}")
            
        except Exception as e:
            logger.error(f"Docker service deployment failed: {service.name} - {e}")
            result.success = False
            result.error_message = str(e)
            result.logs.append(f"Deployment failed: {e}")
            
            # Update statistics
            self.stats['containers_failed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('docker.containers.failed')
        
        return {
            'success': result.success,
            'error': result.error_message,
            'containers_created': result.containers_created,
            'containers_started': result.containers_started,
            'logs': result.logs
        }
    
    def _service_config_to_docker_container(self, service: ServiceConfig, namespace: str) -> DockerContainer:
        """Convert ServiceConfig to DockerContainer."""
        # Create Docker image
        image = DockerImage(
            name=service.image,
            tag=service.version or 'latest'
        )
        
        # Create Docker container
        container = DockerContainer(
            name=f"{namespace}-{service.name}",
            image=image,
            environment=service.environment_vars,
            labels={
                'snash.service': service.name,
                'snash.namespace': namespace,
                'snash.version': service.version or 'latest',
                **service.labels
            }
        )
        
        # Configure ports
        if hasattr(service, 'port') and service.port:
            container.ports = {str(service.port): service.port}
        
        # Configure resources
        if hasattr(service, 'resources') and service.resources:
            container.memory_limit = service.resources.get('memory')
            container.cpu_limit = service.resources.get('cpu')
        
        # Configure volumes
        if hasattr(service, 'volumes') and service.volumes:
            for volume in service.volumes:
                host_path = volume.get('host_path')
                container_path = volume.get('container_path')
                if host_path and container_path:
                    container.volumes[host_path] = container_path
        
        # Configure health check
        if hasattr(service, 'health_check') and service.health_check:
            container.health_check = service.health_check
        
        return container
    
    async def _ensure_image_available(self, image: DockerImage, result: DockerDeploymentResult):
        """Ensure Docker image is available locally."""
        try:
            # Check if image exists locally
            self.docker_client.images.get(image.full_name)
            result.logs.append(f"Image found locally: {image.full_name}")
        except docker.errors.ImageNotFound:
            # Try to pull image
            try:
                result.logs.append(f"Pulling image: {image.full_name}")
                self.docker_client.images.pull(image.name, tag=image.tag)
                result.images_pulled.append(image.full_name)
                self.stats['images_pulled'] += 1
                
                if self.metrics_collector:
                    self.metrics_collector.increment_counter('docker.images.pulled')
                    
            except docker.errors.APIError as e:
                # If pull fails, try to build if dockerfile is available
                if image.dockerfile_path and image.build_context:
                    await self._build_image(image, result)
                else:
                    raise Exception(f"Cannot pull or build image {image.full_name}: {e}")
    
    async def _build_image(self, image: DockerImage, result: DockerDeploymentResult):
        """Build Docker image from Dockerfile."""
        try:
            result.logs.append(f"Building image: {image.full_name}")
            
            # Build image
            built_image, build_logs = self.docker_client.images.build(
                path=image.build_context,
                dockerfile=image.dockerfile_path,
                tag=image.full_name,
                buildargs=image.build_args,
                labels=image.labels,
                rm=True,
                forcerm=True
            )
            
            # Process build logs
            for log_entry in build_logs:
                if 'stream' in log_entry:
                    result.logs.append(log_entry['stream'].strip())
            
            result.images_built.append(image.full_name)
            self.stats['images_built'] += 1
            
            if self.metrics_collector:
                self.metrics_collector.increment_counter('docker.images.built')
                
        except docker.errors.BuildError as e:
            error_msg = f"Image build failed: {image.full_name}"
            for log_entry in e.build_log:
                if 'errorDetail' in log_entry:
                    error_msg += f"\n{log_entry['errorDetail']['message']}"
            raise Exception(error_msg)
    
    async def _ensure_networks_exist(self, networks: List[str], result: DockerDeploymentResult):
        """Ensure Docker networks exist."""
        for network_name in networks:
            try:
                network = self.docker_client.networks.get(network_name)
                result.logs.append(f"Network found: {network_name}")
            except docker.errors.NotFound:
                # Create network
                try:
                    network = self.docker_client.networks.create(
                        name=network_name,
                        driver='bridge',
                        labels={'snash.managed': 'true'}
                    )
                    result.networks_created.append(network_name)
                    self.managed_networks[network_name] = network
                    self.stats['networks_created'] += 1
                    result.logs.append(f"Network created: {network_name}")
                    
                    if self.metrics_collector:
                        self.metrics_collector.increment_counter('docker.networks.created')
                        
                except docker.errors.APIError as e:
                    raise Exception(f"Failed to create network {network_name}: {e}")
    
    async def _ensure_volumes_exist(self, volumes: Dict[str, str], result: DockerDeploymentResult):
        """Ensure Docker volumes exist for named volumes."""
        for host_path, container_path in volumes.items():
            # Check if this is a named volume (not a bind mount)
            if not host_path.startswith('/') and not host_path.startswith('./'):
                try:
                    volume = self.docker_client.volumes.get(host_path)
                    result.logs.append(f"Volume found: {host_path}")
                except docker.errors.NotFound:
                    # Create volume
                    try:
                        volume = self.docker_client.volumes.create(
                            name=host_path,
                            labels={'snash.managed': 'true'}
                        )
                        result.volumes_created.append(host_path)
                        self.managed_volumes[host_path] = volume
                        self.stats['volumes_created'] += 1
                        result.logs.append(f"Volume created: {host_path}")
                        
                        if self.metrics_collector:
                            self.metrics_collector.increment_counter('docker.volumes.created')
                            
                    except docker.errors.APIError as e:
                        raise Exception(f"Failed to create volume {host_path}: {e}")
    
    async def _deploy_simple(self, container: DockerContainer, result: DockerDeploymentResult):
        """Deploy container using simple strategy."""
        # Stop and remove existing container if it exists
        await self._stop_and_remove_container(container.name)
        
        # Create and start new container
        await self._create_and_start_container(container, result)
    
    async def _deploy_rolling_update(self, container: DockerContainer, result: DockerDeploymentResult):
        """Deploy container using rolling update strategy."""
        # For single container, rolling update is same as simple deployment
        # In a real scenario, this would handle multiple replicas
        await self._deploy_simple(container, result)
    
    async def _deploy_blue_green(self, container: DockerContainer, result: DockerDeploymentResult):
        """Deploy container using blue-green strategy."""
        # Create green container with different name
        green_container = container
        green_container.name = f"{container.name}-green"
        
        # Deploy green container
        await self._create_and_start_container(green_container, result)
        
        # Wait for health check
        if await self._wait_for_container_health(green_container.name):
            # Stop blue container
            await self._stop_and_remove_container(container.name)
            
            # Rename green to blue
            try:
                green_container_obj = self.docker_client.containers.get(green_container.name)
                green_container_obj.rename(container.name)
                result.logs.append(f"Container renamed: {green_container.name} -> {container.name}")
            except docker.errors.APIError as e:
                result.logs.append(f"Failed to rename container: {e}")
        else:
            # Remove failed green container
            await self._stop_and_remove_container(green_container.name)
            raise Exception("Green container failed health checks")
    
    async def _deploy_recreate(self, container: DockerContainer, result: DockerDeploymentResult):
        """Deploy container using recreate strategy."""
        # Same as simple deployment for single container
        await self._deploy_simple(container, result)
    
    async def _create_and_start_container(self, container: DockerContainer, result: DockerDeploymentResult):
        """Create and start a Docker container."""
        try:
            # Prepare container configuration
            container_config = self._build_container_config(container)
            
            # Create container
            docker_container = self.docker_client.containers.create(
                image=container.image.full_name,
                name=container.name,
                **container_config
            )
            
            result.containers_created.append(container.name)
            result.logs.append(f"Container created: {container.name}")
            
            # Start container
            docker_container.start()
            result.containers_started.append(container.name)
            result.logs.append(f"Container started: {container.name}")
            
            # Store reference
            self.active_containers[container.name] = docker_container
            
        except docker.errors.APIError as e:
            result.containers_failed.append(container.name)
            raise Exception(f"Failed to create/start container {container.name}: {e}")
    
    def _build_container_config(self, container: DockerContainer) -> Dict[str, Any]:
        """Build Docker container configuration dictionary."""
        config = {
            'labels': container.labels,
            'environment': container.environment,
            'detach': True
        }
        
        # Command and entrypoint
        if container.command:
            config['command'] = container.command
        if container.entrypoint:
            config['entrypoint'] = container.entrypoint
        
        # Port mappings
        if container.ports:
            config['ports'] = container.ports
        
        # Volume mappings
        if container.volumes:
            config['volumes'] = container.volumes
        
        # Network configuration
        if container.network_mode != NetworkMode.BRIDGE:
            config['network_mode'] = container.network_mode.value
        
        # Resource limits
        if container.memory_limit:
            config['mem_limit'] = container.memory_limit
        if container.cpu_limit:
            config['cpu_quota'] = int(container.cpu_limit * 100000)  # Convert to CPU quota
        
        # Restart policy
        restart_policy = {'Name': container.restart_policy.value}
        if container.restart_policy == RestartPolicy.ON_FAILURE:
            restart_policy['MaximumRetryCount'] = container.max_restart_count
        config['restart_policy'] = restart_policy
        
        # Health check
        if container.health_check:
            config['healthcheck'] = container.health_check
        
        # Security options
        if container.privileged:
            config['privileged'] = True
        if container.user:
            config['user'] = container.user
        if container.security_opt:
            config['security_opt'] = container.security_opt
        if container.cap_add:
            config['cap_add'] = container.cap_add
        if container.cap_drop:
            config['cap_drop'] = container.cap_drop
        
        # Other options
        if container.working_dir:
            config['working_dir'] = container.working_dir
        if container.hostname:
            config['hostname'] = container.hostname
        if container.extra_hosts:
            config['extra_hosts'] = container.extra_hosts
        if container.dns:
            config['dns'] = container.dns
        if container.devices:
            config['devices'] = container.devices
        if container.ulimits:
            config['ulimits'] = container.ulimits
        
        # Logging
        if container.log_driver:
            config['log_config'] = {
                'type': container.log_driver,
                'config': container.log_options
            }
        
        return config
    
    async def _stop_and_remove_container(self, container_name: str):
        """Stop and remove a container if it exists."""
        try:
            container = self.docker_client.containers.get(container_name)
            
            # Stop container
            if container.status == 'running':
                container.stop(timeout=30)
            
            # Remove container
            container.remove(force=True)
            
            # Remove from active containers
            if container_name in self.active_containers:
                del self.active_containers[container_name]
                
        except docker.errors.NotFound:
            # Container doesn't exist, which is fine
            pass
        except docker.errors.APIError as e:
            logger.warning(f"Failed to stop/remove container {container_name}: {e}")
    
    async def _wait_for_container_health(self, container_name: str, timeout: int = 60) -> bool:
        """Wait for container to become healthy."""
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < timeout:
            try:
                container = self.docker_client.containers.get(container_name)
                
                # Check if container is running
                if container.status != 'running':
                    return False
                
                # Check health status if health check is configured
                health_status = container.attrs.get('State', {}).get('Health', {}).get('Status')
                if health_status:
                    if health_status == 'healthy':
                        return True
                    elif health_status == 'unhealthy':
                        return False
                else:
                    # No health check configured, assume healthy if running
                    return True
                
                await asyncio.sleep(5)
                
            except docker.errors.NotFound:
                return False
            except Exception as e:
                logger.warning(f"Error checking container health {container_name}: {e}")
                return False
        
        return False
    
    # Docker Compose methods
    
    async def deploy_compose(self, compose_config: DockerComposeConfig, project_name: str) -> DockerDeploymentResult:
        """Deploy using Docker Compose."""
        result = DockerDeploymentResult(success=False)
        start_time = datetime.utcnow()
        
        try:
            # Generate docker-compose.yml
            compose_file = await self._generate_compose_file(compose_config)
            
            # Deploy using docker-compose
            await self._run_compose_command(['up', '-d'], compose_file, project_name, result)
            
            result.success = True
            result.deployment_time = datetime.utcnow() - start_time
            
        except Exception as e:
            result.success = False
            result.error_message = str(e)
            result.logs.append(f"Compose deployment failed: {e}")
        
        return result
    
    async def _generate_compose_file(self, compose_config: DockerComposeConfig) -> str:
        """Generate docker-compose.yml file from configuration."""
        compose_dict = {
            'version': compose_config.version,
            'services': {},
            'networks': {},
            'volumes': {}
        }
        
        # Add services
        for service_name, service in compose_config.services.items():
            compose_dict['services'][service_name] = self._container_to_compose_service(service.container)
        
        # Add networks
        for network_name, network in compose_config.networks.items():
            compose_dict['networks'][network_name] = self._network_to_compose_network(network)
        
        # Add volumes
        for volume_name, volume in compose_config.volumes.items():
            compose_dict['volumes'][volume_name] = self._volume_to_compose_volume(volume)
        
        # Write to temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as f:
            yaml.dump(compose_dict, f, default_flow_style=False)
            return f.name
    
    def _container_to_compose_service(self, container: DockerContainer) -> Dict[str, Any]:
        """Convert DockerContainer to Docker Compose service definition."""
        service = {
            'image': container.image.full_name,
            'container_name': container.name
        }
        
        if container.command:
            service['command'] = container.command
        if container.entrypoint:
            service['entrypoint'] = container.entrypoint
        if container.environment:
            service['environment'] = container.environment
        if container.ports:
            service['ports'] = [f"{host}:{container}" for container, host in container.ports.items()]
        if container.volumes:
            service['volumes'] = [f"{host}:{container}" for host, container in container.volumes.items()]
        if container.networks:
            service['networks'] = container.networks
        if container.depends_on:
            service['depends_on'] = container.depends_on
        if container.labels:
            service['labels'] = container.labels
        
        # Resource limits
        if container.memory_limit or container.cpu_limit:
            deploy = service.setdefault('deploy', {})
            resources = deploy.setdefault('resources', {})
            limits = resources.setdefault('limits', {})
            
            if container.memory_limit:
                limits['memory'] = container.memory_limit
            if container.cpu_limit:
                limits['cpus'] = str(container.cpu_limit)
        
        # Restart policy
        if container.restart_policy != RestartPolicy.UNLESS_STOPPED:
            service['restart'] = container.restart_policy.value
        
        # Health check
        if container.health_check:
            service['healthcheck'] = container.health_check
        
        return service
    
    def _network_to_compose_network(self, network: DockerNetwork) -> Dict[str, Any]:
        """Convert DockerNetwork to Docker Compose network definition."""
        network_def = {
            'driver': network.driver
        }
        
        if network.options:
            network_def['driver_opts'] = network.options
        if network.ipam:
            network_def['ipam'] = network.ipam
        if network.labels:
            network_def['labels'] = network.labels
        if network.enable_ipv6:
            network_def['enable_ipv6'] = True
        if network.internal:
            network_def['internal'] = True
        if not network.attachable:
            network_def['attachable'] = False
        
        return network_def
    
    def _volume_to_compose_volume(self, volume: DockerVolume) -> Dict[str, Any]:
        """Convert DockerVolume to Docker Compose volume definition."""
        volume_def = {
            'driver': volume.driver
        }
        
        if volume.driver_opts:
            volume_def['driver_opts'] = volume.driver_opts
        if volume.labels:
            volume_def['labels'] = volume.labels
        
        return volume_def
    
    async def _run_compose_command(self, command: List[str], compose_file: str, project_name: str, result: DockerDeploymentResult):
        """Run docker-compose command."""
        cmd = ['docker-compose', '-f', compose_file, '-p', project_name] + command
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                result.logs.append(f"Compose command succeeded: {' '.join(command)}")
                if stdout:
                    result.logs.extend(stdout.decode().split('\n'))
            else:
                error_msg = f"Compose command failed: {' '.join(command)} (exit code: {process.returncode})"
                if stderr:
                    error_msg += f"\n{stderr.decode()}"
                raise Exception(error_msg)
                
        except Exception as e:
            raise Exception(f"Failed to run compose command: {e}")
        finally:
            # Clean up temporary compose file
            try:
                Path(compose_file).unlink()
            except Exception:
                pass
    
    # Management methods
    
    async def stop_service(self, service_name: str, namespace: str = 'default'):
        """Stop a service."""
        container_name = f"{namespace}-{service_name}"
        await self._stop_and_remove_container(container_name)
    
    async def scale_service(self, service_name: str, namespace: str, replicas: int):
        """Scale a service (placeholder for multi-container scaling)."""
        # For single container deployment, scaling means recreating with different resource allocation
        # In a real orchestration system, this would manage multiple container instances
        logger.info(f"Scaling service {service_name} to {replicas} replicas")
    
    async def cancel_deployment(self, deployment_id: str):
        """Cancel a deployment."""
        # Stop all containers related to this deployment
        containers_to_stop = [
            name for name in self.active_containers.keys()
            if deployment_id in name
        ]
        
        for container_name in containers_to_stop:
            await self._stop_and_remove_container(container_name)
    
    async def rollback_deployment(self, deployment_id: str, namespace: str):
        """Rollback a deployment."""
        # This would involve restoring previous container versions
        # For now, just log the action
        logger.info(f"Rolling back deployment {deployment_id} in namespace {namespace}")
    
    def get_container_logs(self, container_name: str, lines: int = 100) -> List[str]:
        """Get container logs."""
        try:
            container = self.docker_client.containers.get(container_name)
            logs = container.logs(tail=lines, timestamps=True).decode('utf-8')
            return logs.split('\n')
        except docker.errors.NotFound:
            return [f"Container not found: {container_name}"]
        except Exception as e:
            return [f"Error retrieving logs: {e}"]
    
    def get_container_stats(self, container_name: str) -> Dict[str, Any]:
        """Get container statistics."""
        try:
            container = self.docker_client.containers.get(container_name)
            stats = container.stats(stream=False)
            return stats
        except docker.errors.NotFound:
            return {'error': f"Container not found: {container_name}"}
        except Exception as e:
            return {'error': f"Error retrieving stats: {e}"}
    
    def list_containers(self, namespace: Optional[str] = None) -> List[Dict[str, Any]]:
        """List containers, optionally filtered by namespace."""
        try:
            filters = {}
            if namespace:
                filters['label'] = f'snash.namespace={namespace}'
            
            containers = self.docker_client.containers.list(all=True, filters=filters)
            
            return [
                {
                    'name': container.name,
                    'image': container.image.tags[0] if container.image.tags else 'unknown',
                    'status': container.status,
                    'created': container.attrs['Created'],
                    'labels': container.labels
                }
                for container in containers
            ]
        except Exception as e:
            logger.error(f"Error listing containers: {e}")
            return []
    
    def cleanup_resources(self, namespace: Optional[str] = None):
        """Clean up Docker resources."""
        try:
            # Remove stopped containers
            filters = {'status': 'exited'}
            if namespace:
                filters['label'] = f'snash.namespace={namespace}'
            
            containers = self.docker_client.containers.list(all=True, filters=filters)
            for container in containers:
                container.remove()
            
            # Remove unused images
            self.docker_client.images.prune()
            
            # Remove unused networks
            self.docker_client.networks.prune()
            
            # Remove unused volumes
            self.docker_client.volumes.prune()
            
            logger.info("Docker resources cleaned up")
            
        except Exception as e:
            logger.error(f"Error cleaning up Docker resources: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get Docker manager statistics."""
        return {
            **self.stats,
            'active_containers': len(self.active_containers),
            'managed_networks': len(self.managed_networks),
            'managed_volumes': len(self.managed_volumes)
        }
    
    async def export_deployment_data(self, format_type: str = 'json') -> str:
        """Export Docker deployment data."""
        try:
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'statistics': self.get_statistics(),
                'active_containers': [
                    {
                        'name': name,
                        'status': container.status,
                        'image': container.image.tags[0] if container.image.tags else 'unknown'
                    }
                    for name, container in self.active_containers.items()
                ],
                'managed_networks': list(self.managed_networks.keys()),
                'managed_volumes': list(self.managed_volumes.keys())
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting Docker deployment data: {e}")
            return json.dumps({'error': str(e)}, indent=2)