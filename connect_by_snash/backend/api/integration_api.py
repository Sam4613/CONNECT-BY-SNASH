"""Integration Management API for Connect by Snash

RESTful API endpoints for managing external integrations including
databases, SaaS platforms, cloud services, and custom APIs.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, validate, ValidationError
from dataclasses import asdict

from ..integrations import (
    get_integration_registry,
    IntegrationCategory,
    IntegrationStatus,
    IntegrationSearchFilter,
    search_integrations,
    get_popular_integrations,
    get_integrations_by_category,
    validate_integration_config,
    INTEGRATION_REGISTRY
)
from ..services.integration_service import (
    get_integration_service,
    IntegrationType,
    AuthType,
    IntegrationConfig,
    AuthConfig,
    IntegrationRequest,
    SyncDirection
)
from ..utils.validation import ValidationUtils
from ..utils.security import SecurityManager
from ..utils.permissions import require_permission
from ..utils.rate_limiting import rate_limit
from ..utils.audit import audit_log
from ..utils.response import APIResponse, ErrorResponse

logger = logging.getLogger(__name__)

# Create Blueprint
integration_bp = Blueprint('integration', __name__, url_prefix='/api/v1/integrations')

# Validation Schemas
class IntegrationSearchSchema(Schema):
    """Schema for integration search parameters"""
    query = fields.Str(missing=None, validate=validate.Length(min=1, max=100))
    category = fields.Str(missing=None, validate=validate.OneOf([c.value for c in IntegrationCategory]))
    integration_type = fields.Str(missing=None, validate=validate.OneOf([t.value for t in IntegrationType]))
    auth_type = fields.Str(missing=None, validate=validate.OneOf([a.value for a in AuthType]))
    status = fields.Str(missing=None, validate=validate.OneOf([s.value for s in IntegrationStatus]))
    tags = fields.List(fields.Str(), missing=None)
    vendor = fields.Str(missing=None, validate=validate.Length(max=50))
    limit = fields.Int(missing=20, validate=validate.Range(min=1, max=100))
    offset = fields.Int(missing=0, validate=validate.Range(min=0))
    min_popularity = fields.Float(missing=None, validate=validate.Range(min=0, max=1))

class IntegrationConfigSchema(Schema):
    """Schema for integration configuration"""
    template_id = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    description = fields.Str(missing="", validate=validate.Length(max=500))
    configuration = fields.Dict(required=True)
    auth_config = fields.Dict(required=True)
    sync_enabled = fields.Bool(missing=False)
    sync_direction = fields.Str(missing="bidirectional", validate=validate.OneOf([d.value for d in SyncDirection]))
    sync_frequency = fields.Int(missing=3600, validate=validate.Range(min=60, max=86400))  # 1 minute to 1 day
    webhook_enabled = fields.Bool(missing=False)
    webhook_events = fields.List(fields.Str(), missing=[])
    tags = fields.List(fields.Str(), missing=[])
    metadata = fields.Dict(missing={})

class IntegrationUpdateSchema(Schema):
    """Schema for updating integration configuration"""
    name = fields.Str(validate=validate.Length(min=1, max=100))
    description = fields.Str(validate=validate.Length(max=500))
    configuration = fields.Dict()
    auth_config = fields.Dict()
    sync_enabled = fields.Bool()
    sync_direction = fields.Str(validate=validate.OneOf([d.value for d in SyncDirection]))
    sync_frequency = fields.Int(validate=validate.Range(min=60, max=86400))
    webhook_enabled = fields.Bool()
    webhook_events = fields.List(fields.Str())
    tags = fields.List(fields.Str())
    metadata = fields.Dict()
    enabled = fields.Bool()

class IntegrationRequestSchema(Schema):
    """Schema for integration API requests"""
    endpoint = fields.Str(required=True, validate=validate.Length(min=1, max=200))
    method = fields.Str(missing="GET", validate=validate.OneOf(["GET", "POST", "PUT", "PATCH", "DELETE"]))
    parameters = fields.Dict(missing={})
    data = fields.Dict(missing={})
    headers = fields.Dict(missing={})
    timeout = fields.Int(missing=30, validate=validate.Range(min=1, max=300))

# API Endpoints

@integration_bp.route('/templates', methods=['GET'])
@jwt_required()
@rate_limit(requests_per_minute=60)
def list_templates():
    """List available integration templates"""
    try:
        # Parse query parameters
        schema = IntegrationSearchSchema()
        try:
            params = schema.load(request.args)
        except ValidationError as e:
            return ErrorResponse("Invalid parameters", details=e.messages).to_dict(), 400
        
        # Create search filter
        filter_criteria = IntegrationSearchFilter(
            category=IntegrationCategory(params['category']) if params['category'] else None,
            integration_type=IntegrationType(params['integration_type']) if params['integration_type'] else None,
            auth_type=AuthType(params['auth_type']) if params['auth_type'] else None,
            status=IntegrationStatus(params['status']) if params['status'] else None,
            tags=params['tags'],
            vendor=params['vendor'],
            search_query=params['query'],
            min_popularity=params['min_popularity']
        )
        
        # Get registry and search templates
        registry = get_integration_registry()
        templates = registry.list_templates(filter_criteria)
        
        # Apply pagination
        offset = params['offset']
        limit = params['limit']
        total = len(templates)
        templates = templates[offset:offset + limit]
        
        # Convert to dict format
        template_data = []
        for template in templates:
            template_dict = asdict(template)
            # Add metrics
            metrics = registry.get_template_metrics(template.template_id)
            if metrics:
                template_dict['metrics'] = asdict(metrics)
            template_data.append(template_dict)
        
        return APIResponse(
            data={
                'templates': template_data,
                'pagination': {
                    'total': total,
                    'offset': offset,
                    'limit': limit,
                    'has_more': offset + limit < total
                }
            },
            message=f"Found {len(template_data)} integration templates"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to list integration templates: {e}")
        return ErrorResponse("Failed to retrieve integration templates").to_dict(), 500

@integration_bp.route('/templates/<template_id>', methods=['GET'])
@jwt_required()
@rate_limit(requests_per_minute=100)
def get_template(template_id: str):
    """Get specific integration template"""
    try:
        registry = get_integration_registry()
        template = registry.get_template(template_id)
        
        if not template:
            return ErrorResponse(f"Template not found: {template_id}").to_dict(), 404
        
        template_dict = asdict(template)
        
        # Add metrics
        metrics = registry.get_template_metrics(template_id)
        if metrics:
            template_dict['metrics'] = asdict(metrics)
        
        # Add example configurations
        if template_id in INTEGRATION_REGISTRY:
            template_dict['examples'] = INTEGRATION_REGISTRY[template_id].get('examples', [])
        
        return APIResponse(
            data=template_dict,
            message=f"Retrieved template: {template_id}"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to get integration template {template_id}: {e}")
        return ErrorResponse("Failed to retrieve integration template").to_dict(), 500

@integration_bp.route('/templates/search', methods=['POST'])
@jwt_required()
@rate_limit(requests_per_minute=30)
def search_templates():
    """Search integration templates"""
    try:
        data = request.get_json()
        if not data or 'query' not in data:
            return ErrorResponse("Search query is required").to_dict(), 400
        
        query = data['query']
        limit = data.get('limit', 20)
        
        if not isinstance(query, str) or len(query.strip()) == 0:
            return ErrorResponse("Invalid search query").to_dict(), 400
        
        # Search templates
        templates = search_integrations(query, limit)
        
        # Convert to dict format
        template_data = []
        registry = get_integration_registry()
        
        for template in templates:
            template_dict = asdict(template)
            # Add metrics
            metrics = registry.get_template_metrics(template.template_id)
            if metrics:
                template_dict['metrics'] = asdict(metrics)
            template_data.append(template_dict)
        
        return APIResponse(
            data={
                'templates': template_data,
                'query': query,
                'total_results': len(template_data)
            },
            message=f"Found {len(template_data)} templates matching '{query}'"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to search integration templates: {e}")
        return ErrorResponse("Failed to search integration templates").to_dict(), 500

@integration_bp.route('/templates/popular', methods=['GET'])
@jwt_required()
@rate_limit(requests_per_minute=60)
def get_popular_templates():
    """Get popular integration templates"""
    try:
        limit = request.args.get('limit', 10, type=int)
        if limit < 1 or limit > 50:
            limit = 10
        
        templates = get_popular_integrations(limit)
        
        # Convert to dict format
        template_data = []
        registry = get_integration_registry()
        
        for template in templates:
            template_dict = asdict(template)
            # Add metrics
            metrics = registry.get_template_metrics(template.template_id)
            if metrics:
                template_dict['metrics'] = asdict(metrics)
            template_data.append(template_dict)
        
        return APIResponse(
            data=template_data,
            message=f"Retrieved {len(template_data)} popular templates"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to get popular templates: {e}")
        return ErrorResponse("Failed to retrieve popular templates").to_dict(), 500

@integration_bp.route('/templates/categories/<category>', methods=['GET'])
@jwt_required()
@rate_limit(requests_per_minute=60)
def get_templates_by_category(category: str):
    """Get templates by category"""
    try:
        # Validate category
        try:
            category_enum = IntegrationCategory(category)
        except ValueError:
            return ErrorResponse(f"Invalid category: {category}").to_dict(), 400
        
        templates = get_integrations_by_category(category_enum)
        
        # Convert to dict format
        template_data = []
        registry = get_integration_registry()
        
        for template in templates:
            template_dict = asdict(template)
            # Add metrics
            metrics = registry.get_template_metrics(template.template_id)
            if metrics:
                template_dict['metrics'] = asdict(metrics)
            template_data.append(template_dict)
        
        return APIResponse(
            data=template_data,
            message=f"Found {len(template_data)} templates in category '{category}'"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to get templates by category {category}: {e}")
        return ErrorResponse("Failed to retrieve templates by category").to_dict(), 500

@integration_bp.route('/', methods=['GET'])
@jwt_required()
@require_permission('integration:read')
@rate_limit(requests_per_minute=100)
def list_integrations():
    """List user's integrations"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        
        # Get query parameters
        status = request.args.get('status')
        integration_type = request.args.get('type')
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        # Get integrations
        integrations = integration_service.get_user_integrations(
            user_id=user_id,
            status=status,
            integration_type=integration_type,
            limit=limit,
            offset=offset
        )
        
        return APIResponse(
            data={
                'integrations': integrations,
                'pagination': {
                    'limit': limit,
                    'offset': offset,
                    'total': len(integrations)
                }
            },
            message=f"Retrieved {len(integrations)} integrations"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to list integrations: {e}")
        return ErrorResponse("Failed to retrieve integrations").to_dict(), 500

@integration_bp.route('/', methods=['POST'])
@jwt_required()
@require_permission('integration:create')
@rate_limit(requests_per_minute=10)
@audit_log('integration_create')
def create_integration():
    """Create new integration"""
    try:
        user_id = get_jwt_identity()
        
        # Validate request data
        schema = IntegrationConfigSchema()
        try:
            data = schema.load(request.get_json())
        except ValidationError as e:
            return ErrorResponse("Invalid integration configuration", details=e.messages).to_dict(), 400
        
        # Validate template exists
        registry = get_integration_registry()
        template = registry.get_template(data['template_id'])
        if not template:
            return ErrorResponse(f"Template not found: {data['template_id']}").to_dict(), 404
        
        # Validate configuration against template schema
        try:
            validation_result = validate_integration_config(data['template_id'], data['configuration'])
            if not validation_result.get('valid', False):
                return ErrorResponse(
                    "Invalid configuration", 
                    details=validation_result.get('errors', [])
                ).to_dict(), 400
        except Exception as e:
            return ErrorResponse(f"Configuration validation failed: {str(e)}").to_dict(), 400
        
        # Create integration
        integration_service = get_integration_service()
        
        integration_config = IntegrationConfig(
            template_id=data['template_id'],
            name=data['name'],
            description=data['description'],
            configuration=data['configuration'],
            sync_enabled=data['sync_enabled'],
            sync_direction=SyncDirection(data['sync_direction']),
            sync_frequency=data['sync_frequency'],
            webhook_enabled=data['webhook_enabled'],
            webhook_events=data['webhook_events'],
            tags=data['tags'],
            metadata=data['metadata']
        )
        
        auth_config = AuthConfig(
            auth_type=AuthType(data['auth_config']['auth_type']),
            credentials=data['auth_config']['credentials']
        )
        
        integration = integration_service.create_integration(
            user_id=user_id,
            config=integration_config,
            auth_config=auth_config
        )
        
        if integration:
            # Update template metrics
            registry.update_template_metrics(
                data['template_id'],
                total_installations=registry.get_template_metrics(data['template_id']).total_installations + 1
            )
            
            return APIResponse(
                data=integration,
                message=f"Integration '{data['name']}' created successfully"
            ).to_dict(), 201
        else:
            return ErrorResponse("Failed to create integration").to_dict(), 500
    
    except Exception as e:
        logger.error(f"Failed to create integration: {e}")
        return ErrorResponse("Failed to create integration").to_dict(), 500

@integration_bp.route('/<integration_id>', methods=['GET'])
@jwt_required()
@require_permission('integration:read')
@rate_limit(requests_per_minute=100)
def get_integration(integration_id: str):
    """Get specific integration"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        
        integration = integration_service.get_integration(integration_id, user_id)
        
        if not integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        return APIResponse(
            data=integration,
            message=f"Retrieved integration: {integration_id}"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to get integration {integration_id}: {e}")
        return ErrorResponse("Failed to retrieve integration").to_dict(), 500

@integration_bp.route('/<integration_id>', methods=['PUT'])
@jwt_required()
@require_permission('integration:update')
@rate_limit(requests_per_minute=20)
@audit_log('integration_update')
def update_integration(integration_id: str):
    """Update integration configuration"""
    try:
        user_id = get_jwt_identity()
        
        # Validate request data
        schema = IntegrationUpdateSchema()
        try:
            data = schema.load(request.get_json())
        except ValidationError as e:
            return ErrorResponse("Invalid update data", details=e.messages).to_dict(), 400
        
        integration_service = get_integration_service()
        
        # Check if integration exists and user has access
        existing_integration = integration_service.get_integration(integration_id, user_id)
        if not existing_integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        # Update integration
        updated_integration = integration_service.update_integration(
            integration_id=integration_id,
            user_id=user_id,
            updates=data
        )
        
        if updated_integration:
            return APIResponse(
                data=updated_integration,
                message=f"Integration updated successfully"
            ).to_dict()
        else:
            return ErrorResponse("Failed to update integration").to_dict(), 500
    
    except Exception as e:
        logger.error(f"Failed to update integration {integration_id}: {e}")
        return ErrorResponse("Failed to update integration").to_dict(), 500

@integration_bp.route('/<integration_id>', methods=['DELETE'])
@jwt_required()
@require_permission('integration:delete')
@rate_limit(requests_per_minute=10)
@audit_log('integration_delete')
def delete_integration(integration_id: str):
    """Delete integration"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        
        # Check if integration exists and user has access
        existing_integration = integration_service.get_integration(integration_id, user_id)
        if not existing_integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        # Delete integration
        success = integration_service.delete_integration(integration_id, user_id)
        
        if success:
            return APIResponse(
                message=f"Integration deleted successfully"
            ).to_dict()
        else:
            return ErrorResponse("Failed to delete integration").to_dict(), 500
    
    except Exception as e:
        logger.error(f"Failed to delete integration {integration_id}: {e}")
        return ErrorResponse("Failed to delete integration").to_dict(), 500

@integration_bp.route('/<integration_id>/test', methods=['POST'])
@jwt_required()
@require_permission('integration:test')
@rate_limit(requests_per_minute=5)
def test_integration(integration_id: str):
    """Test integration connection"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        
        # Check if integration exists and user has access
        integration = integration_service.get_integration(integration_id, user_id)
        if not integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        # Test connection
        test_result = integration_service.test_integration(integration_id, user_id)
        
        return APIResponse(
            data=test_result,
            message="Integration test completed"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to test integration {integration_id}: {e}")
        return ErrorResponse("Failed to test integration").to_dict(), 500

@integration_bp.route('/<integration_id>/execute', methods=['POST'])
@jwt_required()
@require_permission('integration:execute')
@rate_limit(requests_per_minute=30)
def execute_integration_request(integration_id: str):
    """Execute integration API request"""
    try:
        user_id = get_jwt_identity()
        
        # Validate request data
        schema = IntegrationRequestSchema()
        try:
            data = schema.load(request.get_json())
        except ValidationError as e:
            return ErrorResponse("Invalid request data", details=e.messages).to_dict(), 400
        
        integration_service = get_integration_service()
        
        # Check if integration exists and user has access
        integration = integration_service.get_integration(integration_id, user_id)
        if not integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        # Create integration request
        integration_request = IntegrationRequest(
            endpoint=data['endpoint'],
            method=data['method'],
            parameters=data['parameters'],
            data=data['data'],
            headers=data['headers'],
            timeout=data['timeout']
        )
        
        # Execute request
        response = integration_service.execute_request(
            integration_id=integration_id,
            user_id=user_id,
            request=integration_request
        )
        
        return APIResponse(
            data=asdict(response),
            message="Request executed successfully"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to execute integration request {integration_id}: {e}")
        return ErrorResponse("Failed to execute integration request").to_dict(), 500

@integration_bp.route('/<integration_id>/sync', methods=['POST'])
@jwt_required()
@require_permission('integration:sync')
@rate_limit(requests_per_minute=5)
def trigger_sync(integration_id: str):
    """Trigger manual data synchronization"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        
        # Check if integration exists and user has access
        integration = integration_service.get_integration(integration_id, user_id)
        if not integration:
            return ErrorResponse("Integration not found").to_dict(), 404
        
        # Trigger sync
        sync_result = integration_service.trigger_sync(integration_id, user_id)
        
        return APIResponse(
            data=sync_result,
            message="Data synchronization triggered"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to trigger sync for integration {integration_id}: {e}")
        return ErrorResponse("Failed to trigger synchronization").to_dict(), 500

@integration_bp.route('/statistics', methods=['GET'])
@jwt_required()
@require_permission('integration:read')
@rate_limit(requests_per_minute=30)
def get_integration_statistics():
    """Get integration statistics"""
    try:
        user_id = get_jwt_identity()
        integration_service = get_integration_service()
        registry = get_integration_registry()
        
        # Get user statistics
        user_stats = integration_service.get_user_statistics(user_id)
        
        # Get global registry statistics
        registry_stats = registry.get_statistics()
        
        return APIResponse(
            data={
                'user_statistics': user_stats,
                'registry_statistics': registry_stats
            },
            message="Retrieved integration statistics"
        ).to_dict()
    
    except Exception as e:
        logger.error(f"Failed to get integration statistics: {e}")
        return ErrorResponse("Failed to retrieve statistics").to_dict(), 500

# Error handlers
@integration_bp.errorhandler(ValidationError)
def handle_validation_error(e):
    """Handle validation errors"""
    return ErrorResponse("Validation failed", details=e.messages).to_dict(), 400

@integration_bp.errorhandler(404)
def handle_not_found(e):
    """Handle not found errors"""
    return ErrorResponse("Resource not found").to_dict(), 404

@integration_bp.errorhandler(500)
def handle_internal_error(e):
    """Handle internal server errors"""
    logger.error(f"Internal server error: {e}")
    return ErrorResponse("Internal server error").to_dict(), 500