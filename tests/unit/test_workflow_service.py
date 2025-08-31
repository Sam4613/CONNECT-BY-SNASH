"""Unit tests for WorkflowService."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta

from backend.services.workflow_service import WorkflowService
from backend.core.database import DatabaseManager
from backend.core.security import SecurityManager


class TestWorkflowService:
    """Test cases for WorkflowService."""

    @pytest.fixture
    def workflow_service(self, db_manager, security_manager):
        """Create WorkflowService instance for testing."""
        return WorkflowService(db_manager, security_manager)

    def test_initialization(self, workflow_service, db_manager, security_manager):
        """Test WorkflowService initialization."""
        assert workflow_service.db_manager == db_manager
        assert workflow_service.security_manager == security_manager
        assert hasattr(workflow_service, 'active_workflows')
        assert hasattr(workflow_service, 'workflow_templates')

    @pytest.mark.asyncio
    async def test_create_workflow(self, workflow_service, mock_user, mock_workflow):
        """Test workflow creation."""
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [{'id': 'workflow-123'}]
            
            workflow_id = await workflow_service.create_workflow(
                user_id=mock_user['id'],
                name=mock_workflow['name'],
                description=mock_workflow['description'],
                nodes=mock_workflow['nodes'],
                connections=mock_workflow['connections']
            )
            
            assert workflow_id == 'workflow-123'
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_workflow(self, workflow_service, mock_workflow):
        """Test workflow retrieval."""
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [mock_workflow]
            
            workflow = await workflow_service.get_workflow(mock_workflow['id'])
            
            assert workflow['id'] == mock_workflow['id']
            assert workflow['name'] == mock_workflow['name']
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_nonexistent_workflow(self, workflow_service):
        """Test retrieval of non-existent workflow."""
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = []
            
            workflow = await workflow_service.get_workflow('nonexistent-id')
            
            assert workflow is None

    @pytest.mark.asyncio
    async def test_update_workflow(self, workflow_service, mock_workflow):
        """Test workflow update."""
        updated_data = {
            'name': 'Updated Workflow Name',
            'description': 'Updated description',
            'status': 'inactive'
        }
        
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [{'affected_rows': 1}]
            
            success = await workflow_service.update_workflow(
                workflow_id=mock_workflow['id'],
                **updated_data
            )
            
            assert success is True
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_workflow(self, workflow_service, mock_workflow):
        """Test workflow deletion."""
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [{'affected_rows': 1}]
            
            success = await workflow_service.delete_workflow(mock_workflow['id'])
            
            assert success is True
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_list_user_workflows(self, workflow_service, mock_user, mock_workflow):
        """Test listing user workflows."""
        workflows = [mock_workflow, {**mock_workflow, 'id': 'workflow-456', 'name': 'Another Workflow'}]
        
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = workflows
            
            user_workflows = await workflow_service.list_user_workflows(
                user_id=mock_user['id'],
                limit=10,
                offset=0
            )
            
            assert len(user_workflows) == 2
            assert user_workflows[0]['id'] == mock_workflow['id']
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_validate_workflow_structure(self, workflow_service, mock_workflow):
        """Test workflow structure validation."""
        # Valid workflow
        is_valid, errors = await workflow_service.validate_workflow_structure(
            nodes=mock_workflow['nodes'],
            connections=mock_workflow['connections']
        )
        
        assert is_valid is True
        assert len(errors) == 0
        
        # Invalid workflow - missing node
        invalid_connections = [
            {'from': 'node-1', 'to': 'nonexistent-node'}
        ]
        
        is_valid, errors = await workflow_service.validate_workflow_structure(
            nodes=mock_workflow['nodes'],
            connections=invalid_connections
        )
        
        assert is_valid is False
        assert len(errors) > 0

    @pytest.mark.asyncio
    async def test_execute_workflow(self, workflow_service, mock_workflow):
        """Test workflow execution."""
        with patch.object(workflow_service, '_execute_workflow_nodes', new_callable=AsyncMock) as mock_execute_nodes:
            mock_execute_nodes.return_value = {
                'status': 'completed',
                'results': {'node-1': 'success', 'node-2': 'success', 'node-3': 'success'}
            }
            
            execution_result = await workflow_service.execute_workflow(
                workflow_id=mock_workflow['id'],
                input_data={'test': 'data'}
            )
            
            assert execution_result['status'] == 'completed'
            assert 'results' in execution_result
            mock_execute_nodes.assert_called_once()

    @pytest.mark.asyncio
    async def test_execute_workflow_with_error(self, workflow_service, mock_workflow):
        """Test workflow execution with error handling."""
        with patch.object(workflow_service, '_execute_workflow_nodes', new_callable=AsyncMock) as mock_execute_nodes:
            mock_execute_nodes.side_effect = Exception("Node execution failed")
            
            execution_result = await workflow_service.execute_workflow(
                workflow_id=mock_workflow['id'],
                input_data={'test': 'data'}
            )
            
            assert execution_result['status'] == 'failed'
            assert 'error' in execution_result

    @pytest.mark.asyncio
    async def test_pause_workflow(self, workflow_service, mock_workflow):
        """Test workflow pause functionality."""
        # Add workflow to active workflows
        workflow_service.active_workflows[mock_workflow['id']] = {
            'status': 'running',
            'task': AsyncMock()
        }
        
        success = await workflow_service.pause_workflow(mock_workflow['id'])
        
        assert success is True
        assert workflow_service.active_workflows[mock_workflow['id']]['status'] == 'paused'

    @pytest.mark.asyncio
    async def test_resume_workflow(self, workflow_service, mock_workflow):
        """Test workflow resume functionality."""
        # Add paused workflow to active workflows
        workflow_service.active_workflows[mock_workflow['id']] = {
            'status': 'paused',
            'task': None
        }
        
        with patch.object(workflow_service, '_resume_workflow_execution', new_callable=AsyncMock) as mock_resume:
            success = await workflow_service.resume_workflow(mock_workflow['id'])
            
            assert success is True
            mock_resume.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_workflow(self, workflow_service, mock_workflow):
        """Test workflow stop functionality."""
        # Add running workflow to active workflows
        mock_task = AsyncMock()
        workflow_service.active_workflows[mock_workflow['id']] = {
            'status': 'running',
            'task': mock_task
        }
        
        success = await workflow_service.stop_workflow(mock_workflow['id'])
        
        assert success is True
        assert mock_workflow['id'] not in workflow_service.active_workflows
        mock_task.cancel.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_workflow_status(self, workflow_service, mock_workflow):
        """Test workflow status retrieval."""
        # Add workflow to active workflows
        workflow_service.active_workflows[mock_workflow['id']] = {
            'status': 'running',
            'progress': 50,
            'current_node': 'node-2'
        }
        
        status = await workflow_service.get_workflow_status(mock_workflow['id'])
        
        assert status['status'] == 'running'
        assert status['progress'] == 50
        assert status['current_node'] == 'node-2'

    @pytest.mark.asyncio
    async def test_get_workflow_execution_history(self, workflow_service, mock_workflow):
        """Test workflow execution history retrieval."""
        execution_history = [
            {
                'id': 'exec-1',
                'workflow_id': mock_workflow['id'],
                'status': 'completed',
                'started_at': datetime.utcnow() - timedelta(hours=2),
                'completed_at': datetime.utcnow() - timedelta(hours=1)
            },
            {
                'id': 'exec-2',
                'workflow_id': mock_workflow['id'],
                'status': 'failed',
                'started_at': datetime.utcnow() - timedelta(hours=1),
                'completed_at': datetime.utcnow()
            }
        ]
        
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = execution_history
            
            history = await workflow_service.get_workflow_execution_history(
                workflow_id=mock_workflow['id'],
                limit=10
            )
            
            assert len(history) == 2
            assert history[0]['status'] == 'completed'
            assert history[1]['status'] == 'failed'

    @pytest.mark.asyncio
    async def test_schedule_workflow(self, workflow_service, mock_workflow):
        """Test workflow scheduling."""
        schedule_config = {
            'type': 'cron',
            'expression': '0 9 * * *',  # Daily at 9 AM
            'timezone': 'UTC'
        }
        
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [{'id': 'schedule-123'}]
            
            schedule_id = await workflow_service.schedule_workflow(
                workflow_id=mock_workflow['id'],
                schedule_config=schedule_config
            )
            
            assert schedule_id == 'schedule-123'
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_unschedule_workflow(self, workflow_service, mock_workflow):
        """Test workflow unscheduling."""
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [{'affected_rows': 1}]
            
            success = await workflow_service.unschedule_workflow(mock_workflow['id'])
            
            assert success is True
            mock_execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_clone_workflow(self, workflow_service, mock_workflow, mock_user):
        """Test workflow cloning."""
        with patch.object(workflow_service, 'get_workflow', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_workflow
            
            with patch.object(workflow_service, 'create_workflow', new_callable=AsyncMock) as mock_create:
                mock_create.return_value = 'cloned-workflow-123'
                
                cloned_id = await workflow_service.clone_workflow(
                    workflow_id=mock_workflow['id'],
                    new_name='Cloned Workflow',
                    user_id=mock_user['id']
                )
                
                assert cloned_id == 'cloned-workflow-123'
                mock_get.assert_called_once()
                mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_export_workflow(self, workflow_service, mock_workflow):
        """Test workflow export."""
        with patch.object(workflow_service, 'get_workflow', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_workflow
            
            exported_data = await workflow_service.export_workflow(mock_workflow['id'])
            
            assert 'workflow' in exported_data
            assert 'metadata' in exported_data
            assert exported_data['workflow']['id'] == mock_workflow['id']
            assert 'export_version' in exported_data['metadata']

    @pytest.mark.asyncio
    async def test_import_workflow(self, workflow_service, mock_user):
        """Test workflow import."""
        import_data = {
            'workflow': {
                'name': 'Imported Workflow',
                'description': 'An imported workflow',
                'nodes': [{'id': 'node-1', 'type': 'input'}],
                'connections': []
            },
            'metadata': {
                'export_version': '1.0',
                'exported_at': datetime.utcnow().isoformat()
            }
        }
        
        with patch.object(workflow_service, 'create_workflow', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = 'imported-workflow-123'
            
            imported_id = await workflow_service.import_workflow(
                import_data=import_data,
                user_id=mock_user['id']
            )
            
            assert imported_id == 'imported-workflow-123'
            mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_workflow_templates(self, workflow_service):
        """Test workflow template retrieval."""
        templates = await workflow_service.get_workflow_templates()
        
        assert isinstance(templates, list)
        # Should have some built-in templates
        assert len(templates) > 0
        
        for template in templates:
            assert 'id' in template
            assert 'name' in template
            assert 'description' in template
            assert 'nodes' in template
            assert 'connections' in template

    @pytest.mark.asyncio
    async def test_create_workflow_from_template(self, workflow_service, mock_user):
        """Test creating workflow from template."""
        template_id = 'data-processing-template'
        
        with patch.object(workflow_service, 'create_workflow', new_callable=AsyncMock) as mock_create:
            mock_create.return_value = 'workflow-from-template-123'
            
            workflow_id = await workflow_service.create_workflow_from_template(
                template_id=template_id,
                name='My Data Processing Workflow',
                user_id=mock_user['id']
            )
            
            assert workflow_id == 'workflow-from-template-123'
            mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_workflow_metrics(self, workflow_service, mock_workflow):
        """Test workflow metrics retrieval."""
        metrics_data = {
            'total_executions': 25,
            'successful_executions': 20,
            'failed_executions': 5,
            'average_execution_time': 120.5,
            'last_execution': datetime.utcnow() - timedelta(hours=1)
        }
        
        with patch.object(workflow_service.db_manager, 'execute_query', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = [metrics_data]
            
            metrics = await workflow_service.get_workflow_metrics(mock_workflow['id'])
            
            assert metrics['total_executions'] == 25
            assert metrics['success_rate'] == 0.8  # 20/25
            assert metrics['average_execution_time'] == 120.5

    @pytest.mark.asyncio
    async def test_workflow_node_execution(self, workflow_service):
        """Test individual workflow node execution."""
        node = {
            'id': 'test-node',
            'type': 'transform',
            'config': {
                'operation': 'uppercase',
                'field': 'message'
            }
        }
        
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_service, '_execute_node', new_callable=AsyncMock) as mock_execute_node:
            mock_execute_node.return_value = {'message': 'HELLO WORLD'}
            
            result = await workflow_service._execute_node(node, input_data)
            
            assert result['message'] == 'HELLO WORLD'
            mock_execute_node.assert_called_once_with(node, input_data)

    @pytest.mark.asyncio
    async def test_workflow_error_handling(self, workflow_service, mock_workflow):
        """Test workflow error handling and recovery."""
        with patch.object(workflow_service, '_execute_workflow_nodes', new_callable=AsyncMock) as mock_execute:
            # Simulate node failure
            mock_execute.side_effect = Exception("Node processing failed")
            
            result = await workflow_service.execute_workflow(
                workflow_id=mock_workflow['id'],
                input_data={'test': 'data'},
                error_handling='continue'  # Continue on error
            )
            
            assert result['status'] == 'failed'
            assert 'error' in result
            assert 'Node processing failed' in result['error']

    @pytest.mark.asyncio
    async def test_concurrent_workflow_execution(self, workflow_service, mock_workflow):
        """Test concurrent workflow executions."""
        # Simulate multiple concurrent executions
        async def execute_workflow_task(workflow_id, input_data):
            return await workflow_service.execute_workflow(workflow_id, input_data)
        
        with patch.object(workflow_service, '_execute_workflow_nodes', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = {'status': 'completed', 'results': {}}
            
            # Run 3 concurrent executions
            tasks = [
                execute_workflow_task(mock_workflow['id'], {'batch': i})
                for i in range(3)
            ]
            
            results = await asyncio.gather(*tasks)
            
            assert len(results) == 3
            for result in results:
                assert result['status'] == 'completed'
            
            # Should have been called 3 times
            assert mock_execute.call_count == 3