"""Performance benchmarks for Connect by Snash framework."""

import pytest
import time
import asyncio
import statistics
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import Mock, patch
import psutil
import gc

from backend.core.database import DatabaseManager
from backend.services.workflow_service import WorkflowService
from backend.services.rag_service import RAGService
from backend.core.security import SecurityManager


class PerformanceMetrics:
    """Helper class to collect and analyze performance metrics."""
    
    def __init__(self):
        self.execution_times = []
        self.memory_usage = []
        self.cpu_usage = []
        self.start_time = None
        self.end_time = None
    
    def start_measurement(self):
        """Start performance measurement."""
        gc.collect()  # Clean up before measurement
        self.start_time = time.time()
        self.memory_usage.append(psutil.Process().memory_info().rss / 1024 / 1024)  # MB
        self.cpu_usage.append(psutil.cpu_percent())
    
    def end_measurement(self):
        """End performance measurement."""
        self.end_time = time.time()
        execution_time = self.end_time - self.start_time
        self.execution_times.append(execution_time)
        self.memory_usage.append(psutil.Process().memory_info().rss / 1024 / 1024)  # MB
        self.cpu_usage.append(psutil.cpu_percent())
        return execution_time
    
    def get_statistics(self):
        """Get performance statistics."""
        if not self.execution_times:
            return {}
        
        return {
            'execution_times': {
                'mean': statistics.mean(self.execution_times),
                'median': statistics.median(self.execution_times),
                'min': min(self.execution_times),
                'max': max(self.execution_times),
                'stdev': statistics.stdev(self.execution_times) if len(self.execution_times) > 1 else 0
            },
            'memory_usage': {
                'mean': statistics.mean(self.memory_usage),
                'max': max(self.memory_usage),
                'min': min(self.memory_usage)
            },
            'cpu_usage': {
                'mean': statistics.mean(self.cpu_usage),
                'max': max(self.cpu_usage)
            },
            'total_operations': len(self.execution_times)
        }


@pytest.mark.performance
class TestDatabasePerformance:
    """Performance tests for database operations."""
    
    @pytest.fixture
    def db_manager(self, test_config):
        """Create database manager for performance testing."""
        manager = DatabaseManager(test_config)
        manager.initialize()
        yield manager
        manager.close()
    
    def test_single_query_performance(self, db_manager):
        """Test performance of single database queries."""
        metrics = PerformanceMetrics()
        
        # Warm up
        for _ in range(10):
            db_manager.execute_query('SELECT 1')
        
        # Measure performance
        for _ in range(100):
            metrics.start_measurement()
            result = db_manager.execute_query('SELECT 1 as test')
            metrics.end_measurement()
            assert result[0]['test'] == 1
        
        stats = metrics.get_statistics()
        
        # Performance assertions
        assert stats['execution_times']['mean'] < 0.01  # Average < 10ms
        assert stats['execution_times']['max'] < 0.05   # Max < 50ms
        assert stats['execution_times']['median'] < 0.01  # Median < 10ms
        
        print(f"Single Query Performance: {stats['execution_times']}")
    
    def test_bulk_insert_performance(self, db_manager):
        """Test performance of bulk insert operations."""
        metrics = PerformanceMetrics()
        
        # Test data
        test_data = [
            {
                'username': f'perf_user_{i}',
                'email': f'perf_{i}@example.com',
                'password_hash': 'hashed_password',
                'is_active': True,
                'role': 'user'
            }
            for i in range(1000)
        ]
        
        metrics.start_measurement()
        result = db_manager.bulk_insert('users', test_data)
        execution_time = metrics.end_measurement()
        
        assert result['inserted'] == 1000
        assert execution_time < 5.0  # Should complete within 5 seconds
        
        # Calculate throughput
        throughput = 1000 / execution_time
        assert throughput > 200  # At least 200 inserts per second
        
        print(f"Bulk Insert Performance: {execution_time:.3f}s, Throughput: {throughput:.1f} ops/sec")
    
    def test_concurrent_query_performance(self, db_manager):
        """Test performance under concurrent query load."""
        metrics = PerformanceMetrics()
        num_threads = 10
        queries_per_thread = 50
        
        def execute_queries():
            thread_times = []
            for _ in range(queries_per_thread):
                start = time.time()
                result = db_manager.execute_query('SELECT 1 as test')
                end = time.time()
                thread_times.append(end - start)
                assert result[0]['test'] == 1
            return thread_times
        
        # Execute concurrent queries
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(execute_queries) for _ in range(num_threads)]
            all_times = []
            
            for future in as_completed(futures):
                thread_times = future.result()
                all_times.extend(thread_times)
        
        end_time = time.time()
        total_time = end_time - start_time
        total_queries = num_threads * queries_per_thread
        
        # Performance assertions
        avg_query_time = statistics.mean(all_times)
        throughput = total_queries / total_time
        
        assert avg_query_time < 0.05  # Average query time < 50ms
        assert throughput > 100       # At least 100 queries per second
        
        print(f"Concurrent Query Performance: {avg_query_time:.4f}s avg, {throughput:.1f} qps")
    
    def test_connection_pool_performance(self, db_manager):
        """Test connection pool performance under load."""
        metrics = PerformanceMetrics()
        
        def get_session_and_query():
            start = time.time()
            session = db_manager.get_session()
            result = session.execute(db_manager._text('SELECT 1')).fetchone()
            session.close()
            end = time.time()
            return end - start, result[0]
        
        # Test connection acquisition performance
        times = []
        for _ in range(100):
            exec_time, result = get_session_and_query()
            times.append(exec_time)
            assert result == 1
        
        avg_time = statistics.mean(times)
        max_time = max(times)
        
        assert avg_time < 0.02  # Average < 20ms
        assert max_time < 0.1   # Max < 100ms
        
        print(f"Connection Pool Performance: {avg_time:.4f}s avg, {max_time:.4f}s max")


@pytest.mark.performance
class TestWorkflowPerformance:
    """Performance tests for workflow operations."""
    
    @pytest.fixture
    def workflow_service(self, database_manager, security_manager):
        """Create workflow service for performance testing."""
        return WorkflowService(database_manager, security_manager)
    
    @pytest.fixture
    def sample_workflow(self):
        """Sample workflow for performance testing."""
        return {
            'id': 'perf-workflow',
            'name': 'Performance Test Workflow',
            'description': 'A workflow for performance testing',
            'user_id': 'user-123',
            'nodes': [
                {'id': 'start', 'type': 'start', 'config': {}},
                {'id': 'process', 'type': 'transform', 'config': {'operation': 'uppercase'}},
                {'id': 'end', 'type': 'end', 'config': {}}
            ],
            'connections': [
                {'source': 'start', 'target': 'process'},
                {'source': 'process', 'target': 'end'}
            ],
            'is_active': True
        }
    
    def test_workflow_creation_performance(self, workflow_service, sample_workflow, mock_user):
        """Test performance of workflow creation."""
        metrics = PerformanceMetrics()
        
        with patch.object(workflow_service, '_save_workflow') as mock_save:
            mock_save.return_value = 'workflow-id'
            
            # Measure workflow creation performance
            for i in range(100):
                workflow_data = sample_workflow.copy()
                workflow_data['name'] = f'Performance Workflow {i}'
                
                metrics.start_measurement()
                workflow_id = workflow_service.create_workflow(
                    mock_user['id'],
                    workflow_data
                )
                metrics.end_measurement()
                
                assert workflow_id == 'workflow-id'
        
        stats = metrics.get_statistics()
        
        assert stats['execution_times']['mean'] < 0.1   # Average < 100ms
        assert stats['execution_times']['max'] < 0.5    # Max < 500ms
        
        print(f"Workflow Creation Performance: {stats['execution_times']}")
    
    def test_workflow_execution_performance(self, workflow_service, sample_workflow, mock_user):
        """Test performance of workflow execution."""
        metrics = PerformanceMetrics()
        
        with patch.object(workflow_service, 'get_workflow') as mock_get:
            mock_get.return_value = sample_workflow
            
            with patch.object(workflow_service, '_execute_workflow_engine') as mock_execute:
                mock_execute.return_value = {
                    'status': 'completed',
                    'output': {'message': 'PROCESSED'},
                    'execution_time': 0.1
                }
                
                # Measure workflow execution performance
                for i in range(50):
                    input_data = {'message': f'test message {i}'}
                    
                    metrics.start_measurement()
                    result = workflow_service.execute_workflow(
                        sample_workflow['id'],
                        mock_user['id'],
                        input_data
                    )
                    metrics.end_measurement()
                    
                    assert result['status'] == 'completed'
        
        stats = metrics.get_statistics()
        
        assert stats['execution_times']['mean'] < 0.2   # Average < 200ms
        assert stats['execution_times']['max'] < 1.0    # Max < 1s
        
        print(f"Workflow Execution Performance: {stats['execution_times']}")
    
    def test_concurrent_workflow_execution(self, workflow_service, sample_workflow, mock_user):
        """Test performance of concurrent workflow executions."""
        num_concurrent = 10
        executions_per_thread = 10
        
        with patch.object(workflow_service, 'get_workflow') as mock_get:
            mock_get.return_value = sample_workflow
            
            with patch.object(workflow_service, '_execute_workflow_engine') as mock_execute:
                mock_execute.return_value = {
                    'status': 'completed',
                    'output': {'message': 'PROCESSED'},
                    'execution_time': 0.1
                }
                
                def execute_workflows():
                    times = []
                    for i in range(executions_per_thread):
                        start = time.time()
                        result = workflow_service.execute_workflow(
                            sample_workflow['id'],
                            mock_user['id'],
                            {'message': f'concurrent test {i}'}
                        )
                        end = time.time()
                        times.append(end - start)
                        assert result['status'] == 'completed'
                    return times
                
                start_time = time.time()
                
                with ThreadPoolExecutor(max_workers=num_concurrent) as executor:
                    futures = [executor.submit(execute_workflows) for _ in range(num_concurrent)]
                    all_times = []
                    
                    for future in as_completed(futures):
                        thread_times = future.result()
                        all_times.extend(thread_times)
                
                end_time = time.time()
                total_time = end_time - start_time
                total_executions = num_concurrent * executions_per_thread
                
                avg_execution_time = statistics.mean(all_times)
                throughput = total_executions / total_time
                
                assert avg_execution_time < 0.5  # Average < 500ms
                assert throughput > 10           # At least 10 executions per second
                
                print(f"Concurrent Workflow Performance: {avg_execution_time:.4f}s avg, {throughput:.1f} eps")


@pytest.mark.performance
class TestRAGPerformance:
    """Performance tests for RAG operations."""
    
    @pytest.fixture
    def rag_service(self, test_config):
        """Create RAG service for performance testing."""
        return RAGService(test_config)
    
    def test_document_indexing_performance(self, rag_service):
        """Test performance of document indexing."""
        metrics = PerformanceMetrics()
        
        # Test documents
        documents = [
            {
                'title': f'Test Document {i}',
                'content': f'This is test document {i} with some content for indexing performance testing. ' * 10,
                'metadata': {'type': 'test', 'index': i}
            }
            for i in range(100)
        ]
        
        with patch.object(rag_service, '_embed_text') as mock_embed:
            mock_embed.return_value = [0.1] * 768  # Mock embedding vector
            
            with patch.object(rag_service, '_store_document') as mock_store:
                mock_store.return_value = 'doc-id'
                
                # Measure document indexing performance
                for doc in documents:
                    metrics.start_measurement()
                    doc_id = rag_service.add_document(
                        doc['title'],
                        doc['content'],
                        doc['metadata']
                    )
                    metrics.end_measurement()
                    
                    assert doc_id == 'doc-id'
        
        stats = metrics.get_statistics()
        
        assert stats['execution_times']['mean'] < 0.1   # Average < 100ms per document
        assert stats['execution_times']['max'] < 0.5    # Max < 500ms
        
        throughput = 1 / stats['execution_times']['mean']
        assert throughput > 10  # At least 10 documents per second
        
        print(f"Document Indexing Performance: {stats['execution_times']}, Throughput: {throughput:.1f} docs/sec")
    
    def test_query_performance(self, rag_service):
        """Test performance of RAG queries."""
        metrics = PerformanceMetrics()
        
        queries = [
            'What is the purpose of this system?',
            'How does workflow execution work?',
            'What are the security features?',
            'How to create integrations?',
            'What is the RAG system?'
        ]
        
        with patch.object(rag_service, '_embed_text') as mock_embed:
            mock_embed.return_value = [0.1] * 768
            
            with patch.object(rag_service, '_search_similar_documents') as mock_search:
                mock_search.return_value = [
                    {'content': 'Relevant content', 'score': 0.9, 'metadata': {}}
                ]
                
                with patch.object(rag_service, '_generate_response') as mock_generate:
                    mock_generate.return_value = 'Generated response'
                    
                    # Measure query performance
                    for _ in range(20):  # Test each query multiple times
                        for query in queries:
                            metrics.start_measurement()
                            response = rag_service.query(query)
                            metrics.end_measurement()
                            
                            assert response == 'Generated response'
        
        stats = metrics.get_statistics()
        
        assert stats['execution_times']['mean'] < 1.0   # Average < 1s per query
        assert stats['execution_times']['max'] < 3.0    # Max < 3s
        
        print(f"RAG Query Performance: {stats['execution_times']}")
    
    def test_concurrent_rag_queries(self, rag_service):
        """Test performance of concurrent RAG queries."""
        num_threads = 5
        queries_per_thread = 10
        
        with patch.object(rag_service, '_embed_text') as mock_embed:
            mock_embed.return_value = [0.1] * 768
            
            with patch.object(rag_service, '_search_similar_documents') as mock_search:
                mock_search.return_value = [
                    {'content': 'Relevant content', 'score': 0.9, 'metadata': {}}
                ]
                
                with patch.object(rag_service, '_generate_response') as mock_generate:
                    mock_generate.return_value = 'Generated response'
                    
                    def execute_queries():
                        times = []
                        for i in range(queries_per_thread):
                            query = f'Test query {i}'
                            start = time.time()
                            response = rag_service.query(query)
                            end = time.time()
                            times.append(end - start)
                            assert response == 'Generated response'
                        return times
                    
                    start_time = time.time()
                    
                    with ThreadPoolExecutor(max_workers=num_threads) as executor:
                        futures = [executor.submit(execute_queries) for _ in range(num_threads)]
                        all_times = []
                        
                        for future in as_completed(futures):
                            thread_times = future.result()
                            all_times.extend(thread_times)
                    
                    end_time = time.time()
                    total_time = end_time - start_time
                    total_queries = num_threads * queries_per_thread
                    
                    avg_query_time = statistics.mean(all_times)
                    throughput = total_queries / total_time
                    
                    assert avg_query_time < 2.0  # Average < 2s per query
                    assert throughput > 5        # At least 5 queries per second
                    
                    print(f"Concurrent RAG Performance: {avg_query_time:.4f}s avg, {throughput:.1f} qps")


@pytest.mark.performance
class TestSecurityPerformance:
    """Performance tests for security operations."""
    
    @pytest.fixture
    def security_manager(self, test_config):
        """Create security manager for performance testing."""
        return SecurityManager(test_config)
    
    def test_password_hashing_performance(self, security_manager):
        """Test performance of password hashing."""
        metrics = PerformanceMetrics()
        passwords = [f'TestPassword{i}!' for i in range(50)]
        
        # Measure password hashing performance
        for password in passwords:
            metrics.start_measurement()
            hashed = security_manager.hash_password(password)
            metrics.end_measurement()
            
            assert hashed is not None
            assert len(hashed) > 0
        
        stats = metrics.get_statistics()
        
        # Password hashing should be intentionally slow for security
        assert stats['execution_times']['mean'] > 0.1   # At least 100ms (security requirement)
        assert stats['execution_times']['mean'] < 1.0   # But not too slow for UX
        
        print(f"Password Hashing Performance: {stats['execution_times']}")
    
    def test_jwt_token_performance(self, security_manager, mock_user):
        """Test performance of JWT token operations."""
        metrics = PerformanceMetrics()
        
        # Test token generation performance
        tokens = []
        for i in range(100):
            metrics.start_measurement()
            token = security_manager.generate_jwt_token(mock_user)
            metrics.end_measurement()
            
            tokens.append(token)
            assert token is not None
        
        generation_stats = metrics.get_statistics()
        
        # Reset metrics for validation testing
        metrics = PerformanceMetrics()
        
        # Test token validation performance
        for token in tokens:
            metrics.start_measurement()
            payload = security_manager.validate_jwt_token(token)
            metrics.end_measurement()
            
            assert payload is not None
            assert payload['user_id'] == mock_user['id']
        
        validation_stats = metrics.get_statistics()
        
        # Performance assertions
        assert generation_stats['execution_times']['mean'] < 0.01  # < 10ms
        assert validation_stats['execution_times']['mean'] < 0.01  # < 10ms
        
        print(f"JWT Generation Performance: {generation_stats['execution_times']}")
        print(f"JWT Validation Performance: {validation_stats['execution_times']}")
    
    def test_encryption_performance(self, security_manager):
        """Test performance of data encryption/decryption."""
        metrics = PerformanceMetrics()
        
        test_data = [
            'Short text',
            'Medium length text with some more content for testing encryption performance',
            'Very long text ' * 100,  # Large text
            json.dumps({'key': 'value', 'number': 42, 'list': [1, 2, 3, 4, 5]}),  # JSON data
        ]
        
        encrypted_data = []
        
        # Test encryption performance
        for data in test_data * 25:  # Test each data type 25 times
            metrics.start_measurement()
            encrypted = security_manager.encrypt_data(data)
            metrics.end_measurement()
            
            encrypted_data.append(encrypted)
            assert encrypted != data
        
        encryption_stats = metrics.get_statistics()
        
        # Reset metrics for decryption testing
        metrics = PerformanceMetrics()
        
        # Test decryption performance
        for encrypted in encrypted_data:
            metrics.start_measurement()
            decrypted = security_manager.decrypt_data(encrypted)
            metrics.end_measurement()
            
            assert decrypted in [str(d) for d in test_data]  # Should match original
        
        decryption_stats = metrics.get_statistics()
        
        # Performance assertions
        assert encryption_stats['execution_times']['mean'] < 0.01  # < 10ms
        assert decryption_stats['execution_times']['mean'] < 0.01  # < 10ms
        
        print(f"Encryption Performance: {encryption_stats['execution_times']}")
        print(f"Decryption Performance: {decryption_stats['execution_times']}")


@pytest.mark.performance
class TestSystemPerformance:
    """System-wide performance tests."""
    
    def test_memory_usage_under_load(self):
        """Test memory usage under sustained load."""
        initial_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        
        # Simulate sustained load
        data_structures = []
        for i in range(1000):
            # Create various data structures
            data = {
                'id': f'item-{i}',
                'data': [j for j in range(100)],
                'metadata': {'index': i, 'timestamp': time.time()}
            }
            data_structures.append(data)
            
            # Check memory every 100 iterations
            if i % 100 == 0:
                current_memory = psutil.Process().memory_info().rss / 1024 / 1024
                memory_increase = current_memory - initial_memory
                
                # Memory increase should be reasonable
                assert memory_increase < 500  # Less than 500MB increase
        
        final_memory = psutil.Process().memory_info().rss / 1024 / 1024
        total_increase = final_memory - initial_memory
        
        print(f"Memory Usage: Initial: {initial_memory:.1f}MB, Final: {final_memory:.1f}MB, Increase: {total_increase:.1f}MB")
        
        # Cleanup
        del data_structures
        gc.collect()
        
        # Memory should be released after cleanup
        after_cleanup = psutil.Process().memory_info().rss / 1024 / 1024
        assert after_cleanup < final_memory  # Some memory should be freed
    
    def test_cpu_usage_under_load(self):
        """Test CPU usage under computational load."""
        cpu_usage_samples = []
        
        def cpu_intensive_task():
            # Simulate CPU-intensive work
            result = 0
            for i in range(100000):
                result += i ** 2
            return result
        
        # Monitor CPU usage during load
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(cpu_intensive_task) for _ in range(10)]
            
            # Sample CPU usage while tasks are running
            while any(not f.done() for f in futures):
                cpu_usage_samples.append(psutil.cpu_percent(interval=0.1))
            
            # Wait for all tasks to complete
            results = [f.result() for f in futures]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        avg_cpu_usage = statistics.mean(cpu_usage_samples)
        max_cpu_usage = max(cpu_usage_samples)
        
        print(f"CPU Performance: Avg: {avg_cpu_usage:.1f}%, Max: {max_cpu_usage:.1f}%, Duration: {total_time:.2f}s")
        
        # CPU usage should be reasonable
        assert avg_cpu_usage < 90  # Average CPU usage should be manageable
        assert all(r > 0 for r in results)  # All tasks should complete successfully
    
    @pytest.mark.asyncio
    async def test_async_performance(self):
        """Test performance of async operations."""
        async def async_task(task_id, delay=0.01):
            await asyncio.sleep(delay)
            return f'Task {task_id} completed'
        
        # Test concurrent async operations
        num_tasks = 100
        start_time = time.time()
        
        tasks = [async_task(i) for i in range(num_tasks)]
        results = await asyncio.gather(*tasks)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # All tasks should complete
        assert len(results) == num_tasks
        assert all('completed' in result for result in results)
        
        # Async operations should be much faster than sequential
        # 100 tasks with 0.01s delay each = 1s sequential, but should be ~0.01s async
        assert total_time < 0.5  # Should complete in less than 0.5s
        
        throughput = num_tasks / total_time
        print(f"Async Performance: {total_time:.3f}s total, {throughput:.1f} tasks/sec")
    
    def test_stress_test_simulation(self):
        """Simulate stress test conditions."""
        metrics = PerformanceMetrics()
        errors = []
        
        def stress_operation(operation_id):
            try:
                # Simulate various operations
                start = time.time()
                
                # CPU work
                result = sum(i ** 2 for i in range(1000))
                
                # Memory allocation
                data = [i for i in range(1000)]
                
                # Cleanup
                del data
                
                end = time.time()
                return end - start, result
            except Exception as e:
                errors.append(str(e))
                return None, None
        
        # Run stress test with multiple threads
        num_operations = 200
        max_workers = 20
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(stress_operation, i) for i in range(num_operations)]
            
            completed = 0
            for future in as_completed(futures):
                exec_time, result = future.result()
                if exec_time is not None:
                    metrics.execution_times.append(exec_time)
                    completed += 1
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Performance assertions
        success_rate = completed / num_operations
        throughput = completed / total_time
        
        assert success_rate > 0.95  # At least 95% success rate
        assert len(errors) < num_operations * 0.05  # Less than 5% errors
        assert throughput > 10  # At least 10 operations per second
        
        if metrics.execution_times:
            avg_time = statistics.mean(metrics.execution_times)
            assert avg_time < 1.0  # Average operation time < 1s
        
        print(f"Stress Test: {completed}/{num_operations} completed, {success_rate:.2%} success rate, {throughput:.1f} ops/sec")
        print(f"Errors: {len(errors)}")


@pytest.mark.performance
class TestLoadTesting:
    """Load testing scenarios."""
    
    def test_gradual_load_increase(self):
        """Test system behavior under gradually increasing load."""
        def simple_operation():
            # Simulate a simple operation
            time.sleep(0.001)  # 1ms operation
            return sum(range(100))
        
        load_levels = [1, 5, 10, 20, 50]
        results = {}
        
        for load_level in load_levels:
            start_time = time.time()
            
            with ThreadPoolExecutor(max_workers=load_level) as executor:
                futures = [executor.submit(simple_operation) for _ in range(load_level * 10)]
                completed_operations = sum(1 for f in futures if f.result() is not None)
            
            end_time = time.time()
            duration = end_time - start_time
            throughput = completed_operations / duration
            
            results[load_level] = {
                'duration': duration,
                'throughput': throughput,
                'completed': completed_operations
            }
            
            print(f"Load Level {load_level}: {throughput:.1f} ops/sec, {duration:.3f}s")
        
        # System should handle increasing load reasonably
        for load_level in load_levels:
            assert results[load_level]['completed'] == load_level * 10
            assert results[load_level]['throughput'] > 0
        
        # Throughput should generally increase with load (up to a point)
        assert results[5]['throughput'] > results[1]['throughput']
    
    def test_sustained_load(self):
        """Test system behavior under sustained load."""
        duration_seconds = 10
        operations_per_second = 50
        
        def continuous_operation():
            return time.time()
        
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        completed_operations = 0
        errors = 0
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            while time.time() < end_time:
                # Submit operations at target rate
                batch_start = time.time()
                futures = []
                
                for _ in range(operations_per_second):
                    future = executor.submit(continuous_operation)
                    futures.append(future)
                
                # Wait for batch completion
                for future in futures:
                    try:
                        result = future.result(timeout=1.0)
                        if result:
                            completed_operations += 1
                    except Exception:
                        errors += 1
                
                # Maintain rate
                batch_duration = time.time() - batch_start
                if batch_duration < 1.0:
                    time.sleep(1.0 - batch_duration)
        
        actual_duration = time.time() - start_time
        actual_rate = completed_operations / actual_duration
        error_rate = errors / (completed_operations + errors) if (completed_operations + errors) > 0 else 0
        
        print(f"Sustained Load: {completed_operations} ops in {actual_duration:.1f}s, {actual_rate:.1f} ops/sec, {error_rate:.2%} error rate")
        
        # Performance assertions
        assert actual_rate > operations_per_second * 0.8  # At least 80% of target rate
        assert error_rate < 0.05  # Less than 5% error rate
        assert completed_operations > 0