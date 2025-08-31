# -*- coding: utf-8 -*-
"""
Connect by Snash - Vector Store

Advanced vector storage and retrieval system providing:
- Multi-backend vector database support (ChromaDB, Pinecone, Weaviate, FAISS)
- Embedding generation and management
- Similarity search with multiple algorithms
- Vector indexing and optimization
- Batch operations and streaming
- Metadata filtering and hybrid search
- Vector clustering and dimensionality reduction

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import uuid
import json
import numpy as np
from typing import Dict, List, Optional, Any, Tuple, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import threading
from pathlib import Path
from abc import ABC, abstractmethod

# Vector database imports
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

try:
    import pinecone
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False

# Embedding model imports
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

logger = logging.getLogger(__name__)

class VectorBackend(Enum):
    """Supported vector database backends"""
    CHROMADB = "chromadb"
    FAISS = "faiss"
    PINECONE = "pinecone"
    WEAVIATE = "weaviate"
    MEMORY = "memory"

class EmbeddingModel(Enum):
    """Supported embedding models"""
    SENTENCE_TRANSFORMER = "sentence_transformer"
    OPENAI = "openai"
    HUGGINGFACE = "huggingface"
    CUSTOM = "custom"

class SimilarityMetric(Enum):
    """Similarity metrics"""
    COSINE = "cosine"
    EUCLIDEAN = "euclidean"
    DOT_PRODUCT = "dot_product"
    MANHATTAN = "manhattan"

@dataclass
class VectorDocument:
    """Vector document structure"""
    id: str
    content: str
    embedding: List[float]
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

@dataclass
class SearchResult:
    """Vector search result"""
    document: VectorDocument
    score: float
    distance: float
    rank: int

@dataclass
class BatchOperation:
    """Batch operation structure"""
    operation: str  # 'insert', 'update', 'delete'
    documents: List[VectorDocument]
    metadata: Dict[str, Any] = field(default_factory=dict)

class EmbeddingGenerator(ABC):
    """Abstract base class for embedding generators"""
    
    @abstractmethod
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text"""
        pass
    
    @abstractmethod
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        pass
    
    @abstractmethod
    def get_dimension(self) -> int:
        """Get embedding dimension"""
        pass

class SentenceTransformerEmbedding(EmbeddingGenerator):
    """Sentence Transformer embedding generator"""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            raise ImportError("sentence-transformers not available")
        
        self.model = SentenceTransformer(model_name)
        self.model_name = model_name
        self.dimension = self.model.get_sentence_embedding_dimension()
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text"""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()
    
    def get_dimension(self) -> int:
        """Get embedding dimension"""
        return self.dimension

class OpenAIEmbedding(EmbeddingGenerator):
    """OpenAI embedding generator"""
    
    def __init__(self, api_key: str, model: str = "text-embedding-ada-002"):
        if not OPENAI_AVAILABLE:
            raise ImportError("openai not available")
        
        openai.api_key = api_key
        self.model = model
        self.dimension = 1536  # ada-002 dimension
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text"""
        response = await openai.Embedding.acreate(
            input=text,
            model=self.model
        )
        return response['data'][0]['embedding']
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        response = await openai.Embedding.acreate(
            input=texts,
            model=self.model
        )
        return [item['embedding'] for item in response['data']]
    
    def get_dimension(self) -> int:
        """Get embedding dimension"""
        return self.dimension

class VectorBackendInterface(ABC):
    """Abstract interface for vector backends"""
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the backend"""
        pass
    
    @abstractmethod
    async def insert(self, documents: List[VectorDocument]) -> bool:
        """Insert documents"""
        pass
    
    @abstractmethod
    async def search(self, query_embedding: List[float], 
                   limit: int = 10, 
                   filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search for similar vectors"""
        pass
    
    @abstractmethod
    async def update(self, document: VectorDocument) -> bool:
        """Update document"""
        pass
    
    @abstractmethod
    async def delete(self, document_ids: List[str]) -> bool:
        """Delete documents"""
        pass
    
    @abstractmethod
    async def get_document(self, document_id: str) -> Optional[VectorDocument]:
        """Get document by ID"""
        pass
    
    @abstractmethod
    async def count(self) -> int:
        """Get total document count"""
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        """Clear all documents"""
        pass

class ChromaDBBackend(VectorBackendInterface):
    """ChromaDB vector backend"""
    
    def __init__(self, config: Dict[str, Any]):
        if not CHROMADB_AVAILABLE:
            raise ImportError("chromadb not available")
        
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # ChromaDB settings
        self.persist_directory = config.get("persist_directory", "./chroma_db")
        self.collection_name = config.get("collection_name", "documents")
        self.distance_metric = config.get("distance_metric", "cosine")
        
        self.client = None
        self.collection = None
    
    async def initialize(self) -> None:
        """Initialize ChromaDB"""
        try:
            # Create ChromaDB client
            settings = Settings(
                persist_directory=self.persist_directory,
                anonymized_telemetry=False
            )
            
            self.client = chromadb.Client(settings)
            
            # Get or create collection
            try:
                self.collection = self.client.get_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": self.distance_metric}
                )
            except:
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": self.distance_metric}
                )
            
            self.logger.info(f"ChromaDB initialized with collection: {self.collection_name}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize ChromaDB: {e}")
            raise
    
    async def insert(self, documents: List[VectorDocument]) -> bool:
        """Insert documents into ChromaDB"""
        try:
            if not documents:
                return True
            
            ids = [doc.id for doc in documents]
            embeddings = [doc.embedding for doc in documents]
            metadatas = [{
                **doc.metadata,
                "content": doc.content,
                "created_at": doc.created_at.isoformat(),
                "updated_at": doc.updated_at.isoformat()
            } for doc in documents]
            documents_content = [doc.content for doc in documents]
            
            self.collection.add(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=documents_content
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to insert documents: {e}")
            return False
    
    async def search(self, query_embedding: List[float], 
                   limit: int = 10, 
                   filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search ChromaDB for similar vectors"""
        try:
            # Build where clause for filtering
            where_clause = None
            if filters:
                where_clause = {}
                for key, value in filters.items():
                    if isinstance(value, list):
                        where_clause[key] = {"$in": value}
                    else:
                        where_clause[key] = value
            
            # Perform search
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=where_clause,
                include=["metadatas", "documents", "distances"]
            )
            
            # Convert to SearchResult objects
            search_results = []
            
            if results['ids'] and results['ids'][0]:
                for i, doc_id in enumerate(results['ids'][0]):
                    metadata = results['metadatas'][0][i]
                    content = results['documents'][0][i]
                    distance = results['distances'][0][i]
                    
                    # Convert distance to similarity score
                    if self.distance_metric == "cosine":
                        score = 1.0 - distance
                    else:
                        score = 1.0 / (1.0 + distance)
                    
                    # Create VectorDocument
                    doc_metadata = {k: v for k, v in metadata.items() 
                                  if k not in ['content', 'created_at', 'updated_at']}
                    
                    vector_doc = VectorDocument(
                        id=doc_id,
                        content=content,
                        embedding=[],  # Not returned by ChromaDB
                        metadata=doc_metadata,
                        created_at=datetime.fromisoformat(metadata.get('created_at', datetime.now().isoformat())),
                        updated_at=datetime.fromisoformat(metadata.get('updated_at', datetime.now().isoformat()))
                    )
                    
                    search_result = SearchResult(
                        document=vector_doc,
                        score=score,
                        distance=distance,
                        rank=i + 1
                    )
                    
                    search_results.append(search_result)
            
            return search_results
            
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            return []
    
    async def update(self, document: VectorDocument) -> bool:
        """Update document in ChromaDB"""
        try:
            metadata = {
                **document.metadata,
                "content": document.content,
                "created_at": document.created_at.isoformat(),
                "updated_at": document.updated_at.isoformat()
            }
            
            self.collection.update(
                ids=[document.id],
                embeddings=[document.embedding],
                metadatas=[metadata],
                documents=[document.content]
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update document {document.id}: {e}")
            return False
    
    async def delete(self, document_ids: List[str]) -> bool:
        """Delete documents from ChromaDB"""
        try:
            self.collection.delete(ids=document_ids)
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to delete documents: {e}")
            return False
    
    async def get_document(self, document_id: str) -> Optional[VectorDocument]:
        """Get document by ID"""
        try:
            results = self.collection.get(
                ids=[document_id],
                include=["metadatas", "documents", "embeddings"]
            )
            
            if results['ids'] and results['ids'][0]:
                metadata = results['metadatas'][0]
                content = results['documents'][0]
                embedding = results['embeddings'][0] if results['embeddings'] else []
                
                doc_metadata = {k: v for k, v in metadata.items() 
                              if k not in ['content', 'created_at', 'updated_at']}
                
                return VectorDocument(
                    id=document_id,
                    content=content,
                    embedding=embedding,
                    metadata=doc_metadata,
                    created_at=datetime.fromisoformat(metadata.get('created_at', datetime.now().isoformat())),
                    updated_at=datetime.fromisoformat(metadata.get('updated_at', datetime.now().isoformat()))
                )
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get document {document_id}: {e}")
            return None
    
    async def count(self) -> int:
        """Get total document count"""
        try:
            return self.collection.count()
        except Exception as e:
            self.logger.error(f"Failed to get count: {e}")
            return 0
    
    async def clear(self) -> bool:
        """Clear all documents"""
        try:
            # Delete the collection and recreate it
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": self.distance_metric}
            )
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to clear collection: {e}")
            return False

class FAISSBackend(VectorBackendInterface):
    """FAISS vector backend"""
    
    def __init__(self, config: Dict[str, Any]):
        if not FAISS_AVAILABLE:
            raise ImportError("faiss not available")
        
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # FAISS settings
        self.dimension = config.get("dimension", 384)
        self.index_type = config.get("index_type", "IVFFlat")
        self.metric = config.get("metric", faiss.METRIC_INNER_PRODUCT)
        self.persist_path = config.get("persist_path", "./faiss_index")
        
        self.index = None
        self.documents: Dict[str, VectorDocument] = {}
        self.id_to_index: Dict[str, int] = {}
        self.index_to_id: Dict[int, str] = {}
        self.next_index = 0
        
        self.lock = threading.RLock()
    
    async def initialize(self) -> None:
        """Initialize FAISS index"""
        try:
            # Create FAISS index
            if self.index_type == "IVFFlat":
                quantizer = faiss.IndexFlatIP(self.dimension)
                self.index = faiss.IndexIVFFlat(quantizer, self.dimension, 100, self.metric)
            elif self.index_type == "HNSW":
                self.index = faiss.IndexHNSWFlat(self.dimension, 32)
            else:
                self.index = faiss.IndexFlatIP(self.dimension)
            
            # Try to load existing index
            index_path = Path(self.persist_path)
            if index_path.exists():
                await self._load_index()
            
            self.logger.info(f"FAISS index initialized: {self.index_type}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize FAISS: {e}")
            raise
    
    async def insert(self, documents: List[VectorDocument]) -> bool:
        """Insert documents into FAISS"""
        try:
            with self.lock:
                embeddings = np.array([doc.embedding for doc in documents], dtype=np.float32)
                
                # Normalize embeddings for cosine similarity
                faiss.normalize_L2(embeddings)
                
                # Add to index
                start_idx = self.next_index
                self.index.add(embeddings)
                
                # Update mappings
                for i, doc in enumerate(documents):
                    idx = start_idx + i
                    self.documents[doc.id] = doc
                    self.id_to_index[doc.id] = idx
                    self.index_to_id[idx] = doc.id
                
                self.next_index += len(documents)
                
                # Train index if needed
                if hasattr(self.index, 'is_trained') and not self.index.is_trained:
                    if self.index.ntotal >= 100:  # Minimum training size
                        self.index.train(embeddings)
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to insert documents: {e}")
            return False
    
    async def search(self, query_embedding: List[float], 
                   limit: int = 10, 
                   filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search FAISS for similar vectors"""
        try:
            with self.lock:
                if self.index.ntotal == 0:
                    return []
                
                # Prepare query
                query_vector = np.array([query_embedding], dtype=np.float32)
                faiss.normalize_L2(query_vector)
                
                # Search
                scores, indices = self.index.search(query_vector, min(limit, self.index.ntotal))
                
                # Convert results
                search_results = []
                for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                    if idx == -1:  # Invalid result
                        continue
                    
                    doc_id = self.index_to_id.get(idx)
                    if not doc_id or doc_id not in self.documents:
                        continue
                    
                    document = self.documents[doc_id]
                    
                    # Apply filters
                    if filters and not self._matches_filters(document, filters):
                        continue
                    
                    # Convert score to distance
                    distance = 1.0 - score if score <= 1.0 else 0.0
                    
                    search_result = SearchResult(
                        document=document,
                        score=float(score),
                        distance=distance,
                        rank=i + 1
                    )
                    
                    search_results.append(search_result)
                
                return search_results[:limit]
                
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            return []
    
    async def update(self, document: VectorDocument) -> bool:
        """Update document in FAISS"""
        try:
            with self.lock:
                if document.id not in self.documents:
                    return False
                
                # Update document in memory
                self.documents[document.id] = document
                
                # Note: FAISS doesn't support in-place updates
                # In production, you might want to rebuild the index periodically
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to update document {document.id}: {e}")
            return False
    
    async def delete(self, document_ids: List[str]) -> bool:
        """Delete documents from FAISS"""
        try:
            with self.lock:
                # Remove from memory
                for doc_id in document_ids:
                    if doc_id in self.documents:
                        del self.documents[doc_id]
                    
                    if doc_id in self.id_to_index:
                        idx = self.id_to_index[doc_id]
                        del self.id_to_index[doc_id]
                        if idx in self.index_to_id:
                            del self.index_to_id[idx]
                
                # Note: FAISS doesn't support deletion
                # In production, you might want to rebuild the index periodically
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to delete documents: {e}")
            return False
    
    async def get_document(self, document_id: str) -> Optional[VectorDocument]:
        """Get document by ID"""
        with self.lock:
            return self.documents.get(document_id)
    
    async def count(self) -> int:
        """Get total document count"""
        with self.lock:
            return len(self.documents)
    
    async def clear(self) -> bool:
        """Clear all documents"""
        try:
            with self.lock:
                self.documents.clear()
                self.id_to_index.clear()
                self.index_to_id.clear()
                self.next_index = 0
                
                # Reset index
                await self.initialize()
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to clear index: {e}")
            return False
    
    def _matches_filters(self, document: VectorDocument, filters: Dict[str, Any]) -> bool:
        """Check if document matches filters"""
        for key, value in filters.items():
            if key not in document.metadata:
                return False
            
            doc_value = document.metadata[key]
            
            if isinstance(value, list):
                if doc_value not in value:
                    return False
            elif doc_value != value:
                return False
        
        return True
    
    async def _load_index(self) -> None:
        """Load FAISS index from disk"""
        try:
            index_file = Path(self.persist_path) / "index.faiss"
            metadata_file = Path(self.persist_path) / "metadata.json"
            
            if index_file.exists() and metadata_file.exists():
                # Load index
                self.index = faiss.read_index(str(index_file))
                
                # Load metadata
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
                
                self.next_index = metadata.get('next_index', 0)
                self.id_to_index = metadata.get('id_to_index', {})
                self.index_to_id = {int(k): v for k, v in metadata.get('index_to_id', {}).items()}
                
                # Load documents
                documents_file = Path(self.persist_path) / "documents.json"
                if documents_file.exists():
                    with open(documents_file, 'r') as f:
                        docs_data = json.load(f)
                    
                    for doc_data in docs_data:
                        doc = VectorDocument(
                            id=doc_data['id'],
                            content=doc_data['content'],
                            embedding=doc_data['embedding'],
                            metadata=doc_data['metadata'],
                            created_at=datetime.fromisoformat(doc_data['created_at']),
                            updated_at=datetime.fromisoformat(doc_data['updated_at'])
                        )
                        self.documents[doc.id] = doc
                
                self.logger.info(f"Loaded FAISS index with {len(self.documents)} documents")
                
        except Exception as e:
            self.logger.error(f"Failed to load FAISS index: {e}")
    
    async def save_index(self) -> None:
        """Save FAISS index to disk"""
        try:
            index_dir = Path(self.persist_path)
            index_dir.mkdir(parents=True, exist_ok=True)
            
            # Save index
            index_file = index_dir / "index.faiss"
            faiss.write_index(self.index, str(index_file))
            
            # Save metadata
            metadata = {
                'next_index': self.next_index,
                'id_to_index': self.id_to_index,
                'index_to_id': {str(k): v for k, v in self.index_to_id.items()}
            }
            
            metadata_file = index_dir / "metadata.json"
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f)
            
            # Save documents
            docs_data = []
            for doc in self.documents.values():
                docs_data.append({
                    'id': doc.id,
                    'content': doc.content,
                    'embedding': doc.embedding,
                    'metadata': doc.metadata,
                    'created_at': doc.created_at.isoformat(),
                    'updated_at': doc.updated_at.isoformat()
                })
            
            documents_file = index_dir / "documents.json"
            with open(documents_file, 'w') as f:
                json.dump(docs_data, f)
            
            self.logger.info(f"Saved FAISS index with {len(self.documents)} documents")
            
        except Exception as e:
            self.logger.error(f"Failed to save FAISS index: {e}")

class MemoryBackend(VectorBackendInterface):
    """In-memory vector backend for testing"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        self.documents: Dict[str, VectorDocument] = {}
        self.lock = threading.RLock()
    
    async def initialize(self) -> None:
        """Initialize memory backend"""
        self.logger.info("Memory backend initialized")
    
    async def insert(self, documents: List[VectorDocument]) -> bool:
        """Insert documents into memory"""
        try:
            with self.lock:
                for doc in documents:
                    self.documents[doc.id] = doc
            return True
        except Exception as e:
            self.logger.error(f"Failed to insert documents: {e}")
            return False
    
    async def search(self, query_embedding: List[float], 
                   limit: int = 10, 
                   filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search memory for similar vectors"""
        try:
            with self.lock:
                results = []
                query_vector = np.array(query_embedding)
                
                for doc in self.documents.values():
                    # Apply filters
                    if filters and not self._matches_filters(doc, filters):
                        continue
                    
                    # Calculate cosine similarity
                    doc_vector = np.array(doc.embedding)
                    similarity = np.dot(query_vector, doc_vector) / (
                        np.linalg.norm(query_vector) * np.linalg.norm(doc_vector)
                    )
                    
                    distance = 1.0 - similarity
                    
                    results.append((doc, float(similarity), distance))
                
                # Sort by similarity
                results.sort(key=lambda x: x[1], reverse=True)
                
                # Convert to SearchResult objects
                search_results = []
                for i, (doc, score, distance) in enumerate(results[:limit]):
                    search_result = SearchResult(
                        document=doc,
                        score=score,
                        distance=distance,
                        rank=i + 1
                    )
                    search_results.append(search_result)
                
                return search_results
                
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            return []
    
    async def update(self, document: VectorDocument) -> bool:
        """Update document in memory"""
        try:
            with self.lock:
                self.documents[document.id] = document
            return True
        except Exception as e:
            self.logger.error(f"Failed to update document: {e}")
            return False
    
    async def delete(self, document_ids: List[str]) -> bool:
        """Delete documents from memory"""
        try:
            with self.lock:
                for doc_id in document_ids:
                    if doc_id in self.documents:
                        del self.documents[doc_id]
            return True
        except Exception as e:
            self.logger.error(f"Failed to delete documents: {e}")
            return False
    
    async def get_document(self, document_id: str) -> Optional[VectorDocument]:
        """Get document by ID"""
        with self.lock:
            return self.documents.get(document_id)
    
    async def count(self) -> int:
        """Get total document count"""
        with self.lock:
            return len(self.documents)
    
    async def clear(self) -> bool:
        """Clear all documents"""
        try:
            with self.lock:
                self.documents.clear()
            return True
        except Exception as e:
            self.logger.error(f"Failed to clear documents: {e}")
            return False
    
    def _matches_filters(self, document: VectorDocument, filters: Dict[str, Any]) -> bool:
        """Check if document matches filters"""
        for key, value in filters.items():
            if key not in document.metadata:
                return False
            
            doc_value = document.metadata[key]
            
            if isinstance(value, list):
                if doc_value not in value:
                    return False
            elif doc_value != value:
                return False
        
        return True

class VectorStore:
    """Main vector store interface"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize embedding generator
        self.embedding_generator = self._create_embedding_generator()
        
        # Initialize vector backend
        self.backend = self._create_backend()
        
        # Configuration
        self.batch_size = config.get("batch_size", 100)
        self.auto_save_interval = config.get("auto_save_interval", 300)
        
        # Metrics
        self.metrics = {
            "documents_indexed": 0,
            "searches_performed": 0,
            "embeddings_generated": 0,
            "batch_operations": 0
        }
        
        # Background tasks
        self.background_tasks = set()
        
        self.logger.info("Vector Store initialized")
    
    async def initialize(self) -> None:
        """Initialize vector store"""
        try:
            await self.backend.initialize()
            
            # Start background tasks
            if hasattr(self.backend, 'save_index'):
                task = asyncio.create_task(self._auto_save_loop())
                self.background_tasks.add(task)
                task.add_done_callback(self.background_tasks.discard)
            
            self.logger.info("Vector Store initialization completed")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Vector Store: {e}")
            raise
    
    async def add_documents(self, texts: List[str], 
                          metadatas: Optional[List[Dict[str, Any]]] = None,
                          ids: Optional[List[str]] = None) -> List[str]:
        """Add documents to vector store"""
        try:
            # Generate IDs if not provided
            if ids is None:
                ids = [str(uuid.uuid4()) for _ in texts]
            
            # Generate embeddings
            embeddings = await self.embedding_generator.generate_embeddings(texts)
            
            # Create VectorDocument objects
            documents = []
            for i, (text, embedding, doc_id) in enumerate(zip(texts, embeddings, ids)):
                metadata = metadatas[i] if metadatas and i < len(metadatas) else {}
                
                doc = VectorDocument(
                    id=doc_id,
                    content=text,
                    embedding=embedding,
                    metadata=metadata
                )
                documents.append(doc)
            
            # Insert documents
            success = await self.backend.insert(documents)
            
            if success:
                self.metrics["documents_indexed"] += len(documents)
                self.metrics["embeddings_generated"] += len(embeddings)
            
            return ids if success else []
            
        except Exception as e:
            self.logger.error(f"Failed to add documents: {e}")
            return []
    
    async def search(self, query: str, 
                   limit: int = 10, 
                   filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search vector store"""
        try:
            # Generate query embedding
            query_embedding = await self.embedding_generator.generate_embedding(query)
            
            # Search backend
            results = await self.backend.search(query_embedding, limit, filters)
            
            # Update metrics
            self.metrics["searches_performed"] += 1
            
            return results
            
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            return []
    
    async def similarity_search_by_vector(self, embedding: List[float], 
                                        limit: int = 10, 
                                        filters: Optional[Dict[str, Any]] = None) -> List[SearchResult]:
        """Search by embedding vector"""
        try:
            results = await self.backend.search(embedding, limit, filters)
            self.metrics["searches_performed"] += 1
            return results
            
        except Exception as e:
            self.logger.error(f"Vector search failed: {e}")
            return []
    
    async def update_document(self, doc_id: str, text: str, 
                            metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Update document in vector store"""
        try:
            # Generate new embedding
            embedding = await self.embedding_generator.generate_embedding(text)
            
            # Create updated document
            doc = VectorDocument(
                id=doc_id,
                content=text,
                embedding=embedding,
                metadata=metadata or {},
                updated_at=datetime.now()
            )
            
            # Update in backend
            return await self.backend.update(doc)
            
        except Exception as e:
            self.logger.error(f"Failed to update document {doc_id}: {e}")
            return False
    
    async def delete_documents(self, doc_ids: List[str]) -> bool:
        """Delete documents from vector store"""
        try:
            return await self.backend.delete(doc_ids)
        except Exception as e:
            self.logger.error(f"Failed to delete documents: {e}")
            return False
    
    async def get_document(self, doc_id: str) -> Optional[VectorDocument]:
        """Get document by ID"""
        try:
            return await self.backend.get_document(doc_id)
        except Exception as e:
            self.logger.error(f"Failed to get document {doc_id}: {e}")
            return None
    
    async def batch_operation(self, operation: BatchOperation) -> bool:
        """Perform batch operation"""
        try:
            if operation.operation == "insert":
                success = await self.backend.insert(operation.documents)
            elif operation.operation == "delete":
                doc_ids = [doc.id for doc in operation.documents]
                success = await self.backend.delete(doc_ids)
            else:
                success = False
            
            if success:
                self.metrics["batch_operations"] += 1
            
            return success
            
        except Exception as e:
            self.logger.error(f"Batch operation failed: {e}")
            return False
    
    async def count(self) -> int:
        """Get total document count"""
        return await self.backend.count()
    
    async def clear(self) -> bool:
        """Clear all documents"""
        return await self.backend.clear()
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get vector store metrics"""
        return {
            **self.metrics,
            "total_documents": asyncio.create_task(self.count()) if asyncio.get_event_loop().is_running() else 0,
            "embedding_dimension": self.embedding_generator.get_dimension()
        }
    
    def _create_embedding_generator(self) -> EmbeddingGenerator:
        """Create embedding generator based on configuration"""
        model_type = EmbeddingModel(self.config.get("embedding_model", "sentence_transformer"))
        
        if model_type == EmbeddingModel.SENTENCE_TRANSFORMER:
            model_name = self.config.get("model_name", "all-MiniLM-L6-v2")
            return SentenceTransformerEmbedding(model_name)
        elif model_type == EmbeddingModel.OPENAI:
            api_key = self.config.get("openai_api_key")
            model_name = self.config.get("model_name", "text-embedding-ada-002")
            return OpenAIEmbedding(api_key, model_name)
        else:
            # Default to sentence transformer
            return SentenceTransformerEmbedding()
    
    def _create_backend(self) -> VectorBackendInterface:
        """Create vector backend based on configuration"""
        backend_type = VectorBackend(self.config.get("backend", "memory"))
        
        if backend_type == VectorBackend.CHROMADB and CHROMADB_AVAILABLE:
            return ChromaDBBackend(self.config)
        elif backend_type == VectorBackend.FAISS and FAISS_AVAILABLE:
            return FAISSBackend(self.config)
        else:
            # Default to memory backend
            return MemoryBackend(self.config)
    
    async def _auto_save_loop(self) -> None:
        """Background auto-save loop"""
        while True:
            try:
                await asyncio.sleep(self.auto_save_interval)
                
                if hasattr(self.backend, 'save_index'):
                    await self.backend.save_index()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Auto-save error: {e}")
    
    async def shutdown(self) -> None:
        """Shutdown vector store"""
        try:
            # Cancel background tasks
            for task in self.background_tasks:
                task.cancel()
            
            # Wait for tasks to complete
            if self.background_tasks:
                await asyncio.gather(*self.background_tasks, return_exceptions=True)
            
            # Save final state
            if hasattr(self.backend, 'save_index'):
                await self.backend.save_index()
            
            self.logger.info("Vector Store shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during Vector Store shutdown: {e}")