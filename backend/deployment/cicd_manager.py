#!/usr/bin/env python3
"""CI/CD Pipeline Manager for Connect by Snash Framework.

This module provides comprehensive CI/CD pipeline management capabilities
including automated testing, building, deployment, and monitoring across
multiple platforms and environments.
"""

import asyncio
import json
import yaml
import subprocess
import tempfile
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import os
from collections import defaultdict
import hashlib
import base64
import re
from concurrent.futures import ThreadPoolExecutor

# Internal imports
from .deployment_manager import DeploymentManager, DeploymentConfig, Environment
from .docker_manager import DockerManager
from .kubernetes_manager import KubernetesManager
from .cloud_manager import CloudManager
from .infrastructure_manager import InfrastructureManager
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..utils.logger import get_logger

logger = get_logger(__name__)


class PipelineStatus(Enum):
    """Pipeline execution status."""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


class PipelineStageType(Enum):
    """Pipeline stage types."""
    BUILD = "build"
    TEST = "test"
    SECURITY_SCAN = "security_scan"
    QUALITY_CHECK = "quality_check"
    PACKAGE = "package"
    DEPLOY = "deploy"
    SMOKE_TEST = "smoke_test"
    INTEGRATION_TEST = "integration_test"
    PERFORMANCE_TEST = "performance_test"
    ROLLBACK = "rollback"
    NOTIFICATION = "notification"
    CLEANUP = "cleanup"
    CUSTOM = "custom"


class TriggerType(Enum):
    """Pipeline trigger types."""
    PUSH = "push"
    PULL_REQUEST = "pull_request"
    SCHEDULE = "schedule"
    MANUAL = "manual"
    WEBHOOK = "webhook"
    TAG = "tag"
    RELEASE = "release"
    API = "api"


class PipelinePlatform(Enum):
    """CI/CD platforms."""
    GITHUB_ACTIONS = "github_actions"
    GITLAB_CI = "gitlab_ci"
    JENKINS = "jenkins"
    AZURE_DEVOPS = "azure_devops"
    CIRCLECI = "circleci"
    TRAVIS_CI = "travis_ci"
    BUILDKITE = "buildkite"
    TEAMCITY = "teamcity"
    BAMBOO = "bamboo"
    CUSTOM = "custom"


@dataclass
class PipelineStage:
    """Pipeline stage definition."""
    name: str
    stage_type: PipelineStageType
    commands: List[str] = field(default_factory=list)
    script: Optional[str] = None
    docker_image: Optional[str] = None
    environment: Dict[str, str] = field(default_factory=dict)
    artifacts: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    conditions: Dict[str, Any] = field(default_factory=dict)
    timeout: int = 3600  # seconds
    retry_count: int = 0
    allow_failure: bool = False
    parallel: bool = False
    cache: Dict[str, Any] = field(default_factory=dict)
    secrets: List[str] = field(default_factory=list)
    variables: Dict[str, str] = field(default_factory=dict)
    when: str = "on_success"  # on_success, on_failure, always, manual


@dataclass
class PipelineTrigger:
    """Pipeline trigger configuration."""
    trigger_type: TriggerType
    branches: List[str] = field(default_factory=lambda: ["main", "master"])
    tags: List[str] = field(default_factory=list)
    paths: List[str] = field(default_factory=list)
    schedule: Optional[str] = None  # cron expression
    webhook_url: Optional[str] = None
    conditions: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineConfig:
    """Pipeline configuration."""
    name: str
    platform: PipelinePlatform
    repository: str
    branch: str = "main"
    stages: List[PipelineStage] = field(default_factory=list)
    triggers: List[PipelineTrigger] = field(default_factory=list)
    environment: Environment = Environment.DEVELOPMENT
    variables: Dict[str, str] = field(default_factory=dict)
    secrets: Dict[str, str] = field(default_factory=dict)
    notifications: Dict[str, Any] = field(default_factory=dict)
    concurrency: Dict[str, Any] = field(default_factory=dict)
    timeout: int = 7200  # seconds
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    approval_required: bool = False
    auto_cancel: bool = True
    matrix: Dict[str, List[str]] = field(default_factory=dict)
    services: List[Dict[str, Any]] = field(default_factory=list)
    cache_policy: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineExecution:
    """Pipeline execution instance."""
    id: str
    pipeline_name: str
    status: PipelineStatus
    trigger: PipelineTrigger
    commit_sha: str
    branch: str
    author: str
    message: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration: Optional[timedelta] = None
    stages_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    artifacts: List[str] = field(default_factory=list)
    logs: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    environment_url: Optional[str] = None
    deployment_id: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineTemplate:
    """Pipeline template for reusability."""
    name: str
    description: str
    platform: PipelinePlatform
    template_content: str
    variables: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    version: str = "1.0.0"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CICDManager:
    """Comprehensive CI/CD pipeline management system."""
    
    def __init__(self,
                 working_directory: str,
                 deployment_manager: Optional[DeploymentManager] = None,
                 docker_manager: Optional[DockerManager] = None,
                 kubernetes_manager: Optional[KubernetesManager] = None,
                 cloud_manager: Optional[CloudManager] = None,
                 infrastructure_manager: Optional[InfrastructureManager] = None,
                 metrics_collector: Optional[MetricsCollector] = None,
                 max_concurrent_pipelines: int = 5):
        """Initialize CI/CD manager.
        
        Args:
            working_directory: Base directory for pipeline files
            deployment_manager: Deployment manager instance
            docker_manager: Docker manager instance
            kubernetes_manager: Kubernetes manager instance
            cloud_manager: Cloud manager instance
            infrastructure_manager: Infrastructure manager instance
            metrics_collector: Metrics collector instance
            max_concurrent_pipelines: Maximum concurrent pipeline executions
        """
        self.working_directory = Path(working_directory)
        self.deployment_manager = deployment_manager
        self.docker_manager = docker_manager
        self.kubernetes_manager = kubernetes_manager
        self.cloud_manager = cloud_manager
        self.infrastructure_manager = infrastructure_manager
        self.metrics_collector = metrics_collector
        self.max_concurrent_pipelines = max_concurrent_pipelines
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Pipeline state
        self.pipelines: Dict[str, PipelineConfig] = {}
        self.templates: Dict[str, PipelineTemplate] = {}
        self.executions: Dict[str, PipelineExecution] = {}
        self.active_executions: Dict[str, asyncio.Task] = {}
        self.execution_queue: asyncio.Queue = asyncio.Queue()
        
        # Platform handlers
        self.platform_handlers = {
            PipelinePlatform.GITHUB_ACTIONS: self._handle_github_actions,
            PipelinePlatform.GITLAB_CI: self._handle_gitlab_ci,
            PipelinePlatform.JENKINS: self._handle_jenkins,
            PipelinePlatform.AZURE_DEVOPS: self._handle_azure_devops,
            PipelinePlatform.CIRCLECI: self._handle_circleci,
            PipelinePlatform.CUSTOM: self._handle_custom_pipeline
        }
        
        # Stage handlers
        self.stage_handlers = {
            PipelineStageType.BUILD: self._handle_build_stage,
            PipelineStageType.TEST: self._handle_test_stage,
            PipelineStageType.SECURITY_SCAN: self._handle_security_scan_stage,
            PipelineStageType.QUALITY_CHECK: self._handle_quality_check_stage,
            PipelineStageType.PACKAGE: self._handle_package_stage,
            PipelineStageType.DEPLOY: self._handle_deploy_stage,
            PipelineStageType.SMOKE_TEST: self._handle_smoke_test_stage,
            PipelineStageType.INTEGRATION_TEST: self._handle_integration_test_stage,
            PipelineStageType.PERFORMANCE_TEST: self._handle_performance_test_stage,
            PipelineStageType.ROLLBACK: self._handle_rollback_stage,
            PipelineStageType.NOTIFICATION: self._handle_notification_stage,
            PipelineStageType.CLEANUP: self._handle_cleanup_stage,
            PipelineStageType.CUSTOM: self._handle_custom_stage
        }
        
        # Statistics
        self.stats = {
            'pipelines_created': 0,
            'pipelines_executed': 0,
            'pipelines_succeeded': 0,
            'pipelines_failed': 0,
            'total_execution_time': 0,
            'average_execution_time': 0,
            'stages_executed': 0,
            'deployments_triggered': 0,
            'platforms_used': set()
        }
        
        # Start pipeline processor
        self._processor_task = None
        
        logger.info(f"CICDManager initialized with max concurrent pipelines: {max_concurrent_pipelines}")
    
    async def start(self):
        """Start CI/CD manager."""
        if self._processor_task is None:
            self._processor_task = asyncio.create_task(self._process_pipeline_queue())
            logger.info("CI/CD pipeline processor started")
    
    async def stop(self):
        """Stop CI/CD manager."""
        if self._processor_task:
            self._processor_task.cancel()
            try:
                await self._processor_task
            except asyncio.CancelledError:
                pass
            self._processor_task = None
        
        # Cancel active executions
        for task in self.active_executions.values():
            task.cancel()
        
        if self.active_executions:
            await asyncio.gather(*self.active_executions.values(), return_exceptions=True)
        
        logger.info("CI/CD manager stopped")
    
    async def create_pipeline(self, config: PipelineConfig) -> bool:
        """Create CI/CD pipeline.
        
        Args:
            config: Pipeline configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating CI/CD pipeline: {config.name}")
        
        try:
            # Validate pipeline configuration
            validation_result = await self.validate_pipeline_config(config)
            if not validation_result['valid']:
                raise Exception(f"Pipeline validation failed: {validation_result['errors']}")
            
            # Create pipeline directory
            pipeline_dir = self.working_directory / config.name
            pipeline_dir.mkdir(parents=True, exist_ok=True)
            
            # Generate platform-specific pipeline files
            handler = self.platform_handlers.get(config.platform)
            if handler:
                await handler(config, str(pipeline_dir), 'create')
            
            # Store pipeline configuration
            self.pipelines[config.name] = config
            
            # Update statistics
            self.stats['pipelines_created'] += 1
            self.stats['platforms_used'].add(config.platform.value)
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'cicd.pipelines.{config.platform.value}.created')
            
            logger.info(f"CI/CD pipeline created: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create CI/CD pipeline {config.name}: {e}")
            return False
    
    async def validate_pipeline_config(self, config: PipelineConfig) -> Dict[str, Any]:
        """Validate pipeline configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not config.name:
            errors.append("Pipeline name is required")
        
        if not config.platform:
            errors.append("Pipeline platform is required")
        
        if not config.repository:
            errors.append("Repository is required")
        
        if not config.stages:
            warnings.append("No stages defined")
        
        # Stage validation
        stage_names = set()
        for stage in config.stages:
            if not stage.name:
                errors.append("Stage name is required")
            
            if stage.name in stage_names:
                errors.append(f"Duplicate stage name: {stage.name}")
            stage_names.add(stage.name)
            
            if not stage.commands and not stage.script:
                errors.append(f"Stage {stage.name} must have commands or script")
            
            # Validate dependencies
            for dep in stage.dependencies:
                if dep not in stage_names and dep not in [s.name for s in config.stages]:
                    errors.append(f"Stage {stage.name} depends on non-existent stage: {dep}")
        
        # Trigger validation
        if not config.triggers:
            warnings.append("No triggers defined")
        
        for trigger in config.triggers:
            if trigger.trigger_type == TriggerType.SCHEDULE and not trigger.schedule:
                errors.append("Schedule trigger requires cron expression")
            
            if trigger.trigger_type == TriggerType.WEBHOOK and not trigger.webhook_url:
                errors.append("Webhook trigger requires URL")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def execute_pipeline(self,
                             pipeline_name: str,
                             trigger: PipelineTrigger,
                             commit_sha: str,
                             branch: str,
                             author: str,
                             message: str) -> str:
        """Execute CI/CD pipeline.
        
        Args:
            pipeline_name: Name of the pipeline
            trigger: Trigger that initiated the pipeline
            commit_sha: Git commit SHA
            branch: Git branch
            author: Commit author
            message: Commit message
            
        Returns:
            str: Execution ID
        """
        if pipeline_name not in self.pipelines:
            raise Exception(f"Pipeline not found: {pipeline_name}")
        
        # Generate execution ID
        execution_id = f"{pipeline_name}-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}-{commit_sha[:8]}"
        
        # Create execution instance
        execution = PipelineExecution(
            id=execution_id,
            pipeline_name=pipeline_name,
            status=PipelineStatus.QUEUED,
            trigger=trigger,
            commit_sha=commit_sha,
            branch=branch,
            author=author,
            message=message
        )
        
        # Store execution
        self.executions[execution_id] = execution
        
        # Queue execution
        await self.execution_queue.put(execution_id)
        
        logger.info(f"Pipeline execution queued: {execution_id}")
        return execution_id
    
    async def _process_pipeline_queue(self):
        """Process pipeline execution queue."""
        while True:
            try:
                # Wait for execution
                execution_id = await self.execution_queue.get()
                
                # Check if we can start new execution
                if len(self.active_executions) >= self.max_concurrent_pipelines:
                    # Put back in queue and wait
                    await self.execution_queue.put(execution_id)
                    await asyncio.sleep(5)
                    continue
                
                # Start execution
                task = asyncio.create_task(self._execute_pipeline_async(execution_id))
                self.active_executions[execution_id] = task
                
                # Clean up completed tasks
                completed_tasks = []
                for exec_id, task in self.active_executions.items():
                    if task.done():
                        completed_tasks.append(exec_id)
                
                for exec_id in completed_tasks:
                    del self.active_executions[exec_id]
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in pipeline queue processor: {e}")
                await asyncio.sleep(1)
    
    async def _execute_pipeline_async(self, execution_id: str):
        """Execute pipeline asynchronously."""
        execution = self.executions[execution_id]
        pipeline = self.pipelines[execution.pipeline_name]
        
        logger.info(f"Starting pipeline execution: {execution_id}")
        
        try:
            # Update execution status
            execution.status = PipelineStatus.RUNNING
            execution.started_at = datetime.utcnow()
            
            # Create execution workspace
            workspace_dir = self.working_directory / "executions" / execution_id
            workspace_dir.mkdir(parents=True, exist_ok=True)
            
            # Clone repository (simplified - in production you'd use git)
            execution.logs.append(f"Cloning repository: {pipeline.repository}")
            
            # Execute stages
            for stage in pipeline.stages:
                # Check if stage should be executed
                if not await self._should_execute_stage(stage, execution, pipeline):
                    execution.logs.append(f"Skipping stage: {stage.name}")
                    execution.stages_results[stage.name] = {
                        'status': PipelineStatus.SKIPPED.value,
                        'duration': 0,
                        'logs': []
                    }
                    continue
                
                # Wait for dependencies
                await self._wait_for_stage_dependencies(stage, execution)
                
                # Execute stage
                stage_result = await self._execute_stage(stage, execution, pipeline, str(workspace_dir))
                execution.stages_results[stage.name] = stage_result
                
                # Check if stage failed and should stop pipeline
                if (stage_result['status'] == PipelineStatus.FAILED.value and 
                    not stage.allow_failure):
                    execution.status = PipelineStatus.FAILED
                    execution.error_message = f"Stage {stage.name} failed"
                    break
            
            # Determine final status
            if execution.status == PipelineStatus.RUNNING:
                failed_stages = [name for name, result in execution.stages_results.items() 
                               if result['status'] == PipelineStatus.FAILED.value]
                
                if failed_stages:
                    # Check if all failed stages allow failure
                    critical_failures = []
                    for stage_name in failed_stages:
                        stage = next((s for s in pipeline.stages if s.name == stage_name), None)
                        if stage and not stage.allow_failure:
                            critical_failures.append(stage_name)
                    
                    if critical_failures:
                        execution.status = PipelineStatus.FAILED
                        execution.error_message = f"Critical stages failed: {', '.join(critical_failures)}"
                    else:
                        execution.status = PipelineStatus.SUCCESS
                else:
                    execution.status = PipelineStatus.SUCCESS
            
            # Calculate duration
            execution.finished_at = datetime.utcnow()
            execution.duration = execution.finished_at - execution.started_at
            
            # Update statistics
            self.stats['pipelines_executed'] += 1
            if execution.status == PipelineStatus.SUCCESS:
                self.stats['pipelines_succeeded'] += 1
            else:
                self.stats['pipelines_failed'] += 1
            
            self.stats['total_execution_time'] += execution.duration.total_seconds()
            self.stats['average_execution_time'] = (
                self.stats['total_execution_time'] / self.stats['pipelines_executed']
            )
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'cicd.executions.{execution.status.value}')
                self.metrics_collector.record_histogram(
                    'cicd.execution.duration',
                    execution.duration.total_seconds()
                )
            
            # Send notifications
            await self._send_pipeline_notifications(execution, pipeline)
            
            # Cleanup workspace if configured
            if pipeline.concurrency.get('cleanup_workspace', True):
                shutil.rmtree(workspace_dir, ignore_errors=True)
            
            logger.info(f"Pipeline execution completed: {execution_id} - {execution.status.value}")
            
        except Exception as e:
            logger.error(f"Pipeline execution failed: {execution_id} - {e}")
            execution.status = PipelineStatus.FAILED
            execution.error_message = str(e)
            execution.finished_at = datetime.utcnow()
            if execution.started_at:
                execution.duration = execution.finished_at - execution.started_at
            
            # Update statistics
            self.stats['pipelines_failed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter('cicd.executions.failed')
    
    async def _should_execute_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig) -> bool:
        """Check if stage should be executed based on conditions."""
        # Check when condition
        if stage.when == "manual":
            return False  # Manual stages require explicit trigger
        
        if stage.when == "on_failure":
            # Check if any previous stage failed
            failed_stages = [name for name, result in execution.stages_results.items() 
                           if result['status'] == PipelineStatus.FAILED.value]
            return len(failed_stages) > 0
        
        if stage.when == "on_success":
            # Check if all previous stages succeeded
            failed_stages = [name for name, result in execution.stages_results.items() 
                           if result['status'] == PipelineStatus.FAILED.value]
            return len(failed_stages) == 0
        
        # Check custom conditions
        for condition_key, condition_value in stage.conditions.items():
            if condition_key == "branch":
                if isinstance(condition_value, list):
                    if execution.branch not in condition_value:
                        return False
                elif execution.branch != condition_value:
                    return False
            
            elif condition_key == "environment":
                if pipeline.environment.value != condition_value:
                    return False
            
            elif condition_key == "files_changed":
                # In production, you'd check git diff
                pass
        
        return True
    
    async def _wait_for_stage_dependencies(self, stage: PipelineStage, execution: PipelineExecution):
        """Wait for stage dependencies to complete."""
        if not stage.dependencies:
            return
        
        max_wait_time = 3600  # 1 hour
        start_time = datetime.utcnow()
        
        while (datetime.utcnow() - start_time).total_seconds() < max_wait_time:
            all_deps_completed = True
            
            for dep_name in stage.dependencies:
                if dep_name not in execution.stages_results:
                    all_deps_completed = False
                    break
                
                dep_status = execution.stages_results[dep_name]['status']
                if dep_status not in [PipelineStatus.SUCCESS.value, PipelineStatus.FAILED.value, PipelineStatus.SKIPPED.value]:
                    all_deps_completed = False
                    break
            
            if all_deps_completed:
                return
            
            await asyncio.sleep(5)
        
        raise Exception(f"Timeout waiting for dependencies of stage: {stage.name}")
    
    async def _execute_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str) -> Dict[str, Any]:
        """Execute pipeline stage."""
        logger.info(f"Executing stage: {stage.name} for pipeline: {execution.pipeline_name}")
        
        stage_start_time = datetime.utcnow()
        stage_logs = []
        
        try:
            # Get stage handler
            handler = self.stage_handlers.get(stage.stage_type, self._handle_custom_stage)
            
            # Execute stage with timeout
            stage_result = await asyncio.wait_for(
                handler(stage, execution, pipeline, workspace_dir, stage_logs),
                timeout=stage.timeout
            )
            
            stage_duration = (datetime.utcnow() - stage_start_time).total_seconds()
            
            # Update statistics
            self.stats['stages_executed'] += 1
            
            return {
                'status': PipelineStatus.SUCCESS.value if stage_result else PipelineStatus.FAILED.value,
                'duration': stage_duration,
                'logs': stage_logs,
                'artifacts': stage.artifacts,
                'result': stage_result
            }
            
        except asyncio.TimeoutError:
            logger.error(f"Stage {stage.name} timed out after {stage.timeout} seconds")
            stage_duration = (datetime.utcnow() - stage_start_time).total_seconds()
            
            return {
                'status': PipelineStatus.TIMEOUT.value,
                'duration': stage_duration,
                'logs': stage_logs + [f"Stage timed out after {stage.timeout} seconds"],
                'artifacts': [],
                'error': "Timeout"
            }
            
        except Exception as e:
            logger.error(f"Stage {stage.name} failed: {e}")
            stage_duration = (datetime.utcnow() - stage_start_time).total_seconds()
            
            return {
                'status': PipelineStatus.FAILED.value,
                'duration': stage_duration,
                'logs': stage_logs + [f"Stage failed: {str(e)}"],
                'artifacts': [],
                'error': str(e)
            }
    
    async def _handle_build_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle build stage."""
        logs.append("Starting build stage")
        
        # Execute build commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Build command failed: {command}")
                return False
        
        # Execute build script if provided
        if stage.script:
            logs.append("Executing build script")
            result = await self._run_script(stage.script, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append("Build script failed")
                return False
        
        logs.append("Build stage completed successfully")
        return True
    
    async def _handle_test_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle test stage."""
        logs.append("Starting test stage")
        
        # Execute test commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Test command failed: {command}")
                return False
        
        logs.append("Test stage completed successfully")
        return True
    
    async def _handle_security_scan_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle security scan stage."""
        logs.append("Starting security scan stage")
        
        # Run security scans
        security_tools = [
            "bandit -r . -f json",  # Python security linter
            "safety check --json",  # Python dependency vulnerability scanner
            "semgrep --config=auto --json",  # Static analysis security scanner
        ]
        
        for tool_command in security_tools:
            logs.append(f"Running security tool: {tool_command}")
            result = await self._run_command(tool_command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            # Security tools may return non-zero for findings, check output
            if "error" in result.get('output', '').lower():
                logs.append(f"Security scan found issues: {tool_command}")
                # Don't fail immediately, continue with other scans
        
        logs.append("Security scan stage completed")
        return True
    
    async def _handle_quality_check_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle quality check stage."""
        logs.append("Starting quality check stage")
        
        # Run quality checks
        quality_tools = [
            "flake8 .",  # Python linter
            "pylint .",  # Python static analysis
            "mypy .",   # Python type checker
            "black --check .",  # Python code formatter check
        ]
        
        for tool_command in quality_tools:
            logs.append(f"Running quality tool: {tool_command}")
            result = await self._run_command(tool_command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Quality check failed: {tool_command}")
                # Continue with other checks but note failure
        
        logs.append("Quality check stage completed")
        return True
    
    async def _handle_package_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle package stage."""
        logs.append("Starting package stage")
        
        # Build Docker image if configured
        if stage.docker_image or "docker" in stage.commands[0] if stage.commands else False:
            if self.docker_manager:
                logs.append("Building Docker image")
                # Docker build logic would go here
            else:
                logs.append("Docker manager not available")
        
        # Execute package commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Package command failed: {command}")
                return False
        
        logs.append("Package stage completed successfully")
        return True
    
    async def _handle_deploy_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle deploy stage."""
        logs.append("Starting deploy stage")
        
        # Trigger deployment using deployment manager
        if self.deployment_manager:
            logs.append("Triggering deployment")
            
            # Create deployment configuration from stage
            deployment_config = DeploymentConfig(
                service_name=f"{pipeline.name}-{execution.branch}",
                image=stage.docker_image or f"{pipeline.name}:latest",
                environment=pipeline.environment,
                replicas=1,
                resources={},
                environment_variables=stage.environment,
                secrets=stage.secrets
            )
            
            try:
                deployment_result = await self.deployment_manager.deploy(
                    deployment_config,
                    strategy="rolling_update"
                )
                
                if deployment_result.success:
                    logs.append("Deployment completed successfully")
                    execution.deployment_id = deployment_result.deployment_id
                    execution.environment_url = deployment_result.service_url
                    
                    # Update statistics
                    self.stats['deployments_triggered'] += 1
                    
                    return True
                else:
                    logs.append(f"Deployment failed: {deployment_result.error}")
                    return False
                    
            except Exception as e:
                logs.append(f"Deployment error: {e}")
                return False
        else:
            # Execute deploy commands
            for command in stage.commands:
                logs.append(f"Executing: {command}")
                result = await self._run_command(command, workspace_dir, stage.environment)
                logs.extend(result['logs'])
                
                if result['returncode'] != 0:
                    logs.append(f"Deploy command failed: {command}")
                    return False
        
        logs.append("Deploy stage completed successfully")
        return True
    
    async def _handle_smoke_test_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle smoke test stage."""
        logs.append("Starting smoke test stage")
        
        # Wait for deployment to be ready
        if execution.environment_url:
            logs.append(f"Testing deployment at: {execution.environment_url}")
            
            # Simple health check
            import aiohttp
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{execution.environment_url}/health", timeout=30) as response:
                        if response.status == 200:
                            logs.append("Health check passed")
                        else:
                            logs.append(f"Health check failed with status: {response.status}")
                            return False
            except Exception as e:
                logs.append(f"Health check error: {e}")
                return False
        
        # Execute smoke test commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Smoke test failed: {command}")
                return False
        
        logs.append("Smoke test stage completed successfully")
        return True
    
    async def _handle_integration_test_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle integration test stage."""
        logs.append("Starting integration test stage")
        
        # Execute integration test commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Integration test failed: {command}")
                return False
        
        logs.append("Integration test stage completed successfully")
        return True
    
    async def _handle_performance_test_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle performance test stage."""
        logs.append("Starting performance test stage")
        
        # Execute performance test commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Performance test failed: {command}")
                return False
        
        logs.append("Performance test stage completed successfully")
        return True
    
    async def _handle_rollback_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle rollback stage."""
        logs.append("Starting rollback stage")
        
        # Trigger rollback using deployment manager
        if self.deployment_manager and execution.deployment_id:
            logs.append("Triggering rollback")
            
            try:
                rollback_result = await self.deployment_manager.rollback(execution.deployment_id)
                
                if rollback_result.success:
                    logs.append("Rollback completed successfully")
                    return True
                else:
                    logs.append(f"Rollback failed: {rollback_result.error}")
                    return False
                    
            except Exception as e:
                logs.append(f"Rollback error: {e}")
                return False
        else:
            # Execute rollback commands
            for command in stage.commands:
                logs.append(f"Executing: {command}")
                result = await self._run_command(command, workspace_dir, stage.environment)
                logs.extend(result['logs'])
                
                if result['returncode'] != 0:
                    logs.append(f"Rollback command failed: {command}")
                    return False
        
        logs.append("Rollback stage completed successfully")
        return True
    
    async def _handle_notification_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle notification stage."""
        logs.append("Starting notification stage")
        
        # Send notifications based on configuration
        await self._send_stage_notifications(stage, execution, pipeline)
        
        logs.append("Notification stage completed successfully")
        return True
    
    async def _handle_cleanup_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle cleanup stage."""
        logs.append("Starting cleanup stage")
        
        # Execute cleanup commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            # Cleanup commands are allowed to fail
            if result['returncode'] != 0:
                logs.append(f"Cleanup command failed (ignored): {command}")
        
        logs.append("Cleanup stage completed")
        return True
    
    async def _handle_custom_stage(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig, workspace_dir: str, logs: List[str]) -> bool:
        """Handle custom stage."""
        logs.append(f"Starting custom stage: {stage.name}")
        
        # Execute custom commands
        for command in stage.commands:
            logs.append(f"Executing: {command}")
            result = await self._run_command(command, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append(f"Custom command failed: {command}")
                return False
        
        # Execute custom script if provided
        if stage.script:
            logs.append("Executing custom script")
            result = await self._run_script(stage.script, workspace_dir, stage.environment)
            logs.extend(result['logs'])
            
            if result['returncode'] != 0:
                logs.append("Custom script failed")
                return False
        
        logs.append(f"Custom stage completed: {stage.name}")
        return True
    
    async def _run_command(self, command: str, cwd: str, env: Dict[str, str]) -> Dict[str, Any]:
        """Run command asynchronously."""
        full_env = {**os.environ, **env}
        logs = []
        
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                env=full_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            
            stdout, _ = await process.communicate()
            output = stdout.decode('utf-8') if stdout else ''
            
            logs.append(output)
            
            return {
                'returncode': process.returncode,
                'output': output,
                'logs': logs
            }
            
        except Exception as e:
            logs.append(f"Command execution error: {e}")
            return {
                'returncode': 1,
                'output': '',
                'logs': logs
            }
    
    async def _run_script(self, script: str, cwd: str, env: Dict[str, str]) -> Dict[str, Any]:
        """Run script asynchronously."""
        # Create temporary script file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as f:
            f.write(script)
            script_path = f.name
        
        try:
            # Make script executable
            os.chmod(script_path, 0o755)
            
            # Run script
            result = await self._run_command(f"bash {script_path}", cwd, env)
            
            return result
            
        finally:
            # Clean up script file
            try:
                os.unlink(script_path)
            except OSError:
                pass
    
    async def _send_pipeline_notifications(self, execution: PipelineExecution, pipeline: PipelineConfig):
        """Send pipeline completion notifications."""
        if not pipeline.notifications:
            return
        
        # Prepare notification data
        notification_data = {
            'pipeline_name': execution.pipeline_name,
            'execution_id': execution.id,
            'status': execution.status.value,
            'branch': execution.branch,
            'commit_sha': execution.commit_sha,
            'author': execution.author,
            'duration': execution.duration.total_seconds() if execution.duration else 0,
            'environment_url': execution.environment_url
        }
        
        # Send notifications based on configuration
        for channel, config in pipeline.notifications.items():
            try:
                if channel == 'email':
                    await self._send_email_notification(notification_data, config)
                elif channel == 'slack':
                    await self._send_slack_notification(notification_data, config)
                elif channel == 'webhook':
                    await self._send_webhook_notification(notification_data, config)
            except Exception as e:
                logger.error(f"Failed to send {channel} notification: {e}")
    
    async def _send_stage_notifications(self, stage: PipelineStage, execution: PipelineExecution, pipeline: PipelineConfig):
        """Send stage-specific notifications."""
        # Stage notifications would be implemented here
        pass
    
    async def _send_email_notification(self, data: Dict[str, Any], config: Dict[str, Any]):
        """Send email notification."""
        # Email notification implementation
        logger.info(f"Sending email notification for pipeline: {data['pipeline_name']}")
    
    async def _send_slack_notification(self, data: Dict[str, Any], config: Dict[str, Any]):
        """Send Slack notification."""
        # Slack notification implementation
        logger.info(f"Sending Slack notification for pipeline: {data['pipeline_name']}")
    
    async def _send_webhook_notification(self, data: Dict[str, Any], config: Dict[str, Any]):
        """Send webhook notification."""
        # Webhook notification implementation
        logger.info(f"Sending webhook notification for pipeline: {data['pipeline_name']}")
    
    async def _handle_github_actions(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle GitHub Actions pipeline."""
        if action == 'create':
            # Generate GitHub Actions workflow file
            workflow_content = self._generate_github_actions_workflow(config)
            
            workflows_dir = Path(pipeline_dir) / ".github" / "workflows"
            workflows_dir.mkdir(parents=True, exist_ok=True)
            
            workflow_file = workflows_dir / f"{config.name}.yml"
            workflow_file.write_text(workflow_content)
            
            logger.info(f"Generated GitHub Actions workflow: {workflow_file}")
    
    def _generate_github_actions_workflow(self, config: PipelineConfig) -> str:
        """Generate GitHub Actions workflow YAML."""
        workflow = {
            'name': config.name,
            'on': self._generate_github_actions_triggers(config.triggers),
            'env': config.variables,
            'jobs': {}
        }
        
        # Generate jobs from stages
        for stage in config.stages:
            job = {
                'runs-on': 'ubuntu-latest',
                'steps': []
            }
            
            # Add checkout step
            job['steps'].append({
                'name': 'Checkout code',
                'uses': 'actions/checkout@v3'
            })
            
            # Add stage steps
            for command in stage.commands:
                job['steps'].append({
                    'name': f'Run {command}',
                    'run': command,
                    'env': stage.environment
                })
            
            # Add dependencies
            if stage.dependencies:
                job['needs'] = stage.dependencies
            
            # Add timeout
            if stage.timeout:
                job['timeout-minutes'] = stage.timeout // 60
            
            workflow['jobs'][stage.name] = job
        
        return yaml.dump(workflow, default_flow_style=False)
    
    def _generate_github_actions_triggers(self, triggers: List[PipelineTrigger]) -> Dict[str, Any]:
        """Generate GitHub Actions triggers."""
        on_config = {}
        
        for trigger in triggers:
            if trigger.trigger_type == TriggerType.PUSH:
                on_config['push'] = {
                    'branches': trigger.branches
                }
                if trigger.paths:
                    on_config['push']['paths'] = trigger.paths
            
            elif trigger.trigger_type == TriggerType.PULL_REQUEST:
                on_config['pull_request'] = {
                    'branches': trigger.branches
                }
            
            elif trigger.trigger_type == TriggerType.SCHEDULE:
                on_config['schedule'] = [{
                    'cron': trigger.schedule
                }]
            
            elif trigger.trigger_type == TriggerType.MANUAL:
                on_config['workflow_dispatch'] = {}
        
        return on_config
    
    async def _handle_gitlab_ci(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle GitLab CI pipeline."""
        if action == 'create':
            # Generate GitLab CI configuration
            gitlab_ci_content = self._generate_gitlab_ci_config(config)
            
            gitlab_ci_file = Path(pipeline_dir) / ".gitlab-ci.yml"
            gitlab_ci_file.write_text(gitlab_ci_content)
            
            logger.info(f"Generated GitLab CI configuration: {gitlab_ci_file}")
    
    def _generate_gitlab_ci_config(self, config: PipelineConfig) -> str:
        """Generate GitLab CI YAML configuration."""
        gitlab_config = {
            'stages': [stage.name for stage in config.stages],
            'variables': config.variables
        }
        
        # Generate jobs from stages
        for stage in config.stages:
            job = {
                'stage': stage.name,
                'script': stage.commands,
                'variables': stage.environment
            }
            
            if stage.docker_image:
                job['image'] = stage.docker_image
            
            if stage.dependencies:
                job['needs'] = stage.dependencies
            
            if stage.artifacts:
                job['artifacts'] = {
                    'paths': stage.artifacts
                }
            
            if stage.allow_failure:
                job['allow_failure'] = True
            
            gitlab_config[stage.name] = job
        
        return yaml.dump(gitlab_config, default_flow_style=False)
    
    async def _handle_jenkins(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle Jenkins pipeline."""
        if action == 'create':
            # Generate Jenkinsfile
            jenkinsfile_content = self._generate_jenkinsfile(config)
            
            jenkinsfile = Path(pipeline_dir) / "Jenkinsfile"
            jenkinsfile.write_text(jenkinsfile_content)
            
            logger.info(f"Generated Jenkinsfile: {jenkinsfile}")
    
    def _generate_jenkinsfile(self, config: PipelineConfig) -> str:
        """Generate Jenkins pipeline script."""
        stages_code = []
        
        for stage in config.stages:
            stage_code = f"""
        stage('{stage.name}') {{
            steps {{
"""
            
            for command in stage.commands:
                stage_code += f"                sh '{command}'\n"
            
            stage_code += "            }\n        }"
            stages_code.append(stage_code)
        
        jenkinsfile = f"""
pipeline {{
    agent any
    
    environment {{
"""
        
        for key, value in config.variables.items():
            jenkinsfile += f"        {key} = '{value}'\n"
        
        jenkinsfile += "    }\n\n    stages {\n"
        jenkinsfile += "\n".join(stages_code)
        jenkinsfile += "\n    }\n}"
        
        return jenkinsfile
    
    async def _handle_azure_devops(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle Azure DevOps pipeline."""
        if action == 'create':
            # Generate Azure Pipelines YAML
            azure_pipeline_content = self._generate_azure_pipeline_config(config)
            
            azure_pipeline_file = Path(pipeline_dir) / "azure-pipelines.yml"
            azure_pipeline_file.write_text(azure_pipeline_content)
            
            logger.info(f"Generated Azure Pipeline configuration: {azure_pipeline_file}")
    
    def _generate_azure_pipeline_config(self, config: PipelineConfig) -> str:
        """Generate Azure Pipelines YAML configuration."""
        azure_config = {
            'trigger': [branch for trigger in config.triggers for branch in trigger.branches if trigger.trigger_type == TriggerType.PUSH],
            'pool': {
                'vmImage': 'ubuntu-latest'
            },
            'variables': config.variables,
            'stages': []
        }
        
        # Generate stages
        for stage in config.stages:
            azure_stage = {
                'stage': stage.name,
                'jobs': [{
                    'job': f"{stage.name}_job",
                    'steps': []
                }]
            }
            
            # Add steps
            for command in stage.commands:
                azure_stage['jobs'][0]['steps'].append({
                    'script': command,
                    'displayName': f'Run {command}'
                })
            
            azure_config['stages'].append(azure_stage)
        
        return yaml.dump(azure_config, default_flow_style=False)
    
    async def _handle_circleci(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle CircleCI pipeline."""
        if action == 'create':
            # Generate CircleCI configuration
            circleci_content = self._generate_circleci_config(config)
            
            circleci_dir = Path(pipeline_dir) / ".circleci"
            circleci_dir.mkdir(parents=True, exist_ok=True)
            
            circleci_file = circleci_dir / "config.yml"
            circleci_file.write_text(circleci_content)
            
            logger.info(f"Generated CircleCI configuration: {circleci_file}")
    
    def _generate_circleci_config(self, config: PipelineConfig) -> str:
        """Generate CircleCI YAML configuration."""
        circleci_config = {
            'version': 2.1,
            'jobs': {},
            'workflows': {
                config.name: {
                    'jobs': []
                }
            }
        }
        
        # Generate jobs from stages
        for stage in config.stages:
            job = {
                'docker': [{'image': stage.docker_image or 'cimg/python:3.9'}],
                'steps': ['checkout']
            }
            
            # Add commands
            for command in stage.commands:
                job['steps'].append({
                    'run': {
                        'name': f'Run {command}',
                        'command': command
                    }
                })
            
            circleci_config['jobs'][stage.name] = job
            
            # Add to workflow
            workflow_job = {'job': stage.name}
            if stage.dependencies:
                workflow_job['requires'] = stage.dependencies
            
            circleci_config['workflows'][config.name]['jobs'].append(workflow_job)
        
        return yaml.dump(circleci_config, default_flow_style=False)
    
    async def _handle_custom_pipeline(self, config: PipelineConfig, pipeline_dir: str, action: str):
        """Handle custom pipeline platform."""
        logger.info(f"Custom pipeline handling for {config.name} not implemented")
    
    def get_pipeline(self, pipeline_name: str) -> Optional[PipelineConfig]:
        """Get pipeline configuration by name."""
        return self.pipelines.get(pipeline_name)
    
    def get_execution(self, execution_id: str) -> Optional[PipelineExecution]:
        """Get pipeline execution by ID."""
        return self.executions.get(execution_id)
    
    def list_pipelines(self, platform: Optional[PipelinePlatform] = None) -> List[Dict[str, Any]]:
        """List pipeline configurations."""
        pipelines = []
        
        for pipeline in self.pipelines.values():
            if platform is None or pipeline.platform == platform:
                pipelines.append({
                    'name': pipeline.name,
                    'platform': pipeline.platform.value,
                    'repository': pipeline.repository,
                    'branch': pipeline.branch,
                    'environment': pipeline.environment.value,
                    'stages_count': len(pipeline.stages),
                    'triggers_count': len(pipeline.triggers)
                })
        
        return pipelines
    
    def list_executions(self, pipeline_name: Optional[str] = None, status: Optional[PipelineStatus] = None) -> List[Dict[str, Any]]:
        """List pipeline executions."""
        executions = []
        
        for execution in self.executions.values():
            if ((pipeline_name is None or execution.pipeline_name == pipeline_name) and
                (status is None or execution.status == status)):
                executions.append({
                    'id': execution.id,
                    'pipeline_name': execution.pipeline_name,
                    'status': execution.status.value,
                    'branch': execution.branch,
                    'commit_sha': execution.commit_sha,
                    'author': execution.author,
                    'started_at': execution.started_at.isoformat() if execution.started_at else None,
                    'finished_at': execution.finished_at.isoformat() if execution.finished_at else None,
                    'duration': execution.duration.total_seconds() if execution.duration else None,
                    'environment_url': execution.environment_url,
                    'deployment_id': execution.deployment_id
                })
        
        return sorted(executions, key=lambda x: x['started_at'] or '', reverse=True)
    
    async def cancel_execution(self, execution_id: str) -> bool:
        """Cancel pipeline execution.
        
        Args:
            execution_id: Execution ID to cancel
            
        Returns:
            bool: Success status
        """
        if execution_id not in self.executions:
            return False
        
        execution = self.executions[execution_id]
        
        if execution.status not in [PipelineStatus.QUEUED, PipelineStatus.RUNNING]:
            return False
        
        # Cancel active task
        if execution_id in self.active_executions:
            task = self.active_executions[execution_id]
            task.cancel()
            del self.active_executions[execution_id]
        
        # Update execution status
        execution.status = PipelineStatus.CANCELLED
        execution.finished_at = datetime.utcnow()
        if execution.started_at:
            execution.duration = execution.finished_at - execution.started_at
        
        logger.info(f"Pipeline execution cancelled: {execution_id}")
        return True
    
    async def retry_execution(self, execution_id: str) -> Optional[str]:
        """Retry failed pipeline execution.
        
        Args:
            execution_id: Execution ID to retry
            
        Returns:
            str: New execution ID if successful
        """
        if execution_id not in self.executions:
            return None
        
        original_execution = self.executions[execution_id]
        
        if original_execution.status not in [PipelineStatus.FAILED, PipelineStatus.TIMEOUT, PipelineStatus.CANCELLED]:
            return None
        
        # Create new execution
        new_execution_id = await self.execute_pipeline(
            original_execution.pipeline_name,
            original_execution.trigger,
            original_execution.commit_sha,
            original_execution.branch,
            original_execution.author,
            f"Retry: {original_execution.message}"
        )
        
        logger.info(f"Pipeline execution retried: {execution_id} -> {new_execution_id}")
        return new_execution_id
    
    def get_pipeline_statistics(self, pipeline_name: Optional[str] = None) -> Dict[str, Any]:
        """Get pipeline statistics.
        
        Args:
            pipeline_name: Optional pipeline name filter
            
        Returns:
            dict: Pipeline statistics
        """
        if pipeline_name:
            # Pipeline-specific statistics
            executions = [e for e in self.executions.values() if e.pipeline_name == pipeline_name]
            
            if not executions:
                return {}
            
            total_executions = len(executions)
            successful_executions = len([e for e in executions if e.status == PipelineStatus.SUCCESS])
            failed_executions = len([e for e in executions if e.status == PipelineStatus.FAILED])
            
            durations = [e.duration.total_seconds() for e in executions if e.duration]
            avg_duration = sum(durations) / len(durations) if durations else 0
            
            return {
                'pipeline_name': pipeline_name,
                'total_executions': total_executions,
                'successful_executions': successful_executions,
                'failed_executions': failed_executions,
                'success_rate': (successful_executions / total_executions * 100) if total_executions > 0 else 0,
                'average_duration': avg_duration,
                'last_execution': max(executions, key=lambda x: x.started_at or datetime.min).id if executions else None
            }
        else:
            # Global statistics
            return {
                'total_pipelines': len(self.pipelines),
                'total_executions': self.stats['pipelines_executed'],
                'successful_executions': self.stats['pipelines_succeeded'],
                'failed_executions': self.stats['pipelines_failed'],
                'success_rate': (self.stats['pipelines_succeeded'] / self.stats['pipelines_executed'] * 100) if self.stats['pipelines_executed'] > 0 else 0,
                'average_execution_time': self.stats['average_execution_time'],
                'total_stages_executed': self.stats['stages_executed'],
                'deployments_triggered': self.stats['deployments_triggered'],
                'platforms_used': list(self.stats['platforms_used']),
                'active_executions': len(self.active_executions)
            }
    
    def create_template(self, template: PipelineTemplate) -> bool:
        """Create pipeline template.
        
        Args:
            template: Pipeline template
            
        Returns:
            bool: Success status
        """
        try:
            template.created_at = datetime.utcnow()
            template.updated_at = template.created_at
            
            self.templates[template.name] = template
            
            # Save template to file
            template_dir = self.working_directory / "templates"
            template_dir.mkdir(parents=True, exist_ok=True)
            
            template_file = template_dir / f"{template.name}.yml"
            template_data = {
                'name': template.name,
                'description': template.description,
                'platform': template.platform.value,
                'template_content': template.template_content,
                'variables': template.variables,
                'tags': template.tags,
                'version': template.version
            }
            
            template_file.write_text(yaml.dump(template_data, default_flow_style=False))
            
            logger.info(f"Pipeline template created: {template.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create pipeline template {template.name}: {e}")
            return False
    
    def get_template(self, template_name: str) -> Optional[PipelineTemplate]:
        """Get pipeline template by name."""
        return self.templates.get(template_name)
    
    def list_templates(self, platform: Optional[PipelinePlatform] = None) -> List[Dict[str, Any]]:
        """List pipeline templates."""
        templates = []
        
        for template in self.templates.values():
            if platform is None or template.platform == platform:
                templates.append({
                    'name': template.name,
                    'description': template.description,
                    'platform': template.platform.value,
                    'version': template.version,
                    'tags': template.tags,
                    'created_at': template.created_at.isoformat() if template.created_at else None,
                    'updated_at': template.updated_at.isoformat() if template.updated_at else None
                })
        
        return templates
    
    async def create_pipeline_from_template(self, template_name: str, pipeline_config: Dict[str, Any]) -> Optional[PipelineConfig]:
        """Create pipeline from template.
        
        Args:
            template_name: Template name
            pipeline_config: Pipeline-specific configuration
            
        Returns:
            PipelineConfig: Created pipeline configuration
        """
        template = self.get_template(template_name)
        if not template:
            return None
        
        try:
            # Merge template variables with pipeline config
            merged_variables = {**template.variables, **pipeline_config.get('variables', {})}
            
            # Create pipeline configuration
            config = PipelineConfig(
                name=pipeline_config['name'],
                platform=template.platform,
                repository=pipeline_config['repository'],
                branch=pipeline_config.get('branch', 'main'),
                variables=merged_variables,
                **{k: v for k, v in pipeline_config.items() if k not in ['name', 'repository', 'branch', 'variables']}
            )
            
            # Create pipeline
            success = await self.create_pipeline(config)
            
            if success:
                logger.info(f"Pipeline created from template {template_name}: {config.name}")
                return config
            else:
                return None
                
        except Exception as e:
            logger.error(f"Failed to create pipeline from template {template_name}: {e}")
            return None
    
    def export_pipeline_data(self, pipeline_name: Optional[str] = None) -> Dict[str, Any]:
        """Export pipeline data.
        
        Args:
            pipeline_name: Optional pipeline name filter
            
        Returns:
            dict: Exported pipeline data
        """
        data = {
            'timestamp': datetime.utcnow().isoformat(),
            'statistics': self.get_pipeline_statistics(pipeline_name),
            'pipelines': [],
            'executions': [],
            'templates': []
        }
        
        # Export pipelines
        for pipeline in self.pipelines.values():
            if pipeline_name is None or pipeline.name == pipeline_name:
                pipeline_data = {
                    'name': pipeline.name,
                    'platform': pipeline.platform.value,
                    'repository': pipeline.repository,
                    'branch': pipeline.branch,
                    'environment': pipeline.environment.value,
                    'stages': [{
                        'name': stage.name,
                        'stage_type': stage.stage_type.value,
                        'commands': stage.commands,
                        'docker_image': stage.docker_image,
                        'timeout': stage.timeout,
                        'allow_failure': stage.allow_failure
                    } for stage in pipeline.stages],
                    'triggers': [{
                        'trigger_type': trigger.trigger_type.value,
                        'branches': trigger.branches,
                        'schedule': trigger.schedule
                    } for trigger in pipeline.triggers]
                }
                data['pipelines'].append(pipeline_data)
        
        # Export executions
        for execution in self.executions.values():
            if pipeline_name is None or execution.pipeline_name == pipeline_name:
                execution_data = {
                    'id': execution.id,
                    'pipeline_name': execution.pipeline_name,
                    'status': execution.status.value,
                    'branch': execution.branch,
                    'commit_sha': execution.commit_sha,
                    'author': execution.author,
                    'started_at': execution.started_at.isoformat() if execution.started_at else None,
                    'finished_at': execution.finished_at.isoformat() if execution.finished_at else None,
                    'duration': execution.duration.total_seconds() if execution.duration else None,
                    'stages_results': execution.stages_results,
                    'environment_url': execution.environment_url
                }
                data['executions'].append(execution_data)
        
        # Export templates
        for template in self.templates.values():
            template_data = {
                'name': template.name,
                'description': template.description,
                'platform': template.platform.value,
                'version': template.version,
                'tags': template.tags
            }
            data['templates'].append(template_data)
        
        return data
    
    async def cleanup_old_executions(self, retention_days: int = 30):
        """Clean up old pipeline executions.
        
        Args:
            retention_days: Number of days to retain executions
        """
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        executions_to_remove = []
        
        for execution_id, execution in self.executions.items():
            if (execution.finished_at and execution.finished_at < cutoff_date and
                execution.status in [PipelineStatus.SUCCESS, PipelineStatus.FAILED, PipelineStatus.CANCELLED]):
                executions_to_remove.append(execution_id)
        
        for execution_id in executions_to_remove:
            del self.executions[execution_id]
        
        logger.info(f"Cleaned up {len(executions_to_remove)} old pipeline executions")
    
    def __del__(self):
        """Cleanup on destruction."""
        if hasattr(self, '_processor_task') and self._processor_task:
            self._processor_task.cancel()