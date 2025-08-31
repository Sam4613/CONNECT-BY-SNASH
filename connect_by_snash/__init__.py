__version__ = "1.0.0"
__author__ = "Snash.World Development Team"
__description__ = "Advanced AI orchestration framework exceeding LangChain capabilities"

# Core framework imports
from .core import (
    OrchestrationEngine,
    WorkflowManager,
    AgentManager,
    StateManager
)

from .security import (
    SnashGuard,
    SecurityProtocols,
    EncryptionManager
)

from .rag import (
    RAGEngine,
    ContextMemory,
    KnowledgeBase
)

__all__ = [
    "OrchestrationEngine",
    "WorkflowManager", 
    "AgentManager",
    "StateManager",
    "SnashGuard",
    "SecurityProtocols",
    "EncryptionManager",
    "RAGEngine",
    "ContextMemory",
    "KnowledgeBase"
]