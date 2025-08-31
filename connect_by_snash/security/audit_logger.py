# Connect by Snash - Audit Logger
# Comprehensive Security Event Logging and Compliance System

import asyncio
import gzip
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable
from functools import wraps

# Import security components
from .encryption_manager import EncryptionManager

class EventSeverity(str, Enum):
    """Event severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

class EventCategory(str, Enum):
    """Event categories"""
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    DATA_ACCESS = "data_access"
    SYSTEM_ACCESS = "system_access"
    CONFIGURATION = "configuration"
    SECURITY_VIOLATION = "security_violation"
    COMPLIANCE = "compliance"
    WORKFLOW = "workflow"
    AGENT = "agent"
    API = "api"
    USER_MANAGEMENT = "user_management"
    SYSTEM_HEALTH = "system_health"
    PERFORMANCE = "performance"
    ERROR = "error"
    ADMIN = "admin"

class EventType(str, Enum):
    """Specific event types"""
    # Authentication events
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    PASSWORD_CHANGE = "password_change"
    MFA_ENABLED = "mfa_enabled"
    MFA_DISABLED = "mfa_disabled"
    ACCOUNT_LOCKED = "account_locked"
    ACCOUNT_UNLOCKED = "account_unlocked"
    
    # Authorization events
    ACCESS_GRANTED = "access_granted"
    ACCESS_DENIED = "access_denied"
    PERMISSION_GRANTED = "permission_granted"
    PERMISSION_REVOKED = "permission_revoked"
    ROLE_ASSIGNED = "role_assigned"
    ROLE_REMOVED = "role_removed"
    
    # Data access events
    DATA_READ = "data_read"
    DATA_WRITE = "data_write"
    DATA_DELETE = "data_delete"
    DATA_EXPORT = "data_export"
    DATA_IMPORT = "data_import"
    
    # Security events
    SECURITY_ALERT = "security_alert"
    INTRUSION_DETECTED = "intrusion_detected"
    MALWARE_DETECTED = "malware_detected"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    
    # System events
    SYSTEM_START = "system_start"
    SYSTEM_STOP = "system_stop"
    CONFIGURATION_CHANGE = "configuration_change"
    SERVICE_START = "service_start"
    SERVICE_STOP = "service_stop"
    
    # Workflow events
    WORKFLOW_CREATED = "workflow_created"
    WORKFLOW_EXECUTED = "workflow_executed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_DELETED = "workflow_deleted"
    
    # Agent events
    AGENT_CREATED = "agent_created"
    AGENT_STARTED = "agent_started"
    AGENT_STOPPED = "agent_stopped"
    AGENT_ERROR = "agent_error"
    
    # API events
    API_REQUEST = "api_request"
    API_RESPONSE = "api_response"
    API_ERROR = "api_error"
    API_RATE_LIMIT = "api_rate_limit"
    
    # Admin events
    USER_CREATED = "user_created"
    USER_DELETED = "user_deleted"
    USER_MODIFIED = "user_modified"
    POLICY_CREATED = "policy_created"
    POLICY_MODIFIED = "policy_modified"
    POLICY_DELETED = "policy_deleted"

class ComplianceStandard(str, Enum):
    """Compliance standards"""
    SOX = "sox"  # Sarbanes-Oxley
    HIPAA = "hipaa"  # Health Insurance Portability and Accountability Act
    GDPR = "gdpr"  # General Data Protection Regulation
    PCI_DSS = "pci_dss"  # Payment Card Industry Data Security Standard
    ISO27001 = "iso27001"  # ISO/IEC 27001
    NIST = "nist"  # NIST Cybersecurity Framework
    FISMA = "fisma"  # Federal Information Security Management Act
    CCPA = "ccpa"  # California Consumer Privacy Act

@dataclass
class AuditEvent:
    """Audit event data structure"""
    event_id: str
    timestamp: datetime
    
    # Event classification
    event_type: EventType
    category: EventCategory
    severity: EventSeverity
    
    # Event details
    message: str
    description: Optional[str] = None
    
    # Context information
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Resource information
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    resource_name: Optional[str] = None
    
    # Action information
    action: Optional[str] = None
    outcome: Optional[str] = None  # success, failure, error
    
    # Additional data
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Compliance tags
    compliance_tags: Set[ComplianceStandard] = field(default_factory=set)
    
    # Security context
    risk_score: Optional[float] = None
    threat_indicators: List[str] = field(default_factory=list)
    
    # System information
    hostname: Optional[str] = None
    process_id: Optional[int] = None
    thread_id: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type,
            "category": self.category,
            "severity": self.severity,
            "message": self.message,
            "description": self.description,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "resource_name": self.resource_name,
            "action": self.action,
            "outcome": self.outcome,
            "metadata": self.metadata,
            "compliance_tags": list(self.compliance_tags),
            "risk_score": self.risk_score,
            "threat_indicators": self.threat_indicators,
            "hostname": self.hostname,
            "process_id": self.process_id,
            "thread_id": self.thread_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AuditEvent':
        """Create from dictionary"""
        return cls(
            event_id=data["event_id"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            event_type=EventType(data["event_type"]),
            category=EventCategory(data["category"]),
            severity=EventSeverity(data["severity"]),
            message=data["message"],
            description=data.get("description"),
            user_id=data.get("user_id"),
            session_id=data.get("session_id"),
            ip_address=data.get("ip_address"),
            user_agent=data.get("user_agent"),
            resource_type=data.get("resource_type"),
            resource_id=data.get("resource_id"),
            resource_name=data.get("resource_name"),
            action=data.get("action"),
            outcome=data.get("outcome"),
            metadata=data.get("metadata", {}),
            compliance_tags=set(ComplianceStandard(tag) for tag in data.get("compliance_tags", [])),
            risk_score=data.get("risk_score"),
            threat_indicators=data.get("threat_indicators", []),
            hostname=data.get("hostname"),
            process_id=data.get("process_id"),
            thread_id=data.get("thread_id")
        )
    
    def get_hash(self) -> str:
        """Get event hash for integrity verification"""
        
        # Create deterministic string representation
        event_str = json.dumps(self.to_dict(), sort_keys=True, separators=(',', ':'))
        
        # Calculate SHA-256 hash
        return hashlib.sha256(event_str.encode('utf-8')).hexdigest()

@dataclass
class AuditFilter:
    """Audit event filter"""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    event_types: Optional[Set[EventType]] = None
    categories: Optional[Set[EventCategory]] = None
    severities: Optional[Set[EventSeverity]] = None
    
    user_ids: Optional[Set[str]] = None
    ip_addresses: Optional[Set[str]] = None
    
    resource_types: Optional[Set[str]] = None
    resource_ids: Optional[Set[str]] = None
    
    compliance_tags: Optional[Set[ComplianceStandard]] = None
    
    min_risk_score: Optional[float] = None
    max_risk_score: Optional[float] = None
    
    search_text: Optional[str] = None
    
    def matches(self, event: AuditEvent) -> bool:
        """Check if event matches filter criteria"""
        
        # Time range
        if self.start_time and event.timestamp < self.start_time:
            return False
        if self.end_time and event.timestamp > self.end_time:
            return False
        
        # Event classification
        if self.event_types and event.event_type not in self.event_types:
            return False
        if self.categories and event.category not in self.categories:
            return False
        if self.severities and event.severity not in self.severities:
            return False
        
        # User and IP
        if self.user_ids and event.user_id not in self.user_ids:
            return False
        if self.ip_addresses and event.ip_address not in self.ip_addresses:
            return False
        
        # Resource
        if self.resource_types and event.resource_type not in self.resource_types:
            return False
        if self.resource_ids and event.resource_id not in self.resource_ids:
            return False
        
        # Compliance
        if self.compliance_tags and not event.compliance_tags.intersection(self.compliance_tags):
            return False
        
        # Risk score
        if self.min_risk_score is not None and (event.risk_score is None or event.risk_score < self.min_risk_score):
            return False
        if self.max_risk_score is not None and (event.risk_score is None or event.risk_score > self.max_risk_score):
            return False
        
        # Text search
        if self.search_text:
            search_lower = self.search_text.lower()
            searchable_text = f"{event.message} {event.description or ''} {json.dumps(event.metadata)}".lower()
            if search_lower not in searchable_text:
                return False
        
        return True

@dataclass
class AuditStatistics:
    """Audit statistics"""
    total_events: int = 0
    events_by_category: Dict[EventCategory, int] = field(default_factory=lambda: defaultdict(int))
    events_by_severity: Dict[EventSeverity, int] = field(default_factory=lambda: defaultdict(int))
    events_by_type: Dict[EventType, int] = field(default_factory=lambda: defaultdict(int))
    events_by_user: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    events_by_ip: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    
    # Time-based statistics
    events_by_hour: Dict[int, int] = field(default_factory=lambda: defaultdict(int))
    events_by_day: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    
    # Security statistics
    high_risk_events: int = 0
    failed_authentications: int = 0
    access_violations: int = 0
    
    # Compliance statistics
    compliance_events: Dict[ComplianceStandard, int] = field(default_factory=lambda: defaultdict(int))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "total_events": self.total_events,
            "events_by_category": dict(self.events_by_category),
            "events_by_severity": dict(self.events_by_severity),
            "events_by_type": dict(self.events_by_type),
            "events_by_user": dict(self.events_by_user),
            "events_by_ip": dict(self.events_by_ip),
            "events_by_hour": dict(self.events_by_hour),
            "events_by_day": dict(self.events_by_day),
            "high_risk_events": self.high_risk_events,
            "failed_authentications": self.failed_authentications,
            "access_violations": self.access_violations,
            "compliance_events": dict(self.compliance_events)
        }

class AuditStorage:
    """Audit event storage backend"""
    
    def __init__(self, storage_path: str, encryption_manager: Optional[EncryptionManager] = None):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.encryption_manager = encryption_manager
        self.logger = logging.getLogger(__name__)
        
        # Current log file
        self.current_log_file = None
        self.current_log_date = None
        self._file_lock = threading.Lock()
        
        # Initialize current log file
        self._initialize_log_file()
    
    def store_event(self, event: AuditEvent):
        """Store audit event"""
        
        try:
            with self._file_lock:
                # Check if we need to rotate log file
                event_date = event.timestamp.date()
                if event_date != self.current_log_date:
                    self._rotate_log_file(event_date)
                
                # Serialize event
                event_data = event.to_dict()
                event_line = json.dumps(event_data, separators=(',', ':')) + '\n'
                
                # Encrypt if encryption manager is available
                if self.encryption_manager:
                    encrypted_data = self.encryption_manager.encrypt_data(
                        event_line.encode('utf-8'),
                        key_usage="audit_log"
                    )
                    event_line = encrypted_data.to_dict()
                    event_line = json.dumps(event_line, separators=(',', ':')) + '\n'
                
                # Write to file
                with open(self.current_log_file, 'a', encoding='utf-8') as f:
                    f.write(event_line)
                    f.flush()
                    os.fsync(f.fileno())  # Force write to disk
            
        except Exception as e:
            self.logger.error(f"Failed to store audit event: {str(e)}")
            raise
    
    def query_events(
        self,
        filter_criteria: Optional[AuditFilter] = None,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[AuditEvent]:
        """Query audit events
        
        Args:
            filter_criteria: Filter criteria
            limit: Maximum number of events to return
            offset: Number of events to skip
            
        Returns:
            List[AuditEvent]: Matching events
        """
        
        try:
            events = []
            processed = 0
            skipped = 0
            
            # Get log files in reverse chronological order
            log_files = self._get_log_files()
            
            for log_file in log_files:
                try:
                    file_events = self._read_log_file(log_file)
                    
                    for event in reversed(file_events):  # Most recent first
                        # Apply filter
                        if filter_criteria and not filter_criteria.matches(event):
                            continue
                        
                        # Apply offset
                        if skipped < offset:
                            skipped += 1
                            continue
                        
                        events.append(event)
                        processed += 1
                        
                        # Apply limit
                        if limit and processed >= limit:
                            return events
                
                except Exception as e:
                    self.logger.error(f"Failed to read log file {log_file}: {str(e)}")
                    continue
            
            return events
            
        except Exception as e:
            self.logger.error(f"Failed to query audit events: {str(e)}")
            return []
    
    def get_statistics(
        self,
        filter_criteria: Optional[AuditFilter] = None
    ) -> AuditStatistics:
        """Get audit statistics
        
        Args:
            filter_criteria: Filter criteria
            
        Returns:
            AuditStatistics: Statistics
        """
        
        try:
            stats = AuditStatistics()
            
            # Get log files
            log_files = self._get_log_files()
            
            for log_file in log_files:
                try:
                    file_events = self._read_log_file(log_file)
                    
                    for event in file_events:
                        # Apply filter
                        if filter_criteria and not filter_criteria.matches(event):
                            continue
                        
                        # Update statistics
                        stats.total_events += 1
                        stats.events_by_category[event.category] += 1
                        stats.events_by_severity[event.severity] += 1
                        stats.events_by_type[event.event_type] += 1
                        
                        if event.user_id:
                            stats.events_by_user[event.user_id] += 1
                        
                        if event.ip_address:
                            stats.events_by_ip[event.ip_address] += 1
                        
                        # Time-based statistics
                        stats.events_by_hour[event.timestamp.hour] += 1
                        stats.events_by_day[event.timestamp.date().isoformat()] += 1
                        
                        # Security statistics
                        if event.risk_score and event.risk_score >= 0.7:
                            stats.high_risk_events += 1
                        
                        if event.event_type == EventType.LOGIN_FAILURE:
                            stats.failed_authentications += 1
                        
                        if event.event_type == EventType.ACCESS_DENIED:
                            stats.access_violations += 1
                        
                        # Compliance statistics
                        for compliance_tag in event.compliance_tags:
                            stats.compliance_events[compliance_tag] += 1
                
                except Exception as e:
                    self.logger.error(f"Failed to process log file {log_file}: {str(e)}")
                    continue
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get audit statistics: {str(e)}")
            return AuditStatistics()
    
    def archive_old_logs(self, days_to_keep: int = 90):
        """Archive old log files
        
        Args:
            days_to_keep: Number of days to keep uncompressed
        """
        
        try:
            cutoff_date = datetime.utcnow().date() - timedelta(days=days_to_keep)
            
            log_files = list(self.storage_path.glob("audit_*.log"))
            
            for log_file in log_files:
                try:
                    # Extract date from filename
                    filename = log_file.stem
                    date_str = filename.replace("audit_", "")
                    file_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    
                    if file_date < cutoff_date:
                        # Compress and archive
                        archive_file = log_file.with_suffix(".log.gz")
                        
                        with open(log_file, 'rb') as f_in:
                            with gzip.open(archive_file, 'wb') as f_out:
                                f_out.writelines(f_in)
                        
                        # Remove original file
                        log_file.unlink()
                        
                        self.logger.info(f"Archived log file: {log_file} -> {archive_file}")
                
                except Exception as e:
                    self.logger.error(f"Failed to archive log file {log_file}: {str(e)}")
                    continue
            
        except Exception as e:
            self.logger.error(f"Failed to archive old logs: {str(e)}")
    
    def _initialize_log_file(self):
        """Initialize current log file"""
        
        today = datetime.utcnow().date()
        self._rotate_log_file(today)
    
    def _rotate_log_file(self, date):
        """Rotate to new log file for the given date"""
        
        self.current_log_date = date
        self.current_log_file = self.storage_path / f"audit_{date.isoformat()}.log"
        
        # Create file if it doesn't exist
        if not self.current_log_file.exists():
            self.current_log_file.touch()
        
        self.logger.info(f"Rotated to log file: {self.current_log_file}")
    
    def _get_log_files(self) -> List[Path]:
        """Get all log files sorted by date (newest first)"""
        
        log_files = list(self.storage_path.glob("audit_*.log"))
        log_files.extend(self.storage_path.glob("audit_*.log.gz"))
        
        # Sort by date in filename (newest first)
        def extract_date(path):
            filename = path.stem.replace(".log", "")
            date_str = filename.replace("audit_", "")
            return datetime.strptime(date_str, "%Y-%m-%d").date()
        
        log_files.sort(key=extract_date, reverse=True)
        
        return log_files
    
    def _read_log_file(self, log_file: Path) -> List[AuditEvent]:
        """Read events from log file"""
        
        events = []
        
        try:
            # Handle compressed files
            if log_file.suffix == '.gz':
                file_opener = gzip.open
                mode = 'rt'
            else:
                file_opener = open
                mode = 'r'
            
            with file_opener(log_file, mode, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        # Parse JSON
                        event_data = json.loads(line)
                        
                        # Decrypt if encrypted
                        if self.encryption_manager and 'encrypted_data' in event_data:
                            from .encryption_manager import EncryptedData
                            encrypted_data = EncryptedData.from_dict(event_data)
                            decrypted_bytes = self.encryption_manager.decrypt_data(encrypted_data)
                            event_data = json.loads(decrypted_bytes.decode('utf-8'))
                        
                        # Create event object
                        event = AuditEvent.from_dict(event_data)
                        events.append(event)
                        
                    except Exception as e:
                        self.logger.error(f"Failed to parse log line: {str(e)}")
                        continue
        
        except Exception as e:
            self.logger.error(f"Failed to read log file {log_file}: {str(e)}")
        
        return events

class AuditLogger:
    """Advanced Audit Logger for Snash.World Security Framework
    
    Provides comprehensive security event logging, compliance tracking,
    and forensic analysis capabilities.
    """
    
    def __init__(
        self,
        storage_path: str = "./audit_logs",
        encryption_manager: Optional[EncryptionManager] = None,
        enable_real_time_alerts: bool = True
    ):
        self.logger = logging.getLogger(__name__)
        
        # Initialize storage
        self.storage = AuditStorage(storage_path, encryption_manager)
        
        # Configuration
        self.enable_real_time_alerts = enable_real_time_alerts
        
        # Event queue for async processing
        self.event_queue = deque()
        self.queue_lock = threading.Lock()
        
        # Alert handlers
        self.alert_handlers: List[Callable[[AuditEvent], None]] = []
        
        # Statistics cache
        self._stats_cache = None
        self._stats_cache_time = None
        self._stats_cache_ttl = timedelta(minutes=5)
        
        # Start background processing
        self._start_background_processing()
        
        # Log system start
        self.log_event(
            event_type=EventType.SYSTEM_START,
            category=EventCategory.SYSTEM_HEALTH,
            severity=EventSeverity.INFO,
            message="Audit logging system started",
            metadata={"component": "AuditLogger"}
        )
        
        self.logger.info("AuditLogger initialized")
    
    def log_event(
        self,
        event_type: EventType,
        category: EventCategory,
        severity: EventSeverity,
        message: str,
        description: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        resource_name: Optional[str] = None,
        action: Optional[str] = None,
        outcome: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        compliance_tags: Optional[Set[ComplianceStandard]] = None,
        risk_score: Optional[float] = None,
        threat_indicators: Optional[List[str]] = None
    ) -> str:
        """Log audit event
        
        Args:
            event_type: Type of event
            category: Event category
            severity: Event severity
            message: Event message
            description: Detailed description
            user_id: User identifier
            session_id: Session identifier
            ip_address: IP address
            user_agent: User agent string
            resource_type: Resource type
            resource_id: Resource identifier
            resource_name: Resource name
            action: Action performed
            outcome: Action outcome
            metadata: Additional metadata
            compliance_tags: Compliance standards
            risk_score: Risk score (0.0-1.0)
            threat_indicators: Threat indicators
            
        Returns:
            str: Event ID
        """
        
        try:
            # Generate event ID
            event_id = f"audit_{uuid.uuid4().hex}"
            
            # Get system information
            hostname = os.uname().nodename if hasattr(os, 'uname') else os.environ.get('COMPUTERNAME', 'unknown')
            process_id = os.getpid()
            thread_id = threading.get_ident()
            
            # Create event
            event = AuditEvent(
                event_id=event_id,
                timestamp=datetime.utcnow(),
                event_type=event_type,
                category=category,
                severity=severity,
                message=message,
                description=description,
                user_id=user_id,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
                resource_type=resource_type,
                resource_id=resource_id,
                resource_name=resource_name,
                action=action,
                outcome=outcome,
                metadata=metadata or {},
                compliance_tags=compliance_tags or set(),
                risk_score=risk_score,
                threat_indicators=threat_indicators or [],
                hostname=hostname,
                process_id=process_id,
                thread_id=thread_id
            )
            
            # Add to queue for async processing
            with self.queue_lock:
                self.event_queue.append(event)
            
            # Process high-severity events immediately
            if severity in [EventSeverity.CRITICAL, EventSeverity.HIGH]:
                self._process_event(event)
            
            return event_id
            
        except Exception as e:
            self.logger.error(f"Failed to log audit event: {str(e)}")
            raise
    
    def log_authentication_event(
        self,
        event_type: EventType,
        user_id: str,
        outcome: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log authentication event
        
        Args:
            event_type: Authentication event type
            user_id: User identifier
            outcome: Authentication outcome
            ip_address: IP address
            user_agent: User agent
            session_id: Session identifier
            metadata: Additional metadata
            
        Returns:
            str: Event ID
        """
        
        severity = EventSeverity.INFO if outcome == "success" else EventSeverity.MEDIUM
        risk_score = 0.1 if outcome == "success" else 0.6
        
        compliance_tags = {ComplianceStandard.SOX, ComplianceStandard.HIPAA, ComplianceStandard.GDPR}
        
        return self.log_event(
            event_type=event_type,
            category=EventCategory.AUTHENTICATION,
            severity=severity,
            message=f"Authentication {outcome} for user {user_id}",
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            action="authenticate",
            outcome=outcome,
            metadata=metadata,
            compliance_tags=compliance_tags,
            risk_score=risk_score
        )
    
    def log_authorization_event(
        self,
        event_type: EventType,
        user_id: str,
        resource: str,
        action: str,
        outcome: str,
        ip_address: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log authorization event
        
        Args:
            event_type: Authorization event type
            user_id: User identifier
            resource: Resource accessed
            action: Action attempted
            outcome: Authorization outcome
            ip_address: IP address
            session_id: Session identifier
            metadata: Additional metadata
            
        Returns:
            str: Event ID
        """
        
        severity = EventSeverity.INFO if outcome == "granted" else EventSeverity.MEDIUM
        risk_score = 0.1 if outcome == "granted" else 0.5
        
        compliance_tags = {ComplianceStandard.SOX, ComplianceStandard.GDPR}
        
        return self.log_event(
            event_type=event_type,
            category=EventCategory.AUTHORIZATION,
            severity=severity,
            message=f"Access {outcome} for user {user_id} to {resource}",
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            resource_type="resource",
            resource_id=resource,
            action=action,
            outcome=outcome,
            metadata=metadata,
            compliance_tags=compliance_tags,
            risk_score=risk_score
        )
    
    def log_data_access_event(
        self,
        event_type: EventType,
        user_id: str,
        resource_type: str,
        resource_id: str,
        action: str,
        outcome: str = "success",
        ip_address: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log data access event
        
        Args:
            event_type: Data access event type
            user_id: User identifier
            resource_type: Type of data resource
            resource_id: Resource identifier
            action: Action performed
            outcome: Action outcome
            ip_address: IP address
            session_id: Session identifier
            metadata: Additional metadata
            
        Returns:
            str: Event ID
        """
        
        severity = EventSeverity.INFO
        risk_score = 0.2
        
        # Higher risk for sensitive operations
        if action in ["delete", "export"]:
            severity = EventSeverity.MEDIUM
            risk_score = 0.4
        
        compliance_tags = {ComplianceStandard.GDPR, ComplianceStandard.HIPAA, ComplianceStandard.SOX}
        
        return self.log_event(
            event_type=event_type,
            category=EventCategory.DATA_ACCESS,
            severity=severity,
            message=f"Data {action} on {resource_type} {resource_id} by user {user_id}",
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            outcome=outcome,
            metadata=metadata,
            compliance_tags=compliance_tags,
            risk_score=risk_score
        )
    
    def log_security_event(
        self,
        event_type: EventType,
        severity: EventSeverity,
        message: str,
        threat_indicators: Optional[List[str]] = None,
        risk_score: Optional[float] = None,
        ip_address: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log security event
        
        Args:
            event_type: Security event type
            severity: Event severity
            message: Event message
            threat_indicators: Threat indicators
            risk_score: Risk score
            ip_address: IP address
            user_id: User identifier
            metadata: Additional metadata
            
        Returns:
            str: Event ID
        """
        
        return self.log_event(
            event_type=event_type,
            category=EventCategory.SECURITY_VIOLATION,
            severity=severity,
            message=message,
            user_id=user_id,
            ip_address=ip_address,
            metadata=metadata,
            risk_score=risk_score or 0.8,
            threat_indicators=threat_indicators or []
        )
    
    def query_events(
        self,
        filter_criteria: Optional[AuditFilter] = None,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[AuditEvent]:
        """Query audit events
        
        Args:
            filter_criteria: Filter criteria
            limit: Maximum number of events
            offset: Number of events to skip
            
        Returns:
            List[AuditEvent]: Matching events
        """
        
        return self.storage.query_events(filter_criteria, limit, offset)
    
    def get_statistics(
        self,
        filter_criteria: Optional[AuditFilter] = None,
        use_cache: bool = True
    ) -> AuditStatistics:
        """Get audit statistics
        
        Args:
            filter_criteria: Filter criteria
            use_cache: Use cached statistics if available
            
        Returns:
            AuditStatistics: Statistics
        """
        
        # Check cache
        if use_cache and filter_criteria is None and self._stats_cache:
            if self._stats_cache_time and datetime.utcnow() - self._stats_cache_time < self._stats_cache_ttl:
                return self._stats_cache
        
        # Get fresh statistics
        stats = self.storage.get_statistics(filter_criteria)
        
        # Cache if no filter
        if filter_criteria is None:
            self._stats_cache = stats
            self._stats_cache_time = datetime.utcnow()
        
        return stats
    
    def add_alert_handler(self, handler: Callable[[AuditEvent], None]):
        """Add alert handler for real-time notifications
        
        Args:
            handler: Alert handler function
        """
        
        self.alert_handlers.append(handler)
        self.logger.info(f"Added alert handler: {handler.__name__}")
    
    def remove_alert_handler(self, handler: Callable[[AuditEvent], None]):
        """Remove alert handler
        
        Args:
            handler: Alert handler function
        """
        
        if handler in self.alert_handlers:
            self.alert_handlers.remove(handler)
            self.logger.info(f"Removed alert handler: {handler.__name__}")
    
    def export_events(
        self,
        output_path: str,
        filter_criteria: Optional[AuditFilter] = None,
        format: str = "json"
    ):
        """Export audit events
        
        Args:
            output_path: Output file path
            filter_criteria: Filter criteria
            format: Export format (json, csv)
        """
        
        try:
            events = self.query_events(filter_criteria)
            
            if format.lower() == "json":
                self._export_json(events, output_path)
            elif format.lower() == "csv":
                self._export_csv(events, output_path)
            else:
                raise ValueError(f"Unsupported export format: {format}")
            
            self.logger.info(f"Exported {len(events)} events to {output_path}")
            
        except Exception as e:
            self.logger.error(f"Failed to export events: {str(e)}")
            raise
    
    def archive_old_logs(self, days_to_keep: int = 90):
        """Archive old log files
        
        Args:
            days_to_keep: Number of days to keep uncompressed
        """
        
        self.storage.archive_old_logs(days_to_keep)
    
    def _process_event(self, event: AuditEvent):
        """Process audit event"""
        
        try:
            # Store event
            self.storage.store_event(event)
            
            # Trigger alerts for high-severity events
            if self.enable_real_time_alerts and event.severity in [EventSeverity.CRITICAL, EventSeverity.HIGH]:
                self._trigger_alerts(event)
            
            # Invalidate statistics cache
            self._stats_cache = None
            self._stats_cache_time = None
            
        except Exception as e:
            self.logger.error(f"Failed to process audit event: {str(e)}")
    
    def _trigger_alerts(self, event: AuditEvent):
        """Trigger alert handlers"""
        
        for handler in self.alert_handlers:
            try:
                handler(event)
            except Exception as e:
                self.logger.error(f"Alert handler {handler.__name__} failed: {str(e)}")
    
    def _start_background_processing(self):
        """Start background event processing"""
        
        def process_queue():
            """Background queue processing"""
            while True:
                try:
                    events_to_process = []
                    
                    # Get events from queue
                    with self.queue_lock:
                        while self.event_queue and len(events_to_process) < 100:
                            events_to_process.append(self.event_queue.popleft())
                    
                    # Process events
                    for event in events_to_process:
                        self._process_event(event)
                    
                    # Sleep if no events
                    if not events_to_process:
                        time.sleep(1)
                    
                except Exception as e:
                    self.logger.error(f"Background processing error: {str(e)}")
                    time.sleep(5)
        
        # Start processing thread
        processing_thread = threading.Thread(target=process_queue, daemon=True)
        processing_thread.start()
        
        self.logger.info("Background event processing started")
    
    def _export_json(self, events: List[AuditEvent], output_path: str):
        """Export events to JSON"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump([event.to_dict() for event in events], f, indent=2, default=str)
    
    def _export_csv(self, events: List[AuditEvent], output_path: str):
        """Export events to CSV"""
        
        import csv
        
        if not events:
            return
        
        # Get all possible fields
        fieldnames = set()
        for event in events:
            fieldnames.update(event.to_dict().keys())
        
        fieldnames = sorted(fieldnames)
        
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for event in events:
                event_dict = event.to_dict()
                # Convert complex fields to strings
                for key, value in event_dict.items():
                    if isinstance(value, (list, dict, set)):
                        event_dict[key] = json.dumps(value, default=str)
                
                writer.writerow(event_dict)

# Audit decorators

def audit_function_call(audit_logger: AuditLogger, event_type: EventType, category: EventCategory):
    """Decorator to audit function calls"""
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                # Execute function
                result = func(*args, **kwargs)
                
                # Log successful execution
                execution_time = time.time() - start_time
                
                audit_logger.log_event(
                    event_type=event_type,
                    category=category,
                    severity=EventSeverity.INFO,
                    message=f"Function {func.__name__} executed successfully",
                    action="execute",
                    outcome="success",
                    metadata={
                        "function_name": func.__name__,
                        "execution_time_ms": round(execution_time * 1000, 2),
                        "args_count": len(args),
                        "kwargs_count": len(kwargs)
                    }
                )
                
                return result
                
            except Exception as e:
                # Log failed execution
                execution_time = time.time() - start_time
                
                audit_logger.log_event(
                    event_type=event_type,
                    category=category,
                    severity=EventSeverity.MEDIUM,
                    message=f"Function {func.__name__} failed: {str(e)}",
                    action="execute",
                    outcome="failure",
                    metadata={
                        "function_name": func.__name__,
                        "execution_time_ms": round(execution_time * 1000, 2),
                        "error": str(e),
                        "args_count": len(args),
                        "kwargs_count": len(kwargs)
                    }
                )
                
                raise
        
        return wrapper
    return decorator

# Example usage and testing
if __name__ == "__main__":
    # Initialize audit logger
    audit_logger = AuditLogger()
    
    # Log some test events
    audit_logger.log_authentication_event(
        event_type=EventType.LOGIN_SUCCESS,
        user_id="test_user",
        outcome="success",
        ip_address="192.168.1.100"
    )
    
    audit_logger.log_authorization_event(
        event_type=EventType.ACCESS_GRANTED,
        user_id="test_user",
        resource="workflow_123",
        action="execute",
        outcome="granted"
    )
    
    audit_logger.log_security_event(
        event_type=EventType.SUSPICIOUS_ACTIVITY,
        severity=EventSeverity.HIGH,
        message="Multiple failed login attempts detected",
        threat_indicators=["brute_force", "multiple_ips"],
        risk_score=0.8,
        ip_address="192.168.1.200"
    )
    
    # Query events
    filter_criteria = AuditFilter(
        start_time=datetime.utcnow() - timedelta(hours=1),
        severities={EventSeverity.HIGH, EventSeverity.CRITICAL}
    )
    
    events = audit_logger.query_events(filter_criteria, limit=10)
    print(f"Found {len(events)} high-severity events")
    
    # Get statistics
    stats = audit_logger.get_statistics()
    print(f"Total events: {stats.total_events}")
    print(f"High-risk events: {stats.high_risk_events}")
    
    # Export events
    audit_logger.export_events("audit_export.json", filter_criteria)
    
    print("Audit logging test completed")