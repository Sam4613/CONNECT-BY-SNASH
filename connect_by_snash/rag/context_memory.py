# -*- coding: utf-8 -*-
"""
Connect by Snash - Context Memory

Advanced context memory system providing:
- Session-based conversation tracking
- Intelligent context retrieval
- Memory consolidation and summarization
- Cross-session knowledge transfer
- Temporal context awareness
- Memory optimization and pruning

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import uuid
import json
import pickle
import hashlib
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict, deque
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

class MemoryType(Enum):
    """Types of memory storage"""
    SHORT_TERM = "short_term"  # Current session
    LONG_TERM = "long_term"    # Persistent across sessions
    EPISODIC = "episodic"      # Specific events/interactions
    SEMANTIC = "semantic"      # General knowledge/facts
    WORKING = "working"        # Temporary processing memory

class ContextScope(Enum):
    """Context scope levels"""
    SESSION = "session"        # Single conversation session
    USER = "user"              # All sessions for a user
    GLOBAL = "global"          # System-wide context
    DOMAIN = "domain"          # Domain-specific context

@dataclass
class MemoryEntry:
    """Individual memory entry"""
    id: str
    session_id: str
    user_id: Optional[str]
    content: str
    memory_type: MemoryType
    importance: float  # 0.0 to 1.0
    access_count: int = 0
    last_accessed: datetime = field(default_factory=datetime.now)
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    tags: Set[str] = field(default_factory=set)

@dataclass
class ConversationTurn:
    """Single conversation turn"""
    id: str
    session_id: str
    user_query: str
    assistant_response: str
    context_used: List[str]
    sources: List[Dict[str, Any]]
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SessionSummary:
    """Session summary for long-term storage"""
    session_id: str
    user_id: Optional[str]
    start_time: datetime
    end_time: datetime
    turn_count: int
    key_topics: List[str]
    summary: str
    importance_score: float
    metadata: Dict[str, Any] = field(default_factory=dict)

class ContextMemory:
    """Advanced context memory management system"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Memory storage
        self.short_term_memory: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self.long_term_memory: Dict[str, List[MemoryEntry]] = defaultdict(list)
        self.episodic_memory: Dict[str, List[ConversationTurn]] = defaultdict(list)
        self.semantic_memory: Dict[str, Dict[str, Any]] = defaultdict(dict)
        self.working_memory: Dict[str, Any] = {}
        
        # Session management
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.session_summaries: Dict[str, SessionSummary] = {}
        
        # Memory configuration
        self.max_short_term_size = config.get("max_short_term_size", 100)
        self.max_long_term_size = config.get("max_long_term_size", 1000)
        self.memory_decay_rate = config.get("memory_decay_rate", 0.1)
        self.importance_threshold = config.get("importance_threshold", 0.3)
        
        # Persistence settings
        self.persistence_enabled = config.get("persistence_enabled", True)
        self.persistence_path = Path(config.get("persistence_path", "data/memory"))
        self.auto_save_interval = config.get("auto_save_interval", 300)  # 5 minutes
        
        # Context retrieval settings
        self.max_context_length = config.get("max_context_length", 4000)
        self.context_overlap = config.get("context_overlap", 200)
        self.relevance_threshold = config.get("relevance_threshold", 0.7)
        
        # Threading
        self.lock = threading.RLock()
        self.background_tasks = set()
        
        # Metrics
        self.metrics = {
            "total_memories": 0,
            "active_sessions": 0,
            "memory_retrievals": 0,
            "context_hits": 0,
            "consolidations_performed": 0
        }
        
        # Initialize persistence directory
        if self.persistence_enabled:
            self.persistence_path.mkdir(parents=True, exist_ok=True)
        
        self.logger.info("Context Memory initialized")
    
    async def initialize(self) -> None:
        """Initialize context memory system"""
        try:
            # Load persisted memory if available
            if self.persistence_enabled:
                await self._load_persistent_memory()
            
            # Start background tasks
            self._start_background_tasks()
            
            self.logger.info("Context Memory initialization completed")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Context Memory: {e}")
            raise
    
    async def add_interaction(self, session_id: str, user_query: str, 
                            assistant_response: str, sources: List[Dict[str, Any]],
                            user_id: Optional[str] = None) -> str:
        """Add new conversation interaction"""
        turn_id = str(uuid.uuid4())
        
        with self.lock:
            # Create conversation turn
            turn = ConversationTurn(
                id=turn_id,
                session_id=session_id,
                user_query=user_query,
                assistant_response=assistant_response,
                context_used=[],
                sources=sources
            )
            
            # Add to episodic memory
            self.episodic_memory[session_id].append(turn)
            
            # Add to short-term memory
            self.short_term_memory[session_id].append({
                "type": "interaction",
                "query": user_query,
                "response": assistant_response,
                "timestamp": datetime.now(),
                "turn_id": turn_id
            })
            
            # Update session info
            if session_id not in self.active_sessions:
                self.active_sessions[session_id] = {
                    "user_id": user_id,
                    "start_time": datetime.now(),
                    "turn_count": 0,
                    "topics": set()
                }
            
            self.active_sessions[session_id]["turn_count"] += 1
            self.active_sessions[session_id]["last_activity"] = datetime.now()
            
            # Extract and store important information
            await self._extract_and_store_knowledge(turn)
            
            # Update metrics
            self.metrics["total_memories"] += 1
            self.metrics["active_sessions"] = len(self.active_sessions)
            
            return turn_id
    
    async def get_relevant_context(self, session_id: str, query: str, 
                                 max_tokens: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve relevant context for a query"""
        max_tokens = max_tokens or self.max_context_length
        context = []
        
        with self.lock:
            # Get recent short-term memory
            recent_context = list(self.short_term_memory[session_id])[-10:]
            
            # Get relevant long-term memories
            relevant_memories = await self._search_long_term_memory(query, session_id)
            
            # Get relevant episodic memories
            relevant_episodes = await self._search_episodic_memory(query, session_id)
            
            # Combine and rank context
            all_context = {
                "recent": recent_context,
                "memories": relevant_memories,
                "episodes": relevant_episodes
            }
            
            # Select best context within token limit
            context = self._select_optimal_context(all_context, query, max_tokens)
            
            # Update metrics
            self.metrics["memory_retrievals"] += 1
            if context:
                self.metrics["context_hits"] += 1
            
            return context
    
    async def get_session_history(self, session_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        with self.lock:
            episodes = self.episodic_memory.get(session_id, [])
            return [
                {
                    "id": episode.id,
                    "query": episode.user_query,
                    "response": episode.assistant_response,
                    "timestamp": episode.timestamp.isoformat(),
                    "sources": episode.sources
                }
                for episode in episodes[-limit:]
            ]
    
    async def consolidate_session(self, session_id: str) -> Optional[SessionSummary]:
        """Consolidate session into long-term memory"""
        if session_id not in self.active_sessions:
            return None
        
        try:
            session_info = self.active_sessions[session_id]
            episodes = self.episodic_memory.get(session_id, [])
            
            if not episodes:
                return None
            
            # Generate session summary
            summary = await self._generate_session_summary(session_id, episodes)
            
            # Extract important memories for long-term storage
            important_memories = await self._extract_important_memories(episodes)
            
            # Store in long-term memory
            user_id = session_info.get("user_id")
            if user_id:
                self.long_term_memory[user_id].extend(important_memories)
            
            # Create session summary
            session_summary = SessionSummary(
                session_id=session_id,
                user_id=user_id,
                start_time=session_info["start_time"],
                end_time=datetime.now(),
                turn_count=len(episodes),
                key_topics=summary["topics"],
                summary=summary["text"],
                importance_score=summary["importance"]
            )
            
            self.session_summaries[session_id] = session_summary
            
            # Clean up short-term memory
            if len(self.short_term_memory[session_id]) > self.max_short_term_size:
                self.short_term_memory[session_id] = deque(
                    list(self.short_term_memory[session_id])[-self.max_short_term_size:],
                    maxlen=self.max_short_term_size
                )
            
            # Update metrics
            self.metrics["consolidations_performed"] += 1
            
            return session_summary
            
        except Exception as e:
            self.logger.error(f"Failed to consolidate session {session_id}: {e}")
            return None
    
    async def clear_session(self, session_id: str) -> bool:
        """Clear session memory"""
        try:
            with self.lock:
                # Remove from all memory stores
                if session_id in self.short_term_memory:
                    del self.short_term_memory[session_id]
                
                if session_id in self.episodic_memory:
                    del self.episodic_memory[session_id]
                
                if session_id in self.active_sessions:
                    del self.active_sessions[session_id]
                
                if session_id in self.session_summaries:
                    del self.session_summaries[session_id]
                
                # Update metrics
                self.metrics["active_sessions"] = len(self.active_sessions)
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to clear session {session_id}: {e}")
            return False
    
    async def add_semantic_knowledge(self, key: str, value: Any, 
                                   scope: ContextScope = ContextScope.GLOBAL,
                                   user_id: Optional[str] = None) -> bool:
        """Add semantic knowledge to memory"""
        try:
            scope_key = self._get_scope_key(scope, user_id)
            
            with self.lock:
                if scope_key not in self.semantic_memory:
                    self.semantic_memory[scope_key] = {}
                
                self.semantic_memory[scope_key][key] = {
                    "value": value,
                    "created_at": datetime.now(),
                    "access_count": 0,
                    "last_accessed": datetime.now()
                }
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to add semantic knowledge: {e}")
            return False
    
    async def get_semantic_knowledge(self, key: str, 
                                   scope: ContextScope = ContextScope.GLOBAL,
                                   user_id: Optional[str] = None) -> Optional[Any]:
        """Retrieve semantic knowledge"""
        scope_key = self._get_scope_key(scope, user_id)
        
        with self.lock:
            if scope_key in self.semantic_memory and key in self.semantic_memory[scope_key]:
                knowledge = self.semantic_memory[scope_key][key]
                knowledge["access_count"] += 1
                knowledge["last_accessed"] = datetime.now()
                return knowledge["value"]
            
            return None
    
    def get_memory_usage(self) -> Dict[str, Any]:
        """Get memory usage statistics"""
        with self.lock:
            return {
                "short_term_sessions": len(self.short_term_memory),
                "long_term_users": len(self.long_term_memory),
                "episodic_sessions": len(self.episodic_memory),
                "semantic_scopes": len(self.semantic_memory),
                "active_sessions": len(self.active_sessions),
                "session_summaries": len(self.session_summaries),
                "total_memories": sum(len(memories) for memories in self.long_term_memory.values()),
                "total_episodes": sum(len(episodes) for episodes in self.episodic_memory.values())
            }
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get context memory metrics"""
        return {**self.metrics, **self.get_memory_usage()}
    
    async def _extract_and_store_knowledge(self, turn: ConversationTurn) -> None:
        """Extract and store important knowledge from conversation turn"""
        # Simple keyword extraction (in production, would use NLP)
        important_phrases = self._extract_important_phrases(
            turn.user_query + " " + turn.assistant_response
        )
        
        # Store as semantic knowledge if important enough
        for phrase in important_phrases:
            if len(phrase) > 10:  # Simple importance filter
                await self.add_semantic_knowledge(
                    phrase,
                    {
                        "context": turn.assistant_response[:200],
                        "session_id": turn.session_id,
                        "timestamp": turn.timestamp
                    },
                    ContextScope.SESSION,
                    turn.session_id
                )
    
    async def _search_long_term_memory(self, query: str, session_id: str) -> List[Dict[str, Any]]:
        """Search long-term memory for relevant entries"""
        # Simple text matching (in production, would use embeddings)
        relevant_memories = []
        query_words = set(query.lower().split())
        
        # Get user_id from session
        user_id = self.active_sessions.get(session_id, {}).get("user_id")
        if not user_id:
            return relevant_memories
        
        for memory in self.long_term_memory.get(user_id, []):
            memory_words = set(memory.content.lower().split())
            overlap = len(query_words.intersection(memory_words))
            
            if overlap > 0:
                relevance = overlap / len(query_words)
                if relevance >= self.relevance_threshold:
                    relevant_memories.append({
                        "content": memory.content,
                        "relevance": relevance,
                        "importance": memory.importance,
                        "type": "long_term",
                        "created_at": memory.created_at.isoformat()
                    })
        
        # Sort by relevance and importance
        relevant_memories.sort(key=lambda x: x["relevance"] * x["importance"], reverse=True)
        return relevant_memories[:5]
    
    async def _search_episodic_memory(self, query: str, session_id: str) -> List[Dict[str, Any]]:
        """Search episodic memory for relevant conversations"""
        relevant_episodes = []
        query_words = set(query.lower().split())
        
        for episode in self.episodic_memory.get(session_id, []):
            episode_text = episode.user_query + " " + episode.assistant_response
            episode_words = set(episode_text.lower().split())
            overlap = len(query_words.intersection(episode_words))
            
            if overlap > 0:
                relevance = overlap / len(query_words)
                if relevance >= self.relevance_threshold:
                    relevant_episodes.append({
                        "query": episode.user_query,
                        "response": episode.assistant_response[:200],
                        "relevance": relevance,
                        "type": "episodic",
                        "timestamp": episode.timestamp.isoformat()
                    })
        
        # Sort by relevance and recency
        relevant_episodes.sort(key=lambda x: x["relevance"], reverse=True)
        return relevant_episodes[:3]
    
    def _select_optimal_context(self, all_context: Dict[str, List], 
                              query: str, max_tokens: int) -> List[Dict[str, Any]]:
        """Select optimal context within token limits"""
        selected_context = []
        current_tokens = 0
        
        # Prioritize recent context
        for item in all_context["recent"][-5:]:
            item_tokens = len(str(item).split())
            if current_tokens + item_tokens <= max_tokens:
                selected_context.append(item)
                current_tokens += item_tokens
        
        # Add relevant memories
        for item in all_context["memories"][:3]:
            item_tokens = len(str(item).split())
            if current_tokens + item_tokens <= max_tokens:
                selected_context.append(item)
                current_tokens += item_tokens
        
        # Add relevant episodes
        for item in all_context["episodes"][:2]:
            item_tokens = len(str(item).split())
            if current_tokens + item_tokens <= max_tokens:
                selected_context.append(item)
                current_tokens += item_tokens
        
        return selected_context
    
    async def _generate_session_summary(self, session_id: str, 
                                      episodes: List[ConversationTurn]) -> Dict[str, Any]:
        """Generate summary of conversation session"""
        # Simple summarization (in production, would use LLM)
        topics = set()
        total_length = 0
        
        for episode in episodes:
            # Extract topics (simple keyword extraction)
            words = episode.user_query.lower().split()
            topics.update([word for word in words if len(word) > 4])
            total_length += len(episode.user_query) + len(episode.assistant_response)
        
        importance = min(1.0, len(episodes) / 10.0)  # More turns = more important
        
        return {
            "topics": list(topics)[:10],
            "text": f"Conversation with {len(episodes)} turns covering topics: {', '.join(list(topics)[:5])}",
            "importance": importance
        }
    
    async def _extract_important_memories(self, episodes: List[ConversationTurn]) -> List[MemoryEntry]:
        """Extract important memories from episodes"""
        important_memories = []
        
        for episode in episodes:
            # Simple importance scoring
            importance = len(episode.sources) * 0.1 + len(episode.assistant_response) / 1000
            importance = min(1.0, importance)
            
            if importance >= self.importance_threshold:
                memory = MemoryEntry(
                    id=str(uuid.uuid4()),
                    session_id=episode.session_id,
                    user_id=None,  # Will be set by caller
                    content=f"Q: {episode.user_query} A: {episode.assistant_response[:500]}",
                    memory_type=MemoryType.LONG_TERM,
                    importance=importance,
                    metadata={
                        "original_turn_id": episode.id,
                        "sources_count": len(episode.sources)
                    }
                )
                important_memories.append(memory)
        
        return important_memories
    
    def _extract_important_phrases(self, text: str) -> List[str]:
        """Extract important phrases from text"""
        # Simple phrase extraction (in production, would use NLP)
        sentences = text.split('.')
        phrases = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 20 and len(sentence) < 200:
                phrases.append(sentence)
        
        return phrases
    
    def _get_scope_key(self, scope: ContextScope, user_id: Optional[str]) -> str:
        """Generate scope key for semantic memory"""
        if scope == ContextScope.USER and user_id:
            return f"user:{user_id}"
        elif scope == ContextScope.DOMAIN:
            return "domain:default"
        else:
            return "global"
    
    def _start_background_tasks(self) -> None:
        """Start background maintenance tasks"""
        # Memory consolidation task
        task = asyncio.create_task(self._memory_maintenance_loop())
        self.background_tasks.add(task)
        task.add_done_callback(self.background_tasks.discard)
        
        # Auto-save task
        if self.persistence_enabled:
            task = asyncio.create_task(self._auto_save_loop())
            self.background_tasks.add(task)
            task.add_done_callback(self.background_tasks.discard)
    
    async def _memory_maintenance_loop(self) -> None:
        """Background memory maintenance"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Decay old memories
                await self._decay_memories()
                
                # Consolidate inactive sessions
                await self._consolidate_inactive_sessions()
                
                # Prune excessive memories
                await self._prune_memories()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Memory maintenance error: {e}")
    
    async def _auto_save_loop(self) -> None:
        """Background auto-save"""
        while True:
            try:
                await asyncio.sleep(self.auto_save_interval)
                await self._save_persistent_memory()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Auto-save error: {e}")
    
    async def _decay_memories(self) -> None:
        """Apply decay to old memories"""
        current_time = datetime.now()
        
        with self.lock:
            for user_id, memories in self.long_term_memory.items():
                for memory in memories:
                    age_days = (current_time - memory.created_at).days
                    if age_days > 0:
                        decay_factor = (1 - self.memory_decay_rate) ** age_days
                        memory.importance *= decay_factor
    
    async def _consolidate_inactive_sessions(self) -> None:
        """Consolidate sessions that have been inactive"""
        current_time = datetime.now()
        inactive_threshold = timedelta(hours=1)
        
        inactive_sessions = []
        for session_id, session_info in self.active_sessions.items():
            last_activity = session_info.get("last_activity", session_info["start_time"])
            if current_time - last_activity > inactive_threshold:
                inactive_sessions.append(session_id)
        
        for session_id in inactive_sessions:
            await self.consolidate_session(session_id)
    
    async def _prune_memories(self) -> None:
        """Remove low-importance memories to free space"""
        with self.lock:
            for user_id, memories in self.long_term_memory.items():
                if len(memories) > self.max_long_term_size:
                    # Sort by importance and keep only the most important
                    memories.sort(key=lambda m: m.importance, reverse=True)
                    self.long_term_memory[user_id] = memories[:self.max_long_term_size]
    
    async def _save_persistent_memory(self) -> None:
        """Save memory to persistent storage"""
        try:
            # Save long-term memory
            memory_file = self.persistence_path / "long_term_memory.pkl"
            with open(memory_file, 'wb') as f:
                pickle.dump(dict(self.long_term_memory), f)
            
            # Save session summaries
            summaries_file = self.persistence_path / "session_summaries.pkl"
            with open(summaries_file, 'wb') as f:
                pickle.dump(self.session_summaries, f)
            
            # Save semantic memory
            semantic_file = self.persistence_path / "semantic_memory.pkl"
            with open(semantic_file, 'wb') as f:
                pickle.dump(dict(self.semantic_memory), f)
            
            self.logger.debug("Memory saved to persistent storage")
            
        except Exception as e:
            self.logger.error(f"Failed to save persistent memory: {e}")
    
    async def _load_persistent_memory(self) -> None:
        """Load memory from persistent storage"""
        try:
            # Load long-term memory
            memory_file = self.persistence_path / "long_term_memory.pkl"
            if memory_file.exists():
                with open(memory_file, 'rb') as f:
                    loaded_memory = pickle.load(f)
                    self.long_term_memory.update(loaded_memory)
            
            # Load session summaries
            summaries_file = self.persistence_path / "session_summaries.pkl"
            if summaries_file.exists():
                with open(summaries_file, 'rb') as f:
                    self.session_summaries.update(pickle.load(f))
            
            # Load semantic memory
            semantic_file = self.persistence_path / "semantic_memory.pkl"
            if semantic_file.exists():
                with open(semantic_file, 'rb') as f:
                    loaded_semantic = pickle.load(f)
                    self.semantic_memory.update(loaded_semantic)
            
            self.logger.info("Memory loaded from persistent storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load persistent memory: {e}")
    
    async def shutdown(self) -> None:
        """Shutdown context memory and save state"""
        try:
            # Cancel background tasks
            for task in self.background_tasks:
                task.cancel()
            
            # Wait for tasks to complete
            if self.background_tasks:
                await asyncio.gather(*self.background_tasks, return_exceptions=True)
            
            # Save final state
            if self.persistence_enabled:
                await self._save_persistent_memory()
            
            self.logger.info("Context Memory shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during Context Memory shutdown: {e}")