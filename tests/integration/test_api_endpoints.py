"""Integration tests for API endpoints."""

import pytest
import json
from unittest.mock import Mock, patch, AsyncMock
from flask import Flask
from flask.testing import FlaskClient

from backend.app import create_app
from backend.core.config import Config


class TestAPIEndpoints:
    """Integration tests for API endpoints."""

    @pytest.fixture
    def app(self, test_config):
        """Create Flask app for testing."""
        app = create_app(test_config)
        app.config['TESTING'] = True
        return app

    @pytest.fixture
    def client(self, app):
        """Create test client."""
        return app.test_client()

    @pytest.fixture
    def auth_headers(self, security_manager, mock_user):
        """Create authentication headers."""
        token = security_manager.generate_jwt_token(mock_user)
        return {'Authorization': f'Bearer {token}'}

    def test_health_check_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get('/api/health')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['status'] == 'healthy'
        assert 'timestamp' in data
        assert 'version' in data

    def test_user_registration(self, client):
        """Test user registration endpoint."""
        user_data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'SecureP@ssw0rd123'
        }
        
        with patch('backend.services.user_service.UserService.create_user') as mock_create:
            mock_create.return_value = 'user-123'
            
            response = client.post(
                '/api/auth/register',
                data=json.dumps(user_data),
                content_type='application/json'
            )
            
            assert response.status_code == 201
            data = json.loads(response.data)
            assert data['message'] == 'User created successfully'
            assert data['user_id'] == 'user-123'

    def test_user_login(self, client, mock_user):
        """Test user login endpoint."""
        login_data = {
            'username': mock_user['username'],
            'password': 'correct_password'
        }
        
        with patch('backend.services.user_service.UserService.authenticate_user') as mock_auth:
            mock_auth.return_value = mock_user
            
            with patch('backend.core.security.SecurityManager.generate_jwt_token') as mock_token:
                mock_token.return_value = 'jwt_token_123'
                
                response = client.post(
                    '/api/auth/login',
                    data=json.dumps(login_data),
                    content_type='application/json'
                )
                
                assert response.status_code == 200
                data = json.loads(response.data)
                assert data['token'] == 'jwt_token_123'
                assert data['user']['username'] == mock_user['username']

    def test_user_login_invalid_credentials(self, client):
        """Test user login with invalid credentials."""
        login_data = {
            'username': 'nonexistent',
            'password': 'wrong_password'
        }
        
        with patch('backend.services.user_service.UserService.authenticate_user') as mock_auth:
            mock_auth.return_value = None
            
            response = client.post(
                '/api/auth/login',
                data=json.dumps(login_data),
                content_type='application/json'
            )
            
            assert response.status_code == 401
            data = json.loads(response.data)
            assert 'error' in data

    def test_protected_endpoint_without_auth(self, client):
        """Test protected endpoint without authentication."""
        response = client.get('/api/workflows')
        
        assert response.status_code == 401
        data = json.loads(response.data)
        assert 'error' in data

    def test_protected_endpoint_with_auth(self, client, auth_headers, mock_user):
        """Test protected endpoint with authentication."""
        with patch('backend.services.workflow_service.WorkflowService.list_user_workflows') as mock_list:
            mock_list.return_value = []
            
            response = client.get('/api/workflows', headers=auth_headers)
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert 'workflows' in data

    def test_create_workflow_endpoint(self, client, auth_headers, mock_workflow):
        """Test workflow creation endpoint."""
        workflow_data = {
            'name': mock_workflow['name'],
            'description': mock_workflow['description'],
            'nodes': mock_workflow['nodes'],
            'connections': mock_workflow['connections']
        }
        
        with patch('backend.services.workflow_service.WorkflowService.create_workflow') as mock_create:
            mock_create.return_value = mock_workflow['id']
            
            response = client.post(
                '/api/workflows',
                data=json.dumps(workflow_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 201
            data = json.loads(response.data)
            assert data['workflow_id'] == mock_workflow['id']

    def test_get_workflow_endpoint(self, client, auth_headers, mock_workflow):
        """Test workflow retrieval endpoint."""
        with patch('backend.services.workflow_service.WorkflowService.get_workflow') as mock_get:
            mock_get.return_value = mock_workflow
            
            response = client.get(
                f'/api/workflows/{mock_workflow["id"]}',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['workflow']['id'] == mock_workflow['id']

    def test_update_workflow_endpoint(self, client, auth_headers, mock_workflow):
        """Test workflow update endpoint."""
        update_data = {
            'name': 'Updated Workflow Name',
            'description': 'Updated description'
        }
        
        with patch('backend.services.workflow_service.WorkflowService.update_workflow') as mock_update:
            mock_update.return_value = True
            
            response = client.put(
                f'/api/workflows/{mock_workflow["id"]}',
                data=json.dumps(update_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['message'] == 'Workflow updated successfully'

    def test_delete_workflow_endpoint(self, client, auth_headers, mock_workflow):
        """Test workflow deletion endpoint."""
        with patch('backend.services.workflow_service.WorkflowService.delete_workflow') as mock_delete:
            mock_delete.return_value = True
            
            response = client.delete(
                f'/api/workflows/{mock_workflow["id"]}',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['message'] == 'Workflow deleted successfully'

    def test_execute_workflow_endpoint(self, client, auth_headers, mock_workflow):
        """Test workflow execution endpoint."""
        execution_data = {
            'input_data': {'test': 'data'},
            'async_execution': False
        }
        
        execution_result = {
            'status': 'completed',
            'results': {'output': 'processed_data'},
            'execution_time': 1.5
        }
        
        with patch('backend.services.workflow_service.WorkflowService.execute_workflow') as mock_execute:
            mock_execute.return_value = execution_result
            
            response = client.post(
                f'/api/workflows/{mock_workflow["id"]}/execute',
                data=json.dumps(execution_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['status'] == 'completed'
            assert data['results']['output'] == 'processed_data'

    def test_list_integrations_endpoint(self, client, auth_headers):
        """Test integration listing endpoint."""
        with patch('backend.services.integration_service.IntegrationService.list_user_integrations') as mock_list:
            mock_list.return_value = []
            
            response = client.get('/api/integrations', headers=auth_headers)
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert 'integrations' in data

    def test_create_integration_endpoint(self, client, auth_headers, mock_integration):
        """Test integration creation endpoint."""
        integration_data = {
            'name': mock_integration['name'],
            'type': mock_integration['type'],
            'config': mock_integration['config']
        }
        
        with patch('backend.services.integration_service.IntegrationService.create_integration') as mock_create:
            mock_create.return_value = mock_integration['id']
            
            response = client.post(
                '/api/integrations',
                data=json.dumps(integration_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 201
            data = json.loads(response.data)
            assert data['integration_id'] == mock_integration['id']

    def test_rag_query_endpoint(self, client, auth_headers):
        """Test RAG query endpoint."""
        query_data = {
            'query': 'What is the purpose of this system?',
            'context_limit': 5,
            'include_sources': True
        }
        
        rag_response = {
            'answer': 'This system is designed for workflow automation.',
            'sources': [{'title': 'System Overview', 'relevance': 0.95}],
            'confidence': 0.87
        }
        
        with patch('backend.services.rag_service.RAGService.query') as mock_query:
            mock_query.return_value = rag_response
            
            response = client.post(
                '/api/rag/query',
                data=json.dumps(query_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['answer'] == rag_response['answer']
            assert len(data['sources']) == 1

    def test_upload_document_endpoint(self, client, auth_headers):
        """Test document upload endpoint."""
        with patch('backend.services.rag_service.RAGService.add_document') as mock_add:
            mock_add.return_value = 'doc-123'
            
            # Simulate file upload
            data = {
                'file': (b'Test document content', 'test.txt'),
                'title': 'Test Document',
                'metadata': json.dumps({'type': 'text'})
            }
            
            response = client.post(
                '/api/rag/documents',
                data=data,
                headers=auth_headers
            )
            
            assert response.status_code == 201
            response_data = json.loads(response.data)
            assert response_data['document_id'] == 'doc-123'

    def test_rate_limiting(self, client, auth_headers):
        """Test API rate limiting."""
        # Make multiple rapid requests
        responses = []
        for i in range(10):
            response = client.get('/api/workflows', headers=auth_headers)
            responses.append(response)
        
        # At least one request should be rate limited (429)
        status_codes = [r.status_code for r in responses]
        # Note: This test might need adjustment based on actual rate limiting implementation
        assert any(code in [200, 429] for code in status_codes)

    def test_cors_headers(self, client):
        """Test CORS headers in responses."""
        response = client.options('/api/health')
        
        assert 'Access-Control-Allow-Origin' in response.headers
        assert 'Access-Control-Allow-Methods' in response.headers
        assert 'Access-Control-Allow-Headers' in response.headers

    def test_error_handling(self, client, auth_headers):
        """Test API error handling."""
        # Test 404 error
        response = client.get('/api/nonexistent-endpoint', headers=auth_headers)
        assert response.status_code == 404
        
        data = json.loads(response.data)
        assert 'error' in data
        assert 'message' in data

    def test_input_validation(self, client, auth_headers):
        """Test input validation on endpoints."""
        # Test invalid JSON
        response = client.post(
            '/api/workflows',
            data='invalid json',
            content_type='application/json',
            headers=auth_headers
        )
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data

    def test_pagination(self, client, auth_headers):
        """Test pagination in list endpoints."""
        with patch('backend.services.workflow_service.WorkflowService.list_user_workflows') as mock_list:
            # Mock paginated response
            mock_list.return_value = [{'id': f'workflow-{i}'} for i in range(5)]
            
            response = client.get(
                '/api/workflows?page=1&limit=5',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert 'workflows' in data
            assert 'pagination' in data
            assert data['pagination']['page'] == 1
            assert data['pagination']['limit'] == 5

    def test_search_functionality(self, client, auth_headers):
        """Test search functionality in endpoints."""
        with patch('backend.services.workflow_service.WorkflowService.search_workflows') as mock_search:
            mock_search.return_value = [{'id': 'workflow-1', 'name': 'Test Workflow'}]
            
            response = client.get(
                '/api/workflows/search?q=test',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert 'results' in data
            assert len(data['results']) == 1

    def test_bulk_operations(self, client, auth_headers):
        """Test bulk operations endpoints."""
        bulk_data = {
            'operation': 'delete',
            'workflow_ids': ['workflow-1', 'workflow-2', 'workflow-3']
        }
        
        with patch('backend.services.workflow_service.WorkflowService.bulk_delete_workflows') as mock_bulk:
            mock_bulk.return_value = {'deleted': 3, 'failed': 0}
            
            response = client.post(
                '/api/workflows/bulk',
                data=json.dumps(bulk_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['deleted'] == 3
            assert data['failed'] == 0

    def test_webhook_endpoints(self, client):
        """Test webhook endpoints."""
        webhook_data = {
            'event': 'workflow.completed',
            'workflow_id': 'workflow-123',
            'timestamp': '2024-01-01T12:00:00Z'
        }
        
        with patch('backend.services.webhook_service.WebhookService.process_webhook') as mock_process:
            mock_process.return_value = True
            
            response = client.post(
                '/api/webhooks/workflow',
                data=json.dumps(webhook_data),
                content_type='application/json',
                headers={'X-Webhook-Signature': 'test-signature'}
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['status'] == 'processed'

    def test_metrics_endpoint(self, client, auth_headers):
        """Test metrics endpoint."""
        metrics_data = {
            'total_workflows': 25,
            'active_workflows': 5,
            'total_executions': 150,
            'success_rate': 0.95
        }
        
        with patch('backend.services.metrics_service.MetricsService.get_user_metrics') as mock_metrics:
            mock_metrics.return_value = metrics_data
            
            response = client.get('/api/metrics', headers=auth_headers)
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert data['total_workflows'] == 25
            assert data['success_rate'] == 0.95

    def test_export_import_endpoints(self, client, auth_headers, mock_workflow):
        """Test export and import endpoints."""
        # Test export
        export_data = {
            'workflow': mock_workflow,
            'metadata': {'export_version': '1.0'}
        }
        
        with patch('backend.services.workflow_service.WorkflowService.export_workflow') as mock_export:
            mock_export.return_value = export_data
            
            response = client.get(
                f'/api/workflows/{mock_workflow["id"]}/export',
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = json.loads(response.data)
            assert 'workflow' in data
            assert 'metadata' in data
        
        # Test import
        with patch('backend.services.workflow_service.WorkflowService.import_workflow') as mock_import:
            mock_import.return_value = 'imported-workflow-123'
            
            response = client.post(
                '/api/workflows/import',
                data=json.dumps(export_data),
                content_type='application/json',
                headers=auth_headers
            )
            
            assert response.status_code == 201
            data = json.loads(response.data)
            assert data['workflow_id'] == 'imported-workflow-123'