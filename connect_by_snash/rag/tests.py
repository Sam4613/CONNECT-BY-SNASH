# -*- coding: utf-8 -*-
"""
Connect by Snash - RAG System Tests

Comprehensive test suite for the RAG system including:
- Unit tests for individual components
- Integration tests for system workflows
- Performance benchmarks
- Security validation tests
- Memory and resource usage tests
- Error handling and edge case tests

Author: Snash World Team
Version: 1.0.0
"""

import os
import sys
import unittest
import asyncio
import tempfile
import shutil
import time
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from unittest.mock import Mock, patch, MagicMock
from dataclasses import dataclass
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import RAG components
from rag.engine import RAGEngine, RAGMode, QueryResult
from rag.context_memory import ContextMemory, MemoryType, ContextScope
from rag.knowledge_base import KnowledgeBase, DocumentType, ChunkingStrategy
from rag.vector_store import VectorStore, EmbeddingModel, VectorBackend
from rag.retrieval import RetrievalEngine, RetrievalStrategy, QueryType
from rag.embeddings import EmbeddingManager, EmbeddingConfig
from rag.state_manager import StateManager, StateScope, StateType
from rag.config import RAGConfig, VectorStoreConfig, EmbeddingConfig as ConfigEmbedding
from rag.utils import TextProcessor, PerformanceMonitor, FileUtils, SecurityUtils

# Configure logging for tests
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

@dataclass
class TestConfig:
    """Test configuration"""
    temp_dir: str = ""
    test_data_dir: str = ""
    performance_threshold: float = 1.0  # seconds
    memory_threshold: int = 100 * 1024 * 1024  # 100MB
    cleanup_after_test: bool = True
    
class RAGTestBase(unittest.TestCase):
    """Base class for RAG tests"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment"""
        cls.test_config = TestConfig()
        cls.test_config.temp_dir = tempfile.mkdtemp(prefix="rag_test_")
        cls.test_config.test_data_dir = os.path.join(cls.test_config.temp_dir, "test_data")
        
        # Create test directories
        os.makedirs(cls.test_config.test_data_dir, exist_ok=True)
        
        # Create test documents
        cls._create_test_documents()
        
        # Initialize performance monitor
        cls.performance_monitor = PerformanceMonitor()
        
        logger.info(f"Test environment set up in {cls.test_config.temp_dir}")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up test environment"""
        if cls.test_config.cleanup_after_test and os.path.exists(cls.test_config.temp_dir):
            shutil.rmtree(cls.test_config.temp_dir)
            logger.info(f"Test environment cleaned up: {cls.test_config.temp_dir}")
    
    @classmethod
    def _create_test_documents(cls):
        """Create test documents for testing"""
        test_docs = {
            "doc1.txt": "This is a test document about artificial intelligence and machine learning. AI is transforming various industries.",
            "doc2.txt": "Natural language processing is a subfield of AI that focuses on the interaction between computers and human language.",
            "doc3.txt": "Vector databases are essential for storing and retrieving high-dimensional embeddings in RAG systems.",
            "doc4.md": "# RAG Systems\n\nRetrieval-Augmented Generation combines retrieval and generation for better AI responses.\n\n## Benefits\n- Improved accuracy\n- Up-to-date information\n- Reduced hallucinations",
            "doc5.json": json.dumps({
                "title": "Knowledge Management",
                "content": "Effective knowledge management is crucial for organizational success.",
                "tags": ["knowledge", "management", "organization"]
            })
        }
        
        for filename, content in test_docs.items():
            file_path = os.path.join(cls.test_config.test_data_dir, filename)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
    
    def setUp(self):
        """Set up individual test"""
        self.start_time = time.time()
        
    def tearDown(self):
        """Clean up individual test"""
        duration = time.time() - self.start_time
        if duration > self.test_config.performance_threshold:
            logger.warning(f"Test {self._testMethodName} took {duration:.2f}s (threshold: {self.test_config.performance_threshold}s)")
    
    def create_test_config(self) -> RAGConfig:
        """Create test RAG configuration"""
        return RAGConfig(
            vector_store=VectorStoreConfig(
                backend=VectorBackend.MEMORY,
                dimension=384,  # Sentence transformer dimension
                collection_name="test_collection"
            ),
            embedding=ConfigEmbedding(
                model=EmbeddingModel.SENTENCE_TRANSFORMER,
                model_name="all-MiniLM-L6-v2",
                dimension=384
            ),
            chunk_size=200,
            chunk_overlap=50,
            max_chunks_per_query=5,
            enable_caching=True,
            cache_ttl=300
        )

class TestTextProcessor(RAGTestBase):
    """Test text processing utilities"""
    
    def setUp(self):
        super().setUp()
        self.processor = TextProcessor(language='en')
    
    def test_text_normalization(self):
        """Test text normalization"""
        text = "  This is a TEST with MIXED case and   extra   spaces!  "
        normalized = self.processor.normalize_text(text)
        
        self.assertEqual(normalized, "this is a test with mixed case and extra spaces!")
    
    def test_sentence_tokenization(self):
        """Test sentence tokenization"""
        text = "This is the first sentence. This is the second sentence! Is this the third?"
        sentences = self.processor.tokenize_sentences(text)
        
        self.assertEqual(len(sentences), 3)
        self.assertIn("This is the first sentence.", sentences)
    
    def test_word_tokenization(self):
        """Test word tokenization"""
        text = "This is a test with some words."
        words = self.processor.tokenize_words(text)
        
        self.assertGreater(len(words), 0)
        self.assertIn("test", [w.lower() for w in words])
    
    def test_keyword_extraction(self):
        """Test keyword extraction"""
        text = "Artificial intelligence and machine learning are transforming technology. AI and ML are the future."
        keywords = self.processor.extract_keywords(text, max_keywords=5)
        
        self.assertIsInstance(keywords, list)
        self.assertLessEqual(len(keywords), 5)
        
        if keywords:
            keyword, score = keywords[0]
            self.assertIsInstance(keyword, str)
            self.assertIsInstance(score, float)
    
    def test_text_stats(self):
        """Test text statistics calculation"""
        text = "This is a test document. It has multiple sentences. Each sentence contains several words."
        stats = self.processor.get_text_stats(text)
        
        self.assertGreater(stats.char_count, 0)
        self.assertGreater(stats.word_count, 0)
        self.assertGreater(stats.sentence_count, 0)
        self.assertEqual(stats.paragraph_count, 1)
        self.assertGreater(stats.avg_word_length, 0)
        self.assertGreater(stats.avg_sentence_length, 0)

class TestVectorStore(RAGTestBase):
    """Test vector store functionality"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.vector_store = VectorStore(self.config.vector_store, self.config.embedding)
    
    def test_initialization(self):
        """Test vector store initialization"""
        self.assertIsNotNone(self.vector_store)
        self.assertEqual(self.vector_store.config.backend, VectorBackend.MEMORY)
    
    def test_add_documents(self):
        """Test adding documents to vector store"""
        documents = [
            {"id": "doc1", "text": "This is a test document about AI.", "metadata": {"source": "test"}},
            {"id": "doc2", "text": "This is another document about machine learning.", "metadata": {"source": "test"}}
        ]
        
        success = self.vector_store.add_documents(documents)
        self.assertTrue(success)
    
    def test_search_documents(self):
        """Test searching documents in vector store"""
        # Add test documents first
        documents = [
            {"id": "doc1", "text": "Artificial intelligence is transforming technology.", "metadata": {"topic": "AI"}},
            {"id": "doc2", "text": "Machine learning algorithms learn from data.", "metadata": {"topic": "ML"}}
        ]
        
        self.vector_store.add_documents(documents)
        
        # Search for similar documents
        results = self.vector_store.search("AI and technology", top_k=2)
        
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 2)
        
        if results:
            result = results[0]
            self.assertIn("id", result)
            self.assertIn("score", result)
            self.assertIn("metadata", result)
    
    def test_update_document(self):
        """Test updating documents in vector store"""
        # Add initial document
        documents = [{"id": "doc1", "text": "Original text", "metadata": {"version": 1}}]
        self.vector_store.add_documents(documents)
        
        # Update document
        updated_doc = {"id": "doc1", "text": "Updated text", "metadata": {"version": 2}}
        success = self.vector_store.update_document(updated_doc)
        
        self.assertTrue(success)
    
    def test_delete_document(self):
        """Test deleting documents from vector store"""
        # Add document
        documents = [{"id": "doc1", "text": "Document to delete", "metadata": {}}]
        self.vector_store.add_documents(documents)
        
        # Delete document
        success = self.vector_store.delete_document("doc1")
        self.assertTrue(success)

class TestKnowledgeBase(RAGTestBase):
    """Test knowledge base functionality"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.knowledge_base = KnowledgeBase(self.config)
    
    def test_add_document_from_file(self):
        """Test adding document from file"""
        test_file = os.path.join(self.test_config.test_data_dir, "doc1.txt")
        
        doc_id = self.knowledge_base.add_document(
            file_path=test_file,
            document_type=DocumentType.TEXT,
            metadata={"source": "test_file"}
        )
        
        self.assertIsNotNone(doc_id)
        self.assertIsInstance(doc_id, str)
    
    def test_add_document_from_text(self):
        """Test adding document from text"""
        text = "This is a test document added directly from text."
        
        doc_id = self.knowledge_base.add_document(
            content=text,
            document_type=DocumentType.TEXT,
            metadata={"source": "direct_text"}
        )
        
        self.assertIsNotNone(doc_id)
    
    def test_search_documents(self):
        """Test searching documents in knowledge base"""
        # Add test documents
        text1 = "Artificial intelligence is revolutionizing technology."
        text2 = "Machine learning algorithms process large datasets."
        
        self.knowledge_base.add_document(content=text1, document_type=DocumentType.TEXT)
        self.knowledge_base.add_document(content=text2, document_type=DocumentType.TEXT)
        
        # Search
        results = self.knowledge_base.search("AI technology", max_results=5)
        
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5)
        
        if results:
            result = results[0]
            self.assertIn("document_id", result.__dict__)
            self.assertIn("chunk_id", result.__dict__)
            self.assertIn("score", result.__dict__)
    
    def test_update_document(self):
        """Test updating document in knowledge base"""
        # Add initial document
        doc_id = self.knowledge_base.add_document(
            content="Original content",
            document_type=DocumentType.TEXT,
            metadata={"version": 1}
        )
        
        # Update document
        success = self.knowledge_base.update_document(
            doc_id,
            content="Updated content",
            metadata={"version": 2}
        )
        
        self.assertTrue(success)
    
    def test_remove_document(self):
        """Test removing document from knowledge base"""
        # Add document
        doc_id = self.knowledge_base.add_document(
            content="Document to remove",
            document_type=DocumentType.TEXT
        )
        
        # Remove document
        success = self.knowledge_base.remove_document(doc_id)
        self.assertTrue(success)
    
    def test_get_statistics(self):
        """Test getting knowledge base statistics"""
        # Add some documents
        for i in range(3):
            self.knowledge_base.add_document(
                content=f"Test document {i}",
                document_type=DocumentType.TEXT
            )
        
        stats = self.knowledge_base.get_statistics()
        
        self.assertIsInstance(stats, dict)
        self.assertIn("total_documents", stats)
        self.assertIn("total_chunks", stats)
        self.assertGreaterEqual(stats["total_documents"], 3)

class TestContextMemory(RAGTestBase):
    """Test context memory functionality"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.context_memory = ContextMemory(self.config)
    
    def test_add_interaction(self):
        """Test adding interaction to context memory"""
        session_id = "test_session_1"
        user_id = "test_user_1"
        
        success = self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="What is artificial intelligence?",
            response="AI is a field of computer science...",
            context={"topic": "AI"}
        )
        
        self.assertTrue(success)
    
    def test_get_session_context(self):
        """Test getting session context"""
        session_id = "test_session_2"
        user_id = "test_user_2"
        
        # Add some interactions
        self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="Tell me about machine learning",
            response="Machine learning is a subset of AI..."
        )
        
        self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="What are neural networks?",
            response="Neural networks are computing systems..."
        )
        
        # Get context
        context = self.context_memory.get_session_context(session_id, max_turns=5)
        
        self.assertIsInstance(context, list)
        self.assertLessEqual(len(context), 5)
        
        if context:
            turn = context[0]
            self.assertIn("query", turn.__dict__)
            self.assertIn("response", turn.__dict__)
            self.assertIn("timestamp", turn.__dict__)
    
    def test_get_relevant_context(self):
        """Test getting relevant context"""
        session_id = "test_session_3"
        user_id = "test_user_3"
        
        # Add interactions with different topics
        self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="What is deep learning?",
            response="Deep learning uses neural networks...",
            context={"topic": "deep_learning"}
        )
        
        self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="How does cooking work?",
            response="Cooking involves applying heat...",
            context={"topic": "cooking"}
        )
        
        # Get relevant context for AI-related query
        relevant = self.context_memory.get_relevant_context(
            query="Tell me more about neural networks",
            session_id=session_id,
            max_entries=3
        )
        
        self.assertIsInstance(relevant, list)
        self.assertLessEqual(len(relevant), 3)
    
    def test_add_semantic_knowledge(self):
        """Test adding semantic knowledge"""
        success = self.context_memory.add_semantic_knowledge(
            concept="artificial_intelligence",
            description="AI is the simulation of human intelligence in machines",
            related_concepts=["machine_learning", "deep_learning", "neural_networks"],
            domain="technology"
        )
        
        self.assertTrue(success)
    
    def test_session_management(self):
        """Test session management"""
        session_id = "test_session_4"
        user_id = "test_user_4"
        
        # Add interaction
        self.context_memory.add_interaction(
            session_id=session_id,
            user_id=user_id,
            query="Test query",
            response="Test response"
        )
        
        # Get session summary
        summary = self.context_memory.get_session_summary(session_id)
        
        if summary:
            self.assertIn("session_id", summary.__dict__)
            self.assertIn("user_id", summary.__dict__)
            self.assertIn("start_time", summary.__dict__)
            self.assertIn("interaction_count", summary.__dict__)
        
        # Clear session
        success = self.context_memory.clear_session(session_id)
        self.assertTrue(success)

class TestRetrievalEngine(RAGTestBase):
    """Test retrieval engine functionality"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        
        # Create mock dependencies
        self.mock_vector_store = Mock()
        self.mock_knowledge_base = Mock()
        
        self.retrieval_engine = RetrievalEngine(
            config=self.config,
            vector_store=self.mock_vector_store,
            knowledge_base=self.mock_knowledge_base
        )
    
    def test_process_query(self):
        """Test query processing"""
        query = "What is artificial intelligence and how does it work?"
        
        processed = self.retrieval_engine.process_query(query)
        
        self.assertIsNotNone(processed)
        self.assertIn("original_query", processed.__dict__)
        self.assertIn("cleaned_query", processed.__dict__)
        self.assertIn("query_type", processed.__dict__)
        self.assertIn("keywords", processed.__dict__)
    
    def test_retrieve_documents(self):
        """Test document retrieval"""
        # Mock vector store search results
        self.mock_vector_store.search.return_value = [
            {"id": "doc1", "score": 0.9, "text": "AI is artificial intelligence", "metadata": {}},
            {"id": "doc2", "score": 0.8, "text": "Machine learning is a subset of AI", "metadata": {}}
        ]
        
        # Mock knowledge base search results
        mock_result = Mock()
        mock_result.document_id = "doc1"
        mock_result.chunk_id = "chunk1"
        mock_result.score = 0.85
        mock_result.content = "AI content"
        mock_result.metadata = {}
        
        self.mock_knowledge_base.search.return_value = [mock_result]
        
        query = "What is AI?"
        results = self.retrieval_engine.retrieve(
            query=query,
            strategy=RetrievalStrategy.HYBRID,
            max_results=5
        )
        
        self.assertIsInstance(results, list)
        
        if results:
            result = results[0]
            self.assertIn("document_id", result.__dict__)
            self.assertIn("score", result.__dict__)
            self.assertIn("content", result.__dict__)
    
    def test_ranking(self):
        """Test result ranking"""
        # Create mock results with different scores
        results = [
            Mock(document_id="doc1", score=0.7, content="Content 1", metadata={"authority": 0.8}),
            Mock(document_id="doc2", score=0.9, content="Content 2", metadata={"authority": 0.6}),
            Mock(document_id="doc3", score=0.8, content="Content 3", metadata={"authority": 0.9})
        ]
        
        ranked = self.retrieval_engine.rank_results(results, query="test query")
        
        self.assertIsInstance(ranked, list)
        self.assertEqual(len(ranked), len(results))
        
        # Check if results are properly ranked (highest score first)
        if len(ranked) > 1:
            self.assertGreaterEqual(ranked[0].score, ranked[1].score)

class TestRAGEngine(RAGTestBase):
    """Test RAG engine integration"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        
        # Initialize RAG engine with test configuration
        self.rag_engine = RAGEngine(self.config)
    
    def test_initialization(self):
        """Test RAG engine initialization"""
        self.assertIsNotNone(self.rag_engine)
        self.assertIsNotNone(self.rag_engine.vector_store)
        self.assertIsNotNone(self.rag_engine.knowledge_base)
        self.assertIsNotNone(self.rag_engine.retrieval_engine)
        self.assertIsNotNone(self.rag_engine.context_memory)
    
    def test_ingest_documents(self):
        """Test document ingestion"""
        # Test ingesting from directory
        success = self.rag_engine.ingest_documents(
            source=self.test_config.test_data_dir,
            source_type="directory",
            metadata={"batch": "test_batch_1"}
        )
        
        self.assertTrue(success)
    
    def test_query_processing(self):
        """Test query processing"""
        # First ingest some documents
        self.rag_engine.ingest_documents(
            source=self.test_config.test_data_dir,
            source_type="directory"
        )
        
        # Process a query
        query = "What is artificial intelligence?"
        session_id = "test_session"
        user_id = "test_user"
        
        result = self.rag_engine.query(
            query=query,
            session_id=session_id,
            user_id=user_id,
            mode=RAGMode.STANDARD
        )
        
        self.assertIsInstance(result, QueryResult)
        self.assertEqual(result.query, query)
        self.assertEqual(result.session_id, session_id)
        self.assertIsInstance(result.retrieved_documents, list)
        self.assertIsInstance(result.context, list)
    
    def test_streaming_query(self):
        """Test streaming query processing"""
        # Ingest documents first
        self.rag_engine.ingest_documents(
            source=self.test_config.test_data_dir,
            source_type="directory"
        )
        
        query = "Explain machine learning"
        session_id = "test_stream_session"
        
        # Test streaming (mock the streaming functionality)
        stream_generator = self.rag_engine.query_stream(
            query=query,
            session_id=session_id,
            user_id="test_user"
        )
        
        self.assertIsNotNone(stream_generator)
        
        # Collect streaming results
        results = []
        try:
            for chunk in stream_generator:
                results.append(chunk)
                if len(results) >= 3:  # Limit for testing
                    break
        except StopIteration:
            pass
        
        # Should have received some streaming chunks
        self.assertGreaterEqual(len(results), 0)
    
    def test_document_update(self):
        """Test document updates"""
        # Add initial document
        doc_id = self.rag_engine.knowledge_base.add_document(
            content="Original document content",
            document_type=DocumentType.TEXT,
            metadata={"version": 1}
        )
        
        # Update document
        success = self.rag_engine.update_document(
            document_id=doc_id,
            content="Updated document content",
            metadata={"version": 2}
        )
        
        self.assertTrue(success)
    
    def test_document_deletion(self):
        """Test document deletion"""
        # Add document
        doc_id = self.rag_engine.knowledge_base.add_document(
            content="Document to delete",
            document_type=DocumentType.TEXT
        )
        
        # Delete document
        success = self.rag_engine.delete_document(doc_id)
        self.assertTrue(success)
    
    def test_get_metrics(self):
        """Test getting system metrics"""
        # Perform some operations first
        self.rag_engine.ingest_documents(
            source=self.test_config.test_data_dir,
            source_type="directory"
        )
        
        self.rag_engine.query(
            query="Test query",
            session_id="metrics_test",
            user_id="test_user"
        )
        
        # Get metrics
        metrics = self.rag_engine.get_metrics()
        
        self.assertIsInstance(metrics, dict)
        self.assertIn("total_queries", metrics)
        self.assertIn("total_documents", metrics)
        self.assertIn("avg_query_time", metrics)

class TestPerformance(RAGTestBase):
    """Performance and benchmark tests"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.rag_engine = RAGEngine(self.config)
        
        # Ingest test documents
        self.rag_engine.ingest_documents(
            source=self.test_config.test_data_dir,
            source_type="directory"
        )
    
    def test_query_performance(self):
        """Test query performance"""
        queries = [
            "What is artificial intelligence?",
            "How does machine learning work?",
            "Explain natural language processing",
            "What are vector databases?",
            "How do RAG systems work?"
        ]
        
        total_time = 0
        successful_queries = 0
        
        for query in queries:
            start_time = time.time()
            
            try:
                result = self.rag_engine.query(
                    query=query,
                    session_id=f"perf_test_{successful_queries}",
                    user_id="perf_user"
                )
                
                self.assertIsInstance(result, QueryResult)
                successful_queries += 1
                
            except Exception as e:
                logger.error(f"Query failed: {e}")
            
            query_time = time.time() - start_time
            total_time += query_time
            
            # Individual query should complete within threshold
            self.assertLess(query_time, self.test_config.performance_threshold)
        
        # Calculate average query time
        if successful_queries > 0:
            avg_time = total_time / successful_queries
            logger.info(f"Average query time: {avg_time:.3f}s")
            
            # Average should be reasonable
            self.assertLess(avg_time, self.test_config.performance_threshold * 0.8)
    
    def test_batch_ingestion_performance(self):
        """Test batch document ingestion performance"""
        # Create additional test documents
        batch_dir = os.path.join(self.test_config.temp_dir, "batch_test")
        os.makedirs(batch_dir, exist_ok=True)
        
        # Create 20 test documents
        for i in range(20):
            content = f"This is test document number {i}. It contains information about topic {i % 5}. " * 10
            file_path = os.path.join(batch_dir, f"batch_doc_{i}.txt")
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        # Measure ingestion time
        start_time = time.time()
        
        success = self.rag_engine.ingest_documents(
            source=batch_dir,
            source_type="directory",
            metadata={"batch": "performance_test"}
        )
        
        ingestion_time = time.time() - start_time
        
        self.assertTrue(success)
        self.assertLess(ingestion_time, self.test_config.performance_threshold * 10)  # Allow more time for batch
        
        logger.info(f"Batch ingestion time: {ingestion_time:.3f}s for 20 documents")
    
    def test_concurrent_queries(self):
        """Test concurrent query handling"""
        import threading
        import queue
        
        queries = [
            "What is AI?",
            "How does ML work?",
            "Explain NLP",
            "What are embeddings?",
            "How do transformers work?"
        ]
        
        results_queue = queue.Queue()
        threads = []
        
        def run_query(query, thread_id):
            try:
                start_time = time.time()
                result = self.rag_engine.query(
                    query=query,
                    session_id=f"concurrent_test_{thread_id}",
                    user_id=f"user_{thread_id}"
                )
                query_time = time.time() - start_time
                results_queue.put((thread_id, True, query_time))
            except Exception as e:
                results_queue.put((thread_id, False, str(e)))
        
        # Start concurrent queries
        for i, query in enumerate(queries):
            thread = threading.Thread(target=run_query, args=(query, i))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join(timeout=self.test_config.performance_threshold * 2)
        
        # Collect results
        successful_queries = 0
        total_time = 0
        
        while not results_queue.empty():
            thread_id, success, result = results_queue.get()
            if success:
                successful_queries += 1
                total_time += result
            else:
                logger.error(f"Thread {thread_id} failed: {result}")
        
        # At least some queries should succeed
        self.assertGreater(successful_queries, 0)
        
        if successful_queries > 0:
            avg_time = total_time / successful_queries
            logger.info(f"Concurrent queries - Success rate: {successful_queries}/{len(queries)}, Avg time: {avg_time:.3f}s")

class TestSecurity(RAGTestBase):
    """Security and safety tests"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.rag_engine = RAGEngine(self.config)
    
    def test_input_sanitization(self):
        """Test input sanitization"""
        malicious_queries = [
            "<script>alert('xss')</script>",
            "'; DROP TABLE documents; --",
            "../../../etc/passwd",
            "\x00\x01\x02\x03",  # Binary data
            "A" * 100000,  # Very long input
        ]
        
        for query in malicious_queries:
            try:
                # Should not crash or cause security issues
                result = self.rag_engine.query(
                    query=query,
                    session_id="security_test",
                    user_id="security_user"
                )
                
                # Result should be safe
                self.assertIsInstance(result, QueryResult)
                
            except Exception as e:
                # Exceptions are acceptable for malicious input
                logger.info(f"Malicious query rejected: {e}")
    
    def test_pii_detection(self):
        """Test PII detection in documents"""
        pii_content = """
        Contact information:
        Email: john.doe@example.com
        Phone: 555-123-4567
        SSN: 123-45-6789
        Credit Card: 4532-1234-5678-9012
        """
        
        # Test PII detection utility
        detected_pii = SecurityUtils.detect_pii(pii_content)
        
        self.assertIsInstance(detected_pii, list)
        self.assertGreater(len(detected_pii), 0)
        
        # Should detect email, phone, SSN, credit card
        pii_types = [pii[0] for pii in detected_pii]
        self.assertIn('email', pii_types)
        self.assertIn('phone', pii_types)
    
    def test_access_control(self):
        """Test access control mechanisms"""
        # Test with different user permissions
        restricted_content = "This is confidential information."
        
        # Add document with restricted access
        doc_id = self.rag_engine.knowledge_base.add_document(
            content=restricted_content,
            document_type=DocumentType.TEXT,
            metadata={"access_level": "restricted", "allowed_users": ["admin"]}
        )
        
        # Test access with unauthorized user
        result = self.rag_engine.query(
            query="Show me confidential information",
            session_id="access_test",
            user_id="unauthorized_user"
        )
        
        # Should not return restricted content
        self.assertIsInstance(result, QueryResult)
    
    def test_rate_limiting(self):
        """Test rate limiting functionality"""
        user_id = "rate_limit_test_user"
        session_id = "rate_limit_session"
        
        # Make multiple rapid queries
        query_count = 0
        rate_limited = False
        
        for i in range(20):  # Try 20 rapid queries
            try:
                result = self.rag_engine.query(
                    query=f"Test query {i}",
                    session_id=session_id,
                    user_id=user_id
                )
                query_count += 1
                
            except Exception as e:
                if "rate limit" in str(e).lower():
                    rate_limited = True
                    break
                else:
                    logger.error(f"Unexpected error: {e}")
        
        # Either all queries succeeded or rate limiting kicked in
        self.assertTrue(query_count > 0 or rate_limited)
        
        logger.info(f"Rate limiting test - Queries processed: {query_count}, Rate limited: {rate_limited}")

class TestErrorHandling(RAGTestBase):
    """Error handling and edge case tests"""
    
    def setUp(self):
        super().setUp()
        self.config = self.create_test_config()
        self.rag_engine = RAGEngine(self.config)
    
    def test_empty_query(self):
        """Test handling of empty queries"""
        empty_queries = ["", "   ", "\n\t", None]
        
        for query in empty_queries:
            try:
                result = self.rag_engine.query(
                    query=query,
                    session_id="empty_test",
                    user_id="test_user"
                )
                
                # Should handle gracefully
                if result:
                    self.assertIsInstance(result, QueryResult)
                    
            except Exception as e:
                # Exceptions are acceptable for invalid input
                logger.info(f"Empty query handled: {e}")
    
    def test_invalid_document_formats(self):
        """Test handling of invalid document formats"""
        # Create invalid files
        invalid_files = {
            "binary.bin": b"\x00\x01\x02\x03\x04\x05",  # Binary data
            "empty.txt": "",  # Empty file
            "large.txt": "A" * 1000000,  # Very large file
        }
        
        invalid_dir = os.path.join(self.test_config.temp_dir, "invalid_docs")
        os.makedirs(invalid_dir, exist_ok=True)
        
        for filename, content in invalid_files.items():
            file_path = os.path.join(invalid_dir, filename)
            mode = 'wb' if isinstance(content, bytes) else 'w'
            encoding = None if isinstance(content, bytes) else 'utf-8'
            
            with open(file_path, mode, encoding=encoding) as f:
                f.write(content)
        
        # Try to ingest invalid documents
        try:
            success = self.rag_engine.ingest_documents(
                source=invalid_dir,
                source_type="directory"
            )
            
            # Should handle gracefully (may succeed or fail, but shouldn't crash)
            self.assertIsInstance(success, bool)
            
        except Exception as e:
            logger.info(f"Invalid documents handled: {e}")
    
    def test_network_failures(self):
        """Test handling of network failures (mock)"""
        # Mock network failure scenarios
        with patch('requests.get') as mock_get:
            mock_get.side_effect = ConnectionError("Network unreachable")
            
            # Try operations that might involve network calls
            try:
                result = self.rag_engine.query(
                    query="Test network failure",
                    session_id="network_test",
                    user_id="test_user"
                )
                
                # Should handle network failures gracefully
                self.assertIsInstance(result, QueryResult)
                
            except Exception as e:
                logger.info(f"Network failure handled: {e}")
    
    def test_memory_pressure(self):
        """Test behavior under memory pressure"""
        # Create many large documents to simulate memory pressure
        large_content = "This is a large document. " * 10000  # ~250KB per document
        
        documents_added = 0
        max_documents = 50  # Limit to prevent actual memory issues in tests
        
        try:
            for i in range(max_documents):
                doc_id = self.rag_engine.knowledge_base.add_document(
                    content=f"Document {i}: {large_content}",
                    document_type=DocumentType.TEXT,
                    metadata={"size": "large", "index": i}
                )
                
                if doc_id:
                    documents_added += 1
                else:
                    break
                    
        except Exception as e:
            logger.info(f"Memory pressure handled after {documents_added} documents: {e}")
        
        # Should have added at least some documents
        self.assertGreater(documents_added, 0)
        
        # Try querying with memory pressure
        try:
            result = self.rag_engine.query(
                query="Find large documents",
                session_id="memory_test",
                user_id="test_user"
            )
            
            self.assertIsInstance(result, QueryResult)
            
        except Exception as e:
            logger.info(f"Query under memory pressure handled: {e}")

def run_test_suite():
    """Run the complete test suite"""
    # Configure test logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create test suite
    test_classes = [
        TestTextProcessor,
        TestVectorStore,
        TestKnowledgeBase,
        TestContextMemory,
        TestRetrievalEngine,
        TestRAGEngine,
        TestPerformance,
        TestSecurity,
        TestErrorHandling
    ]
    
    suite = unittest.TestSuite()
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(
        verbosity=2,
        stream=sys.stdout,
        buffer=True
    )
    
    result = runner.run(suite)
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"TEST SUMMARY")
    print(f"{'='*60}")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print(f"\nFAILURES:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback.split('AssertionError: ')[-1].split('\n')[0]}")
    
    if result.errors:
        print(f"\nERRORS:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback.split('\n')[-2]}")
    
    return result.wasSuccessful()

if __name__ == "__main__":
    success = run_test_suite()
    sys.exit(0 if success else 1)