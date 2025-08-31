#!/usr/bin/env python3
"""Infrastructure as Code Manager for Connect by Snash Framework.

This module provides comprehensive Infrastructure as Code (IaC) capabilities
using Terraform, Pulumi, and other IaC tools for automated infrastructure
provisioning, management, and deployment across multiple cloud providers.
"""

import asyncio
import json
import yaml
import subprocess
import tempfile
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging
from pathlib import Path
import os
from collections import defaultdict
import hashlib
import base64

# Internal imports
from .deployment_manager import ServiceConfig, DeploymentConfig, Platform
from .cloud_manager import CloudProvider, CloudCredentials
from ..core.database_manager import DatabaseManager
from ..monitoring.metrics_collector import MetricsCollector
from ..utils.logger import get_logger

logger = get_logger(__name__)


class IaCTool(Enum):
    """Infrastructure as Code tools."""
    TERRAFORM = "terraform"
    PULUMI = "pulumi"
    CLOUDFORMATION = "cloudformation"
    ARM_TEMPLATE = "arm_template"
    DEPLOYMENT_MANAGER = "deployment_manager"
    CDK = "cdk"
    ANSIBLE = "ansible"


class IaCOperation(Enum):
    """Infrastructure operations."""
    PLAN = "plan"
    APPLY = "apply"
    DESTROY = "destroy"
    VALIDATE = "validate"
    IMPORT = "import"
    REFRESH = "refresh"
    OUTPUT = "output"
    STATE = "state"


class InfrastructureStatus(Enum):
    """Infrastructure deployment status."""
    PENDING = "pending"
    PLANNING = "planning"
    APPLYING = "applying"
    DEPLOYED = "deployed"
    UPDATING = "updating"
    DESTROYING = "destroying"
    DESTROYED = "destroyed"
    FAILED = "failed"
    DRIFT_DETECTED = "drift_detected"


@dataclass
class TerraformConfig:
    """Terraform configuration."""
    version: str = "1.5.0"
    backend_type: str = "s3"
    backend_config: Dict[str, Any] = field(default_factory=dict)
    provider_versions: Dict[str, str] = field(default_factory=dict)
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: List[str] = field(default_factory=list)
    modules: List[str] = field(default_factory=list)
    workspace: str = "default"
    parallelism: int = 10
    auto_approve: bool = False


@dataclass
class PulumiConfig:
    """Pulumi configuration."""
    runtime: str = "python"
    stack: str = "dev"
    project_name: str = "snash-infrastructure"
    config: Dict[str, Any] = field(default_factory=dict)
    secrets: Dict[str, str] = field(default_factory=dict)
    plugins: List[str] = field(default_factory=list)
    backend_url: Optional[str] = None
    parallel: int = 10


@dataclass
class InfrastructureResource:
    """Infrastructure resource definition."""
    name: str
    resource_type: str
    provider: CloudProvider
    configuration: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    tags: Dict[str, str] = field(default_factory=dict)
    outputs: List[str] = field(default_factory=list)
    lifecycle: Dict[str, Any] = field(default_factory=dict)
    count: Optional[int] = None
    for_each: Optional[Dict[str, Any]] = None


@dataclass
class InfrastructureModule:
    """Infrastructure module definition."""
    name: str
    source: str
    version: Optional[str] = None
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: List[str] = field(default_factory=list)
    providers: Dict[str, str] = field(default_factory=dict)


@dataclass
class InfrastructureStack:
    """Infrastructure stack definition."""
    name: str
    tool: IaCTool
    provider: CloudProvider
    region: str
    environment: str
    resources: List[InfrastructureResource] = field(default_factory=list)
    modules: List[InfrastructureModule] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    tags: Dict[str, str] = field(default_factory=dict)
    terraform_config: Optional[TerraformConfig] = None
    pulumi_config: Optional[PulumiConfig] = None
    working_directory: Optional[str] = None
    status: InfrastructureStatus = InfrastructureStatus.PENDING
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class InfrastructureOperation:
    """Infrastructure operation result."""
    operation: IaCOperation
    stack_name: str
    success: bool
    output: str = ""
    error: Optional[str] = None
    duration: Optional[timedelta] = None
    resources_changed: int = 0
    resources_added: int = 0
    resources_destroyed: int = 0
    plan_file: Optional[str] = None
    state_file: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)


class InfrastructureManager:
    """Comprehensive Infrastructure as Code management system."""
    
    def __init__(self,
                 working_directory: str,
                 credentials: Dict[CloudProvider, CloudCredentials],
                 metrics_collector: Optional[MetricsCollector] = None,
                 terraform_binary: str = "terraform",
                 pulumi_binary: str = "pulumi"):
        """Initialize infrastructure manager.
        
        Args:
            working_directory: Base directory for IaC files
            credentials: Cloud provider credentials
            metrics_collector: Metrics collector instance
            terraform_binary: Path to terraform binary
            pulumi_binary: Path to pulumi binary
        """
        self.working_directory = Path(working_directory)
        self.credentials = credentials
        self.metrics_collector = metrics_collector
        self.terraform_binary = terraform_binary
        self.pulumi_binary = pulumi_binary
        
        # Create working directory
        self.working_directory.mkdir(parents=True, exist_ok=True)
        
        # Infrastructure state
        self.stacks: Dict[str, InfrastructureStack] = {}
        self.operations_history: List[InfrastructureOperation] = []
        self.active_operations: Dict[str, asyncio.Task] = {}
        
        # Tool availability
        self.tool_availability = self._check_tool_availability()
        
        # Statistics
        self.stats = {
            'stacks_created': 0,
            'stacks_deployed': 0,
            'stacks_destroyed': 0,
            'operations_executed': 0,
            'operations_failed': 0,
            'resources_managed': 0,
            'tools_used': set()
        }
        
        logger.info(f"InfrastructureManager initialized with tools: {list(self.tool_availability.keys())}")
    
    def _check_tool_availability(self) -> Dict[IaCTool, bool]:
        """Check availability of IaC tools."""
        availability = {}
        
        # Check Terraform
        try:
            result = subprocess.run([self.terraform_binary, "version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.TERRAFORM] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.TERRAFORM] = False
        
        # Check Pulumi
        try:
            result = subprocess.run([self.pulumi_binary, "version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.PULUMI] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.PULUMI] = False
        
        # Check AWS CLI for CloudFormation
        try:
            result = subprocess.run(["aws", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.CLOUDFORMATION] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.CLOUDFORMATION] = False
        
        # Check Azure CLI for ARM templates
        try:
            result = subprocess.run(["az", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.ARM_TEMPLATE] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.ARM_TEMPLATE] = False
        
        # Check gcloud CLI for Deployment Manager
        try:
            result = subprocess.run(["gcloud", "version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.DEPLOYMENT_MANAGER] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.DEPLOYMENT_MANAGER] = False
        
        # Check CDK
        try:
            result = subprocess.run(["cdk", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.CDK] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.CDK] = False
        
        # Check Ansible
        try:
            result = subprocess.run(["ansible", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            availability[IaCTool.ANSIBLE] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            availability[IaCTool.ANSIBLE] = False
        
        return availability
    
    async def create_stack(self, stack: InfrastructureStack) -> bool:
        """Create infrastructure stack.
        
        Args:
            stack: Infrastructure stack configuration
            
        Returns:
            bool: Success status
        """
        logger.info(f"Creating infrastructure stack: {stack.name}")
        
        try:
            # Validate stack configuration
            validation_result = await self.validate_stack(stack)
            if not validation_result['valid']:
                raise Exception(f"Stack validation failed: {validation_result['errors']}")
            
            # Check tool availability
            if not self.tool_availability.get(stack.tool, False):
                raise Exception(f"Tool {stack.tool.value} is not available")
            
            # Create stack directory
            stack_dir = self.working_directory / stack.name
            stack_dir.mkdir(parents=True, exist_ok=True)
            stack.working_directory = str(stack_dir)
            
            # Generate IaC files
            if stack.tool == IaCTool.TERRAFORM:
                await self._generate_terraform_files(stack)
            elif stack.tool == IaCTool.PULUMI:
                await self._generate_pulumi_files(stack)
            elif stack.tool == IaCTool.CLOUDFORMATION:
                await self._generate_cloudformation_files(stack)
            elif stack.tool == IaCTool.ARM_TEMPLATE:
                await self._generate_arm_template_files(stack)
            elif stack.tool == IaCTool.DEPLOYMENT_MANAGER:
                await self._generate_deployment_manager_files(stack)
            elif stack.tool == IaCTool.CDK:
                await self._generate_cdk_files(stack)
            elif stack.tool == IaCTool.ANSIBLE:
                await self._generate_ansible_files(stack)
            
            # Update stack status
            stack.status = InfrastructureStatus.PENDING
            stack.created_at = datetime.utcnow()
            
            # Store stack
            self.stacks[stack.name] = stack
            
            # Update statistics
            self.stats['stacks_created'] += 1
            self.stats['tools_used'].add(stack.tool.value)
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'infrastructure.stacks.{stack.tool.value}.created')
            
            logger.info(f"Infrastructure stack created: {stack.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create infrastructure stack {stack.name}: {e}")
            return False
    
    async def validate_stack(self, stack: InfrastructureStack) -> Dict[str, Any]:
        """Validate infrastructure stack configuration."""
        errors = []
        warnings = []
        
        # Basic validation
        if not stack.name:
            errors.append("Stack name is required")
        
        if not stack.tool:
            errors.append("IaC tool is required")
        
        if not stack.provider:
            errors.append("Cloud provider is required")
        
        if not stack.region:
            errors.append("Region is required")
        
        # Tool-specific validation
        if stack.tool == IaCTool.TERRAFORM and not stack.terraform_config:
            warnings.append("No Terraform configuration provided, using defaults")
        
        if stack.tool == IaCTool.PULUMI and not stack.pulumi_config:
            warnings.append("No Pulumi configuration provided, using defaults")
        
        # Resource validation
        for resource in stack.resources:
            if not resource.name:
                errors.append("Resource name is required")
            
            if not resource.resource_type:
                errors.append(f"Resource type is required for {resource.name}")
        
        # Module validation
        for module in stack.modules:
            if not module.name:
                errors.append("Module name is required")
            
            if not module.source:
                errors.append(f"Module source is required for {module.name}")
        
        # Provider credentials validation
        if stack.provider not in self.credentials:
            errors.append(f"No credentials configured for provider: {stack.provider.value}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    async def _generate_terraform_files(self, stack: InfrastructureStack):
        """Generate Terraform configuration files."""
        stack_dir = Path(stack.working_directory)
        
        # Generate main.tf
        main_tf = self._generate_terraform_main(stack)
        (stack_dir / "main.tf").write_text(main_tf)
        
        # Generate variables.tf
        variables_tf = self._generate_terraform_variables(stack)
        (stack_dir / "variables.tf").write_text(variables_tf)
        
        # Generate outputs.tf
        outputs_tf = self._generate_terraform_outputs(stack)
        (stack_dir / "outputs.tf").write_text(outputs_tf)
        
        # Generate terraform.tfvars
        tfvars = self._generate_terraform_tfvars(stack)
        (stack_dir / "terraform.tfvars").write_text(tfvars)
        
        # Generate backend configuration
        if stack.terraform_config and stack.terraform_config.backend_type:
            backend_tf = self._generate_terraform_backend(stack)
            (stack_dir / "backend.tf").write_text(backend_tf)
        
        logger.info(f"Generated Terraform files for stack: {stack.name}")
    
    def _generate_terraform_main(self, stack: InfrastructureStack) -> str:
        """Generate Terraform main configuration."""
        config = []
        
        # Terraform block
        terraform_block = {
            'required_version': f">= {stack.terraform_config.version if stack.terraform_config else '1.0'}",
            'required_providers': {}
        }
        
        # Add provider requirements
        if stack.provider == CloudProvider.AWS:
            terraform_block['required_providers']['aws'] = {
                'source': 'hashicorp/aws',
                'version': stack.terraform_config.provider_versions.get('aws', '~> 5.0') if stack.terraform_config else '~> 5.0'
            }
        elif stack.provider == CloudProvider.AZURE:
            terraform_block['required_providers']['azurerm'] = {
                'source': 'hashicorp/azurerm',
                'version': stack.terraform_config.provider_versions.get('azurerm', '~> 3.0') if stack.terraform_config else '~> 3.0'
            }
        elif stack.provider == CloudProvider.GCP:
            terraform_block['required_providers']['google'] = {
                'source': 'hashicorp/google',
                'version': stack.terraform_config.provider_versions.get('google', '~> 4.0') if stack.terraform_config else '~> 4.0'
            }
        
        config.append(f"terraform {json.dumps(terraform_block, indent=2)}")
        
        # Provider block
        provider_config = {
            'region': stack.region
        }
        
        if stack.provider == CloudProvider.AWS:
            config.append(f"provider \"aws\" {json.dumps(provider_config, indent=2)}")
        elif stack.provider == CloudProvider.AZURE:
            provider_config['features'] = {}
            config.append(f"provider \"azurerm\" {json.dumps(provider_config, indent=2)}")
        elif stack.provider == CloudProvider.GCP:
            creds = self.credentials.get(stack.provider)
            if creds and creds.project_id:
                provider_config['project'] = creds.project_id
            config.append(f"provider \"google\" {json.dumps(provider_config, indent=2)}")
        
        # Resources
        for resource in stack.resources:
            resource_config = self._generate_terraform_resource(resource, stack)
            config.append(resource_config)
        
        # Modules
        for module in stack.modules:
            module_config = self._generate_terraform_module(module)
            config.append(module_config)
        
        return "\n\n".join(config)
    
    def _generate_terraform_resource(self, resource: InfrastructureResource, stack: InfrastructureStack) -> str:
        """Generate Terraform resource configuration."""
        resource_config = dict(resource.configuration)
        
        # Add tags
        if resource.tags or stack.tags:
            all_tags = {**stack.tags, **resource.tags}
            resource_config['tags'] = all_tags
        
        # Add lifecycle configuration
        if resource.lifecycle:
            resource_config['lifecycle'] = resource.lifecycle
        
        config_str = json.dumps(resource_config, indent=2)
        
        if resource.count:
            return f"resource \"{resource.resource_type}\" \"{resource.name}\" {{\n  count = {resource.count}\n  {config_str[1:-1]}\n}}"
        elif resource.for_each:
            for_each_str = json.dumps(resource.for_each)
            return f"resource \"{resource.resource_type}\" \"{resource.name}\" {{\n  for_each = {for_each_str}\n  {config_str[1:-1]}\n}}"
        else:
            return f"resource \"{resource.resource_type}\" \"{resource.name}\" {config_str}"
    
    def _generate_terraform_module(self, module: InfrastructureModule) -> str:
        """Generate Terraform module configuration."""
        module_config = {
            'source': module.source,
            **module.variables
        }
        
        if module.version:
            module_config['version'] = module.version
        
        config_str = json.dumps(module_config, indent=2)
        return f"module \"{module.name}\" {config_str}"
    
    def _generate_terraform_variables(self, stack: InfrastructureStack) -> str:
        """Generate Terraform variables configuration."""
        variables = []
        
        for var_name, var_config in stack.variables.items():
            if isinstance(var_config, dict):
                var_block = f"variable \"{var_name}\" {json.dumps(var_config, indent=2)}"
            else:
                var_block = f"variable \"{var_name}\" {{\n  default = {json.dumps(var_config)}\n}}"
            variables.append(var_block)
        
        return "\n\n".join(variables)
    
    def _generate_terraform_outputs(self, stack: InfrastructureStack) -> str:
        """Generate Terraform outputs configuration."""
        outputs = []
        
        for output_name, output_config in stack.outputs.items():
            if isinstance(output_config, dict):
                output_block = f"output \"{output_name}\" {json.dumps(output_config, indent=2)}"
            else:
                output_block = f"output \"{output_name}\" {{\n  value = {output_config}\n}}"
            outputs.append(output_block)
        
        return "\n\n".join(outputs)
    
    def _generate_terraform_tfvars(self, stack: InfrastructureStack) -> str:
        """Generate Terraform tfvars file."""
        tfvars = []
        
        if stack.terraform_config:
            for var_name, var_value in stack.terraform_config.variables.items():
                tfvars.append(f"{var_name} = {json.dumps(var_value)}")
        
        return "\n".join(tfvars)
    
    def _generate_terraform_backend(self, stack: InfrastructureStack) -> str:
        """Generate Terraform backend configuration."""
        if not stack.terraform_config:
            return ""
        
        backend_config = stack.terraform_config.backend_config
        config_str = json.dumps(backend_config, indent=2)
        
        return f"terraform {{\n  backend \"{stack.terraform_config.backend_type}\" {config_str}\n}}"
    
    async def _generate_pulumi_files(self, stack: InfrastructureStack):
        """Generate Pulumi configuration files."""
        stack_dir = Path(stack.working_directory)
        
        # Generate Pulumi.yaml
        pulumi_yaml = self._generate_pulumi_yaml(stack)
        (stack_dir / "Pulumi.yaml").write_text(pulumi_yaml)
        
        # Generate __main__.py for Python runtime
        if stack.pulumi_config and stack.pulumi_config.runtime == "python":
            main_py = self._generate_pulumi_python_main(stack)
            (stack_dir / "__main__.py").write_text(main_py)
            
            # Generate requirements.txt
            requirements = self._generate_pulumi_requirements(stack)
            (stack_dir / "requirements.txt").write_text(requirements)
        
        # Generate stack configuration
        if stack.pulumi_config:
            stack_config = self._generate_pulumi_stack_config(stack)
            config_file = f"Pulumi.{stack.pulumi_config.stack}.yaml"
            (stack_dir / config_file).write_text(stack_config)
        
        logger.info(f"Generated Pulumi files for stack: {stack.name}")
    
    def _generate_pulumi_yaml(self, stack: InfrastructureStack) -> str:
        """Generate Pulumi.yaml configuration."""
        config = {
            'name': stack.pulumi_config.project_name if stack.pulumi_config else stack.name,
            'runtime': stack.pulumi_config.runtime if stack.pulumi_config else 'python',
            'description': f'Infrastructure stack for {stack.name}'
        }
        
        return yaml.dump(config, default_flow_style=False)
    
    def _generate_pulumi_python_main(self, stack: InfrastructureStack) -> str:
        """Generate Pulumi Python main file."""
        imports = []
        resources = []
        exports = []
        
        # Add provider imports
        if stack.provider == CloudProvider.AWS:
            imports.append("import pulumi_aws as aws")
        elif stack.provider == CloudProvider.AZURE:
            imports.append("import pulumi_azure_native as azure")
        elif stack.provider == CloudProvider.GCP:
            imports.append("import pulumi_gcp as gcp")
        
        imports.append("import pulumi")
        
        # Generate resources
        for resource in stack.resources:
            resource_code = self._generate_pulumi_resource(resource, stack)
            resources.append(resource_code)
        
        # Generate exports
        for output_name, output_value in stack.outputs.items():
            exports.append(f"pulumi.export('{output_name}', {output_value})")
        
        code_parts = [
            "\n".join(imports),
            "",
            "\n".join(resources),
            "",
            "\n".join(exports)
        ]
        
        return "\n".join(code_parts)
    
    def _generate_pulumi_resource(self, resource: InfrastructureResource, stack: InfrastructureStack) -> str:
        """Generate Pulumi resource code."""
        provider_prefix = ""
        if stack.provider == CloudProvider.AWS:
            provider_prefix = "aws."
        elif stack.provider == CloudProvider.AZURE:
            provider_prefix = "azure."
        elif stack.provider == CloudProvider.GCP:
            provider_prefix = "gcp."
        
        # Convert resource type to Pulumi format
        resource_class = resource.resource_type.replace("_", ".")
        
        # Generate resource arguments
        args = []
        for key, value in resource.configuration.items():
            if isinstance(value, str):
                args.append(f"    {key}='{value}'")
            else:
                args.append(f"    {key}={value}")
        
        # Add tags
        if resource.tags or stack.tags:
            all_tags = {**stack.tags, **resource.tags}
            args.append(f"    tags={all_tags}")
        
        args_str = ",\n".join(args)
        
        return f"{resource.name} = {provider_prefix}{resource_class}(\n    '{resource.name}',\n{args_str}\n)"
    
    def _generate_pulumi_requirements(self, stack: InfrastructureStack) -> str:
        """Generate Pulumi requirements.txt."""
        requirements = ["pulumi>=3.0.0,<4.0.0"]
        
        if stack.provider == CloudProvider.AWS:
            requirements.append("pulumi-aws>=6.0.0,<7.0.0")
        elif stack.provider == CloudProvider.AZURE:
            requirements.append("pulumi-azure-native>=2.0.0,<3.0.0")
        elif stack.provider == CloudProvider.GCP:
            requirements.append("pulumi-gcp>=7.0.0,<8.0.0")
        
        if stack.pulumi_config and stack.pulumi_config.plugins:
            requirements.extend(stack.pulumi_config.plugins)
        
        return "\n".join(requirements)
    
    def _generate_pulumi_stack_config(self, stack: InfrastructureStack) -> str:
        """Generate Pulumi stack configuration."""
        config = {}
        
        if stack.pulumi_config:
            # Add configuration values
            for key, value in stack.pulumi_config.config.items():
                config[key] = value
            
            # Add secrets
            for key, value in stack.pulumi_config.secrets.items():
                config[key] = {
                    'secure': value
                }
        
        return yaml.dump({'config': config}, default_flow_style=False)
    
    async def _generate_cloudformation_files(self, stack: InfrastructureStack):
        """Generate CloudFormation template files."""
        stack_dir = Path(stack.working_directory)
        
        # Generate CloudFormation template
        template = self._generate_cloudformation_template(stack)
        (stack_dir / "template.yaml").write_text(template)
        
        # Generate parameters file
        if stack.variables:
            parameters = self._generate_cloudformation_parameters(stack)
            (stack_dir / "parameters.json").write_text(parameters)
        
        logger.info(f"Generated CloudFormation files for stack: {stack.name}")
    
    def _generate_cloudformation_template(self, stack: InfrastructureStack) -> str:
        """Generate CloudFormation template."""
        template = {
            'AWSTemplateFormatVersion': '2010-09-09',
            'Description': f'Infrastructure stack for {stack.name}',
            'Parameters': {},
            'Resources': {},
            'Outputs': {}
        }
        
        # Add parameters
        for param_name, param_config in stack.variables.items():
            template['Parameters'][param_name] = param_config
        
        # Add resources
        for resource in stack.resources:
            template['Resources'][resource.name] = {
                'Type': resource.resource_type,
                'Properties': resource.configuration
            }
            
            if resource.dependencies:
                template['Resources'][resource.name]['DependsOn'] = resource.dependencies
        
        # Add outputs
        for output_name, output_config in stack.outputs.items():
            template['Outputs'][output_name] = output_config
        
        return yaml.dump(template, default_flow_style=False)
    
    def _generate_cloudformation_parameters(self, stack: InfrastructureStack) -> str:
        """Generate CloudFormation parameters file."""
        parameters = []
        
        for param_name, param_value in stack.variables.items():
            parameters.append({
                'ParameterKey': param_name,
                'ParameterValue': str(param_value)
            })
        
        return json.dumps(parameters, indent=2)
    
    async def _generate_arm_template_files(self, stack: InfrastructureStack):
        """Generate ARM template files."""
        # ARM template generation would be implemented here
        logger.info(f"ARM template generation for {stack.name} not yet implemented")
    
    async def _generate_deployment_manager_files(self, stack: InfrastructureStack):
        """Generate GCP Deployment Manager files."""
        # Deployment Manager generation would be implemented here
        logger.info(f"Deployment Manager generation for {stack.name} not yet implemented")
    
    async def _generate_cdk_files(self, stack: InfrastructureStack):
        """Generate CDK files."""
        # CDK generation would be implemented here
        logger.info(f"CDK generation for {stack.name} not yet implemented")
    
    async def _generate_ansible_files(self, stack: InfrastructureStack):
        """Generate Ansible playbook files."""
        # Ansible generation would be implemented here
        logger.info(f"Ansible generation for {stack.name} not yet implemented")
    
    async def execute_operation(self,
                              stack_name: str,
                              operation: IaCOperation,
                              auto_approve: bool = False) -> InfrastructureOperation:
        """Execute infrastructure operation.
        
        Args:
            stack_name: Name of the stack
            operation: Operation to execute
            auto_approve: Auto-approve destructive operations
            
        Returns:
            InfrastructureOperation result
        """
        logger.info(f"Executing {operation.value} operation on stack: {stack_name}")
        
        if stack_name not in self.stacks:
            raise Exception(f"Stack not found: {stack_name}")
        
        stack = self.stacks[stack_name]
        start_time = datetime.utcnow()
        
        result = InfrastructureOperation(
            operation=operation,
            stack_name=stack_name,
            success=False
        )
        
        try:
            # Update stack status
            if operation == IaCOperation.PLAN:
                stack.status = InfrastructureStatus.PLANNING
            elif operation == IaCOperation.APPLY:
                stack.status = InfrastructureStatus.APPLYING
            elif operation == IaCOperation.DESTROY:
                stack.status = InfrastructureStatus.DESTROYING
            
            # Execute operation based on tool
            if stack.tool == IaCTool.TERRAFORM:
                await self._execute_terraform_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.PULUMI:
                await self._execute_pulumi_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.CLOUDFORMATION:
                await self._execute_cloudformation_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.ARM_TEMPLATE:
                await self._execute_arm_template_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.DEPLOYMENT_MANAGER:
                await self._execute_deployment_manager_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.CDK:
                await self._execute_cdk_operation(stack, operation, result, auto_approve)
            elif stack.tool == IaCTool.ANSIBLE:
                await self._execute_ansible_operation(stack, operation, result, auto_approve)
            
            result.success = True
            result.duration = datetime.utcnow() - start_time
            
            # Update stack status
            if operation == IaCOperation.APPLY and result.success:
                stack.status = InfrastructureStatus.DEPLOYED
            elif operation == IaCOperation.DESTROY and result.success:
                stack.status = InfrastructureStatus.DESTROYED
            elif not result.success:
                stack.status = InfrastructureStatus.FAILED
            
            stack.updated_at = datetime.utcnow()
            
            # Update statistics
            self.stats['operations_executed'] += 1
            if operation == IaCOperation.APPLY:
                self.stats['stacks_deployed'] += 1
            elif operation == IaCOperation.DESTROY:
                self.stats['stacks_destroyed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'infrastructure.operations.{operation.value}.success')
                self.metrics_collector.record_histogram(
                    f'infrastructure.operation.{operation.value}.duration',
                    result.duration.total_seconds()
                )
            
            logger.info(f"Operation {operation.value} completed successfully for stack: {stack_name}")
            
        except Exception as e:
            logger.error(f"Operation {operation.value} failed for stack {stack_name}: {e}")
            result.success = False
            result.error = str(e)
            result.duration = datetime.utcnow() - start_time
            
            # Update stack status
            stack.status = InfrastructureStatus.FAILED
            stack.updated_at = datetime.utcnow()
            
            # Update statistics
            self.stats['operations_failed'] += 1
            
            # Send metrics
            if self.metrics_collector:
                self.metrics_collector.increment_counter(f'infrastructure.operations.{operation.value}.failed')
        
        # Store operation in history
        self.operations_history.append(result)
        
        return result
    
    async def _execute_terraform_operation(self,
                                         stack: InfrastructureStack,
                                         operation: IaCOperation,
                                         result: InfrastructureOperation,
                                         auto_approve: bool):
        """Execute Terraform operation."""
        stack_dir = stack.working_directory
        env = self._get_terraform_env(stack)
        
        # Initialize Terraform if needed
        if operation != IaCOperation.VALIDATE:
            init_cmd = [self.terraform_binary, "init"]
            init_result = await self._run_command(init_cmd, stack_dir, env)
            if init_result.returncode != 0:
                raise Exception(f"Terraform init failed: {init_result.stderr}")
            result.logs.append("Terraform initialized")
        
        # Execute operation
        if operation == IaCOperation.VALIDATE:
            cmd = [self.terraform_binary, "validate"]
        elif operation == IaCOperation.PLAN:
            plan_file = f"{stack.name}.tfplan"
            cmd = [self.terraform_binary, "plan", "-out", plan_file]
            result.plan_file = str(Path(stack_dir) / plan_file)
        elif operation == IaCOperation.APPLY:
            cmd = [self.terraform_binary, "apply"]
            if auto_approve or (stack.terraform_config and stack.terraform_config.auto_approve):
                cmd.append("-auto-approve")
            if result.plan_file and Path(result.plan_file).exists():
                cmd.append(result.plan_file)
        elif operation == IaCOperation.DESTROY:
            cmd = [self.terraform_binary, "destroy"]
            if auto_approve or (stack.terraform_config and stack.terraform_config.auto_approve):
                cmd.append("-auto-approve")
        elif operation == IaCOperation.OUTPUT:
            cmd = [self.terraform_binary, "output", "-json"]
        elif operation == IaCOperation.REFRESH:
            cmd = [self.terraform_binary, "refresh"]
        else:
            raise Exception(f"Unsupported Terraform operation: {operation}")
        
        # Add parallelism if configured
        if stack.terraform_config and stack.terraform_config.parallelism:
            if operation in [IaCOperation.PLAN, IaCOperation.APPLY, IaCOperation.DESTROY]:
                cmd.extend(["-parallelism", str(stack.terraform_config.parallelism)])
        
        # Execute command
        cmd_result = await self._run_command(cmd, stack_dir, env)
        result.output = cmd_result.stdout
        
        if cmd_result.returncode != 0:
            raise Exception(f"Terraform {operation.value} failed: {cmd_result.stderr}")
        
        # Parse output for resource changes
        if operation in [IaCOperation.PLAN, IaCOperation.APPLY]:
            self._parse_terraform_output(result)
        
        result.logs.append(f"Terraform {operation.value} completed")
    
    def _get_terraform_env(self, stack: InfrastructureStack) -> Dict[str, str]:
        """Get environment variables for Terraform."""
        env = os.environ.copy()
        
        # Add provider-specific environment variables
        creds = self.credentials.get(stack.provider)
        if creds:
            if stack.provider == CloudProvider.AWS:
                if creds.access_key:
                    env['AWS_ACCESS_KEY_ID'] = creds.access_key
                if creds.secret_key:
                    env['AWS_SECRET_ACCESS_KEY'] = creds.secret_key
                if creds.session_token:
                    env['AWS_SESSION_TOKEN'] = creds.session_token
                if creds.region:
                    env['AWS_DEFAULT_REGION'] = creds.region
            elif stack.provider == CloudProvider.AZURE:
                if creds.subscription_id:
                    env['ARM_SUBSCRIPTION_ID'] = creds.subscription_id
                if creds.client_id:
                    env['ARM_CLIENT_ID'] = creds.client_id
                if creds.client_secret:
                    env['ARM_CLIENT_SECRET'] = creds.client_secret
                if creds.tenant_id:
                    env['ARM_TENANT_ID'] = creds.tenant_id
            elif stack.provider == CloudProvider.GCP:
                if creds.service_account_key:
                    env['GOOGLE_APPLICATION_CREDENTIALS'] = creds.service_account_key
                if creds.project_id:
                    env['GOOGLE_PROJECT'] = creds.project_id
        
        return env
    
    def _parse_terraform_output(self, result: InfrastructureOperation):
        """Parse Terraform output for resource changes."""
        output = result.output
        
        # Simple parsing - in production, you'd want more sophisticated parsing
        if "Plan:" in output:
            lines = output.split("\n")
            for line in lines:
                if "to add" in line:
                    try:
                        result.resources_added = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass
                elif "to change" in line:
                    try:
                        result.resources_changed = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass
                elif "to destroy" in line:
                    try:
                        result.resources_destroyed = int(line.split()[0])
                    except (ValueError, IndexError):
                        pass
    
    async def _execute_pulumi_operation(self,
                                      stack: InfrastructureStack,
                                      operation: IaCOperation,
                                      result: InfrastructureOperation,
                                      auto_approve: bool):
        """Execute Pulumi operation."""
        stack_dir = stack.working_directory
        env = self._get_pulumi_env(stack)
        
        # Set stack
        if stack.pulumi_config and stack.pulumi_config.stack:
            stack_name = stack.pulumi_config.stack
        else:
            stack_name = "dev"
        
        # Initialize Pulumi if needed
        if operation != IaCOperation.VALIDATE:
            # Install dependencies
            if Path(stack_dir, "requirements.txt").exists():
                pip_cmd = ["pip", "install", "-r", "requirements.txt"]
                pip_result = await self._run_command(pip_cmd, stack_dir, env)
                if pip_result.returncode != 0:
                    result.logs.append(f"Warning: pip install failed: {pip_result.stderr}")
            
            # Select or create stack
            stack_cmd = [self.pulumi_binary, "stack", "select", stack_name, "--create"]
            stack_result = await self._run_command(stack_cmd, stack_dir, env)
            if stack_result.returncode != 0:
                result.logs.append(f"Warning: stack select failed: {stack_result.stderr}")
        
        # Execute operation
        if operation == IaCOperation.VALIDATE:
            # Pulumi doesn't have a separate validate command, use preview
            cmd = [self.pulumi_binary, "preview", "--diff"]
        elif operation == IaCOperation.PLAN:
            cmd = [self.pulumi_binary, "preview", "--diff"]
        elif operation == IaCOperation.APPLY:
            cmd = [self.pulumi_binary, "up"]
            if auto_approve:
                cmd.append("--yes")
        elif operation == IaCOperation.DESTROY:
            cmd = [self.pulumi_binary, "destroy"]
            if auto_approve:
                cmd.append("--yes")
        elif operation == IaCOperation.OUTPUT:
            cmd = [self.pulumi_binary, "stack", "output", "--json"]
        elif operation == IaCOperation.REFRESH:
            cmd = [self.pulumi_binary, "refresh"]
            if auto_approve:
                cmd.append("--yes")
        else:
            raise Exception(f"Unsupported Pulumi operation: {operation}")
        
        # Add parallelism if configured
        if stack.pulumi_config and stack.pulumi_config.parallel:
            if operation in [IaCOperation.APPLY, IaCOperation.DESTROY]:
                cmd.extend(["--parallel", str(stack.pulumi_config.parallel)])
        
        # Execute command
        cmd_result = await self._run_command(cmd, stack_dir, env)
        result.output = cmd_result.stdout
        
        if cmd_result.returncode != 0:
            raise Exception(f"Pulumi {operation.value} failed: {cmd_result.stderr}")
        
        result.logs.append(f"Pulumi {operation.value} completed")
    
    def _get_pulumi_env(self, stack: InfrastructureStack) -> Dict[str, str]:
        """Get environment variables for Pulumi."""
        env = os.environ.copy()
        
        # Add Pulumi backend URL if configured
        if stack.pulumi_config and stack.pulumi_config.backend_url:
            env['PULUMI_BACKEND_URL'] = stack.pulumi_config.backend_url
        
        # Add provider-specific environment variables (same as Terraform)
        return self._get_terraform_env(stack)
    
    async def _execute_cloudformation_operation(self,
                                              stack: InfrastructureStack,
                                              operation: IaCOperation,
                                              result: InfrastructureOperation,
                                              auto_approve: bool):
        """Execute CloudFormation operation."""
        # CloudFormation operations would be implemented here
        result.logs.append(f"CloudFormation {operation.value} not yet implemented")
    
    async def _execute_arm_template_operation(self,
                                            stack: InfrastructureStack,
                                            operation: IaCOperation,
                                            result: InfrastructureOperation,
                                            auto_approve: bool):
        """Execute ARM template operation."""
        # ARM template operations would be implemented here
        result.logs.append(f"ARM template {operation.value} not yet implemented")
    
    async def _execute_deployment_manager_operation(self,
                                                  stack: InfrastructureStack,
                                                  operation: IaCOperation,
                                                  result: InfrastructureOperation,
                                                  auto_approve: bool):
        """Execute Deployment Manager operation."""
        # Deployment Manager operations would be implemented here
        result.logs.append(f"Deployment Manager {operation.value} not yet implemented")
    
    async def _execute_cdk_operation(self,
                                   stack: InfrastructureStack,
                                   operation: IaCOperation,
                                   result: InfrastructureOperation,
                                   auto_approve: bool):
        """Execute CDK operation."""
        # CDK operations would be implemented here
        result.logs.append(f"CDK {operation.value} not yet implemented")
    
    async def _execute_ansible_operation(self,
                                       stack: InfrastructureStack,
                                       operation: IaCOperation,
                                       result: InfrastructureOperation,
                                       auto_approve: bool):
        """Execute Ansible operation."""
        # Ansible operations would be implemented here
        result.logs.append(f"Ansible {operation.value} not yet implemented")
    
    async def _run_command(self, cmd: List[str], cwd: str, env: Dict[str, str]) -> subprocess.CompletedProcess:
        """Run command asynchronously."""
        logger.debug(f"Running command: {' '.join(cmd)} in {cwd}")
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=cwd,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=process.returncode,
            stdout=stdout.decode('utf-8') if stdout else '',
            stderr=stderr.decode('utf-8') if stderr else ''
        )
    
    def get_stack(self, stack_name: str) -> Optional[InfrastructureStack]:
        """Get infrastructure stack by name."""
        return self.stacks.get(stack_name)
    
    def list_stacks(self, provider: Optional[CloudProvider] = None) -> List[Dict[str, Any]]:
        """List infrastructure stacks."""
        stacks = []
        
        for stack in self.stacks.values():
            if provider is None or stack.provider == provider:
                stacks.append({
                    'name': stack.name,
                    'tool': stack.tool.value,
                    'provider': stack.provider.value,
                    'region': stack.region,
                    'environment': stack.environment,
                    'status': stack.status.value,
                    'resources_count': len(stack.resources),
                    'modules_count': len(stack.modules),
                    'created_at': stack.created_at.isoformat() if stack.created_at else None,
                    'updated_at': stack.updated_at.isoformat() if stack.updated_at else None
                })
        
        return stacks
    
    def get_operation_history(self, stack_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get operation history."""
        operations = []
        
        for op in self.operations_history:
            if stack_name is None or op.stack_name == stack_name:
                operations.append({
                    'operation': op.operation.value,
                    'stack_name': op.stack_name,
                    'success': op.success,
                    'duration': op.duration.total_seconds() if op.duration else None,
                    'resources_added': op.resources_added,
                    'resources_changed': op.resources_changed,
                    'resources_destroyed': op.resources_destroyed,
                    'error': op.error,
                    'timestamp': op.timestamp.isoformat()
                })
        
        return operations
    
    def delete_stack(self, stack_name: str) -> bool:
        """Delete infrastructure stack."""
        if stack_name not in self.stacks:
            return False
        
        stack = self.stacks[stack_name]
        
        # Remove stack directory
        if stack.working_directory and Path(stack.working_directory).exists():
            shutil.rmtree(stack.working_directory)
        
        # Remove from stacks
        del self.stacks[stack_name]
        
        logger.info(f"Infrastructure stack deleted: {stack_name}")
        return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get infrastructure manager statistics."""
        return {
            **self.stats,
            'tools_used': list(self.stats['tools_used']),
            'active_stacks': len(self.stacks),
            'tool_availability': {tool.value: available for tool, available in self.tool_availability.items()},
            'operations_history_count': len(self.operations_history)
        }
    
    async def export_infrastructure_data(self, format_type: str = 'json') -> str:
        """Export infrastructure data."""
        try:
            export_data = {
                'exported_at': datetime.utcnow().isoformat(),
                'statistics': self.get_statistics(),
                'stacks': self.list_stacks(),
                'operations_history': self.get_operation_history()[-50]  # Last 50 operations
            }
            
            if format_type == 'json':
                return json.dumps(export_data, indent=2, default=str)
            elif format_type == 'yaml':
                return yaml.dump(export_data, default_flow_style=False)
            else:
                raise ValueError(f"Unsupported export format: {format_type}")
                
        except Exception as e:
            logger.error(f"Error exporting infrastructure data: {e}")
            return json.dumps({'error': str(e)}, indent=2)