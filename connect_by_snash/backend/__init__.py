# Connect by Snash - Backend Module
# Advanced AI Orchestration Framework Backend

"""
Connect by Snash Backend Module

This module provides the backend infrastructure for the Connect by Snash
AI orchestration framework, including:

- Multi-agent orchestration and coordination
- Workflow execution engine
- API gateway and routing
- Database management and ORM
- External service integrations
- Real-time communication
- Performance monitoring
- Scalable deployment support

The backend is designed to be:
- High-performance and scalable
- Secure by design with Snash.World protocols
- Modular and extensible
- Cloud-native and container-ready
- Enterprise-grade with comprehensive monitoring
"""

import logging
import os
from typing import Dict, Any, Optional

# Version information
__version__ = "1.0.0"
__author__ = "Snash.World Development Team"
__license__ = "Proprietary"

# Backend components
from .api import APIGateway, APIRouter, APIMiddleware
from .agents import AgentOrchestrator, AgentRegistry, AgentCommunication
from .database import DatabaseManager, ModelRegistry, QueryEngine
from .services import ServiceManager, ServiceRegistry, ServiceDiscovery
from .workflow import WorkflowEngine, WorkflowScheduler, WorkflowMonitor
from .integrations import IntegrationManager, IntegrationClient
from .monitoring import PerformanceMonitor, MetricsCollector, AlertManager
from .deployment import DeploymentManager, KubernetesManager, ContainerManager
from .security.manager import SecurityManager

# Initialize logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

class BackendConfig:
    """Backend configuration management"""
    
    def __init__(self):
        self.config = {
            # Server configuration
            "host": os.getenv("BACKEND_HOST", "localhost"),
            "port": int(os.getenv("BACKEND_PORT", "8000")),
            "workers": int(os.getenv("BACKEND_WORKERS", "4")),
            "debug": os.getenv("BACKEND_DEBUG", "false").lower() == "true",
            
            # Database configuration
            "database_url": os.getenv("DATABASE_URL", "sqlite:///connect_by_snash.db"),
            "database_pool_size": int(os.getenv("DATABASE_POOL_SIZE", "10")),
            "database_timeout": int(os.getenv("DATABASE_TIMEOUT", "30")),
            
            # Security configuration
            "security_enabled": os.getenv("SECURITY_ENABLED", "true").lower() == "true",
            "encryption_key": os.getenv("ENCRYPTION_KEY"),
            "jwt_secret": os.getenv("JWT_SECRET"),
            "cors_origins": os.getenv("CORS_ORIGINS", "*").split(","),
            
            # Agent configuration
            "max_agents": int(os.getenv("MAX_AGENTS", "100")),
            "agent_timeout": int(os.getenv("AGENT_TIMEOUT", "300")),
            "agent_memory_limit": int(os.getenv("AGENT_MEMORY_LIMIT", "1024")),
            
            # Workflow configuration
            "max_workflows": int(os.getenv("MAX_WORKFLOWS", "1000")),
            "workflow_timeout": int(os.getenv("WORKFLOW_TIMEOUT", "3600")),
            "workflow_retry_limit": int(os.getenv("WORKFLOW_RETRY_LIMIT", "3")),
            
            # Performance configuration
            "cache_enabled": os.getenv("CACHE_ENABLED", "true").lower() == "true",
            "cache_ttl": int(os.getenv("CACHE_TTL", "3600")),
            "rate_limit_enabled": os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true",
            "rate_limit_requests": int(os.getenv("RATE_LIMIT_REQUESTS", "1000")),
            "rate_limit_window": int(os.getenv("RATE_LIMIT_WINDOW", "3600")),
            
            # Monitoring configuration
            "monitoring_enabled": os.getenv("MONITORING_ENABLED", "true").lower() == "true",
            "metrics_port": int(os.getenv("METRICS_PORT", "9090")),
            "health_check_interval": int(os.getenv("HEALTH_CHECK_INTERVAL", "30")),
            
            # Integration configuration
            "external_apis_enabled": os.getenv("EXTERNAL_APIS_ENABLED", "true").lower() == "true",
            "api_timeout": int(os.getenv("API_TIMEOUT", "30")),
            "api_retry_limit": int(os.getenv("API_RETRY_LIMIT", "3")),
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set configuration value"""
        self.config[key] = value
    
    def update(self, config: Dict[str, Any]):
        """Update configuration"""
        self.config.update(config)

class BackendApplication:
    """Main backend application class"""
    
    def __init__(self, config: Optional[BackendConfig] = None):
        self.config = config or BackendConfig()
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.api_gateway: Optional[APIGateway] = None
        self.agent_orchestrator: Optional[AgentOrchestrator] = None
        self.database_manager: Optional[DatabaseManager] = None
        self.service_manager: Optional[ServiceManager] = None
        self.workflow_engine: Optional[WorkflowEngine] = None
        self.integration_manager: Optional[IntegrationManager] = None
        self.performance_monitor: Optional[PerformanceMonitor] = None
        self.deployment_manager: Optional[DeploymentManager] = None
        
        self.logger.info("Backend application initialized")
    
    async def initialize(self):
        """Initialize all backend components"""
        
        try:
            self.logger.info("Initializing backend components")
            
            # Initialize database
            self.database_manager = DatabaseManager(self.config)
            await self.database_manager.initialize()
            
            # Initialize service manager
            self.service_manager = ServiceManager(self.config)
            await self.service_manager.initialize()
            
            # Initialize agent orchestrator
            self.agent_orchestrator = AgentOrchestrator(self.config)
            await self.agent_orchestrator.initialize()
            
            # Initialize workflow engine
            self.workflow_engine = WorkflowEngine(self.config)
            await self.workflow_engine.initialize()
            
            # Initialize integration manager
            self.integration_manager = IntegrationManager(self.config)
            await self.integration_manager.initialize()
            
            # Initialize performance monitor
            self.performance_monitor = PerformanceMonitor(self.config)
            await self.performance_monitor.initialize()
            
            # Initialize deployment manager
            self.deployment_manager = DeploymentManager(self.config)
            await self.deployment_manager.initialize()
            
            # Initialize API gateway (last)
            self.api_gateway = APIGateway(self.config)
            await self.api_gateway.initialize(
                agent_orchestrator=self.agent_orchestrator,
                workflow_engine=self.workflow_engine,
                database_manager=self.database_manager,
                service_manager=self.service_manager,
                integration_manager=self.integration_manager
            )
            
            self.logger.info("Backend components initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize backend: {str(e)}")
            raise
    
    async def start(self):
        """Start the backend application"""
        
        try:
            self.logger.info("Starting backend application")
            
            # Start all components
            if self.performance_monitor:
                await self.performance_monitor.start()
            
            if self.database_manager:
                await self.database_manager.start()
            
            if self.service_manager:
                await self.service_manager.start()
            
            if self.agent_orchestrator:
                await self.agent_orchestrator.start()
            
            if self.workflow_engine:
                await self.workflow_engine.start()
            
            if self.integration_manager:
                await self.integration_manager.start()
            
            if self.deployment_manager:
                await self.deployment_manager.start()
            
            # Start API gateway (last)
            if self.api_gateway:
                await self.api_gateway.start()
            
            self.logger.info(
                f"Backend application started on {self.config.get('host')}:{self.config.get('port')}"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to start backend: {str(e)}")
            raise
    
    async def stop(self):
        """Stop the backend application"""
        
        try:
            self.logger.info("Stopping backend application")
            
            # Stop components in reverse order
            if self.api_gateway:
                await self.api_gateway.stop()
            
            if self.deployment_manager:
                await self.deployment_manager.stop()
            
            if self.integration_manager:
                await self.integration_manager.stop()
            
            if self.workflow_engine:
                await self.workflow_engine.stop()
            
            if self.agent_orchestrator:
                await self.agent_orchestrator.stop()
            
            if self.service_manager:
                await self.service_manager.stop()
            
            if self.database_manager:
                await self.database_manager.stop()
            
            if self.performance_monitor:
                await self.performance_monitor.stop()
            
            self.logger.info("Backend application stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping backend: {str(e)}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get backend health status"""
        
        status = {
            "status": "healthy",
            "timestamp": None,
            "components": {}
        }
        
        try:
            from datetime import datetime
            status["timestamp"] = datetime.utcnow().isoformat()
            
            # Check component health
            components = {
                "api_gateway": self.api_gateway,
                "agent_orchestrator": self.agent_orchestrator,
                "database_manager": self.database_manager,
                "service_manager": self.service_manager,
                "workflow_engine": self.workflow_engine,
                "integration_manager": self.integration_manager,
                "performance_monitor": self.performance_monitor,
                "deployment_manager": self.deployment_manager
            }
            
            for name, component in components.items():
                if component and hasattr(component, 'get_health_status'):
                    status["components"][name] = component.get_health_status()
                else:
                    status["components"][name] = {
                        "status": "unknown" if component is None else "healthy"
                    }
            
            # Determine overall status
            component_statuses = [comp.get("status", "unknown") for comp in status["components"].values()]
            if "unhealthy" in component_statuses:
                status["status"] = "unhealthy"
            elif "degraded" in component_statuses:
                status["status"] = "degraded"
            
        except Exception as e:
            status["status"] = "error"
            status["error"] = str(e)
        
        return status

# Global backend instance
_backend_instance: Optional[BackendApplication] = None

def get_backend() -> Optional[BackendApplication]:
    """Get global backend instance"""
    return _backend_instance

def set_backend(backend: BackendApplication):
    """Set global backend instance"""
    global _backend_instance
    _backend_instance = backend

# Export main classes and functions
# Create alias for ConnectBySnashCore
ConnectBySnashCore = BackendApplication

__all__ = [
    "BackendConfig",
    "BackendApplication",
    "ConnectBySnashCore",
    "SecurityManager",
    "get_backend",
    "set_backend",
    "APIGateway",
    "AgentOrchestrator",
    "DatabaseManager",
    "ServiceManager",
    "WorkflowEngine",
    "IntegrationManager",
    "PerformanceMonitor",
    "DeploymentManager"
]

logger.info(f"Connect by Snash Backend v{__version__} loaded")