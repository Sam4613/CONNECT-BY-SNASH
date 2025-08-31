"""Base Plugin Architecture for Connect by Snash Framework

Provides the foundation for all plugin types with standardized interfaces,
lifecycle management, and dependency resolution.
"""

import abc
import asyncio
import importlib
import inspect
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, Union
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class PluginStatus(Enum):
    """Plugin lifecycle status"""
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    ACTIVE = "active"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class PluginMetadata:
    """Plugin metadata and configuration"""
    name: str
    version: str
    description: str
    author: str
    license: str = "MIT"
    homepage: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    python_requires: str = ">=3.8"
    plugin_type: str = "generic"
    priority: int = 100  # Lower numbers = higher priority
    enabled: bool = True
    config_schema: Optional[Dict[str, Any]] = None


class BasePlugin(abc.ABC):
    """Abstract base class for all plugins"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.status = PluginStatus.UNLOADED
        self.logger = logging.getLogger(f"plugin.{self.metadata.name}")
        self._initialized = False
    
    @property
    @abc.abstractmethod
    def metadata(self) -> PluginMetadata:
        """Plugin metadata"""
        pass
    
    @abc.abstractmethod
    async def initialize(self) -> bool:
        """Initialize the plugin
        
        Returns:
            bool: True if initialization successful, False otherwise
        """
        pass
    
    @abc.abstractmethod
    async def cleanup(self) -> None:
        """Cleanup plugin resources"""
        pass
    
    async def validate_config(self, config: Dict[str, Any]) -> bool:
        """Validate plugin configuration
        
        Args:
            config: Configuration to validate
            
        Returns:
            bool: True if configuration is valid
        """
        if not self.metadata.config_schema:
            return True
        
        # Basic validation - can be extended with jsonschema
        required_keys = self.metadata.config_schema.get('required', [])
        for key in required_keys:
            if key not in config:
                self.logger.error(f"Missing required config key: {key}")
                return False
        
        return True
    
    async def health_check(self) -> Dict[str, Any]:
        """Plugin health check
        
        Returns:
            Dict containing health status and metrics
        """
        return {
            'status': self.status.value,
            'initialized': self._initialized,
            'name': self.metadata.name,
            'version': self.metadata.version
        }
    
    def __str__(self) -> str:
        return f"{self.metadata.name} v{self.metadata.version}"


class PluginManager:
    """Manages plugin lifecycle, dependencies, and registry"""
    
    def __init__(self, plugin_dirs: Optional[List[str]] = None):
        self.plugins: Dict[str, BasePlugin] = {}
        self.plugin_dirs = plugin_dirs or []
        self.logger = logging.getLogger("plugin_manager")
        self._dependency_graph: Dict[str, List[str]] = {}
        self._load_order: List[str] = []
    
    def add_plugin_directory(self, directory: str) -> None:
        """Add a directory to search for plugins"""
        if directory not in self.plugin_dirs:
            self.plugin_dirs.append(directory)
    
    async def discover_plugins(self) -> List[str]:
        """Discover available plugins in plugin directories
        
        Returns:
            List of discovered plugin module names
        """
        discovered = []
        
        for plugin_dir in self.plugin_dirs:
            if not os.path.exists(plugin_dir):
                continue
            
            for item in os.listdir(plugin_dir):
                item_path = os.path.join(plugin_dir, item)
                
                # Check for Python files
                if item.endswith('.py') and not item.startswith('_'):
                    module_name = item[:-3]
                    discovered.append(module_name)
                
                # Check for Python packages
                elif os.path.isdir(item_path) and os.path.exists(
                    os.path.join(item_path, '__init__.py')
                ):
                    discovered.append(item)
        
        self.logger.info(f"Discovered {len(discovered)} plugins: {discovered}")
        return discovered
    
    async def load_plugin(self, plugin_name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """Load a single plugin
        
        Args:
            plugin_name: Name of the plugin to load
            config: Plugin configuration
            
        Returns:
            bool: True if plugin loaded successfully
        """
        try:
            if plugin_name in self.plugins:
                self.logger.warning(f"Plugin {plugin_name} already loaded")
                return True
            
            # Import the plugin module
            module = importlib.import_module(f"plugins.{plugin_name}")
            
            # Find plugin class
            plugin_class = None
            for name, obj in inspect.getmembers(module):
                if (inspect.isclass(obj) and 
                    issubclass(obj, BasePlugin) and 
                    obj != BasePlugin):
                    plugin_class = obj
                    break
            
            if not plugin_class:
                self.logger.error(f"No plugin class found in {plugin_name}")
                return False
            
            # Create plugin instance
            plugin = plugin_class(config)
            
            # Validate configuration
            if not await plugin.validate_config(config or {}):
                self.logger.error(f"Invalid configuration for plugin {plugin_name}")
                return False
            
            # Update status
            plugin.status = PluginStatus.LOADING
            
            # Initialize plugin
            if await plugin.initialize():
                plugin.status = PluginStatus.LOADED
                self.plugins[plugin_name] = plugin
                self.logger.info(f"Successfully loaded plugin: {plugin}")
                return True
            else:
                plugin.status = PluginStatus.ERROR
                self.logger.error(f"Failed to initialize plugin {plugin_name}")
                return False
        
        except Exception as e:
            self.logger.error(f"Error loading plugin {plugin_name}: {e}")
            return False
    
    async def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin
        
        Args:
            plugin_name: Name of the plugin to unload
            
        Returns:
            bool: True if plugin unloaded successfully
        """
        if plugin_name not in self.plugins:
            self.logger.warning(f"Plugin {plugin_name} not loaded")
            return True
        
        try:
            plugin = self.plugins[plugin_name]
            await plugin.cleanup()
            plugin.status = PluginStatus.UNLOADED
            del self.plugins[plugin_name]
            self.logger.info(f"Successfully unloaded plugin {plugin_name}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error unloading plugin {plugin_name}: {e}")
            return False
    
    async def activate_plugin(self, plugin_name: str) -> bool:
        """Activate a loaded plugin
        
        Args:
            plugin_name: Name of the plugin to activate
            
        Returns:
            bool: True if plugin activated successfully
        """
        if plugin_name not in self.plugins:
            self.logger.error(f"Plugin {plugin_name} not loaded")
            return False
        
        plugin = self.plugins[plugin_name]
        if plugin.status != PluginStatus.LOADED:
            self.logger.error(f"Plugin {plugin_name} not in loaded state")
            return False
        
        try:
            plugin.status = PluginStatus.ACTIVE
            self.logger.info(f"Activated plugin {plugin_name}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error activating plugin {plugin_name}: {e}")
            plugin.status = PluginStatus.ERROR
            return False
    
    async def load_all_plugins(self, configs: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, bool]:
        """Load all discovered plugins
        
        Args:
            configs: Plugin configurations keyed by plugin name
            
        Returns:
            Dict mapping plugin names to load success status
        """
        configs = configs or {}
        discovered = await self.discover_plugins()
        results = {}
        
        for plugin_name in discovered:
            config = configs.get(plugin_name, {})
            results[plugin_name] = await self.load_plugin(plugin_name, config)
        
        return results
    
    def get_plugin(self, plugin_name: str) -> Optional[BasePlugin]:
        """Get a loaded plugin by name"""
        return self.plugins.get(plugin_name)
    
    def get_plugins_by_type(self, plugin_type: str) -> List[BasePlugin]:
        """Get all plugins of a specific type"""
        return [
            plugin for plugin in self.plugins.values()
            if plugin.metadata.plugin_type == plugin_type
        ]
    
    async def health_check_all(self) -> Dict[str, Dict[str, Any]]:
        """Run health checks on all plugins
        
        Returns:
            Dict mapping plugin names to health check results
        """
        results = {}
        
        for plugin_name, plugin in self.plugins.items():
            try:
                results[plugin_name] = await plugin.health_check()
            except Exception as e:
                results[plugin_name] = {
                    'status': 'error',
                    'error': str(e)
                }
        
        return results
    
    def list_plugins(self) -> Dict[str, Dict[str, Any]]:
        """List all loaded plugins with their metadata"""
        return {
            name: {
                'metadata': {
                    'name': plugin.metadata.name,
                    'version': plugin.metadata.version,
                    'description': plugin.metadata.description,
                    'author': plugin.metadata.author,
                    'plugin_type': plugin.metadata.plugin_type,
                    'status': plugin.status.value
                }
            }
            for name, plugin in self.plugins.items()
        }


# Global plugin manager instance
plugin_manager = PluginManager()