# -*- coding: utf-8 -*-
"""
Connect by Snash - RAG System Configuration

Comprehensive configuration management for the RAG system including:
- Vector database settings
- Embedding model configurations
- Retrieval and ranking parameters
- Context memory settings
- State management configuration
- Performance optimization settings
- Security and privacy controls
- Multi-backend support

Author: Snash World Team
Version: 1.0.0
"""

import os
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)

class VectorDBType(Enum):
    """Supported vector database types"""
    CHROMADB = "chromadb"
    FAISS = "faiss"
    PINECONE = "pinecone"
    WEAVIATE = "weaviate"
    MEMORY = "memory"

class EmbeddingModelType(Enum):
    """Supported embedding model types"""
    SENTENCE_TRANSFORMER = "sentence_transformer"
    OPENAI = "openai"
    HUGGINGFACE = "huggingface"
    CUSTOM = "custom"

class ChunkingStrategy(Enum):
    """Document chunking strategies"""
    FIXED_SIZE = "fixed_size"
    SENTENCE_BASED = "sentence_based"
    PARAGRAPH_BASED = "paragraph_based"
    SLIDING_WINDOW = "sliding_window"
    HIERARCHICAL = "hierarchical"
    SEMANTIC = "semantic"

class RetrievalStrategy(Enum):
    """Retrieval strategies"""
    VECTOR_ONLY = "vector_only"
    KEYWORD_ONLY = "keyword_only"
    HYBRID = "hybrid"
    SEMANTIC = "semantic"
    CONTEXTUAL = "contextual"
    ADAPTIVE = "adaptive"

class RankingMethod(Enum):
    """Result ranking methods"""
    SIMILARITY = "similarity"
    BM25 = "bm25"
    HYBRID = "hybrid"
    LEARNING_TO_RANK = "learning_to_rank"
    CUSTOM = "custom"

@dataclass
class VectorDBConfig:
    """Vector database configuration"""
    type: VectorDBType = VectorDBType.CHROMADB
    host: str = "localhost"
    port: int = 8000
    database_name: str = "rag_vectors"
    collection_name: str = "documents"
    
    # ChromaDB specific
    persist_directory: str = "./data/chromadb"
    
    # FAISS specific
    index_type: str = "IVF"
    nlist: int = 100
    nprobe: int = 10
    
    # Pinecone specific
    api_key: Optional[str] = None
    environment: str = "us-west1-gcp"
    index_name: str = "rag-index"
    
    # Weaviate specific
    weaviate_url: str = "http://localhost:8080"
    weaviate_api_key: Optional[str] = None
    
    # General settings
    dimension: int = 384
    metric: str = "cosine"
    max_connections: int = 16
    ef_construction: int = 200
    ef_search: int = 50
    batch_size: int = 100
    timeout: int = 30
    
    # Performance settings
    enable_indexing: bool = True
    enable_compression: bool = True
    enable_quantization: bool = False
    memory_limit_mb: int = 1024
    
    # Backup and recovery
    enable_backup: bool = True
    backup_interval: int = 3600  # seconds
    backup_directory: str = "./backups/vectordb"
    max_backups: int = 10

@dataclass
class EmbeddingConfig:
    """Embedding model configuration"""
    model_type: EmbeddingModelType = EmbeddingModelType.SENTENCE_TRANSFORMER
    model_name: str = "all-MiniLM-L6-v2"
    
    # Sentence Transformer specific
    device: str = "auto"  # auto, cpu, cuda
    normalize_embeddings: bool = True
    
    # OpenAI specific
    openai_api_key: Optional[str] = None
    openai_model: str = "text-embedding-ada-002"
    openai_organization: Optional[str] = None
    
    # HuggingFace specific
    hf_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    hf_api_key: Optional[str] = None
    use_auth_token: bool = False
    
    # Custom model specific
    custom_model_path: Optional[str] = None
    custom_tokenizer_path: Optional[str] = None
    
    # Performance settings
    batch_size: int = 32
    max_length: int = 512
    truncation: bool = True
    padding: bool = True
    
    # Caching
    enable_cache: bool = True
    cache_size: int = 10000
    cache_ttl: int = 3600  # seconds
    cache_directory: str = "./cache/embeddings"
    
    # Quality settings
    enable_quality_check: bool = True
    min_similarity_threshold: float = 0.1
    max_similarity_threshold: float = 0.99

@dataclass
class ChunkingConfig:
    """Document chunking configuration"""
    strategy: ChunkingStrategy = ChunkingStrategy.SENTENCE_BASED
    
    # Fixed size chunking
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    # Sentence-based chunking
    max_sentences_per_chunk: int = 10
    min_sentences_per_chunk: int = 2
    
    # Paragraph-based chunking
    max_paragraphs_per_chunk: int = 3
    min_paragraph_length: int = 100
    
    # Sliding window chunking
    window_size: int = 500
    step_size: int = 250
    
    # Hierarchical chunking
    levels: List[int] = field(default_factory=lambda: [100, 500, 2000])
    
    # Semantic chunking
    semantic_threshold: float = 0.7
    min_chunk_size: int = 50
    max_chunk_size: int = 2000
    
    # General settings
    preserve_formatting: bool = True
    remove_empty_chunks: bool = True
    add_chunk_metadata: bool = True
    
    # Language processing
    language: str = "en"
    enable_sentence_splitting: bool = True
    enable_paragraph_detection: bool = True
    
    # Content filtering
    min_content_length: int = 10
    max_content_length: int = 10000
    filter_patterns: List[str] = field(default_factory=list)
    exclude_patterns: List[str] = field(default_factory=list)

@dataclass
class RetrievalConfig:
    """Retrieval system configuration"""
    strategy: RetrievalStrategy = RetrievalStrategy.HYBRID
    
    # Vector search settings
    vector_top_k: int = 20
    vector_similarity_threshold: float = 0.7
    vector_search_params: Dict[str, Any] = field(default_factory=dict)
    
    # Keyword search settings
    keyword_top_k: int = 20
    keyword_min_score: float = 0.1
    enable_stemming: bool = True
    enable_lemmatization: bool = True
    enable_stopword_removal: bool = True
    
    # BM25 parameters
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    bm25_epsilon: float = 0.25
    
    # Hybrid search settings
    vector_weight: float = 0.7
    keyword_weight: float = 0.3
    fusion_method: str = "rrf"  # rrf, weighted_sum, rank_fusion
    
    # Query processing
    enable_query_expansion: bool = True
    expansion_terms: int = 5
    enable_spell_correction: bool = True
    enable_synonym_expansion: bool = True
    
    # Filtering and boosting
    enable_date_boosting: bool = True
    date_boost_factor: float = 1.2
    enable_authority_boosting: bool = True
    authority_boost_factor: float = 1.5
    
    # Performance settings
    enable_caching: bool = True
    cache_size: int = 1000
    cache_ttl: int = 300  # seconds
    timeout: int = 30
    
    # Result processing
    max_results: int = 100
    enable_deduplication: bool = True
    dedup_threshold: float = 0.95
    enable_result_clustering: bool = False
    cluster_threshold: float = 0.8

@dataclass
class RankingConfig:
    """Result ranking configuration"""
    method: RankingMethod = RankingMethod.HYBRID
    
    # Similarity ranking
    similarity_weight: float = 0.4
    
    # BM25 ranking
    bm25_weight: float = 0.3
    
    # Freshness ranking
    freshness_weight: float = 0.1
    freshness_decay_days: int = 30
    
    # Authority ranking
    authority_weight: float = 0.1
    
    # Custom ranking
    custom_weight: float = 0.1
    custom_features: List[str] = field(default_factory=list)
    
    # Learning to rank
    ltr_model_path: Optional[str] = None
    ltr_features: List[str] = field(default_factory=list)
    
    # Ranking parameters
    enable_score_normalization: bool = True
    min_score_threshold: float = 0.0
    max_results_to_rank: int = 1000
    
    # Diversity settings
    enable_diversity: bool = True
    diversity_threshold: float = 0.7
    max_similar_results: int = 3

@dataclass
class ContextMemoryConfig:
    """Context memory configuration"""
    # Memory types
    enable_short_term: bool = True
    enable_long_term: bool = True
    enable_episodic: bool = True
    enable_semantic: bool = True
    enable_working: bool = True
    
    # Memory limits
    short_term_capacity: int = 100
    long_term_capacity: int = 10000
    episodic_capacity: int = 1000
    semantic_capacity: int = 5000
    working_capacity: int = 50
    
    # Memory decay
    enable_memory_decay: bool = True
    short_term_decay_rate: float = 0.1
    long_term_decay_rate: float = 0.01
    episodic_decay_rate: float = 0.05
    
    # Session management
    session_timeout: int = 3600  # seconds
    max_sessions: int = 1000
    session_cleanup_interval: int = 300  # seconds
    
    # Context window
    max_context_length: int = 4000
    context_overlap: int = 200
    enable_context_compression: bool = True
    
    # Relevance filtering
    relevance_threshold: float = 0.5
    max_context_age: int = 86400  # seconds (24 hours)
    
    # Persistence
    enable_persistence: bool = True
    persistence_interval: int = 60  # seconds
    backup_interval: int = 3600  # seconds
    
    # Memory consolidation
    enable_consolidation: bool = True
    consolidation_interval: int = 3600  # seconds
    consolidation_threshold: int = 100
    
    # Privacy settings
    enable_anonymization: bool = True
    retention_period: int = 2592000  # seconds (30 days)
    enable_encryption: bool = True

@dataclass
class StateManagerConfig:
    """State manager configuration"""
    # Backend configuration
    backends: Dict[str, Dict[str, Any]] = field(default_factory=lambda: {
        "memory": {
            "type": "memory",
            "primary": False,
            "cache": True,
            "max_entries": 10000,
            "enable_compression": True
        },
        "sqlite": {
            "type": "sqlite",
            "primary": True,
            "cache": False,
            "db_path": "./data/state.db",
            "enable_wal": True,
            "cache_size": 10000
        }
    })
    
    # Cleanup settings
    cleanup_interval: int = 300  # seconds
    sync_interval: int = 60  # seconds
    
    # Compression settings
    default_compression: str = "gzip"
    compression_threshold: int = 1024  # bytes
    
    # Performance settings
    enable_async: bool = True
    max_concurrent_operations: int = 100
    operation_timeout: int = 30  # seconds
    
    # Security settings
    enable_encryption: bool = True
    encryption_key: Optional[str] = None
    enable_access_control: bool = True
    
    # Monitoring
    enable_metrics: bool = True
    metrics_interval: int = 60  # seconds
    enable_logging: bool = True
    log_level: str = "INFO"

@dataclass
class SecurityConfig:
    """Security configuration"""
    # Authentication
    enable_authentication: bool = True
    auth_method: str = "jwt"  # jwt, oauth, api_key
    jwt_secret: Optional[str] = None
    jwt_expiry: int = 3600  # seconds
    
    # Authorization
    enable_authorization: bool = True
    default_permissions: List[str] = field(default_factory=lambda: ["read"])
    admin_permissions: List[str] = field(default_factory=lambda: ["read", "write", "delete", "admin"])
    
    # Data protection
    enable_encryption: bool = True
    encryption_algorithm: str = "AES-256-GCM"
    enable_data_masking: bool = True
    
    # Privacy
    enable_pii_detection: bool = True
    pii_patterns: List[str] = field(default_factory=list)
    enable_anonymization: bool = True
    
    # Rate limiting
    enable_rate_limiting: bool = True
    requests_per_minute: int = 100
    requests_per_hour: int = 1000
    
    # Input validation
    enable_input_validation: bool = True
    max_query_length: int = 10000
    allowed_file_types: List[str] = field(default_factory=lambda: [".txt", ".pdf", ".docx", ".md"])
    max_file_size_mb: int = 100
    
    # Audit logging
    enable_audit_logging: bool = True
    audit_log_path: str = "./logs/audit.log"
    log_retention_days: int = 90

@dataclass
class PerformanceConfig:
    """Performance optimization configuration"""
    # Threading and concurrency
    max_workers: int = 4
    enable_async: bool = True
    async_batch_size: int = 10
    
    # Caching
    enable_global_cache: bool = True
    cache_size_mb: int = 512
    cache_ttl: int = 3600  # seconds
    
    # Memory management
    max_memory_usage_mb: int = 2048
    enable_memory_monitoring: bool = True
    memory_cleanup_threshold: float = 0.8
    
    # I/O optimization
    enable_async_io: bool = True
    io_buffer_size: int = 8192
    max_concurrent_io: int = 10
    
    # Database optimization
    connection_pool_size: int = 10
    connection_timeout: int = 30
    query_timeout: int = 60
    
    # Indexing optimization
    enable_parallel_indexing: bool = True
    indexing_batch_size: int = 1000
    max_indexing_workers: int = 2
    
    # Monitoring
    enable_performance_monitoring: bool = True
    monitoring_interval: int = 60  # seconds
    enable_profiling: bool = False
    profiling_output_dir: str = "./profiling"

@dataclass
class RAGConfig:
    """Main RAG system configuration"""
    # Component configurations
    vector_db: VectorDBConfig = field(default_factory=VectorDBConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    ranking: RankingConfig = field(default_factory=RankingConfig)
    context_memory: ContextMemoryConfig = field(default_factory=ContextMemoryConfig)
    state_manager: StateManagerConfig = field(default_factory=StateManagerConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    performance: PerformanceConfig = field(default_factory=PerformanceConfig)
    
    # General settings
    system_name: str = "Connect by Snash RAG"
    version: str = "1.0.0"
    environment: str = "development"  # development, staging, production
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    log_file: str = "./logs/rag.log"
    enable_console_logging: bool = True
    enable_file_logging: bool = True
    max_log_size_mb: int = 100
    log_backup_count: int = 5
    
    # Data directories
    data_directory: str = "./data"
    cache_directory: str = "./cache"
    backup_directory: str = "./backups"
    temp_directory: str = "./temp"
    
    # Feature flags
    enable_experimental_features: bool = False
    enable_debug_mode: bool = False
    enable_metrics_collection: bool = True
    enable_health_checks: bool = True
    
    # Integration settings
    enable_api_server: bool = True
    api_host: str = "localhost"
    api_port: int = 8080
    enable_websocket: bool = True
    websocket_port: int = 8081
    
    # Backup and recovery
    enable_auto_backup: bool = True
    backup_interval: int = 86400  # seconds (daily)
    max_backups: int = 7
    enable_disaster_recovery: bool = True
    
    def __post_init__(self):
        """Post-initialization setup"""
        # Create directories
        self._create_directories()
        
        # Validate configuration
        self._validate_config()
        
        # Setup logging
        self._setup_logging()
    
    def _create_directories(self) -> None:
        """Create necessary directories"""
        directories = [
            self.data_directory,
            self.cache_directory,
            self.backup_directory,
            self.temp_directory,
            os.path.dirname(self.log_file) or "./logs",
            self.vector_db.persist_directory,
            self.vector_db.backup_directory,
            self.embedding.cache_directory,
            os.path.dirname(self.state_manager.backends["sqlite"]["db_path"]) or "./data"
        ]
        
        for directory in directories:
            try:
                Path(directory).mkdir(parents=True, exist_ok=True)
            except Exception as e:
                logger.warning(f"Failed to create directory {directory}: {e}")
    
    def _validate_config(self) -> None:
        """Validate configuration parameters"""
        # Validate vector database configuration
        if self.vector_db.dimension <= 0:
            raise ValueError("Vector dimension must be positive")
        
        if self.vector_db.batch_size <= 0:
            raise ValueError("Batch size must be positive")
        
        # Validate embedding configuration
        if self.embedding.batch_size <= 0:
            raise ValueError("Embedding batch size must be positive")
        
        if self.embedding.max_length <= 0:
            raise ValueError("Max length must be positive")
        
        # Validate chunking configuration
        if self.chunking.chunk_size <= 0:
            raise ValueError("Chunk size must be positive")
        
        if self.chunking.chunk_overlap < 0:
            raise ValueError("Chunk overlap cannot be negative")
        
        if self.chunking.chunk_overlap >= self.chunking.chunk_size:
            raise ValueError("Chunk overlap must be less than chunk size")
        
        # Validate retrieval configuration
        if self.retrieval.vector_top_k <= 0:
            raise ValueError("Vector top-k must be positive")
        
        if self.retrieval.keyword_top_k <= 0:
            raise ValueError("Keyword top-k must be positive")
        
        if not (0 <= self.retrieval.vector_weight <= 1):
            raise ValueError("Vector weight must be between 0 and 1")
        
        if not (0 <= self.retrieval.keyword_weight <= 1):
            raise ValueError("Keyword weight must be between 0 and 1")
        
        # Validate memory configuration
        if self.context_memory.short_term_capacity <= 0:
            raise ValueError("Short-term memory capacity must be positive")
        
        if self.context_memory.max_context_length <= 0:
            raise ValueError("Max context length must be positive")
        
        logger.info("Configuration validation completed successfully")
    
    def _setup_logging(self) -> None:
        """Setup logging configuration"""
        try:
            # Create logs directory
            log_dir = os.path.dirname(self.log_file)
            if log_dir:
                Path(log_dir).mkdir(parents=True, exist_ok=True)
            
            # Configure root logger
            root_logger = logging.getLogger()
            root_logger.setLevel(getattr(logging, self.log_level.upper()))
            
            # Clear existing handlers
            root_logger.handlers.clear()
            
            # Create formatter
            formatter = logging.Formatter(self.log_format)
            
            # Console handler
            if self.enable_console_logging:
                console_handler = logging.StreamHandler()
                console_handler.setFormatter(formatter)
                root_logger.addHandler(console_handler)
            
            # File handler
            if self.enable_file_logging:
                from logging.handlers import RotatingFileHandler
                file_handler = RotatingFileHandler(
                    self.log_file,
                    maxBytes=self.max_log_size_mb * 1024 * 1024,
                    backupCount=self.log_backup_count
                )
                file_handler.setFormatter(formatter)
                root_logger.addHandler(file_handler)
            
            logger.info(f"Logging configured: level={self.log_level}, file={self.log_file}")
            
        except Exception as e:
            print(f"Failed to setup logging: {e}")
    
    @classmethod
    def from_file(cls, config_path: str) -> 'RAGConfig':
        """Load configuration from file"""
        try:
            import yaml
            
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            return cls(**config_data)
            
        except Exception as e:
            logger.error(f"Failed to load configuration from {config_path}: {e}")
            return cls()
    
    def to_file(self, config_path: str) -> None:
        """Save configuration to file"""
        try:
            import yaml
            from dataclasses import asdict
            
            # Convert to dictionary
            config_dict = asdict(self)
            
            # Convert enums to strings
            def convert_enums(obj):
                if isinstance(obj, dict):
                    return {k: convert_enums(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_enums(item) for item in obj]
                elif isinstance(obj, Enum):
                    return obj.value
                else:
                    return obj
            
            config_dict = convert_enums(config_dict)
            
            # Create directory
            Path(config_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Save to file
            with open(config_path, 'w', encoding='utf-8') as f:
                yaml.dump(config_dict, f, default_flow_style=False, indent=2)
            
            logger.info(f"Configuration saved to {config_path}")
            
        except Exception as e:
            logger.error(f"Failed to save configuration to {config_path}: {e}")
    
    def get_environment_config(self) -> Dict[str, Any]:
        """Get environment-specific configuration overrides"""
        env_overrides = {}
        
        # Environment-specific settings
        if self.environment == "production":
            env_overrides.update({
                "log_level": "WARNING",
                "enable_debug_mode": False,
                "enable_experimental_features": False,
                "security.enable_authentication": True,
                "security.enable_authorization": True,
                "performance.enable_performance_monitoring": True
            })
        elif self.environment == "development":
            env_overrides.update({
                "log_level": "DEBUG",
                "enable_debug_mode": True,
                "enable_experimental_features": True,
                "security.enable_authentication": False,
                "security.enable_authorization": False
            })
        elif self.environment == "testing":
            env_overrides.update({
                "log_level": "INFO",
                "enable_debug_mode": True,
                "vector_db.type": "memory",
                "state_manager.backends": {
                    "memory": {
                        "type": "memory",
                        "primary": True,
                        "cache": True
                    }
                }
            })
        
        return env_overrides
    
    def apply_environment_overrides(self) -> None:
        """Apply environment-specific configuration overrides"""
        overrides = self.get_environment_config()
        
        for key, value in overrides.items():
            try:
                # Handle nested keys
                if '.' in key:
                    parts = key.split('.')
                    obj = self
                    for part in parts[:-1]:
                        obj = getattr(obj, part)
                    setattr(obj, parts[-1], value)
                else:
                    setattr(self, key, value)
                    
            except Exception as e:
                logger.warning(f"Failed to apply override {key}={value}: {e}")
        
        logger.info(f"Applied environment overrides for {self.environment}")

# Default configuration instance
default_config = RAGConfig()

# Environment-specific configurations
def get_config(environment: str = "development") -> RAGConfig:
    """Get configuration for specific environment"""
    config = RAGConfig(environment=environment)
    config.apply_environment_overrides()
    return config

# Configuration validation
def validate_config(config: RAGConfig) -> List[str]:
    """Validate configuration and return list of issues"""
    issues = []
    
    try:
        config._validate_config()
    except ValueError as e:
        issues.append(str(e))
    
    # Additional validation checks
    if config.vector_db.type == VectorDBType.PINECONE and not config.vector_db.api_key:
        issues.append("Pinecone API key is required when using Pinecone")
    
    if config.embedding.model_type == EmbeddingModelType.OPENAI and not config.embedding.openai_api_key:
        issues.append("OpenAI API key is required when using OpenAI embeddings")
    
    if config.retrieval.vector_weight + config.retrieval.keyword_weight != 1.0:
        issues.append("Vector weight and keyword weight should sum to 1.0")
    
    return issues

# Configuration helpers
def load_config_from_env() -> RAGConfig:
    """Load configuration from environment variables"""
    config = RAGConfig()
    
    # Override with environment variables
    env_mappings = {
        'RAG_ENVIRONMENT': 'environment',
        'RAG_LOG_LEVEL': 'log_level',
        'RAG_DATA_DIR': 'data_directory',
        'RAG_VECTOR_DB_TYPE': 'vector_db.type',
        'RAG_EMBEDDING_MODEL': 'embedding.model_name',
        'OPENAI_API_KEY': 'embedding.openai_api_key',
        'PINECONE_API_KEY': 'vector_db.api_key',
    }
    
    for env_var, config_path in env_mappings.items():
        value = os.getenv(env_var)
        if value:
            try:
                # Handle nested paths
                if '.' in config_path:
                    parts = config_path.split('.')
                    obj = config
                    for part in parts[:-1]:
                        obj = getattr(obj, part)
                    
                    # Convert value to appropriate type
                    current_value = getattr(obj, parts[-1])
                    if isinstance(current_value, bool):
                        value = value.lower() in ('true', '1', 'yes', 'on')
                    elif isinstance(current_value, int):
                        value = int(value)
                    elif isinstance(current_value, float):
                        value = float(value)
                    elif isinstance(current_value, Enum):
                        # Find enum by value
                        enum_class = type(current_value)
                        value = enum_class(value)
                    
                    setattr(obj, parts[-1], value)
                else:
                    setattr(config, config_path, value)
                    
            except Exception as e:
                logger.warning(f"Failed to set {config_path} from {env_var}: {e}")
    
    # Apply environment-specific overrides
    config.apply_environment_overrides()
    
    return config