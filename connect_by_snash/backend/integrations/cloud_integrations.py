"""Cloud Service Integration Templates for Connect by Snash

Provides pre-configured integration templates for major cloud platforms
including AWS, Azure, Google Cloud, and other cloud services.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
import aiohttp
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.mgmt.resource import ResourceManagementClient
from azure.mgmt.compute import ComputeManagementClient
from azure.mgmt.storage import StorageManagementClient
from google.cloud import compute_v1, storage, bigquery
from google.oauth2 import service_account
import kubernetes
from kubernetes import client, config

from ..services.integration_service import (
    IntegrationType, AuthType, IntegrationConfig, AuthConfig,
    IntegrationRequest, IntegrationResponse, SyncDirection
)
from ..utils.security import SecurityManager
from ..utils.validation import ValidationUtils

logger = logging.getLogger(__name__)

class CloudProvider(Enum):
    """Supported cloud providers"""
    AWS = "aws"
    AZURE = "azure"
    GOOGLE_CLOUD = "google_cloud"
    DIGITAL_OCEAN = "digital_ocean"
    LINODE = "linode"
    VULTR = "vultr"
    ORACLE_CLOUD = "oracle_cloud"
    IBM_CLOUD = "ibm_cloud"
    ALIBABA_CLOUD = "alibaba_cloud"
    KUBERNETES = "kubernetes"
    DOCKER = "docker"
    TERRAFORM = "terraform"
    ANSIBLE = "ansible"

class CloudService(Enum):
    """Cloud service types"""
    COMPUTE = "compute"
    STORAGE = "storage"
    DATABASE = "database"
    NETWORKING = "networking"
    SECURITY = "security"
    MONITORING = "monitoring"
    ANALYTICS = "analytics"
    AI_ML = "ai_ml"
    SERVERLESS = "serverless"
    CONTAINER = "container"
    DEVOPS = "devops"

@dataclass
class CloudConnectionConfig:
    """Cloud connection configuration"""
    provider: CloudProvider
    region: str = "us-east-1"
    credentials_type: str = "access_key"  # access_key, service_account, managed_identity
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: int = 2
    additional_config: Dict[str, Any] = None

@dataclass
class CloudResource:
    """Cloud resource representation"""
    resource_id: str
    resource_type: str
    name: str
    status: str
    region: str
    tags: Dict[str, str] = None
    metadata: Dict[str, Any] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class CloudIntegrationTemplate:
    """Base class for cloud integration templates"""
    
    def __init__(self, provider: CloudProvider):
        self.provider = provider
        self.security_manager = SecurityManager()
        self.validator = ValidationUtils()
    
    def get_template_config(self) -> Dict[str, Any]:
        """Get integration template configuration"""
        return {
            'name': f'{self.provider.value.replace("_", " ").title()} Cloud Integration',
            'description': f'Connect to {self.provider.value.replace("_", " ").title()} cloud services',
            'integration_type': IntegrationType.CLOUD_STORAGE,
            'auth_types': self._get_supported_auth_types(),
            'configuration_schema': self._get_configuration_schema(),
            'services': self._get_supported_services(),
            'regions': self._get_supported_regions(),
            'operations': self._get_supported_operations(),
            'examples': self._get_examples()
        }
    
    def _get_supported_auth_types(self) -> List[AuthType]:
        """Get supported authentication types"""
        if self.provider == CloudProvider.AWS:
            return [AuthType.API_KEY, AuthType.OAUTH2]  # Access Key + Secret, IAM Roles
        elif self.provider == CloudProvider.AZURE:
            return [AuthType.OAUTH2, AuthType.API_KEY]  # Service Principal, Managed Identity
        elif self.provider == CloudProvider.GOOGLE_CLOUD:
            return [AuthType.OAUTH2, AuthType.API_KEY]  # Service Account, OAuth2
        else:
            return [AuthType.API_KEY, AuthType.OAUTH2]
    
    def _get_configuration_schema(self) -> Dict[str, Any]:
        """Get configuration schema"""
        base_schema = {
            'type': 'object',
            'properties': {
                'region': {
                    'type': 'string',
                    'description': 'Cloud region',
                    'default': self._get_default_region()
                },
                'timeout': {
                    'type': 'integer',
                    'description': 'Request timeout in seconds',
                    'default': 30
                },
                'retry_attempts': {
                    'type': 'integer',
                    'description': 'Number of retry attempts',
                    'default': 3
                }
            },
            'required': ['region']
        }
        
        # Add provider-specific properties
        if self.provider == CloudProvider.AWS:
            base_schema['properties'].update({
                'aws_access_key_id': {'type': 'string', 'description': 'AWS Access Key ID'},
                'aws_secret_access_key': {'type': 'string', 'description': 'AWS Secret Access Key'},
                'role_arn': {'type': 'string', 'description': 'IAM Role ARN (optional)'}
            })
        elif self.provider == CloudProvider.AZURE:
            base_schema['properties'].update({
                'subscription_id': {'type': 'string', 'description': 'Azure Subscription ID'},
                'tenant_id': {'type': 'string', 'description': 'Azure Tenant ID'},
                'client_id': {'type': 'string', 'description': 'Azure Client ID'},
                'client_secret': {'type': 'string', 'description': 'Azure Client Secret'}
            })
        elif self.provider == CloudProvider.GOOGLE_CLOUD:
            base_schema['properties'].update({
                'project_id': {'type': 'string', 'description': 'Google Cloud Project ID'},
                'service_account_key': {'type': 'string', 'description': 'Service Account Key JSON'}
            })
        
        return base_schema
    
    def _get_default_region(self) -> str:
        """Get default region for provider"""
        defaults = {
            CloudProvider.AWS: "us-east-1",
            CloudProvider.AZURE: "eastus",
            CloudProvider.GOOGLE_CLOUD: "us-central1",
            CloudProvider.DIGITAL_OCEAN: "nyc1"
        }
        return defaults.get(self.provider, "us-east-1")
    
    def _get_supported_services(self) -> List[str]:
        """Get supported cloud services"""
        return []
    
    def _get_supported_regions(self) -> List[str]:
        """Get supported regions"""
        return []
    
    def _get_supported_operations(self) -> List[Dict[str, Any]]:
        """Get supported operations"""
        return []
    
    def _get_examples(self) -> List[Dict[str, Any]]:
        """Get usage examples"""
        return []

class AWSIntegration(CloudIntegrationTemplate):
    """Amazon Web Services integration"""
    
    def __init__(self):
        super().__init__(CloudProvider.AWS)
    
    def _get_supported_services(self) -> List[str]:
        """Get supported AWS services"""
        return [
            'ec2', 's3', 'rds', 'lambda', 'ecs', 'eks', 'cloudformation',
            'cloudwatch', 'iam', 'vpc', 'route53', 'elb', 'autoscaling',
            'sns', 'sqs', 'dynamodb', 'redshift', 'elasticsearch',
            'kinesis', 'apigateway', 'cognito', 'secrets_manager'
        ]
    
    def _get_supported_regions(self) -> List[str]:
        """Get supported AWS regions"""
        return [
            'us-east-1', 'us-east-2', 'us-west-1', 'us-west-2',
            'eu-west-1', 'eu-west-2', 'eu-central-1', 'ap-southeast-1',
            'ap-southeast-2', 'ap-northeast-1', 'ap-northeast-2',
            'sa-east-1', 'ca-central-1'
        ]
    
    def _get_supported_operations(self) -> List[Dict[str, Any]]:
        """Get supported AWS operations"""
        return [
            {
                'name': 'list_ec2_instances',
                'service': 'ec2',
                'description': 'List EC2 instances',
                'parameters': {'filters': 'object', 'max_results': 'integer'}
            },
            {
                'name': 'list_s3_buckets',
                'service': 's3',
                'description': 'List S3 buckets',
                'parameters': {}
            },
            {
                'name': 'list_rds_instances',
                'service': 'rds',
                'description': 'List RDS instances',
                'parameters': {'filters': 'object'}
            },
            {
                'name': 'list_lambda_functions',
                'service': 'lambda',
                'description': 'List Lambda functions',
                'parameters': {'max_items': 'integer'}
            },
            {
                'name': 'get_cloudwatch_metrics',
                'service': 'cloudwatch',
                'description': 'Get CloudWatch metrics',
                'parameters': {
                    'namespace': 'string',
                    'metric_name': 'string',
                    'start_time': 'datetime',
                    'end_time': 'datetime'
                }
            }
        ]
    
    def _get_examples(self) -> List[Dict[str, Any]]:
        """Get AWS usage examples"""
        return [
            {
                'name': 'List Running EC2 Instances',
                'description': 'Get all running EC2 instances',
                'request': {
                    'operation': 'list_ec2_instances',
                    'parameters': {
                        'filters': [{'Name': 'instance-state-name', 'Values': ['running']}]
                    }
                }
            },
            {
                'name': 'Get S3 Bucket List',
                'description': 'Retrieve all S3 buckets',
                'request': {
                    'operation': 'list_s3_buckets',
                    'parameters': {}
                }
            }
        ]
    
    def create_client(self, service: str, config: CloudConnectionConfig, credentials: Dict[str, Any]) -> Any:
        """Create AWS service client"""
        try:
            session = boto3.Session(
                aws_access_key_id=credentials.get('aws_access_key_id'),
                aws_secret_access_key=credentials.get('aws_secret_access_key'),
                region_name=config.region
            )
            
            # Assume role if specified
            if credentials.get('role_arn'):
                sts_client = session.client('sts')
                assumed_role = sts_client.assume_role(
                    RoleArn=credentials['role_arn'],
                    RoleSessionName='ConnectBySnashSession'
                )
                
                session = boto3.Session(
                    aws_access_key_id=assumed_role['Credentials']['AccessKeyId'],
                    aws_secret_access_key=assumed_role['Credentials']['SecretAccessKey'],
                    aws_session_token=assumed_role['Credentials']['SessionToken'],
                    region_name=config.region
                )
            
            return session.client(service)
        
        except Exception as e:
            logger.error(f"AWS client creation failed: {e}")
            raise
    
    def execute_operation(self, client: Any, operation: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute AWS operation"""
        try:
            if operation == 'list_ec2_instances':
                response = client.describe_instances(**parameters)
                instances = []
                
                for reservation in response['Reservations']:
                    for instance in reservation['Instances']:
                        instances.append({
                            'instance_id': instance['InstanceId'],
                            'instance_type': instance['InstanceType'],
                            'state': instance['State']['Name'],
                            'launch_time': instance['LaunchTime'].isoformat(),
                            'tags': {tag['Key']: tag['Value'] for tag in instance.get('Tags', [])}
                        })
                
                return {'success': True, 'data': instances, 'count': len(instances)}
            
            elif operation == 'list_s3_buckets':
                response = client.list_buckets()
                buckets = [
                    {
                        'name': bucket['Name'],
                        'creation_date': bucket['CreationDate'].isoformat()
                    }
                    for bucket in response['Buckets']
                ]
                
                return {'success': True, 'data': buckets, 'count': len(buckets)}
            
            elif operation == 'list_lambda_functions':
                response = client.list_functions(**parameters)
                functions = [
                    {
                        'function_name': func['FunctionName'],
                        'runtime': func['Runtime'],
                        'handler': func['Handler'],
                        'code_size': func['CodeSize'],
                        'last_modified': func['LastModified']
                    }
                    for func in response['Functions']
                ]
                
                return {'success': True, 'data': functions, 'count': len(functions)}
            
            else:
                raise ValueError(f"Unsupported operation: {operation}")
        
        except ClientError as e:
            logger.error(f"AWS operation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
        except Exception as e:
            logger.error(f"AWS operation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__
            }

class AzureIntegration(CloudIntegrationTemplate):
    """Microsoft Azure integration"""
    
    def __init__(self):
        super().__init__(CloudProvider.AZURE)
    
    def _get_supported_services(self) -> List[str]:
        """Get supported Azure services"""
        return [
            'compute', 'storage', 'sql', 'cosmosdb', 'keyvault',
            'monitor', 'network', 'resource', 'webapp', 'functions',
            'aks', 'container_registry', 'service_bus', 'event_hub'
        ]
    
    def _get_supported_regions(self) -> List[str]:
        """Get supported Azure regions"""
        return [
            'eastus', 'eastus2', 'westus', 'westus2', 'centralus',
            'northeurope', 'westeurope', 'southeastasia', 'eastasia',
            'japaneast', 'japanwest', 'australiaeast', 'australiasoutheast'
        ]
    
    def _get_supported_operations(self) -> List[Dict[str, Any]]:
        """Get supported Azure operations"""
        return [
            {
                'name': 'list_virtual_machines',
                'service': 'compute',
                'description': 'List virtual machines',
                'parameters': {'resource_group': 'string'}
            },
            {
                'name': 'list_storage_accounts',
                'service': 'storage',
                'description': 'List storage accounts',
                'parameters': {'resource_group': 'string'}
            },
            {
                'name': 'list_resource_groups',
                'service': 'resource',
                'description': 'List resource groups',
                'parameters': {}
            }
        ]
    
    def create_client(self, service: str, config: CloudConnectionConfig, credentials: Dict[str, Any]) -> Any:
        """Create Azure service client"""
        try:
            credential = ClientSecretCredential(
                tenant_id=credentials['tenant_id'],
                client_id=credentials['client_id'],
                client_secret=credentials['client_secret']
            )
            
            subscription_id = credentials['subscription_id']
            
            if service == 'compute':
                return ComputeManagementClient(credential, subscription_id)
            elif service == 'storage':
                return StorageManagementClient(credential, subscription_id)
            elif service == 'resource':
                return ResourceManagementClient(credential, subscription_id)
            else:
                raise ValueError(f"Unsupported Azure service: {service}")
        
        except Exception as e:
            logger.error(f"Azure client creation failed: {e}")
            raise

class GoogleCloudIntegration(CloudIntegrationTemplate):
    """Google Cloud Platform integration"""
    
    def __init__(self):
        super().__init__(CloudProvider.GOOGLE_CLOUD)
    
    def _get_supported_services(self) -> List[str]:
        """Get supported Google Cloud services"""
        return [
            'compute', 'storage', 'bigquery', 'cloud_sql', 'firestore',
            'cloud_functions', 'cloud_run', 'gke', 'pub_sub',
            'cloud_monitoring', 'cloud_logging', 'iam'
        ]
    
    def _get_supported_regions(self) -> List[str]:
        """Get supported Google Cloud regions"""
        return [
            'us-central1', 'us-east1', 'us-west1', 'us-west2',
            'europe-west1', 'europe-west2', 'europe-west3',
            'asia-east1', 'asia-southeast1', 'asia-northeast1'
        ]
    
    def _get_supported_operations(self) -> List[Dict[str, Any]]:
        """Get supported Google Cloud operations"""
        return [
            {
                'name': 'list_compute_instances',
                'service': 'compute',
                'description': 'List Compute Engine instances',
                'parameters': {'zone': 'string', 'filter': 'string'}
            },
            {
                'name': 'list_storage_buckets',
                'service': 'storage',
                'description': 'List Cloud Storage buckets',
                'parameters': {}
            },
            {
                'name': 'list_bigquery_datasets',
                'service': 'bigquery',
                'description': 'List BigQuery datasets',
                'parameters': {}
            }
        ]
    
    def create_client(self, service: str, config: CloudConnectionConfig, credentials: Dict[str, Any]) -> Any:
        """Create Google Cloud service client"""
        try:
            # Parse service account key
            service_account_info = json.loads(credentials['service_account_key'])
            creds = service_account.Credentials.from_service_account_info(service_account_info)
            
            project_id = credentials['project_id']
            
            if service == 'compute':
                return compute_v1.InstancesClient(credentials=creds)
            elif service == 'storage':
                return storage.Client(credentials=creds, project=project_id)
            elif service == 'bigquery':
                return bigquery.Client(credentials=creds, project=project_id)
            else:
                raise ValueError(f"Unsupported Google Cloud service: {service}")
        
        except Exception as e:
            logger.error(f"Google Cloud client creation failed: {e}")
            raise

class KubernetesIntegration(CloudIntegrationTemplate):
    """Kubernetes cluster integration"""
    
    def __init__(self):
        super().__init__(CloudProvider.KUBERNETES)
    
    def _get_supported_auth_types(self) -> List[AuthType]:
        """Kubernetes supports various auth methods"""
        return [AuthType.API_KEY, AuthType.OAUTH2, AuthType.BASIC_AUTH]
    
    def _get_supported_operations(self) -> List[Dict[str, Any]]:
        """Get supported Kubernetes operations"""
        return [
            {
                'name': 'list_pods',
                'description': 'List pods in namespace',
                'parameters': {'namespace': 'string', 'label_selector': 'string'}
            },
            {
                'name': 'list_services',
                'description': 'List services in namespace',
                'parameters': {'namespace': 'string'}
            },
            {
                'name': 'list_deployments',
                'description': 'List deployments in namespace',
                'parameters': {'namespace': 'string'}
            },
            {
                'name': 'get_cluster_info',
                'description': 'Get cluster information',
                'parameters': {}
            }
        ]
    
    def create_client(self, config: CloudConnectionConfig, credentials: Dict[str, Any]) -> Any:
        """Create Kubernetes client"""
        try:
            # Load kubeconfig or use in-cluster config
            if credentials.get('kubeconfig'):
                config.load_kube_config_from_dict(json.loads(credentials['kubeconfig']))
            else:
                config.load_incluster_config()
            
            return client.ApiClient()
        
        except Exception as e:
            logger.error(f"Kubernetes client creation failed: {e}")
            raise

class CloudIntegrationFactory:
    """Factory for creating cloud integrations"""
    
    _integrations = {
        CloudProvider.AWS: AWSIntegration,
        CloudProvider.AZURE: AzureIntegration,
        CloudProvider.GOOGLE_CLOUD: GoogleCloudIntegration,
        CloudProvider.KUBERNETES: KubernetesIntegration,
        # Add more cloud integrations here
    }
    
    @classmethod
    def create_integration(cls, provider: CloudProvider) -> CloudIntegrationTemplate:
        """Create cloud integration instance"""
        integration_class = cls._integrations.get(provider)
        if not integration_class:
            raise ValueError(f"Unsupported cloud provider: {provider}")
        
        return integration_class()
    
    @classmethod
    def get_supported_providers(cls) -> List[CloudProvider]:
        """Get list of supported cloud providers"""
        return list(cls._integrations.keys())
    
    @classmethod
    def get_all_templates(cls) -> Dict[str, Dict[str, Any]]:
        """Get all cloud integration templates"""
        templates = {}
        
        for provider in cls._integrations.keys():
            integration = cls.create_integration(provider)
            templates[f"cloud_{provider.value}"] = integration.get_template_config()
        
        return templates

class CloudResourceManager:
    """Manage cloud resources across providers"""
    
    def __init__(self):
        self.integrations = {}
        self.security_manager = SecurityManager()
    
    def add_integration(self, provider: CloudProvider, config: CloudConnectionConfig, 
                      credentials: Dict[str, Any]) -> str:
        """Add cloud integration"""
        try:
            integration = CloudIntegrationFactory.create_integration(provider)
            integration_id = f"{provider.value}_{config.region}_{datetime.utcnow().timestamp()}"
            
            self.integrations[integration_id] = {
                'integration': integration,
                'config': config,
                'credentials': self.security_manager.encrypt_data(json.dumps(credentials)),
                'created_at': datetime.utcnow()
            }
            
            return integration_id
        
        except Exception as e:
            logger.error(f"Failed to add cloud integration: {e}")
            raise
    
    def list_resources(self, integration_id: str, resource_type: str, 
                      filters: Dict[str, Any] = None) -> List[CloudResource]:
        """List cloud resources"""
        try:
            if integration_id not in self.integrations:
                raise ValueError("Integration not found")
            
            integration_data = self.integrations[integration_id]
            integration = integration_data['integration']
            config = integration_data['config']
            credentials = json.loads(
                self.security_manager.decrypt_data(integration_data['credentials'])
            )
            
            # Implementation depends on specific provider and resource type
            # This is a simplified example
            resources = []
            
            if isinstance(integration, AWSIntegration) and resource_type == 'ec2':
                client = integration.create_client('ec2', config, credentials)
                result = integration.execute_operation(client, 'list_ec2_instances', filters or {})
                
                if result['success']:
                    for instance in result['data']:
                        resources.append(CloudResource(
                            resource_id=instance['instance_id'],
                            resource_type='ec2_instance',
                            name=instance.get('tags', {}).get('Name', instance['instance_id']),
                            status=instance['state'],
                            region=config.region,
                            tags=instance.get('tags', {}),
                            metadata=instance
                        ))
            
            return resources
        
        except Exception as e:
            logger.error(f"Failed to list cloud resources: {e}")
            raise
    
    def get_resource_metrics(self, integration_id: str, resource_id: str, 
                           metric_name: str, start_time: datetime, 
                           end_time: datetime) -> Dict[str, Any]:
        """Get resource metrics"""
        try:
            if integration_id not in self.integrations:
                raise ValueError("Integration not found")
            
            integration_data = self.integrations[integration_id]
            integration = integration_data['integration']
            config = integration_data['config']
            credentials = json.loads(
                self.security_manager.decrypt_data(integration_data['credentials'])
            )
            
            # Implementation for getting metrics
            # This would vary by provider and resource type
            
            return {
                'resource_id': resource_id,
                'metric_name': metric_name,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'data_points': []  # Actual metric data would go here
            }
        
        except Exception as e:
            logger.error(f"Failed to get resource metrics: {e}")
            raise

# Export templates for integration service
def get_cloud_integration_templates() -> Dict[str, Dict[str, Any]]:
    """Get all cloud integration templates"""
    return CloudIntegrationFactory.get_all_templates()

def get_cloud_resource_manager() -> CloudResourceManager:
    """Get cloud resource manager instance"""
    return CloudResourceManager()