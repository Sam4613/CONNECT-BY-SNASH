#!/usr/bin/env python3
"""Plugin CLI Management Tool for Connect by Snash Framework.

This module provides command-line interface for managing plugins,
including installation, removal, configuration, and development tools.
"""

import os
import sys
import argparse
import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime
import subprocess
import shutil
import tempfile
import zipfile
import requests
from tabulate import tabulate
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.syntax import Syntax

from .loader import PluginLoader, get_plugin_loader, initialize_plugin_system
from .registry import PluginRegistry, get_plugin_registry
from .base import PluginStatus

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Rich console for beautiful output
console = Console()


class PluginCLI:
    """Command-line interface for plugin management."""
    
    def __init__(self):
        """Initialize Plugin CLI."""
        self.loader = get_plugin_loader()
        self.registry = get_plugin_registry()
        self.config_path = None
        
    def list_plugins(self, status_filter: Optional[str] = None, category_filter: Optional[str] = None):
        """List all plugins with their status.
        
        Args:
            status_filter: Filter by plugin status (active, inactive, error)
            category_filter: Filter by plugin category
        """
        try:
            plugins = self.registry.get_all_plugins()
            
            if not plugins:
                console.print("[yellow]No plugins found.[/yellow]")
                return
            
            # Filter plugins
            if status_filter:
                status_map = {
                    'active': PluginStatus.ACTIVE,
                    'inactive': PluginStatus.INACTIVE,
                    'error': PluginStatus.ERROR,
                    'loading': PluginStatus.LOADING
                }
                if status_filter.lower() in status_map:
                    plugins = {k: v for k, v in plugins.items() 
                             if v.status == status_map[status_filter.lower()]}
            
            if category_filter:
                plugins = {k: v for k, v in plugins.items() 
                         if v.metadata and category_filter.lower() in v.metadata.category.lower()}
            
            # Create table
            table = Table(title="Plugin List")
            table.add_column("Name", style="cyan")
            table.add_column("Version", style="magenta")
            table.add_column("Status", style="green")
            table.add_column("Category", style="blue")
            table.add_column("Description", style="white")
            
            for name, registration in plugins.items():
                status_color = {
                    PluginStatus.ACTIVE: "[green]Active[/green]",
                    PluginStatus.INACTIVE: "[yellow]Inactive[/yellow]",
                    PluginStatus.ERROR: "[red]Error[/red]",
                    PluginStatus.LOADING: "[blue]Loading[/blue]"
                }.get(registration.status, "[gray]Unknown[/gray]")
                
                metadata = registration.metadata
                table.add_row(
                    name,
                    metadata.version if metadata else "Unknown",
                    status_color,
                    metadata.category if metadata else "Unknown",
                    (metadata.description[:50] + "...") if metadata and len(metadata.description) > 50 
                    else (metadata.description if metadata else "No description")
                )
            
            console.print(table)
            
        except Exception as e:
            console.print(f"[red]Error listing plugins: {e}[/red]")
    
    def show_plugin_info(self, plugin_name: str):
        """Show detailed information about a plugin.
        
        Args:
            plugin_name: Name of the plugin
        """
        try:
            plugin_info = self.registry.get_plugin(plugin_name)
            if not plugin_info:
                console.print(f"[red]Plugin '{plugin_name}' not found.[/red]")
                return
            
            metadata = plugin_info.metadata
            if not metadata:
                console.print(f"[yellow]No metadata available for plugin '{plugin_name}'.[/yellow]")
                return
            
            # Create info panel
            info_text = f"""
[bold cyan]Name:[/bold cyan] {metadata.name}
[bold cyan]Version:[/bold cyan] {metadata.version}
[bold cyan]Author:[/bold cyan] {metadata.author}
[bold cyan]Category:[/bold cyan] {metadata.category}
[bold cyan]Status:[/bold cyan] {plugin_info.status.value}
[bold cyan]Description:[/bold cyan] {metadata.description}

[bold cyan]Dependencies:[/bold cyan]
{chr(10).join(f"  - {dep}" for dep in metadata.dependencies) if metadata.dependencies else "  None"}

[bold cyan]Configuration Schema:[/bold cyan]
{json.dumps(metadata.config_schema, indent=2) if metadata.config_schema else "  None"}
            """
            
            panel = Panel(info_text, title=f"Plugin Information: {plugin_name}", border_style="blue")
            console.print(panel)
            
        except Exception as e:
            console.print(f"[red]Error showing plugin info: {e}[/red]")
    
    def enable_plugin(self, plugin_name: str):
        """Enable a plugin.
        
        Args:
            plugin_name: Name of the plugin to enable
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task(f"Enabling plugin '{plugin_name}'...", total=None)
                
                success = self.registry.load_plugin(plugin_name)
                
                if success:
                    console.print(f"[green]✓ Plugin '{plugin_name}' enabled successfully.[/green]")
                else:
                    console.print(f"[red]✗ Failed to enable plugin '{plugin_name}'.[/red]")
                    
        except Exception as e:
            console.print(f"[red]Error enabling plugin: {e}[/red]")
    
    def disable_plugin(self, plugin_name: str):
        """Disable a plugin.
        
        Args:
            plugin_name: Name of the plugin to disable
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task(f"Disabling plugin '{plugin_name}'...", total=None)
                
                success = self.registry.unload_plugin(plugin_name)
                
                if success:
                    console.print(f"[green]✓ Plugin '{plugin_name}' disabled successfully.[/green]")
                else:
                    console.print(f"[red]✗ Failed to disable plugin '{plugin_name}'.[/red]")
                    
        except Exception as e:
            console.print(f"[red]Error disabling plugin: {e}[/red]")
    
    def reload_plugin(self, plugin_name: str):
        """Reload a plugin.
        
        Args:
            plugin_name: Name of the plugin to reload
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task(f"Reloading plugin '{plugin_name}'...", total=None)
                
                success = self.loader.reload_plugin(plugin_name)
                
                if success:
                    console.print(f"[green]✓ Plugin '{plugin_name}' reloaded successfully.[/green]")
                else:
                    console.print(f"[red]✗ Failed to reload plugin '{plugin_name}'.[/red]")
                    
        except Exception as e:
            console.print(f"[red]Error reloading plugin: {e}[/red]")
    
    def install_plugin(self, source: str, name: Optional[str] = None):
        """Install a plugin from various sources.
        
        Args:
            source: Plugin source (file path, URL, or package name)
            name: Optional custom name for the plugin
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task("Installing plugin...", total=None)
                
                # Determine source type
                if source.startswith(('http://', 'https://')):
                    success = self._install_from_url(source, name, progress, task)
                elif Path(source).exists():
                    success = self._install_from_file(source, name, progress, task)
                else:
                    success = self._install_from_package(source, name, progress, task)
                
                if success:
                    console.print(f"[green]✓ Plugin installed successfully.[/green]")
                else:
                    console.print(f"[red]✗ Failed to install plugin.[/red]")
                    
        except Exception as e:
            console.print(f"[red]Error installing plugin: {e}[/red]")
    
    def _install_from_url(self, url: str, name: Optional[str], progress, task) -> bool:
        """Install plugin from URL."""
        try:
            progress.update(task, description="Downloading plugin...")
            
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tmp_file:
                for chunk in response.iter_content(chunk_size=8192):
                    tmp_file.write(chunk)
                tmp_path = tmp_file.name
            
            # Install from temporary file
            success = self._install_from_file(tmp_path, name, progress, task)
            
            # Clean up
            os.unlink(tmp_path)
            
            return success
            
        except Exception as e:
            logger.error(f"Error installing from URL: {e}")
            return False
    
    def _install_from_file(self, file_path: str, name: Optional[str], progress, task) -> bool:
        """Install plugin from file."""
        try:
            file_path = Path(file_path)
            
            if file_path.suffix == '.py':
                # Single Python file
                progress.update(task, description="Loading Python plugin...")
                result = self.loader.load_plugin_from_file(file_path)
                
                if result.success and result.plugin_class:
                    # Register plugin
                    plugin_name = name or result.metadata.name
                    self.registry.register_plugin(result.plugin_class, config={'enabled': True})
                    return True
                    
            elif file_path.suffix == '.zip':
                # Plugin package
                progress.update(task, description="Extracting plugin package...")
                
                with tempfile.TemporaryDirectory() as tmp_dir:
                    with zipfile.ZipFile(file_path, 'r') as zip_ref:
                        zip_ref.extractall(tmp_dir)
                    
                    # Look for plugin files
                    plugin_files = list(Path(tmp_dir).rglob('*.py'))
                    
                    for plugin_file in plugin_files:
                        result = self.loader.load_plugin_from_file(plugin_file)
                        if result.success:
                            plugin_name = name or result.metadata.name
                            self.registry.register_plugin(result.plugin_class, config={'enabled': True})
                            return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error installing from file: {e}")
            return False
    
    def _install_from_package(self, package_name: str, name: Optional[str], progress, task) -> bool:
        """Install plugin from package manager."""
        try:
            progress.update(task, description=f"Installing package {package_name}...")
            
            # Use pip to install package
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', package_name],
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"pip install failed: {result.stderr}")
                return False
            
            progress.update(task, description="Loading installed plugin...")
            
            # Try to load the plugin
            result = self.loader.load_plugin_from_module(package_name)
            
            if result.success and result.plugin_class:
                plugin_name = name or result.metadata.name
                self.registry.register_plugin(result.plugin_class, config={'enabled': True})
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error installing from package: {e}")
            return False
    
    def uninstall_plugin(self, plugin_name: str):
        """Uninstall a plugin.
        
        Args:
            plugin_name: Name of the plugin to uninstall
        """
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console
            ) as progress:
                task = progress.add_task(f"Uninstalling plugin '{plugin_name}'...", total=None)
                
                success = self.loader.unload_plugin(plugin_name)
                
                if success:
                    console.print(f"[green]✓ Plugin '{plugin_name}' uninstalled successfully.[/green]")
                else:
                    console.print(f"[red]✗ Failed to uninstall plugin '{plugin_name}'.[/red]")
                    
        except Exception as e:
            console.print(f"[red]Error uninstalling plugin: {e}[/red]")
    
    def validate_plugin(self, plugin_path: str):
        """Validate a plugin file.
        
        Args:
            plugin_path: Path to the plugin file
        """
        try:
            plugin_path = Path(plugin_path)
            
            if not plugin_path.exists():
                console.print(f"[red]Plugin file not found: {plugin_path}[/red]")
                return
            
            console.print(f"[blue]Validating plugin: {plugin_path}[/blue]")
            
            # Load plugin
            result = self.loader.load_plugin_from_file(plugin_path)
            
            if result.success:
                console.print(f"[green]✓ Plugin validation successful[/green]")
                
                # Show plugin info
                if result.metadata:
                    info_text = f"""
[bold]Name:[/bold] {result.metadata.name}
[bold]Version:[/bold] {result.metadata.version}
[bold]Author:[/bold] {result.metadata.author}
[bold]Category:[/bold] {result.metadata.category}
[bold]Description:[/bold] {result.metadata.description}
                    """
                    panel = Panel(info_text, title="Plugin Information", border_style="green")
                    console.print(panel)
            else:
                console.print(f"[red]✗ Plugin validation failed: {result.error}[/red]")
                
        except Exception as e:
            console.print(f"[red]Error validating plugin: {e}[/red]")
    
    def create_plugin_template(self, plugin_name: str, plugin_type: str, output_dir: str = "."):
        """Create a plugin template.
        
        Args:
            plugin_name: Name of the new plugin
            plugin_type: Type of plugin (llm_provider, agent_extension, workflow_component, integration)
            output_dir: Output directory for the template
        """
        try:
            output_path = Path(output_dir) / f"{plugin_name}.py"
            
            if output_path.exists():
                console.print(f"[red]File already exists: {output_path}[/red]")
                return
            
            # Generate template based on type
            template = self._generate_plugin_template(plugin_name, plugin_type)
            
            # Write template
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(template)
            
            console.print(f"[green]✓ Plugin template created: {output_path}[/green]")
            
            # Show template preview
            syntax = Syntax(template, "python", theme="monokai", line_numbers=True)
            console.print(Panel(syntax, title=f"Generated Template: {plugin_name}", border_style="blue"))
            
        except Exception as e:
            console.print(f"[red]Error creating plugin template: {e}[/red]")
    
    def _generate_plugin_template(self, plugin_name: str, plugin_type: str) -> str:
        """Generate plugin template code."""
        class_name = ''.join(word.capitalize() for word in plugin_name.split('_'))
        
        templates = {
            'llm_provider': f'''
"""Custom LLM Provider Plugin: {plugin_name}"""

from typing import Dict, List, Any, Optional
from ..llm_providers import LLMProviderPlugin
from ..base import PluginMetadata


class {class_name}Provider(LLMProviderPlugin):
    """Custom LLM Provider implementation."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="{plugin_name}",
            version="1.0.0",
            author="Your Name",
            description="Custom LLM Provider",
            category="llm_provider",
            dependencies=[],
            config_schema={{
                "type": "object",
                "properties": {{
                    "api_key": {{"type": "string"}},
                    "base_url": {{"type": "string"}},
                    "timeout": {{"type": "integer", "default": 30}}
                }},
                "required": ["api_key"]
            }}
        )
    
    async def get_available_models(self) -> List[str]:
        """Get list of available models."""
        # Implement your model discovery logic
        return ["model-1", "model-2"]
    
    async def chat_completion(self, messages: List[Dict[str, str]], model: str, **kwargs) -> Dict[str, Any]:
        """Generate chat completion."""
        # Implement your chat completion logic
        return {{
            "choices": [{{
                "message": {{
                    "role": "assistant",
                    "content": "Hello from {plugin_name}!"
                }}
            }}]
        }}
    
    async def generate_embedding(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate text embedding."""
        # Implement your embedding logic
        return [0.0] * 1536  # Example embedding dimension
''',
            'agent_extension': f'''
"""Custom Agent Extension Plugin: {plugin_name}"""

from typing import Dict, List, Any, Optional
from ..agent_extensions import AgentExtensionPlugin, AgentContext, AgentSkill, AgentCapability
from ..base import PluginMetadata


class {class_name}Extension(AgentExtensionPlugin):
    """Custom Agent Extension implementation."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="{plugin_name}",
            version="1.0.0",
            author="Your Name",
            description="Custom Agent Extension",
            category="agent_extension",
            dependencies=[],
            config_schema={{
                "type": "object",
                "properties": {{
                    "enabled": {{"type": "boolean", "default": True}}
                }}
            }}
        )
    
    def get_skills(self) -> List[AgentSkill]:
        """Get available skills."""
        return [
            AgentSkill(
                name="custom_skill",
                description="A custom skill",
                capability=AgentCapability.ANALYSIS,
                parameters={{
                    "input": {{"type": "string", "description": "Input text"}}
                }}
            )
        ]
    
    async def process_request(self, context: AgentContext, skill_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Process agent request."""
        if skill_name == "custom_skill":
            input_text = parameters.get("input", "")
            # Implement your custom logic
            return {{
                "result": f"Processed: {{input_text}}",
                "success": True
            }}
        
        return {{"error": f"Unknown skill: {{skill_name}}", "success": False}}
''',
            'workflow_component': f'''
"""Custom Workflow Component Plugin: {plugin_name}"""

from typing import Dict, List, Any
from ..workflow_components import WorkflowComponentPlugin, ComponentType, ComponentInput, ComponentOutput
from ..base import PluginMetadata


class {class_name}Component(WorkflowComponentPlugin):
    """Custom Workflow Component implementation."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="{plugin_name}",
            version="1.0.0",
            author="Your Name",
            description="Custom Workflow Component",
            category="workflow_component",
            dependencies=[],
            config_schema={{
                "type": "object",
                "properties": {{
                    "enabled": {{"type": "boolean", "default": True}}
                }}
            }}
        )
    
    def get_components(self) -> List[str]:
        """Get available components."""
        return ["custom_action"]
    
    async def execute_component(self, component_name: str, inputs: ComponentInput) -> ComponentOutput:
        """Execute workflow component."""
        if component_name == "custom_action":
            # Implement your custom action logic
            result = {{
                "message": f"Custom action executed with data: {{inputs.data}}",
                "timestamp": inputs.context.get("timestamp")
            }}
            
            return ComponentOutput(
                data=result,
                success=True,
                context=inputs.context
            )
        
        return ComponentOutput(
            data={{}},
            success=False,
            error=f"Unknown component: {{component_name}}",
            context=inputs.context
        )
''',
            'integration': f'''
"""Custom Integration Plugin: {plugin_name}"""

from typing import Dict, List, Any
from ..integrations import IntegrationPlugin, IntegrationType, IntegrationRequest, IntegrationResponse
from ..base import PluginMetadata


class {class_name}Integration(IntegrationPlugin):
    """Custom Integration implementation."""
    
    @classmethod
    def get_metadata(cls) -> PluginMetadata:
        return PluginMetadata(
            name="{plugin_name}",
            version="1.0.0",
            author="Your Name",
            description="Custom Integration",
            category="integration",
            dependencies=[],
            config_schema={{
                "type": "object",
                "properties": {{
                    "api_key": {{"type": "string"}},
                    "base_url": {{"type": "string"}}
                }},
                "required": ["api_key"]
            }}
        )
    
    def get_integration_type(self) -> IntegrationType:
        """Get integration type."""
        return IntegrationType.API
    
    def get_supported_operations(self) -> List[str]:
        """Get supported operations."""
        return ["custom_operation"]
    
    async def execute_operation(self, request: IntegrationRequest) -> IntegrationResponse:
        """Execute integration operation."""
        if request.operation == "custom_operation":
            # Implement your custom operation logic
            result = {{
                "message": "Custom operation executed",
                "data": request.data
            }}
            
            return IntegrationResponse(
                success=True,
                data=result,
                metadata={{"operation": request.operation}}
            )
        
        return IntegrationResponse(
            success=False,
            error=f"Unsupported operation: {{request.operation}}"
        )
'''
        }
        
        return templates.get(plugin_type, templates['agent_extension'])
    
    def show_statistics(self):
        """Show plugin system statistics."""
        try:
            stats = self.loader.get_load_statistics()
            registry_stats = self.registry.get_statistics()
            
            # Create statistics table
            table = Table(title="Plugin System Statistics")
            table.add_column("Metric", style="cyan")
            table.add_column("Value", style="magenta")
            
            table.add_row("Loaded Modules", str(stats['loaded_modules']))
            table.add_row("Registered Plugins", str(stats['registered_plugins']))
            table.add_row("Active Plugins", str(stats['active_plugins']))
            table.add_row("Plugin Categories", str(registry_stats.get('categories', 0)))
            table.add_row("Total Health Checks", str(registry_stats.get('health_checks', 0)))
            table.add_row("Failed Health Checks", str(registry_stats.get('failed_health_checks', 0)))
            
            console.print(table)
            
        except Exception as e:
            console.print(f"[red]Error showing statistics: {e}[/red]")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Connect by Snash Plugin Management CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--config', '-c',
        help='Path to plugin configuration file',
        default='config/plugins.yaml'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List plugins')
    list_parser.add_argument('--status', choices=['active', 'inactive', 'error', 'loading'], help='Filter by status')
    list_parser.add_argument('--category', help='Filter by category')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Show plugin information')
    info_parser.add_argument('plugin_name', help='Name of the plugin')
    
    # Enable command
    enable_parser = subparsers.add_parser('enable', help='Enable a plugin')
    enable_parser.add_argument('plugin_name', help='Name of the plugin')
    
    # Disable command
    disable_parser = subparsers.add_parser('disable', help='Disable a plugin')
    disable_parser.add_argument('plugin_name', help='Name of the plugin')
    
    # Reload command
    reload_parser = subparsers.add_parser('reload', help='Reload a plugin')
    reload_parser.add_argument('plugin_name', help='Name of the plugin')
    
    # Install command
    install_parser = subparsers.add_parser('install', help='Install a plugin')
    install_parser.add_argument('source', help='Plugin source (file, URL, or package)')
    install_parser.add_argument('--name', help='Custom plugin name')
    
    # Uninstall command
    uninstall_parser = subparsers.add_parser('uninstall', help='Uninstall a plugin')
    uninstall_parser.add_argument('plugin_name', help='Name of the plugin')
    
    # Validate command
    validate_parser = subparsers.add_parser('validate', help='Validate a plugin file')
    validate_parser.add_argument('plugin_path', help='Path to the plugin file')
    
    # Create command
    create_parser = subparsers.add_parser('create', help='Create a plugin template')
    create_parser.add_argument('plugin_name', help='Name of the new plugin')
    create_parser.add_argument('plugin_type', 
                              choices=['llm_provider', 'agent_extension', 'workflow_component', 'integration'],
                              help='Type of plugin')
    create_parser.add_argument('--output', '-o', default='.', help='Output directory')
    
    # Stats command
    stats_parser = subparsers.add_parser('stats', help='Show plugin system statistics')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Initialize CLI
    cli = PluginCLI()
    cli.config_path = args.config
    
    # Initialize plugin system if config exists
    if Path(args.config).exists():
        initialize_plugin_system(args.config)
    
    # Execute command
    try:
        if args.command == 'list':
            cli.list_plugins(args.status, args.category)
        elif args.command == 'info':
            cli.show_plugin_info(args.plugin_name)
        elif args.command == 'enable':
            cli.enable_plugin(args.plugin_name)
        elif args.command == 'disable':
            cli.disable_plugin(args.plugin_name)
        elif args.command == 'reload':
            cli.reload_plugin(args.plugin_name)
        elif args.command == 'install':
            cli.install_plugin(args.source, args.name)
        elif args.command == 'uninstall':
            cli.uninstall_plugin(args.plugin_name)
        elif args.command == 'validate':
            cli.validate_plugin(args.plugin_path)
        elif args.command == 'create':
            cli.create_plugin_template(args.plugin_name, args.plugin_type, args.output)
        elif args.command == 'stats':
            cli.show_statistics()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        logger.exception("CLI error")


if __name__ == '__main__':
    main()