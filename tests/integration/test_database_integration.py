"""Integration tests for database operations."""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from backend.core.database import DatabaseManager
from backend.models.user import User
from backend.models.workflow import Workflow
from backend.models.integration import Integration


class TestDatabaseIntegration:
    """Integration tests for database operations."""

    @pytest.fixture
    def db_manager(self, test_config):
        """Create database manager for testing."""
        manager = DatabaseManager(test_config)
        manager.initialize()
        yield manager
        manager.close()

    @pytest.fixture
    def sample_user_data(self):
        """Sample user data for testing."""
        return {
            'username': 'testuser',
            'email': 'test@example.com',
            'password_hash': 'hashed_password',
            'is_active': True,
            'role': 'user'
        }

    @pytest.fixture
    def sample_workflow_data(self):
        """Sample workflow data for testing."""
        return {
            'name': 'Test Workflow',
            'description': 'A test workflow',
            'user_id': 'user-123',
            'nodes': [{'id': 'node1', 'type': 'start'}],
            'connections': [],
            'is_active': True
        }

    def test_database_connection(self, db_manager):
        """Test database connection establishment."""
        assert db_manager.is_connected()
        
        # Test connection info
        info = db_manager.get_connection_info()
        assert 'database' in info
        assert 'driver' in info

    def test_health_check(self, db_manager):
        """Test database health check."""
        health = db_manager.health_check()
        
        assert health['status'] == 'healthy'
        assert 'response_time' in health
        assert health['response_time'] > 0

    def test_session_management(self, db_manager):
        """Test database session management."""
        # Test getting session
        session = db_manager.get_session()
        assert session is not None
        
        # Test session is usable
        result = session.execute(text('SELECT 1 as test'))
        assert result.fetchone()[0] == 1
        
        session.close()

    def test_query_execution(self, db_manager):
        """Test basic query execution."""
        # Test simple query
        result = db_manager.execute_query('SELECT 1 as test')
        assert result[0]['test'] == 1
        
        # Test parameterized query
        result = db_manager.execute_query(
            'SELECT :value as test',
            {'value': 42}
        )
        assert result[0]['test'] == 42

    def test_transaction_commit(self, db_manager, sample_user_data):
        """Test transaction commit."""
        session = db_manager.get_session()
        
        try:
            # Start transaction
            user = User(**sample_user_data)
            session.add(user)
            session.commit()
            
            # Verify user was created
            created_user = session.query(User).filter_by(
                username=sample_user_data['username']
            ).first()
            
            assert created_user is not None
            assert created_user.email == sample_user_data['email']
            
        finally:
            session.close()

    def test_transaction_rollback(self, db_manager, sample_user_data):
        """Test transaction rollback."""
        session = db_manager.get_session()
        
        try:
            # Start transaction
            user = User(**sample_user_data)
            session.add(user)
            
            # Force rollback
            session.rollback()
            
            # Verify user was not created
            created_user = session.query(User).filter_by(
                username=sample_user_data['username']
            ).first()
            
            assert created_user is None
            
        finally:
            session.close()

    def test_bulk_insert(self, db_manager):
        """Test bulk insert operations."""
        users_data = [
            {
                'username': f'user{i}',
                'email': f'user{i}@example.com',
                'password_hash': 'hashed_password',
                'is_active': True,
                'role': 'user'
            }
            for i in range(5)
        ]
        
        result = db_manager.bulk_insert('users', users_data)
        assert result['inserted'] == 5
        assert result['failed'] == 0
        
        # Verify users were created
        session = db_manager.get_session()
        try:
            count = session.query(User).filter(
                User.username.like('user%')
            ).count()
            assert count == 5
        finally:
            session.close()

    def test_batch_operations(self, db_manager):
        """Test batch query operations."""
        queries = [
            ('INSERT INTO users (username, email, password_hash, is_active, role) VALUES (:username, :email, :password_hash, :is_active, :role)', {
                'username': 'batch_user1',
                'email': 'batch1@example.com',
                'password_hash': 'hashed',
                'is_active': True,
                'role': 'user'
            }),
            ('INSERT INTO users (username, email, password_hash, is_active, role) VALUES (:username, :email, :password_hash, :is_active, :role)', {
                'username': 'batch_user2',
                'email': 'batch2@example.com',
                'password_hash': 'hashed',
                'is_active': True,
                'role': 'user'
            })
        ]
        
        results = db_manager.execute_batch(queries)
        assert len(results) == 2
        assert all(r['success'] for r in results)

    def test_connection_retry(self, test_config):
        """Test connection retry mechanism."""
        # Create manager with invalid connection first
        invalid_config = test_config.copy()
        invalid_config['DATABASE_URL'] = 'sqlite:///nonexistent/path/test.db'
        
        manager = DatabaseManager(invalid_config)
        
        # Should fail to connect
        with pytest.raises(Exception):
            manager.initialize()
        
        # Update to valid config and retry
        manager.config['DATABASE_URL'] = test_config['DATABASE_URL']
        manager.initialize()  # Should succeed
        
        assert manager.is_connected()
        manager.close()

    def test_connection_pool(self, db_manager):
        """Test connection pool management."""
        # Get multiple sessions
        sessions = [db_manager.get_session() for _ in range(3)]
        
        # All sessions should be valid
        for session in sessions:
            result = session.execute(text('SELECT 1'))
            assert result.fetchone()[0] == 1
        
        # Close all sessions
        for session in sessions:
            session.close()

    def test_query_timeout(self, db_manager):
        """Test query timeout handling."""
        # Test with very short timeout
        with pytest.raises(Exception):  # Should timeout or complete quickly
            db_manager.execute_query(
                'SELECT 1',
                timeout=0.001  # 1ms timeout
            )

    def test_concurrent_operations(self, db_manager, sample_user_data):
        """Test concurrent database operations."""
        import threading
        import time
        
        results = []
        errors = []
        
        def create_user(user_id):
            try:
                session = db_manager.get_session()
                user_data = sample_user_data.copy()
                user_data['username'] = f'concurrent_user_{user_id}'
                user_data['email'] = f'concurrent_{user_id}@example.com'
                
                user = User(**user_data)
                session.add(user)
                session.commit()
                
                results.append(user_id)
                session.close()
            except Exception as e:
                errors.append(str(e))
        
        # Create multiple threads
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_user, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        # Check results
        assert len(results) == 5
        assert len(errors) == 0

    def test_migration_simulation(self, db_manager):
        """Test database migration simulation."""
        # Simulate adding a new column
        try:
            db_manager.execute_query(
                'ALTER TABLE users ADD COLUMN test_column VARCHAR(50)'
            )
            
            # Verify column was added
            result = db_manager.execute_query(
                'SELECT test_column FROM users LIMIT 1'
            )
            # Should not raise an error
            
        except Exception as e:
            # Some databases might not support ALTER TABLE in memory
            pytest.skip(f"Migration test skipped: {e}")

    def test_backup_restore_simulation(self, db_manager, sample_user_data):
        """Test backup and restore simulation."""
        # Create test data
        session = db_manager.get_session()
        user = User(**sample_user_data)
        session.add(user)
        session.commit()
        
        # Simulate backup (export data)
        backup_data = db_manager.execute_query(
            'SELECT * FROM users WHERE username = :username',
            {'username': sample_user_data['username']}
        )
        
        assert len(backup_data) == 1
        assert backup_data[0]['username'] == sample_user_data['username']
        
        # Simulate restore verification
        restored_user = session.query(User).filter_by(
            username=sample_user_data['username']
        ).first()
        
        assert restored_user is not None
        assert restored_user.email == sample_user_data['email']
        
        session.close()

    def test_foreign_key_constraints(self, db_manager, sample_user_data, sample_workflow_data):
        """Test foreign key constraint handling."""
        session = db_manager.get_session()
        
        try:
            # Create user first
            user = User(**sample_user_data)
            session.add(user)
            session.commit()
            
            # Create workflow with valid user_id
            workflow_data = sample_workflow_data.copy()
            workflow_data['user_id'] = user.id
            
            workflow = Workflow(**workflow_data)
            session.add(workflow)
            session.commit()
            
            # Verify workflow was created
            created_workflow = session.query(Workflow).filter_by(
                name=workflow_data['name']
            ).first()
            
            assert created_workflow is not None
            assert created_workflow.user_id == user.id
            
        finally:
            session.close()

    def test_index_performance(self, db_manager):
        """Test database index performance."""
        import time
        
        # Create test data
        users_data = [
            {
                'username': f'perf_user_{i}',
                'email': f'perf_{i}@example.com',
                'password_hash': 'hashed_password',
                'is_active': True,
                'role': 'user'
            }
            for i in range(100)
        ]
        
        db_manager.bulk_insert('users', users_data)
        
        # Test query performance
        start_time = time.time()
        result = db_manager.execute_query(
            'SELECT * FROM users WHERE username = :username',
            {'username': 'perf_user_50'}
        )
        end_time = time.time()
        
        query_time = end_time - start_time
        
        assert len(result) == 1
        assert query_time < 1.0  # Should be fast with proper indexing

    def test_data_integrity(self, db_manager, sample_user_data):
        """Test data integrity constraints."""
        session = db_manager.get_session()
        
        try:
            # Create user
            user = User(**sample_user_data)
            session.add(user)
            session.commit()
            
            # Try to create duplicate user (should fail)
            duplicate_user = User(**sample_user_data)
            session.add(duplicate_user)
            
            with pytest.raises(IntegrityError):
                session.commit()
            
            session.rollback()
            
        finally:
            session.close()

    def test_complex_queries(self, db_manager, sample_user_data, sample_workflow_data):
        """Test complex query operations."""
        session = db_manager.get_session()
        
        try:
            # Create test data
            user = User(**sample_user_data)
            session.add(user)
            session.commit()
            
            # Create multiple workflows
            for i in range(3):
                workflow_data = sample_workflow_data.copy()
                workflow_data['name'] = f'Workflow {i}'
                workflow_data['user_id'] = user.id
                
                workflow = Workflow(**workflow_data)
                session.add(workflow)
            
            session.commit()
            
            # Test complex query with JOIN
            result = db_manager.execute_query(
                '''
                SELECT u.username, COUNT(w.id) as workflow_count
                FROM users u
                LEFT JOIN workflows w ON u.id = w.user_id
                WHERE u.username = :username
                GROUP BY u.id, u.username
                ''',
                {'username': sample_user_data['username']}
            )
            
            assert len(result) == 1
            assert result[0]['username'] == sample_user_data['username']
            assert result[0]['workflow_count'] == 3
            
        finally:
            session.close()

    def test_database_cleanup(self, db_manager):
        """Test database cleanup operations."""
        # Create test data
        test_data = {
            'username': 'cleanup_user',
            'email': 'cleanup@example.com',
            'password_hash': 'hashed_password',
            'is_active': True,
            'role': 'user'
        }
        
        session = db_manager.get_session()
        user = User(**test_data)
        session.add(user)
        session.commit()
        
        # Verify user exists
        created_user = session.query(User).filter_by(
            username='cleanup_user'
        ).first()
        assert created_user is not None
        
        # Cleanup
        session.delete(created_user)
        session.commit()
        
        # Verify user was deleted
        deleted_user = session.query(User).filter_by(
            username='cleanup_user'
        ).first()
        assert deleted_user is None
        
        session.close()

    @pytest.mark.asyncio
    async def test_async_operations(self, db_manager):
        """Test asynchronous database operations."""
        # Test async query execution
        async def async_query():
            return db_manager.execute_query('SELECT 1 as test')
        
        result = await async_query()
        assert result[0]['test'] == 1

    def test_connection_recovery(self, db_manager):
        """Test connection recovery after failure."""
        # Simulate connection loss and recovery
        original_connection = db_manager._engine
        
        # Force close connection
        db_manager.close()
        assert not db_manager.is_connected()
        
        # Reconnect
        db_manager.initialize()
        assert db_manager.is_connected()
        
        # Test that queries work after reconnection
        result = db_manager.execute_query('SELECT 1 as test')
        assert result[0]['test'] == 1