"""Workflow Component Plugin System

Provides extensible workflow components including:
- Custom triggers and conditions
- Data transformation steps
- Action components
- Integration connectors
- Flow control elements
"""

import asyncio
import json
import logging
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union, AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta

from .base import BasePlugin, PluginMetadata

logger = logging.getLogger(__name__)


class ComponentType(Enum):
    """Types of workflow components"""
    TRIGGER = "trigger"
    CONDITION = "condition"
    ACTION = "action"
    TRANSFORM = "transform"
    INTEGRATION = "integration"
    CONTROL = "control"
    UTILITY = "utility"


class ExecutionStatus(Enum):
    """Component execution status"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


@dataclass
class ComponentInput:
    """Input data for workflow component"""
    data: Any
    metadata: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ComponentOutput:
    """Output data from workflow component"""
    data: Any
    status: ExecutionStatus
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    execution_time: Optional[float] = None


@dataclass
class ComponentConfig:
    """Configuration for workflow component"""
    name: str
    type: ComponentType
    parameters: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[int] = None
    retry_count: int = 0
    retry_delay: int = 1
    enabled: bool = True


class WorkflowComponentPlugin(BasePlugin):
    """Base class for workflow component plugins"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="base_workflow_component",
            version="1.0.0",
            description="Base workflow component plugin",
            author="Connect by Snash",
            plugin_type="workflow_component"
        )
    
    @abstractmethod
    async def get_components(self) -> List[ComponentConfig]:
        """Get available workflow components"""
        pass
    
    @abstractmethod
    async def execute_component(
        self,
        component_name: str,
        input_data: ComponentInput,
        config: ComponentConfig
    ) -> ComponentOutput:
        """Execute a workflow component"""
        pass
    
    async def validate_config(self, config: ComponentConfig) -> bool:
        """Validate component configuration"""
        return True
    
    async def get_component_schema(self, component_name: str) -> Dict[str, Any]:
        """Get JSON schema for component configuration"""
        return {}


class DataTransformPlugin(WorkflowComponentPlugin):
    """Data transformation workflow components"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="data_transform_plugin",
            version="1.0.0",
            description="Data transformation workflow components",
            author="Connect by Snash",
            plugin_type="workflow_component",
            dependencies=["jsonpath-ng>=1.5.0", "jinja2>=3.1.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize data transformation tools"""
        try:
            from jsonpath_ng import parse as jsonpath_parse
            from jinja2 import Template
            
            self._jsonpath_parse = jsonpath_parse
            self._jinja_template = Template
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"Required libraries not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        pass
    
    async def get_components(self) -> List[ComponentConfig]:
        """Get data transformation components"""
        return [
            ComponentConfig(
                name="json_extract",
                type=ComponentType.TRANSFORM,
                parameters={
                    "path": {"type": "string", "description": "JSONPath expression"},
                    "default_value": {"type": "any", "description": "Default value if path not found"}
                }
            ),
            ComponentConfig(
                name="json_transform",
                type=ComponentType.TRANSFORM,
                parameters={
                    "template": {"type": "string", "description": "Jinja2 template for transformation"},
                    "output_format": {"type": "string", "enum": ["json", "string"], "default": "json"}
                }
            ),
            ComponentConfig(
                name="filter_data",
                type=ComponentType.TRANSFORM,
                parameters={
                    "condition": {"type": "string", "description": "Filter condition"},
                    "field": {"type": "string", "description": "Field to filter on"}
                }
            ),
            ComponentConfig(
                name="aggregate_data",
                type=ComponentType.TRANSFORM,
                parameters={
                    "operation": {"type": "string", "enum": ["sum", "avg", "count", "min", "max"]},
                    "field": {"type": "string", "description": "Field to aggregate"},
                    "group_by": {"type": "string", "description": "Field to group by"}
                }
            )
        ]
    
    async def execute_component(
        self,
        component_name: str,
        input_data: ComponentInput,
        config: ComponentConfig
    ) -> ComponentOutput:
        """Execute data transformation component"""
        start_time = datetime.now()
        
        try:
            if component_name == "json_extract":
                result = await self._json_extract(input_data, config)
            elif component_name == "json_transform":
                result = await self._json_transform(input_data, config)
            elif component_name == "filter_data":
                result = await self._filter_data(input_data, config)
            elif component_name == "aggregate_data":
                result = await self._aggregate_data(input_data, config)
            else:
                raise ValueError(f"Unknown component: {component_name}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ComponentOutput(
                data=result,
                status=ExecutionStatus.SUCCESS,
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Component {component_name} failed: {e}")
            
            return ComponentOutput(
                data=None,
                status=ExecutionStatus.FAILED,
                error=str(e),
                execution_time=execution_time
            )
    
    async def _json_extract(self, input_data: ComponentInput, config: ComponentConfig) -> Any:
        """Extract data using JSONPath"""
        path = config.parameters.get('path')
        default_value = config.parameters.get('default_value')
        
        if not path:
            raise ValueError("JSONPath is required")
        
        jsonpath_expr = self._jsonpath_parse(path)
        matches = jsonpath_expr.find(input_data.data)
        
        if matches:
            return [match.value for match in matches]
        else:
            return default_value
    
    async def _json_transform(self, input_data: ComponentInput, config: ComponentConfig) -> Any:
        """Transform data using Jinja2 template"""
        template_str = config.parameters.get('template')
        output_format = config.parameters.get('output_format', 'json')
        
        if not template_str:
            raise ValueError("Template is required")
        
        template = self._jinja_template(template_str)
        result = template.render(
            data=input_data.data,
            metadata=input_data.metadata,
            context=input_data.context
        )
        
        if output_format == 'json':
            return json.loads(result)
        else:
            return result
    
    async def _filter_data(self, input_data: ComponentInput, config: ComponentConfig) -> Any:
        """Filter data based on condition"""
        condition = config.parameters.get('condition')
        field = config.parameters.get('field')
        
        if not isinstance(input_data.data, list):
            raise ValueError("Input data must be a list for filtering")
        
        filtered_data = []
        for item in input_data.data:
            if self._evaluate_condition(item, field, condition):
                filtered_data.append(item)
        
        return filtered_data
    
    async def _aggregate_data(self, input_data: ComponentInput, config: ComponentConfig) -> Any:
        """Aggregate data"""
        operation = config.parameters.get('operation')
        field = config.parameters.get('field')
        group_by = config.parameters.get('group_by')
        
        if not isinstance(input_data.data, list):
            raise ValueError("Input data must be a list for aggregation")
        
        if group_by:
            # Group by field and aggregate
            groups = {}
            for item in input_data.data:
                key = item.get(group_by)
                if key not in groups:
                    groups[key] = []
                groups[key].append(item.get(field, 0))
            
            result = {}
            for key, values in groups.items():
                result[key] = self._apply_aggregation(values, operation)
            
            return result
        else:
            # Aggregate all values
            values = [item.get(field, 0) for item in input_data.data]
            return self._apply_aggregation(values, operation)
    
    def _evaluate_condition(self, item: Dict[str, Any], field: str, condition: str) -> bool:
        """Evaluate filter condition"""
        # Simple condition evaluation - can be extended
        value = item.get(field)
        
        if condition.startswith('>'):
            threshold = float(condition[1:].strip())
            return float(value) > threshold
        elif condition.startswith('<'):
            threshold = float(condition[1:].strip())
            return float(value) < threshold
        elif condition.startswith('=='):
            expected = condition[2:].strip().strip('"\'')
            return str(value) == expected
        elif condition.startswith('!='):
            expected = condition[2:].strip().strip('"\'')
            return str(value) != expected
        
        return True
    
    def _apply_aggregation(self, values: List[Any], operation: str) -> Any:
        """Apply aggregation operation"""
        if not values:
            return 0
        
        if operation == 'sum':
            return sum(float(v) for v in values if v is not None)
        elif operation == 'avg':
            numeric_values = [float(v) for v in values if v is not None]
            return sum(numeric_values) / len(numeric_values) if numeric_values else 0
        elif operation == 'count':
            return len(values)
        elif operation == 'min':
            return min(float(v) for v in values if v is not None)
        elif operation == 'max':
            return max(float(v) for v in values if v is not None)
        
        return 0


class NotificationPlugin(WorkflowComponentPlugin):
    """Notification workflow components"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.email_config = self.config.get('email', {})
        self.slack_config = self.config.get('slack', {})
        self.webhook_config = self.config.get('webhook', {})
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="notification_plugin",
            version="1.0.0",
            description="Notification workflow components",
            author="Connect by Snash",
            plugin_type="workflow_component",
            dependencies=["aiohttp>=3.8.0", "aiosmtplib>=1.1.0"]
        )
    
    async def initialize(self) -> bool:
        """Initialize notification clients"""
        try:
            import aiohttp
            import aiosmtplib
            
            self._http_session = aiohttp.ClientSession()
            self._smtp = aiosmtplib
            self._initialized = True
            return True
        except ImportError as e:
            self.logger.error(f"Required libraries not installed: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        if hasattr(self, '_http_session'):
            await self._http_session.close()
    
    async def get_components(self) -> List[ComponentConfig]:
        """Get notification components"""
        return [
            ComponentConfig(
                name="send_email",
                type=ComponentType.ACTION,
                parameters={
                    "to": {"type": "string", "description": "Recipient email address"},
                    "subject": {"type": "string", "description": "Email subject"},
                    "body": {"type": "string", "description": "Email body"},
                    "html": {"type": "boolean", "description": "Send as HTML", "default": False}
                }
            ),
            ComponentConfig(
                name="send_slack_message",
                type=ComponentType.ACTION,
                parameters={
                    "channel": {"type": "string", "description": "Slack channel"},
                    "message": {"type": "string", "description": "Message text"},
                    "username": {"type": "string", "description": "Bot username"}
                }
            ),
            ComponentConfig(
                name="send_webhook",
                type=ComponentType.ACTION,
                parameters={
                    "url": {"type": "string", "description": "Webhook URL"},
                    "method": {"type": "string", "enum": ["POST", "PUT", "PATCH"], "default": "POST"},
                    "headers": {"type": "object", "description": "HTTP headers"},
                    "payload": {"type": "object", "description": "Request payload"}
                }
            )
        ]
    
    async def execute_component(
        self,
        component_name: str,
        input_data: ComponentInput,
        config: ComponentConfig
    ) -> ComponentOutput:
        """Execute notification component"""
        start_time = datetime.now()
        
        try:
            if component_name == "send_email":
                result = await self._send_email(input_data, config)
            elif component_name == "send_slack_message":
                result = await self._send_slack_message(input_data, config)
            elif component_name == "send_webhook":
                result = await self._send_webhook(input_data, config)
            else:
                raise ValueError(f"Unknown component: {component_name}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ComponentOutput(
                data=result,
                status=ExecutionStatus.SUCCESS,
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Component {component_name} failed: {e}")
            
            return ComponentOutput(
                data=None,
                status=ExecutionStatus.FAILED,
                error=str(e),
                execution_time=execution_time
            )
    
    async def _send_email(self, input_data: ComponentInput, config: ComponentConfig) -> Dict[str, Any]:
        """Send email notification"""
        to_email = config.parameters.get('to')
        subject = config.parameters.get('subject')
        body = config.parameters.get('body')
        is_html = config.parameters.get('html', False)
        
        if not all([to_email, subject, body]):
            raise ValueError("Email requires to, subject, and body parameters")
        
        # This is a placeholder - would integrate with actual SMTP
        self.logger.info(f"Sending email to {to_email}: {subject}")
        
        return {
            "recipient": to_email,
            "subject": subject,
            "sent_at": datetime.now().isoformat(),
            "message_id": f"msg_{hash(to_email + subject)}"
        }
    
    async def _send_slack_message(self, input_data: ComponentInput, config: ComponentConfig) -> Dict[str, Any]:
        """Send Slack message"""
        channel = config.parameters.get('channel')
        message = config.parameters.get('message')
        username = config.parameters.get('username', 'Workflow Bot')
        
        if not all([channel, message]):
            raise ValueError("Slack message requires channel and message parameters")
        
        # This is a placeholder - would integrate with Slack API
        self.logger.info(f"Sending Slack message to {channel}: {message[:50]}...")
        
        return {
            "channel": channel,
            "message": message,
            "username": username,
            "sent_at": datetime.now().isoformat(),
            "ts": str(datetime.now().timestamp())
        }
    
    async def _send_webhook(self, input_data: ComponentInput, config: ComponentConfig) -> Dict[str, Any]:
        """Send webhook notification"""
        url = config.parameters.get('url')
        method = config.parameters.get('method', 'POST')
        headers = config.parameters.get('headers', {})
        payload = config.parameters.get('payload', input_data.data)
        
        if not url:
            raise ValueError("Webhook requires URL parameter")
        
        try:
            async with self._http_session.request(
                method=method,
                url=url,
                json=payload,
                headers=headers
            ) as response:
                response_data = await response.text()
                
                return {
                    "url": url,
                    "method": method,
                    "status_code": response.status,
                    "response": response_data[:500],  # Limit response size
                    "sent_at": datetime.now().isoformat()
                }
        
        except Exception as e:
            raise Exception(f"Webhook request failed: {str(e)}")


class ConditionalPlugin(WorkflowComponentPlugin):
    """Conditional logic workflow components"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="conditional_plugin",
            version="1.0.0",
            description="Conditional logic workflow components",
            author="Connect by Snash",
            plugin_type="workflow_component"
        )
    
    async def initialize(self) -> bool:
        """Initialize conditional components"""
        self._initialized = True
        return True
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        pass
    
    async def get_components(self) -> List[ComponentConfig]:
        """Get conditional components"""
        return [
            ComponentConfig(
                name="if_condition",
                type=ComponentType.CONDITION,
                parameters={
                    "condition": {"type": "string", "description": "Condition to evaluate"},
                    "field": {"type": "string", "description": "Field to check"},
                    "operator": {"type": "string", "enum": ["==", "!=", ">", "<", ">=", "<=", "contains", "not_contains"]},
                    "value": {"type": "any", "description": "Value to compare against"}
                }
            ),
            ComponentConfig(
                name="switch_case",
                type=ComponentType.CONTROL,
                parameters={
                    "field": {"type": "string", "description": "Field to switch on"},
                    "cases": {"type": "object", "description": "Case mappings"},
                    "default": {"type": "any", "description": "Default value"}
                }
            ),
            ComponentConfig(
                name="loop_while",
                type=ComponentType.CONTROL,
                parameters={
                    "condition": {"type": "string", "description": "Loop condition"},
                    "max_iterations": {"type": "integer", "description": "Maximum iterations", "default": 100}
                }
            )
        ]
    
    async def execute_component(
        self,
        component_name: str,
        input_data: ComponentInput,
        config: ComponentConfig
    ) -> ComponentOutput:
        """Execute conditional component"""
        start_time = datetime.now()
        
        try:
            if component_name == "if_condition":
                result = await self._evaluate_if_condition(input_data, config)
            elif component_name == "switch_case":
                result = await self._evaluate_switch_case(input_data, config)
            elif component_name == "loop_while":
                result = await self._evaluate_loop_while(input_data, config)
            else:
                raise ValueError(f"Unknown component: {component_name}")
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ComponentOutput(
                data=result,
                status=ExecutionStatus.SUCCESS,
                execution_time=execution_time
            )
        
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"Component {component_name} failed: {e}")
            
            return ComponentOutput(
                data=None,
                status=ExecutionStatus.FAILED,
                error=str(e),
                execution_time=execution_time
            )
    
    async def _evaluate_if_condition(self, input_data: ComponentInput, config: ComponentConfig) -> bool:
        """Evaluate if condition"""
        field = config.parameters.get('field')
        operator = config.parameters.get('operator')
        value = config.parameters.get('value')
        
        if isinstance(input_data.data, dict):
            field_value = input_data.data.get(field)
        else:
            field_value = input_data.data
        
        return self._compare_values(field_value, operator, value)
    
    async def _evaluate_switch_case(self, input_data: ComponentInput, config: ComponentConfig) -> Any:
        """Evaluate switch case"""
        field = config.parameters.get('field')
        cases = config.parameters.get('cases', {})
        default = config.parameters.get('default')
        
        if isinstance(input_data.data, dict):
            switch_value = input_data.data.get(field)
        else:
            switch_value = input_data.data
        
        return cases.get(str(switch_value), default)
    
    async def _evaluate_loop_while(self, input_data: ComponentInput, config: ComponentConfig) -> Dict[str, Any]:
        """Evaluate loop while condition"""
        condition = config.parameters.get('condition')
        max_iterations = config.parameters.get('max_iterations', 100)
        
        iterations = 0
        current_data = input_data.data
        
        while iterations < max_iterations:
            # Simple condition evaluation - would be more sophisticated in practice
            if not self._evaluate_simple_condition(current_data, condition):
                break
            
            iterations += 1
            # In a real implementation, this would execute nested workflow steps
        
        return {
            "iterations": iterations,
            "final_data": current_data,
            "condition": condition
        }
    
    def _compare_values(self, field_value: Any, operator: str, compare_value: Any) -> bool:
        """Compare two values using the specified operator"""
        if operator == "==":
            return field_value == compare_value
        elif operator == "!=":
            return field_value != compare_value
        elif operator == ">":
            return float(field_value) > float(compare_value)
        elif operator == "<":
            return float(field_value) < float(compare_value)
        elif operator == ">=":
            return float(field_value) >= float(compare_value)
        elif operator == "<=":
            return float(field_value) <= float(compare_value)
        elif operator == "contains":
            return str(compare_value) in str(field_value)
        elif operator == "not_contains":
            return str(compare_value) not in str(field_value)
        
        return False
    
    def _evaluate_simple_condition(self, data: Any, condition: str) -> bool:
        """Evaluate simple condition string"""
        # This is a simplified implementation
        # In practice, would use a proper expression evaluator
        return True  # Placeholder