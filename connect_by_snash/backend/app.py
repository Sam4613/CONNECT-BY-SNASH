# -*- coding: utf-8 -*-
"""
Connect by Snash - Main Application

Enterprise-grade Flask application serving as the backbone for the
Connect by Snash platform. This application integrates all backend
components including:

- Multi-agent orchestration and workflow management
- Advanced security with snash.guard framework
- Real-time monitoring and metrics collection
- Comprehensive API endpoints with authentication
- WebSocket support for real-time communication
- Database management with connection pooling
- Deployment and infrastructure management
- Integration services for external APIs
- Notification system with multi-channel support

Author: Snash World Team
Version: 1.0.0
"""

import os
import sys
import logging
import signal
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from pathlib import Path

# Flask and extensions
from flask import Flask, request, jsonify, g
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.exceptions import HTTPException

# Configuration and environment
from dotenv import load_dotenv
import yaml

# Import our components
from .database.manager import get_database_manager
from .database.models import create_all_tables, drop_all_tables
from .security.manager import get_security_manager
from .monitoring.metrics import get_metrics_collector
from .workflow.engine import get_workflow_engine
from .agents.manager import get_agent_manager
from .services.auth_service import get_auth_service
from .services.workflow_service import get_workflow_service
from .services.notification_service import get_notification_service
from .services.integration_service import get_integration_service
from .deployment.manager import get_deployment_manager
from .api.routes import api_bp, socketio_bp

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/app.log', mode='a')
    ]
)

logger = logging.getLogger(__name__)

class ConnectBySnashApp:
    """
    Main application class for Connect by Snash platform.
    Handles initialization, configuration, and lifecycle management.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or 'config/app.yaml'
        self.config = self._load_config()
        
        # Flask app
        self.app = None
        self.socketio = None
        
        # Component managers
        self.db_manager = None
        self.security_manager = None
        self.metrics_collector = None
        self.workflow_engine = None
        self.agent_manager = None
        self.auth_service = None
        self.workflow_service = None
        self.notification_service = None
        self.integration_service = None
        self.deployment_manager = None
        
        # Application state
        self.is_initialized = False
        self.is_running = False
        self.shutdown_event = threading.Event()
        
        # Health check
        self.health_status = {
            'status': 'starting',
            'timestamp': datetime.utcnow().isoformat(),
            'components': {}
        }
    
    def _load_config(self) -> Dict[str, Any]:
        """Load application configuration"""
        
        # Default configuration
        default_config = {
            'app': {
                'name': 'Connect by Snash',
                'version': '1.0.0',
                'debug': os.getenv('FLASK_DEBUG', 'false').lower() == 'true',
                'host': os.getenv('FLASK_HOST', '0.0.0.0'),
                'port': int(os.getenv('FLASK_PORT', 8080)),
                'secret_key': os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production'),
                'max_content_length': 16 * 1024 * 1024  # 16MB
            },
            'database': {
                'url': os.getenv('DATABASE_URL', 'postgresql://user:password@localhost:5432/connect_by_snash'),
                'pool_size': int(os.getenv('DB_POOL_SIZE', 10)),
                'max_overflow': int(os.getenv('DB_MAX_OVERFLOW', 20)),
                'pool_timeout': int(os.getenv('DB_POOL_TIMEOUT', 30)),
                'pool_recycle': int(os.getenv('DB_POOL_RECYCLE', 3600))
            },
            'redis': {
                'url': os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
                'max_connections': int(os.getenv('REDIS_MAX_CONNECTIONS', 10))
            },
            'security': {
                'jwt_secret': os.getenv('JWT_SECRET', 'jwt-secret-key-change-in-production'),
                'jwt_expiry': int(os.getenv('JWT_EXPIRY', 3600)),
                'bcrypt_rounds': int(os.getenv('BCRYPT_ROUNDS', 12)),
                'rate_limit': os.getenv('RATE_LIMIT', '100 per hour'),
                'cors_origins': os.getenv('CORS_ORIGINS', '*').split(',')
            },
            'agents': {
                'openai_api_key': os.getenv('OPENAI_API_KEY'),
                'anthropic_api_key': os.getenv('ANTHROPIC_API_KEY'),
                'default_model': os.getenv('DEFAULT_AI_MODEL', 'gpt-4'),
                'max_concurrent_agents': int(os.getenv('MAX_CONCURRENT_AGENTS', 10))
            },
            'monitoring': {
                'metrics_retention_days': int(os.getenv('METRICS_RETENTION_DAYS', 30)),
                'enable_prometheus': os.getenv('ENABLE_PROMETHEUS', 'true').lower() == 'true',
                'prometheus_port': int(os.getenv('PROMETHEUS_PORT', 9090))
            },
            'notifications': {
                'smtp_host': os.getenv('SMTP_HOST'),
                'smtp_port': int(os.getenv('SMTP_PORT', 587)),
                'smtp_username': os.getenv('SMTP_USERNAME'),
                'smtp_password': os.getenv('SMTP_PASSWORD'),
                'twilio_account_sid': os.getenv('TWILIO_ACCOUNT_SID'),
                'twilio_auth_token': os.getenv('TWILIO_AUTH_TOKEN'),
                'slack_webhook_url': os.getenv('SLACK_WEBHOOK_URL')
            },
            'deployment': {
                'kubernetes': {
                    'enabled': os.getenv('KUBERNETES_ENABLED', 'true').lower() == 'true',
                    'namespace': os.getenv('KUBERNETES_NAMESPACE', 'connect-by-snash'),
                    'kubeconfig_path': os.getenv('KUBECONFIG_PATH')
                },
                'docker': {
                    'enabled': os.getenv('DOCKER_ENABLED', 'true').lower() == 'true'
                }
            }
        }
        
        # Load from file if exists
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    file_config = yaml.safe_load(f)
                    if file_config:
                        # Merge configurations (file config takes precedence)
                        self._deep_merge(default_config, file_config)
                        logger.info(f"Configuration loaded from {self.config_path}")
            except Exception as e:
                logger.warning(f"Failed to load config from {self.config_path}: {e}")
        
        return default_config
    
    def _deep_merge(self, base_dict: Dict, update_dict: Dict):
        """Deep merge two dictionaries"""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_merge(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def initialize(self) -> bool:
        """Initialize the application and all components"""
        
        if self.is_initialized:
            logger.warning("Application already initialized")
            return True
        
        try:
            logger.info("Initializing Connect by Snash application...")
            
            # Create logs directory
            os.makedirs('logs', exist_ok=True)
            
            # Initialize Flask app
            self._initialize_flask_app()
            
            # Initialize core components
            self._initialize_components()
            
            # Register routes and handlers
            self._register_routes()
            
            # Setup signal handlers
            self._setup_signal_handlers()
            
            # Validate initialization
            self._validate_initialization()
            
            self.is_initialized = True
            self.health_status['status'] = 'healthy'
            self.health_status['timestamp'] = datetime.utcnow().isoformat()
            
            logger.info("Application initialized successfully")
            return True
        
        except Exception as e:
            logger.error(f"Failed to initialize application: {e}")
            self.health_status['status'] = 'unhealthy'
            self.health_status['error'] = str(e)
            return False
    
    def _initialize_flask_app(self):
        """Initialize Flask application"""
        
        self.app = Flask(__name__)
        
        # Configuration
        self.app.config.update({
            'SECRET_KEY': self.config['app']['secret_key'],
            'MAX_CONTENT_LENGTH': self.config['app']['max_content_length'],
            'JSON_SORT_KEYS': False,
            'JSONIFY_PRETTYPRINT_REGULAR': True
        })
        
        # Proxy fix for production deployment
        self.app.wsgi_app = ProxyFix(self.app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
        
        # CORS
        CORS(self.app, origins=self.config['security']['cors_origins'])
        
        # Rate limiting
        limiter = Limiter(
            app=self.app,
            key_func=get_remote_address,
            default_limits=[self.config['security']['rate_limit']]
        )
        
        # SocketIO
        self.socketio = SocketIO(
            self.app,
            cors_allowed_origins=self.config['security']['cors_origins'],
            async_mode='threading'
        )
        
        # Request context processors
        @self.app.before_request
        def before_request():
            g.request_start_time = time.time()
            g.request_id = request.headers.get('X-Request-ID', 'unknown')
        
        @self.app.after_request
        def after_request(response):
            # Add security headers
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['X-Frame-Options'] = 'DENY'
            response.headers['X-XSS-Protection'] = '1; mode=block'
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
            
            # Log request
            duration = time.time() - g.get('request_start_time', time.time())
            logger.info(
                f"{request.method} {request.path} - {response.status_code} - "
                f"{duration:.3f}s - {request.remote_addr}"
            )
            
            return response
        
        # Error handlers
        @self.app.errorhandler(HTTPException)
        def handle_http_exception(e):
            return jsonify({
                'error': e.name,
                'message': e.description,
                'status_code': e.code
            }), e.code
        
        @self.app.errorhandler(Exception)
        def handle_exception(e):
            logger.error(f"Unhandled exception: {e}", exc_info=True)
            return jsonify({
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred'
            }), 500
        
        logger.info("Flask application initialized")
    
    def _initialize_components(self):
        """Initialize all application components"""
        
        # Database Manager
        try:
            self.db_manager = get_database_manager(self.config['database'])
            self.health_status['components']['database'] = 'healthy'
            logger.info("Database manager initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database manager: {e}")
            self.health_status['components']['database'] = f'unhealthy: {e}'
            raise
        
        # Security Manager
        try:
            self.security_manager = get_security_manager(self.config['security'])
            self.health_status['components']['security'] = 'healthy'
            logger.info("Security manager initialized")
        except Exception as e:
            logger.error(f"Failed to initialize security manager: {e}")
            self.health_status['components']['security'] = f'unhealthy: {e}'
            raise
        
        # Metrics Collector
        try:
            self.metrics_collector = get_metrics_collector(self.config['monitoring'])
            self.health_status['components']['metrics'] = 'healthy'
            logger.info("Metrics collector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize metrics collector: {e}")
            self.health_status['components']['metrics'] = f'unhealthy: {e}'
            raise
        
        # Workflow Engine
        try:
            self.workflow_engine = get_workflow_engine()
            self.health_status['components']['workflow_engine'] = 'healthy'
            logger.info("Workflow engine initialized")
        except Exception as e:
            logger.error(f"Failed to initialize workflow engine: {e}")
            self.health_status['components']['workflow_engine'] = f'unhealthy: {e}'
            raise
        
        # Agent Manager
        try:
            self.agent_manager = get_agent_manager(self.config['agents'])
            self.health_status['components']['agent_manager'] = 'healthy'
            logger.info("Agent manager initialized")
        except Exception as e:
            logger.error(f"Failed to initialize agent manager: {e}")
            self.health_status['components']['agent_manager'] = f'unhealthy: {e}'
            raise
        
        # Auth Service
        try:
            self.auth_service = get_auth_service()
            self.health_status['components']['auth_service'] = 'healthy'
            logger.info("Auth service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize auth service: {e}")
            self.health_status['components']['auth_service'] = f'unhealthy: {e}'
            raise
        
        # Workflow Service
        try:
            self.workflow_service = get_workflow_service()
            self.health_status['components']['workflow_service'] = 'healthy'
            logger.info("Workflow service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize workflow service: {e}")
            self.health_status['components']['workflow_service'] = f'unhealthy: {e}'
            raise
        
        # Notification Service
        try:
            self.notification_service = get_notification_service(self.config['notifications'])
            self.health_status['components']['notification_service'] = 'healthy'
            logger.info("Notification service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize notification service: {e}")
            self.health_status['components']['notification_service'] = f'unhealthy: {e}'
            raise
        
        # Integration Service
        try:
            self.integration_service = get_integration_service()
            self.health_status['components']['integration_service'] = 'healthy'
            logger.info("Integration service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize integration service: {e}")
            self.health_status['components']['integration_service'] = f'unhealthy: {e}'
            raise
        
        # Deployment Manager
        try:
            self.deployment_manager = get_deployment_manager(self.config['deployment'])
            self.health_status['components']['deployment_manager'] = 'healthy'
            logger.info("Deployment manager initialized")
        except Exception as e:
            logger.error(f"Failed to initialize deployment manager: {e}")
            self.health_status['components']['deployment_manager'] = f'unhealthy: {e}'
            # Deployment manager is optional, don't raise
    
    def _register_routes(self):
        """Register API routes and handlers"""
        
        # Register API blueprint
        self.app.register_blueprint(api_bp, url_prefix='/api/v1')
        
        # Register SocketIO events
        socketio_bp.init_socketio(self.socketio)
        
        # Health check endpoint
        @self.app.route('/health')
        def health_check():
            return jsonify(self.health_status)
        
        # Metrics endpoint (if Prometheus is enabled)
        if self.config['monitoring']['enable_prometheus']:
            @self.app.route('/metrics')
            def metrics():
                return self.metrics_collector.export_prometheus_metrics()
        
        # Root endpoint
        @self.app.route('/')
        def root():
            return jsonify({
                'name': self.config['app']['name'],
                'version': self.config['app']['version'],
                'status': 'running',
                'timestamp': datetime.utcnow().isoformat()
            })
        
        logger.info("Routes registered")
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            self.shutdown()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def _validate_initialization(self):
        """Validate that all components are properly initialized"""
        
        required_components = [
            'database', 'security', 'metrics', 'workflow_engine',
            'agent_manager', 'auth_service', 'workflow_service',
            'notification_service', 'integration_service'
        ]
        
        for component in required_components:
            if component not in self.health_status['components']:
                raise RuntimeError(f"Required component '{component}' not initialized")
            
            if 'unhealthy' in self.health_status['components'][component]:
                raise RuntimeError(f"Component '{component}' is unhealthy")
        
        # Test database connection
        if not self.db_manager.health_check():
            raise RuntimeError("Database health check failed")
        
        logger.info("All components validated successfully")
    
    def create_tables(self):
        """Create database tables"""
        try:
            create_all_tables(self.db_manager.engine)
            logger.info("Database tables created")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    def drop_tables(self):
        """Drop database tables (use with caution!)"""
        try:
            drop_all_tables(self.db_manager.engine)
            logger.info("Database tables dropped")
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            raise
    
    def run(self, **kwargs):
        """Run the application"""
        
        if not self.is_initialized:
            if not self.initialize():
                logger.error("Failed to initialize application")
                return False
        
        try:
            self.is_running = True
            
            # Merge run configuration
            run_config = {
                'host': self.config['app']['host'],
                'port': self.config['app']['port'],
                'debug': self.config['app']['debug'],
                'use_reloader': False,  # Disable reloader in production
                'log_output': True
            }
            run_config.update(kwargs)
            
            logger.info(
                f"Starting {self.config['app']['name']} v{self.config['app']['version']} "
                f"on {run_config['host']}:{run_config['port']}"
            )
            
            # Start the application
            self.socketio.run(self.app, **run_config)
        
        except Exception as e:
            logger.error(f"Application runtime error: {e}")
            return False
        
        finally:
            self.is_running = False
    
    def shutdown(self):
        """Graceful shutdown"""
        
        if not self.is_running:
            return
        
        logger.info("Shutting down Connect by Snash application...")
        
        try:
            # Set shutdown event
            self.shutdown_event.set()
            
            # Stop components in reverse order
            if self.deployment_manager:
                self.deployment_manager.stop()
            
            if self.integration_service:
                self.integration_service.stop()
            
            if self.notification_service:
                self.notification_service.stop()
            
            if self.workflow_service:
                self.workflow_service.stop()
            
            if self.agent_manager:
                self.agent_manager.stop()
            
            if self.workflow_engine:
                self.workflow_engine.stop()
            
            if self.metrics_collector:
                self.metrics_collector.stop()
            
            if self.db_manager:
                self.db_manager.close_all_connections()
            
            self.health_status['status'] = 'stopped'
            self.health_status['timestamp'] = datetime.utcnow().isoformat()
            
            logger.info("Application shutdown completed")
        
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    def get_app(self):
        """Get Flask app instance"""
        return self.app
    
    def get_socketio(self):
        """Get SocketIO instance"""
        return self.socketio

# Global application instance
_app_instance = None

def create_app(config_path: Optional[str] = None) -> ConnectBySnashApp:
    """Create and configure the application"""
    global _app_instance
    
    if _app_instance is None:
        _app_instance = ConnectBySnashApp(config_path)
    
    return _app_instance

def get_app() -> ConnectBySnashApp:
    """Get the application instance"""
    global _app_instance
    
    if _app_instance is None:
        _app_instance = create_app()
    
    return _app_instance

if __name__ == '__main__':
    # Command line interface
    import argparse
    
    parser = argparse.ArgumentParser(description='Connect by Snash Application')
    parser.add_argument('--config', '-c', help='Configuration file path')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=8080, help='Port to bind to')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--create-tables', action='store_true', help='Create database tables')
    parser.add_argument('--drop-tables', action='store_true', help='Drop database tables')
    
    args = parser.parse_args()
    
    # Create application
    app = create_app(args.config)
    
    # Handle table operations
    if args.create_tables:
        if not app.initialize():
            sys.exit(1)
        app.create_tables()
        sys.exit(0)
    
    if args.drop_tables:
        if not app.initialize():
            sys.exit(1)
        
        # Confirm before dropping tables
        confirm = input("Are you sure you want to drop all tables? This will delete all data! (yes/no): ")
        if confirm.lower() == 'yes':
            app.drop_tables()
            print("Tables dropped successfully")
        else:
            print("Operation cancelled")
        sys.exit(0)
    
    # Run application
    try:
        app.run(
            host=args.host,
            port=args.port,
            debug=args.debug
        )
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application failed to start: {e}")
        sys.exit(1)