# -*- coding: utf-8 -*-
"""
Connect by Snash - API Routes

RESTful API endpoints for the Connect by Snash platform:
- Authentication and user management
- Workflow CRUD operations
- Agent management and interactions
- Real-time WebSocket connections
- System monitoring and health checks

Author: Snash World Team
Version: 1.0.0
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from flask import (
    Blueprint, request, jsonify, session, current_app,
    websocket, abort, send_file
)
from flask_jwt_extended import (
    jwt_required, create_access_token, create_refresh_token,
    get_jwt_identity, get_jwt, verify_jwt_in_request
)
from werkzeug.security import check_password_hash
from marshmallow import Schema, fields, ValidationError
import uuid
import asyncio
import json

from ..database.manager import get_database_manager
from ..database.models import User, Workflow, Agent, WorkflowExecution, Conversation, Message, AuditLog
from ..workflow.engine import WorkflowEngine
from ..agents.manager import AgentManager
from ..services.auth import AuthService
from ..services.notification import NotificationService
from ..monitoring.metrics import MetricsCollector
from ..security.snash_guard import SnashGuard

logger = logging.getLogger(__name__)

# Initialize services
db_manager = get_database_manager()
workflow_engine = WorkflowEngine()
agent_manager = AgentManager()
auth_service = AuthService()
notification_service = NotificationService()
metrics = MetricsCollector()
security_guard = SnashGuard()

# Create API blueprints
api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')
auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')
workflow_bp = Blueprint('workflows', __name__, url_prefix='/api/v1/workflows')
agent_bp = Blueprint('agents', __name__, url_prefix='/api/v1/agents')
system_bp = Blueprint('system', __name__, url_prefix='/api/v1/system')
websocket_bp = Blueprint('websocket', __name__, url_prefix='/ws')

# Request/Response Schemas
class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=lambda x: len(x) >= 8)
    remember_me = fields.Bool(missing=False)

class RegisterSchema(Schema):
    email = fields.Email(required=True)
    username = fields.Str(required=True, validate=lambda x: len(x) >= 3)
    password = fields.Str(required=True, validate=lambda x: len(x) >= 8)
    first_name = fields.Str(required=True)
    last_name = fields.Str(required=True)
    timezone = fields.Str(missing='UTC')
    language = fields.Str(missing='en')

class WorkflowSchema(Schema):
    name = fields.Str(required=True, validate=lambda x: len(x) >= 1)
    description = fields.Str(missing='')
    definition = fields.Dict(required=True)
    variables = fields.Dict(missing=dict)
    settings = fields.Dict(missing=dict)
    tags = fields.List(fields.Str(), missing=list)
    is_template = fields.Bool(missing=False)
    is_public = fields.Bool(missing=False)

class AgentSchema(Schema):
    name = fields.Str(required=True, validate=lambda x: len(x) >= 1)
    description = fields.Str(missing='')
    type = fields.Str(required=True)
    system_prompt = fields.Str(required=True)
    model_provider = fields.Str(required=True)
    model_name = fields.Str(required=True)
    configuration = fields.Dict(missing=dict)
    capabilities = fields.List(fields.Str(), missing=list)

class MessageSchema(Schema):
    content = fields.Str(required=True, validate=lambda x: len(x) >= 1)
    metadata = fields.Dict(missing=dict)

# Utility functions
def validate_json_schema(schema_class):
    """Decorator to validate request JSON against schema"""
    def decorator(f):
        def wrapper(*args, **kwargs):
            try:
                schema = schema_class()
                data = schema.load(request.get_json() or {})
                request.validated_data = data
                return f(*args, **kwargs)
            except ValidationError as e:
                return jsonify({'error': 'Validation failed', 'details': e.messages}), 400
            except Exception as e:
                logger.error(f"Schema validation error: {e}")
                return jsonify({'error': 'Invalid request data'}), 400
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator

def log_api_call(action: str, resource_type: str = None, resource_id: str = None):
    """Log API call for audit purposes"""
    try:
        user_id = None
        try:
            verify_jwt_in_request(optional=True)
            user_id = get_jwt_identity()
        except:
            pass
        
        with db_manager.get_session() as session:
            audit_log = AuditLog(
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', ''),
                details={
                    'method': request.method,
                    'endpoint': request.endpoint,
                    'args': dict(request.args)
                }
            )
            session.add(audit_log)
            session.commit()
    except Exception as e:
        logger.error(f"Failed to log API call: {e}")

# Authentication Routes
@auth_bp.route('/login', methods=['POST'])
@validate_json_schema(LoginSchema)
def login():
    """User login endpoint"""
    try:
        data = request.validated_data
        
        # Rate limiting check
        if not security_guard.check_rate_limit(request.remote_addr, 'login', 5, 300):
            return jsonify({'error': 'Too many login attempts'}), 429
        
        with db_manager.get_session() as session:
            user = session.query(User).filter_by(email=data['email']).first()
            
            if not user or not user.check_password(data['password']):
                log_api_call('login_failed', 'user')
                return jsonify({'error': 'Invalid credentials'}), 401
            
            if not user.is_active:
                return jsonify({'error': 'Account is disabled'}), 403
            
            # Update login statistics
            user.last_login = datetime.utcnow()
            user.login_count += 1
            session.commit()
            
            # Create JWT tokens
            access_token = create_access_token(
                identity=str(user.id),
                expires_delta=timedelta(hours=1)
            )
            refresh_token = create_refresh_token(
                identity=str(user.id),
                expires_delta=timedelta(days=30)
            )
            
            log_api_call('login_success', 'user', str(user.id))
            metrics.increment('auth.login.success')
            
            return jsonify({
                'access_token': access_token,
                'refresh_token': refresh_token,
                'user': user.to_dict(),
                'expires_in': 3600
            })
            
    except Exception as e:
        logger.error(f"Login error: {e}")
        metrics.increment('auth.login.error')
        return jsonify({'error': 'Login failed'}), 500

@auth_bp.route('/register', methods=['POST'])
@validate_json_schema(RegisterSchema)
def register():
    """User registration endpoint"""
    try:
        data = request.validated_data
        
        with db_manager.get_session() as session:
            # Check if user already exists
            existing_user = session.query(User).filter(
                (User.email == data['email']) | (User.username == data['username'])
            ).first()
            
            if existing_user:
                return jsonify({'error': 'User already exists'}), 409
            
            # Create new user
            user = User(
                email=data['email'],
                username=data['username'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                timezone=data['timezone'],
                language=data['language']
            )
            user.set_password(data['password'])
            
            session.add(user)
            session.commit()
            
            log_api_call('user_registered', 'user', str(user.id))
            metrics.increment('auth.register.success')
            
            return jsonify({
                'message': 'User registered successfully',
                'user': user.to_dict()
            }), 201
            
    except Exception as e:
        logger.error(f"Registration error: {e}")
        metrics.increment('auth.register.error')
        return jsonify({'error': 'Registration failed'}), 500

@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Refresh access token"""
    try:
        current_user_id = get_jwt_identity()
        
        new_token = create_access_token(
            identity=current_user_id,
            expires_delta=timedelta(hours=1)
        )
        
        return jsonify({
            'access_token': new_token,
            'expires_in': 3600
        })
        
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        return jsonify({'error': 'Token refresh failed'}), 500

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """User logout endpoint"""
    try:
        current_user_id = get_jwt_identity()
        log_api_call('logout', 'user', current_user_id)
        
        # In a production environment, you would add the token to a blacklist
        return jsonify({'message': 'Logged out successfully'})
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return jsonify({'error': 'Logout failed'}), 500

@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile"""
    try:
        current_user_id = get_jwt_identity()
        
        with db_manager.get_session() as session:
            user = session.query(User).filter_by(id=current_user_id).first()
            
            if not user:
                return jsonify({'error': 'User not found'}), 404
            
            return jsonify({'user': user.to_dict()})
            
    except Exception as e:
        logger.error(f"Profile fetch error: {e}")
        return jsonify({'error': 'Failed to fetch profile'}), 500

# Workflow Routes
@workflow_bp.route('', methods=['GET'])
@jwt_required()
def list_workflows():
    """List user workflows"""
    try:
        current_user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status = request.args.get('status')
        
        with db_manager.get_session() as session:
            query = session.query(Workflow).filter_by(owner_id=current_user_id)
            
            if status:
                query = query.filter_by(status=status)
            
            workflows = query.offset((page - 1) * per_page).limit(per_page).all()
            total = query.count()
            
            return jsonify({
                'workflows': [w.to_dict() for w in workflows],
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total': total,
                    'pages': (total + per_page - 1) // per_page
                }
            })
            
    except Exception as e:
        logger.error(f"Workflow list error: {e}")
        return jsonify({'error': 'Failed to fetch workflows'}), 500

@workflow_bp.route('', methods=['POST'])
@jwt_required()
@validate_json_schema(WorkflowSchema)
def create_workflow():
    """Create new workflow"""
    try:
        current_user_id = get_jwt_identity()
        data = request.validated_data
        
        with db_manager.get_session() as session:
            workflow = Workflow(
                name=data['name'],
                description=data['description'],
                definition=data['definition'],
                variables=data['variables'],
                settings=data['settings'],
                tags=data['tags'],
                is_template=data['is_template'],
                is_public=data['is_public'],
                owner_id=current_user_id
            )
            
            session.add(workflow)
            session.commit()
            
            log_api_call('workflow_created', 'workflow', str(workflow.id))
            metrics.increment('workflows.created')
            
            return jsonify({
                'message': 'Workflow created successfully',
                'workflow': workflow.to_dict()
            }), 201
            
    except Exception as e:
        logger.error(f"Workflow creation error: {e}")
        return jsonify({'error': 'Failed to create workflow'}), 500

@workflow_bp.route('/<workflow_id>', methods=['GET'])
@jwt_required()
def get_workflow(workflow_id):
    """Get specific workflow"""
    try:
        current_user_id = get_jwt_identity()
        
        with db_manager.get_session() as session:
            workflow = session.query(Workflow).filter_by(
                id=workflow_id,
                owner_id=current_user_id
            ).first()
            
            if not workflow:
                return jsonify({'error': 'Workflow not found'}), 404
            
            return jsonify({'workflow': workflow.to_dict()})
            
    except Exception as e:
        logger.error(f"Workflow fetch error: {e}")
        return jsonify({'error': 'Failed to fetch workflow'}), 500

@workflow_bp.route('/<workflow_id>/execute', methods=['POST'])
@jwt_required()
def execute_workflow(workflow_id):
    """Execute workflow"""
    try:
        current_user_id = get_jwt_identity()
        input_data = request.get_json() or {}
        
        with db_manager.get_session() as session:
            workflow = session.query(Workflow).filter_by(
                id=workflow_id,
                owner_id=current_user_id
            ).first()
            
            if not workflow:
                return jsonify({'error': 'Workflow not found'}), 404
            
            if workflow.status != 'active':
                return jsonify({'error': 'Workflow is not active'}), 400
            
            # Execute workflow asynchronously
            execution_id = workflow_engine.execute_workflow(
                workflow.definition,
                input_data,
                workflow_id=workflow_id
            )
            
            log_api_call('workflow_executed', 'workflow', workflow_id)
            metrics.increment('workflows.executed')
            
            return jsonify({
                'message': 'Workflow execution started',
                'execution_id': execution_id
            })
            
    except Exception as e:
        logger.error(f"Workflow execution error: {e}")
        return jsonify({'error': 'Failed to execute workflow'}), 500

# Agent Routes
@agent_bp.route('', methods=['GET'])
@jwt_required()
def list_agents():
    """List user agents"""
    try:
        current_user_id = get_jwt_identity()
        
        with db_manager.get_session() as session:
            agents = session.query(Agent).filter_by(owner_id=current_user_id).all()
            
            return jsonify({
                'agents': [a.to_dict() for a in agents]
            })
            
    except Exception as e:
        logger.error(f"Agent list error: {e}")
        return jsonify({'error': 'Failed to fetch agents'}), 500

@agent_bp.route('', methods=['POST'])
@jwt_required()
@validate_json_schema(AgentSchema)
def create_agent():
    """Create new agent"""
    try:
        current_user_id = get_jwt_identity()
        data = request.validated_data
        
        with db_manager.get_session() as session:
            agent = Agent(
                name=data['name'],
                description=data['description'],
                type=data['type'],
                system_prompt=data['system_prompt'],
                model_provider=data['model_provider'],
                model_name=data['model_name'],
                configuration=data['configuration'],
                capabilities=data['capabilities'],
                owner_id=current_user_id
            )
            
            session.add(agent)
            session.commit()
            
            log_api_call('agent_created', 'agent', str(agent.id))
            metrics.increment('agents.created')
            
            return jsonify({
                'message': 'Agent created successfully',
                'agent': agent.to_dict()
            }), 201
            
    except Exception as e:
        logger.error(f"Agent creation error: {e}")
        return jsonify({'error': 'Failed to create agent'}), 500

@agent_bp.route('/<agent_id>/chat', methods=['POST'])
@jwt_required()
@validate_json_schema(MessageSchema)
def chat_with_agent(agent_id):
    """Send message to agent"""
    try:
        current_user_id = get_jwt_identity()
        data = request.validated_data
        
        with db_manager.get_session() as session:
            agent = session.query(Agent).filter_by(
                id=agent_id,
                owner_id=current_user_id
            ).first()
            
            if not agent:
                return jsonify({'error': 'Agent not found'}), 404
            
            # Get or create conversation
            conversation = session.query(Conversation).filter_by(
                agent_id=agent_id,
                user_id=current_user_id,
                is_active=True
            ).first()
            
            if not conversation:
                conversation = Conversation(
                    agent_id=agent_id,
                    user_id=current_user_id,
                    title=f"Chat with {agent.name}"
                )
                session.add(conversation)
                session.flush()
            
            # Add user message
            user_message = Message(
                conversation_id=conversation.id,
                role='user',
                content=data['content'],
                metadata=data['metadata']
            )
            session.add(user_message)
            
            # Generate agent response
            response = agent_manager.process_message(
                agent_id,
                data['content'],
                conversation.context
            )
            
            # Add agent response
            agent_message = Message(
                conversation_id=conversation.id,
                role='assistant',
                content=response['content'],
                metadata=response.get('metadata', {}),
                tokens_used=response.get('tokens_used'),
                response_time=response.get('response_time')
            )
            session.add(agent_message)
            
            # Update conversation
            conversation.message_count += 2
            conversation.context = response.get('context', conversation.context)
            
            session.commit()
            
            log_api_call('agent_chat', 'agent', agent_id)
            metrics.increment('agents.messages')
            
            return jsonify({
                'message': agent_message.to_dict(),
                'conversation_id': str(conversation.id)
            })
            
    except Exception as e:
        logger.error(f"Agent chat error: {e}")
        return jsonify({'error': 'Failed to process message'}), 500

# System Routes
@system_bp.route('/health', methods=['GET'])
def health_check():
    """System health check"""
    try:
        db_health = db_manager.get_health_status()
        
        health_status = {
            'status': 'healthy' if db_health['status'] == 'healthy' else 'unhealthy',
            'timestamp': datetime.utcnow().isoformat(),
            'components': {
                'database': db_health,
                'workflow_engine': {'status': 'healthy'},
                'agent_manager': {'status': 'healthy'}
            }
        }
        
        status_code = 200 if health_status['status'] == 'healthy' else 503
        return jsonify(health_status), status_code
        
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 503

@system_bp.route('/metrics', methods=['GET'])
@jwt_required()
def get_metrics():
    """Get system metrics"""
    try:
        # Only allow admin users to access metrics
        current_user_id = get_jwt_identity()
        
        with db_manager.get_session() as session:
            user = session.query(User).filter_by(id=current_user_id).first()
            
            if not user or user.role != 'admin':
                return jsonify({'error': 'Insufficient permissions'}), 403
            
            metrics_data = metrics.get_all_metrics()
            db_stats = db_manager.get_database_stats()
            
            return jsonify({
                'metrics': metrics_data,
                'database_stats': db_stats,
                'timestamp': datetime.utcnow().isoformat()
            })
            
    except Exception as e:
        logger.error(f"Metrics fetch error: {e}")
        return jsonify({'error': 'Failed to fetch metrics'}), 500

# WebSocket Routes
@websocket_bp.route('/notifications')
def websocket_notifications():
    """WebSocket endpoint for real-time notifications"""
    try:
        # Verify JWT token from query parameters
        token = request.args.get('token')
        if not token:
            abort(401)
        
        # In a real implementation, you would verify the JWT token here
        
        while True:
            # Handle WebSocket messages
            message = websocket.receive()
            
            if message:
                data = json.loads(message)
                
                # Process different message types
                if data.get('type') == 'ping':
                    websocket.send(json.dumps({'type': 'pong'}))
                
                elif data.get('type') == 'subscribe':
                    # Subscribe to specific channels
                    channels = data.get('channels', [])
                    # Implementation for channel subscription
                    websocket.send(json.dumps({
                        'type': 'subscribed',
                        'channels': channels
                    }))
                
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        websocket.close()

# Error handlers
@api_v1.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Resource not found'}), 404

@api_v1.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

@api_v1.errorhandler(ValidationError)
def validation_error(error):
    return jsonify({'error': 'Validation failed', 'details': error.messages}), 400

# Register blueprints
def register_routes(app):
    """Register all API routes with the Flask app"""
    app.register_blueprint(api_v1)
    app.register_blueprint(auth_bp)
    app.register_blueprint(workflow_bp)
    app.register_blueprint(agent_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(websocket_bp)
    
    logger.info("API routes registered successfully")