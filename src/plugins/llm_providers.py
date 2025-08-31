"""LLM Provider Plugin System

Supports multiple LLM providers including:
- OpenAI (GPT-3.5, GPT-4, GPT-4 Turbo)
- Anthropic (Claude)
- Google (Gemini, PaLM)
- Local models (Ollama, LM Studio)
- Azure OpenAI
- AWS Bedrock
"""

import asyncio
import json
import logging
from abc import abstractmethod
from typing import Any, Dict, List, Optional, AsyncGenerator, Union
from dataclasses import dataclass
from enum import Enum

from .base import BasePlugin, PluginMetadata

logger = logging.getLogger(__name__)


class ModelType(Enum):
    """Supported model types"""
    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    IMAGE = "image"
    AUDIO = "audio"


@dataclass
class ModelInfo:
    """Information about an available model"""
    id: str
    name: str
    provider: str
    model_type: ModelType
    context_length: int
    max_tokens: Optional[int] = None
    supports_streaming: bool = True
    supports_functions: bool = False
    cost_per_1k_tokens: Optional[float] = None
    description: Optional[str] = None


@dataclass
class ChatMessage:
    """Standardized chat message format"""
    role: str  # system, user, assistant, function
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict[str, Any]] = None


@dataclass
class ChatResponse:
    """Standardized chat response format"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    function_call: Optional[Dict[str, Any]] = None


class LLMProviderPlugin(BasePlugin):
    """Base class for LLM provider plugins"""
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="base_llm_provider",
            version="1.0.0",
            description="Base LLM provider plugin",
            author="Connect by Snash",
            plugin_type="llm_provider"
        )
    
    @abstractmethod
    async def get_available_models(self) -> List[ModelInfo]:
        """Get list of available models from this provider"""
        pass
    
    @abstractmethod
    async def chat_completion(
        self,
        messages: List[ChatMessage],
        model: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[ChatResponse, AsyncGenerator[str, None]]:
        """Generate chat completion"""
        pass
    
    @abstractmethod
    async def generate_embedding(
        self,
        text: str,
        model: str = "default"
    ) -> List[float]:
        """Generate text embedding"""
        pass
    
    async def validate_api_key(self) -> bool:
        """Validate API key/credentials"""
        try:
            models = await self.get_available_models()
            return len(models) > 0
        except Exception as e:
            self.logger.error(f"API key validation failed: {e}")
            return False


class OpenAIProvider(LLMProviderPlugin):
    """OpenAI provider plugin"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.api_key = self.config.get('api_key')
        self.base_url = self.config.get('base_url', 'https://api.openai.com/v1')
        self.organization = self.config.get('organization')
        self._client = None
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="openai_provider",
            version="1.0.0",
            description="OpenAI LLM provider (GPT-3.5, GPT-4)",
            author="Connect by Snash",
            plugin_type="llm_provider",
            dependencies=["openai>=1.0.0"],
            config_schema={
                "required": ["api_key"],
                "properties": {
                    "api_key": {"type": "string"},
                    "base_url": {"type": "string"},
                    "organization": {"type": "string"}
                }
            }
        )
    
    async def initialize(self) -> bool:
        """Initialize OpenAI client"""
        try:
            import openai
            self._client = openai.AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                organization=self.organization
            )
            self._initialized = True
            return True
        except ImportError:
            self.logger.error("OpenAI library not installed. Run: pip install openai")
            return False
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        if self._client:
            await self._client.close()
    
    async def get_available_models(self) -> List[ModelInfo]:
        """Get available OpenAI models"""
        models = [
            ModelInfo(
                id="gpt-4-turbo-preview",
                name="GPT-4 Turbo",
                provider="openai",
                model_type=ModelType.CHAT,
                context_length=128000,
                max_tokens=4096,
                supports_functions=True,
                cost_per_1k_tokens=0.01
            ),
            ModelInfo(
                id="gpt-4",
                name="GPT-4",
                provider="openai",
                model_type=ModelType.CHAT,
                context_length=8192,
                max_tokens=4096,
                supports_functions=True,
                cost_per_1k_tokens=0.03
            ),
            ModelInfo(
                id="gpt-3.5-turbo",
                name="GPT-3.5 Turbo",
                provider="openai",
                model_type=ModelType.CHAT,
                context_length=16385,
                max_tokens=4096,
                supports_functions=True,
                cost_per_1k_tokens=0.001
            ),
            ModelInfo(
                id="text-embedding-3-large",
                name="Text Embedding 3 Large",
                provider="openai",
                model_type=ModelType.EMBEDDING,
                context_length=8191,
                cost_per_1k_tokens=0.00013
            )
        ]
        return models
    
    async def chat_completion(
        self,
        messages: List[ChatMessage],
        model: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[ChatResponse, AsyncGenerator[str, None]]:
        """Generate chat completion using OpenAI"""
        if not self._client:
            raise RuntimeError("OpenAI client not initialized")
        
        # Convert messages to OpenAI format
        openai_messages = [
            {
                "role": msg.role,
                "content": msg.content,
                **({"name": msg.name} if msg.name else {}),
                **(msg.function_call if msg.function_call else {})
            }
            for msg in messages
        ]
        
        try:
            if stream:
                return self._stream_completion(
                    openai_messages, model, temperature, max_tokens, **kwargs
                )
            else:
                response = await self._client.chat.completions.create(
                    model=model,
                    messages=openai_messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )
                
                return ChatResponse(
                    content=response.choices[0].message.content,
                    model=response.model,
                    usage={
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens
                    },
                    finish_reason=response.choices[0].finish_reason,
                    function_call=getattr(response.choices[0].message, 'function_call', None)
                )
        
        except Exception as e:
            self.logger.error(f"OpenAI chat completion failed: {e}")
            raise
    
    async def _stream_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        temperature: float,
        max_tokens: Optional[int],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion"""
        try:
            stream = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        
        except Exception as e:
            self.logger.error(f"OpenAI streaming failed: {e}")
            raise
    
    async def generate_embedding(
        self,
        text: str,
        model: str = "text-embedding-3-large"
    ) -> List[float]:
        """Generate text embedding using OpenAI"""
        if not self._client:
            raise RuntimeError("OpenAI client not initialized")
        
        try:
            response = await self._client.embeddings.create(
                model=model,
                input=text
            )
            return response.data[0].embedding
        
        except Exception as e:
            self.logger.error(f"OpenAI embedding generation failed: {e}")
            raise


class AnthropicProvider(LLMProviderPlugin):
    """Anthropic Claude provider plugin"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.api_key = self.config.get('api_key')
        self._client = None
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="anthropic_provider",
            version="1.0.0",
            description="Anthropic Claude LLM provider",
            author="Connect by Snash",
            plugin_type="llm_provider",
            dependencies=["anthropic>=0.7.0"],
            config_schema={
                "required": ["api_key"],
                "properties": {
                    "api_key": {"type": "string"}
                }
            }
        )
    
    async def initialize(self) -> bool:
        """Initialize Anthropic client"""
        try:
            import anthropic
            self._client = anthropic.AsyncAnthropic(api_key=self.api_key)
            self._initialized = True
            return True
        except ImportError:
            self.logger.error("Anthropic library not installed. Run: pip install anthropic")
            return False
        except Exception as e:
            self.logger.error(f"Failed to initialize Anthropic client: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        if self._client:
            await self._client.close()
    
    async def get_available_models(self) -> List[ModelInfo]:
        """Get available Anthropic models"""
        return [
            ModelInfo(
                id="claude-3-opus-20240229",
                name="Claude 3 Opus",
                provider="anthropic",
                model_type=ModelType.CHAT,
                context_length=200000,
                max_tokens=4096,
                cost_per_1k_tokens=0.015
            ),
            ModelInfo(
                id="claude-3-sonnet-20240229",
                name="Claude 3 Sonnet",
                provider="anthropic",
                model_type=ModelType.CHAT,
                context_length=200000,
                max_tokens=4096,
                cost_per_1k_tokens=0.003
            ),
            ModelInfo(
                id="claude-3-haiku-20240307",
                name="Claude 3 Haiku",
                provider="anthropic",
                model_type=ModelType.CHAT,
                context_length=200000,
                max_tokens=4096,
                cost_per_1k_tokens=0.00025
            )
        ]
    
    async def chat_completion(
        self,
        messages: List[ChatMessage],
        model: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[ChatResponse, AsyncGenerator[str, None]]:
        """Generate chat completion using Anthropic Claude"""
        if not self._client:
            raise RuntimeError("Anthropic client not initialized")
        
        # Convert messages to Anthropic format
        system_message = None
        anthropic_messages = []
        
        for msg in messages:
            if msg.role == "system":
                system_message = msg.content
            else:
                anthropic_messages.append({
                    "role": msg.role,
                    "content": msg.content
                })
        
        try:
            if stream:
                return self._stream_completion(
                    anthropic_messages, model, system_message, temperature, max_tokens, **kwargs
                )
            else:
                response = await self._client.messages.create(
                    model=model,
                    messages=anthropic_messages,
                    system=system_message,
                    temperature=temperature,
                    max_tokens=max_tokens or 4096,
                    **kwargs
                )
                
                return ChatResponse(
                    content=response.content[0].text,
                    model=response.model,
                    usage={
                        "prompt_tokens": response.usage.input_tokens,
                        "completion_tokens": response.usage.output_tokens,
                        "total_tokens": response.usage.input_tokens + response.usage.output_tokens
                    },
                    finish_reason=response.stop_reason
                )
        
        except Exception as e:
            self.logger.error(f"Anthropic chat completion failed: {e}")
            raise
    
    async def _stream_completion(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        system: Optional[str],
        temperature: float,
        max_tokens: Optional[int],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion"""
        try:
            async with self._client.messages.stream(
                model=model,
                messages=messages,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens or 4096,
                **kwargs
            ) as stream:
                async for text in stream.text_stream:
                    yield text
        
        except Exception as e:
            self.logger.error(f"Anthropic streaming failed: {e}")
            raise
    
    async def generate_embedding(
        self,
        text: str,
        model: str = "default"
    ) -> List[float]:
        """Anthropic doesn't provide embedding models"""
        raise NotImplementedError("Anthropic doesn't provide embedding models")


class OllamaProvider(LLMProviderPlugin):
    """Ollama local model provider plugin"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = self.config.get('base_url', 'http://localhost:11434')
        self._session = None
    
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="ollama_provider",
            version="1.0.0",
            description="Ollama local model provider",
            author="Connect by Snash",
            plugin_type="llm_provider",
            dependencies=["aiohttp>=3.8.0"],
            config_schema={
                "properties": {
                    "base_url": {"type": "string"}
                }
            }
        )
    
    async def initialize(self) -> bool:
        """Initialize Ollama client"""
        try:
            import aiohttp
            self._session = aiohttp.ClientSession()
            self._initialized = True
            return True
        except ImportError:
            self.logger.error("aiohttp library not installed. Run: pip install aiohttp")
            return False
        except Exception as e:
            self.logger.error(f"Failed to initialize Ollama client: {e}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        if self._session:
            await self._session.close()
    
    async def get_available_models(self) -> List[ModelInfo]:
        """Get available Ollama models"""
        if not self._session:
            raise RuntimeError("Ollama client not initialized")
        
        try:
            async with self._session.get(f"{self.base_url}/api/tags") as response:
                data = await response.json()
                models = []
                
                for model in data.get('models', []):
                    models.append(ModelInfo(
                        id=model['name'],
                        name=model['name'],
                        provider="ollama",
                        model_type=ModelType.CHAT,
                        context_length=4096,  # Default, varies by model
                        supports_streaming=True
                    ))
                
                return models
        
        except Exception as e:
            self.logger.error(f"Failed to get Ollama models: {e}")
            return []
    
    async def chat_completion(
        self,
        messages: List[ChatMessage],
        model: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[ChatResponse, AsyncGenerator[str, None]]:
        """Generate chat completion using Ollama"""
        if not self._session:
            raise RuntimeError("Ollama client not initialized")
        
        # Convert messages to Ollama format
        ollama_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        payload = {
            "model": model,
            "messages": ollama_messages,
            "stream": stream,
            "options": {
                "temperature": temperature,
                **({"num_predict": max_tokens} if max_tokens else {})
            }
        }
        
        try:
            if stream:
                return self._stream_completion(payload)
            else:
                async with self._session.post(
                    f"{self.base_url}/api/chat",
                    json=payload
                ) as response:
                    data = await response.json()
                    
                    return ChatResponse(
                        content=data['message']['content'],
                        model=data['model'],
                        usage={
                            "prompt_tokens": data.get('prompt_eval_count', 0),
                            "completion_tokens": data.get('eval_count', 0),
                            "total_tokens": data.get('prompt_eval_count', 0) + data.get('eval_count', 0)
                        },
                        finish_reason=data.get('done_reason', 'stop')
                    )
        
        except Exception as e:
            self.logger.error(f"Ollama chat completion failed: {e}")
            raise
    
    async def _stream_completion(self, payload: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """Stream chat completion"""
        try:
            async with self._session.post(
                f"{self.base_url}/api/chat",
                json=payload
            ) as response:
                async for line in response.content:
                    if line:
                        data = json.loads(line.decode('utf-8'))
                        if 'message' in data and 'content' in data['message']:
                            yield data['message']['content']
        
        except Exception as e:
            self.logger.error(f"Ollama streaming failed: {e}")
            raise
    
    async def generate_embedding(
        self,
        text: str,
        model: str = "nomic-embed-text"
    ) -> List[float]:
        """Generate text embedding using Ollama"""
        if not self._session:
            raise RuntimeError("Ollama client not initialized")
        
        try:
            payload = {
                "model": model,
                "prompt": text
            }
            
            async with self._session.post(
                f"{self.base_url}/api/embeddings",
                json=payload
            ) as response:
                data = await response.json()
                return data['embedding']
        
        except Exception as e:
            self.logger.error(f"Ollama embedding generation failed: {e}")
            raise