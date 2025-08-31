"""Integration tests for workflow execution."""

import pytest
import asyncio
import json
import time
from unittest.mock import Mock, patch, AsyncMock
from concurrent.futures import ThreadPoolExecutor

from backend.services.workflow_service import WorkflowService
from backend.core.workflow_engine import WorkflowEngine
from backend.models.workflow import Workflow, WorkflowExecution


class TestWorkflowExecution:
    """Integration tests for workflow execution."""

    @pytest.fixture
    def workflow_service(self, database_manager, security_manager):
        """Create workflow service for testing."""
        return WorkflowService(database_manager, security_manager)

    @pytest.fixture
    def workflow_engine(self, database_manager):
        """Create workflow engine for testing."""
        return WorkflowEngine(database_manager)

    @pytest.fixture
    def simple_workflow(self):
        """Create a simple workflow for testing."""
        return {
            'id': 'workflow-simple',
            'name': 'Simple Test Workflow',
            'description': 'A simple workflow for testing',
            'user_id': 'user-123',
            'nodes': [
                {
                    'id': 'start',
                    'type': 'start',
                    'position': {'x': 100, 'y': 100},
                    'config': {}
                },
                {
                    'id': 'process',
                    'type': 'transform',
                    'position': {'x': 300, 'y': 100},
                    'config': {
                        'operation': 'uppercase',
                        'field': 'message'
                    }
                },
                {
                    'id': 'end',
                    'type': 'end',
                    'position': {'x': 500, 'y': 100},
                    'config': {}
                }
            ],
            'connections': [
                {
                    'source': 'start',
                    'target': 'process',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                },
                {
                    'source': 'process',
                    'target': 'end',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                }
            ],
            'is_active': True,
            'created_at': '2024-01-01T00:00:00Z',
            'updated_at': '2024-01-01T00:00:00Z'
        }

    @pytest.fixture
    def complex_workflow(self):
        """Create a complex workflow for testing."""
        return {
            'id': 'workflow-complex',
            'name': 'Complex Test Workflow',
            'description': 'A complex workflow with multiple paths',
            'user_id': 'user-123',
            'nodes': [
                {
                    'id': 'start',
                    'type': 'start',
                    'position': {'x': 100, 'y': 200},
                    'config': {}
                },
                {
                    'id': 'condition',
                    'type': 'condition',
                    'position': {'x': 300, 'y': 200},
                    'config': {
                        'field': 'value',
                        'operator': 'greater_than',
                        'threshold': 10
                    }
                },
                {
                    'id': 'path_a',
                    'type': 'transform',
                    'position': {'x': 500, 'y': 100},
                    'config': {
                        'operation': 'multiply',
                        'field': 'value',
                        'factor': 2
                    }
                },
                {
                    'id': 'path_b',
                    'type': 'transform',
                    'position': {'x': 500, 'y': 300},
                    'config': {
                        'operation': 'add',
                        'field': 'value',
                        'amount': 5
                    }
                },
                {
                    'id': 'merge',
                    'type': 'merge',
                    'position': {'x': 700, 'y': 200},
                    'config': {
                        'strategy': 'combine'
                    }
                },
                {
                    'id': 'end',
                    'type': 'end',
                    'position': {'x': 900, 'y': 200},
                    'config': {}
                }
            ],
            'connections': [
                {
                    'source': 'start',
                    'target': 'condition',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                },
                {
                    'source': 'condition',
                    'target': 'path_a',
                    'sourceHandle': 'true',
                    'targetHandle': 'input'
                },
                {
                    'source': 'condition',
                    'target': 'path_b',
                    'sourceHandle': 'false',
                    'targetHandle': 'input'
                },
                {
                    'source': 'path_a',
                    'target': 'merge',
                    'sourceHandle': 'output',
                    'targetHandle': 'input_a'
                },
                {
                    'source': 'path_b',
                    'target': 'merge',
                    'sourceHandle': 'output',
                    'targetHandle': 'input_b'
                },
                {
                    'source': 'merge',
                    'target': 'end',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                }
            ],
            'is_active': True,
            'created_at': '2024-01-01T00:00:00Z',
            'updated_at': '2024-01-01T00:00:00Z'
        }

    @pytest.fixture
    def async_workflow(self):
        """Create an async workflow for testing."""
        return {
            'id': 'workflow-async',
            'name': 'Async Test Workflow',
            'description': 'A workflow with async operations',
            'user_id': 'user-123',
            'nodes': [
                {
                    'id': 'start',
                    'type': 'start',
                    'position': {'x': 100, 'y': 100},
                    'config': {}
                },
                {
                    'id': 'api_call',
                    'type': 'api_request',
                    'position': {'x': 300, 'y': 100},
                    'config': {
                        'url': 'https://api.example.com/data',
                        'method': 'GET',
                        'timeout': 30
                    }
                },
                {
                    'id': 'process_response',
                    'type': 'transform',
                    'position': {'x': 500, 'y': 100},
                    'config': {
                        'operation': 'extract_field',
                        'field': 'data.result'
                    }
                },
                {
                    'id': 'end',
                    'type': 'end',
                    'position': {'x': 700, 'y': 100},
                    'config': {}
                }
            ],
            'connections': [
                {
                    'source': 'start',
                    'target': 'api_call',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                },
                {
                    'source': 'api_call',
                    'target': 'process_response',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                },
                {
                    'source': 'process_response',
                    'target': 'end',
                    'sourceHandle': 'output',
                    'targetHandle': 'input'
                }
            ],
            'is_active': True,
            'created_at': '2024-01-01T00:00:00Z',
            'updated_at': '2024-01-01T00:00:00Z'
        }

    def test_simple_workflow_execution(self, workflow_engine, simple_workflow):
        """Test execution of a simple linear workflow."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock node execution results
            mock_execute.side_effect = [
                {'message': 'hello world'},  # start node
                {'message': 'HELLO WORLD'},  # transform node
                {'message': 'HELLO WORLD'}   # end node
            ]
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data
            )
            
            assert result['status'] == 'completed'
            assert result['output']['message'] == 'HELLO WORLD'
            assert mock_execute.call_count == 3

    def test_complex_workflow_execution_true_path(self, workflow_engine, complex_workflow):
        """Test execution of complex workflow taking true path."""
        input_data = {'value': 15}  # Greater than 10, should take path_a
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock node execution results
            mock_execute.side_effect = [
                {'value': 15},           # start node
                {'value': 15, 'condition_result': True},  # condition node
                {'value': 30},           # path_a (multiply by 2)
                {'value': 30},           # merge node
                {'value': 30}            # end node
            ]
            
            result = workflow_engine.execute_workflow(
                complex_workflow,
                input_data
            )
            
            assert result['status'] == 'completed'
            assert result['output']['value'] == 30
            assert mock_execute.call_count == 5

    def test_complex_workflow_execution_false_path(self, workflow_engine, complex_workflow):
        """Test execution of complex workflow taking false path."""
        input_data = {'value': 5}  # Less than 10, should take path_b
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock node execution results
            mock_execute.side_effect = [
                {'value': 5},            # start node
                {'value': 5, 'condition_result': False},  # condition node
                {'value': 10},           # path_b (add 5)
                {'value': 10},           # merge node
                {'value': 10}            # end node
            ]
            
            result = workflow_engine.execute_workflow(
                complex_workflow,
                input_data
            )
            
            assert result['status'] == 'completed'
            assert result['output']['value'] == 10
            assert mock_execute.call_count == 5

    @pytest.mark.asyncio
    async def test_async_workflow_execution(self, workflow_engine, async_workflow):
        """Test execution of workflow with async operations."""
        input_data = {'request_id': '123'}
        
        with patch.object(workflow_engine, '_execute_node_async') as mock_execute:
            # Mock async node execution results
            mock_execute.side_effect = [
                {'request_id': '123'},                    # start node
                {'data': {'result': 'api_response'}},     # api_call node
                {'result': 'api_response'},               # process_response node
                {'result': 'api_response'}                # end node
            ]
            
            result = await workflow_engine.execute_workflow_async(
                async_workflow,
                input_data
            )
            
            assert result['status'] == 'completed'
            assert result['output']['result'] == 'api_response'
            assert mock_execute.call_count == 4

    def test_workflow_execution_with_error(self, workflow_engine, simple_workflow):
        """Test workflow execution with node error."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock node execution with error on second node
            mock_execute.side_effect = [
                {'message': 'hello world'},  # start node
                Exception('Node execution failed'),  # transform node error
            ]
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data
            )
            
            assert result['status'] == 'failed'
            assert 'error' in result
            assert 'Node execution failed' in result['error']

    def test_workflow_execution_timeout(self, workflow_engine, simple_workflow):
        """Test workflow execution timeout."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock slow node execution
            def slow_execution(*args, **kwargs):
                time.sleep(2)  # Simulate slow operation
                return {'message': 'processed'}
            
            mock_execute.side_effect = slow_execution
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data,
                timeout=1  # 1 second timeout
            )
            
            assert result['status'] == 'timeout'
            assert 'timeout' in result['error'].lower()

    def test_workflow_pause_resume(self, workflow_engine, simple_workflow):
        """Test workflow pause and resume functionality."""
        input_data = {'message': 'hello world'}
        execution_id = 'exec-123'
        
        # Start workflow execution
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            mock_execute.side_effect = [
                {'message': 'hello world'},  # start node
                # Pause before transform node
            ]
            
            # Execute first node
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data,
                execution_id=execution_id,
                pause_after_node='start'
            )
            
            assert result['status'] == 'paused'
            assert result['current_node'] == 'process'
            
            # Resume execution
            mock_execute.side_effect = [
                {'message': 'HELLO WORLD'},  # transform node
                {'message': 'HELLO WORLD'}   # end node
            ]
            
            resume_result = workflow_engine.resume_workflow(
                execution_id
            )
            
            assert resume_result['status'] == 'completed'
            assert resume_result['output']['message'] == 'HELLO WORLD'

    def test_workflow_stop(self, workflow_engine, simple_workflow):
        """Test workflow stop functionality."""
        input_data = {'message': 'hello world'}
        execution_id = 'exec-123'
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Start workflow
            workflow_engine.start_workflow_execution(
                simple_workflow,
                input_data,
                execution_id
            )
            
            # Stop workflow
            result = workflow_engine.stop_workflow(execution_id)
            
            assert result['status'] == 'stopped'
            assert result['execution_id'] == execution_id

    def test_concurrent_workflow_executions(self, workflow_engine, simple_workflow):
        """Test concurrent execution of multiple workflows."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            mock_execute.return_value = {'message': 'HELLO WORLD'}
            
            # Execute multiple workflows concurrently
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = []
                for i in range(3):
                    future = executor.submit(
                        workflow_engine.execute_workflow,
                        simple_workflow,
                        input_data
                    )
                    futures.append(future)
                
                # Wait for all executions to complete
                results = [future.result() for future in futures]
            
            # All executions should succeed
            assert len(results) == 3
            for result in results:
                assert result['status'] == 'completed'
                assert result['output']['message'] == 'HELLO WORLD'

    def test_workflow_execution_history(self, workflow_service, simple_workflow, mock_user):
        """Test workflow execution history tracking."""
        with patch.object(workflow_service, 'get_workflow') as mock_get:
            mock_get.return_value = simple_workflow
            
            with patch.object(workflow_service, '_execute_workflow_engine') as mock_execute:
                mock_execute.return_value = {
                    'status': 'completed',
                    'output': {'message': 'HELLO WORLD'},
                    'execution_time': 1.5
                }
                
                # Execute workflow multiple times
                for i in range(3):
                    result = workflow_service.execute_workflow(
                        simple_workflow['id'],
                        mock_user['id'],
                        {'message': f'test {i}'}
                    )
                    assert result['status'] == 'completed'
                
                # Get execution history
                history = workflow_service.get_execution_history(
                    simple_workflow['id'],
                    mock_user['id']
                )
                
                assert len(history) == 3
                for execution in history:
                    assert execution['status'] == 'completed'
                    assert 'execution_time' in execution

    def test_workflow_metrics_collection(self, workflow_service, simple_workflow, mock_user):
        """Test workflow execution metrics collection."""
        with patch.object(workflow_service, 'get_workflow') as mock_get:
            mock_get.return_value = simple_workflow
            
            with patch.object(workflow_service, '_execute_workflow_engine') as mock_execute:
                # Mock successful and failed executions
                mock_execute.side_effect = [
                    {'status': 'completed', 'execution_time': 1.2},
                    {'status': 'completed', 'execution_time': 1.8},
                    {'status': 'failed', 'error': 'Test error'},
                    {'status': 'completed', 'execution_time': 0.9}
                ]
                
                # Execute workflow multiple times
                for i in range(4):
                    workflow_service.execute_workflow(
                        simple_workflow['id'],
                        mock_user['id'],
                        {'message': f'test {i}'}
                    )
                
                # Get workflow metrics
                metrics = workflow_service.get_workflow_metrics(
                    simple_workflow['id'],
                    mock_user['id']
                )
                
                assert metrics['total_executions'] == 4
                assert metrics['successful_executions'] == 3
                assert metrics['failed_executions'] == 1
                assert metrics['success_rate'] == 0.75
                assert metrics['average_execution_time'] == pytest.approx(1.3, rel=0.1)

    def test_workflow_validation_before_execution(self, workflow_engine):
        """Test workflow validation before execution."""
        # Invalid workflow - missing connections
        invalid_workflow = {
            'id': 'invalid-workflow',
            'name': 'Invalid Workflow',
            'nodes': [
                {'id': 'start', 'type': 'start'},
                {'id': 'end', 'type': 'end'}
            ],
            'connections': []  # Missing connection
        }
        
        result = workflow_engine.execute_workflow(
            invalid_workflow,
            {'test': 'data'}
        )
        
        assert result['status'] == 'validation_error'
        assert 'validation' in result['error'].lower()

    def test_workflow_node_retry_mechanism(self, workflow_engine, simple_workflow):
        """Test node retry mechanism on failure."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            # Mock node that fails twice then succeeds
            mock_execute.side_effect = [
                {'message': 'hello world'},      # start node
                Exception('Temporary failure'),  # transform node - fail 1
                Exception('Temporary failure'),  # transform node - fail 2
                {'message': 'HELLO WORLD'},      # transform node - success
                {'message': 'HELLO WORLD'}       # end node
            ]
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data,
                retry_config={'max_retries': 3, 'retry_delay': 0.1}
            )
            
            assert result['status'] == 'completed'
            assert result['output']['message'] == 'HELLO WORLD'
            assert mock_execute.call_count == 5  # 1 + 3 + 1 (start + retries + end)

    def test_workflow_data_transformation(self, workflow_engine):
        """Test data transformation through workflow nodes."""
        transform_workflow = {
            'id': 'transform-workflow',
            'name': 'Data Transform Workflow',
            'nodes': [
                {'id': 'start', 'type': 'start'},
                {
                    'id': 'add_field',
                    'type': 'transform',
                    'config': {'operation': 'add_field', 'field': 'processed', 'value': True}
                },
                {
                    'id': 'filter',
                    'type': 'filter',
                    'config': {'condition': 'value > 0'}
                },
                {
                    'id': 'aggregate',
                    'type': 'aggregate',
                    'config': {'operation': 'sum', 'field': 'value'}
                },
                {'id': 'end', 'type': 'end'}
            ],
            'connections': [
                {'source': 'start', 'target': 'add_field'},
                {'source': 'add_field', 'target': 'filter'},
                {'source': 'filter', 'target': 'aggregate'},
                {'source': 'aggregate', 'target': 'end'}
            ]
        }
        
        input_data = {
            'items': [
                {'value': 10},
                {'value': -5},
                {'value': 20},
                {'value': 0}
            ]
        }
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            mock_execute.side_effect = [
                input_data,  # start
                {  # add_field
                    'items': [
                        {'value': 10, 'processed': True},
                        {'value': -5, 'processed': True},
                        {'value': 20, 'processed': True},
                        {'value': 0, 'processed': True}
                    ]
                },
                {  # filter
                    'items': [
                        {'value': 10, 'processed': True},
                        {'value': 20, 'processed': True}
                    ]
                },
                {'total': 30},  # aggregate
                {'total': 30}   # end
            ]
            
            result = workflow_engine.execute_workflow(
                transform_workflow,
                input_data
            )
            
            assert result['status'] == 'completed'
            assert result['output']['total'] == 30

    def test_workflow_conditional_execution(self, workflow_engine, complex_workflow):
        """Test conditional execution paths in workflow."""
        # Test both paths with different input values
        test_cases = [
            ({'value': 15}, 30),  # True path: 15 * 2 = 30
            ({'value': 5}, 10),   # False path: 5 + 5 = 10
            ({'value': 10}, 15)   # Edge case: exactly 10, should go false path
        ]
        
        for input_data, expected_output in test_cases:
            with patch.object(workflow_engine, '_execute_node') as mock_execute:
                # Determine which path based on condition
                condition_result = input_data['value'] > 10
                
                if condition_result:
                    # True path
                    mock_execute.side_effect = [
                        input_data,
                        {**input_data, 'condition_result': True},
                        {'value': input_data['value'] * 2},
                        {'value': input_data['value'] * 2},
                        {'value': input_data['value'] * 2}
                    ]
                else:
                    # False path
                    mock_execute.side_effect = [
                        input_data,
                        {**input_data, 'condition_result': False},
                        {'value': input_data['value'] + 5},
                        {'value': input_data['value'] + 5},
                        {'value': input_data['value'] + 5}
                    ]
                
                result = workflow_engine.execute_workflow(
                    complex_workflow,
                    input_data
                )
                
                assert result['status'] == 'completed'
                assert result['output']['value'] == expected_output

    def test_workflow_execution_context(self, workflow_engine, simple_workflow):
        """Test workflow execution context and state management."""
        input_data = {'message': 'hello world'}
        context = {
            'user_id': 'user-123',
            'session_id': 'session-456',
            'environment': 'test'
        }
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            def node_execution_with_context(node, data, execution_context):
                # Verify context is passed to node execution
                assert execution_context['user_id'] == 'user-123'
                assert execution_context['session_id'] == 'session-456'
                return {'message': 'HELLO WORLD'}
            
            mock_execute.side_effect = node_execution_with_context
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data,
                context=context
            )
            
            assert result['status'] == 'completed'
            assert result['context']['user_id'] == 'user-123'
            assert result['context']['session_id'] == 'session-456'

    @pytest.mark.performance
    def test_workflow_execution_performance(self, workflow_engine, simple_workflow):
        """Test workflow execution performance."""
        input_data = {'message': 'hello world'}
        
        with patch.object(workflow_engine, '_execute_node') as mock_execute:
            mock_execute.return_value = {'message': 'HELLO WORLD'}
            
            # Measure execution time
            start_time = time.time()
            
            result = workflow_engine.execute_workflow(
                simple_workflow,
                input_data
            )
            
            end_time = time.time()
            execution_time = end_time - start_time
            
            assert result['status'] == 'completed'
            assert execution_time < 1.0  # Should complete within 1 second
            assert 'execution_time' in result
            assert result['execution_time'] > 0