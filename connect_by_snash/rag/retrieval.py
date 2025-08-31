# -*- coding: utf-8 -*-
"""
Connect by Snash - Retrieval Engine

Advanced retrieval system providing:
- Multi-stage retrieval pipeline
- Query understanding and expansion
- Hybrid search (vector + keyword + semantic)
- Result ranking and re-ranking
- Context-aware retrieval
- Query optimization and caching
- Retrieval analytics and monitoring

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import re
import json
import hashlib
from typing import Dict, List, Optional, Any, Tuple, Union, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict, Counter
import threading
from abc import ABC, abstractmethod

# NLP imports
try:
    import nltk
    from nltk.corpus import stopwords
    from nltk.tokenize import word_tokenize
    from nltk.stem import PorterStemmer
    NLTK_AVAILABLE = True
except ImportError:
    NLTK_AVAILABLE = False

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False

# Search imports
try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except ImportError:
    BM25_AVAILABLE = False

logger = logging.getLogger(__name__)

class RetrievalStrategy(Enum):
    """Retrieval strategies"""
    VECTOR_ONLY = "vector_only"
    KEYWORD_ONLY = "keyword_only"
    HYBRID = "hybrid"
    SEMANTIC = "semantic"
    CONTEXTUAL = "contextual"
    ADAPTIVE = "adaptive"

class QueryType(Enum):
    """Query types"""
    FACTUAL = "factual"
    CONCEPTUAL = "conceptual"
    PROCEDURAL = "procedural"
    COMPARATIVE = "comparative"
    TEMPORAL = "temporal"
    SPATIAL = "spatial"
    CAUSAL = "causal"

class RankingMethod(Enum):
    """Ranking methods"""
    SIMILARITY = "similarity"
    BM25 = "bm25"
    HYBRID_SCORE = "hybrid_score"
    LEARNING_TO_RANK = "learning_to_rank"
    NEURAL_RANKING = "neural_ranking"

@dataclass
class QueryContext:
    """Query context information"""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    conversation_history: List[str] = field(default_factory=list)
    domain: Optional[str] = None
    intent: Optional[str] = None
    entities: List[Dict[str, Any]] = field(default_factory=list)
    temporal_context: Optional[datetime] = None
    spatial_context: Optional[Dict[str, Any]] = None
    preferences: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ProcessedQuery:
    """Processed query structure"""
    original_query: str
    processed_query: str
    query_type: QueryType
    keywords: List[str]
    entities: List[Dict[str, Any]]
    intent: Optional[str]
    expanded_terms: List[str]
    filters: Dict[str, Any]
    boost_terms: List[str]
    context: QueryContext
    embedding: Optional[List[float]] = None

@dataclass
class RetrievalResult:
    """Enhanced retrieval result"""
    document_id: str
    content: str
    metadata: Dict[str, Any]
    vector_score: float
    keyword_score: float
    hybrid_score: float
    final_score: float
    rank: int
    relevance_explanation: str
    snippet: str
    highlights: List[str]
    context_match: float
    freshness_score: float
    authority_score: float

@dataclass
class RetrievalMetrics:
    """Retrieval performance metrics"""
    query_count: int = 0
    avg_response_time: float = 0.0
    cache_hit_rate: float = 0.0
    precision_at_k: Dict[int, float] = field(default_factory=dict)
    recall_at_k: Dict[int, float] = field(default_factory=dict)
    mrr: float = 0.0  # Mean Reciprocal Rank
    ndcg: float = 0.0  # Normalized Discounted Cumulative Gain
    query_types: Counter = field(default_factory=Counter)
    retrieval_strategies: Counter = field(default_factory=Counter)

class QueryProcessor:
    """Advanced query processing and understanding"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # NLP components
        self.stemmer = None
        self.stopwords = set()
        self.nlp = None
        
        # Query patterns
        self.query_patterns = {
            QueryType.FACTUAL: [r'what is', r'who is', r'when did', r'where is'],
            QueryType.CONCEPTUAL: [r'explain', r'describe', r'concept of', r'meaning of'],
            QueryType.PROCEDURAL: [r'how to', r'steps to', r'process of', r'procedure'],
            QueryType.COMPARATIVE: [r'compare', r'difference', r'versus', r'vs'],
            QueryType.TEMPORAL: [r'when', r'before', r'after', r'during', r'timeline'],
            QueryType.SPATIAL: [r'where', r'location', r'near', r'distance'],
            QueryType.CAUSAL: [r'why', r'because', r'cause', r'reason', r'due to']
        }
        
        # Initialize components
        self._initialize_nlp()
    
    def _initialize_nlp(self) -> None:
        """Initialize NLP components"""
        try:
            if NLTK_AVAILABLE:
                # Download required NLTK data
                try:
                    nltk.data.find('tokenizers/punkt')
                except LookupError:
                    nltk.download('punkt', quiet=True)
                
                try:
                    nltk.data.find('corpora/stopwords')
                except LookupError:
                    nltk.download('stopwords', quiet=True)
                
                self.stemmer = PorterStemmer()
                self.stopwords = set(stopwords.words('english'))
            
            if SPACY_AVAILABLE:
                try:
                    self.nlp = spacy.load('en_core_web_sm')
                except OSError:
                    self.logger.warning("spaCy model 'en_core_web_sm' not found")
            
            self.logger.info("NLP components initialized")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize NLP components: {e}")
    
    async def process_query(self, query: str, context: Optional[QueryContext] = None) -> ProcessedQuery:
        """Process and understand query"""
        try:
            # Clean and normalize query
            processed_query = self._clean_query(query)
            
            # Detect query type
            query_type = self._detect_query_type(processed_query)
            
            # Extract keywords
            keywords = self._extract_keywords(processed_query)
            
            # Extract entities
            entities = self._extract_entities(processed_query)
            
            # Detect intent
            intent = self._detect_intent(processed_query, query_type)
            
            # Expand query terms
            expanded_terms = self._expand_query_terms(keywords)
            
            # Generate filters
            filters = self._generate_filters(processed_query, entities, context)
            
            # Identify boost terms
            boost_terms = self._identify_boost_terms(processed_query, context)
            
            return ProcessedQuery(
                original_query=query,
                processed_query=processed_query,
                query_type=query_type,
                keywords=keywords,
                entities=entities,
                intent=intent,
                expanded_terms=expanded_terms,
                filters=filters,
                boost_terms=boost_terms,
                context=context or QueryContext()
            )
            
        except Exception as e:
            self.logger.error(f"Query processing failed: {e}")
            # Return basic processed query
            return ProcessedQuery(
                original_query=query,
                processed_query=query.lower().strip(),
                query_type=QueryType.FACTUAL,
                keywords=[query.lower().strip()],
                entities=[],
                intent=None,
                expanded_terms=[],
                filters={},
                boost_terms=[],
                context=context or QueryContext()
            )
    
    def _clean_query(self, query: str) -> str:
        """Clean and normalize query"""
        # Remove extra whitespace
        query = re.sub(r'\s+', ' ', query.strip())
        
        # Remove special characters but keep important punctuation
        query = re.sub(r'[^\w\s\-\'".,?!]', '', query)
        
        return query
    
    def _detect_query_type(self, query: str) -> QueryType:
        """Detect query type based on patterns"""
        query_lower = query.lower()
        
        for query_type, patterns in self.query_patterns.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    return query_type
        
        return QueryType.FACTUAL  # Default
    
    def _extract_keywords(self, query: str) -> List[str]:
        """Extract keywords from query"""
        try:
            if NLTK_AVAILABLE:
                # Tokenize
                tokens = word_tokenize(query.lower())
                
                # Remove stopwords and short words
                keywords = [token for token in tokens 
                          if token not in self.stopwords and len(token) > 2]
                
                # Stem keywords
                if self.stemmer:
                    keywords = [self.stemmer.stem(keyword) for keyword in keywords]
                
                return keywords
            else:
                # Simple tokenization
                words = query.lower().split()
                return [word for word in words if len(word) > 2]
                
        except Exception as e:
            self.logger.error(f"Keyword extraction failed: {e}")
            return query.lower().split()
    
    def _extract_entities(self, query: str) -> List[Dict[str, Any]]:
        """Extract named entities from query"""
        entities = []
        
        try:
            if self.nlp:
                doc = self.nlp(query)
                
                for ent in doc.ents:
                    entities.append({
                        'text': ent.text,
                        'label': ent.label_,
                        'start': ent.start_char,
                        'end': ent.end_char,
                        'confidence': 1.0  # spaCy doesn't provide confidence scores
                    })
            
            # Add simple pattern-based entity extraction
            entities.extend(self._extract_pattern_entities(query))
            
        except Exception as e:
            self.logger.error(f"Entity extraction failed: {e}")
        
        return entities
    
    def _extract_pattern_entities(self, query: str) -> List[Dict[str, Any]]:
        """Extract entities using simple patterns"""
        entities = []
        
        # Date patterns
        date_patterns = [
            r'\b\d{4}\b',  # Year
            r'\b\d{1,2}/\d{1,2}/\d{4}\b',  # MM/DD/YYYY
            r'\b\d{1,2}-\d{1,2}-\d{4}\b',  # MM-DD-YYYY
        ]
        
        for pattern in date_patterns:
            matches = re.finditer(pattern, query)
            for match in matches:
                entities.append({
                    'text': match.group(),
                    'label': 'DATE',
                    'start': match.start(),
                    'end': match.end(),
                    'confidence': 0.8
                })
        
        # Email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        matches = re.finditer(email_pattern, query)
        for match in matches:
            entities.append({
                'text': match.group(),
                'label': 'EMAIL',
                'start': match.start(),
                'end': match.end(),
                'confidence': 0.9
            })
        
        return entities
    
    def _detect_intent(self, query: str, query_type: QueryType) -> Optional[str]:
        """Detect user intent"""
        intent_patterns = {
            'search': [r'find', r'search', r'look for', r'locate'],
            'compare': [r'compare', r'difference', r'versus', r'vs'],
            'explain': [r'explain', r'describe', r'what is', r'how does'],
            'list': [r'list', r'show me', r'give me all', r'enumerate'],
            'calculate': [r'calculate', r'compute', r'sum', r'total'],
            'recommend': [r'recommend', r'suggest', r'best', r'top']
        }
        
        query_lower = query.lower()
        
        for intent, patterns in intent_patterns.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    return intent
        
        return None
    
    def _expand_query_terms(self, keywords: List[str]) -> List[str]:
        """Expand query terms with synonyms and related terms"""
        expanded_terms = []
        
        # Simple synonym expansion (in production, use WordNet or word embeddings)
        synonym_map = {
            'car': ['vehicle', 'automobile', 'auto'],
            'house': ['home', 'residence', 'dwelling'],
            'big': ['large', 'huge', 'enormous'],
            'small': ['tiny', 'little', 'mini'],
            'fast': ['quick', 'rapid', 'speedy'],
            'slow': ['sluggish', 'gradual', 'leisurely']
        }
        
        for keyword in keywords:
            if keyword in synonym_map:
                expanded_terms.extend(synonym_map[keyword])
        
        return expanded_terms
    
    def _generate_filters(self, query: str, entities: List[Dict[str, Any]], 
                         context: Optional[QueryContext]) -> Dict[str, Any]:
        """Generate filters based on query and context"""
        filters = {}
        
        # Entity-based filters
        for entity in entities:
            if entity['label'] == 'DATE':
                filters['date_range'] = entity['text']
            elif entity['label'] == 'PERSON':
                filters['author'] = entity['text']
            elif entity['label'] == 'ORG':
                filters['organization'] = entity['text']
        
        # Context-based filters
        if context:
            if context.domain:
                filters['domain'] = context.domain
            
            if context.temporal_context:
                filters['created_after'] = context.temporal_context.isoformat()
            
            if context.preferences:
                filters.update(context.preferences)
        
        return filters
    
    def _identify_boost_terms(self, query: str, context: Optional[QueryContext]) -> List[str]:
        """Identify terms that should be boosted in search"""
        boost_terms = []
        
        # Boost quoted terms
        quoted_terms = re.findall(r'"([^"]+)"', query)
        boost_terms.extend(quoted_terms)
        
        # Boost capitalized terms (likely proper nouns)
        capitalized_terms = re.findall(r'\b[A-Z][a-z]+\b', query)
        boost_terms.extend(capitalized_terms)
        
        # Context-based boosting
        if context and context.conversation_history:
            # Boost terms from recent conversation
            recent_terms = []
            for msg in context.conversation_history[-3:]:  # Last 3 messages
                recent_terms.extend(msg.lower().split())
            
            # Find common terms
            query_terms = set(query.lower().split())
            common_terms = query_terms.intersection(set(recent_terms))
            boost_terms.extend(list(common_terms))
        
        return list(set(boost_terms))  # Remove duplicates

class KeywordSearchEngine:
    """BM25-based keyword search engine"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        self.bm25 = None
        self.documents = []
        self.document_ids = []
        self.document_metadata = []
        
        # BM25 parameters
        self.k1 = config.get('bm25_k1', 1.2)
        self.b = config.get('bm25_b', 0.75)
        
        self.lock = threading.RLock()
    
    async def index_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Index documents for keyword search"""
        try:
            with self.lock:
                # Prepare documents for BM25
                tokenized_docs = []
                
                for doc in documents:
                    content = doc.get('content', '')
                    doc_id = doc.get('id', '')
                    metadata = doc.get('metadata', {})
                    
                    # Tokenize document
                    tokens = self._tokenize(content)
                    tokenized_docs.append(tokens)
                    
                    self.documents.append(content)
                    self.document_ids.append(doc_id)
                    self.document_metadata.append(metadata)
                
                # Create or update BM25 index
                if BM25_AVAILABLE:
                    if self.bm25 is None:
                        self.bm25 = BM25Okapi(tokenized_docs, k1=self.k1, b=self.b)
                    else:
                        # Rebuild index with all documents
                        all_tokenized = []
                        for doc in self.documents:
                            all_tokenized.append(self._tokenize(doc))
                        self.bm25 = BM25Okapi(all_tokenized, k1=self.k1, b=self.b)
                
                self.logger.info(f"Indexed {len(documents)} documents for keyword search")
                
        except Exception as e:
            self.logger.error(f"Failed to index documents: {e}")
    
    async def search(self, query: str, limit: int = 10) -> List[Tuple[str, float, Dict[str, Any]]]:
        """Search documents using BM25"""
        try:
            with self.lock:
                if not self.bm25 or not self.documents:
                    return []
                
                # Tokenize query
                query_tokens = self._tokenize(query)
                
                # Get BM25 scores
                scores = self.bm25.get_scores(query_tokens)
                
                # Get top results
                top_indices = scores.argsort()[-limit:][::-1]
                
                results = []
                for i, idx in enumerate(top_indices):
                    if idx < len(self.documents) and scores[idx] > 0:
                        results.append((
                            self.document_ids[idx],
                            float(scores[idx]),
                            self.document_metadata[idx]
                        ))
                
                return results
                
        except Exception as e:
            self.logger.error(f"Keyword search failed: {e}")
            return []
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text for BM25"""
        # Simple tokenization
        tokens = re.findall(r'\b\w+\b', text.lower())
        
        # Remove short tokens
        tokens = [token for token in tokens if len(token) > 2]
        
        return tokens
    
    async def get_document_frequency(self, term: str) -> int:
        """Get document frequency for a term"""
        if not self.bm25:
            return 0
        
        return sum(1 for doc_tokens in self.bm25.corpus if term in doc_tokens)
    
    async def get_term_frequency(self, term: str, doc_id: str) -> int:
        """Get term frequency in a specific document"""
        try:
            doc_idx = self.document_ids.index(doc_id)
            doc_tokens = self._tokenize(self.documents[doc_idx])
            return doc_tokens.count(term)
        except (ValueError, IndexError):
            return 0

class RankingEngine:
    """Advanced result ranking and re-ranking"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Ranking weights
        self.vector_weight = config.get('vector_weight', 0.6)
        self.keyword_weight = config.get('keyword_weight', 0.3)
        self.context_weight = config.get('context_weight', 0.1)
        
        # Scoring parameters
        self.freshness_decay = config.get('freshness_decay', 0.1)
        self.authority_boost = config.get('authority_boost', 1.2)
        self.diversity_threshold = config.get('diversity_threshold', 0.8)
    
    async def rank_results(self, vector_results: List[Any], 
                         keyword_results: List[Tuple[str, float, Dict[str, Any]]], 
                         processed_query: ProcessedQuery,
                         method: RankingMethod = RankingMethod.HYBRID_SCORE) -> List[RetrievalResult]:
        """Rank and combine results from different sources"""
        try:
            # Combine results
            combined_results = self._combine_results(vector_results, keyword_results)
            
            # Apply ranking method
            if method == RankingMethod.HYBRID_SCORE:
                ranked_results = await self._hybrid_ranking(combined_results, processed_query)
            elif method == RankingMethod.SIMILARITY:
                ranked_results = await self._similarity_ranking(combined_results)
            elif method == RankingMethod.BM25:
                ranked_results = await self._bm25_ranking(combined_results)
            else:
                ranked_results = await self._hybrid_ranking(combined_results, processed_query)
            
            # Apply post-processing
            ranked_results = await self._post_process_results(ranked_results, processed_query)
            
            # Generate snippets and highlights
            for result in ranked_results:
                result.snippet = self._generate_snippet(result.content, processed_query)
                result.highlights = self._generate_highlights(result.content, processed_query)
            
            return ranked_results
            
        except Exception as e:
            self.logger.error(f"Result ranking failed: {e}")
            return []
    
    def _combine_results(self, vector_results: List[Any], 
                        keyword_results: List[Tuple[str, float, Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
        """Combine results from vector and keyword search"""
        combined = {}
        
        # Add vector results
        for result in vector_results:
            doc_id = result.document.id
            combined[doc_id] = {
                'document': result.document,
                'vector_score': result.score,
                'keyword_score': 0.0,
                'vector_distance': result.distance,
                'vector_rank': result.rank
            }
        
        # Add keyword results
        for i, (doc_id, score, metadata) in enumerate(keyword_results):
            if doc_id in combined:
                combined[doc_id]['keyword_score'] = score
                combined[doc_id]['keyword_rank'] = i + 1
            else:
                # Create placeholder document for keyword-only results
                combined[doc_id] = {
                    'document': None,  # Will need to fetch from vector store
                    'vector_score': 0.0,
                    'keyword_score': score,
                    'vector_distance': 1.0,
                    'vector_rank': len(vector_results) + 1,
                    'keyword_rank': i + 1,
                    'metadata': metadata
                }
        
        return combined
    
    async def _hybrid_ranking(self, combined_results: Dict[str, Dict[str, Any]], 
                            processed_query: ProcessedQuery) -> List[RetrievalResult]:
        """Hybrid ranking combining multiple signals"""
        results = []
        
        for doc_id, data in combined_results.items():
            # Normalize scores
            vector_score = self._normalize_score(data['vector_score'], 'vector')
            keyword_score = self._normalize_score(data['keyword_score'], 'keyword')
            
            # Calculate context score
            context_score = await self._calculate_context_score(data, processed_query)
            
            # Calculate freshness score
            freshness_score = self._calculate_freshness_score(data)
            
            # Calculate authority score
            authority_score = self._calculate_authority_score(data)
            
            # Combine scores
            hybrid_score = (
                self.vector_weight * vector_score +
                self.keyword_weight * keyword_score +
                self.context_weight * context_score
            )
            
            # Apply boosts
            final_score = hybrid_score * freshness_score * authority_score
            
            # Create result
            document = data.get('document')
            if document:
                result = RetrievalResult(
                    document_id=doc_id,
                    content=document.content,
                    metadata=document.metadata,
                    vector_score=data['vector_score'],
                    keyword_score=data['keyword_score'],
                    hybrid_score=hybrid_score,
                    final_score=final_score,
                    rank=0,  # Will be set after sorting
                    relevance_explanation=self._generate_relevance_explanation(
                        vector_score, keyword_score, context_score
                    ),
                    snippet="",  # Will be generated later
                    highlights=[],  # Will be generated later
                    context_match=context_score,
                    freshness_score=freshness_score,
                    authority_score=authority_score
                )
                results.append(result)
        
        # Sort by final score
        results.sort(key=lambda x: x.final_score, reverse=True)
        
        # Set ranks
        for i, result in enumerate(results):
            result.rank = i + 1
        
        return results
    
    async def _similarity_ranking(self, combined_results: Dict[str, Dict[str, Any]]) -> List[RetrievalResult]:
        """Ranking based on vector similarity only"""
        results = []
        
        for doc_id, data in combined_results.items():
            document = data.get('document')
            if document:
                result = RetrievalResult(
                    document_id=doc_id,
                    content=document.content,
                    metadata=document.metadata,
                    vector_score=data['vector_score'],
                    keyword_score=data['keyword_score'],
                    hybrid_score=data['vector_score'],
                    final_score=data['vector_score'],
                    rank=0,
                    relevance_explanation="Ranked by vector similarity",
                    snippet="",
                    highlights=[],
                    context_match=0.0,
                    freshness_score=1.0,
                    authority_score=1.0
                )
                results.append(result)
        
        # Sort by vector score
        results.sort(key=lambda x: x.vector_score, reverse=True)
        
        # Set ranks
        for i, result in enumerate(results):
            result.rank = i + 1
        
        return results
    
    async def _bm25_ranking(self, combined_results: Dict[str, Dict[str, Any]]) -> List[RetrievalResult]:
        """Ranking based on BM25 keyword score only"""
        results = []
        
        for doc_id, data in combined_results.items():
            document = data.get('document')
            if document:
                result = RetrievalResult(
                    document_id=doc_id,
                    content=document.content,
                    metadata=document.metadata,
                    vector_score=data['vector_score'],
                    keyword_score=data['keyword_score'],
                    hybrid_score=data['keyword_score'],
                    final_score=data['keyword_score'],
                    rank=0,
                    relevance_explanation="Ranked by BM25 keyword score",
                    snippet="",
                    highlights=[],
                    context_match=0.0,
                    freshness_score=1.0,
                    authority_score=1.0
                )
                results.append(result)
        
        # Sort by keyword score
        results.sort(key=lambda x: x.keyword_score, reverse=True)
        
        # Set ranks
        for i, result in enumerate(results):
            result.rank = i + 1
        
        return results
    
    def _normalize_score(self, score: float, score_type: str) -> float:
        """Normalize scores to [0, 1] range"""
        if score_type == 'vector':
            # Vector similarity scores are typically in [0, 1]
            return max(0.0, min(1.0, score))
        elif score_type == 'keyword':
            # BM25 scores can be unbounded, apply sigmoid normalization
            return 1.0 / (1.0 + np.exp(-score / 10.0)) if score > 0 else 0.0
        else:
            return score
    
    async def _calculate_context_score(self, data: Dict[str, Any], 
                                     processed_query: ProcessedQuery) -> float:
        """Calculate context relevance score"""
        score = 0.0
        
        document = data.get('document')
        if not document:
            return score
        
        # Check metadata matches
        if processed_query.filters:
            matches = 0
            total_filters = len(processed_query.filters)
            
            for key, value in processed_query.filters.items():
                if key in document.metadata and document.metadata[key] == value:
                    matches += 1
            
            score += (matches / total_filters) * 0.5 if total_filters > 0 else 0
        
        # Check entity matches
        if processed_query.entities:
            entity_matches = 0
            for entity in processed_query.entities:
                if entity['text'].lower() in document.content.lower():
                    entity_matches += 1
            
            score += (entity_matches / len(processed_query.entities)) * 0.3
        
        # Check boost term matches
        if processed_query.boost_terms:
            boost_matches = 0
            content_lower = document.content.lower()
            
            for term in processed_query.boost_terms:
                if term.lower() in content_lower:
                    boost_matches += 1
            
            score += (boost_matches / len(processed_query.boost_terms)) * 0.2
        
        return min(1.0, score)
    
    def _calculate_freshness_score(self, data: Dict[str, Any]) -> float:
        """Calculate freshness score based on document age"""
        document = data.get('document')
        if not document or not hasattr(document, 'created_at'):
            return 1.0
        
        try:
            age_days = (datetime.now() - document.created_at).days
            freshness_score = np.exp(-self.freshness_decay * age_days)
            return max(0.1, freshness_score)  # Minimum score of 0.1
        except:
            return 1.0
    
    def _calculate_authority_score(self, data: Dict[str, Any]) -> float:
        """Calculate authority score based on document metadata"""
        document = data.get('document')
        if not document:
            return 1.0
        
        score = 1.0
        
        # Check for authority indicators in metadata
        metadata = document.metadata
        
        if 'authority_score' in metadata:
            score *= metadata['authority_score']
        
        if 'view_count' in metadata:
            # Boost based on view count (logarithmic)
            view_boost = 1.0 + np.log10(max(1, metadata['view_count'])) / 10.0
            score *= min(self.authority_boost, view_boost)
        
        if 'rating' in metadata:
            # Boost based on rating
            rating = metadata['rating']
            if isinstance(rating, (int, float)) and 0 <= rating <= 5:
                score *= (1.0 + rating / 10.0)
        
        return score
    
    def _generate_relevance_explanation(self, vector_score: float, 
                                      keyword_score: float, context_score: float) -> str:
        """Generate explanation for relevance score"""
        explanations = []
        
        if vector_score > 0.7:
            explanations.append("High semantic similarity")
        elif vector_score > 0.5:
            explanations.append("Moderate semantic similarity")
        
        if keyword_score > 0.5:
            explanations.append("Strong keyword match")
        elif keyword_score > 0.2:
            explanations.append("Partial keyword match")
        
        if context_score > 0.5:
            explanations.append("Good contextual relevance")
        
        return "; ".join(explanations) if explanations else "Basic relevance match"
    
    async def _post_process_results(self, results: List[RetrievalResult], 
                                  processed_query: ProcessedQuery) -> List[RetrievalResult]:
        """Post-process results for diversity and quality"""
        # Apply diversity filtering
        if len(results) > 1:
            results = self._apply_diversity_filtering(results)
        
        # Apply query-specific filtering
        results = self._apply_query_filtering(results, processed_query)
        
        return results
    
    def _apply_diversity_filtering(self, results: List[RetrievalResult]) -> List[RetrievalResult]:
        """Apply diversity filtering to avoid redundant results"""
        if not results:
            return results
        
        diverse_results = [results[0]]  # Always include top result
        
        for result in results[1:]:
            is_diverse = True
            
            for existing in diverse_results:
                # Simple content similarity check
                similarity = self._calculate_content_similarity(
                    result.content, existing.content
                )
                
                if similarity > self.diversity_threshold:
                    is_diverse = False
                    break
            
            if is_diverse:
                diverse_results.append(result)
        
        return diverse_results
    
    def _calculate_content_similarity(self, content1: str, content2: str) -> float:
        """Calculate simple content similarity"""
        # Simple Jaccard similarity
        words1 = set(content1.lower().split())
        words2 = set(content2.lower().split())
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _apply_query_filtering(self, results: List[RetrievalResult], 
                             processed_query: ProcessedQuery) -> List[RetrievalResult]:
        """Apply query-specific filtering"""
        # Filter based on query type
        if processed_query.query_type == QueryType.TEMPORAL:
            # Prioritize results with temporal information
            results = [r for r in results if self._has_temporal_info(r.content)]
        
        return results
    
    def _has_temporal_info(self, content: str) -> bool:
        """Check if content has temporal information"""
        temporal_patterns = [
            r'\b\d{4}\b',  # Year
            r'\b(january|february|march|april|may|june|july|august|september|october|november|december)\b',
            r'\b(before|after|during|since|until)\b',
            r'\b(yesterday|today|tomorrow)\b'
        ]
        
        content_lower = content.lower()
        return any(re.search(pattern, content_lower) for pattern in temporal_patterns)
    
    def _generate_snippet(self, content: str, processed_query: ProcessedQuery, 
                         max_length: int = 200) -> str:
        """Generate snippet from content"""
        # Find best sentence containing query terms
        sentences = re.split(r'[.!?]+', content)
        
        best_sentence = ""
        best_score = 0
        
        for sentence in sentences:
            score = 0
            sentence_lower = sentence.lower()
            
            # Score based on keyword matches
            for keyword in processed_query.keywords:
                if keyword in sentence_lower:
                    score += 1
            
            # Score based on boost terms
            for term in processed_query.boost_terms:
                if term.lower() in sentence_lower:
                    score += 2
            
            if score > best_score and len(sentence.strip()) > 20:
                best_score = score
                best_sentence = sentence.strip()
        
        # Fallback to beginning of content
        if not best_sentence:
            best_sentence = content[:max_length]
        
        # Truncate if too long
        if len(best_sentence) > max_length:
            best_sentence = best_sentence[:max_length] + "..."
        
        return best_sentence
    
    def _generate_highlights(self, content: str, processed_query: ProcessedQuery) -> List[str]:
        """Generate highlights for matched terms"""
        highlights = []
        content_lower = content.lower()
        
        # Highlight keywords
        for keyword in processed_query.keywords:
            if keyword in content_lower:
                highlights.append(keyword)
        
        # Highlight boost terms
        for term in processed_query.boost_terms:
            if term.lower() in content_lower:
                highlights.append(term)
        
        # Highlight entities
        for entity in processed_query.entities:
            if entity['text'].lower() in content_lower:
                highlights.append(entity['text'])
        
        return list(set(highlights))  # Remove duplicates

class RetrievalEngine:
    """Main retrieval engine orchestrating all components"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.query_processor = QueryProcessor(config.get('query_processor', {}))
        self.keyword_engine = KeywordSearchEngine(config.get('keyword_search', {}))
        self.ranking_engine = RankingEngine(config.get('ranking', {}))
        
        # Cache for query results
        self.query_cache = {}
        self.cache_ttl = config.get('cache_ttl', 3600)  # 1 hour
        self.cache_lock = threading.RLock()
        
        # Metrics
        self.metrics = RetrievalMetrics()
        
        # Vector store reference (will be injected)
        self.vector_store = None
        
        self.logger.info("Retrieval Engine initialized")
    
    def set_vector_store(self, vector_store) -> None:
        """Set vector store reference"""
        self.vector_store = vector_store
    
    async def initialize(self) -> None:
        """Initialize retrieval engine"""
        try:
            self.logger.info("Retrieval Engine initialization completed")
        except Exception as e:
            self.logger.error(f"Failed to initialize Retrieval Engine: {e}")
            raise
    
    async def retrieve(self, query: str, 
                     context: Optional[QueryContext] = None,
                     strategy: RetrievalStrategy = RetrievalStrategy.HYBRID,
                     limit: int = 10,
                     use_cache: bool = True) -> List[RetrievalResult]:
        """Main retrieval method"""
        start_time = datetime.now()
        
        try:
            # Check cache
            if use_cache:
                cached_result = self._get_cached_result(query, context, strategy, limit)
                if cached_result:
                    self.metrics.cache_hit_rate = (
                        self.metrics.cache_hit_rate * self.metrics.query_count + 1
                    ) / (self.metrics.query_count + 1)
                    return cached_result
            
            # Process query
            processed_query = await self.query_processor.process_query(query, context)
            
            # Generate embedding if needed
            if strategy in [RetrievalStrategy.VECTOR_ONLY, RetrievalStrategy.HYBRID, 
                          RetrievalStrategy.SEMANTIC, RetrievalStrategy.CONTEXTUAL]:
                if self.vector_store and self.vector_store.embedding_generator:
                    processed_query.embedding = await self.vector_store.embedding_generator.generate_embedding(
                        processed_query.processed_query
                    )
            
            # Retrieve results based on strategy
            if strategy == RetrievalStrategy.VECTOR_ONLY:
                results = await self._vector_only_retrieval(processed_query, limit)
            elif strategy == RetrievalStrategy.KEYWORD_ONLY:
                results = await self._keyword_only_retrieval(processed_query, limit)
            elif strategy == RetrievalStrategy.HYBRID:
                results = await self._hybrid_retrieval(processed_query, limit)
            elif strategy == RetrievalStrategy.SEMANTIC:
                results = await self._semantic_retrieval(processed_query, limit)
            elif strategy == RetrievalStrategy.CONTEXTUAL:
                results = await self._contextual_retrieval(processed_query, limit)
            elif strategy == RetrievalStrategy.ADAPTIVE:
                results = await self._adaptive_retrieval(processed_query, limit)
            else:
                results = await self._hybrid_retrieval(processed_query, limit)
            
            # Cache results
            if use_cache and results:
                self._cache_result(query, context, strategy, limit, results)
            
            # Update metrics
            self._update_metrics(processed_query, results, start_time)
            
            return results
            
        except Exception as e:
            self.logger.error(f"Retrieval failed: {e}")
            return []
    
    async def _vector_only_retrieval(self, processed_query: ProcessedQuery, 
                                   limit: int) -> List[RetrievalResult]:
        """Vector-only retrieval"""
        if not self.vector_store or not processed_query.embedding:
            return []
        
        # Search vector store
        vector_results = await self.vector_store.similarity_search_by_vector(
            processed_query.embedding, limit, processed_query.filters
        )
        
        # Convert to RetrievalResult
        results = []
        for i, result in enumerate(vector_results):
            retrieval_result = RetrievalResult(
                document_id=result.document.id,
                content=result.document.content,
                metadata=result.document.metadata,
                vector_score=result.score,
                keyword_score=0.0,
                hybrid_score=result.score,
                final_score=result.score,
                rank=i + 1,
                relevance_explanation="Vector similarity match",
                snippet=self.ranking_engine._generate_snippet(result.document.content, processed_query),
                highlights=self.ranking_engine._generate_highlights(result.document.content, processed_query),
                context_match=0.0,
                freshness_score=1.0,
                authority_score=1.0
            )
            results.append(retrieval_result)
        
        return results
    
    async def _keyword_only_retrieval(self, processed_query: ProcessedQuery, 
                                    limit: int) -> List[RetrievalResult]:
        """Keyword-only retrieval"""
        # Search keyword engine
        keyword_results = await self.keyword_engine.search(processed_query.processed_query, limit)
        
        # Convert to RetrievalResult
        results = []
        for i, (doc_id, score, metadata) in enumerate(keyword_results):
            # Get document content from vector store if available
            content = ""
            doc_metadata = metadata
            
            if self.vector_store:
                doc = await self.vector_store.get_document(doc_id)
                if doc:
                    content = doc.content
                    doc_metadata = doc.metadata
            
            retrieval_result = RetrievalResult(
                document_id=doc_id,
                content=content,
                metadata=doc_metadata,
                vector_score=0.0,
                keyword_score=score,
                hybrid_score=score,
                final_score=score,
                rank=i + 1,
                relevance_explanation="Keyword match",
                snippet=self.ranking_engine._generate_snippet(content, processed_query) if content else "",
                highlights=self.ranking_engine._generate_highlights(content, processed_query) if content else [],
                context_match=0.0,
                freshness_score=1.0,
                authority_score=1.0
            )
            results.append(retrieval_result)
        
        return results
    
    async def _hybrid_retrieval(self, processed_query: ProcessedQuery, 
                              limit: int) -> List[RetrievalResult]:
        """Hybrid retrieval combining vector and keyword search"""
        # Get vector results
        vector_results = []
        if self.vector_store and processed_query.embedding:
            vector_results = await self.vector_store.similarity_search_by_vector(
                processed_query.embedding, limit * 2, processed_query.filters
            )
        
        # Get keyword results
        keyword_results = await self.keyword_engine.search(
            processed_query.processed_query, limit * 2
        )
        
        # Rank and combine results
        results = await self.ranking_engine.rank_results(
            vector_results, keyword_results, processed_query, RankingMethod.HYBRID_SCORE
        )
        
        return results[:limit]
    
    async def _semantic_retrieval(self, processed_query: ProcessedQuery, 
                                limit: int) -> List[RetrievalResult]:
        """Semantic retrieval with query expansion"""
        if not self.vector_store or not processed_query.embedding:
            return await self._keyword_only_retrieval(processed_query, limit)
        
        # Expand query with related terms
        expanded_queries = [processed_query.processed_query]
        expanded_queries.extend(processed_query.expanded_terms)
        
        all_results = []
        
        # Search with expanded queries
        for query_text in expanded_queries[:3]:  # Limit to avoid too many queries
            if query_text != processed_query.processed_query:
                # Generate embedding for expanded query
                expanded_embedding = await self.vector_store.embedding_generator.generate_embedding(query_text)
                
                # Search with expanded embedding
                expanded_results = await self.vector_store.similarity_search_by_vector(
                    expanded_embedding, limit, processed_query.filters
                )
                
                all_results.extend(expanded_results)
        
        # Add original results
        original_results = await self.vector_store.similarity_search_by_vector(
            processed_query.embedding, limit, processed_query.filters
        )
        all_results.extend(original_results)
        
        # Remove duplicates and rank
        unique_results = {}
        for result in all_results:
            if result.document.id not in unique_results:
                unique_results[result.document.id] = result
        
        # Convert to RetrievalResult and rank
        results = await self.ranking_engine.rank_results(
            list(unique_results.values()), [], processed_query, RankingMethod.SIMILARITY
        )
        
        return results[:limit]
    
    async def _contextual_retrieval(self, processed_query: ProcessedQuery, 
                                  limit: int) -> List[RetrievalResult]:
        """Context-aware retrieval"""
        # Start with hybrid retrieval
        results = await self._hybrid_retrieval(processed_query, limit * 2)
        
        # Apply contextual re-ranking
        if processed_query.context.conversation_history:
            # Boost results that relate to conversation history
            for result in results:
                context_boost = 0.0
                
                for msg in processed_query.context.conversation_history[-3:]:
                    # Simple overlap check
                    msg_words = set(msg.lower().split())
                    content_words = set(result.content.lower().split())
                    overlap = len(msg_words.intersection(content_words))
                    
                    if overlap > 0:
                        context_boost += overlap / len(msg_words.union(content_words))
                
                # Apply boost
                result.final_score *= (1.0 + context_boost)
                result.context_match = context_boost
        
        # Re-sort by final score
        results.sort(key=lambda x: x.final_score, reverse=True)
        
        # Update ranks
        for i, result in enumerate(results):
            result.rank = i + 1
        
        return results[:limit]
    
    async def _adaptive_retrieval(self, processed_query: ProcessedQuery, 
                                limit: int) -> List[RetrievalResult]:
        """Adaptive retrieval that chooses strategy based on query"""
        # Choose strategy based on query characteristics
        if len(processed_query.keywords) <= 2 and processed_query.embedding:
            # Short queries work better with vector search
            strategy = RetrievalStrategy.VECTOR_ONLY
        elif processed_query.query_type in [QueryType.FACTUAL, QueryType.PROCEDURAL]:
            # Factual queries benefit from keyword search
            strategy = RetrievalStrategy.HYBRID
        elif processed_query.context.conversation_history:
            # Conversational queries need context
            strategy = RetrievalStrategy.CONTEXTUAL
        else:
            # Default to hybrid
            strategy = RetrievalStrategy.HYBRID
        
        # Execute chosen strategy
        if strategy == RetrievalStrategy.VECTOR_ONLY:
            return await self._vector_only_retrieval(processed_query, limit)
        elif strategy == RetrievalStrategy.CONTEXTUAL:
            return await self._contextual_retrieval(processed_query, limit)
        else:
            return await self._hybrid_retrieval(processed_query, limit)
    
    def _get_cached_result(self, query: str, context: Optional[QueryContext], 
                          strategy: RetrievalStrategy, limit: int) -> Optional[List[RetrievalResult]]:
        """Get cached result if available"""
        try:
            with self.cache_lock:
                cache_key = self._generate_cache_key(query, context, strategy, limit)
                
                if cache_key in self.query_cache:
                    cached_data = self.query_cache[cache_key]
                    
                    # Check if cache is still valid
                    if datetime.now() - cached_data['timestamp'] < timedelta(seconds=self.cache_ttl):
                        return cached_data['results']
                    else:
                        # Remove expired cache
                        del self.query_cache[cache_key]
                
                return None
                
        except Exception as e:
            self.logger.error(f"Cache retrieval error: {e}")
            return None
    
    def _cache_result(self, query: str, context: Optional[QueryContext], 
                     strategy: RetrievalStrategy, limit: int, 
                     results: List[RetrievalResult]) -> None:
        """Cache query results"""
        try:
            with self.cache_lock:
                cache_key = self._generate_cache_key(query, context, strategy, limit)
                
                self.query_cache[cache_key] = {
                    'results': results,
                    'timestamp': datetime.now()
                }
                
                # Limit cache size
                if len(self.query_cache) > 1000:
                    # Remove oldest entries
                    oldest_keys = sorted(
                        self.query_cache.keys(),
                        key=lambda k: self.query_cache[k]['timestamp']
                    )[:100]
                    
                    for key in oldest_keys:
                        del self.query_cache[key]
                        
        except Exception as e:
            self.logger.error(f"Cache storage error: {e}")
    
    def _generate_cache_key(self, query: str, context: Optional[QueryContext], 
                           strategy: RetrievalStrategy, limit: int) -> str:
        """Generate cache key for query"""
        key_data = {
            'query': query,
            'strategy': strategy.value,
            'limit': limit
        }
        
        if context:
            key_data.update({
                'user_id': context.user_id,
                'session_id': context.session_id,
                'domain': context.domain,
                'intent': context.intent
            })
        
        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def _update_metrics(self, processed_query: ProcessedQuery, 
                       results: List[RetrievalResult], start_time: datetime) -> None:
        """Update retrieval metrics"""
        try:
            # Update basic metrics
            self.metrics.query_count += 1
            
            # Update response time
            response_time = (datetime.now() - start_time).total_seconds()
            self.metrics.avg_response_time = (
                (self.metrics.avg_response_time * (self.metrics.query_count - 1) + response_time) /
                self.metrics.query_count
            )
            
            # Update query type distribution
            self.metrics.query_types[processed_query.query_type] += 1
            
            # Update cache hit rate (if not already updated)
            if self.metrics.query_count > 1:
                self.metrics.cache_hit_rate = (
                    self.metrics.cache_hit_rate * (self.metrics.query_count - 1)
                ) / self.metrics.query_count
            
        except Exception as e:
            self.logger.error(f"Metrics update error: {e}")
    
    async def index_documents_for_keyword_search(self, documents: List[Dict[str, Any]]) -> None:
        """Index documents for keyword search"""
        await self.keyword_engine.index_documents(documents)
    
    def get_metrics(self) -> RetrievalMetrics:
        """Get retrieval metrics"""
        return self.metrics
    
    def clear_cache(self) -> None:
        """Clear query cache"""
        with self.cache_lock:
            self.query_cache.clear()
    
    async def shutdown(self) -> None:
        """Shutdown retrieval engine"""
        try:
            self.clear_cache()
            self.logger.info("Retrieval Engine shutdown completed")
        except Exception as e:
            self.logger.error(f"Error during Retrieval Engine shutdown: {e}")

# Import numpy for calculations
try:
    import numpy as np
except ImportError:
    # Fallback implementations
    class np:
        @staticmethod
        def exp(x):
            import math
            return math.exp(x)
        
        @staticmethod
        def log10(x):
            import math
            return math.log10(x)
        
        @staticmethod
        def array(x):
            return x
        
        @staticmethod
        def dot(a, b):
            return sum(x * y for x, y in zip(a, b))
        
        class linalg:
            @staticmethod
            def norm(x):
                return sum(xi ** 2 for xi in x) ** 0.5