"""Unit tests for DatabaseManager."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime

from backend.core.database import DatabaseManager
from backend.core.config import Config


class TestDatabaseManager:
    """Test cases for DatabaseManager."""

    @pytest.fixture
    def db_config(self):
        """Create test database configuration."""
        config = Config()
        config.DATABASE_URL = "sqlite:///:memory:"
        config.DATABASE_POOL_SIZE = 5
        config.DATABASE_MAX_OVERFLOW = 10
        config.DATABASE_POOL_TIMEOUT = 30
        return config

    @pytest.fixture
    def db_manager(self, db_config):
        """Create DatabaseManager instance for testing."""
        return DatabaseManager(db_config)

    def test_initialization(self, db_manager, db_config):
        """Test DatabaseManager initialization."""
        assert db_manager.config == db_config
        assert db_manager.database_url == db_config.DATABASE_URL
        assert db_manager.pool_size == db_config.DATABASE_POOL_SIZE
        assert db_manager.max_overflow == db_config.DATABASE_MAX_OVERFLOW

    @pytest.mark.asyncio
    async def test_initialize_connection(self, db_manager):
        """Test database connection initialization."""
        await db_manager.initialize()
        
        assert db_manager.engine is not None
        assert db_manager.session_factory is not None
        assert db_manager.is_connected is True

    @pytest.mark.asyncio
    async def test_close_connection(self, db_manager):
        """Test database connection closure."""
        await db_manager.initialize()
        await db_manager.close()
        
        assert db_manager.is_connected is False

    @pytest.mark.asyncio
    async def test_get_session(self, db_manager):
        """Test database session creation."""
        await db_manager.initialize()
        
        async with db_manager.get_session() as session:
            assert session is not None
            # Test that session is properly configured
            assert hasattr(session, 'execute')
            assert hasattr(session, 'commit')
            assert hasattr(session, 'rollback')

    @pytest.mark.asyncio
    async def test_execute_query(self, db_manager):
        """Test query execution."""
        await db_manager.initialize()
        
        # Test simple query
        query = "SELECT 1 as test_value"
        result = await db_manager.execute_query(query)
        
        assert result is not None
        assert len(result) == 1
        assert result[0]['test_value'] == 1

    @pytest.mark.asyncio
    async def test_execute_query_with_params(self, db_manager):
        """Test parameterized query execution."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE test_table (id INTEGER, name TEXT)"
        )
        
        # Insert test data with parameters
        await db_manager.execute_query(
            "INSERT INTO test_table (id, name) VALUES (?, ?)",
            params=(1, "test_name")
        )
        
        # Query with parameters
        result = await db_manager.execute_query(
            "SELECT * FROM test_table WHERE id = ?",
            params=(1,)
        )
        
        assert len(result) == 1
        assert result[0]['id'] == 1
        assert result[0]['name'] == "test_name"

    @pytest.mark.asyncio
    async def test_execute_many(self, db_manager):
        """Test batch query execution."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE batch_test (id INTEGER, value TEXT)"
        )
        
        # Batch insert
        data = [(1, "value1"), (2, "value2"), (3, "value3")]
        await db_manager.execute_many(
            "INSERT INTO batch_test (id, value) VALUES (?, ?)",
            data
        )
        
        # Verify batch insert
        result = await db_manager.execute_query(
            "SELECT COUNT(*) as count FROM batch_test"
        )
        assert result[0]['count'] == 3

    @pytest.mark.asyncio
    async def test_transaction_commit(self, db_manager):
        """Test transaction commit."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE transaction_test (id INTEGER, data TEXT)"
        )
        
        # Test successful transaction
        async with db_manager.transaction() as tx:
            await tx.execute(
                "INSERT INTO transaction_test (id, data) VALUES (?, ?)",
                (1, "test_data")
            )
            # Transaction should commit automatically
        
        # Verify data was committed
        result = await db_manager.execute_query(
            "SELECT * FROM transaction_test WHERE id = 1"
        )
        assert len(result) == 1
        assert result[0]['data'] == "test_data"

    @pytest.mark.asyncio
    async def test_transaction_rollback(self, db_manager):
        """Test transaction rollback."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE rollback_test (id INTEGER PRIMARY KEY, data TEXT)"
        )
        
        # Test transaction rollback
        try:
            async with db_manager.transaction() as tx:
                await tx.execute(
                    "INSERT INTO rollback_test (id, data) VALUES (?, ?)",
                    (1, "test_data")
                )
                # Force an error to trigger rollback
                raise Exception("Intentional error for rollback test")
        except Exception:
            pass  # Expected exception
        
        # Verify data was rolled back
        result = await db_manager.execute_query(
            "SELECT COUNT(*) as count FROM rollback_test"
        )
        assert result[0]['count'] == 0

    @pytest.mark.asyncio
    async def test_connection_pool_management(self, db_manager):
        """Test connection pool management."""
        await db_manager.initialize()
        
        # Test multiple concurrent sessions
        sessions = []
        for i in range(3):
            session = db_manager.get_session()
            sessions.append(session)
        
        # All sessions should be valid
        for session in sessions:
            async with session as s:
                result = await s.execute("SELECT 1")
                assert result is not None

    @pytest.mark.asyncio
    async def test_health_check(self, db_manager):
        """Test database health check."""
        await db_manager.initialize()
        
        health_status = await db_manager.health_check()
        
        assert health_status['status'] == 'healthy'
        assert 'connection_pool' in health_status
        assert 'response_time' in health_status
        assert health_status['response_time'] >= 0

    @pytest.mark.asyncio
    async def test_health_check_unhealthy(self, db_manager):
        """Test health check when database is unhealthy."""
        # Don't initialize the database
        health_status = await db_manager.health_check()
        
        assert health_status['status'] == 'unhealthy'
        assert 'error' in health_status

    @pytest.mark.asyncio
    async def test_get_connection_info(self, db_manager):
        """Test getting connection information."""
        await db_manager.initialize()
        
        info = await db_manager.get_connection_info()
        
        assert 'database_url' in info
        assert 'pool_size' in info
        assert 'active_connections' in info
        assert 'total_connections' in info
        assert info['pool_size'] == db_manager.pool_size

    @pytest.mark.asyncio
    async def test_execute_raw_sql(self, db_manager):
        """Test raw SQL execution."""
        await db_manager.initialize()
        
        # Test DDL
        await db_manager.execute_raw(
            "CREATE TABLE raw_test (id INTEGER, name TEXT)"
        )
        
        # Test DML
        await db_manager.execute_raw(
            "INSERT INTO raw_test VALUES (1, 'test')"
        )
        
        # Test query
        result = await db_manager.execute_query(
            "SELECT * FROM raw_test"
        )
        assert len(result) == 1
        assert result[0]['name'] == 'test'

    @pytest.mark.asyncio
    async def test_bulk_insert(self, db_manager):
        """Test bulk insert operations."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE bulk_test (id INTEGER, value TEXT, created_at TIMESTAMP)"
        )
        
        # Prepare bulk data
        bulk_data = [
            {'id': i, 'value': f'value_{i}', 'created_at': datetime.utcnow()}
            for i in range(100)
        ]
        
        # Perform bulk insert
        await db_manager.bulk_insert('bulk_test', bulk_data)
        
        # Verify bulk insert
        result = await db_manager.execute_query(
            "SELECT COUNT(*) as count FROM bulk_test"
        )
        assert result[0]['count'] == 100

    @pytest.mark.asyncio
    async def test_query_with_timeout(self, db_manager):
        """Test query execution with timeout."""
        await db_manager.initialize()
        
        # Test normal query with timeout
        result = await db_manager.execute_query_with_timeout(
            "SELECT 1 as value",
            timeout=5.0
        )
        assert result[0]['value'] == 1

    @pytest.mark.asyncio
    async def test_connection_retry(self, db_manager):
        """Test connection retry mechanism."""
        with patch.object(db_manager, '_create_engine') as mock_create:
            # First call fails, second succeeds
            mock_create.side_effect = [Exception("Connection failed"), Mock()]
            
            # Should retry and succeed
            await db_manager.initialize_with_retry(max_retries=2)
            
            assert mock_create.call_count == 2

    @pytest.mark.asyncio
    async def test_database_migration(self, db_manager):
        """Test database migration functionality."""
        await db_manager.initialize()
        
        # Test migration execution
        migrations = [
            "CREATE TABLE migration_test (id INTEGER PRIMARY KEY)",
            "ALTER TABLE migration_test ADD COLUMN name TEXT",
            "INSERT INTO migration_test (id, name) VALUES (1, 'test')"
        ]
        
        await db_manager.run_migrations(migrations)
        
        # Verify migration results
        result = await db_manager.execute_query(
            "SELECT * FROM migration_test WHERE id = 1"
        )
        assert len(result) == 1
        assert result[0]['name'] == 'test'

    @pytest.mark.asyncio
    async def test_connection_cleanup(self, db_manager):
        """Test connection cleanup on errors."""
        await db_manager.initialize()
        
        # Simulate connection error
        with patch.object(db_manager, 'execute_query', side_effect=Exception("DB Error")):
            with pytest.raises(Exception):
                await db_manager.execute_query("SELECT 1")
        
        # Connection should still be healthy after error
        health = await db_manager.health_check()
        assert health['status'] == 'healthy'

    @pytest.mark.asyncio
    async def test_concurrent_operations(self, db_manager):
        """Test concurrent database operations."""
        await db_manager.initialize()
        
        # Create test table
        await db_manager.execute_query(
            "CREATE TABLE concurrent_test (id INTEGER, thread_id INTEGER)"
        )
        
        # Run concurrent operations
        async def insert_data(thread_id):
            for i in range(10):
                await db_manager.execute_query(
                    "INSERT INTO concurrent_test (id, thread_id) VALUES (?, ?)",
                    params=(i, thread_id)
                )
        
        # Run 3 concurrent tasks
        tasks = [insert_data(i) for i in range(3)]
        await asyncio.gather(*tasks)
        
        # Verify all data was inserted
        result = await db_manager.execute_query(
            "SELECT COUNT(*) as count FROM concurrent_test"
        )
        assert result[0]['count'] == 30  # 3 threads * 10 inserts each

    def test_connection_string_parsing(self, db_manager):
        """Test database connection string parsing."""
        test_urls = [
            "postgresql://user:pass@localhost:5432/dbname",
            "mysql://user:pass@localhost:3306/dbname",
            "sqlite:///path/to/database.db",
            "sqlite:///:memory:"
        ]
        
        for url in test_urls:
            parsed = db_manager.parse_database_url(url)
            assert 'scheme' in parsed
            assert parsed['scheme'] in ['postgresql', 'mysql', 'sqlite']

    @pytest.mark.asyncio
    async def test_backup_and_restore(self, db_manager, temp_dir):
        """Test database backup and restore functionality."""
        await db_manager.initialize()
        
        # Create test data
        await db_manager.execute_query(
            "CREATE TABLE backup_test (id INTEGER, data TEXT)"
        )
        await db_manager.execute_query(
            "INSERT INTO backup_test VALUES (1, 'test_data')"
        )
        
        # Create backup
        backup_path = temp_dir / "test_backup.sql"
        await db_manager.create_backup(str(backup_path))
        
        assert backup_path.exists()
        assert backup_path.stat().st_size > 0
        
        # Test restore (would require a separate database instance)
        # This is a simplified test
        backup_content = backup_path.read_text()
        assert "backup_test" in backup_content
        assert "test_data" in backup_content