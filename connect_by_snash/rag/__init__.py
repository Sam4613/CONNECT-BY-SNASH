# -*- coding: utf-8 -*-
"""
Connect by Snash - RAG System

Advanced Retrieval-Augmented Generation system with:
- Multi-modal document processing
- Intelligent chunking strategies
- Vector database management
- Context memory and state persistence
- Semantic search and ranking
- Real-time knowledge updates
- Enterprise-grade security

Author: Snash World Team
Version: 1.0.0
"""

from .engine import RAGEngine
from .context_memory import ContextMemory
from .knowledge_base import KnowledgeBase
from .vector_store import VectorStore
from .document_processor import DocumentProcessor
from .embedding_manager import EmbeddingManager
from .retrieval_engine import RetrievalEngine
from .ranking_engine import RankingEngine
from .context_manager import ContextManager

__all__ = [
    "RAGEngine",
    "ContextMemory",
    "KnowledgeBase",
    "VectorStore",
    "DocumentProcessor",
    "EmbeddingManager",
    "RetrievalEngine",
    "RankingEngine",
    "ContextManager"
]

__version__ = "1.0.0"
__author__ = "Snash World Team"