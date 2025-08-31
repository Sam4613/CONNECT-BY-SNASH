# -*- coding: utf-8 -*-
"""
Connect by Snash - Embedding Manager

Advanced embedding management system providing:
- Multiple embedding model support (OpenAI, HuggingFace, Sentence Transformers)
- Embedding caching and optimization
- Batch processing and async operations
- Model switching and comparison
- Embedding quality metrics
- Custom embedding models integration
- Embedding dimension management
- Performance monitoring

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import json
import hashlib
import pickle
import os
from typing import Dict, List, Optional, Any, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict
import threading
from abc import ABC, abstractmethod
import time

# ML/AI imports
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

logger = logging.getLogger(__name__)

class EmbeddingModelType(Enum):
    """Supported embedding model types"""
    SENTENCE_TRANSFORMER = "sentence_transformer"
    OPENAI = "openai"
    HUGGINGFACE = "huggingface"
    CUSTOM = "custom"
    COHERE = "cohere"
    AZURE_OPENAI = "azure_openai"

class EmbeddingQuality(Enum):
    """Embedding quality levels"""
    FAST = "fast"  # Lower quality, faster processing
    BALANCED = "balanced"  # Good balance of quality and speed
    HIGH = "high"  # High quality, slower processing
    CUSTOM = "custom"  # Custom quality settings

@dataclass
class EmbeddingConfig:
    """Embedding model configuration"""
    model_type: EmbeddingModelType
    model_name: str
    dimensions: int
    max_tokens: int = 512
    batch_size: int = 32
    quality: EmbeddingQuality = EmbeddingQuality.BALANCED
    api_key: Optional[str] = None
    api_base: Optional[str] = None
    device: str = "cpu"
    normalize: bool = True
    cache_embeddings: bool = True
    custom_params: Dict[str, Any] = field(default_factory=dict)

@dataclass
class EmbeddingResult:
    """Embedding generation result"""
    text: str
    embedding: List[float]
    model_name: str
    dimensions: int
    processing_time: float
    tokens_used: int
    quality_score: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class EmbeddingMetrics:
    """Embedding performance metrics"""
    total_embeddings: int = 0
    total_processing_time: float = 0.0
    avg_processing_time: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0
    cache_hit_rate: float = 0.0
    tokens_processed: int = 0
    model_usage: Dict[str, int] = field(default_factory=dict)
    error_count: int = 0
    batch_count: int = 0
    avg_batch_size: float = 0.0

class EmbeddingGenerator(ABC):
    """Abstract base class for embedding generators"""
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        self.model = None
        self.tokenizer = None
        self._initialized = False
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the embedding model"""
        pass
    
    @abstractmethod
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        pass
    
    @abstractmethod
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        pass
    
    @abstractmethod
    def get_dimensions(self) -> int:
        """Get embedding dimensions"""
        pass
    
    @abstractmethod
    def get_max_tokens(self) -> int:
        """Get maximum token limit"""
        pass
    
    def is_initialized(self) -> bool:
        """Check if model is initialized"""
        return self._initialized
    
    def truncate_text(self, text: str, max_tokens: Optional[int] = None) -> str:
        """Truncate text to fit token limit"""
        if max_tokens is None:
            max_tokens = self.get_max_tokens()
        
        # Simple word-based truncation (can be improved with proper tokenization)
        words = text.split()
        if len(words) <= max_tokens:
            return text
        
        return ' '.join(words[:max_tokens])
    
    def normalize_embedding(self, embedding: List[float]) -> List[float]:
        """Normalize embedding vector"""
        if not self.config.normalize:
            return embedding
        
        if NUMPY_AVAILABLE:
            embedding_array = np.array(embedding)
            norm = np.linalg.norm(embedding_array)
            if norm > 0:
                return (embedding_array / norm).tolist()
        else:
            # Manual normalization
            norm = sum(x * x for x in embedding) ** 0.5
            if norm > 0:
                return [x / norm for x in embedding]
        
        return embedding

class SentenceTransformerEmbedding(EmbeddingGenerator):
    """Sentence Transformer embedding generator"""
    
    def __init__(self, config: EmbeddingConfig):
        super().__init__(config)
        self.model_name = config.model_name or 'all-MiniLM-L6-v2'
    
    async def initialize(self) -> None:
        """Initialize Sentence Transformer model"""
        try:
            if not SENTENCE_TRANSFORMERS_AVAILABLE:
                raise ImportError("sentence-transformers not available")
            
            self.logger.info(f"Loading Sentence Transformer model: {self.model_name}")
            
            # Load model
            self.model = SentenceTransformer(
                self.model_name,
                device=self.config.device
            )
            
            # Set model to evaluation mode
            self.model.eval()
            
            self._initialized = True
            self.logger.info(f"Sentence Transformer model loaded: {self.model_name}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Sentence Transformer: {e}")
            raise
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for single text"""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Truncate text if needed
            truncated_text = self.truncate_text(text)
            
            # Generate embedding
            embedding = self.model.encode(
                truncated_text,
                convert_to_tensor=False,
                normalize_embeddings=self.config.normalize
            )
            
            return embedding.tolist() if hasattr(embedding, 'tolist') else list(embedding)
            
        except Exception as e:
            self.logger.error(f"Failed to generate embedding: {e}")
            raise
    
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Truncate texts if needed
            truncated_texts = [self.truncate_text(text) for text in texts]
            
            # Generate embeddings in batches
            all_embeddings = []
            
            for i in range(0, len(truncated_texts), self.config.batch_size):
                batch = truncated_texts[i:i + self.config.batch_size]
                
                batch_embeddings = self.model.encode(
                    batch,
                    convert_to_tensor=False,
                    normalize_embeddings=self.config.normalize,
                    batch_size=len(batch)
                )
                
                if hasattr(batch_embeddings, 'tolist'):
                    all_embeddings.extend(batch_embeddings.tolist())
                else:
                    all_embeddings.extend([list(emb) for emb in batch_embeddings])
            
            return all_embeddings
            
        except Exception as e:
            self.logger.error(f"Failed to generate batch embeddings: {e}")
            raise
    
    def get_dimensions(self) -> int:
        """Get embedding dimensions"""
        if self.model:
            return self.model.get_sentence_embedding_dimension()
        return self.config.dimensions
    
    def get_max_tokens(self) -> int:
        """Get maximum token limit"""
        if self.model and hasattr(self.model, 'max_seq_length'):
            return self.model.max_seq_length
        return self.config.max_tokens

class OpenAIEmbedding(EmbeddingGenerator):
    """OpenAI embedding generator"""
    
    def __init__(self, config: EmbeddingConfig):
        super().__init__(config)
        self.model_name = config.model_name or 'text-embedding-ada-002'
        self.client = None
    
    async def initialize(self) -> None:
        """Initialize OpenAI client"""
        try:
            if not OPENAI_AVAILABLE:
                raise ImportError("openai not available")
            
            if not self.config.api_key:
                raise ValueError("OpenAI API key required")
            
            # Initialize OpenAI client
            openai.api_key = self.config.api_key
            
            if self.config.api_base:
                openai.api_base = self.config.api_base
            
            self._initialized = True
            self.logger.info(f"OpenAI embedding client initialized: {self.model_name}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for single text"""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Truncate text if needed
            truncated_text = self.truncate_text(text)
            
            # Generate embedding
            response = await asyncio.to_thread(
                openai.Embedding.create,
                input=truncated_text,
                model=self.model_name
            )
            
            embedding = response['data'][0]['embedding']
            
            return self.normalize_embedding(embedding)
            
        except Exception as e:
            self.logger.error(f"Failed to generate OpenAI embedding: {e}")
            raise
    
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Truncate texts if needed
            truncated_texts = [self.truncate_text(text) for text in texts]
            
            # Generate embeddings in batches
            all_embeddings = []
            
            for i in range(0, len(truncated_texts), self.config.batch_size):
                batch = truncated_texts[i:i + self.config.batch_size]
                
                response = await asyncio.to_thread(
                    openai.Embedding.create,
                    input=batch,
                    model=self.model_name
                )
                
                batch_embeddings = [item['embedding'] for item in response['data']]
                
                # Normalize embeddings
                normalized_embeddings = [
                    self.normalize_embedding(emb) for emb in batch_embeddings
                ]
                
                all_embeddings.extend(normalized_embeddings)
            
            return all_embeddings
            
        except Exception as e:
            self.logger.error(f"Failed to generate OpenAI batch embeddings: {e}")
            raise
    
    def get_dimensions(self) -> int:
        """Get embedding dimensions"""
        # OpenAI text-embedding-ada-002 has 1536 dimensions
        if 'ada-002' in self.model_name:
            return 1536
        elif 'ada-001' in self.model_name:
            return 1024
        return self.config.dimensions
    
    def get_max_tokens(self) -> int:
        """Get maximum token limit"""
        # OpenAI embedding models typically support 8192 tokens
        return 8192

class HuggingFaceEmbedding(EmbeddingGenerator):
    """HuggingFace transformer embedding generator"""
    
    def __init__(self, config: EmbeddingConfig):
        super().__init__(config)
        self.model_name = config.model_name or 'sentence-transformers/all-MiniLM-L6-v2'
    
    async def initialize(self) -> None:
        """Initialize HuggingFace model"""
        try:
            if not TRANSFORMERS_AVAILABLE:
                raise ImportError("transformers not available")
            
            self.logger.info(f"Loading HuggingFace model: {self.model_name}")
            
            # Load tokenizer and model
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModel.from_pretrained(self.model_name)
            
            # Move to device
            if torch.cuda.is_available() and self.config.device == 'cuda':
                self.model = self.model.cuda()
            
            # Set to evaluation mode
            self.model.eval()
            
            self._initialized = True
            self.logger.info(f"HuggingFace model loaded: {self.model_name}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize HuggingFace model: {e}")
            raise
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for single text"""
        if not self._initialized:
            await self.initialize()
        
        try:
            # Tokenize text
            inputs = self.tokenizer(
                text,
                return_tensors='pt',
                truncation=True,
                padding=True,
                max_length=self.get_max_tokens()
            )
            
            # Move to device
            if torch.cuda.is_available() and self.config.device == 'cuda':
                inputs = {k: v.cuda() for k, v in inputs.items()}
            
            # Generate embedding
            with torch.no_grad():
                outputs = self.model(**inputs)
                
                # Use mean pooling of last hidden states
                embeddings = outputs.last_hidden_state
                attention_mask = inputs['attention_mask']
                
                # Mean pooling
                input_mask_expanded = attention_mask.unsqueeze(-1).expand(embeddings.size()).float()
                sum_embeddings = torch.sum(embeddings * input_mask_expanded, 1)
                sum_mask = torch.clamp(input_mask_expanded.sum(1), min=1e-9)
                embedding = sum_embeddings / sum_mask
                
                # Convert to list
                embedding = embedding.cpu().numpy().flatten().tolist()
                
                return self.normalize_embedding(embedding)
            
        except Exception as e:
            self.logger.error(f"Failed to generate HuggingFace embedding: {e}")
            raise
    
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not self._initialized:
            await self.initialize()
        
        try:
            all_embeddings = []
            
            for i in range(0, len(texts), self.config.batch_size):
                batch = texts[i:i + self.config.batch_size]
                
                # Tokenize batch
                inputs = self.tokenizer(
                    batch,
                    return_tensors='pt',
                    truncation=True,
                    padding=True,
                    max_length=self.get_max_tokens()
                )
                
                # Move to device
                if torch.cuda.is_available() and self.config.device == 'cuda':
                    inputs = {k: v.cuda() for k, v in inputs.items()}
                
                # Generate embeddings
                with torch.no_grad():
                    outputs = self.model(**inputs)
                    
                    # Use mean pooling
                    embeddings = outputs.last_hidden_state
                    attention_mask = inputs['attention_mask']
                    
                    input_mask_expanded = attention_mask.unsqueeze(-1).expand(embeddings.size()).float()
                    sum_embeddings = torch.sum(embeddings * input_mask_expanded, 1)
                    sum_mask = torch.clamp(input_mask_expanded.sum(1), min=1e-9)
                    batch_embeddings = sum_embeddings / sum_mask
                    
                    # Convert to list
                    batch_embeddings = batch_embeddings.cpu().numpy().tolist()
                    
                    # Normalize embeddings
                    normalized_embeddings = [
                        self.normalize_embedding(emb) for emb in batch_embeddings
                    ]
                    
                    all_embeddings.extend(normalized_embeddings)
            
            return all_embeddings
            
        except Exception as e:
            self.logger.error(f"Failed to generate HuggingFace batch embeddings: {e}")
            raise
    
    def get_dimensions(self) -> int:
        """Get embedding dimensions"""
        if self.model and hasattr(self.model.config, 'hidden_size'):
            return self.model.config.hidden_size
        return self.config.dimensions
    
    def get_max_tokens(self) -> int:
        """Get maximum token limit"""
        if self.tokenizer and hasattr(self.tokenizer, 'model_max_length'):
            return min(self.tokenizer.model_max_length, self.config.max_tokens)
        return self.config.max_tokens

class CustomEmbedding(EmbeddingGenerator):
    """Custom embedding generator for user-defined models"""
    
    def __init__(self, config: EmbeddingConfig, custom_function: Callable[[str], List[float]]):
        super().__init__(config)
        self.custom_function = custom_function
    
    async def initialize(self) -> None:
        """Initialize custom embedding"""
        self._initialized = True
        self.logger.info("Custom embedding generator initialized")
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using custom function"""
        try:
            embedding = await asyncio.to_thread(self.custom_function, text)
            return self.normalize_embedding(embedding)
        except Exception as e:
            self.logger.error(f"Failed to generate custom embedding: {e}")
            raise
    
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        embeddings = []
        for text in texts:
            embedding = await self.generate_embedding(text)
            embeddings.append(embedding)
        return embeddings
    
    def get_dimensions(self) -> int:
        """Get embedding dimensions"""
        return self.config.dimensions
    
    def get_max_tokens(self) -> int:
        """Get maximum token limit"""
        return self.config.max_tokens

class EmbeddingCache:
    """Embedding cache for performance optimization"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Cache settings
        self.max_size = config.get('max_size', 10000)
        self.ttl = config.get('ttl', 3600)  # 1 hour
        self.persist_to_disk = config.get('persist_to_disk', True)
        self.cache_dir = config.get('cache_dir', 'cache/embeddings')
        
        # In-memory cache
        self.memory_cache = {}
        self.cache_timestamps = {}
        self.cache_lock = threading.RLock()
        
        # Disk cache
        if self.persist_to_disk:
            os.makedirs(self.cache_dir, exist_ok=True)
    
    def _generate_cache_key(self, text: str, model_name: str) -> str:
        """Generate cache key for text and model"""
        key_data = f"{text}:{model_name}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, text: str, model_name: str) -> Optional[List[float]]:
        """Get embedding from cache"""
        try:
            cache_key = self._generate_cache_key(text, model_name)
            
            with self.cache_lock:
                # Check memory cache first
                if cache_key in self.memory_cache:
                    # Check if not expired
                    if cache_key in self.cache_timestamps:
                        age = time.time() - self.cache_timestamps[cache_key]
                        if age < self.ttl:
                            return self.memory_cache[cache_key]
                        else:
                            # Remove expired entry
                            del self.memory_cache[cache_key]
                            del self.cache_timestamps[cache_key]
                
                # Check disk cache
                if self.persist_to_disk:
                    cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")
                    if os.path.exists(cache_file):
                        # Check file age
                        file_age = time.time() - os.path.getmtime(cache_file)
                        if file_age < self.ttl:
                            with open(cache_file, 'rb') as f:
                                embedding = pickle.load(f)
                                
                                # Add to memory cache
                                self.memory_cache[cache_key] = embedding
                                self.cache_timestamps[cache_key] = time.time()
                                
                                return embedding
                        else:
                            # Remove expired file
                            os.remove(cache_file)
                
                return None
                
        except Exception as e:
            self.logger.error(f"Cache retrieval error: {e}")
            return None
    
    def put(self, text: str, model_name: str, embedding: List[float]) -> None:
        """Store embedding in cache"""
        try:
            cache_key = self._generate_cache_key(text, model_name)
            
            with self.cache_lock:
                # Store in memory cache
                self.memory_cache[cache_key] = embedding
                self.cache_timestamps[cache_key] = time.time()
                
                # Limit memory cache size
                if len(self.memory_cache) > self.max_size:
                    # Remove oldest entries
                    oldest_keys = sorted(
                        self.cache_timestamps.keys(),
                        key=lambda k: self.cache_timestamps[k]
                    )[:100]
                    
                    for key in oldest_keys:
                        del self.memory_cache[key]
                        del self.cache_timestamps[key]
                
                # Store in disk cache
                if self.persist_to_disk:
                    cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")
                    with open(cache_file, 'wb') as f:
                        pickle.dump(embedding, f)
                        
        except Exception as e:
            self.logger.error(f"Cache storage error: {e}")
    
    def clear(self) -> None:
        """Clear all cache"""
        try:
            with self.cache_lock:
                self.memory_cache.clear()
                self.cache_timestamps.clear()
                
                # Clear disk cache
                if self.persist_to_disk and os.path.exists(self.cache_dir):
                    for filename in os.listdir(self.cache_dir):
                        if filename.endswith('.pkl'):
                            os.remove(os.path.join(self.cache_dir, filename))
                            
        except Exception as e:
            self.logger.error(f"Cache clearing error: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.cache_lock:
            return {
                'memory_cache_size': len(self.memory_cache),
                'max_size': self.max_size,
                'ttl': self.ttl,
                'persist_to_disk': self.persist_to_disk
            }

class EmbeddingManager:
    """Main embedding manager orchestrating all embedding operations"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Embedding generators
        self.generators: Dict[str, EmbeddingGenerator] = {}
        self.default_generator = None
        
        # Cache
        self.cache = None
        if config.get('enable_cache', True):
            self.cache = EmbeddingCache(config.get('cache', {}))
        
        # Metrics
        self.metrics = EmbeddingMetrics()
        self.metrics_lock = threading.RLock()
        
        # Quality assessment
        self.quality_assessor = None
        
        self.logger.info("Embedding Manager initialized")
    
    async def initialize(self) -> None:
        """Initialize embedding manager"""
        try:
            # Initialize default generators based on config
            await self._initialize_generators()
            
            # Initialize quality assessor
            if self.config.get('enable_quality_assessment', False):
                await self._initialize_quality_assessor()
            
            self.logger.info("Embedding Manager initialization completed")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Embedding Manager: {e}")
            raise
    
    async def _initialize_generators(self) -> None:
        """Initialize embedding generators"""
        generators_config = self.config.get('generators', {})
        
        for name, gen_config in generators_config.items():
            try:
                # Create embedding config
                embedding_config = EmbeddingConfig(
                    model_type=EmbeddingModelType(gen_config['model_type']),
                    model_name=gen_config['model_name'],
                    dimensions=gen_config['dimensions'],
                    max_tokens=gen_config.get('max_tokens', 512),
                    batch_size=gen_config.get('batch_size', 32),
                    quality=EmbeddingQuality(gen_config.get('quality', 'balanced')),
                    api_key=gen_config.get('api_key'),
                    api_base=gen_config.get('api_base'),
                    device=gen_config.get('device', 'cpu'),
                    normalize=gen_config.get('normalize', True),
                    cache_embeddings=gen_config.get('cache_embeddings', True),
                    custom_params=gen_config.get('custom_params', {})
                )
                
                # Create generator
                generator = await self._create_generator(embedding_config)
                
                # Initialize generator
                await generator.initialize()
                
                # Store generator
                self.generators[name] = generator
                
                # Set as default if specified
                if gen_config.get('default', False) or not self.default_generator:
                    self.default_generator = generator
                
                self.logger.info(f"Initialized embedding generator: {name}")
                
            except Exception as e:
                self.logger.error(f"Failed to initialize generator {name}: {e}")
    
    async def _create_generator(self, config: EmbeddingConfig) -> EmbeddingGenerator:
        """Create embedding generator based on config"""
        if config.model_type == EmbeddingModelType.SENTENCE_TRANSFORMER:
            return SentenceTransformerEmbedding(config)
        elif config.model_type == EmbeddingModelType.OPENAI:
            return OpenAIEmbedding(config)
        elif config.model_type == EmbeddingModelType.HUGGINGFACE:
            return HuggingFaceEmbedding(config)
        elif config.model_type == EmbeddingModelType.CUSTOM:
            # Custom generator requires custom function
            raise ValueError("Custom generator requires custom function")
        else:
            raise ValueError(f"Unsupported model type: {config.model_type}")
    
    async def _initialize_quality_assessor(self) -> None:
        """Initialize embedding quality assessor"""
        # Placeholder for quality assessment implementation
        self.logger.info("Quality assessor initialized")
    
    async def generate_embedding(self, text: str, 
                               model_name: Optional[str] = None,
                               use_cache: bool = True) -> EmbeddingResult:
        """Generate embedding for single text"""
        start_time = time.time()
        
        try:
            # Select generator
            generator = self._get_generator(model_name)
            if not generator:
                raise ValueError(f"No generator available for model: {model_name}")
            
            # Check cache first
            if use_cache and self.cache and generator.config.cache_embeddings:
                cached_embedding = self.cache.get(text, generator.config.model_name)
                if cached_embedding:
                    self._update_metrics_cache_hit()
                    
                    return EmbeddingResult(
                        text=text,
                        embedding=cached_embedding,
                        model_name=generator.config.model_name,
                        dimensions=len(cached_embedding),
                        processing_time=time.time() - start_time,
                        tokens_used=len(text.split()),  # Approximate
                        metadata={'cached': True}
                    )
            
            # Generate embedding
            embedding = await generator.generate_embedding(text)
            processing_time = time.time() - start_time
            
            # Cache embedding
            if use_cache and self.cache and generator.config.cache_embeddings:
                self.cache.put(text, generator.config.model_name, embedding)
            
            # Create result
            result = EmbeddingResult(
                text=text,
                embedding=embedding,
                model_name=generator.config.model_name,
                dimensions=len(embedding),
                processing_time=processing_time,
                tokens_used=len(text.split()),  # Approximate
                metadata={'cached': False}
            )
            
            # Assess quality if enabled
            if self.quality_assessor:
                result.quality_score = await self._assess_quality(result)
            
            # Update metrics
            self._update_metrics(result, cache_hit=False)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to generate embedding: {e}")
            self._update_metrics_error()
            raise
    
    async def generate_embeddings_batch(self, texts: List[str], 
                                      model_name: Optional[str] = None,
                                      use_cache: bool = True) -> List[EmbeddingResult]:
        """Generate embeddings for multiple texts"""
        start_time = time.time()
        
        try:
            # Select generator
            generator = self._get_generator(model_name)
            if not generator:
                raise ValueError(f"No generator available for model: {model_name}")
            
            results = []
            texts_to_process = []
            cached_results = {}
            
            # Check cache for each text
            if use_cache and self.cache and generator.config.cache_embeddings:
                for i, text in enumerate(texts):
                    cached_embedding = self.cache.get(text, generator.config.model_name)
                    if cached_embedding:
                        cached_results[i] = EmbeddingResult(
                            text=text,
                            embedding=cached_embedding,
                            model_name=generator.config.model_name,
                            dimensions=len(cached_embedding),
                            processing_time=0.0,
                            tokens_used=len(text.split()),
                            metadata={'cached': True}
                        )
                    else:
                        texts_to_process.append((i, text))
            else:
                texts_to_process = list(enumerate(texts))
            
            # Generate embeddings for non-cached texts
            if texts_to_process:
                indices, texts_only = zip(*texts_to_process)
                embeddings = await generator.generate_embeddings_batch(list(texts_only))
                
                # Cache and create results
                for idx, (original_idx, text) in enumerate(texts_to_process):
                    embedding = embeddings[idx]
                    
                    # Cache embedding
                    if use_cache and self.cache and generator.config.cache_embeddings:
                        self.cache.put(text, generator.config.model_name, embedding)
                    
                    # Create result
                    result = EmbeddingResult(
                        text=text,
                        embedding=embedding,
                        model_name=generator.config.model_name,
                        dimensions=len(embedding),
                        processing_time=(time.time() - start_time) / len(texts_to_process),
                        tokens_used=len(text.split()),
                        metadata={'cached': False}
                    )
                    
                    cached_results[original_idx] = result
            
            # Combine results in original order
            results = [cached_results[i] for i in range(len(texts))]
            
            # Assess quality if enabled
            if self.quality_assessor:
                for result in results:
                    if not result.metadata.get('cached', False):
                        result.quality_score = await self._assess_quality(result)
            
            # Update metrics
            self._update_metrics_batch(results, len(texts_to_process))
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to generate batch embeddings: {e}")
            self._update_metrics_error()
            raise
    
    def _get_generator(self, model_name: Optional[str]) -> Optional[EmbeddingGenerator]:
        """Get embedding generator by name"""
        if model_name and model_name in self.generators:
            return self.generators[model_name]
        return self.default_generator
    
    async def _assess_quality(self, result: EmbeddingResult) -> float:
        """Assess embedding quality"""
        # Placeholder for quality assessment
        # Could include metrics like:
        # - Embedding norm
        # - Dimension utilization
        # - Consistency with similar texts
        return 1.0
    
    def _update_metrics(self, result: EmbeddingResult, cache_hit: bool) -> None:
        """Update embedding metrics"""
        try:
            with self.metrics_lock:
                self.metrics.total_embeddings += 1
                self.metrics.total_processing_time += result.processing_time
                self.metrics.avg_processing_time = (
                    self.metrics.total_processing_time / self.metrics.total_embeddings
                )
                self.metrics.tokens_processed += result.tokens_used
                
                if cache_hit:
                    self.metrics.cache_hits += 1
                else:
                    self.metrics.cache_misses += 1
                
                total_requests = self.metrics.cache_hits + self.metrics.cache_misses
                if total_requests > 0:
                    self.metrics.cache_hit_rate = self.metrics.cache_hits / total_requests
                
                # Update model usage
                if result.model_name in self.metrics.model_usage:
                    self.metrics.model_usage[result.model_name] += 1
                else:
                    self.metrics.model_usage[result.model_name] = 1
                    
        except Exception as e:
            self.logger.error(f"Metrics update error: {e}")
    
    def _update_metrics_batch(self, results: List[EmbeddingResult], 
                            non_cached_count: int) -> None:
        """Update metrics for batch processing"""
        try:
            with self.metrics_lock:
                self.metrics.batch_count += 1
                
                batch_size = len(results)
                self.metrics.avg_batch_size = (
                    (self.metrics.avg_batch_size * (self.metrics.batch_count - 1) + batch_size) /
                    self.metrics.batch_count
                )
                
                # Update individual metrics
                for result in results:
                    cache_hit = result.metadata.get('cached', False)
                    self._update_metrics(result, cache_hit)
                    
        except Exception as e:
            self.logger.error(f"Batch metrics update error: {e}")
    
    def _update_metrics_cache_hit(self) -> None:
        """Update metrics for cache hit"""
        try:
            with self.metrics_lock:
                self.metrics.cache_hits += 1
                total_requests = self.metrics.cache_hits + self.metrics.cache_misses
                if total_requests > 0:
                    self.metrics.cache_hit_rate = self.metrics.cache_hits / total_requests
                    
        except Exception as e:
            self.logger.error(f"Cache hit metrics update error: {e}")
    
    def _update_metrics_error(self) -> None:
        """Update metrics for error"""
        try:
            with self.metrics_lock:
                self.metrics.error_count += 1
        except Exception as e:
            self.logger.error(f"Error metrics update error: {e}")
    
    async def add_custom_generator(self, name: str, config: EmbeddingConfig, 
                                 custom_function: Callable[[str], List[float]]) -> None:
        """Add custom embedding generator"""
        try:
            generator = CustomEmbedding(config, custom_function)
            await generator.initialize()
            
            self.generators[name] = generator
            
            if not self.default_generator:
                self.default_generator = generator
            
            self.logger.info(f"Added custom embedding generator: {name}")
            
        except Exception as e:
            self.logger.error(f"Failed to add custom generator: {e}")
            raise
    
    def get_available_models(self) -> List[str]:
        """Get list of available embedding models"""
        return list(self.generators.keys())
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific model"""
        generator = self.generators.get(model_name)
        if not generator:
            return None
        
        return {
            'model_name': generator.config.model_name,
            'model_type': generator.config.model_type.value,
            'dimensions': generator.get_dimensions(),
            'max_tokens': generator.get_max_tokens(),
            'batch_size': generator.config.batch_size,
            'quality': generator.config.quality.value,
            'device': generator.config.device,
            'normalize': generator.config.normalize,
            'cache_embeddings': generator.config.cache_embeddings,
            'initialized': generator.is_initialized()
        }
    
    def get_metrics(self) -> EmbeddingMetrics:
        """Get embedding metrics"""
        return self.metrics
    
    def clear_cache(self) -> None:
        """Clear embedding cache"""
        if self.cache:
            self.cache.clear()
    
    def get_cache_stats(self) -> Optional[Dict[str, Any]]:
        """Get cache statistics"""
        if self.cache:
            return self.cache.get_stats()
        return None
    
    async def compare_embeddings(self, text1: str, text2: str, 
                               model_name: Optional[str] = None) -> float:
        """Compare similarity between two texts"""
        try:
            # Generate embeddings
            result1 = await self.generate_embedding(text1, model_name)
            result2 = await self.generate_embedding(text2, model_name)
            
            # Calculate cosine similarity
            if NUMPY_AVAILABLE:
                emb1 = np.array(result1.embedding)
                emb2 = np.array(result2.embedding)
                
                dot_product = np.dot(emb1, emb2)
                norm1 = np.linalg.norm(emb1)
                norm2 = np.linalg.norm(emb2)
                
                if norm1 > 0 and norm2 > 0:
                    return float(dot_product / (norm1 * norm2))
            else:
                # Manual cosine similarity calculation
                dot_product = sum(a * b for a, b in zip(result1.embedding, result2.embedding))
                norm1 = sum(a * a for a in result1.embedding) ** 0.5
                norm2 = sum(b * b for b in result2.embedding) ** 0.5
                
                if norm1 > 0 and norm2 > 0:
                    return dot_product / (norm1 * norm2)
            
            return 0.0
            
        except Exception as e:
            self.logger.error(f"Failed to compare embeddings: {e}")
            return 0.0
    
    async def shutdown(self) -> None:
        """Shutdown embedding manager"""
        try:
            # Clear cache
            if self.cache:
                self.cache.clear()
            
            # Clear generators
            self.generators.clear()
            self.default_generator = None
            
            self.logger.info("Embedding Manager shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during Embedding Manager shutdown: {e}")