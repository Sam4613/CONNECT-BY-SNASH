"""Plugin Registry System

Central registry for managing all plugins including:
- Plugin discovery and registration
- Dependency resolution
- Plugin lifecycle management
- Configuration validation
- Health monitoring
- Plugin marketplace integration
"""

import asyncio
import json
import logging
import importlib
import inspect
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, Set, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import pkg_resources
import sys

from .base import BasePlugin, PluginMetadata, PluginStatus
from .llm_providers import LLMProviderPlugin
from .agent_extensions import AgentExtensionPlugin
from .workflow_components import WorkflowComponentPlugin
from .integrations import IntegrationPlugin

logger = logging.getLogger(__name__)


class PluginCategory(Enum):
    """Plugin categories"""
    LLM_PROVIDER = "llm_provider"
    AGENT_EXTENSION = "agent_extension"
    WORKFLOW_COMPONENT = "workflow_component"
    INTEGRATION = "integration"
    CUSTOM = "custom"


@dataclass
class PluginRegistration:
    """Plugin registration information"""
    plugin_class: Type[BasePlugin]
    metadata: PluginMetadata
    category: PluginCategory
    instance: Optional[BasePlugin] = None
    config: Dict[str, Any] = field(default_factory=dict)
    dependencies_resolved: bool = False
    last_health_check: Optional[datetime] = None
    health_status: bool = True
    error_count: int = 0
    last_error: Optional[str] = None


@dataclass
class PluginDependency:
    """Plugin dependency information"""
    name: str
    version: Optional[str] = None
    optional: bool = False
    installed: bool = False
    available_version: Optional[str] = None


class PluginRegistry:
    """Central plugin registry"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.plugins: Dict[str, PluginRegistration] = {}
        self.categories: Dict[PluginCategory, List[str]] = {
            category: [] for category in PluginCategory
        }
        self.plugin_paths: List[Path] = []
        self.auto_discovery: bool = self.config.get('auto_discovery', True)
        self.health_check_interval: int = self.config.get('health_check_interval', 300)  # 5 minutes
        self.max_error_count: int = self.config.get('max_error_count', 5)
        self._health_check_task: Optional[asyncio.Task] = None
        self._initialized = False
        
        # Plugin event callbacks
        self._event_callbacks: Dict[str, List[Callable]] = {
            'plugin_loaded': [],
            'plugin_unloaded': [],
            'plugin_error': [],
            'plugin_health_changed': []
        }
    
    async def initialize(self) -> bool:
        """Initialize the plugin registry"""
        try:
            # Add default plugin paths
            self._add_default_plugin_paths()
            
            # Discover and register built-in plugins
            await self._register_builtin_plugins()
            
            # Auto-discover external plugins if enabled
            if self.auto_discovery:
                await self._discover_external_plugins()
            
            # Start health check task
            if self.health_check_interval > 0:
                self._health_check_task = asyncio.create_task(self._health_check_loop())
            
            self._initialized = True
            logger.info(f"Plugin registry initialized with {len(self.plugins)} plugins")
            return True
        
        except Exception as e:
            logger.error(f"Failed to initialize plugin registry: {e}")
            return False
    
    async def shutdown(self) -> None:
        """Shutdown the plugin registry"""
        try:
            # Stop health check task
            if self._health_check_task:
                self._health_check_task.cancel()
                try:
                    await self._health_check_task
                except asyncio.CancelledError:
                    pass
            
            # Unload all plugins
            for plugin_name in list(self.plugins.keys()):
                await self.unload_plugin(plugin_name)
            
            logger.info("Plugin registry shutdown complete")
        
        except Exception as e:
            logger.error(f"Error during plugin registry shutdown: {e}")
    
    def _add_default_plugin_paths(self) -> None:
        """Add default plugin search paths"""
        # Current plugins directory
        current_dir = Path(__file__).parent
        self.plugin_paths.append(current_dir)
        
        # User plugins directory
        user_plugins = Path.home() / '.connect_by_snash' / 'plugins'
        if user_plugins.exists():
            self.plugin_paths.append(user_plugins)
        
        # System plugins directory
        system_plugins = Path('/opt/connect_by_snash/plugins')
        if system_plugins.exists():
            self.plugin_paths.append(system_plugins)
    
    async def _register_builtin_plugins(self) -> None:
        """Register built-in plugins"""
        builtin_plugins = [
            # LLM Providers
            ('openai_provider', 'llm_providers', 'OpenAIProvider'),
            ('anthropic_provider', 'llm_providers', 'AnthropicProvider'),
            ('ollama_provider', 'llm_providers', 'OllamaProvider'),
            
            # Agent Extensions
            ('code_analysis_extension', 'agent_extensions', 'CodeAnalysisExtension'),
            ('data_analysis_extension', 'agent_extensions', 'DataAnalysisExtension'),
            ('web_search_extension', 'agent_extensions', 'WebSearchExtension'),
            
            # Workflow Components
            ('data_transform_plugin', 'workflow_components', 'DataTransformPlugin'),
            ('notification_plugin', 'workflow_components', 'NotificationPlugin'),
            ('conditional_plugin', 'workflow_components', 'ConditionalPlugin'),
            
            # Integrations
            ('database_integration', 'integrations', 'DatabaseIntegrationPlugin'),
            ('api_integration', 'integrations', 'APIIntegrationPlugin'),
            ('slack_integration', 'integrations', 'SlackIntegrationPlugin')
        ]
        
        for plugin_name, module_name, class_name in builtin_plugins:
            try:
                await self._register_plugin_from_module(
                    plugin_name, f"src.plugins.{module_name}", class_name
                )
            except Exception as e:
                logger.warning(f"Failed to register builtin plugin {plugin_name}: {e}")
    
    async def _discover_external_plugins(self) -> None:
        """Discover external plugins from plugin paths"""
        for plugin_path in self.plugin_paths:
            if not plugin_path.exists():
                continue
            
            # Look for Python files
            for py_file in plugin_path.glob('*.py'):
                if py_file.name.startswith('_'):
                    continue
                
                try:
                    await self._discover_plugins_in_file(py_file)
                except Exception as e:
                    logger.warning(f"Failed to discover plugins in {py_file}: {e}")
            
            # Look for plugin packages
            for pkg_dir in plugin_path.iterdir():
                if pkg_dir.is_dir() and (pkg_dir / '__init__.py').exists():
                    try:
                        await self._discover_plugins_in_package(pkg_dir)
                    except Exception as e:
                        logger.warning(f"Failed to discover plugins in {pkg_dir}: {e}")
    
    async def _discover_plugins_in_file(self, file_path: Path) -> None:
        """Discover plugins in a Python file"""
        spec = importlib.util.spec_from_file_location(file_path.stem, file_path)
        if not spec or not spec.loader:
            return
        
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # Find plugin classes
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if (issubclass(obj, BasePlugin) and 
                obj != BasePlugin and 
                not inspect.isabstract(obj)):
                
                plugin_name = getattr(obj, 'PLUGIN_NAME', name.lower())
                await self._register_plugin_class(plugin_name, obj)
    
    async def _discover_plugins_in_package(self, package_path: Path) -> None:
        """Discover plugins in a Python package"""
        package_name = package_path.name
        
        # Add package to sys.path temporarily
        parent_path = str(package_path.parent)
        if parent_path not in sys.path:
            sys.path.insert(0, parent_path)
        
        try:
            module = importlib.import_module(package_name)
            
            # Look for plugin classes in the module
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if (issubclass(obj, BasePlugin) and 
                    obj != BasePlugin and 
                    not inspect.isabstract(obj)):
                    
                    plugin_name = getattr(obj, 'PLUGIN_NAME', name.lower())
                    await self._register_plugin_class(plugin_name, obj)
        
        finally:
            # Remove from sys.path
            if parent_path in sys.path:
                sys.path.remove(parent_path)
    
    async def _register_plugin_from_module(self, plugin_name: str, module_name: str, class_name: str) -> None:
        """Register plugin from module and class name"""
        try:
            module = importlib.import_module(module_name)
            plugin_class = getattr(module, class_name)
            await self._register_plugin_class(plugin_name, plugin_class)
        except Exception as e:
            logger.error(f"Failed to register plugin {plugin_name} from {module_name}.{class_name}: {e}")
            raise
    
    async def _register_plugin_class(self, plugin_name: str, plugin_class: Type[BasePlugin]) -> None:
        """Register a plugin class"""
        try:
            # Create temporary instance to get metadata
            temp_instance = plugin_class()
            metadata = temp_instance.metadata
            
            # Determine category
            category = self._determine_plugin_category(plugin_class)
            
            # Create registration
            registration = PluginRegistration(
                plugin_class=plugin_class,
                metadata=metadata,
                category=category
            )
            
            # Check dependencies
            registration.dependencies_resolved = await self._check_dependencies(metadata)
            
            # Register plugin
            self.plugins[plugin_name] = registration
            self.categories[category].append(plugin_name)
            
            logger.info(f"Registered plugin: {plugin_name} ({category.value})")
        
        except Exception as e:
            logger.error(f"Failed to register plugin class {plugin_class.__name__}: {e}")
            raise
    
    def _determine_plugin_category(self, plugin_class: Type[BasePlugin]) -> PluginCategory:
        """Determine plugin category based on class hierarchy"""
        if issubclass(plugin_class, LLMProviderPlugin):
            return PluginCategory.LLM_PROVIDER
        elif issubclass(plugin_class, AgentExtensionPlugin):
            return PluginCategory.AGENT_EXTENSION
        elif issubclass(plugin_class, WorkflowComponentPlugin):
            return PluginCategory.WORKFLOW_COMPONENT
        elif issubclass(plugin_class, IntegrationPlugin):
            return PluginCategory.INTEGRATION
        else:
            return PluginCategory.CUSTOM
    
    async def _check_dependencies(self, metadata: PluginMetadata) -> bool:
        """Check if plugin dependencies are satisfied"""
        if not metadata.dependencies:
            return True
        
        for dep in metadata.dependencies:
            try:
                # Parse dependency string (e.g., "package>=1.0.0")
                if '>=' in dep:
                    package_name, version = dep.split('>=')
                elif '==' in dep:
                    package_name, version = dep.split('==')
                elif '>' in dep:
                    package_name, version = dep.split('>')
                else:
                    package_name, version = dep, None
                
                package_name = package_name.strip()
                
                # Check if package is installed
                try:
                    pkg_resources.get_distribution(package_name)
                except pkg_resources.DistributionNotFound:
                    logger.warning(f"Missing dependency: {package_name}")
                    return False
            
            except Exception as e:
                logger.warning(f"Error checking dependency {dep}: {e}")
                return False
        
        return True
    
    async def load_plugin(self, plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """Load and initialize a plugin"""
        if plugin_name not in self.plugins:
            logger.error(f"Plugin {plugin_name} not found")
            return False
        
        registration = self.plugins[plugin_name]
        
        if registration.instance:
            logger.warning(f"Plugin {plugin_name} is already loaded")
            return True
        
        if not registration.dependencies_resolved:
            logger.error(f"Plugin {plugin_name} has unresolved dependencies")
            return False
        
        try:
            # Create plugin instance
            plugin_config = config or registration.config
            instance = registration.plugin_class(plugin_config)
            
            # Initialize plugin
            if await instance.initialize():
                registration.instance = instance
                registration.config = plugin_config
                registration.error_count = 0
                registration.last_error = None
                
                # Trigger event callbacks
                await self._trigger_event('plugin_loaded', plugin_name, instance)
                
                logger.info(f"Loaded plugin: {plugin_name}")
                return True
            else:
                logger.error(f"Failed to initialize plugin: {plugin_name}")
                return False
        
        except Exception as e:
            registration.error_count += 1
            registration.last_error = str(e)
            
            logger.error(f"Failed to load plugin {plugin_name}: {e}")
            await self._trigger_event('plugin_error', plugin_name, e)
            return False
    
    async def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin"""
        if plugin_name not in self.plugins:
            logger.error(f"Plugin {plugin_name} not found")
            return False
        
        registration = self.plugins[plugin_name]
        
        if not registration.instance:
            logger.warning(f"Plugin {plugin_name} is not loaded")
            return True
        
        try:
            # Cleanup plugin
            await registration.instance.cleanup()
            
            # Trigger event callbacks
            await self._trigger_event('plugin_unloaded', plugin_name, registration.instance)
            
            registration.instance = None
            
            logger.info(f"Unloaded plugin: {plugin_name}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to unload plugin {plugin_name}: {e}")
            return False
    
    async def reload_plugin(self, plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """Reload a plugin"""
        if await self.unload_plugin(plugin_name):
            return await self.load_plugin(plugin_name, config)
        return False
    
    def get_plugin(self, plugin_name: str) -> Optional[BasePlugin]:
        """Get a loaded plugin instance"""
        registration = self.plugins.get(plugin_name)
        return registration.instance if registration else None
    
    def get_plugins_by_category(self, category: PluginCategory) -> List[BasePlugin]:
        """Get all loaded plugins in a category"""
        plugins = []
        for plugin_name in self.categories.get(category, []):
            plugin = self.get_plugin(plugin_name)
            if plugin:
                plugins.append(plugin)
        return plugins
    
    def list_plugins(self, category: Optional[PluginCategory] = None, loaded_only: bool = False) -> List[Dict[str, Any]]:
        """List all plugins with their information"""
        plugins = []
        
        for plugin_name, registration in self.plugins.items():
            if category and registration.category != category:
                continue
            
            if loaded_only and not registration.instance:
                continue
            
            plugins.append({
                'name': plugin_name,
                'category': registration.category.value,
                'metadata': {
                    'name': registration.metadata.name,
                    'version': registration.metadata.version,
                    'description': registration.metadata.description,
                    'author': registration.metadata.author
                },
                'loaded': registration.instance is not None,
                'dependencies_resolved': registration.dependencies_resolved,
                'health_status': registration.health_status,
                'error_count': registration.error_count,
                'last_error': registration.last_error
            })
        
        return plugins
    
    async def check_plugin_health(self, plugin_name: str) -> bool:
        """Check health of a specific plugin"""
        registration = self.plugins.get(plugin_name)
        if not registration or not registration.instance:
            return False
        
        try:
            health = await registration.instance.health_check()
            registration.health_status = health
            registration.last_health_check = datetime.now()
            
            if not health:
                registration.error_count += 1
                if registration.error_count >= self.max_error_count:
                    logger.warning(f"Plugin {plugin_name} exceeded max error count, unloading")
                    await self.unload_plugin(plugin_name)
            
            return health
        
        except Exception as e:
            registration.health_status = False
            registration.error_count += 1
            registration.last_error = str(e)
            
            logger.error(f"Health check failed for plugin {plugin_name}: {e}")
            await self._trigger_event('plugin_error', plugin_name, e)
            return False
    
    async def _health_check_loop(self) -> None:
        """Background health check loop"""
        while True:
            try:
                await asyncio.sleep(self.health_check_interval)
                
                for plugin_name, registration in self.plugins.items():
                    if registration.instance:
                        old_health = registration.health_status
                        new_health = await self.check_plugin_health(plugin_name)
                        
                        if old_health != new_health:
                            await self._trigger_event('plugin_health_changed', plugin_name, new_health)
            
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
    
    def add_event_callback(self, event: str, callback: Callable) -> None:
        """Add event callback"""
        if event in self._event_callbacks:
            self._event_callbacks[event].append(callback)
    
    def remove_event_callback(self, event: str, callback: Callable) -> None:
        """Remove event callback"""
        if event in self._event_callbacks and callback in self._event_callbacks[event]:
            self._event_callbacks[event].remove(callback)
    
    async def _trigger_event(self, event: str, *args, **kwargs) -> None:
        """Trigger event callbacks"""
        for callback in self._event_callbacks.get(event, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(*args, **kwargs)
                else:
                    callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Error in event callback for {event}: {e}")
    
    def get_plugin_config_schema(self, plugin_name: str) -> Optional[Dict[str, Any]]:
        """Get configuration schema for a plugin"""
        registration = self.plugins.get(plugin_name)
        if not registration:
            return None
        
        # Try to get schema from plugin instance
        if registration.instance and hasattr(registration.instance, 'get_config_schema'):
            try:
                return registration.instance.get_config_schema()
            except Exception as e:
                logger.error(f"Failed to get config schema for {plugin_name}: {e}")
        
        # Return basic schema
        return {
            "type": "object",
            "properties": {},
            "additionalProperties": True
        }
    
    async def validate_plugin_config(self, plugin_name: str, config: Dict[str, Any]) -> bool:
        """Validate plugin configuration"""
        registration = self.plugins.get(plugin_name)
        if not registration:
            return False
        
        try:
            # Create temporary instance to validate config
            temp_instance = registration.plugin_class(config)
            return await temp_instance.validate_config(config)
        except Exception as e:
            logger.error(f"Config validation failed for {plugin_name}: {e}")
            return False
    
    def export_plugin_registry(self) -> Dict[str, Any]:
        """Export plugin registry information"""
        return {
            'plugins': self.list_plugins(),
            'categories': {cat.value: names for cat, names in self.categories.items()},
            'config': self.config,
            'initialized': self._initialized,
            'plugin_paths': [str(path) for path in self.plugin_paths]
        }


# Global plugin registry instance
_plugin_registry: Optional[PluginRegistry] = None


def get_plugin_registry() -> PluginRegistry:
    """Get the global plugin registry instance"""
    global _plugin_registry
    if _plugin_registry is None:
        _plugin_registry = PluginRegistry()
    return _plugin_registry


async def initialize_plugin_system(config: Optional[Dict[str, Any]] = None) -> bool:
    """Initialize the global plugin system"""
    registry = get_plugin_registry()
    if config:
        registry.config.update(config)
    return await registry.initialize()


async def shutdown_plugin_system() -> None:
    """Shutdown the global plugin system"""
    global _plugin_registry
    if _plugin_registry:
        await _plugin_registry.shutdown()
        _plugin_registry = None