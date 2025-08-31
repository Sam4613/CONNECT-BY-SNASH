"""Plugin Loader Module for Connect by Snash Framework.

This module provides utilities for dynamically loading, validating,
and managing plugins in the Connect by Snash framework.
"""

import os
import sys
import importlib
import importlib.util
import inspect
from pathlib import Path
from typing import Dict, List, Type, Optional, Any, Set
import logging
import yaml
import json
from dataclasses import dataclass
from datetime import datetime

from .base import BasePlugin, PluginMetadata, PluginStatus
from .registry import PluginRegistry

logger = logging.getLogger(__name__)


@dataclass
class PluginLoadResult:
    """Result of plugin loading operation."""
    success: bool
    plugin_class: Optional[Type[BasePlugin]] = None
    error: Optional[str] = None
    metadata: Optional[PluginMetadata] = None
    load_time: Optional[datetime] = None


@dataclass
class PluginDiscoveryResult:
    """Result of plugin discovery operation."""
    discovered_plugins: List[Path]
    failed_paths: List[tuple[Path, str]]  # (path, error_message)
    total_discovered: int
    total_failed: int


class PluginValidator:
    """Validates plugin classes and configurations."""
    
    @staticmethod
    def validate_plugin_class(plugin_class: Type) -> tuple[bool, Optional[str]]:
        """Validate that a class is a proper plugin.
        
        Args:
            plugin_class: The class to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Check if it's a class
            if not inspect.isclass(plugin_class):
                return False, "Not a class"
            
            # Check if it inherits from BasePlugin
            if not issubclass(plugin_class, BasePlugin):
                return False, "Does not inherit from BasePlugin"
            
            # Check if it's not abstract
            if inspect.isabstract(plugin_class):
                return False, "Plugin class is abstract"
            
            # Check required methods
            required_methods = ['initialize', 'cleanup', 'get_metadata']
            for method in required_methods:
                if not hasattr(plugin_class, method):
                    return False, f"Missing required method: {method}"
            
            # Try to get metadata
            try:
                metadata = plugin_class.get_metadata()
                if not isinstance(metadata, PluginMetadata):
                    return False, "get_metadata() must return PluginMetadata instance"
            except Exception as e:
                return False, f"Error getting metadata: {str(e)}"
            
            return True, None
            
        except Exception as e:
            return False, f"Validation error: {str(e)}"
    
    @staticmethod
    def validate_plugin_config(config: Dict[str, Any], schema: Optional[Dict[str, Any]] = None) -> tuple[bool, Optional[str]]:
        """Validate plugin configuration.
        
        Args:
            config: Configuration dictionary
            schema: Optional JSON schema for validation
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            if not isinstance(config, dict):
                return False, "Configuration must be a dictionary"
            
            # Basic validation
            if 'enabled' not in config:
                return False, "Configuration must have 'enabled' field"
            
            if not isinstance(config['enabled'], bool):
                return False, "'enabled' field must be boolean"
            
            # Schema validation (if provided)
            if schema:
                try:
                    import jsonschema
                    jsonschema.validate(config, schema)
                except ImportError:
                    logger.warning("jsonschema not available for config validation")
                except Exception as e:
                    return False, f"Schema validation failed: {str(e)}"
            
            return True, None
            
        except Exception as e:
            return False, f"Config validation error: {str(e)}"


class PluginLoader:
    """Handles dynamic loading of plugins."""
    
    def __init__(self, registry: Optional[PluginRegistry] = None):
        """Initialize plugin loader.
        
        Args:
            registry: Plugin registry instance
        """
        self.registry = registry or PluginRegistry()
        self.validator = PluginValidator()
        self.loaded_modules: Dict[str, Any] = {}
        self.plugin_paths: Set[Path] = set()
        
    def discover_plugins(self, search_paths: List[str]) -> PluginDiscoveryResult:
        """Discover plugins in specified paths.
        
        Args:
            search_paths: List of paths to search for plugins
            
        Returns:
            PluginDiscoveryResult with discovery results
        """
        discovered = []
        failed = []
        
        for search_path in search_paths:
            try:
                path = Path(search_path).expanduser().resolve()
                if not path.exists():
                    logger.warning(f"Plugin search path does not exist: {path}")
                    continue
                
                # Search for Python files
                if path.is_file() and path.suffix == '.py':
                    discovered.append(path)
                elif path.is_dir():
                    # Search recursively for Python files
                    for py_file in path.rglob('*.py'):
                        if py_file.name.startswith('_'):
                            continue  # Skip private files
                        discovered.append(py_file)
                        
            except Exception as e:
                failed.append((Path(search_path), str(e)))
                logger.error(f"Error discovering plugins in {search_path}: {e}")
        
        return PluginDiscoveryResult(
            discovered_plugins=discovered,
            failed_paths=failed,
            total_discovered=len(discovered),
            total_failed=len(failed)
        )
    
    def load_plugin_from_file(self, file_path: Path) -> PluginLoadResult:
        """Load a plugin from a Python file.
        
        Args:
            file_path: Path to the Python file
            
        Returns:
            PluginLoadResult with loading results
        """
        start_time = datetime.now()
        
        try:
            # Generate module name
            module_name = f"plugin_{file_path.stem}_{hash(str(file_path)) % 10000}"
            
            # Load module
            spec = importlib.util.spec_from_file_location(module_name, file_path)
            if spec is None or spec.loader is None:
                return PluginLoadResult(
                    success=False,
                    error=f"Could not create module spec for {file_path}"
                )
            
            module = importlib.util.module_from_spec(spec)
            
            # Add to sys.modules to handle imports
            sys.modules[module_name] = module
            self.loaded_modules[str(file_path)] = module
            
            # Execute module
            spec.loader.exec_module(module)
            
            # Find plugin classes
            plugin_classes = []
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if obj.__module__ == module_name and issubclass(obj, BasePlugin) and obj != BasePlugin:
                    plugin_classes.append(obj)
            
            if not plugin_classes:
                return PluginLoadResult(
                    success=False,
                    error=f"No plugin classes found in {file_path}"
                )
            
            if len(plugin_classes) > 1:
                logger.warning(f"Multiple plugin classes found in {file_path}, using first one")
            
            plugin_class = plugin_classes[0]
            
            # Validate plugin class
            is_valid, error = self.validator.validate_plugin_class(plugin_class)
            if not is_valid:
                return PluginLoadResult(
                    success=False,
                    error=f"Plugin validation failed: {error}"
                )
            
            # Get metadata
            metadata = plugin_class.get_metadata()
            
            return PluginLoadResult(
                success=True,
                plugin_class=plugin_class,
                metadata=metadata,
                load_time=datetime.now() - start_time
            )
            
        except Exception as e:
            logger.error(f"Error loading plugin from {file_path}: {e}")
            return PluginLoadResult(
                success=False,
                error=str(e),
                load_time=datetime.now() - start_time
            )
    
    def load_plugin_from_module(self, module_name: str, class_name: Optional[str] = None) -> PluginLoadResult:
        """Load a plugin from an importable module.
        
        Args:
            module_name: Name of the module to import
            class_name: Optional specific class name to load
            
        Returns:
            PluginLoadResult with loading results
        """
        start_time = datetime.now()
        
        try:
            # Import module
            module = importlib.import_module(module_name)
            self.loaded_modules[module_name] = module
            
            # Find plugin class
            if class_name:
                if not hasattr(module, class_name):
                    return PluginLoadResult(
                        success=False,
                        error=f"Class {class_name} not found in module {module_name}"
                    )
                plugin_class = getattr(module, class_name)
            else:
                # Find plugin classes
                plugin_classes = []
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if obj.__module__ == module_name and issubclass(obj, BasePlugin) and obj != BasePlugin:
                        plugin_classes.append(obj)
                
                if not plugin_classes:
                    return PluginLoadResult(
                        success=False,
                        error=f"No plugin classes found in module {module_name}"
                    )
                
                if len(plugin_classes) > 1:
                    logger.warning(f"Multiple plugin classes found in {module_name}, using first one")
                
                plugin_class = plugin_classes[0]
            
            # Validate plugin class
            is_valid, error = self.validator.validate_plugin_class(plugin_class)
            if not is_valid:
                return PluginLoadResult(
                    success=False,
                    error=f"Plugin validation failed: {error}"
                )
            
            # Get metadata
            metadata = plugin_class.get_metadata()
            
            return PluginLoadResult(
                success=True,
                plugin_class=plugin_class,
                metadata=metadata,
                load_time=datetime.now() - start_time
            )
            
        except Exception as e:
            logger.error(f"Error loading plugin from module {module_name}: {e}")
            return PluginLoadResult(
                success=False,
                error=str(e),
                load_time=datetime.now() - start_time
            )
    
    def load_plugins_from_config(self, config_path: str) -> List[PluginLoadResult]:
        """Load plugins based on configuration file.
        
        Args:
            config_path: Path to configuration file (YAML or JSON)
            
        Returns:
            List of PluginLoadResult for each plugin
        """
        results = []
        
        try:
            config_file = Path(config_path)
            if not config_file.exists():
                logger.error(f"Configuration file not found: {config_path}")
                return results
            
            # Load configuration
            with open(config_file, 'r', encoding='utf-8') as f:
                if config_file.suffix.lower() in ['.yaml', '.yml']:
                    config = yaml.safe_load(f)
                elif config_file.suffix.lower() == '.json':
                    config = json.load(f)
                else:
                    logger.error(f"Unsupported configuration file format: {config_file.suffix}")
                    return results
            
            # Get plugin paths from config
            plugin_paths = config.get('plugin_system', {}).get('plugin_paths', [])
            
            # Discover plugins
            discovery_result = self.discover_plugins(plugin_paths)
            
            # Load discovered plugins
            for plugin_path in discovery_result.discovered_plugins:
                result = self.load_plugin_from_file(plugin_path)
                results.append(result)
                
                # Register successful plugins
                if result.success and result.plugin_class and result.metadata:
                    try:
                        # Get plugin config
                        plugin_config = self._get_plugin_config_from_file(
                            config, result.metadata.name
                        )
                        
                        # Register plugin
                        self.registry.register_plugin(
                            result.plugin_class,
                            config=plugin_config
                        )
                        
                        logger.info(f"Successfully loaded and registered plugin: {result.metadata.name}")
                        
                    except Exception as e:
                        logger.error(f"Error registering plugin {result.metadata.name}: {e}")
            
            return results
            
        except Exception as e:
            logger.error(f"Error loading plugins from config {config_path}: {e}")
            return results
    
    def _get_plugin_config_from_file(self, config: Dict[str, Any], plugin_name: str) -> Dict[str, Any]:
        """Extract plugin configuration from config file.
        
        Args:
            config: Full configuration dictionary
            plugin_name: Name of the plugin
            
        Returns:
            Plugin-specific configuration
        """
        # Search in different sections
        sections = [
            'llm_providers',
            'agent_extensions', 
            'workflow_components',
            'integrations',
            'custom_plugins'
        ]
        
        for section in sections:
            if section in config:
                section_config = config[section]
                if plugin_name in section_config:
                    return section_config[plugin_name]
        
        # Return default config if not found
        return {'enabled': True, 'config': {}}
    
    def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin and clean up resources.
        
        Args:
            plugin_name: Name of the plugin to unload
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Unregister from registry
            success = self.registry.unload_plugin(plugin_name)
            
            # Clean up loaded modules
            modules_to_remove = []
            for module_key, module in self.loaded_modules.items():
                if hasattr(module, '__name__') and plugin_name in module.__name__:
                    modules_to_remove.append(module_key)
            
            for module_key in modules_to_remove:
                del self.loaded_modules[module_key]
                if module_key in sys.modules:
                    del sys.modules[module_key]
            
            return success
            
        except Exception as e:
            logger.error(f"Error unloading plugin {plugin_name}: {e}")
            return False
    
    def reload_plugin(self, plugin_name: str) -> bool:
        """Reload a plugin.
        
        Args:
            plugin_name: Name of the plugin to reload
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Get current plugin info
            plugin_info = self.registry.get_plugin(plugin_name)
            if not plugin_info:
                logger.error(f"Plugin {plugin_name} not found for reload")
                return False
            
            # Unload plugin
            if not self.unload_plugin(plugin_name):
                logger.error(f"Failed to unload plugin {plugin_name} for reload")
                return False
            
            # Reload module if it was loaded from file
            for module_key, module in list(self.loaded_modules.items()):
                if hasattr(module, '__file__') and plugin_name in str(module.__file__):
                    try:
                        importlib.reload(module)
                    except Exception as e:
                        logger.error(f"Error reloading module {module_key}: {e}")
            
            # Re-register plugin
            return self.registry.load_plugin(plugin_name)
            
        except Exception as e:
            logger.error(f"Error reloading plugin {plugin_name}: {e}")
            return False
    
    def get_load_statistics(self) -> Dict[str, Any]:
        """Get plugin loading statistics.
        
        Returns:
            Dictionary with loading statistics
        """
        return {
            'loaded_modules': len(self.loaded_modules),
            'registered_plugins': len(self.registry.plugins),
            'active_plugins': len([p for p in self.registry.plugins.values() 
                                 if p.status == PluginStatus.ACTIVE]),
            'plugin_paths': list(self.plugin_paths),
            'registry_stats': self.registry.get_statistics()
        }
    
    def cleanup(self):
        """Clean up loader resources."""
        try:
            # Unload all plugins
            for plugin_name in list(self.registry.plugins.keys()):
                self.unload_plugin(plugin_name)
            
            # Clear loaded modules
            self.loaded_modules.clear()
            self.plugin_paths.clear()
            
            # Shutdown registry
            self.registry.shutdown()
            
        except Exception as e:
            logger.error(f"Error during loader cleanup: {e}")


# Global plugin loader instance
_plugin_loader: Optional[PluginLoader] = None


def get_plugin_loader() -> PluginLoader:
    """Get global plugin loader instance.
    
    Returns:
        Global PluginLoader instance
    """
    global _plugin_loader
    if _plugin_loader is None:
        _plugin_loader = PluginLoader()
    return _plugin_loader


def initialize_plugin_system(config_path: Optional[str] = None) -> bool:
    """Initialize the plugin system.
    
    Args:
        config_path: Optional path to configuration file
        
    Returns:
        True if successful, False otherwise
    """
    try:
        loader = get_plugin_loader()
        
        if config_path:
            results = loader.load_plugins_from_config(config_path)
            success_count = sum(1 for r in results if r.success)
            total_count = len(results)
            
            logger.info(f"Plugin system initialized: {success_count}/{total_count} plugins loaded")
            return success_count > 0
        else:
            logger.info("Plugin system initialized without configuration")
            return True
            
    except Exception as e:
        logger.error(f"Error initializing plugin system: {e}")
        return False


def shutdown_plugin_system():
    """Shutdown the plugin system."""
    global _plugin_loader
    try:
        if _plugin_loader:
            _plugin_loader.cleanup()
            _plugin_loader = None
        logger.info("Plugin system shutdown complete")
    except Exception as e:
        logger.error(f"Error shutting down plugin system: {e}")