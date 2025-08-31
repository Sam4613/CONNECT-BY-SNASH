"""Plugin System for Connect by Snash Framework

Extensible plugin architecture supporting:
- Multi-LLM provider support (OpenAI, Anthropic, Google, Ollama, etc.)
- Custom agent extensions and behaviors
- Third-party integrations (databases, APIs, SaaS platforms)
- Workflow components and automation
- Custom plugin development
- Centralized plugin registry and management
"""

# Base plugin system
from .base import BasePlugin, PluginMetadata, PluginStatus, PluginManager

# LLM providers
from .llm_providers import (
    LLMProviderPlugin, 
    OpenAIProvider, 
    AnthropicProvider, 
    OllamaProvider
)

# Agent extensions
from .agent_extensions import (
    AgentExtensionPlugin,
    AgentCapability,
    AgentTool,
    AgentSkill,
    AgentContext,
    CodeAnalysisExtension,
    DataAnalysisExtension,
    WebSearchExtension
)

# Workflow components
from .workflow_components import (
    WorkflowComponentPlugin,
    ComponentType,
    ExecutionStatus,
    ComponentInput,
    ComponentOutput,
    ComponentConfig,
    DataTransformPlugin,
    NotificationPlugin,
    ConditionalPlugin
)

# Integrations
from .integrations import (
    IntegrationPlugin,
    IntegrationType,
    AuthType,
    ConnectionConfig,
    IntegrationRequest,
    IntegrationResponse,
    DatabaseIntegrationPlugin,
    APIIntegrationPlugin,
    SlackIntegrationPlugin
)

# Plugin registry
from .registry import (
    PluginRegistry,
    PluginCategory,
    PluginRegistration,
    PluginDependency,
    get_plugin_registry,
    initialize_plugin_system,
    shutdown_plugin_system
)

# Plugin loader
from .loader import (
    PluginLoader,
    PluginValidator,
    PluginLoadResult,
    PluginDiscoveryResult,
    get_plugin_loader
)

# Plugin CLI
from .cli import PluginCLI

__all__ = [
    # Base plugin system
    'BasePlugin',
    'PluginMetadata', 
    'PluginStatus',
    'PluginManager',
    
    # LLM providers
    'LLMProviderPlugin',
    'OpenAIProvider',
    'AnthropicProvider', 
    'OllamaProvider',
    
    # Agent extensions
    'AgentExtensionPlugin',
    'AgentCapability',
    'AgentTool',
    'AgentSkill',
    'AgentContext',
    'CodeAnalysisExtension',
    'DataAnalysisExtension',
    'WebSearchExtension',
    
    # Workflow components
    'WorkflowComponentPlugin',
    'ComponentType',
    'ExecutionStatus',
    'ComponentInput',
    'ComponentOutput',
    'ComponentConfig',
    'DataTransformPlugin',
    'NotificationPlugin',
    'ConditionalPlugin',
    
    # Integrations
    'IntegrationPlugin',
    'IntegrationType',
    'AuthType',
    'ConnectionConfig',
    'IntegrationRequest',
    'IntegrationResponse',
    'DatabaseIntegrationPlugin',
    'APIIntegrationPlugin',
    'SlackIntegrationPlugin',
    
    # Plugin registry
    'PluginRegistry',
    'PluginCategory',
    'PluginRegistration',
    'PluginDependency',
    'get_plugin_registry',
    'initialize_plugin_system',
    'shutdown_plugin_system',
    
    # Plugin loader
    'PluginLoader',
    'PluginValidator',
    'PluginLoadResult',
    'PluginDiscoveryResult',
    'get_plugin_loader',
    
    # Plugin CLI
    'PluginCLI'
]

__version__ = '1.0.0'