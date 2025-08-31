# Connect by Snash - Data Protection
# Advanced Data Protection and Privacy Management System

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import shutil
import sqlite3
import threading
import time
import uuid
import zlib
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable, AsyncGenerator

# Cryptographic imports
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    from cryptography.hazmat.backends import default_backend
    from cryptography.fernet import Fernet
except ImportError:
    print("Warning: cryptography library not found. Install with: pip install cryptography")
    # Fallback implementations would go here

# Import security components
from .encryption_manager import EncryptionManager, KeyType
from .audit_logger import AuditLogger, EventType, EventCategory, EventSeverity

class DataClassification(str, Enum):
    """Data classification levels"""
    PUBLIC = "public"                    # Publicly available data
    INTERNAL = "internal"                # Internal use only
    CONFIDENTIAL = "confidential"        # Confidential data
    RESTRICTED = "restricted"            # Highly restricted data
    TOP_SECRET = "top_secret"           # Top secret data

class DataType(str, Enum):
    """Types of data for protection"""
    PERSONAL_DATA = "personal_data"      # PII, personal information
    FINANCIAL_DATA = "financial_data"    # Financial records, payment info
    HEALTH_DATA = "health_data"         # Medical records, health info
    BIOMETRIC_DATA = "biometric_data"   # Biometric identifiers
    LOCATION_DATA = "location_data"     # GPS, location information
    COMMUNICATION_DATA = "communication_data"  # Messages, emails
    BEHAVIORAL_DATA = "behavioral_data" # User behavior, analytics
    TECHNICAL_DATA = "technical_data"   # System logs, technical info
    BUSINESS_DATA = "business_data"     # Business secrets, IP
    LEGAL_DATA = "legal_data"           # Legal documents, contracts

class ProtectionLevel(str, Enum):
    """Data protection levels"""
    NONE = "none"                       # No protection
    BASIC = "basic"                     # Basic encryption
    STANDARD = "standard"               # Standard protection
    ENHANCED = "enhanced"               # Enhanced protection
    MAXIMUM = "maximum"                 # Maximum protection
    QUANTUM_SAFE = "quantum_safe"       # Quantum-resistant protection

class DataState(str, Enum):
    """Data lifecycle states"""
    CREATED = "created"                 # Data created
    ACTIVE = "active"                   # Data in active use
    ARCHIVED = "archived"               # Data archived
    QUARANTINED = "quarantined"         # Data quarantined
    SCHEDULED_DELETION = "scheduled_deletion"  # Scheduled for deletion
    DELETED = "deleted"                 # Data deleted
    PURGED = "purged"                   # Data permanently purged

class AccessType(str, Enum):
    """Data access types"""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXPORT = "export"
    SHARE = "share"
    MODIFY = "modify"
    COPY = "copy"
    PRINT = "print"

class ComplianceRegulation(str, Enum):
    """Compliance regulations"""
    GDPR = "gdpr"                       # General Data Protection Regulation
    CCPA = "ccpa"                       # California Consumer Privacy Act
    HIPAA = "hipaa"                     # Health Insurance Portability and Accountability Act
    SOX = "sox"                         # Sarbanes-Oxley Act
    PCI_DSS = "pci_dss"                # Payment Card Industry Data Security Standard
    ISO_27001 = "iso_27001"            # ISO/IEC 27001
    NIST = "nist"                       # NIST Cybersecurity Framework
    FERPA = "ferpa"                     # Family Educational Rights and Privacy Act

@dataclass
class DataRecord:
    """Data record with protection metadata"""
    record_id: str
    created_at: datetime
    updated_at: datetime
    
    # Data information
    data_type: DataType
    classification: DataClassification
    protection_level: ProtectionLevel
    state: DataState
    
    # Content
    data: bytes
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Protection information
    encryption_key_id: Optional[str] = None
    checksum: Optional[str] = None
    
    # Ownership and access
    owner_id: str = ""
    created_by: str = ""
    
    # Compliance
    compliance_tags: Set[ComplianceRegulation] = field(default_factory=set)
    retention_period: Optional[timedelta] = None
    deletion_date: Optional[datetime] = None
    
    # Access tracking
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    last_accessed_by: Optional[str] = None
    
    def calculate_checksum(self) -> str:
        """Calculate data checksum"""
        return hashlib.sha256(self.data).hexdigest()
    
    def verify_integrity(self) -> bool:
        """Verify data integrity"""
        if not self.checksum:
            return True
        return self.checksum == self.calculate_checksum()
    
    def is_expired(self) -> bool:
        """Check if data has expired"""
        if not self.deletion_date:
            return False
        return datetime.utcnow() > self.deletion_date
    
    def update_access(self, user_id: str):
        """Update access information"""
        self.access_count += 1
        self.last_accessed = datetime.utcnow()
        self.last_accessed_by = user_id
        self.updated_at = datetime.utcnow()

@dataclass
class DataAccessRequest:
    """Data access request"""
    request_id: str
    timestamp: datetime
    
    # Request details
    user_id: str
    record_id: str
    access_type: AccessType
    
    # Context
    purpose: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Authorization
    authorized: bool = False
    authorized_by: Optional[str] = None
    authorization_reason: Optional[str] = None
    
    # Audit trail
    processed_at: Optional[datetime] = None
    processing_duration: Optional[float] = None

@dataclass
class DataRetentionPolicy:
    """Data retention policy"""
    policy_id: str
    name: str
    description: str
    
    # Scope
    data_types: Set[DataType]
    classifications: Set[DataClassification]
    compliance_regulations: Set[ComplianceRegulation]
    
    # Retention rules
    retention_period: timedelta
    auto_delete: bool = True
    
    # Conditions
    conditions: Dict[str, Any] = field(default_factory=dict)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = ""
    active: bool = True

@dataclass
class DataMaskingRule:
    """Data masking rule"""
    rule_id: str
    name: str
    description: str
    
    # Scope
    data_types: Set[DataType]
    field_patterns: List[str]  # Regex patterns for field names
    
    # Masking configuration
    masking_type: str  # "redaction", "substitution", "shuffling", "encryption"
    masking_character: str = "*"
    preserve_length: bool = True
    preserve_format: bool = False
    
    # Conditions
    conditions: Dict[str, Any] = field(default_factory=dict)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    active: bool = True

class DataMasking:
    """Data masking and anonymization"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.rules: Dict[str, DataMaskingRule] = {}
    
    def add_rule(self, rule: DataMaskingRule):
        """Add masking rule"""
        self.rules[rule.rule_id] = rule
        self.logger.info(f"Added masking rule: {rule.name}")
    
    def remove_rule(self, rule_id: str):
        """Remove masking rule"""
        if rule_id in self.rules:
            del self.rules[rule_id]
            self.logger.info(f"Removed masking rule: {rule_id}")
    
    def mask_data(self, data: Dict[str, Any], data_type: DataType) -> Dict[str, Any]:
        """Apply masking rules to data"""
        
        masked_data = data.copy()
        
        # Find applicable rules
        applicable_rules = [
            rule for rule in self.rules.values()
            if rule.active and data_type in rule.data_types
        ]
        
        for rule in applicable_rules:
            for field_pattern in rule.field_patterns:
                for field_name in data.keys():
                    if self._matches_pattern(field_name, field_pattern):
                        masked_data[field_name] = self._apply_masking(
                            str(data[field_name]),
                            rule
                        )
        
        return masked_data
    
    def _matches_pattern(self, field_name: str, pattern: str) -> bool:
        """Check if field name matches pattern"""
        import re
        try:
            return bool(re.match(pattern, field_name, re.IGNORECASE))
        except re.error:
            return field_name.lower() == pattern.lower()
    
    def _apply_masking(self, value: str, rule: DataMaskingRule) -> str:
        """Apply masking to value"""
        
        if rule.masking_type == "redaction":
            if rule.preserve_length:
                return rule.masking_character * len(value)
            else:
                return rule.masking_character * 3
        
        elif rule.masking_type == "substitution":
            # Replace with fake data (simplified)
            if "email" in rule.field_patterns[0].lower():
                return "masked@example.com"
            elif "phone" in rule.field_patterns[0].lower():
                return "***-***-****"
            else:
                return "[MASKED]"
        
        elif rule.masking_type == "shuffling":
            # Shuffle characters
            chars = list(value)
            import random
            random.shuffle(chars)
            return ''.join(chars)
        
        elif rule.masking_type == "encryption":
            # Simple encryption (in real implementation, use proper encryption)
            return base64.b64encode(value.encode()).decode()[:len(value)]
        
        return value

class DataEncryption:
    """Data encryption and decryption"""
    
    def __init__(self, encryption_manager: EncryptionManager):
        self.logger = logging.getLogger(__name__)
        self.encryption_manager = encryption_manager
        
        # Encryption algorithms by protection level
        self.algorithms = {
            ProtectionLevel.BASIC: "AES-128-CBC",
            ProtectionLevel.STANDARD: "AES-256-CBC",
            ProtectionLevel.ENHANCED: "AES-256-GCM",
            ProtectionLevel.MAXIMUM: "ChaCha20-Poly1305",
            ProtectionLevel.QUANTUM_SAFE: "AES-256-GCM"  # Would use post-quantum algorithms
        }
    
    def encrypt_data(
        self,
        data: bytes,
        protection_level: ProtectionLevel,
        key_id: Optional[str] = None
    ) -> Tuple[bytes, str]:
        """Encrypt data
        
        Args:
            data: Data to encrypt
            protection_level: Protection level
            key_id: Optional key ID to use
            
        Returns:
            Tuple[bytes, str]: Encrypted data and key ID
        """
        
        try:
            # Get or generate encryption key
            if key_id:
                key = self.encryption_manager.get_key(key_id)
                if not key:
                    raise ValueError(f"Key {key_id} not found")
            else:
                # Generate new key
                algorithm = self.algorithms[protection_level]
                key_id = self.encryption_manager.generate_key(
                    KeyType.SYMMETRIC,
                    algorithm=algorithm,
                    usage=["encrypt", "decrypt"]
                )
                key = self.encryption_manager.get_key(key_id)
            
            # Encrypt data
            algorithm = self.algorithms[protection_level]
            encrypted_data = self.encryption_manager.encrypt(
                data,
                key.key_data,
                algorithm=algorithm
            )
            
            return encrypted_data.data, key_id
            
        except Exception as e:
            self.logger.error(f"Failed to encrypt data: {str(e)}")
            raise
    
    def decrypt_data(self, encrypted_data: bytes, key_id: str) -> bytes:
        """Decrypt data
        
        Args:
            encrypted_data: Encrypted data
            key_id: Key ID
            
        Returns:
            bytes: Decrypted data
        """
        
        try:
            # Get encryption key
            key = self.encryption_manager.get_key(key_id)
            if not key:
                raise ValueError(f"Key {key_id} not found")
            
            # Create encrypted data object
            encrypted_obj = type('EncryptedData', (), {
                'data': encrypted_data,
                'nonce': b'',  # Would be extracted from encrypted data
                'tag': b''     # Would be extracted from encrypted data
            })()
            
            # Decrypt data
            decrypted_data = self.encryption_manager.decrypt(
                encrypted_obj,
                key.key_data
            )
            
            return decrypted_data
            
        except Exception as e:
            self.logger.error(f"Failed to decrypt data: {str(e)}")
            raise

class DataStorage:
    """Secure data storage with encryption"""
    
    def __init__(self, storage_path: str, encryption_manager: EncryptionManager):
        self.logger = logging.getLogger(__name__)
        self.storage_path = Path(storage_path)
        self.encryption_manager = encryption_manager
        
        # Create storage directory
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        self.db_path = self.storage_path / "data_records.db"
        self._init_database()
        
        # Data encryption
        self.data_encryption = DataEncryption(encryption_manager)
        
        # Thread lock for database operations
        self.db_lock = threading.Lock()
    
    def _init_database(self):
        """Initialize SQLite database"""
        
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS data_records (
                    record_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    data_type TEXT NOT NULL,
                    classification TEXT NOT NULL,
                    protection_level TEXT NOT NULL,
                    state TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    encryption_key_id TEXT,
                    checksum TEXT,
                    metadata TEXT,
                    compliance_tags TEXT,
                    retention_period INTEGER,
                    deletion_date TEXT,
                    access_count INTEGER DEFAULT 0,
                    last_accessed TEXT,
                    last_accessed_by TEXT,
                    file_path TEXT
                )
            """)
            
            # Create indexes
            conn.execute("CREATE INDEX IF NOT EXISTS idx_data_type ON data_records(data_type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_classification ON data_records(classification)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_owner ON data_records(owner_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_state ON data_records(state)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_deletion_date ON data_records(deletion_date)")
            
            conn.commit()
    
    def store_data(self, record: DataRecord) -> str:
        """Store data record
        
        Args:
            record: Data record to store
            
        Returns:
            str: Record ID
        """
        
        try:
            # Encrypt data if protection level requires it
            if record.protection_level != ProtectionLevel.NONE:
                encrypted_data, key_id = self.data_encryption.encrypt_data(
                    record.data,
                    record.protection_level,
                    record.encryption_key_id
                )
                record.encryption_key_id = key_id
                data_to_store = encrypted_data
            else:
                data_to_store = record.data
            
            # Calculate checksum
            record.checksum = record.calculate_checksum()
            
            # Store data file
            file_path = self.storage_path / f"{record.record_id}.dat"
            with open(file_path, 'wb') as f:
                f.write(data_to_store)
            
            # Store metadata in database
            with self.db_lock:
                with sqlite3.connect(str(self.db_path)) as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO data_records (
                            record_id, created_at, updated_at, data_type, classification,
                            protection_level, state, owner_id, created_by, encryption_key_id,
                            checksum, metadata, compliance_tags, retention_period,
                            deletion_date, access_count, last_accessed, last_accessed_by,
                            file_path
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record.record_id,
                        record.created_at.isoformat(),
                        record.updated_at.isoformat(),
                        record.data_type,
                        record.classification,
                        record.protection_level,
                        record.state,
                        record.owner_id,
                        record.created_by,
                        record.encryption_key_id,
                        record.checksum,
                        json.dumps(record.metadata),
                        json.dumps(list(record.compliance_tags)),
                        record.retention_period.total_seconds() if record.retention_period else None,
                        record.deletion_date.isoformat() if record.deletion_date else None,
                        record.access_count,
                        record.last_accessed.isoformat() if record.last_accessed else None,
                        record.last_accessed_by,
                        str(file_path)
                    ))
                    conn.commit()
            
            self.logger.info(f"Stored data record: {record.record_id}")
            return record.record_id
            
        except Exception as e:
            self.logger.error(f"Failed to store data record: {str(e)}")
            raise
    
    def retrieve_data(self, record_id: str, user_id: str) -> Optional[DataRecord]:
        """Retrieve data record
        
        Args:
            record_id: Record ID
            user_id: User requesting data
            
        Returns:
            Optional[DataRecord]: Data record or None if not found
        """
        
        try:
            # Get metadata from database
            with self.db_lock:
                with sqlite3.connect(str(self.db_path)) as conn:
                    cursor = conn.execute(
                        "SELECT * FROM data_records WHERE record_id = ?",
                        (record_id,)
                    )
                    row = cursor.fetchone()
            
            if not row:
                return None
            
            # Parse database row
            (
                record_id, created_at, updated_at, data_type, classification,
                protection_level, state, owner_id, created_by, encryption_key_id,
                checksum, metadata, compliance_tags, retention_period,
                deletion_date, access_count, last_accessed, last_accessed_by,
                file_path
            ) = row
            
            # Load data file
            if not os.path.exists(file_path):
                self.logger.error(f"Data file not found: {file_path}")
                return None
            
            with open(file_path, 'rb') as f:
                stored_data = f.read()
            
            # Decrypt data if encrypted
            if encryption_key_id:
                data = self.data_encryption.decrypt_data(stored_data, encryption_key_id)
            else:
                data = stored_data
            
            # Create data record
            record = DataRecord(
                record_id=record_id,
                created_at=datetime.fromisoformat(created_at),
                updated_at=datetime.fromisoformat(updated_at),
                data_type=DataType(data_type),
                classification=DataClassification(classification),
                protection_level=ProtectionLevel(protection_level),
                state=DataState(state),
                data=data,
                owner_id=owner_id,
                created_by=created_by,
                encryption_key_id=encryption_key_id,
                checksum=checksum,
                metadata=json.loads(metadata) if metadata else {},
                compliance_tags=set(json.loads(compliance_tags)) if compliance_tags else set(),
                retention_period=timedelta(seconds=retention_period) if retention_period else None,
                deletion_date=datetime.fromisoformat(deletion_date) if deletion_date else None,
                access_count=access_count,
                last_accessed=datetime.fromisoformat(last_accessed) if last_accessed else None,
                last_accessed_by=last_accessed_by
            )
            
            # Verify integrity
            if not record.verify_integrity():
                self.logger.error(f"Data integrity check failed for record: {record_id}")
                return None
            
            # Update access information
            record.update_access(user_id)
            self._update_access_info(record)
            
            return record
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve data record {record_id}: {str(e)}")
            return None
    
    def delete_data(self, record_id: str, user_id: str, permanent: bool = False) -> bool:
        """Delete data record
        
        Args:
            record_id: Record ID
            user_id: User deleting data
            permanent: Whether to permanently delete
            
        Returns:
            bool: Success status
        """
        
        try:
            # Get record metadata
            with self.db_lock:
                with sqlite3.connect(str(self.db_path)) as conn:
                    cursor = conn.execute(
                        "SELECT file_path, state FROM data_records WHERE record_id = ?",
                        (record_id,)
                    )
                    row = cursor.fetchone()
            
            if not row:
                self.logger.warning(f"Record not found for deletion: {record_id}")
                return False
            
            file_path, current_state = row
            
            if permanent:
                # Permanent deletion
                
                # Securely delete file
                if os.path.exists(file_path):
                    self._secure_delete_file(file_path)
                
                # Remove from database
                with self.db_lock:
                    with sqlite3.connect(str(self.db_path)) as conn:
                        conn.execute(
                            "DELETE FROM data_records WHERE record_id = ?",
                            (record_id,)
                        )
                        conn.commit()
                
                self.logger.info(f"Permanently deleted data record: {record_id}")
            else:
                # Soft deletion
                with self.db_lock:
                    with sqlite3.connect(str(self.db_path)) as conn:
                        conn.execute(
                            "UPDATE data_records SET state = ?, updated_at = ? WHERE record_id = ?",
                            (DataState.DELETED, datetime.utcnow().isoformat(), record_id)
                        )
                        conn.commit()
                
                self.logger.info(f"Soft deleted data record: {record_id}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to delete data record {record_id}: {str(e)}")
            return False
    
    def _update_access_info(self, record: DataRecord):
        """Update access information in database"""
        
        try:
            with self.db_lock:
                with sqlite3.connect(str(self.db_path)) as conn:
                    conn.execute(
                        """
                        UPDATE data_records 
                        SET access_count = ?, last_accessed = ?, last_accessed_by = ?, updated_at = ?
                        WHERE record_id = ?
                        """,
                        (
                            record.access_count,
                            record.last_accessed.isoformat() if record.last_accessed else None,
                            record.last_accessed_by,
                            record.updated_at.isoformat(),
                            record.record_id
                        )
                    )
                    conn.commit()
        except Exception as e:
            self.logger.error(f"Failed to update access info: {str(e)}")
    
    def _secure_delete_file(self, file_path: str, passes: int = 3):
        """Securely delete file by overwriting"""
        
        try:
            if not os.path.exists(file_path):
                return
            
            file_size = os.path.getsize(file_path)
            
            with open(file_path, 'r+b') as f:
                for _ in range(passes):
                    # Overwrite with random data
                    f.seek(0)
                    f.write(secrets.token_bytes(file_size))
                    f.flush()
                    os.fsync(f.fileno())
            
            # Remove file
            os.remove(file_path)
            
        except Exception as e:
            self.logger.error(f"Failed to securely delete file {file_path}: {str(e)}")
    
    def list_records(
        self,
        owner_id: Optional[str] = None,
        data_type: Optional[DataType] = None,
        classification: Optional[DataClassification] = None,
        state: Optional[DataState] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List data records
        
        Args:
            owner_id: Filter by owner
            data_type: Filter by data type
            classification: Filter by classification
            state: Filter by state
            limit: Maximum number of records
            
        Returns:
            List[Dict[str, Any]]: Record metadata
        """
        
        try:
            query = "SELECT * FROM data_records WHERE 1=1"
            params = []
            
            if owner_id:
                query += " AND owner_id = ?"
                params.append(owner_id)
            
            if data_type:
                query += " AND data_type = ?"
                params.append(data_type)
            
            if classification:
                query += " AND classification = ?"
                params.append(classification)
            
            if state:
                query += " AND state = ?"
                params.append(state)
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            with self.db_lock:
                with sqlite3.connect(str(self.db_path)) as conn:
                    cursor = conn.execute(query, params)
                    rows = cursor.fetchall()
            
            records = []
            for row in rows:
                (
                    record_id, created_at, updated_at, data_type, classification,
                    protection_level, state, owner_id, created_by, encryption_key_id,
                    checksum, metadata, compliance_tags, retention_period,
                    deletion_date, access_count, last_accessed, last_accessed_by,
                    file_path
                ) = row
                
                records.append({
                    "record_id": record_id,
                    "created_at": created_at,
                    "updated_at": updated_at,
                    "data_type": data_type,
                    "classification": classification,
                    "protection_level": protection_level,
                    "state": state,
                    "owner_id": owner_id,
                    "created_by": created_by,
                    "metadata": json.loads(metadata) if metadata else {},
                    "compliance_tags": json.loads(compliance_tags) if compliance_tags else [],
                    "retention_period": retention_period,
                    "deletion_date": deletion_date,
                    "access_count": access_count,
                    "last_accessed": last_accessed,
                    "last_accessed_by": last_accessed_by
                })
            
            return records
            
        except Exception as e:
            self.logger.error(f"Failed to list records: {str(e)}")
            return []

class DataProtection:
    """Advanced Data Protection and Privacy Management System for Snash.World Security Framework
    
    Provides comprehensive data protection capabilities:
    - Data classification and protection levels
    - Encryption and secure storage
    - Data masking and anonymization
    - Access control and audit trails
    - Compliance management (GDPR, CCPA, HIPAA, etc.)
    - Data retention and lifecycle management
    - Privacy controls and consent management
    """
    
    def __init__(
        self,
        storage_path: str,
        encryption_manager: EncryptionManager,
        audit_logger: Optional[AuditLogger] = None
    ):
        self.logger = logging.getLogger(__name__)
        self.encryption_manager = encryption_manager
        self.audit_logger = audit_logger
        
        # Initialize components
        self.storage = DataStorage(storage_path, encryption_manager)
        self.masking = DataMasking()
        
        # Policies and rules
        self.retention_policies: Dict[str, DataRetentionPolicy] = {}
        self.access_requests: Dict[str, DataAccessRequest] = {}
        
        # Configuration
        self.default_classification = DataClassification.INTERNAL
        self.default_protection_level = ProtectionLevel.STANDARD
        
        # Statistics
        self.stats = {
            "records_created": 0,
            "records_accessed": 0,
            "records_deleted": 0,
            "access_requests": 0,
            "compliance_violations": 0,
            "data_breaches": 0
        }
        
        # Background tasks
        self.cleanup_task: Optional[asyncio.Task] = None
        
        self.logger.info("DataProtection initialized")
    
    async def start(self):
        """Start data protection system"""
        
        try:
            self.logger.info("Starting data protection system")
            
            # Start background tasks
            self.cleanup_task = asyncio.create_task(self._cleanup_expired_data())
            
            self.logger.info("Data protection system started")
            
        except Exception as e:
            self.logger.error(f"Failed to start data protection system: {str(e)}")
            raise
    
    async def stop(self):
        """Stop data protection system"""
        
        try:
            self.logger.info("Stopping data protection system")
            
            # Cancel cleanup task
            if self.cleanup_task:
                self.cleanup_task.cancel()
                try:
                    await self.cleanup_task
                except asyncio.CancelledError:
                    pass
            
            self.logger.info("Data protection system stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping data protection system: {str(e)}")
    
    def create_data_record(
        self,
        data: bytes,
        data_type: DataType,
        owner_id: str,
        created_by: str,
        classification: Optional[DataClassification] = None,
        protection_level: Optional[ProtectionLevel] = None,
        metadata: Optional[Dict[str, Any]] = None,
        compliance_tags: Optional[Set[ComplianceRegulation]] = None,
        retention_period: Optional[timedelta] = None
    ) -> str:
        """Create protected data record
        
        Args:
            data: Data to protect
            data_type: Type of data
            owner_id: Data owner
            created_by: User creating record
            classification: Data classification
            protection_level: Protection level
            metadata: Additional metadata
            compliance_tags: Compliance regulations
            retention_period: Data retention period
            
        Returns:
            str: Record ID
        """
        
        try:
            # Set defaults
            if classification is None:
                classification = self.default_classification
            
            if protection_level is None:
                protection_level = self.default_protection_level
            
            # Generate record ID
            record_id = f"data_{uuid.uuid4().hex}"
            
            # Calculate deletion date
            deletion_date = None
            if retention_period:
                deletion_date = datetime.utcnow() + retention_period
            
            # Create data record
            record = DataRecord(
                record_id=record_id,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                data_type=data_type,
                classification=classification,
                protection_level=protection_level,
                state=DataState.CREATED,
                data=data,
                owner_id=owner_id,
                created_by=created_by,
                metadata=metadata or {},
                compliance_tags=compliance_tags or set(),
                retention_period=retention_period,
                deletion_date=deletion_date
            )
            
            # Store record
            stored_id = self.storage.store_data(record)
            
            # Update statistics
            self.stats["records_created"] += 1
            
            # Log creation
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.DATA_CREATED,
                    category=EventCategory.DATA_ACCESS,
                    severity=EventSeverity.INFO,
                    message=f"Data record created: {record_id}",
                    user_id=created_by,
                    metadata={
                        "record_id": record_id,
                        "data_type": data_type,
                        "classification": classification,
                        "protection_level": protection_level,
                        "owner_id": owner_id,
                        "data_size": len(data)
                    }
                )
            
            self.logger.info(
                f"Created data record {record_id} for {owner_id} "
                f"({data_type}, {classification}, {protection_level})"
            )
            
            return stored_id
            
        except Exception as e:
            self.logger.error(f"Failed to create data record: {str(e)}")
            raise
    
    def access_data(
        self,
        record_id: str,
        user_id: str,
        access_type: AccessType,
        purpose: str,
        ip_address: Optional[str] = None,
        mask_data: bool = False
    ) -> Optional[Union[DataRecord, Dict[str, Any]]]:
        """Access protected data
        
        Args:
            record_id: Record ID
            user_id: User accessing data
            access_type: Type of access
            purpose: Purpose of access
            ip_address: User IP address
            mask_data: Whether to apply data masking
            
        Returns:
            Optional[Union[DataRecord, Dict[str, Any]]]: Data record or masked data
        """
        
        try:
            # Create access request
            request = DataAccessRequest(
                request_id=f"req_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                user_id=user_id,
                record_id=record_id,
                access_type=access_type,
                purpose=purpose,
                ip_address=ip_address
            )
            
            # Authorize access (simplified - would integrate with authorization system)
            request.authorized = True
            request.authorized_by = "system"
            request.authorization_reason = "Authorized access"
            
            start_time = time.time()
            
            # Retrieve data
            record = self.storage.retrieve_data(record_id, user_id)
            
            if not record:
                self.logger.warning(f"Data record not found: {record_id}")
                return None
            
            # Check if data is expired or deleted
            if record.state in [DataState.DELETED, DataState.PURGED]:
                self.logger.warning(f"Attempted access to deleted data: {record_id}")
                return None
            
            if record.is_expired():
                self.logger.warning(f"Attempted access to expired data: {record_id}")
                return None
            
            # Process access request
            request.processed_at = datetime.utcnow()
            request.processing_duration = time.time() - start_time
            
            # Store access request
            self.access_requests[request.request_id] = request
            
            # Update statistics
            self.stats["records_accessed"] += 1
            self.stats["access_requests"] += 1
            
            # Log access
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.DATA_ACCESSED,
                    category=EventCategory.DATA_ACCESS,
                    severity=EventSeverity.INFO,
                    message=f"Data record accessed: {record_id}",
                    user_id=user_id,
                    ip_address=ip_address,
                    metadata={
                        "record_id": record_id,
                        "access_type": access_type,
                        "purpose": purpose,
                        "data_type": record.data_type,
                        "classification": record.classification,
                        "owner_id": record.owner_id
                    }
                )
            
            # Apply data masking if requested
            if mask_data:
                try:
                    # Convert data to dict for masking (simplified)
                    data_dict = json.loads(record.data.decode('utf-8'))
                    masked_data = self.masking.mask_data(data_dict, record.data_type)
                    return masked_data
                except (json.JSONDecodeError, UnicodeDecodeError):
                    # If data is not JSON, return masked placeholder
                    return {"data": "[MASKED BINARY DATA]"}
            
            return record
            
        except Exception as e:
            self.logger.error(f"Failed to access data record {record_id}: {str(e)}")
            raise
    
    def delete_data(
        self,
        record_id: str,
        user_id: str,
        reason: str,
        permanent: bool = False
    ) -> bool:
        """Delete protected data
        
        Args:
            record_id: Record ID
            user_id: User deleting data
            reason: Reason for deletion
            permanent: Whether to permanently delete
            
        Returns:
            bool: Success status
        """
        
        try:
            # Delete data
            success = self.storage.delete_data(record_id, user_id, permanent)
            
            if success:
                # Update statistics
                self.stats["records_deleted"] += 1
                
                # Log deletion
                if self.audit_logger:
                    self.audit_logger.log_event(
                        event_type=EventType.DATA_DELETED,
                        category=EventCategory.DATA_ACCESS,
                        severity=EventSeverity.WARNING,
                        message=f"Data record {'permanently ' if permanent else ''}deleted: {record_id}",
                        user_id=user_id,
                        metadata={
                            "record_id": record_id,
                            "permanent": permanent,
                            "reason": reason
                        }
                    )
                
                self.logger.info(
                    f"{'Permanently ' if permanent else ''}deleted data record {record_id} "
                    f"by {user_id}: {reason}"
                )
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to delete data record {record_id}: {str(e)}")
            return False
    
    def add_retention_policy(self, policy: DataRetentionPolicy):
        """Add data retention policy
        
        Args:
            policy: Retention policy
        """
        
        self.retention_policies[policy.policy_id] = policy
        self.logger.info(f"Added retention policy: {policy.name}")
    
    def add_masking_rule(self, rule: DataMaskingRule):
        """Add data masking rule
        
        Args:
            rule: Masking rule
        """
        
        self.masking.add_rule(rule)
    
    def get_data_records(
        self,
        owner_id: Optional[str] = None,
        data_type: Optional[DataType] = None,
        classification: Optional[DataClassification] = None,
        state: Optional[DataState] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get data records
        
        Args:
            owner_id: Filter by owner
            data_type: Filter by data type
            classification: Filter by classification
            state: Filter by state
            limit: Maximum number of records
            
        Returns:
            List[Dict[str, Any]]: Record metadata
        """
        
        return self.storage.list_records(
            owner_id=owner_id,
            data_type=data_type,
            classification=classification,
            state=state,
            limit=limit
        )
    
    def get_access_requests(
        self,
        user_id: Optional[str] = None,
        record_id: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get access requests
        
        Args:
            user_id: Filter by user
            record_id: Filter by record
            limit: Maximum number of requests
            
        Returns:
            List[Dict[str, Any]]: Access requests
        """
        
        requests = list(self.access_requests.values())
        
        # Apply filters
        if user_id:
            requests = [req for req in requests if req.user_id == user_id]
        
        if record_id:
            requests = [req for req in requests if req.record_id == record_id]
        
        # Sort by timestamp (newest first)
        requests.sort(key=lambda x: x.timestamp, reverse=True)
        
        # Limit results
        requests = requests[:limit]
        
        # Convert to dict
        return [
            {
                "request_id": req.request_id,
                "timestamp": req.timestamp.isoformat(),
                "user_id": req.user_id,
                "record_id": req.record_id,
                "access_type": req.access_type,
                "purpose": req.purpose,
                "ip_address": req.ip_address,
                "authorized": req.authorized,
                "authorized_by": req.authorized_by,
                "authorization_reason": req.authorization_reason,
                "processed_at": req.processed_at.isoformat() if req.processed_at else None,
                "processing_duration": req.processing_duration
            }
            for req in requests
        ]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get data protection statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        return dict(self.stats)
    
    async def _cleanup_expired_data(self):
        """Background task to clean up expired data"""
        
        while True:
            try:
                # Get expired records
                expired_records = self.storage.list_records(
                    state=DataState.ACTIVE,
                    limit=1000
                )
                
                current_time = datetime.utcnow()
                
                for record_info in expired_records:
                    if record_info.get("deletion_date"):
                        deletion_date = datetime.fromisoformat(record_info["deletion_date"])
                        if current_time > deletion_date:
                            # Delete expired record
                            self.delete_data(
                                record_info["record_id"],
                                "system",
                                "Automatic deletion - retention period expired",
                                permanent=True
                            )
                            
                            self.logger.info(
                                f"Automatically deleted expired record: {record_info['record_id']}"
                            )
                
                # Wait before next cleanup
                await asyncio.sleep(3600)  # Check every hour
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in data cleanup: {str(e)}")
                await asyncio.sleep(3600)

# Example usage and testing
if __name__ == "__main__":
    import tempfile
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    async def test_data_protection():
        """Test data protection system"""
        
        print("\n=== Testing Data Protection ===")
        
        # Create temporary storage
        with tempfile.TemporaryDirectory() as temp_dir:
            # Initialize components
            encryption_manager = EncryptionManager()
            data_protection = DataProtection(temp_dir, encryption_manager)
            
            try:
                # Start system
                await data_protection.start()
                
                # Create test data
                print("\n--- Creating Protected Data ---")
                
                # Personal data
                personal_data = json.dumps({
                    "name": "John Doe",
                    "email": "john.doe@example.com",
                    "phone": "+1-555-123-4567",
                    "ssn": "123-45-6789"
                }).encode('utf-8')
                
                record_id1 = data_protection.create_data_record(
                    data=personal_data,
                    data_type=DataType.PERSONAL_DATA,
                    owner_id="user123",
                    created_by="admin",
                    classification=DataClassification.CONFIDENTIAL,
                    protection_level=ProtectionLevel.ENHANCED,
                    compliance_tags={ComplianceRegulation.GDPR, ComplianceRegulation.CCPA},
                    retention_period=timedelta(days=365)
                )
                print(f"Created personal data record: {record_id1}")
                
                # Financial data
                financial_data = json.dumps({
                    "account_number": "1234567890",
                    "balance": 50000.00,
                    "transactions": [
                        {"date": "2024-01-15", "amount": -100.00, "description": "Purchase"},
                        {"date": "2024-01-16", "amount": 2500.00, "description": "Deposit"}
                    ]
                }).encode('utf-8')
                
                record_id2 = data_protection.create_data_record(
                    data=financial_data,
                    data_type=DataType.FINANCIAL_DATA,
                    owner_id="user123",
                    created_by="admin",
                    classification=DataClassification.RESTRICTED,
                    protection_level=ProtectionLevel.MAXIMUM,
                    compliance_tags={ComplianceRegulation.PCI_DSS, ComplianceRegulation.SOX}
                )
                print(f"Created financial data record: {record_id2}")
                
                # Add masking rules
                print("\n--- Adding Data Masking Rules ---")
                
                # Email masking rule
                email_rule = DataMaskingRule(
                    rule_id="mask_email",
                    name="Email Masking",
                    description="Mask email addresses",
                    data_types={DataType.PERSONAL_DATA},
                    field_patterns=[".*email.*"],
                    masking_type="substitution"
                )
                data_protection.add_masking_rule(email_rule)
                
                # SSN masking rule
                ssn_rule = DataMaskingRule(
                    rule_id="mask_ssn",
                    name="SSN Masking",
                    description="Mask social security numbers",
                    data_types={DataType.PERSONAL_DATA},
                    field_patterns=[".*ssn.*"],
                    masking_type="redaction"
                )
                data_protection.add_masking_rule(ssn_rule)
                
                # Access data
                print("\n--- Accessing Protected Data ---")
                
                # Normal access
                record = data_protection.access_data(
                    record_id1,
                    "user123",
                    AccessType.READ,
                    "User viewing their personal data",
                    ip_address="192.168.1.100"
                )
                
                if record:
                    print(f"Accessed record: {record.record_id}")
                    print(f"Data type: {record.data_type}")
                    print(f"Classification: {record.classification}")
                    print(f"Access count: {record.access_count}")
                
                # Masked access
                masked_data = data_protection.access_data(
                    record_id1,
                    "analyst",
                    AccessType.READ,
                    "Data analysis",
                    ip_address="192.168.1.101",
                    mask_data=True
                )
                
                if masked_data:
                    print(f"Masked data: {json.dumps(masked_data, indent=2)}")
                
                # List records
                print("\n--- Listing Data Records ---")
                records = data_protection.get_data_records(
                    owner_id="user123",
                    limit=10
                )
                
                for record_info in records:
                    print(f"Record: {record_info['record_id']} ({record_info['data_type']})")
                
                # Get access requests
                print("\n--- Access Request History ---")
                access_requests = data_protection.get_access_requests(
                    user_id="user123",
                    limit=10
                )
                
                for request in access_requests:
                    print(f"Request: {request['access_type']} by {request['user_id']} - {request['purpose']}")
                
                # Get statistics
                print("\n--- Data Protection Statistics ---")
                stats = data_protection.get_statistics()
                for key, value in stats.items():
                    print(f"{key}: {value}")
                
                # Test deletion
                print("\n--- Deleting Data ---")
                success = data_protection.delete_data(
                    record_id2,
                    "admin",
                    "User requested data deletion",
                    permanent=False
                )
                print(f"Deletion success: {success}")
                
            finally:
                # Stop system
                await data_protection.stop()
        
        print("\n=== Data Protection Testing Complete ===")
    
    # Run test
    asyncio.run(test_data_protection())