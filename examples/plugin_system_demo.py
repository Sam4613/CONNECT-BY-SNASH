#!/usr/bin/env python3
"""Plugin System Demonstration for Connect by Snash Framework.

This example demonstrates how to use the plugin system, including:
- Loading and managing plugins
- Creating custom plugins
- Using different plugin types
- Configuration management
- CLI integration
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Dict, Any
import logging

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from plugins import (
    PluginRegistry,
    PluginLoader,
    BasePlugin,
    PluginMetadata,
    PluginStatus,
    LLMProviderPlugin,
    AgentExtensionPlugin,
    WorkflowComponentPlugin,
    IntegrationPlugin,
    get_plugin_registry,
    get_plugin_loader,
    initialize_plugin_system
)

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DemoLLMProvider(LLMProviderPlugin):
    """Demo LLM Provider for testing."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="demo_llm",
            version="1.0.0",
            author="Connect by Snash Team",
            description="Demo LLM Provider for testing",
            category="llm_provider",
            dependencies=[],
            config_schema={
                "type": "object",
                "properties": {
                    "model_name": {"type": "string", "default": "demo-model"},
                    "max_tokens": {"type": "integer", "default": 1000}
                }
            }
        )
    
    async def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize the provider."""
        self.model_name = config.get('model_name', 'demo-model')
        self.max_tokens = config.get('max_tokens', 1000)
        logger.info(f"Demo LLM Provider initialized with model: {self.model_name}")
        return True
    
    async def cleanup(self):
        """Cleanup resources."""
        logger.info("Demo LLM Provider cleaned up")
    
    async def get_available_models(self):
        """Get available models."""
        return ["demo-model-1", "demo-model-2", "demo-model-3"]
    
    async def chat_completion(self, messages, model: str, **kwargs):
        """Generate chat completion."""
        last_message = messages[-1]['content'] if messages else "Hello"
        return {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": f"Demo response to: {last_message}"
                }
            }],
            "model": model,
            "usage": {"total_tokens": 50}
        }
    
    async def generate_embedding(self, text: str, model: str = None):
        """Generate embedding."""
        # Return dummy embedding
        return [0.1] * 1536


class DemoAgentExtension(AgentExtensionPlugin):
    """Demo Agent Extension for testing."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="demo_agent_ext",
            version="1.0.0",
            author="Connect by Snash Team",
            description="Demo Agent Extension for testing",
            category="agent_extension",
            dependencies=[],
            config_schema={
                "type": "object",
                "properties": {
                    "enabled_skills": {"type": "array", "items": {"type": "string"}}
                }
            }
        )
    
    async def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize the extension."""
        self.enabled_skills = config.get('enabled_skills', ['text_analysis', 'summarization'])
        logger.info(f"Demo Agent Extension initialized with skills: {self.enabled_skills}")
        return True
    
    async def cleanup(self):
        """Cleanup resources."""
        logger.info("Demo Agent Extension cleaned up")
    
    def get_skills(self):
        """Get available skills."""
        from plugins.agent_extensions import AgentSkill, AgentCapability
        
        return [
            AgentSkill(
                name="text_analysis",
                description="Analyze text content",
                capability=AgentCapability.ANALYSIS,
                parameters={
                    "text": {"type": "string", "description": "Text to analyze"}
                }
            ),
            AgentSkill(
                name="summarization",
                description="Summarize text content",
                capability=AgentCapability.GENERATION,
                parameters={
                    "text": {"type": "string", "description": "Text to summarize"},
                    "max_length": {"type": "integer", "description": "Maximum summary length"}
                }
            )
        ]
    
    async def process_request(self, context, skill_name: str, parameters: Dict[str, Any]):
        """Process agent request."""
        if skill_name == "text_analysis":
            text = parameters.get("text", "")
            return {
                "analysis": {
                    "word_count": len(text.split()),
                    "char_count": len(text),
                    "sentiment": "neutral"
                },
                "success": True
            }
        elif skill_name == "summarization":
            text = parameters.get("text", "")
            max_length = parameters.get("max_length", 100)
            summary = text[:max_length] + "..." if len(text) > max_length else text
            return {
                "summary": summary,
                "original_length": len(text),
                "summary_length": len(summary),
                "success": True
            }
        
        return {"error": f"Unknown skill: {skill_name}", "success": False}


class PluginSystemDemo:
    """Demonstration of the plugin system."""
    
    def __init__(self):
        """Initialize demo."""
        self.registry = get_plugin_registry()
        self.loader = get_plugin_loader()
    
    async def run_demo(self):
        """Run the complete plugin system demonstration."""
        print("\n" + "="*60)
        print("Connect by Snash Plugin System Demonstration")
        print("="*60)
        
        try:
            # 1. Register demo plugins
            await self.demo_plugin_registration()
            
            # 2. Show plugin management
            await self.demo_plugin_management()
            
            # 3. Test LLM provider
            await self.demo_llm_provider()
            
            # 4. Test agent extension
            await self.demo_agent_extension()
            
            # 5. Show plugin statistics
            await self.demo_statistics()
            
            # 6. Demonstrate configuration
            await self.demo_configuration()
            
            # 7. Show health monitoring
            await self.demo_health_monitoring()
            
        except Exception as e:
            logger.error(f"Demo error: {e}")
            raise
        finally:
            # Cleanup
            await self.cleanup_demo()
    
    async def demo_plugin_registration(self):
        """Demonstrate plugin registration."""
        print("\n1. Plugin Registration Demo")
        print("-" * 30)
        
        # Register demo LLM provider
        print("Registering Demo LLM Provider...")
        success = self.registry.register_plugin(
            DemoLLMProvider,
            config={
                'enabled': True,
                'config': {
                    'model_name': 'demo-gpt-4',
                    'max_tokens': 2000
                }
            }
        )
        print(f"✓ LLM Provider registered: {success}")
        
        # Register demo agent extension
        print("Registering Demo Agent Extension...")
        success = self.registry.register_plugin(
            DemoAgentExtension,
            config={
                'enabled': True,
                'config': {
                    'enabled_skills': ['text_analysis', 'summarization']
                }
            }
        )
        print(f"✓ Agent Extension registered: {success}")
        
        # Load plugins
        print("Loading registered plugins...")
        await asyncio.sleep(0.1)  # Small delay for demo effect
        
        llm_loaded = self.registry.load_plugin('demo_llm')
        agent_loaded = self.registry.load_plugin('demo_agent_ext')
        
        print(f"✓ LLM Provider loaded: {llm_loaded}")
        print(f"✓ Agent Extension loaded: {agent_loaded}")
    
    async def demo_plugin_management(self):
        """Demonstrate plugin management operations."""
        print("\n2. Plugin Management Demo")
        print("-" * 30)
        
        # List all plugins
        plugins = self.registry.get_all_plugins()
        print(f"Total plugins registered: {len(plugins)}")
        
        for name, registration in plugins.items():
            metadata = registration.metadata
            print(f"  - {name}: {metadata.version} ({registration.status.value})")
        
        # Get specific plugin info
        demo_llm = self.registry.get_plugin('demo_llm')
        if demo_llm:
            print(f"\nDemo LLM Provider Details:")
            print(f"  Name: {demo_llm.metadata.name}")
            print(f"  Version: {demo_llm.metadata.version}")
            print(f"  Author: {demo_llm.metadata.author}")
            print(f"  Status: {demo_llm.status.value}")
        
        # Test plugin unload/reload
        print("\nTesting plugin unload/reload...")
        unload_success = self.registry.unload_plugin('demo_llm')
        print(f"✓ Plugin unloaded: {unload_success}")
        
        reload_success = self.registry.load_plugin('demo_llm')
        print(f"✓ Plugin reloaded: {reload_success}")
    
    async def demo_llm_provider(self):
        """Demonstrate LLM provider usage."""
        print("\n3. LLM Provider Demo")
        print("-" * 30)
        
        # Get LLM provider instance
        demo_llm_reg = self.registry.get_plugin('demo_llm')
        if not demo_llm_reg or not demo_llm_reg.instance:
            print("❌ Demo LLM provider not available")
            return
        
        demo_llm = demo_llm_reg.instance
        
        # Test available models
        print("Getting available models...")
        models = await demo_llm.get_available_models()
        print(f"✓ Available models: {models}")
        
        # Test chat completion
        print("\nTesting chat completion...")
        messages = [
            {"role": "user", "content": "Hello, how are you?"}
        ]
        response = await demo_llm.chat_completion(messages, "demo-model-1")
        print(f"✓ Chat response: {response['choices'][0]['message']['content']}")
        
        # Test embedding generation
        print("\nTesting embedding generation...")
        embedding = await demo_llm.generate_embedding("Hello world")
        print(f"✓ Embedding generated: {len(embedding)} dimensions")
    
    async def demo_agent_extension(self):
        """Demonstrate agent extension usage."""
        print("\n4. Agent Extension Demo")
        print("-" * 30)
        
        # Get agent extension instance
        demo_agent_reg = self.registry.get_plugin('demo_agent_ext')
        if not demo_agent_reg or not demo_agent_reg.instance:
            print("❌ Demo agent extension not available")
            return
        
        demo_agent = demo_agent_reg.instance
        
        # Get available skills
        print("Getting available skills...")
        skills = demo_agent.get_skills()
        for skill in skills:
            print(f"  - {skill.name}: {skill.description}")
        
        # Test text analysis skill
        print("\nTesting text analysis skill...")
        from plugins.agent_extensions import AgentContext
        
        context = AgentContext(
            agent_id="demo_agent",
            session_id="demo_session",
            user_id="demo_user",
            metadata={"timestamp": "2024-01-01T00:00:00Z"}
        )
        
        analysis_result = await demo_agent.process_request(
            context,
            "text_analysis",
            {"text": "This is a sample text for analysis. It contains multiple sentences and words."}
        )
        print(f"✓ Analysis result: {analysis_result}")
        
        # Test summarization skill
        print("\nTesting summarization skill...")
        summary_result = await demo_agent.process_request(
            context,
            "summarization",
            {
                "text": "This is a very long text that needs to be summarized. " * 10,
                "max_length": 50
            }
        )
        print(f"✓ Summary result: {summary_result['summary'][:100]}...")
    
    async def demo_statistics(self):
        """Demonstrate plugin statistics."""
        print("\n5. Plugin Statistics Demo")
        print("-" * 30)
        
        # Get registry statistics
        registry_stats = self.registry.get_statistics()
        print("Registry Statistics:")
        for key, value in registry_stats.items():
            print(f"  {key}: {value}")
        
        # Get loader statistics
        loader_stats = self.loader.get_load_statistics()
        print("\nLoader Statistics:")
        for key, value in loader_stats.items():
            if key != 'registry_stats':  # Avoid duplication
                print(f"  {key}: {value}")
    
    async def demo_configuration(self):
        """Demonstrate plugin configuration."""
        print("\n6. Plugin Configuration Demo")
        print("-" * 30)
        
        # Show current configuration
        demo_llm_reg = self.registry.get_plugin('demo_llm')
        if demo_llm_reg:
            print("Current LLM Provider Configuration:")
            print(f"  Config: {demo_llm_reg.config}")
            
            # Get configuration schema
            schema = self.registry.get_plugin_config_schema('demo_llm')
            if schema:
                print(f"  Schema: {schema}")
        
        # Validate configuration
        test_config = {
            'enabled': True,
            'config': {
                'model_name': 'test-model',
                'max_tokens': 1500
            }
        }
        
        is_valid = self.registry.validate_plugin_config('demo_llm', test_config)
        print(f"\n✓ Test configuration valid: {is_valid}")
    
    async def demo_health_monitoring(self):
        """Demonstrate plugin health monitoring."""
        print("\n7. Health Monitoring Demo")
        print("-" * 30)
        
        # Run health checks
        print("Running health checks...")
        health_results = await self.registry.run_health_checks()
        
        for plugin_name, is_healthy in health_results.items():
            status = "✓ Healthy" if is_healthy else "❌ Unhealthy"
            print(f"  {plugin_name}: {status}")
        
        # Show plugin events (if any)
        print("\nRecent plugin events:")
        # This would show actual events in a real implementation
        print("  - demo_llm: Plugin loaded successfully")
        print("  - demo_agent_ext: Plugin loaded successfully")
        print("  - System: Health check completed")
    
    async def cleanup_demo(self):
        """Clean up demo resources."""
        print("\n8. Cleanup")
        print("-" * 30)
        
        # Unload all demo plugins
        plugins_to_unload = ['demo_llm', 'demo_agent_ext']
        
        for plugin_name in plugins_to_unload:
            if self.registry.get_plugin(plugin_name):
                success = self.registry.unload_plugin(plugin_name)
                print(f"✓ Unloaded {plugin_name}: {success}")
        
        print("\n✓ Demo cleanup completed")


async def main():
    """Main demo function."""
    try:
        # Initialize plugin system
        print("Initializing plugin system...")
        
        # Create demo instance and run
        demo = PluginSystemDemo()
        await demo.run_demo()
        
        print("\n" + "="*60)
        print("Plugin System Demonstration Completed Successfully!")
        print("="*60)
        
        # Show CLI usage example
        print("\nCLI Usage Examples:")
        print("  python -m plugins.cli list")
        print("  python -m plugins.cli info demo_llm")
        print("  python -m plugins.cli create my_plugin llm_provider")
        print("  python -m plugins.cli validate my_plugin.py")
        print("  python -m plugins.cli stats")
        
    except Exception as e:
        logger.error(f"Demo failed: {e}")
        raise


if __name__ == '__main__':
    # Run the demo
    asyncio.run(main())