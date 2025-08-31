"""Integration Registry for Connect by Snash

Centralized registry for managing all integration templates, connectors,
and providing a unified interface for integration discovery and management.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union, Type
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
from pathlib import Path
import importlib
import inspect

from .database_integrations import (
    DatabaseIntegrationFactory, DatabaseType,
    get_database_integration_templates
)
from .saas_integrations import (
    SaaSIntegrationFactory, SaaSPlatform,
    get_saas_integration_templates, get_webhook_handler
)
from .cloud_integrations import (
    CloudIntegrationFactory, CloudProvider,
    get_cloud_integration_templates, get_cloud_resource_manager
)
from ..services.integration_service import (
    IntegrationType, AuthType, IntegrationConfig, AuthConfig,
    IntegrationRequest, IntegrationResponse, SyncDirection
)
from ..utils.security import SecurityManager
from ..utils.validation import ValidationUtils
from ..utils.cache import CacheManager

logger = logging.getLogger(__name__)

class IntegrationCategory(Enum):
    """Integration categories"""
    DATABASE = "database"
    SAAS = "saas"
    CLOUD = "cloud"
    API = "api"
    FILE = "file"
    MESSAGING = "messaging"
    ANALYTICS = "analytics"
    SECURITY = "security"
    CUSTOM = "custom"

class IntegrationStatus(Enum):
    """Integration template status"""
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    BETA = "beta"
    EXPERIMENTAL = "experimental"
    DISABLED = "disabled"

@dataclass
class IntegrationTemplate:
    """Integration template metadata"""
    template_id: str
    name: str
    description: str
    category: IntegrationCategory
    integration_type: IntegrationType
    version: str
    status: IntegrationStatus
    auth_types: List[AuthType]
    configuration_schema: Dict[str, Any]
    capabilities: List[str]
    tags: List[str]
    documentation_url: Optional[str] = None
    icon_url: Optional[str] = None
    vendor: Optional[str] = None
    pricing_model: Optional[str] = None
    rate_limits: Optional[Dict[str, Any]] = None
    examples: List[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

@dataclass
class IntegrationMetrics:
    """Integration usage metrics"""
    template_id: str
    total_installations: int = 0
    active_connections: int = 0
    success_rate: float = 0.0
    avg_response_time: float = 0.0
    error_count: int = 0
    last_used: Optional[datetime] = None
    popularity_score: float = 0.0

@dataclass
class IntegrationSearchFilter:
    """Search filter for integrations"""
    category: Optional[IntegrationCategory] = None
    integration_type: Optional[IntegrationType] = None
    auth_type: Optional[AuthType] = None
    status: Optional[IntegrationStatus] = None
    tags: Optional[List[str]] = None
    vendor: Optional[str] = None
    search_query: Optional[str] = None
    min_popularity: Optional[float] = None
    max_response_time: Optional[float] = None

class IntegrationRegistry:
    """Central registry for all integration templates"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.templates: Dict[str, IntegrationTemplate] = {}
        self.metrics: Dict[str, IntegrationMetrics] = {}
        self.factories: Dict[IntegrationCategory, Any] = {}
        self.cache_manager = CacheManager()
        self.security_manager = SecurityManager()
        self.validator = ValidationUtils()
        
        # Initialize registry
        self._initialize_registry()
    
    def _initialize_registry(self):
        """Initialize the integration registry"""
        try:
            # Register built-in integration factories
            self.factories[IntegrationCategory.DATABASE] = DatabaseIntegrationFactory
            self.factories[IntegrationCategory.SAAS] = SaaSIntegrationFactory
            self.factories[IntegrationCategory.CLOUD] = CloudIntegrationFactory
            
            # Load all integration templates
            self._load_database_templates()
            self._load_saas_templates()
            self._load_cloud_templates()
            self._load_custom_templates()
            
            # Initialize metrics
            self._initialize_metrics()
            
            logger.info(f"Integration registry initialized with {len(self.templates)} templates")
        
        except Exception as e:
            logger.error(f"Failed to initialize integration registry: {e}")
            raise
    
    def _load_database_templates(self):
        """Load database integration templates"""
        try:
            db_templates = get_database_integration_templates()
            
            for template_id, template_config in db_templates.items():
                self.templates[template_id] = IntegrationTemplate(
                    template_id=template_id,
                    name=template_config['name'],
                    description=template_config['description'],
                    category=IntegrationCategory.DATABASE,
                    integration_type=template_config['integration_type'],
                    version="1.0.0",
                    status=IntegrationStatus.ACTIVE,
                    auth_types=template_config['auth_types'],
                    configuration_schema=template_config['configuration_schema'],
                    capabilities=template_config.get('capabilities', []),
                    tags=['database', 'data', 'storage'],
                    examples=template_config.get('examples', []),
                    created_at=datetime.utcnow()
                )
            
            logger.info(f"Loaded {len(db_templates)} database templates")
        
        except Exception as e:
            logger.error(f"Failed to load database templates: {e}")
    
    def _load_saas_templates(self):
        """Load SaaS integration templates"""
        try:
            saas_templates = get_saas_integration_templates()
            
            for template_id, template_config in saas_templates.items():
                # Extract vendor from platform name
                vendor_map = {
                    'salesforce': 'Salesforce',
                    'hubspot': 'HubSpot',
                    'slack': 'Slack Technologies',
                    'github': 'GitHub',
                    'stripe': 'Stripe'
                }
                
                platform_name = template_id.replace('saas_', '')
                vendor = vendor_map.get(platform_name, platform_name.title())
                
                self.templates[template_id] = IntegrationTemplate(
                    template_id=template_id,
                    name=template_config['name'],
                    description=template_config['description'],
                    category=IntegrationCategory.SAAS,
                    integration_type=template_config['integration_type'],
                    version="1.0.0",
                    status=IntegrationStatus.ACTIVE,
                    auth_types=template_config['auth_types'],
                    configuration_schema=template_config['configuration_schema'],
                    capabilities=template_config.get('endpoints', []),
                    tags=['saas', 'api', 'cloud'],
                    vendor=vendor,
                    examples=template_config.get('examples', []),
                    created_at=datetime.utcnow()
                )
            
            logger.info(f"Loaded {len(saas_templates)} SaaS templates")
        
        except Exception as e:
            logger.error(f"Failed to load SaaS templates: {e}")
    
    def _load_cloud_templates(self):
        """Load cloud integration templates"""
        try:
            cloud_templates = get_cloud_integration_templates()
            
            for template_id, template_config in cloud_templates.items():
                # Extract vendor from provider name
                vendor_map = {
                    'aws': 'Amazon Web Services',
                    'azure': 'Microsoft',
                    'google_cloud': 'Google',
                    'kubernetes': 'Cloud Native Computing Foundation'
                }
                
                provider_name = template_id.replace('cloud_', '')
                vendor = vendor_map.get(provider_name, provider_name.title())
                
                self.templates[template_id] = IntegrationTemplate(
                    template_id=template_id,
                    name=template_config['name'],
                    description=template_config['description'],
                    category=IntegrationCategory.CLOUD,
                    integration_type=template_config['integration_type'],
                    version="1.0.0",
                    status=IntegrationStatus.ACTIVE,
                    auth_types=template_config['auth_types'],
                    configuration_schema=template_config['configuration_schema'],
                    capabilities=template_config.get('services', []),
                    tags=['cloud', 'infrastructure', 'devops'],
                    vendor=vendor,
                    examples=template_config.get('examples', []),
                    created_at=datetime.utcnow()
                )
            
            logger.info(f"Loaded {len(cloud_templates)} cloud templates")
        
        except Exception as e:
            logger.error(f"Failed to load cloud templates: {e}")
    
    def _load_custom_templates(self):
        """Load custom integration templates from plugins directory"""
        try:
            # Look for custom integration plugins
            plugins_dir = Path(self.config.get('plugins_directory', 'plugins/integrations'))
            
            if not plugins_dir.exists():
                logger.info("No custom integrations directory found")
                return
            
            custom_count = 0
            for plugin_file in plugins_dir.glob('*.py'):
                if plugin_file.name.startswith('_'):
                    continue
                
                try:
                    # Dynamically import plugin
                    spec = importlib.util.spec_from_file_location(
                        plugin_file.stem, plugin_file
                    )
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    
                    # Look for integration template function
                    if hasattr(module, 'get_integration_template'):
                        template_config = module.get_integration_template()
                        template_id = f"custom_{plugin_file.stem}"
                        
                        self.templates[template_id] = IntegrationTemplate(
                            template_id=template_id,
                            name=template_config['name'],
                            description=template_config['description'],
                            category=IntegrationCategory.CUSTOM,
                            integration_type=template_config.get('integration_type', IntegrationType.API),
                            version=template_config.get('version', '1.0.0'),
                            status=IntegrationStatus.ACTIVE,
                            auth_types=template_config.get('auth_types', [AuthType.API_KEY]),
                            configuration_schema=template_config.get('configuration_schema', {}),
                            capabilities=template_config.get('capabilities', []),
                            tags=template_config.get('tags', ['custom']),
                            examples=template_config.get('examples', []),
                            created_at=datetime.utcnow()
                        )
                        
                        custom_count += 1
                
                except Exception as e:
                    logger.warning(f"Failed to load custom integration {plugin_file}: {e}")
            
            logger.info(f"Loaded {custom_count} custom templates")
        
        except Exception as e:
            logger.error(f"Failed to load custom templates: {e}")
    
    def _initialize_metrics(self):
        """Initialize metrics for all templates"""
        for template_id in self.templates.keys():
            self.metrics[template_id] = IntegrationMetrics(
                template_id=template_id
            )
    
    def get_template(self, template_id: str) -> Optional[IntegrationTemplate]:
        """Get integration template by ID"""
        return self.templates.get(template_id)
    
    def list_templates(self, filter_criteria: Optional[IntegrationSearchFilter] = None) -> List[IntegrationTemplate]:
        """List integration templates with optional filtering"""
        templates = list(self.templates.values())
        
        if not filter_criteria:
            return templates
        
        # Apply filters
        if filter_criteria.category:
            templates = [t for t in templates if t.category == filter_criteria.category]
        
        if filter_criteria.integration_type:
            templates = [t for t in templates if t.integration_type == filter_criteria.integration_type]
        
        if filter_criteria.auth_type:
            templates = [t for t in templates if filter_criteria.auth_type in t.auth_types]
        
        if filter_criteria.status:
            templates = [t for t in templates if t.status == filter_criteria.status]
        
        if filter_criteria.vendor:
            templates = [t for t in templates if t.vendor and filter_criteria.vendor.lower() in t.vendor.lower()]
        
        if filter_criteria.tags:
            templates = [
                t for t in templates 
                if any(tag in t.tags for tag in filter_criteria.tags)
            ]
        
        if filter_criteria.search_query:
            query = filter_criteria.search_query.lower()
            templates = [
                t for t in templates
                if (query in t.name.lower() or 
                    query in t.description.lower() or
                    any(query in tag for tag in t.tags))
            ]
        
        if filter_criteria.min_popularity:
            templates = [
                t for t in templates
                if self.metrics.get(t.template_id, IntegrationMetrics(t.template_id)).popularity_score >= filter_criteria.min_popularity
            ]
        
        return templates
    
    def search_templates(self, query: str, limit: int = 20) -> List[IntegrationTemplate]:
        """Search integration templates"""
        filter_criteria = IntegrationSearchFilter(search_query=query)
        results = self.list_templates(filter_criteria)
        
        # Sort by relevance (popularity score)
        results.sort(
            key=lambda t: self.metrics.get(t.template_id, IntegrationMetrics(t.template_id)).popularity_score,
            reverse=True
        )
        
        return results[:limit]
    
    def get_popular_templates(self, limit: int = 10) -> List[IntegrationTemplate]:
        """Get most popular integration templates"""
        templates = list(self.templates.values())
        
        # Sort by popularity score
        templates.sort(
            key=lambda t: self.metrics.get(t.template_id, IntegrationMetrics(t.template_id)).popularity_score,
            reverse=True
        )
        
        return templates[:limit]
    
    def get_templates_by_category(self, category: IntegrationCategory) -> List[IntegrationTemplate]:
        """Get templates by category"""
        return [t for t in self.templates.values() if t.category == category]
    
    def get_template_metrics(self, template_id: str) -> Optional[IntegrationMetrics]:
        """Get metrics for a template"""
        return self.metrics.get(template_id)
    
    def update_template_metrics(self, template_id: str, **kwargs):
        """Update template metrics"""
        if template_id in self.metrics:
            metrics = self.metrics[template_id]
            
            for key, value in kwargs.items():
                if hasattr(metrics, key):
                    setattr(metrics, key, value)
            
            # Update popularity score based on various factors
            self._calculate_popularity_score(template_id)
    
    def _calculate_popularity_score(self, template_id: str):
        """Calculate popularity score for a template"""
        metrics = self.metrics.get(template_id)
        if not metrics:
            return
        
        # Factors for popularity score
        installation_weight = 0.4
        success_rate_weight = 0.3
        response_time_weight = 0.2
        recency_weight = 0.1
        
        # Normalize values
        max_installations = max(
            (m.total_installations for m in self.metrics.values()),
            default=1
        )
        
        installation_score = metrics.total_installations / max_installations
        success_score = metrics.success_rate
        
        # Lower response time is better
        response_score = max(0, 1 - (metrics.avg_response_time / 10000))  # Normalize to 10s
        
        # Recency score based on last usage
        recency_score = 0.5  # Default
        if metrics.last_used:
            days_since_use = (datetime.utcnow() - metrics.last_used).days
            recency_score = max(0, 1 - (days_since_use / 365))  # Decay over a year
        
        # Calculate weighted score
        popularity_score = (
            installation_score * installation_weight +
            success_score * success_rate_weight +
            response_score * response_time_weight +
            recency_score * recency_weight
        )
        
        metrics.popularity_score = popularity_score
    
    def register_custom_template(self, template: IntegrationTemplate) -> bool:
        """Register a custom integration template"""
        try:
            # Validate template
            if not template.template_id or template.template_id in self.templates:
                raise ValueError("Invalid or duplicate template ID")
            
            # Validate configuration schema
            if not self.validator.validate_json_schema(template.configuration_schema):
                raise ValueError("Invalid configuration schema")
            
            # Register template
            self.templates[template.template_id] = template
            self.metrics[template.template_id] = IntegrationMetrics(template.template_id)
            
            logger.info(f"Registered custom template: {template.template_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to register custom template: {e}")
            return False
    
    def unregister_template(self, template_id: str) -> bool:
        """Unregister an integration template"""
        try:
            if template_id in self.templates:
                del self.templates[template_id]
            
            if template_id in self.metrics:
                del self.metrics[template_id]
            
            logger.info(f"Unregistered template: {template_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to unregister template: {e}")
            return False
    
    def validate_template_config(self, template_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate configuration against template schema"""
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Template not found: {template_id}")
        
        # Validate against JSON schema
        validation_result = self.validator.validate_against_schema(
            config, template.configuration_schema
        )
        
        return validation_result
    
    def get_integration_factory(self, category: IntegrationCategory) -> Optional[Any]:
        """Get integration factory for category"""
        return self.factories.get(category)
    
    def export_registry(self) -> Dict[str, Any]:
        """Export registry data"""
        return {
            'templates': {
                template_id: asdict(template)
                for template_id, template in self.templates.items()
            },
            'metrics': {
                template_id: asdict(metrics)
                for template_id, metrics in self.metrics.items()
            },
            'exported_at': datetime.utcnow().isoformat()
        }
    
    def import_registry(self, data: Dict[str, Any]) -> bool:
        """Import registry data"""
        try:
            # Import templates
            for template_id, template_data in data.get('templates', {}).items():
                template = IntegrationTemplate(**template_data)
                self.templates[template_id] = template
            
            # Import metrics
            for template_id, metrics_data in data.get('metrics', {}).items():
                metrics = IntegrationMetrics(**metrics_data)
                self.metrics[template_id] = metrics
            
            logger.info(f"Imported registry with {len(self.templates)} templates")
            return True
        
        except Exception as e:
            logger.error(f"Failed to import registry: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get registry statistics"""
        category_counts = {}
        status_counts = {}
        auth_type_counts = {}
        
        for template in self.templates.values():
            # Count by category
            category_counts[template.category.value] = category_counts.get(template.category.value, 0) + 1
            
            # Count by status
            status_counts[template.status.value] = status_counts.get(template.status.value, 0) + 1
            
            # Count by auth types
            for auth_type in template.auth_types:
                auth_type_counts[auth_type.value] = auth_type_counts.get(auth_type.value, 0) + 1
        
        total_installations = sum(m.total_installations for m in self.metrics.values())
        total_active = sum(m.active_connections for m in self.metrics.values())
        avg_success_rate = sum(m.success_rate for m in self.metrics.values()) / len(self.metrics) if self.metrics else 0
        
        return {
            'total_templates': len(self.templates),
            'category_distribution': category_counts,
            'status_distribution': status_counts,
            'auth_type_distribution': auth_type_counts,
            'total_installations': total_installations,
            'total_active_connections': total_active,
            'average_success_rate': avg_success_rate,
            'last_updated': datetime.utcnow().isoformat()
        }

# Global registry instance
_integration_registry = None

def get_integration_registry(config: Optional[Dict[str, Any]] = None) -> IntegrationRegistry:
    """Get singleton integration registry instance"""
    global _integration_registry
    
    if _integration_registry is None:
        _integration_registry = IntegrationRegistry(config)
    
    return _integration_registry

# Convenience functions
def search_integrations(query: str, limit: int = 20) -> List[IntegrationTemplate]:
    """Search for integration templates"""
    registry = get_integration_registry()
    return registry.search_templates(query, limit)

def get_popular_integrations(limit: int = 10) -> List[IntegrationTemplate]:
    """Get popular integration templates"""
    registry = get_integration_registry()
    return registry.get_popular_templates(limit)

def get_integrations_by_category(category: IntegrationCategory) -> List[IntegrationTemplate]:
    """Get integrations by category"""
    registry = get_integration_registry()
    return registry.get_templates_by_category(category)

def validate_integration_config(template_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate integration configuration"""
    registry = get_integration_registry()
    return registry.validate_template_config(template_id, config)