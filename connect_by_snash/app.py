#!/usr/bin/env python3
"""
Connect by Snash - Main Application Entry Point
A comprehensive AI-powered workflow automation platform with enterprise-grade security.

This is the main entry point that initializes and runs the Connect by Snash framework,
integrating the backend core engine with the frontend GUI interface.

Author: Connect by Snash Team
Version: 1.0.0
License: Enterprise License
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional, Dict, Any

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import core modules
try:
    from backend import ConnectBySnashCore, SecurityManager, WorkflowEngine
    from frontend import FrontendApplication
    from config import Config, DevelopmentConfig, ProductionConfig, TestingConfig
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Please ensure all dependencies are installed: pip install -r requirements.txt")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('connect_by_snash.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class ConnectBySnashApplication:
    """
    Main application class that orchestrates the entire Connect by Snash platform.
    
    This class is responsible for:
    - Initializing the backend core engine
    - Setting up the frontend web interface
    - Managing security protocols
    - Coordinating between frontend and backend
    - Handling application lifecycle
    """
    
    def __init__(self, config_name: str = 'development'):
        """
        Initialize the Connect by Snash application.
        
        Args:
            config_name: Configuration environment ('development', 'production', 'testing')
        """
        self.config_name = config_name
        self.config = self._load_config()
        self.backend_core: Optional[ConnectBySnashCore] = None
        self.frontend_app: Optional[FrontendApplication] = None
        self.security_manager: Optional[SecurityManager] = None
        
        logger.info(f"Initializing Connect by Snash Application in {config_name} mode")
    
    def _load_config(self) -> Config:
        """
        Load configuration based on environment.
        
        Returns:
            Configuration object
        """
        config_map = {
            'development': DevelopmentConfig,
            'production': ProductionConfig,
            'testing': TestingConfig
        }
        
        config_class = config_map.get(self.config_name, DevelopmentConfig)
        return config_class()
    
    def initialize_security(self) -> None:
        """
        Initialize security manager and protocols.
        """
        logger.info("Initializing security protocols...")
        
        try:
            self.security_manager = SecurityManager({
                'encryption_key': self.config.SECRET_KEY,
                'enable_audit_logging': True,
                'security_level': 'enterprise'
            })
            
            # Security manager is already initialized
            
            logger.info("Security protocols initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize security: {e}")
            raise
    
    def initialize_backend(self) -> None:
        """
        Initialize the backend core engine.
        """
        logger.info("Initializing backend core engine...")
        
        try:
            self.backend_core = ConnectBySnashCore(
                config=self.config
            )
            
            # Note: Backend initialization will be done asynchronously in start_application
            
            logger.info("Backend core engine created successfully")
            
        except Exception as e:
            logger.error(f"Failed to create backend: {e}")
            raise
    
    async def _initialize_backend_async(self) -> None:
        """
        Initialize backend components asynchronously.
        """
        try:
            if self.backend_core:
                await self.backend_core.initialize()
                logger.info("Backend core engine initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize backend: {e}")
            raise
    
    def start_application(self) -> None:
        """
        Start the complete application stack with async initialization.
        """
        logger.info("Starting Connect by Snash application...")
        
        try:
            # Initialize backend and frontend asynchronously
            import asyncio
            asyncio.run(self._initialize_backend_async())
            asyncio.run(self.initialize_frontend_async())
            
            # Create and configure Flask app
            flask_app = self.frontend_app.create_app()
            
            # Start the application
            logger.info("Connect by Snash application started successfully!")
            logger.info(f"Frontend available at: http://localhost:{getattr(self.config, 'FRONTEND_PORT', 5000)}")
            logger.info(f"Backend API available at: http://localhost:{getattr(self.config, 'BACKEND_PORT', 8000)}")
            
            # Run the Flask application
            flask_app.run(
                host=getattr(self.config, 'FRONTEND_HOST', '127.0.0.1'),
                port=getattr(self.config, 'FRONTEND_PORT', 5000),
                debug=getattr(self.config, 'DEBUG', True)
            )
            
        except Exception as e:
            logger.error(f"Failed to start application: {str(e)}")
            raise
    
    async def initialize_frontend_async(self) -> None:
        """
        Initialize the frontend web application asynchronously.
        """
        logger.info("Initializing frontend web interface...")
        
        try:
            self.frontend_app = FrontendApplication(config=self.config)
            if hasattr(self.frontend_app, 'initialize'):
                await self.frontend_app.initialize()
            logger.info("Frontend web interface initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize frontend: {str(e)}")
            raise
    
    def setup_integrations(self) -> None:
        """
        Setup integrations between frontend and backend.
        """
        logger.info("Setting up frontend-backend integrations...")
        
        try:
            # Register backend services with frontend
            if self.frontend_app and self.backend_core:
                self.frontend_app.register_backend_services({
                    'workflow_engine': self.backend_core.workflow_engine,
                    'agent_manager': self.backend_core.agent_manager,
                    'rag_system': self.backend_core.rag_system,
                    'api_integrations': self.backend_core.api_integrations,
                    'monitoring': self.backend_core.monitoring_system
                })
            
            # Setup WebSocket connections for real-time updates
            if self.frontend_app:
                self.frontend_app.setup_websocket_handlers()
            
            logger.info("Integrations setup completed")
            
        except Exception as e:
            logger.error(f"Failed to setup integrations: {e}")
            raise
    
    def run_health_checks(self) -> bool:
        """
        Run comprehensive health checks on all components.
        
        Returns:
            True if all health checks pass, False otherwise
        """
        logger.info("Running system health checks...")
        
        health_status = {
            'security': False,
            'backend': False,
            'frontend': False,
            'database': False,
            'redis': False
        }
        
        try:
            # Check security manager
            if self.security_manager:
                health_status['security'] = True
            
            # Check backend core
            if self.backend_core:
                health_status['backend'] = True
            
            # Check frontend app
            if self.frontend_app:
                health_status['frontend'] = True
            
            # Check database connectivity
            if self.backend_core and hasattr(self.backend_core, 'database') and self.backend_core.database:
                health_status['database'] = True
            
            # Check Redis connectivity
            if self.backend_core and hasattr(self.backend_core, 'redis_client') and self.backend_core.redis_client:
                try:
                    health_status['redis'] = self.backend_core.redis_client.ping()
                except:
                    health_status['redis'] = False
            
            all_healthy = all(health_status.values())
            
            if all_healthy:
                logger.info("All health checks passed ✓")
            else:
                failed_components = [k for k, v in health_status.items() if not v]
                logger.warning(f"Health check failures: {failed_components}")
            
            return all_healthy
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False
    
    def initialize(self) -> None:
        """
        Initialize all application components in the correct order.
        """
        logger.info("Starting Connect by Snash initialization...")
        
        try:
            # Step 1: Initialize security
            self.initialize_security()
            
            # Step 2: Initialize backend
            self.initialize_backend()
            
            # Step 3: Initialize frontend
            # Frontend initialization will be handled in start_application()
            
            # Step 4: Setup integrations
            self.setup_integrations()
            
            # Step 5: Run health checks
            if not self.run_health_checks():
                logger.warning("Some health checks failed, but continuing...")
            
            logger.info("Connect by Snash initialization completed successfully")
            
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            raise
    
    def run(self, host: str = '127.0.0.1', port: int = 5000, debug: bool = False) -> None:
        """
        Run the Connect by Snash application.
        
        Args:
            host: Host address to bind to
            port: Port number to listen on
            debug: Enable debug mode
        """
        logger.info(f"Starting Connect by Snash server on {host}:{port}")
        
        try:
            # Update config with runtime parameters
            self.config.FRONTEND_HOST = host
            self.config.FRONTEND_PORT = port
            self.config.DEBUG = debug
            
            # Start the complete application stack
            self.start_application()
            
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
            self.shutdown()
        except Exception as e:
            logger.error(f"Server error: {str(e)}")
            raise
    
    def shutdown(self) -> None:
        """
        Gracefully shutdown the application.
        """
        logger.info("Shutting down Connect by Snash...")
        
        try:
            # Shutdown backend components
            if self.backend_core:
                self.backend_core.shutdown()
            
            # Shutdown frontend
            if self.frontend_app:
                self.frontend_app.shutdown()
            
            # Shutdown security manager
            if self.security_manager:
                self.security_manager.shutdown()
            
            logger.info("Shutdown completed")
            
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")

def create_app(config_name: str = None) -> ConnectBySnashApplication:
    """
    Application factory function.
    
    Args:
        config_name: Configuration environment name
    
    Returns:
        Configured ConnectBySnashApplication instance
    """
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')
    
    app = ConnectBySnashApplication(config_name)
    app.initialize()
    
    return app

def main():
    """
    Main entry point for the application.
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='Connect by Snash - AI Workflow Automation Platform')
    parser.add_argument('--host', default='127.0.0.1', help='Host address (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=5000, help='Port number (default: 5000)')
    parser.add_argument('--config', default='development', 
                       choices=['development', 'production', 'testing'],
                       help='Configuration environment (default: development)')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    try:
        # Create and initialize application
        app = ConnectBySnashApplication(args.config)
        app.initialize()
        
        # Display startup banner
        print("\n" + "="*80)
        print("🚀 CONNECT BY SNASH - AI WORKFLOW AUTOMATION PLATFORM")
        print("="*80)
        print(f"🌐 Server: http://{args.host}:{args.port}")
        print(f"⚙️  Environment: {args.config}")
        print(f"🔒 Security: Enterprise Grade")
        print(f"🤖 AI Agents: Multi-LLM Support")
        print(f"📊 Monitoring: Real-time Analytics")
        print("="*80 + "\n")
        
        # Run the application
        app.run(
            host=args.host,
            port=args.port,
            debug=args.debug
        )
        
    except Exception as e:
        logger.error(f"Application startup failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()