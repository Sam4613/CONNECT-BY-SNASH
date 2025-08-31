# Connect by Snash - Compliance Manager
# Advanced Compliance Management and Regulatory Framework

import asyncio
import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable

# Import security components
from .audit_logger import AuditLogger, EventType, EventCategory, EventSeverity
from .data_protection import DataProtection, ComplianceRegulation, DataType, DataClassification

class ComplianceStatus(str, Enum):
    """Compliance status levels"""
    COMPLIANT = "compliant"             # Fully compliant
    NON_COMPLIANT = "non_compliant"     # Not compliant
    PARTIALLY_COMPLIANT = "partially_compliant"  # Partially compliant
    UNDER_REVIEW = "under_review"       # Under compliance review
    REMEDIATION_REQUIRED = "remediation_required"  # Requires remediation
    EXEMPT = "exempt"                   # Exempt from regulation

class ViolationType(str, Enum):
    """Types of compliance violations"""
    DATA_BREACH = "data_breach"         # Data security breach
    PRIVACY_VIOLATION = "privacy_violation"  # Privacy policy violation
    ACCESS_VIOLATION = "access_violation"    # Unauthorized access
    RETENTION_VIOLATION = "retention_violation"  # Data retention violation
    CONSENT_VIOLATION = "consent_violation"      # Consent management violation
    DISCLOSURE_VIOLATION = "disclosure_violation"  # Improper data disclosure
    SECURITY_VIOLATION = "security_violation"    # Security control violation
    AUDIT_VIOLATION = "audit_violation"          # Audit trail violation
    POLICY_VIOLATION = "policy_violation"        # Policy compliance violation
    REGULATORY_VIOLATION = "regulatory_violation"  # Regulatory requirement violation

class ViolationSeverity(str, Enum):
    """Severity levels for violations"""
    LOW = "low"                         # Low impact violation
    MEDIUM = "medium"                   # Medium impact violation
    HIGH = "high"                       # High impact violation
    CRITICAL = "critical"               # Critical violation
    CATASTROPHIC = "catastrophic"       # Catastrophic violation

class RemediationStatus(str, Enum):
    """Remediation status"""
    PENDING = "pending"                 # Remediation pending
    IN_PROGRESS = "in_progress"         # Remediation in progress
    COMPLETED = "completed"             # Remediation completed
    VERIFIED = "verified"               # Remediation verified
    FAILED = "failed"                   # Remediation failed
    CANCELLED = "cancelled"             # Remediation cancelled

class AuditType(str, Enum):
    """Types of compliance audits"""
    INTERNAL = "internal"               # Internal audit
    EXTERNAL = "external"               # External audit
    REGULATORY = "regulatory"           # Regulatory audit
    THIRD_PARTY = "third_party"         # Third-party audit
    SELF_ASSESSMENT = "self_assessment" # Self-assessment
    CONTINUOUS = "continuous"           # Continuous monitoring

class ControlType(str, Enum):
    """Types of compliance controls"""
    PREVENTIVE = "preventive"           # Preventive control
    DETECTIVE = "detective"             # Detective control
    CORRECTIVE = "corrective"           # Corrective control
    COMPENSATING = "compensating"       # Compensating control
    ADMINISTRATIVE = "administrative"   # Administrative control
    TECHNICAL = "technical"             # Technical control
    PHYSICAL = "physical"               # Physical control

@dataclass
class ComplianceRequirement:
    """Compliance requirement definition"""
    requirement_id: str
    regulation: ComplianceRegulation
    title: str
    description: str
    
    # Requirement details
    control_type: ControlType
    mandatory: bool = True
    
    # Implementation
    implementation_guidance: str = ""
    testing_procedures: List[str] = field(default_factory=list)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    version: str = "1.0"
    
    # References
    regulatory_references: List[str] = field(default_factory=list)
    related_requirements: List[str] = field(default_factory=list)

@dataclass
class ComplianceControl:
    """Compliance control implementation"""
    control_id: str
    requirement_id: str
    name: str
    description: str
    
    # Control details
    control_type: ControlType
    implementation_status: ComplianceStatus
    
    # Implementation
    implementation_details: str = ""
    responsible_party: str = ""
    
    # Testing
    last_tested: Optional[datetime] = None
    test_results: str = ""
    test_frequency: Optional[timedelta] = None
    next_test_date: Optional[datetime] = None
    
    # Effectiveness
    effectiveness_rating: Optional[float] = None  # 0.0 to 1.0
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = ""

@dataclass
class ComplianceViolation:
    """Compliance violation record"""
    violation_id: str
    detected_at: datetime
    
    # Violation details
    violation_type: ViolationType
    severity: ViolationSeverity
    regulation: ComplianceRegulation
    requirement_id: Optional[str] = None
    
    # Description
    title: str = ""
    description: str = ""
    
    # Context
    affected_systems: List[str] = field(default_factory=list)
    affected_data: List[str] = field(default_factory=list)
    affected_users: List[str] = field(default_factory=list)
    
    # Detection
    detected_by: str = ""
    detection_method: str = ""
    
    # Impact assessment
    business_impact: str = ""
    regulatory_impact: str = ""
    financial_impact: Optional[float] = None
    
    # Status
    status: RemediationStatus = RemediationStatus.PENDING
    
    # Remediation
    remediation_plan: str = ""
    remediation_assigned_to: str = ""
    remediation_due_date: Optional[datetime] = None
    remediation_completed_at: Optional[datetime] = None
    
    # Verification
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    verification_notes: str = ""
    
    # Metadata
    created_by: str = ""
    updated_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class ComplianceAudit:
    """Compliance audit record"""
    audit_id: str
    audit_type: AuditType
    regulation: ComplianceRegulation
    
    # Audit details
    title: str
    description: str
    scope: str
    
    # Schedule
    planned_start_date: datetime
    planned_end_date: datetime
    actual_start_date: Optional[datetime] = None
    actual_end_date: Optional[datetime] = None
    
    # Participants
    auditor: str = ""
    audit_team: List[str] = field(default_factory=list)
    auditees: List[str] = field(default_factory=list)
    
    # Results
    findings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    overall_rating: Optional[ComplianceStatus] = None
    
    # Documentation
    audit_report: str = ""
    evidence_collected: List[str] = field(default_factory=list)
    
    # Follow-up
    follow_up_required: bool = False
    follow_up_date: Optional[datetime] = None
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = ""

@dataclass
class ComplianceMetrics:
    """Compliance metrics and KPIs"""
    regulation: ComplianceRegulation
    measurement_date: datetime
    
    # Overall compliance
    overall_compliance_score: float  # 0.0 to 1.0
    total_requirements: int
    compliant_requirements: int
    non_compliant_requirements: int
    
    # Controls
    total_controls: int
    implemented_controls: int
    tested_controls: int
    effective_controls: int
    
    # Violations
    total_violations: int
    open_violations: int
    resolved_violations: int
    critical_violations: int
    
    # Audits
    audits_completed: int
    audit_findings: int
    recommendations_implemented: int
    
    # Trends
    compliance_trend: str = ""  # "improving", "declining", "stable"
    
    def calculate_compliance_score(self) -> float:
        """Calculate overall compliance score"""
        if self.total_requirements == 0:
            return 1.0
        return self.compliant_requirements / self.total_requirements

class ComplianceDatabase:
    """Database for compliance management"""
    
    def __init__(self, db_path: str):
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path
        self.db_lock = threading.Lock()
        
        # Initialize database
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database"""
        
        with sqlite3.connect(self.db_path) as conn:
            # Requirements table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS compliance_requirements (
                    requirement_id TEXT PRIMARY KEY,
                    regulation TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    control_type TEXT NOT NULL,
                    mandatory BOOLEAN NOT NULL,
                    implementation_guidance TEXT,
                    testing_procedures TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    version TEXT NOT NULL,
                    regulatory_references TEXT,
                    related_requirements TEXT
                )
            """)
            
            # Controls table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS compliance_controls (
                    control_id TEXT PRIMARY KEY,
                    requirement_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    control_type TEXT NOT NULL,
                    implementation_status TEXT NOT NULL,
                    implementation_details TEXT,
                    responsible_party TEXT,
                    last_tested TEXT,
                    test_results TEXT,
                    test_frequency INTEGER,
                    next_test_date TEXT,
                    effectiveness_rating REAL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    created_by TEXT,
                    FOREIGN KEY (requirement_id) REFERENCES compliance_requirements (requirement_id)
                )
            """)
            
            # Violations table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS compliance_violations (
                    violation_id TEXT PRIMARY KEY,
                    detected_at TEXT NOT NULL,
                    violation_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    regulation TEXT NOT NULL,
                    requirement_id TEXT,
                    title TEXT,
                    description TEXT,
                    affected_systems TEXT,
                    affected_data TEXT,
                    affected_users TEXT,
                    detected_by TEXT,
                    detection_method TEXT,
                    business_impact TEXT,
                    regulatory_impact TEXT,
                    financial_impact REAL,
                    status TEXT NOT NULL,
                    remediation_plan TEXT,
                    remediation_assigned_to TEXT,
                    remediation_due_date TEXT,
                    remediation_completed_at TEXT,
                    verified_by TEXT,
                    verified_at TEXT,
                    verification_notes TEXT,
                    created_by TEXT,
                    updated_at TEXT NOT NULL
                )
            """)
            
            # Audits table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS compliance_audits (
                    audit_id TEXT PRIMARY KEY,
                    audit_type TEXT NOT NULL,
                    regulation TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    planned_start_date TEXT NOT NULL,
                    planned_end_date TEXT NOT NULL,
                    actual_start_date TEXT,
                    actual_end_date TEXT,
                    auditor TEXT,
                    audit_team TEXT,
                    auditees TEXT,
                    findings TEXT,
                    recommendations TEXT,
                    overall_rating TEXT,
                    audit_report TEXT,
                    evidence_collected TEXT,
                    follow_up_required BOOLEAN,
                    follow_up_date TEXT,
                    created_at TEXT NOT NULL,
                    created_by TEXT
                )
            """)
            
            # Metrics table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS compliance_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    regulation TEXT NOT NULL,
                    measurement_date TEXT NOT NULL,
                    overall_compliance_score REAL NOT NULL,
                    total_requirements INTEGER NOT NULL,
                    compliant_requirements INTEGER NOT NULL,
                    non_compliant_requirements INTEGER NOT NULL,
                    total_controls INTEGER NOT NULL,
                    implemented_controls INTEGER NOT NULL,
                    tested_controls INTEGER NOT NULL,
                    effective_controls INTEGER NOT NULL,
                    total_violations INTEGER NOT NULL,
                    open_violations INTEGER NOT NULL,
                    resolved_violations INTEGER NOT NULL,
                    critical_violations INTEGER NOT NULL,
                    audits_completed INTEGER NOT NULL,
                    audit_findings INTEGER NOT NULL,
                    recommendations_implemented INTEGER NOT NULL,
                    compliance_trend TEXT
                )
            """)
            
            # Create indexes
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requirements_regulation ON compliance_requirements(regulation)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_controls_requirement ON compliance_controls(requirement_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_violations_regulation ON compliance_violations(regulation)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_violations_severity ON compliance_violations(severity)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_violations_status ON compliance_violations(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audits_regulation ON compliance_audits(regulation)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_regulation ON compliance_metrics(regulation)")
            
            conn.commit()
    
    def store_requirement(self, requirement: ComplianceRequirement):
        """Store compliance requirement"""
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO compliance_requirements (
                        requirement_id, regulation, title, description, control_type,
                        mandatory, implementation_guidance, testing_procedures,
                        created_at, updated_at, version, regulatory_references,
                        related_requirements
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    requirement.requirement_id,
                    requirement.regulation,
                    requirement.title,
                    requirement.description,
                    requirement.control_type,
                    requirement.mandatory,
                    requirement.implementation_guidance,
                    json.dumps(requirement.testing_procedures),
                    requirement.created_at.isoformat(),
                    requirement.updated_at.isoformat(),
                    requirement.version,
                    json.dumps(requirement.regulatory_references),
                    json.dumps(requirement.related_requirements)
                ))
                conn.commit()
    
    def store_control(self, control: ComplianceControl):
        """Store compliance control"""
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO compliance_controls (
                        control_id, requirement_id, name, description, control_type,
                        implementation_status, implementation_details, responsible_party,
                        last_tested, test_results, test_frequency, next_test_date,
                        effectiveness_rating, created_at, updated_at, created_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    control.control_id,
                    control.requirement_id,
                    control.name,
                    control.description,
                    control.control_type,
                    control.implementation_status,
                    control.implementation_details,
                    control.responsible_party,
                    control.last_tested.isoformat() if control.last_tested else None,
                    control.test_results,
                    control.test_frequency.total_seconds() if control.test_frequency else None,
                    control.next_test_date.isoformat() if control.next_test_date else None,
                    control.effectiveness_rating,
                    control.created_at.isoformat(),
                    control.updated_at.isoformat(),
                    control.created_by
                ))
                conn.commit()
    
    def store_violation(self, violation: ComplianceViolation):
        """Store compliance violation"""
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO compliance_violations (
                        violation_id, detected_at, violation_type, severity, regulation,
                        requirement_id, title, description, affected_systems,
                        affected_data, affected_users, detected_by, detection_method,
                        business_impact, regulatory_impact, financial_impact, status,
                        remediation_plan, remediation_assigned_to, remediation_due_date,
                        remediation_completed_at, verified_by, verified_at,
                        verification_notes, created_by, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    violation.violation_id,
                    violation.detected_at.isoformat(),
                    violation.violation_type,
                    violation.severity,
                    violation.regulation,
                    violation.requirement_id,
                    violation.title,
                    violation.description,
                    json.dumps(violation.affected_systems),
                    json.dumps(violation.affected_data),
                    json.dumps(violation.affected_users),
                    violation.detected_by,
                    violation.detection_method,
                    violation.business_impact,
                    violation.regulatory_impact,
                    violation.financial_impact,
                    violation.status,
                    violation.remediation_plan,
                    violation.remediation_assigned_to,
                    violation.remediation_due_date.isoformat() if violation.remediation_due_date else None,
                    violation.remediation_completed_at.isoformat() if violation.remediation_completed_at else None,
                    violation.verified_by,
                    violation.verified_at.isoformat() if violation.verified_at else None,
                    violation.verification_notes,
                    violation.created_by,
                    violation.updated_at.isoformat()
                ))
                conn.commit()
    
    def store_audit(self, audit: ComplianceAudit):
        """Store compliance audit"""
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO compliance_audits (
                        audit_id, audit_type, regulation, title, description, scope,
                        planned_start_date, planned_end_date, actual_start_date,
                        actual_end_date, auditor, audit_team, auditees, findings,
                        recommendations, overall_rating, audit_report,
                        evidence_collected, follow_up_required, follow_up_date,
                        created_at, created_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    audit.audit_id,
                    audit.audit_type,
                    audit.regulation,
                    audit.title,
                    audit.description,
                    audit.scope,
                    audit.planned_start_date.isoformat(),
                    audit.planned_end_date.isoformat(),
                    audit.actual_start_date.isoformat() if audit.actual_start_date else None,
                    audit.actual_end_date.isoformat() if audit.actual_end_date else None,
                    audit.auditor,
                    json.dumps(audit.audit_team),
                    json.dumps(audit.auditees),
                    json.dumps(audit.findings),
                    json.dumps(audit.recommendations),
                    audit.overall_rating,
                    audit.audit_report,
                    json.dumps(audit.evidence_collected),
                    audit.follow_up_required,
                    audit.follow_up_date.isoformat() if audit.follow_up_date else None,
                    audit.created_at.isoformat(),
                    audit.created_by
                ))
                conn.commit()
    
    def store_metrics(self, metrics: ComplianceMetrics):
        """Store compliance metrics"""
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO compliance_metrics (
                        regulation, measurement_date, overall_compliance_score,
                        total_requirements, compliant_requirements, non_compliant_requirements,
                        total_controls, implemented_controls, tested_controls,
                        effective_controls, total_violations, open_violations,
                        resolved_violations, critical_violations, audits_completed,
                        audit_findings, recommendations_implemented, compliance_trend
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    metrics.regulation,
                    metrics.measurement_date.isoformat(),
                    metrics.overall_compliance_score,
                    metrics.total_requirements,
                    metrics.compliant_requirements,
                    metrics.non_compliant_requirements,
                    metrics.total_controls,
                    metrics.implemented_controls,
                    metrics.tested_controls,
                    metrics.effective_controls,
                    metrics.total_violations,
                    metrics.open_violations,
                    metrics.resolved_violations,
                    metrics.critical_violations,
                    metrics.audits_completed,
                    metrics.audit_findings,
                    metrics.recommendations_implemented,
                    metrics.compliance_trend
                ))
                conn.commit()
    
    def get_violations(
        self,
        regulation: Optional[ComplianceRegulation] = None,
        severity: Optional[ViolationSeverity] = None,
        status: Optional[RemediationStatus] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get compliance violations"""
        
        query = "SELECT * FROM compliance_violations WHERE 1=1"
        params = []
        
        if regulation:
            query += " AND regulation = ?"
            params.append(regulation)
        
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        
        if status:
            query += " AND status = ?"
            params.append(status)
        
        query += " ORDER BY detected_at DESC LIMIT ?"
        params.append(limit)
        
        with self.db_lock:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(query, params)
                columns = [description[0] for description in cursor.description]
                rows = cursor.fetchall()
        
        return [dict(zip(columns, row)) for row in rows]

class ComplianceManager:
    """Advanced Compliance Management and Regulatory Framework for Snash.World Security Framework
    
    Provides comprehensive compliance management capabilities:
    - Multi-regulation compliance (GDPR, CCPA, HIPAA, SOX, PCI-DSS, etc.)
    - Compliance requirements and controls management
    - Violation detection and remediation tracking
    - Audit management and reporting
    - Compliance metrics and dashboards
    - Automated compliance monitoring
    - Risk assessment and mitigation
    """
    
    def __init__(
        self,
        storage_path: str,
        audit_logger: Optional[AuditLogger] = None,
        data_protection: Optional[DataProtection] = None
    ):
        self.logger = logging.getLogger(__name__)
        self.audit_logger = audit_logger
        self.data_protection = data_protection
        
        # Initialize database
        db_path = os.path.join(storage_path, "compliance.db")
        os.makedirs(storage_path, exist_ok=True)
        self.database = ComplianceDatabase(db_path)
        
        # In-memory caches
        self.requirements: Dict[str, ComplianceRequirement] = {}
        self.controls: Dict[str, ComplianceControl] = {}
        self.violations: Dict[str, ComplianceViolation] = {}
        self.audits: Dict[str, ComplianceAudit] = {}
        
        # Configuration
        self.enabled_regulations: Set[ComplianceRegulation] = set()
        self.notification_handlers: Dict[str, Callable] = {}
        
        # Statistics
        self.stats = {
            "requirements_defined": 0,
            "controls_implemented": 0,
            "violations_detected": 0,
            "violations_resolved": 0,
            "audits_completed": 0,
            "compliance_score": 0.0
        }
        
        # Background tasks
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Initialize default requirements
        self._initialize_default_requirements()
        
        self.logger.info("ComplianceManager initialized")
    
    async def start(self):
        """Start compliance management system"""
        
        try:
            self.logger.info("Starting compliance management system")
            
            # Start background monitoring
            self.monitoring_task = asyncio.create_task(self._compliance_monitoring())
            
            self.logger.info("Compliance management system started")
            
        except Exception as e:
            self.logger.error(f"Failed to start compliance management system: {str(e)}")
            raise
    
    async def stop(self):
        """Stop compliance management system"""
        
        try:
            self.logger.info("Stopping compliance management system")
            
            # Cancel monitoring task
            if self.monitoring_task:
                self.monitoring_task.cancel()
                try:
                    await self.monitoring_task
                except asyncio.CancelledError:
                    pass
            
            self.logger.info("Compliance management system stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping compliance management system: {str(e)}")
    
    def enable_regulation(self, regulation: ComplianceRegulation):
        """Enable compliance regulation
        
        Args:
            regulation: Regulation to enable
        """
        
        self.enabled_regulations.add(regulation)
        self.logger.info(f"Enabled compliance regulation: {regulation}")
        
        # Log compliance event
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type=EventType.COMPLIANCE_ENABLED,
                category=EventCategory.COMPLIANCE,
                severity=EventSeverity.INFO,
                message=f"Compliance regulation enabled: {regulation}",
                metadata={"regulation": regulation}
            )
    
    def disable_regulation(self, regulation: ComplianceRegulation):
        """Disable compliance regulation
        
        Args:
            regulation: Regulation to disable
        """
        
        self.enabled_regulations.discard(regulation)
        self.logger.info(f"Disabled compliance regulation: {regulation}")
        
        # Log compliance event
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type=EventType.COMPLIANCE_DISABLED,
                category=EventCategory.COMPLIANCE,
                severity=EventSeverity.WARNING,
                message=f"Compliance regulation disabled: {regulation}",
                metadata={"regulation": regulation}
            )
    
    def add_requirement(self, requirement: ComplianceRequirement):
        """Add compliance requirement
        
        Args:
            requirement: Compliance requirement
        """
        
        self.requirements[requirement.requirement_id] = requirement
        self.database.store_requirement(requirement)
        
        # Update statistics
        self.stats["requirements_defined"] += 1
        
        self.logger.info(f"Added compliance requirement: {requirement.title}")
    
    def add_control(self, control: ComplianceControl):
        """Add compliance control
        
        Args:
            control: Compliance control
        """
        
        self.controls[control.control_id] = control
        self.database.store_control(control)
        
        # Update statistics
        if control.implementation_status == ComplianceStatus.COMPLIANT:
            self.stats["controls_implemented"] += 1
        
        self.logger.info(f"Added compliance control: {control.name}")
    
    def report_violation(
        self,
        violation_type: ViolationType,
        severity: ViolationSeverity,
        regulation: ComplianceRegulation,
        title: str,
        description: str,
        detected_by: str,
        requirement_id: Optional[str] = None,
        affected_systems: Optional[List[str]] = None,
        affected_data: Optional[List[str]] = None,
        affected_users: Optional[List[str]] = None,
        business_impact: str = "",
        financial_impact: Optional[float] = None
    ) -> str:
        """Report compliance violation
        
        Args:
            violation_type: Type of violation
            severity: Severity level
            regulation: Affected regulation
            title: Violation title
            description: Violation description
            detected_by: Who detected the violation
            requirement_id: Related requirement ID
            affected_systems: Affected systems
            affected_data: Affected data
            affected_users: Affected users
            business_impact: Business impact description
            financial_impact: Financial impact amount
            
        Returns:
            str: Violation ID
        """
        
        try:
            # Generate violation ID
            violation_id = f"viol_{uuid.uuid4().hex}"
            
            # Create violation record
            violation = ComplianceViolation(
                violation_id=violation_id,
                detected_at=datetime.utcnow(),
                violation_type=violation_type,
                severity=severity,
                regulation=regulation,
                requirement_id=requirement_id,
                title=title,
                description=description,
                affected_systems=affected_systems or [],
                affected_data=affected_data or [],
                affected_users=affected_users or [],
                detected_by=detected_by,
                detection_method="manual_report",
                business_impact=business_impact,
                financial_impact=financial_impact,
                created_by=detected_by
            )
            
            # Store violation
            self.violations[violation_id] = violation
            self.database.store_violation(violation)
            
            # Update statistics
            self.stats["violations_detected"] += 1
            
            # Log violation
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.COMPLIANCE_VIOLATION,
                    category=EventCategory.COMPLIANCE,
                    severity=self._map_violation_severity(severity),
                    message=f"Compliance violation reported: {title}",
                    user_id=detected_by,
                    metadata={
                        "violation_id": violation_id,
                        "violation_type": violation_type,
                        "severity": severity,
                        "regulation": regulation,
                        "affected_systems": affected_systems,
                        "affected_users": affected_users,
                        "financial_impact": financial_impact
                    }
                )
            
            # Send notifications
            self._send_violation_notification(violation)
            
            self.logger.warning(
                f"Compliance violation reported: {title} ({severity}, {regulation})"
            )
            
            return violation_id
            
        except Exception as e:
            self.logger.error(f"Failed to report compliance violation: {str(e)}")
            raise
    
    def update_violation_status(
        self,
        violation_id: str,
        status: RemediationStatus,
        updated_by: str,
        notes: str = ""
    ) -> bool:
        """Update violation remediation status
        
        Args:
            violation_id: Violation ID
            status: New status
            updated_by: User updating status
            notes: Update notes
            
        Returns:
            bool: Success status
        """
        
        try:
            violation = self.violations.get(violation_id)
            if not violation:
                self.logger.warning(f"Violation not found: {violation_id}")
                return False
            
            old_status = violation.status
            violation.status = status
            violation.updated_at = datetime.utcnow()
            
            # Update completion time if resolved
            if status == RemediationStatus.COMPLETED:
                violation.remediation_completed_at = datetime.utcnow()
                self.stats["violations_resolved"] += 1
            
            # Store updated violation
            self.database.store_violation(violation)
            
            # Log status update
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.COMPLIANCE_REMEDIATION,
                    category=EventCategory.COMPLIANCE,
                    severity=EventSeverity.INFO,
                    message=f"Violation status updated: {old_status} -> {status}",
                    user_id=updated_by,
                    metadata={
                        "violation_id": violation_id,
                        "old_status": old_status,
                        "new_status": status,
                        "notes": notes
                    }
                )
            
            self.logger.info(
                f"Updated violation {violation_id} status: {old_status} -> {status}"
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update violation status: {str(e)}")
            return False
    
    def create_audit(
        self,
        audit_type: AuditType,
        regulation: ComplianceRegulation,
        title: str,
        description: str,
        scope: str,
        planned_start_date: datetime,
        planned_end_date: datetime,
        auditor: str,
        created_by: str
    ) -> str:
        """Create compliance audit
        
        Args:
            audit_type: Type of audit
            regulation: Target regulation
            title: Audit title
            description: Audit description
            scope: Audit scope
            planned_start_date: Planned start date
            planned_end_date: Planned end date
            auditor: Lead auditor
            created_by: User creating audit
            
        Returns:
            str: Audit ID
        """
        
        try:
            # Generate audit ID
            audit_id = f"audit_{uuid.uuid4().hex}"
            
            # Create audit record
            audit = ComplianceAudit(
                audit_id=audit_id,
                audit_type=audit_type,
                regulation=regulation,
                title=title,
                description=description,
                scope=scope,
                planned_start_date=planned_start_date,
                planned_end_date=planned_end_date,
                auditor=auditor,
                created_by=created_by
            )
            
            # Store audit
            self.audits[audit_id] = audit
            self.database.store_audit(audit)
            
            # Log audit creation
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.AUDIT_STARTED,
                    category=EventCategory.COMPLIANCE,
                    severity=EventSeverity.INFO,
                    message=f"Compliance audit created: {title}",
                    user_id=created_by,
                    metadata={
                        "audit_id": audit_id,
                        "audit_type": audit_type,
                        "regulation": regulation,
                        "auditor": auditor,
                        "planned_start": planned_start_date.isoformat(),
                        "planned_end": planned_end_date.isoformat()
                    }
                )
            
            self.logger.info(f"Created compliance audit: {title} ({audit_type}, {regulation})")
            
            return audit_id
            
        except Exception as e:
            self.logger.error(f"Failed to create compliance audit: {str(e)}")
            raise
    
    def complete_audit(
        self,
        audit_id: str,
        findings: List[str],
        recommendations: List[str],
        overall_rating: ComplianceStatus,
        audit_report: str,
        completed_by: str
    ) -> bool:
        """Complete compliance audit
        
        Args:
            audit_id: Audit ID
            findings: Audit findings
            recommendations: Recommendations
            overall_rating: Overall compliance rating
            audit_report: Audit report
            completed_by: User completing audit
            
        Returns:
            bool: Success status
        """
        
        try:
            audit = self.audits.get(audit_id)
            if not audit:
                self.logger.warning(f"Audit not found: {audit_id}")
                return False
            
            # Update audit
            audit.actual_end_date = datetime.utcnow()
            audit.findings = findings
            audit.recommendations = recommendations
            audit.overall_rating = overall_rating
            audit.audit_report = audit_report
            
            # Store updated audit
            self.database.store_audit(audit)
            
            # Update statistics
            self.stats["audits_completed"] += 1
            
            # Log audit completion
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.AUDIT_COMPLETED,
                    category=EventCategory.COMPLIANCE,
                    severity=EventSeverity.INFO,
                    message=f"Compliance audit completed: {audit.title}",
                    user_id=completed_by,
                    metadata={
                        "audit_id": audit_id,
                        "overall_rating": overall_rating,
                        "findings_count": len(findings),
                        "recommendations_count": len(recommendations)
                    }
                )
            
            self.logger.info(
                f"Completed compliance audit: {audit.title} (Rating: {overall_rating})"
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to complete compliance audit: {str(e)}")
            return False
    
    def calculate_compliance_metrics(self, regulation: ComplianceRegulation) -> ComplianceMetrics:
        """Calculate compliance metrics for regulation
        
        Args:
            regulation: Target regulation
            
        Returns:
            ComplianceMetrics: Calculated metrics
        """
        
        try:
            # Get requirements for regulation
            requirements = [
                req for req in self.requirements.values()
                if req.regulation == regulation
            ]
            
            # Get controls for regulation
            controls = [
                ctrl for ctrl in self.controls.values()
                if any(req.requirement_id == ctrl.requirement_id for req in requirements)
            ]
            
            # Get violations for regulation
            violations = self.database.get_violations(regulation=regulation, limit=1000)
            
            # Calculate metrics
            total_requirements = len(requirements)
            compliant_requirements = len([
                req for req in requirements
                if any(
                    ctrl.requirement_id == req.requirement_id and
                    ctrl.implementation_status == ComplianceStatus.COMPLIANT
                    for ctrl in controls
                )
            ])
            non_compliant_requirements = total_requirements - compliant_requirements
            
            total_controls = len(controls)
            implemented_controls = len([
                ctrl for ctrl in controls
                if ctrl.implementation_status in [ComplianceStatus.COMPLIANT, ComplianceStatus.PARTIALLY_COMPLIANT]
            ])
            tested_controls = len([
                ctrl for ctrl in controls
                if ctrl.last_tested is not None
            ])
            effective_controls = len([
                ctrl for ctrl in controls
                if ctrl.effectiveness_rating and ctrl.effectiveness_rating >= 0.8
            ])
            
            total_violations = len(violations)
            open_violations = len([
                v for v in violations
                if v["status"] not in [RemediationStatus.COMPLETED, RemediationStatus.VERIFIED]
            ])
            resolved_violations = total_violations - open_violations
            critical_violations = len([
                v for v in violations
                if v["severity"] in [ViolationSeverity.CRITICAL, ViolationSeverity.CATASTROPHIC]
            ])
            
            # Create metrics
            metrics = ComplianceMetrics(
                regulation=regulation,
                measurement_date=datetime.utcnow(),
                overall_compliance_score=0.0,
                total_requirements=total_requirements,
                compliant_requirements=compliant_requirements,
                non_compliant_requirements=non_compliant_requirements,
                total_controls=total_controls,
                implemented_controls=implemented_controls,
                tested_controls=tested_controls,
                effective_controls=effective_controls,
                total_violations=total_violations,
                open_violations=open_violations,
                resolved_violations=resolved_violations,
                critical_violations=critical_violations,
                audits_completed=0,  # Would be calculated from audit history
                audit_findings=0,    # Would be calculated from audit history
                recommendations_implemented=0  # Would be calculated from audit history
            )
            
            # Calculate compliance score
            metrics.overall_compliance_score = metrics.calculate_compliance_score()
            
            # Store metrics
            self.database.store_metrics(metrics)
            
            # Update statistics
            self.stats["compliance_score"] = metrics.overall_compliance_score
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Failed to calculate compliance metrics: {str(e)}")
            raise
    
    def get_violations(
        self,
        regulation: Optional[ComplianceRegulation] = None,
        severity: Optional[ViolationSeverity] = None,
        status: Optional[RemediationStatus] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get compliance violations
        
        Args:
            regulation: Filter by regulation
            severity: Filter by severity
            status: Filter by status
            limit: Maximum number of violations
            
        Returns:
            List[Dict[str, Any]]: Violations
        """
        
        return self.database.get_violations(
            regulation=regulation,
            severity=severity,
            status=status,
            limit=limit
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get compliance statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        return dict(self.stats)
    
    def _initialize_default_requirements(self):
        """Initialize default compliance requirements"""
        
        # GDPR requirements
        gdpr_requirements = [
            ComplianceRequirement(
                requirement_id="gdpr_data_protection",
                regulation=ComplianceRegulation.GDPR,
                title="Data Protection by Design and by Default",
                description="Implement appropriate technical and organizational measures to ensure data protection",
                control_type=ControlType.TECHNICAL,
                implementation_guidance="Implement encryption, access controls, and data minimization",
                testing_procedures=["Review encryption implementation", "Test access controls"],
                regulatory_references=["Article 25"]
            ),
            ComplianceRequirement(
                requirement_id="gdpr_consent_management",
                regulation=ComplianceRegulation.GDPR,
                title="Lawful Basis and Consent Management",
                description="Ensure lawful basis for processing and proper consent management",
                control_type=ControlType.ADMINISTRATIVE,
                implementation_guidance="Implement consent management system and privacy notices",
                testing_procedures=["Review consent records", "Test consent withdrawal"],
                regulatory_references=["Article 6", "Article 7"]
            )
        ]
        
        # HIPAA requirements
        hipaa_requirements = [
            ComplianceRequirement(
                requirement_id="hipaa_access_control",
                regulation=ComplianceRegulation.HIPAA,
                title="Access Control",
                description="Implement procedures for granting access to PHI",
                control_type=ControlType.TECHNICAL,
                implementation_guidance="Implement role-based access control and user authentication",
                testing_procedures=["Review access logs", "Test authentication mechanisms"],
                regulatory_references=["164.312(a)(1)"]
            )
        ]
        
        # Add requirements
        for requirement in gdpr_requirements + hipaa_requirements:
            self.add_requirement(requirement)
    
    def _map_violation_severity(self, severity: ViolationSeverity) -> EventSeverity:
        """Map violation severity to audit event severity"""
        
        mapping = {
            ViolationSeverity.LOW: EventSeverity.INFO,
            ViolationSeverity.MEDIUM: EventSeverity.WARNING,
            ViolationSeverity.HIGH: EventSeverity.ERROR,
            ViolationSeverity.CRITICAL: EventSeverity.CRITICAL,
            ViolationSeverity.CATASTROPHIC: EventSeverity.CRITICAL
        }
        
        return mapping.get(severity, EventSeverity.WARNING)
    
    def _send_violation_notification(self, violation: ComplianceViolation):
        """Send violation notification"""
        
        try:
            # Send notifications based on severity
            if violation.severity in [ViolationSeverity.CRITICAL, ViolationSeverity.CATASTROPHIC]:
                # Send immediate notification
                for handler_name, handler in self.notification_handlers.items():
                    try:
                        handler(violation)
                    except Exception as e:
                        self.logger.error(f"Notification handler {handler_name} failed: {str(e)}")
        
        except Exception as e:
            self.logger.error(f"Failed to send violation notification: {str(e)}")
    
    async def _compliance_monitoring(self):
        """Background compliance monitoring"""
        
        while True:
            try:
                # Monitor for compliance violations
                await self._monitor_data_protection_compliance()
                await self._monitor_access_compliance()
                await self._monitor_retention_compliance()
                
                # Calculate compliance metrics
                for regulation in self.enabled_regulations:
                    self.calculate_compliance_metrics(regulation)
                
                # Wait before next monitoring cycle
                await asyncio.sleep(3600)  # Monitor every hour
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in compliance monitoring: {str(e)}")
                await asyncio.sleep(3600)
    
    async def _monitor_data_protection_compliance(self):
        """Monitor data protection compliance"""
        
        try:
            if not self.data_protection:
                return
            
            # Check for unencrypted sensitive data
            records = self.data_protection.get_data_records(
                classification=DataClassification.CONFIDENTIAL,
                limit=1000
            )
            
            for record in records:
                if record.get("protection_level") == "none":
                    self.report_violation(
                        violation_type=ViolationType.SECURITY_VIOLATION,
                        severity=ViolationSeverity.HIGH,
                        regulation=ComplianceRegulation.GDPR,
                        title="Unencrypted Sensitive Data",
                        description=f"Sensitive data record {record['record_id']} is not encrypted",
                        detected_by="compliance_monitor",
                        affected_data=[record["record_id"]]
                    )
        
        except Exception as e:
            self.logger.error(f"Error monitoring data protection compliance: {str(e)}")
    
    async def _monitor_access_compliance(self):
        """Monitor access compliance"""
        
        try:
            if not self.data_protection:
                return
            
            # Check for unauthorized access patterns
            access_requests = self.data_protection.get_access_requests(limit=1000)
            
            # Group by user and check for suspicious patterns
            user_access = defaultdict(list)
            for request in access_requests:
                user_access[request["user_id"]].append(request)
            
            for user_id, requests in user_access.items():
                # Check for excessive access
                if len(requests) > 100:  # Threshold for suspicious activity
                    self.report_violation(
                        violation_type=ViolationType.ACCESS_VIOLATION,
                        severity=ViolationSeverity.MEDIUM,
                        regulation=ComplianceRegulation.GDPR,
                        title="Excessive Data Access",
                        description=f"User {user_id} has accessed {len(requests)} records",
                        detected_by="compliance_monitor",
                        affected_users=[user_id]
                    )
        
        except Exception as e:
            self.logger.error(f"Error monitoring access compliance: {str(e)}")
    
    async def _monitor_retention_compliance(self):
        """Monitor data retention compliance"""
        
        try:
            if not self.data_protection:
                return
            
            # Check for data past retention period
            records = self.data_protection.get_data_records(limit=1000)
            
            current_time = datetime.utcnow()
            
            for record in records:
                if record.get("deletion_date"):
                    deletion_date = datetime.fromisoformat(record["deletion_date"])
                    if current_time > deletion_date and record["state"] != "deleted":
                        self.report_violation(
                            violation_type=ViolationType.RETENTION_VIOLATION,
                            severity=ViolationSeverity.HIGH,
                            regulation=ComplianceRegulation.GDPR,
                            title="Data Retention Violation",
                            description=f"Data record {record['record_id']} exceeds retention period",
                            detected_by="compliance_monitor",
                            affected_data=[record["record_id"]]
                        )
        
        except Exception as e:
            self.logger.error(f"Error monitoring retention compliance: {str(e)}")

# Example usage and testing
if __name__ == "__main__":
    import tempfile
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    async def test_compliance_manager():
        """Test compliance management system"""
        
        print("\n=== Testing Compliance Manager ===")
        
        # Create temporary storage
        with tempfile.TemporaryDirectory() as temp_dir:
            # Initialize compliance manager
            compliance_manager = ComplianceManager(temp_dir)
            
            try:
                # Start system
                await compliance_manager.start()
                
                # Enable regulations
                print("\n--- Enabling Regulations ---")
                compliance_manager.enable_regulation(ComplianceRegulation.GDPR)
                compliance_manager.enable_regulation(ComplianceRegulation.HIPAA)
                
                # Add custom control
                print("\n--- Adding Compliance Controls ---")
                control = ComplianceControl(
                    control_id="ctrl_encryption",
                    requirement_id="gdpr_data_protection",
                    name="Data Encryption Control",
                    description="Encrypt all sensitive data at rest and in transit",
                    control_type=ControlType.TECHNICAL,
                    implementation_status=ComplianceStatus.COMPLIANT,
                    implementation_details="AES-256 encryption implemented for all data",
                    responsible_party="security_team",
                    effectiveness_rating=0.95,
                    created_by="admin"
                )
                compliance_manager.add_control(control)
                
                # Report violations
                print("\n--- Reporting Compliance Violations ---")
                
                violation_id1 = compliance_manager.report_violation(
                    violation_type=ViolationType.DATA_BREACH,
                    severity=ViolationSeverity.CRITICAL,
                    regulation=ComplianceRegulation.GDPR,
                    title="Unauthorized Data Access",
                    description="Unauthorized access to customer personal data detected",
                    detected_by="security_monitor",
                    affected_systems=["customer_db"],
                    affected_data=["customer_records"],
                    affected_users=["user123", "user456"],
                    business_impact="Potential customer data exposure",
                    financial_impact=50000.0
                )
                print(f"Reported critical violation: {violation_id1}")
                
                violation_id2 = compliance_manager.report_violation(
                    violation_type=ViolationType.RETENTION_VIOLATION,
                    severity=ViolationSeverity.MEDIUM,
                    regulation=ComplianceRegulation.GDPR,
                    title="Data Retention Policy Violation",
                    description="Data retained beyond required retention period",
                    detected_by="compliance_audit",
                    affected_data=["old_customer_records"]
                )
                print(f"Reported retention violation: {violation_id2}")
                
                # Update violation status
                print("\n--- Updating Violation Status ---")
                success = compliance_manager.update_violation_status(
                    violation_id1,
                    RemediationStatus.IN_PROGRESS,
                    "security_team",
                    "Investigation started, access revoked"
                )
                print(f"Updated violation status: {success}")
                
                # Create audit
                print("\n--- Creating Compliance Audit ---")
                audit_id = compliance_manager.create_audit(
                    audit_type=AuditType.INTERNAL,
                    regulation=ComplianceRegulation.GDPR,
                    title="GDPR Compliance Assessment",
                    description="Internal assessment of GDPR compliance status",
                    scope="Data protection controls and procedures",
                    planned_start_date=datetime.utcnow(),
                    planned_end_date=datetime.utcnow() + timedelta(days=30),
                    auditor="internal_auditor",
                    created_by="compliance_manager"
                )
                print(f"Created audit: {audit_id}")
                
                # Complete audit
                print("\n--- Completing Audit ---")
                success = compliance_manager.complete_audit(
                    audit_id,
                    findings=[
                        "Data encryption properly implemented",
                        "Access controls need improvement",
                        "Audit logging is comprehensive"
                    ],
                    recommendations=[
                        "Implement multi-factor authentication",
                        "Enhance user access reviews",
                        "Update data retention policies"
                    ],
                    overall_rating=ComplianceStatus.PARTIALLY_COMPLIANT,
                    audit_report="Detailed audit report with findings and recommendations",
                    completed_by="internal_auditor"
                )
                print(f"Completed audit: {success}")
                
                # Calculate compliance metrics
                print("\n--- Calculating Compliance Metrics ---")
                metrics = compliance_manager.calculate_compliance_metrics(ComplianceRegulation.GDPR)
                print(f"GDPR Compliance Score: {metrics.overall_compliance_score:.2%}")
                print(f"Total Requirements: {metrics.total_requirements}")
                print(f"Compliant Requirements: {metrics.compliant_requirements}")
                print(f"Total Violations: {metrics.total_violations}")
                print(f"Open Violations: {metrics.open_violations}")
                
                # Get violations
                print("\n--- Getting Violations ---")
                violations = compliance_manager.get_violations(
                    regulation=ComplianceRegulation.GDPR,
                    limit=10
                )
                print(f"Found {len(violations)} GDPR violations")
                
                for violation in violations[:3]:  # Show first 3
                    print(f"  - {violation['title']} ({violation['severity']})")
                
                # Get statistics
                print("\n--- Compliance Statistics ---")
                stats = compliance_manager.get_statistics()
                for key, value in stats.items():
                    print(f"  {key}: {value}")
                
                # Wait a bit to see monitoring in action
                print("\n--- Monitoring (5 seconds) ---")
                await asyncio.sleep(5)
                
            finally:
                # Stop system
                await compliance_manager.stop()
        
        print("\n=== Compliance Manager Test Complete ===")
    
    # Run test
    asyncio.run(test_compliance_manager())