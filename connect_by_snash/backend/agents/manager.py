# -*- coding: utf-8 -*-
"""
Connect by Snash - Agent Manager

Advanced AI agent management system with support for:
- Multi-LLM agent orchestration
- Agent lifecycle management
- Conversation handling and context management
- Performance monitoring and analytics
- Agent templates and configurations
- Real-time communication and coordination

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Any, Optional, Callable, Union, AsyncGenerator
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
import aiohttp
import openai
from anthropic import AsyncAnthropic

class AgentStatus(Enum):
    """Agent status enumeration"""
    INACTIVE = "inactive"
    ACTIVE = "active"
    BUSY = "busy"
    ERROR = "error"
    MAINTENANCE = "maintenance"

class AgentType(Enum):
    """Agent type enumeration"""
    GENERAL = "general"
    SPECIALIST = "specialist"
    COORDINATOR = "coordinator"
    ANALYZER = "analyzer"
    CREATOR = "creator"
    REVIEWER = "reviewer"
    ASSISTANT = "assistant"
    RESEARCHER = "researcher"

class ModelProvider(Enum):
    """AI model provider enumeration"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    COHERE = "cohere"
    HUGGINGFACE = "huggingface"
    LOCAL = "local"

@dataclass
class AgentCapability:
    """Agent capability definition"""
    name: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True

@dataclass
class AgentConfiguration:
    """Agent configuration settings"""
    model_provider: ModelProvider
    model_name: str
    temperature: float = 0.7
    max_tokens: int = 2048
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    timeout: int = 30
    max_retries: int = 3
    context_window: int = 4096
    memory_enabled: bool = True
    streaming: bool = False
    
@dataclass
class ConversationMessage:
    """Conversation message"""
    id: str
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
@dataclass
class Conversation:
    """Agent conversation"""
    id: str
    agent_id: str
    user_id: Optional[str]
    messages: List[ConversationMessage] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    active: bool = True

@dataclass
class AgentMetrics:
    """Agent performance metrics"""
    total_conversations: int = 0
    total_messages: int = 0
    average_response_time: float = 0.0
    success_rate: float = 100.0
    error_count: int = 0
    uptime: timedelta = field(default_factory=lambda: timedelta(0))
    last_activity: Optional[datetime] = None
    
class AIAgent:
    """AI Agent implementation"""
    
    def __init__(self, agent_id: str, name: str, agent_type: AgentType, 
                 system_prompt: str, config: AgentConfiguration,
                 capabilities: List[AgentCapability] = None):
        self.id = agent_id
        self.name = name
        self.type = agent_type
        self.system_prompt = system_prompt
        self.config = config
        self.capabilities = capabilities or []
        self.status = AgentStatus.INACTIVE
        self.metrics = AgentMetrics()
        self.conversations: Dict[str, Conversation] = {}
        self.logger = logging.getLogger(f"{__name__}.{self.id}")
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        
        # Initialize model client
        self._initialize_client()
        
    def _initialize_client(self):
        """Initialize the AI model client"""
        try:
            if self.config.model_provider == ModelProvider.OPENAI:
                self.client = openai.AsyncOpenAI()
            elif self.config.model_provider == ModelProvider.ANTHROPIC:
                self.client = AsyncAnthropic()
            else:
                self.client = None
                self.logger.warning(f"Unsupported model provider: {self.config.model_provider}")
        except Exception as e:
            self.logger.error(f"Failed to initialize client: {str(e)}")
            self.client = None
    
    async def start(self):
        """Start the agent"""
        try:
            self.status = AgentStatus.ACTIVE
            self.metrics.last_activity = datetime.utcnow()
            self.logger.info(f"Agent {self.name} started")
        except Exception as e:
            self.status = AgentStatus.ERROR
            self.logger.error(f"Failed to start agent: {str(e)}")
            raise
    
    async def stop(self):
        """Stop the agent"""
        try:
            self.status = AgentStatus.INACTIVE
            self.logger.info(f"Agent {self.name} stopped")
        except Exception as e:
            self.logger.error(f"Failed to stop agent: {str(e)}")
    
    async def process_message(self, message: str, conversation_id: Optional[str] = None,
                            context: Optional[Dict[str, Any]] = None) -> str:
        """Process a message and generate response"""
        start_time = datetime.utcnow()
        
        try:
            self.status = AgentStatus.BUSY
            
            # Get or create conversation
            if conversation_id:
                conversation = self.conversations.get(conversation_id)
                if not conversation:
                    conversation = Conversation(
                        id=conversation_id,
                        agent_id=self.id,
                        user_id=context.get("user_id") if context else None
                    )
                    self.conversations[conversation_id] = conversation
            else:
                conversation_id = str(uuid.uuid4())
                conversation = Conversation(
                    id=conversation_id,
                    agent_id=self.id,
                    user_id=context.get("user_id") if context else None
                )
                self.conversations[conversation_id] = conversation
            
            # Add user message
            user_message = ConversationMessage(
                id=str(uuid.uuid4()),
                role="user",
                content=message,
                metadata=context or {}
            )
            conversation.messages.append(user_message)
            
            # Generate response
            response = await self._generate_response(conversation)
            
            # Add assistant message
            assistant_message = ConversationMessage(
                id=str(uuid.uuid4()),
                role="assistant",
                content=response
            )
            conversation.messages.append(assistant_message)
            
            # Update conversation
            conversation.updated_at = datetime.utcnow()
            
            # Update metrics
            response_time = (datetime.utcnow() - start_time).total_seconds()
            self._update_metrics(response_time, success=True)
            
            self.status = AgentStatus.ACTIVE
            return response
            
        except Exception as e:
            self.logger.error(f"Failed to process message: {str(e)}")
            self._update_metrics(0, success=False)
            self.status = AgentStatus.ERROR
            raise
    
    async def _generate_response(self, conversation: Conversation) -> str:
        """Generate AI response"""
        try:
            # Prepare messages for API
            messages = []
            
            # Add system prompt
            if self.system_prompt:
                messages.append({
                    "role": "system",
                    "content": self.system_prompt
                })
            
            # Add conversation history
            for msg in conversation.messages[-10:]:  # Last 10 messages
                messages.append({
                    "role": msg.role,
                    "content": msg.content
                })
            
            # Generate response based on provider
            if self.config.model_provider == ModelProvider.OPENAI:
                return await self._generate_openai_response(messages)
            elif self.config.model_provider == ModelProvider.ANTHROPIC:
                return await self._generate_anthropic_response(messages)
            else:
                return "I'm sorry, I'm currently unable to process your request."
                
        except Exception as e:
            self.logger.error(f"Failed to generate response: {str(e)}")
            raise
    
    async def _generate_openai_response(self, messages: List[Dict[str, str]]) -> str:
        """Generate response using OpenAI API"""
        try:
            response = await self.client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                top_p=self.config.top_p,
                frequency_penalty=self.config.frequency_penalty,
                presence_penalty=self.config.presence_penalty
            )
            return response.choices[0].message.content
        except Exception as e:
            self.logger.error(f"OpenAI API error: {str(e)}")
            raise
    
    async def _generate_anthropic_response(self, messages: List[Dict[str, str]]) -> str:
        """Generate response using Anthropic API"""
        try:
            # Convert messages format for Anthropic
            system_message = ""
            user_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_message = msg["content"]
                else:
                    user_messages.append(msg)
            
            response = await self.client.messages.create(
                model=self.config.model_name,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                system=system_message,
                messages=user_messages
            )
            return response.content[0].text
        except Exception as e:
            self.logger.error(f"Anthropic API error: {str(e)}")
            raise
    
    def _update_metrics(self, response_time: float, success: bool):
        """Update agent metrics"""
        self.metrics.total_messages += 1
        
        if success:
            # Update average response time
            if self.metrics.average_response_time == 0:
                self.metrics.average_response_time = response_time
            else:
                self.metrics.average_response_time = (
                    (self.metrics.average_response_time + response_time) / 2
                )
        else:
            self.metrics.error_count += 1
        
        # Update success rate
        self.metrics.success_rate = (
            (self.metrics.total_messages - self.metrics.error_count) / 
            self.metrics.total_messages * 100
        )
        
        self.metrics.last_activity = datetime.utcnow()
    
    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        """Get conversation by ID"""
        return self.conversations.get(conversation_id)
    
    def list_conversations(self) -> List[Conversation]:
        """List all conversations"""
        return list(self.conversations.values())
    
    def clear_conversation(self, conversation_id: str) -> bool:
        """Clear a conversation"""
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
            return True
        return False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert agent to dictionary"""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type.value,
            "system_prompt": self.system_prompt,
            "status": self.status.value,
            "config": {
                "model_provider": self.config.model_provider.value,
                "model_name": self.config.model_name,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "top_p": self.config.top_p,
                "frequency_penalty": self.config.frequency_penalty,
                "presence_penalty": self.config.presence_penalty,
                "timeout": self.config.timeout,
                "max_retries": self.config.max_retries,
                "context_window": self.config.context_window,
                "memory_enabled": self.config.memory_enabled,
                "streaming": self.config.streaming
            },
            "capabilities": [{
                "name": cap.name,
                "description": cap.description,
                "parameters": cap.parameters,
                "enabled": cap.enabled
            } for cap in self.capabilities],
            "metrics": {
                "total_conversations": len(self.conversations),
                "total_messages": self.metrics.total_messages,
                "average_response_time": self.metrics.average_response_time,
                "success_rate": self.metrics.success_rate,
                "error_count": self.metrics.error_count,
                "last_activity": self.metrics.last_activity.isoformat() if self.metrics.last_activity else None
            },
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }

class AgentManager:
    """AI Agent management system"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        self.agents: Dict[str, AIAgent] = {}
        self.agent_templates: Dict[str, Dict[str, Any]] = {}
        self.running = False
        
        # Load default templates
        self._load_default_templates()
        
        self.logger.info("Agent manager initialized")
    
    def _load_default_templates(self):
        """Load default agent templates"""
        self.agent_templates.update({
            "general_assistant": {
                "name": "General Assistant",
                "type": AgentType.ASSISTANT.value,
                "system_prompt": "You are a helpful AI assistant. Provide accurate, helpful, and friendly responses to user queries.",
                "config": {
                    "model_provider": ModelProvider.OPENAI.value,
                    "model_name": "gpt-4-turbo-preview",
                    "temperature": 0.7,
                    "max_tokens": 2048
                },
                "capabilities": [
                    {"name": "general_knowledge", "description": "General knowledge and information"},
                    {"name": "problem_solving", "description": "Problem solving and analysis"},
                    {"name": "writing_assistance", "description": "Writing and editing assistance"}
                ]
            },
            "data_analyst": {
                "name": "Data Analyst",
                "type": AgentType.ANALYZER.value,
                "system_prompt": "You are a data analysis expert. Help users analyze data, create visualizations, and derive insights.",
                "config": {
                    "model_provider": ModelProvider.OPENAI.value,
                    "model_name": "gpt-4-turbo-preview",
                    "temperature": 0.3,
                    "max_tokens": 3000
                },
                "capabilities": [
                    {"name": "data_analysis", "description": "Statistical analysis and data processing"},
                    {"name": "visualization", "description": "Data visualization and charting"},
                    {"name": "insights", "description": "Data insights and recommendations"}
                ]
            },
            "content_creator": {
                "name": "Content Creator",
                "type": AgentType.CREATOR.value,
                "system_prompt": "You are a creative content specialist. Help users create engaging content, copy, and marketing materials.",
                "config": {
                    "model_provider": ModelProvider.OPENAI.value,
                    "model_name": "gpt-4-turbo-preview",
                    "temperature": 0.8,
                    "max_tokens": 2500
                },
                "capabilities": [
                    {"name": "copywriting", "description": "Marketing copy and content creation"},
                    {"name": "creative_writing", "description": "Creative and narrative writing"},
                    {"name": "social_media", "description": "Social media content and strategy"}
                ]
            }
        })
    
    async def initialize(self):
        """Initialize the agent manager"""
        try:
            self.logger.info("Initializing agent manager")
            # Load agents from database
            await self._load_agents()
            self.logger.info("Agent manager initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize agent manager: {str(e)}")
            raise
    
    async def start(self):
        """Start the agent manager"""
        self.running = True
        # Start all active agents
        for agent in self.agents.values():
            if agent.status != AgentStatus.INACTIVE:
                await agent.start()
        self.logger.info("Agent manager started")
    
    async def stop(self):
        """Stop the agent manager"""
        self.running = False
        # Stop all agents
        for agent in self.agents.values():
            await agent.stop()
        self.logger.info("Agent manager stopped")
    
    async def _load_agents(self):
        """Load agents from database"""
        # TODO: Implement database loading
        pass
    
    def create_agent(self, agent_data: Dict[str, Any]) -> AIAgent:
        """Create a new agent"""
        agent_id = agent_data.get("id", str(uuid.uuid4()))
        name = agent_data["name"]
        agent_type = AgentType(agent_data.get("type", AgentType.GENERAL.value))
        system_prompt = agent_data["system_prompt"]
        
        # Create configuration
        config_data = agent_data.get("config", {})
        config = AgentConfiguration(
            model_provider=ModelProvider(config_data.get("model_provider", ModelProvider.OPENAI.value)),
            model_name=config_data.get("model_name", "gpt-4-turbo-preview"),
            temperature=config_data.get("temperature", 0.7),
            max_tokens=config_data.get("max_tokens", 2048),
            top_p=config_data.get("top_p", 1.0),
            frequency_penalty=config_data.get("frequency_penalty", 0.0),
            presence_penalty=config_data.get("presence_penalty", 0.0),
            timeout=config_data.get("timeout", 30),
            max_retries=config_data.get("max_retries", 3),
            context_window=config_data.get("context_window", 4096),
            memory_enabled=config_data.get("memory_enabled", True),
            streaming=config_data.get("streaming", False)
        )
        
        # Create capabilities
        capabilities = []
        for cap_data in agent_data.get("capabilities", []):
            capability = AgentCapability(
                name=cap_data["name"],
                description=cap_data["description"],
                parameters=cap_data.get("parameters", {}),
                enabled=cap_data.get("enabled", True)
            )
            capabilities.append(capability)
        
        # Create agent
        agent = AIAgent(
            agent_id=agent_id,
            name=name,
            agent_type=agent_type,
            system_prompt=system_prompt,
            config=config,
            capabilities=capabilities
        )
        
        self.agents[agent_id] = agent
        self.logger.info(f"Created agent: {name} ({agent_id})")
        return agent
    
    def create_agent_from_template(self, template_name: str, custom_config: Optional[Dict[str, Any]] = None) -> AIAgent:
        """Create agent from template"""
        template = self.agent_templates.get(template_name)
        if not template:
            raise ValueError(f"Template not found: {template_name}")
        
        agent_data = template.copy()
        agent_data["id"] = str(uuid.uuid4())
        
        # Apply custom configuration
        if custom_config:
            agent_data.update(custom_config)
        
        return self.create_agent(agent_data)
    
    def get_agent(self, agent_id: str) -> Optional[AIAgent]:
        """Get agent by ID"""
        return self.agents.get(agent_id)
    
    def list_agents(self) -> List[AIAgent]:
        """List all agents"""
        return list(self.agents.values())
    
    def update_agent(self, agent_id: str, updates: Dict[str, Any]) -> Optional[AIAgent]:
        """Update an agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return None
        
        # Update agent properties
        if "name" in updates:
            agent.name = updates["name"]
        if "system_prompt" in updates:
            agent.system_prompt = updates["system_prompt"]
        
        agent.updated_at = datetime.utcnow()
        self.logger.info(f"Updated agent: {agent.name} ({agent_id})")
        return agent
    
    async def delete_agent(self, agent_id: str) -> bool:
        """Delete an agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return False
        
        # Stop agent if running
        if agent.status != AgentStatus.INACTIVE:
            await agent.stop()
        
        del self.agents[agent_id]
        self.logger.info(f"Deleted agent: {agent_id}")
        return True
    
    async def start_agent(self, agent_id: str) -> bool:
        """Start an agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return False
        
        await agent.start()
        return True
    
    async def stop_agent(self, agent_id: str) -> bool:
        """Stop an agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return False
        
        await agent.stop()
        return True
    
    async def chat_with_agent(self, agent_id: str, message: str, 
                             conversation_id: Optional[str] = None,
                             context: Optional[Dict[str, Any]] = None) -> str:
        """Chat with an agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            raise ValueError(f"Agent not found: {agent_id}")
        
        if agent.status != AgentStatus.ACTIVE:
            raise ValueError(f"Agent is not active: {agent.status.value}")
        
        return await agent.process_message(message, conversation_id, context)
    
    def get_agent_templates(self) -> Dict[str, Dict[str, Any]]:
        """Get all agent templates"""
        return self.agent_templates.copy()
    
    def add_agent_template(self, name: str, template: Dict[str, Any]):
        """Add a new agent template"""
        self.agent_templates[name] = template
        self.logger.info(f"Added agent template: {name}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get agent manager health status"""
        agent_statuses = {}
        for agent_id, agent in self.agents.items():
            agent_statuses[agent_id] = {
                "name": agent.name,
                "status": agent.status.value,
                "last_activity": agent.metrics.last_activity.isoformat() if agent.metrics.last_activity else None
            }
        
        return {
            "status": "healthy" if self.running else "stopped",
            "total_agents": len(self.agents),
            "active_agents": len([a for a in self.agents.values() if a.status == AgentStatus.ACTIVE]),
            "agents": agent_statuses
        }