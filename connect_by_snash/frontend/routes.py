# Connect by Snash - Frontend Routes
# Flask Blueprint Routes for Web Interface

"""
Frontend Routes Module

This module defines all Flask routes and blueprints for the Connect by Snash web interface:

- Authentication routes (login, logout, register)
- Main dashboard and navigation
- Workflow builder interface
- Agent management interface
- API endpoints for AJAX calls
- Real-time data endpoints
- File upload and download handlers
- Settings and configuration pages
"""

import logging
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from pathlib import Path
import uuid
import asyncio
from functools import wraps

from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, flash, send_from_directory, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge

# Import forms and models
from . import User, UserRole, ThemeMode, ComponentType, UIConfig, WorkflowNode, WorkflowConnection
from . import LoginForm, WorkflowForm, AgentForm

logger = logging.getLogger(__name__)

# Create blueprints
auth_bp = Blueprint('auth', __name__)
main_bp = Blueprint('main', __name__)
api_bp = Blueprint('api', __name__)
workflow_bp = Blueprint('workflow', __name__)
agent_bp = Blueprint('agent', __name__)

# Utility decorators
def require_permission(permission: str):
    """Decorator to require specific permission"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))
            if not current_user.has_permission(permission):
                flash('You do not have permission to access this resource.', 'error')
                return redirect(url_for('main.dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def async_route(f):
    """Decorator to handle async routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(f(*args, **kwargs))
        finally:
            loop.close()
    return decorated_function

# Authentication Routes
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login page"""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        # Get frontend app instance from current_app
        frontend_app = getattr(current_app, 'frontend_app', None)
        if not frontend_app:
            flash('Application not properly initialized.', 'error')
            return render_template('auth/login.html', form=form)
        
        # Find user by username
        user = None
        for u in frontend_app.users.values():
            if u.username == form.username.data:
                user = u
                break
        
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            user.last_login = datetime.utcnow()
            
            next_page = request.args.get('next')
            if not next_page or not next_page.startswith('/'):
                next_page = url_for('main.dashboard')
            
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(next_page)
        else:
            flash('Invalid username or password.', 'error')
    
    return render_template('auth/login.html', form=form)

@auth_bp.route('/logout')
@login_required
def logout():
    """User logout"""
    username = current_user.username
    logout_user()
    flash(f'You have been logged out, {username}.', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration (admin only in production)"""
    # For now, redirect to login
    flash('Registration is currently disabled. Please contact an administrator.', 'info')
    return redirect(url_for('auth.login'))

# Main Routes
@main_bp.route('/')
@login_required
def index():
    """Redirect to dashboard"""
    return redirect(url_for('main.dashboard'))

@main_bp.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard page"""
    try:
        # Get frontend app instance
        frontend_app = getattr(current_app, 'frontend_app', None)
        
        # Gather dashboard data
        dashboard_data = {
            'user': current_user.to_dict(),
            'stats': {
                'total_workflows': 0,
                'active_agents': 0,
                'running_executions': 0,
                'completed_tasks': 0
            },
            'recent_activities': [],
            'system_health': {
                'status': 'healthy',
                'cpu_usage': 25.5,
                'memory_usage': 45.2,
                'disk_usage': 60.1
            }
        }
        
        # Get real data if backend is available
        if frontend_app and frontend_app.agent_orchestrator:
            try:
                # This would be async in real implementation
                dashboard_data['stats']['active_agents'] = len(getattr(frontend_app.agent_orchestrator, 'agents', {}))
            except Exception as e:
                logger.warning(f"Could not get agent stats: {e}")
        
        if frontend_app and frontend_app.workflow_engine:
            try:
                dashboard_data['stats']['total_workflows'] = len(getattr(frontend_app.workflow_engine, 'templates', {}))
            except Exception as e:
                logger.warning(f"Could not get workflow stats: {e}")
        
        return render_template('dashboard/index.html', data=dashboard_data)
        
    except Exception as e:
        logger.error(f"Error loading dashboard: {str(e)}")
        flash('Error loading dashboard data.', 'error')
        return render_template('dashboard/index.html', data={'user': current_user.to_dict()})

@main_bp.route('/settings')
@login_required
def settings():
    """User settings page"""
    return render_template('dashboard/settings.html', user=current_user)

@main_bp.route('/analytics')
@login_required
@require_permission('analytics.view')
def analytics():
    """Analytics and reporting page"""
    analytics_data = {
        'workflow_performance': {
            'labels': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
            'datasets': [{
                'label': 'Executions',
                'data': [12, 19, 3, 5, 2, 3, 9],
                'backgroundColor': 'rgba(54, 162, 235, 0.2)',
                'borderColor': 'rgba(54, 162, 235, 1)'
            }]
        },
        'agent_utilization': {
            'labels': ['Agent 1', 'Agent 2', 'Agent 3', 'Agent 4'],
            'datasets': [{
                'data': [65, 45, 80, 30],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0']
            }]
        },
        'system_metrics': {
            'cpu_usage': 45.2,
            'memory_usage': 67.8,
            'disk_usage': 34.1,
            'network_io': 12.5
        }
    }
    
    return render_template('dashboard/analytics.html', data=analytics_data)

# Workflow Routes
@workflow_bp.route('/')
@login_required
@require_permission('workflow.view')
def list_workflows():
    """List all workflows"""
    workflows = [
        {
            'id': 'wf_001',
            'name': 'Data Processing Pipeline',
            'description': 'Automated data processing and analysis',
            'status': 'active',
            'created_at': '2024-01-15T10:30:00Z',
            'last_run': '2024-01-20T14:22:00Z',
            'success_rate': 95.5
        },
        {
            'id': 'wf_002',
            'name': 'Customer Onboarding',
            'description': 'Automated customer registration and setup',
            'status': 'draft',
            'created_at': '2024-01-18T09:15:00Z',
            'last_run': None,
            'success_rate': 0
        }
    ]
    
    return render_template('workflow/list.html', workflows=workflows)

@workflow_bp.route('/create')
@login_required
@require_permission('workflow.create')
def create_workflow():
    """Create new workflow page"""
    form = WorkflowForm()
    return render_template('workflow/create.html', form=form)

@workflow_bp.route('/builder')
@workflow_bp.route('/builder/<workflow_id>')
@login_required
@require_permission('workflow.create')
def workflow_builder(workflow_id=None):
    """Visual workflow builder interface"""
    workflow_data = {
        'id': workflow_id or str(uuid.uuid4()),
        'name': 'New Workflow' if not workflow_id else 'Existing Workflow',
        'description': '',
        'nodes': [],
        'connections': [],
        'settings': {
            'grid_size': 20,
            'snap_to_grid': True,
            'show_grid': True,
            'zoom_level': 1.0
        }
    }
    
    # Load existing workflow if ID provided
    if workflow_id:
        # In real implementation, load from database
        pass
    
    # Available node types for the palette
    node_types = [
        {
            'type': 'start',
            'name': 'Start',
            'icon': 'play-circle',
            'category': 'control',
            'description': 'Workflow start point'
        },
        {
            'type': 'end',
            'name': 'End',
            'icon': 'stop-circle',
            'category': 'control',
            'description': 'Workflow end point'
        },
        {
            'type': 'task',
            'name': 'Task',
            'icon': 'cpu',
            'category': 'processing',
            'description': 'Execute a task or function'
        },
        {
            'type': 'decision',
            'name': 'Decision',
            'icon': 'git-branch',
            'category': 'control',
            'description': 'Conditional branching'
        },
        {
            'type': 'api_call',
            'name': 'API Call',
            'icon': 'cloud',
            'category': 'integration',
            'description': 'Make HTTP API request'
        },
        {
            'type': 'data_transform',
            'name': 'Transform',
            'icon': 'shuffle',
            'category': 'processing',
            'description': 'Transform data'
        },
        {
            'type': 'delay',
            'name': 'Delay',
            'icon': 'clock',
            'category': 'control',
            'description': 'Wait for specified time'
        },
        {
            'type': 'email',
            'name': 'Email',
            'icon': 'mail',
            'category': 'communication',
            'description': 'Send email notification'
        },
        {
            'type': 'database',
            'name': 'Database',
            'icon': 'database',
            'category': 'storage',
            'description': 'Database operations'
        },
        {
            'type': 'file',
            'name': 'File',
            'icon': 'file-text',
            'category': 'storage',
            'description': 'File operations'
        }
    ]
    
    return render_template('workflow/builder.html', 
                         workflow=workflow_data, 
                         node_types=node_types)

@workflow_bp.route('/execute/<workflow_id>', methods=['POST'])
@login_required
@require_permission('workflow.execute')
@async_route
async def execute_workflow(workflow_id):
    """Execute a workflow"""
    try:
        frontend_app = getattr(current_app, 'frontend_app', None)
        if not frontend_app or not frontend_app.workflow_engine:
            return jsonify({'error': 'Workflow engine not available'}), 500
        
        # Get execution parameters
        execution_params = request.get_json() or {}
        
        # Start workflow execution
        execution_id = str(uuid.uuid4())
        
        # In real implementation, this would be async
        result = {
            'execution_id': execution_id,
            'workflow_id': workflow_id,
            'status': 'started',
            'started_at': datetime.utcnow().isoformat()
        }
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"Error executing workflow {workflow_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500

# Agent Routes
@agent_bp.route('/')
@login_required
@require_permission('agent.view')
def list_agents():
    """List all agents"""
    agents = [
        {
            'id': 'agent_001',
            'name': 'Data Processor',
            'type': 'worker',
            'status': 'running',
            'cpu_usage': 25.5,
            'memory_usage': 128.5,
            'tasks_completed': 1247,
            'uptime': '2d 14h 32m',
            'last_activity': '2024-01-20T14:22:00Z'
        },
        {
            'id': 'agent_002',
            'name': 'API Coordinator',
            'type': 'coordinator',
            'status': 'idle',
            'cpu_usage': 5.2,
            'memory_usage': 64.2,
            'tasks_completed': 892,
            'uptime': '1d 8h 15m',
            'last_activity': '2024-01-20T13:45:00Z'
        }
    ]
    
    return render_template('agent/list.html', agents=agents)

@agent_bp.route('/create')
@login_required
@require_permission('agent.create')
def create_agent():
    """Create new agent page"""
    form = AgentForm()
    return render_template('agent/create.html', form=form)

@agent_bp.route('/<agent_id>')
@login_required
@require_permission('agent.view')
def agent_detail(agent_id):
    """Agent detail page"""
    # Mock agent data
    agent = {
        'id': agent_id,
        'name': 'Data Processor',
        'type': 'worker',
        'status': 'running',
        'description': 'Processes incoming data streams and performs transformations',
        'config': {
            'max_concurrent_tasks': 5,
            'timeout_seconds': 300,
            'auto_restart': True,
            'log_level': 'INFO'
        },
        'metrics': {
            'cpu_usage': 25.5,
            'memory_usage': 128.5,
            'tasks_completed': 1247,
            'tasks_failed': 12,
            'average_task_time': 2.3,
            'uptime': '2d 14h 32m'
        },
        'recent_tasks': [
            {
                'id': 'task_001',
                'name': 'Process CSV File',
                'status': 'completed',
                'duration': 1.8,
                'completed_at': '2024-01-20T14:22:00Z'
            },
            {
                'id': 'task_002',
                'name': 'Transform JSON Data',
                'status': 'completed',
                'duration': 0.9,
                'completed_at': '2024-01-20T14:20:00Z'
            }
        ]
    }
    
    return render_template('agent/detail.html', agent=agent)

# API Routes
@api_bp.route('/user/settings', methods=['GET', 'POST'])
@login_required
def user_settings():
    """Get or update user settings"""
    if request.method == 'GET':
        return jsonify(current_user.to_dict())
    
    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            # Update UI config
            if 'ui_config' in data:
                ui_config = data['ui_config']
                if 'theme' in ui_config:
                    current_user.ui_config.theme = ThemeMode(ui_config['theme'])
                if 'sidebar_collapsed' in ui_config:
                    current_user.ui_config.sidebar_collapsed = ui_config['sidebar_collapsed']
                if 'notifications_enabled' in ui_config:
                    current_user.ui_config.notifications_enabled = ui_config['notifications_enabled']
                if 'auto_save' in ui_config:
                    current_user.ui_config.auto_save = ui_config['auto_save']
                if 'grid_snap' in ui_config:
                    current_user.ui_config.grid_snap = ui_config['grid_snap']
                if 'show_minimap' in ui_config:
                    current_user.ui_config.show_minimap = ui_config['show_minimap']
                if 'animation_speed' in ui_config:
                    current_user.ui_config.animation_speed = ui_config['animation_speed']
                if 'language' in ui_config:
                    current_user.ui_config.language = ui_config['language']
                if 'timezone' in ui_config:
                    current_user.ui_config.timezone = ui_config['timezone']
            
            return jsonify({'status': 'success', 'message': 'Settings updated successfully'})
            
        except Exception as e:
            logger.error(f"Error updating user settings: {str(e)}")
            return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/workflow/save', methods=['POST'])
@login_required
@require_permission('workflow.create')
def save_workflow():
    """Save workflow data"""
    try:
        data = request.get_json()
        
        workflow_id = data.get('id', str(uuid.uuid4()))
        workflow_data = {
            'id': workflow_id,
            'name': data.get('name', 'Untitled Workflow'),
            'description': data.get('description', ''),
            'nodes': data.get('nodes', []),
            'connections': data.get('connections', []),
            'settings': data.get('settings', {}),
            'created_by': current_user.id,
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat()
        }
        
        # In real implementation, save to database
        # await frontend_app.database_manager.save_workflow(workflow_data)
        
        return jsonify({
            'status': 'success',
            'message': 'Workflow saved successfully',
            'workflow_id': workflow_id
        })
        
    except Exception as e:
        logger.error(f"Error saving workflow: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/workflow/<workflow_id>/load', methods=['GET'])
@login_required
@require_permission('workflow.view')
def load_workflow(workflow_id):
    """Load workflow data"""
    try:
        # In real implementation, load from database
        # workflow_data = await frontend_app.database_manager.get_workflow(workflow_id)
        
        # Mock workflow data
        workflow_data = {
            'id': workflow_id,
            'name': 'Sample Workflow',
            'description': 'A sample workflow for demonstration',
            'nodes': [
                {
                    'id': 'node_1',
                    'type': 'start',
                    'title': 'Start',
                    'x': 100,
                    'y': 100,
                    'properties': {}
                },
                {
                    'id': 'node_2',
                    'type': 'task',
                    'title': 'Process Data',
                    'x': 300,
                    'y': 100,
                    'properties': {
                        'function_name': 'process_data',
                        'timeout': 60
                    }
                },
                {
                    'id': 'node_3',
                    'type': 'end',
                    'title': 'End',
                    'x': 500,
                    'y': 100,
                    'properties': {}
                }
            ],
            'connections': [
                {
                    'id': 'conn_1',
                    'source': 'node_1',
                    'target': 'node_2',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                },
                {
                    'id': 'conn_2',
                    'source': 'node_2',
                    'target': 'node_3',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                }
            ],
            'settings': {
                'grid_size': 20,
                'snap_to_grid': True,
                'show_grid': True,
                'zoom_level': 1.0
            }
        }
        
        return jsonify(workflow_data)
        
    except Exception as e:
        logger.error(f"Error loading workflow {workflow_id}: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/agents/status', methods=['GET'])
@login_required
@require_permission('agent.view')
def agents_status():
    """Get real-time agent status"""
    try:
        frontend_app = getattr(current_app, 'frontend_app', None)
        
        # Mock agent status data
        agents_status = [
            {
                'id': 'agent_001',
                'name': 'Data Processor',
                'status': 'running',
                'cpu_usage': 25.5,
                'memory_usage': 128.5,
                'active_tasks': 3,
                'last_heartbeat': datetime.utcnow().isoformat()
            },
            {
                'id': 'agent_002',
                'name': 'API Coordinator',
                'status': 'idle',
                'cpu_usage': 5.2,
                'memory_usage': 64.2,
                'active_tasks': 0,
                'last_heartbeat': datetime.utcnow().isoformat()
            }
        ]
        
        return jsonify(agents_status)
        
    except Exception as e:
        logger.error(f"Error getting agent status: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/system/health', methods=['GET'])
@login_required
def system_health():
    """Get system health status"""
    try:
        health_data = {
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'services': {
                'database': {'status': 'healthy', 'response_time': 12},
                'workflow_engine': {'status': 'healthy', 'response_time': 8},
                'agent_orchestrator': {'status': 'healthy', 'response_time': 15},
                'api_gateway': {'status': 'healthy', 'response_time': 5}
            },
            'metrics': {
                'cpu_usage': 45.2,
                'memory_usage': 67.8,
                'disk_usage': 34.1,
                'network_io': 12.5,
                'active_connections': 23
            }
        }
        
        return jsonify(health_data)
        
    except Exception as e:
        logger.error(f"Error getting system health: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/upload', methods=['POST'])
@login_required
def upload_file():
    """Handle file uploads"""
    try:
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'message': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'status': 'error', 'message': 'No file selected'}), 400
        
        if file:
            filename = secure_filename(file.filename)
            upload_folder = current_app.config['UPLOAD_FOLDER']
            
            # Create upload directory if it doesn't exist
            os.makedirs(upload_folder, exist_ok=True)
            
            # Generate unique filename
            file_id = str(uuid.uuid4())
            file_extension = os.path.splitext(filename)[1]
            unique_filename = f"{file_id}{file_extension}"
            
            file_path = os.path.join(upload_folder, unique_filename)
            file.save(file_path)
            
            file_info = {
                'file_id': file_id,
                'original_name': filename,
                'filename': unique_filename,
                'size': os.path.getsize(file_path),
                'uploaded_at': datetime.utcnow().isoformat(),
                'uploaded_by': current_user.id
            }
            
            return jsonify({
                'status': 'success',
                'message': 'File uploaded successfully',
                'file': file_info
            })
            
    except RequestEntityTooLarge:
        return jsonify({'status': 'error', 'message': 'File too large'}), 413
    except Exception as e:
        logger.error(f"Error uploading file: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@api_bp.route('/download/<file_id>')
@login_required
def download_file(file_id):
    """Handle file downloads"""
    try:
        upload_folder = current_app.config['UPLOAD_FOLDER']
        
        # In real implementation, get filename from database
        # For now, assume file_id is the filename
        return send_from_directory(upload_folder, file_id, as_attachment=True)
        
    except Exception as e:
        logger.error(f"Error downloading file {file_id}: {str(e)}")
        return jsonify({'status': 'error', 'message': 'File not found'}), 404

# Error handlers for blueprints
@auth_bp.errorhandler(404)
def auth_not_found(error):
    return render_template('errors/404.html'), 404

@main_bp.errorhandler(404)
def main_not_found(error):
    return render_template('errors/404.html'), 404

@api_bp.errorhandler(404)
def api_not_found(error):
    return jsonify({'status': 'error', 'message': 'API endpoint not found'}), 404

@workflow_bp.errorhandler(404)
def workflow_not_found(error):
    return render_template('errors/404.html'), 404

@agent_bp.errorhandler(404)
def agent_not_found(error):
    return render_template('errors/404.html'), 404