# Connect by Snash - Threat Detector
# Advanced Threat Detection and Security Monitoring System

import asyncio
import hashlib
import ipaddress
import json
import logging
import math
import re
import statistics
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable
from urllib.parse import urlparse

# Import security components
from .audit_logger import AuditLogger, EventType, EventCategory, EventSeverity

class ThreatType(str, Enum):
    """Types of security threats"""
    BRUTE_FORCE = "brute_force"
    SQL_INJECTION = "sql_injection"
    XSS = "xss"
    CSRF = "csrf"
    DIRECTORY_TRAVERSAL = "directory_traversal"
    COMMAND_INJECTION = "command_injection"
    MALWARE = "malware"
    PHISHING = "phishing"
    DDoS = "ddos"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    INSIDER_THREAT = "insider_threat"
    ANOMALOUS_BEHAVIOR = "anomalous_behavior"
    SUSPICIOUS_PATTERN = "suspicious_pattern"
    RATE_LIMIT_VIOLATION = "rate_limit_violation"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    MALICIOUS_PAYLOAD = "malicious_payload"
    RECONNAISSANCE = "reconnaissance"
    VULNERABILITY_SCAN = "vulnerability_scan"
    BOTNET_ACTIVITY = "botnet_activity"

class ThreatSeverity(str, Enum):
    """Threat severity levels"""
    CRITICAL = "critical"  # Immediate action required
    HIGH = "high"         # Urgent attention needed
    MEDIUM = "medium"     # Should be investigated
    LOW = "low"           # Monitor for patterns
    INFO = "info"         # Informational only

class ThreatStatus(str, Enum):
    """Threat detection status"""
    ACTIVE = "active"
    INVESTIGATING = "investigating"
    MITIGATED = "mitigated"
    FALSE_POSITIVE = "false_positive"
    RESOLVED = "resolved"

class DetectionMethod(str, Enum):
    """Threat detection methods"""
    SIGNATURE_BASED = "signature_based"
    BEHAVIORAL_ANALYSIS = "behavioral_analysis"
    ANOMALY_DETECTION = "anomaly_detection"
    MACHINE_LEARNING = "machine_learning"
    HEURISTIC_ANALYSIS = "heuristic_analysis"
    REPUTATION_BASED = "reputation_based"
    STATISTICAL_ANALYSIS = "statistical_analysis"
    PATTERN_MATCHING = "pattern_matching"

@dataclass
class ThreatIndicator:
    """Threat indicator data"""
    indicator_type: str  # ip, domain, hash, pattern, etc.
    value: str
    threat_types: Set[ThreatType]
    confidence: float  # 0.0 - 1.0
    source: str
    created_at: datetime
    expires_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_expired(self) -> bool:
        """Check if indicator has expired"""
        return self.expires_at is not None and datetime.utcnow() > self.expires_at

@dataclass
class ThreatEvent:
    """Detected threat event"""
    event_id: str
    timestamp: datetime
    
    # Threat classification
    threat_type: ThreatType
    severity: ThreatSeverity
    confidence: float  # 0.0 - 1.0
    
    # Detection information
    detection_method: DetectionMethod
    detector_name: str
    
    # Source information
    source_ip: Optional[str] = None
    source_port: Optional[int] = None
    user_agent: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # Target information
    target_resource: Optional[str] = None
    target_endpoint: Optional[str] = None
    
    # Event details
    description: str = ""
    raw_data: Optional[str] = None
    indicators: List[ThreatIndicator] = field(default_factory=list)
    
    # Response information
    status: ThreatStatus = ThreatStatus.ACTIVE
    mitigation_actions: List[str] = field(default_factory=list)
    
    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat(),
            "threat_type": self.threat_type,
            "severity": self.severity,
            "confidence": self.confidence,
            "detection_method": self.detection_method,
            "detector_name": self.detector_name,
            "source_ip": self.source_ip,
            "source_port": self.source_port,
            "user_agent": self.user_agent,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "target_resource": self.target_resource,
            "target_endpoint": self.target_endpoint,
            "description": self.description,
            "raw_data": self.raw_data,
            "indicators": [{
                "indicator_type": ind.indicator_type,
                "value": ind.value,
                "threat_types": list(ind.threat_types),
                "confidence": ind.confidence,
                "source": ind.source,
                "created_at": ind.created_at.isoformat(),
                "expires_at": ind.expires_at.isoformat() if ind.expires_at else None,
                "metadata": ind.metadata
            } for ind in self.indicators],
            "status": self.status,
            "mitigation_actions": self.mitigation_actions,
            "metadata": self.metadata
        }

@dataclass
class BehavioralProfile:
    """User behavioral profile for anomaly detection"""
    user_id: str
    created_at: datetime
    last_updated: datetime
    
    # Access patterns
    typical_login_times: List[int] = field(default_factory=list)  # Hours of day
    typical_ip_addresses: Set[str] = field(default_factory=set)
    typical_user_agents: Set[str] = field(default_factory=set)
    typical_endpoints: Dict[str, int] = field(default_factory=dict)  # endpoint -> frequency
    
    # Activity metrics
    avg_requests_per_hour: float = 0.0
    avg_session_duration: float = 0.0  # minutes
    typical_data_volume: float = 0.0  # bytes
    
    # Geographic patterns
    typical_countries: Set[str] = field(default_factory=set)
    typical_cities: Set[str] = field(default_factory=set)
    
    # Risk indicators
    failed_login_rate: float = 0.0
    privilege_escalation_attempts: int = 0
    
    def calculate_anomaly_score(self, current_activity: Dict[str, Any]) -> float:
        """Calculate anomaly score for current activity
        
        Args:
            current_activity: Current user activity data
            
        Returns:
            float: Anomaly score (0.0 - 1.0)
        """
        
        anomaly_score = 0.0
        factors = 0
        
        # Check login time anomaly
        current_hour = current_activity.get("login_hour")
        if current_hour is not None and self.typical_login_times:
            if current_hour not in self.typical_login_times:
                anomaly_score += 0.3
            factors += 1
        
        # Check IP address anomaly
        current_ip = current_activity.get("ip_address")
        if current_ip and self.typical_ip_addresses:
            if current_ip not in self.typical_ip_addresses:
                anomaly_score += 0.4
            factors += 1
        
        # Check user agent anomaly
        current_ua = current_activity.get("user_agent")
        if current_ua and self.typical_user_agents:
            if current_ua not in self.typical_user_agents:
                anomaly_score += 0.2
            factors += 1
        
        # Check request rate anomaly
        current_rate = current_activity.get("requests_per_hour", 0)
        if self.avg_requests_per_hour > 0:
            rate_deviation = abs(current_rate - self.avg_requests_per_hour) / self.avg_requests_per_hour
            if rate_deviation > 2.0:  # More than 200% deviation
                anomaly_score += min(0.5, rate_deviation * 0.1)
            factors += 1
        
        # Check geographic anomaly
        current_country = current_activity.get("country")
        if current_country and self.typical_countries:
            if current_country not in self.typical_countries:
                anomaly_score += 0.3
            factors += 1
        
        # Normalize score
        if factors > 0:
            anomaly_score = min(1.0, anomaly_score / factors)
        
        return anomaly_score

class SignatureDetector:
    """Signature-based threat detection"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # SQL injection patterns
        self.sql_injection_patterns = [
            r"('|(\-\-)|(;)|(\||\|)|(\*|\*))",
            r"((\%27)|(\'))(\%6F|o|\%4F)(\%72|r|\%52)",
            r"((\%27)|(\'))(\%75|u|\%55)(\%6E|n|\%4E)(\%69|i|\%49)(\%6F|o|\%4F)(\%6E|n|\%4E)",
            r"((\%27)|(\'))(\%73|s|\%53)(\%65|e|\%45)(\%6C|l|\%4C)(\%65|e|\%45)(\%63|c|\%43)(\%74|t|\%54)",
            r"exec(\s|\+)+(s|x)p\w+",
            r"union.*select",
            r"drop\s+table",
            r"insert\s+into",
            r"delete\s+from"
        ]
        
        # XSS patterns
        self.xss_patterns = [
            r"<script[^>]*>.*?</script>",
            r"javascript:",
            r"on\w+\s*=",
            r"<iframe[^>]*>",
            r"<object[^>]*>",
            r"<embed[^>]*>",
            r"<link[^>]*>",
            r"<meta[^>]*>",
            r"vbscript:",
            r"expression\s*\("
        ]
        
        # Directory traversal patterns
        self.directory_traversal_patterns = [
            r"\.\./",
            r"\.\.\\",
            r"\%2e\%2e\%2f",
            r"\%2e\%2e\%5c",
            r"\%252e\%252e\%252f",
            r"\%c0\%ae\%c0\%ae\%c0\%af"
        ]
        
        # Command injection patterns
        self.command_injection_patterns = [
            r"[;&|`$(){}\[\]]",
            r"\b(cat|ls|pwd|id|whoami|uname|ps|netstat|ifconfig)\b",
            r"\b(cmd|powershell|bash|sh)\b",
            r"\b(wget|curl|nc|telnet|ssh)\b"
        ]
        
        # Compile patterns
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns for better performance"""
        
        self.compiled_sql_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.sql_injection_patterns]
        self.compiled_xss_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.xss_patterns]
        self.compiled_traversal_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.directory_traversal_patterns]
        self.compiled_command_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.command_injection_patterns]
    
    def detect_sql_injection(self, payload: str) -> Optional[ThreatEvent]:
        """Detect SQL injection attempts"""
        
        for pattern in self.compiled_sql_patterns:
            if pattern.search(payload):
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.SQL_INJECTION,
                    severity=ThreatSeverity.HIGH,
                    confidence=0.8,
                    detection_method=DetectionMethod.SIGNATURE_BASED,
                    detector_name="SignatureDetector",
                    description=f"SQL injection pattern detected: {pattern.pattern}",
                    raw_data=payload[:1000],  # Limit raw data size
                    indicators=[
                        ThreatIndicator(
                            indicator_type="pattern",
                            value=pattern.pattern,
                            threat_types={ThreatType.SQL_INJECTION},
                            confidence=0.8,
                            source="signature_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
        
        return None
    
    def detect_xss(self, payload: str) -> Optional[ThreatEvent]:
        """Detect XSS attempts"""
        
        for pattern in self.compiled_xss_patterns:
            if pattern.search(payload):
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.XSS,
                    severity=ThreatSeverity.MEDIUM,
                    confidence=0.7,
                    detection_method=DetectionMethod.SIGNATURE_BASED,
                    detector_name="SignatureDetector",
                    description=f"XSS pattern detected: {pattern.pattern}",
                    raw_data=payload[:1000],
                    indicators=[
                        ThreatIndicator(
                            indicator_type="pattern",
                            value=pattern.pattern,
                            threat_types={ThreatType.XSS},
                            confidence=0.7,
                            source="signature_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
        
        return None
    
    def detect_directory_traversal(self, payload: str) -> Optional[ThreatEvent]:
        """Detect directory traversal attempts"""
        
        for pattern in self.compiled_traversal_patterns:
            if pattern.search(payload):
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.DIRECTORY_TRAVERSAL,
                    severity=ThreatSeverity.MEDIUM,
                    confidence=0.8,
                    detection_method=DetectionMethod.SIGNATURE_BASED,
                    detector_name="SignatureDetector",
                    description=f"Directory traversal pattern detected: {pattern.pattern}",
                    raw_data=payload[:1000],
                    indicators=[
                        ThreatIndicator(
                            indicator_type="pattern",
                            value=pattern.pattern,
                            threat_types={ThreatType.DIRECTORY_TRAVERSAL},
                            confidence=0.8,
                            source="signature_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
        
        return None
    
    def detect_command_injection(self, payload: str) -> Optional[ThreatEvent]:
        """Detect command injection attempts"""
        
        for pattern in self.compiled_command_patterns:
            if pattern.search(payload):
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.COMMAND_INJECTION,
                    severity=ThreatSeverity.HIGH,
                    confidence=0.8,
                    detection_method=DetectionMethod.SIGNATURE_BASED,
                    detector_name="SignatureDetector",
                    description=f"Command injection pattern detected: {pattern.pattern}",
                    raw_data=payload[:1000],
                    indicators=[
                        ThreatIndicator(
                            indicator_type="pattern",
                            value=pattern.pattern,
                            threat_types={ThreatType.COMMAND_INJECTION},
                            confidence=0.8,
                            source="signature_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
        
        return None
    
    def scan_payload(self, payload: str, source_ip: Optional[str] = None) -> List[ThreatEvent]:
        """Scan payload for multiple threat types
        
        Args:
            payload: Data to scan
            source_ip: Source IP address
            
        Returns:
            List[ThreatEvent]: Detected threats
        """
        
        threats = []
        
        # Check for SQL injection
        sql_threat = self.detect_sql_injection(payload)
        if sql_threat:
            sql_threat.source_ip = source_ip
            threats.append(sql_threat)
        
        # Check for XSS
        xss_threat = self.detect_xss(payload)
        if xss_threat:
            xss_threat.source_ip = source_ip
            threats.append(xss_threat)
        
        # Check for directory traversal
        traversal_threat = self.detect_directory_traversal(payload)
        if traversal_threat:
            traversal_threat.source_ip = source_ip
            threats.append(traversal_threat)
        
        # Check for command injection
        command_threat = self.detect_command_injection(payload)
        if command_threat:
            command_threat.source_ip = source_ip
            threats.append(command_threat)
        
        return threats

class BehavioralAnalyzer:
    """Behavioral analysis for anomaly detection"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # User profiles
        self.user_profiles: Dict[str, BehavioralProfile] = {}
        self.profile_lock = threading.Lock()
        
        # Activity tracking
        self.user_activities: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self.ip_activities: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        
        # Thresholds
        self.anomaly_threshold = 0.7
        self.brute_force_threshold = 5  # Failed attempts
        self.rate_limit_threshold = 100  # Requests per minute
    
    def update_user_profile(self, user_id: str, activity: Dict[str, Any]):
        """Update user behavioral profile
        
        Args:
            user_id: User identifier
            activity: Activity data
        """
        
        with self.profile_lock:
            if user_id not in self.user_profiles:
                self.user_profiles[user_id] = BehavioralProfile(
                    user_id=user_id,
                    created_at=datetime.utcnow(),
                    last_updated=datetime.utcnow()
                )
            
            profile = self.user_profiles[user_id]
            
            # Update login times
            login_hour = activity.get("login_hour")
            if login_hour is not None:
                if login_hour not in profile.typical_login_times:
                    profile.typical_login_times.append(login_hour)
                    # Keep only recent patterns (last 30 unique hours)
                    if len(profile.typical_login_times) > 30:
                        profile.typical_login_times = profile.typical_login_times[-30:]
            
            # Update IP addresses
            ip_address = activity.get("ip_address")
            if ip_address:
                profile.typical_ip_addresses.add(ip_address)
                # Keep only recent IPs (last 20)
                if len(profile.typical_ip_addresses) > 20:
                    oldest_ips = list(profile.typical_ip_addresses)[:len(profile.typical_ip_addresses)-20]
                    for old_ip in oldest_ips:
                        profile.typical_ip_addresses.discard(old_ip)
            
            # Update user agents
            user_agent = activity.get("user_agent")
            if user_agent:
                profile.typical_user_agents.add(user_agent)
                # Keep only recent user agents (last 10)
                if len(profile.typical_user_agents) > 10:
                    oldest_uas = list(profile.typical_user_agents)[:len(profile.typical_user_agents)-10]
                    for old_ua in oldest_uas:
                        profile.typical_user_agents.discard(old_ua)
            
            # Update endpoints
            endpoint = activity.get("endpoint")
            if endpoint:
                profile.typical_endpoints[endpoint] = profile.typical_endpoints.get(endpoint, 0) + 1
            
            # Update geographic patterns
            country = activity.get("country")
            if country:
                profile.typical_countries.add(country)
            
            city = activity.get("city")
            if city:
                profile.typical_cities.add(city)
            
            # Update metrics
            requests_per_hour = activity.get("requests_per_hour")
            if requests_per_hour is not None:
                if profile.avg_requests_per_hour == 0:
                    profile.avg_requests_per_hour = requests_per_hour
                else:
                    # Exponential moving average
                    profile.avg_requests_per_hour = 0.9 * profile.avg_requests_per_hour + 0.1 * requests_per_hour
            
            session_duration = activity.get("session_duration")
            if session_duration is not None:
                if profile.avg_session_duration == 0:
                    profile.avg_session_duration = session_duration
                else:
                    profile.avg_session_duration = 0.9 * profile.avg_session_duration + 0.1 * session_duration
            
            profile.last_updated = datetime.utcnow()
    
    def analyze_user_behavior(self, user_id: str, current_activity: Dict[str, Any]) -> Optional[ThreatEvent]:
        """Analyze user behavior for anomalies
        
        Args:
            user_id: User identifier
            current_activity: Current activity data
            
        Returns:
            Optional[ThreatEvent]: Detected threat if any
        """
        
        with self.profile_lock:
            if user_id not in self.user_profiles:
                # No profile yet, create one
                self.update_user_profile(user_id, current_activity)
                return None
            
            profile = self.user_profiles[user_id]
            
            # Calculate anomaly score
            anomaly_score = profile.calculate_anomaly_score(current_activity)
            
            if anomaly_score >= self.anomaly_threshold:
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.ANOMALOUS_BEHAVIOR,
                    severity=self._get_severity_from_score(anomaly_score),
                    confidence=anomaly_score,
                    detection_method=DetectionMethod.BEHAVIORAL_ANALYSIS,
                    detector_name="BehavioralAnalyzer",
                    user_id=user_id,
                    source_ip=current_activity.get("ip_address"),
                    description=f"Anomalous behavior detected for user {user_id} (score: {anomaly_score:.2f})",
                    metadata={
                        "anomaly_score": anomaly_score,
                        "current_activity": current_activity,
                        "profile_summary": {
                            "typical_login_times": profile.typical_login_times,
                            "typical_ip_count": len(profile.typical_ip_addresses),
                            "avg_requests_per_hour": profile.avg_requests_per_hour
                        }
                    }
                )
        
        return None
    
    def detect_brute_force(self, user_id: str, ip_address: str, failed_attempt: bool) -> Optional[ThreatEvent]:
        """Detect brute force attacks
        
        Args:
            user_id: User identifier
            ip_address: Source IP address
            failed_attempt: Whether this was a failed login attempt
            
        Returns:
            Optional[ThreatEvent]: Detected threat if any
        """
        
        if not failed_attempt:
            return None
        
        # Track failed attempts by IP
        current_time = datetime.utcnow()
        self.ip_activities[ip_address].append({
            "timestamp": current_time,
            "user_id": user_id,
            "event_type": "failed_login"
        })
        
        # Count recent failed attempts (last 10 minutes)
        cutoff_time = current_time - timedelta(minutes=10)
        recent_failures = sum(
            1 for activity in self.ip_activities[ip_address]
            if activity["timestamp"] > cutoff_time and activity["event_type"] == "failed_login"
        )
        
        if recent_failures >= self.brute_force_threshold:
            return ThreatEvent(
                event_id=f"threat_{uuid.uuid4().hex}",
                timestamp=current_time,
                threat_type=ThreatType.BRUTE_FORCE,
                severity=ThreatSeverity.HIGH,
                confidence=min(1.0, recent_failures / (self.brute_force_threshold * 2)),
                detection_method=DetectionMethod.STATISTICAL_ANALYSIS,
                detector_name="BehavioralAnalyzer",
                source_ip=ip_address,
                user_id=user_id,
                description=f"Brute force attack detected from {ip_address} ({recent_failures} failed attempts)",
                metadata={
                    "failed_attempts": recent_failures,
                    "time_window_minutes": 10,
                    "targeted_users": list(set(
                        activity["user_id"] for activity in self.ip_activities[ip_address]
                        if activity["timestamp"] > cutoff_time
                    ))
                }
            )
        
        return None
    
    def detect_rate_limit_violation(self, ip_address: str, request_count: int) -> Optional[ThreatEvent]:
        """Detect rate limit violations
        
        Args:
            ip_address: Source IP address
            request_count: Number of requests in the last minute
            
        Returns:
            Optional[ThreatEvent]: Detected threat if any
        """
        
        if request_count > self.rate_limit_threshold:
            severity = ThreatSeverity.MEDIUM
            if request_count > self.rate_limit_threshold * 5:
                severity = ThreatSeverity.HIGH
            elif request_count > self.rate_limit_threshold * 10:
                severity = ThreatSeverity.CRITICAL
            
            return ThreatEvent(
                event_id=f"threat_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                threat_type=ThreatType.RATE_LIMIT_VIOLATION,
                severity=severity,
                confidence=min(1.0, request_count / (self.rate_limit_threshold * 2)),
                detection_method=DetectionMethod.STATISTICAL_ANALYSIS,
                detector_name="BehavioralAnalyzer",
                source_ip=ip_address,
                description=f"Rate limit violation detected from {ip_address} ({request_count} requests/minute)",
                metadata={
                    "request_count": request_count,
                    "threshold": self.rate_limit_threshold,
                    "violation_ratio": request_count / self.rate_limit_threshold
                }
            )
        
        return None
    
    def _get_severity_from_score(self, score: float) -> ThreatSeverity:
        """Get threat severity from anomaly score"""
        
        if score >= 0.9:
            return ThreatSeverity.CRITICAL
        elif score >= 0.8:
            return ThreatSeverity.HIGH
        elif score >= 0.7:
            return ThreatSeverity.MEDIUM
        else:
            return ThreatSeverity.LOW

class ReputationAnalyzer:
    """IP and domain reputation analysis"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Reputation databases
        self.malicious_ips: Set[str] = set()
        self.malicious_domains: Set[str] = set()
        self.suspicious_ips: Set[str] = set()
        self.suspicious_domains: Set[str] = set()
        
        # Reputation scores (IP/domain -> score)
        self.ip_reputation: Dict[str, float] = {}
        self.domain_reputation: Dict[str, float] = {}
        
        # Load default reputation data
        self._load_default_reputation_data()
    
    def _load_default_reputation_data(self):
        """Load default reputation data"""
        
        # Add known malicious IP ranges (example)
        malicious_ranges = [
            "10.0.0.0/8",      # Private networks (for testing)
            "192.168.0.0/16",  # Private networks (for testing)
            "172.16.0.0/12"    # Private networks (for testing)
        ]
        
        # Add known malicious domains (example)
        malicious_domains = [
            "malware.example.com",
            "phishing.example.org",
            "botnet.example.net"
        ]
        
        self.malicious_domains.update(malicious_domains)
        
        self.logger.info(f"Loaded {len(malicious_domains)} malicious domains")
    
    def check_ip_reputation(self, ip_address: str) -> Optional[ThreatEvent]:
        """Check IP reputation
        
        Args:
            ip_address: IP address to check
            
        Returns:
            Optional[ThreatEvent]: Threat event if malicious IP detected
        """
        
        try:
            # Check if IP is in malicious list
            if ip_address in self.malicious_ips:
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.MALWARE,
                    severity=ThreatSeverity.HIGH,
                    confidence=0.9,
                    detection_method=DetectionMethod.REPUTATION_BASED,
                    detector_name="ReputationAnalyzer",
                    source_ip=ip_address,
                    description=f"Malicious IP address detected: {ip_address}",
                    indicators=[
                        ThreatIndicator(
                            indicator_type="ip",
                            value=ip_address,
                            threat_types={ThreatType.MALWARE},
                            confidence=0.9,
                            source="reputation_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
            
            # Check if IP is suspicious
            if ip_address in self.suspicious_ips:
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.SUSPICIOUS_PATTERN,
                    severity=ThreatSeverity.MEDIUM,
                    confidence=0.6,
                    detection_method=DetectionMethod.REPUTATION_BASED,
                    detector_name="ReputationAnalyzer",
                    source_ip=ip_address,
                    description=f"Suspicious IP address detected: {ip_address}"
                )
            
            # Check reputation score
            reputation_score = self.ip_reputation.get(ip_address, 0.5)  # Default neutral
            if reputation_score <= 0.3:  # Low reputation
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.SUSPICIOUS_PATTERN,
                    severity=ThreatSeverity.LOW,
                    confidence=1.0 - reputation_score,
                    detection_method=DetectionMethod.REPUTATION_BASED,
                    detector_name="ReputationAnalyzer",
                    source_ip=ip_address,
                    description=f"Low reputation IP address: {ip_address} (score: {reputation_score})",
                    metadata={"reputation_score": reputation_score}
                )
            
        except Exception as e:
            self.logger.error(f"Error checking IP reputation: {str(e)}")
        
        return None
    
    def check_domain_reputation(self, domain: str) -> Optional[ThreatEvent]:
        """Check domain reputation
        
        Args:
            domain: Domain to check
            
        Returns:
            Optional[ThreatEvent]: Threat event if malicious domain detected
        """
        
        try:
            # Normalize domain
            domain = domain.lower().strip()
            
            # Check if domain is in malicious list
            if domain in self.malicious_domains:
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.PHISHING,
                    severity=ThreatSeverity.HIGH,
                    confidence=0.9,
                    detection_method=DetectionMethod.REPUTATION_BASED,
                    detector_name="ReputationAnalyzer",
                    description=f"Malicious domain detected: {domain}",
                    indicators=[
                        ThreatIndicator(
                            indicator_type="domain",
                            value=domain,
                            threat_types={ThreatType.PHISHING, ThreatType.MALWARE},
                            confidence=0.9,
                            source="reputation_database",
                            created_at=datetime.utcnow()
                        )
                    ]
                )
            
            # Check if domain is suspicious
            if domain in self.suspicious_domains:
                return ThreatEvent(
                    event_id=f"threat_{uuid.uuid4().hex}",
                    timestamp=datetime.utcnow(),
                    threat_type=ThreatType.SUSPICIOUS_PATTERN,
                    severity=ThreatSeverity.MEDIUM,
                    confidence=0.6,
                    detection_method=DetectionMethod.REPUTATION_BASED,
                    detector_name="ReputationAnalyzer",
                    description=f"Suspicious domain detected: {domain}"
                )
            
        except Exception as e:
            self.logger.error(f"Error checking domain reputation: {str(e)}")
        
        return None
    
    def update_ip_reputation(self, ip_address: str, reputation_score: float, source: str = "manual"):
        """Update IP reputation score
        
        Args:
            ip_address: IP address
            reputation_score: Reputation score (0.0 - 1.0)
            source: Source of reputation data
        """
        
        self.ip_reputation[ip_address] = reputation_score
        
        # Update lists based on score
        if reputation_score <= 0.2:
            self.malicious_ips.add(ip_address)
            self.suspicious_ips.discard(ip_address)
        elif reputation_score <= 0.4:
            self.suspicious_ips.add(ip_address)
            self.malicious_ips.discard(ip_address)
        else:
            self.malicious_ips.discard(ip_address)
            self.suspicious_ips.discard(ip_address)
        
        self.logger.info(f"Updated IP reputation: {ip_address} -> {reputation_score} (source: {source})")
    
    def update_domain_reputation(self, domain: str, reputation_score: float, source: str = "manual"):
        """Update domain reputation score
        
        Args:
            domain: Domain name
            reputation_score: Reputation score (0.0 - 1.0)
            source: Source of reputation data
        """
        
        domain = domain.lower().strip()
        self.domain_reputation[domain] = reputation_score
        
        # Update lists based on score
        if reputation_score <= 0.2:
            self.malicious_domains.add(domain)
            self.suspicious_domains.discard(domain)
        elif reputation_score <= 0.4:
            self.suspicious_domains.add(domain)
            self.malicious_domains.discard(domain)
        else:
            self.malicious_domains.discard(domain)
            self.suspicious_domains.discard(domain)
        
        self.logger.info(f"Updated domain reputation: {domain} -> {reputation_score} (source: {source})")

class ThreatDetector:
    """Advanced Threat Detection System for Snash.World Security Framework
    
    Provides comprehensive threat detection using multiple analysis methods:
    - Signature-based detection
    - Behavioral analysis
    - Anomaly detection
    - Reputation analysis
    - Statistical analysis
    """
    
    def __init__(self, audit_logger: Optional[AuditLogger] = None):
        self.logger = logging.getLogger(__name__)
        self.audit_logger = audit_logger
        
        # Initialize detection engines
        self.signature_detector = SignatureDetector()
        self.behavioral_analyzer = BehavioralAnalyzer()
        self.reputation_analyzer = ReputationAnalyzer()
        
        # Threat storage
        self.active_threats: Dict[str, ThreatEvent] = {}
        self.threat_history: deque = deque(maxlen=10000)
        self.threat_lock = threading.Lock()
        
        # Alert handlers
        self.alert_handlers: List[Callable[[ThreatEvent], None]] = []
        
        # Statistics
        self.detection_stats = {
            "total_scans": 0,
            "threats_detected": 0,
            "false_positives": 0,
            "threats_by_type": defaultdict(int),
            "threats_by_severity": defaultdict(int)
        }
        
        # Configuration
        self.auto_mitigation_enabled = True
        self.alert_threshold = ThreatSeverity.MEDIUM
        
        self.logger.info("ThreatDetector initialized")
    
    def scan_request(
        self,
        request_data: Dict[str, Any],
        user_id: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[ThreatEvent]:
        """Scan incoming request for threats
        
        Args:
            request_data: Request data to analyze
            user_id: User identifier
            session_id: Session identifier
            
        Returns:
            List[ThreatEvent]: Detected threats
        """
        
        threats = []
        
        try:
            self.detection_stats["total_scans"] += 1
            
            # Extract request components
            ip_address = request_data.get("ip_address")
            user_agent = request_data.get("user_agent")
            url = request_data.get("url")
            headers = request_data.get("headers", {})
            body = request_data.get("body", "")
            method = request_data.get("method", "GET")
            
            # 1. Signature-based detection
            signature_threats = self._run_signature_detection(request_data)
            threats.extend(signature_threats)
            
            # 2. Reputation analysis
            if ip_address:
                ip_threat = self.reputation_analyzer.check_ip_reputation(ip_address)
                if ip_threat:
                    ip_threat.user_id = user_id
                    ip_threat.session_id = session_id
                    threats.append(ip_threat)
            
            # Check domain reputation from URL
            if url:
                try:
                    parsed_url = urlparse(url)
                    if parsed_url.hostname:
                        domain_threat = self.reputation_analyzer.check_domain_reputation(parsed_url.hostname)
                        if domain_threat:
                            domain_threat.user_id = user_id
                            domain_threat.session_id = session_id
                            domain_threat.source_ip = ip_address
                            threats.append(domain_threat)
                except Exception as e:
                    self.logger.debug(f"Error parsing URL for reputation check: {str(e)}")
            
            # 3. Behavioral analysis (if user is authenticated)
            if user_id:
                behavioral_threats = self._run_behavioral_analysis(request_data, user_id)
                threats.extend(behavioral_threats)
            
            # 4. Rate limiting analysis
            if ip_address:
                rate_threat = self._check_rate_limiting(ip_address)
                if rate_threat:
                    rate_threat.user_id = user_id
                    rate_threat.session_id = session_id
                    threats.append(rate_threat)
            
            # Process detected threats
            for threat in threats:
                self._process_threat(threat)
            
            # Update statistics
            if threats:
                self.detection_stats["threats_detected"] += len(threats)
                for threat in threats:
                    self.detection_stats["threats_by_type"][threat.threat_type] += 1
                    self.detection_stats["threats_by_severity"][threat.severity] += 1
            
        except Exception as e:
            self.logger.error(f"Error during threat scanning: {str(e)}")
        
        return threats
    
    def scan_payload(self, payload: str, source_ip: Optional[str] = None) -> List[ThreatEvent]:
        """Scan payload for threats
        
        Args:
            payload: Payload to scan
            source_ip: Source IP address
            
        Returns:
            List[ThreatEvent]: Detected threats
        """
        
        threats = self.signature_detector.scan_payload(payload, source_ip)
        
        for threat in threats:
            self._process_threat(threat)
        
        return threats
    
    def report_authentication_event(
        self,
        user_id: str,
        ip_address: str,
        success: bool,
        user_agent: Optional[str] = None
    ) -> List[ThreatEvent]:
        """Report authentication event for analysis
        
        Args:
            user_id: User identifier
            ip_address: Source IP address
            success: Whether authentication was successful
            user_agent: User agent string
            
        Returns:
            List[ThreatEvent]: Detected threats
        """
        
        threats = []
        
        try:
            # Check for brute force attacks
            brute_force_threat = self.behavioral_analyzer.detect_brute_force(
                user_id, ip_address, not success
            )
            if brute_force_threat:
                brute_force_threat.user_agent = user_agent
                threats.append(brute_force_threat)
                self._process_threat(brute_force_threat)
            
            # Update user profile if successful
            if success:
                current_time = datetime.utcnow()
                activity = {
                    "login_hour": current_time.hour,
                    "ip_address": ip_address,
                    "user_agent": user_agent,
                    "timestamp": current_time
                }
                self.behavioral_analyzer.update_user_profile(user_id, activity)
        
        except Exception as e:
            self.logger.error(f"Error processing authentication event: {str(e)}")
        
        return threats
    
    def get_active_threats(self, severity_filter: Optional[ThreatSeverity] = None) -> List[ThreatEvent]:
        """Get active threats
        
        Args:
            severity_filter: Filter by severity level
            
        Returns:
            List[ThreatEvent]: Active threats
        """
        
        with self.threat_lock:
            threats = list(self.active_threats.values())
            
            if severity_filter:
                threats = [t for t in threats if t.severity == severity_filter]
            
            return threats
    
    def get_threat_statistics(self) -> Dict[str, Any]:
        """Get threat detection statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        with self.threat_lock:
            stats = dict(self.detection_stats)
            stats["active_threats"] = len(self.active_threats)
            stats["total_threat_history"] = len(self.threat_history)
            
            # Calculate detection rate
            if stats["total_scans"] > 0:
                stats["detection_rate"] = stats["threats_detected"] / stats["total_scans"]
            else:
                stats["detection_rate"] = 0.0
            
            return stats
    
    def update_threat_status(self, threat_id: str, status: ThreatStatus, notes: Optional[str] = None):
        """Update threat status
        
        Args:
            threat_id: Threat identifier
            status: New status
            notes: Optional notes
        """
        
        with self.threat_lock:
            if threat_id in self.active_threats:
                threat = self.active_threats[threat_id]
                old_status = threat.status
                threat.status = status
                
                if notes:
                    threat.metadata["status_notes"] = notes
                
                # Remove from active threats if resolved
                if status in [ThreatStatus.RESOLVED, ThreatStatus.FALSE_POSITIVE, ThreatStatus.MITIGATED]:
                    del self.active_threats[threat_id]
                    
                    if status == ThreatStatus.FALSE_POSITIVE:
                        self.detection_stats["false_positives"] += 1
                
                self.logger.info(f"Updated threat {threat_id} status: {old_status} -> {status}")
                
                # Log to audit system
                if self.audit_logger:
                    self.audit_logger.log_event(
                        event_type=EventType.SECURITY_ALERT,
                        category=EventCategory.SECURITY_VIOLATION,
                        severity=EventSeverity.INFO,
                        message=f"Threat status updated: {threat_id}",
                        metadata={
                            "threat_id": threat_id,
                            "old_status": old_status,
                            "new_status": status,
                            "notes": notes
                        }
                    )
    
    def add_alert_handler(self, handler: Callable[[ThreatEvent], None]):
        """Add threat alert handler
        
        Args:
            handler: Alert handler function
        """
        
        self.alert_handlers.append(handler)
        self.logger.info(f"Added threat alert handler: {handler.__name__}")
    
    def remove_alert_handler(self, handler: Callable[[ThreatEvent], None]):
        """Remove threat alert handler
        
        Args:
            handler: Alert handler function
        """
        
        if handler in self.alert_handlers:
            self.alert_handlers.remove(handler)
            self.logger.info(f"Removed threat alert handler: {handler.__name__}")
    
    def _run_signature_detection(self, request_data: Dict[str, Any]) -> List[ThreatEvent]:
        """Run signature-based detection"""
        
        threats = []
        
        # Scan URL parameters
        url = request_data.get("url", "")
        if url:
            url_threats = self.signature_detector.scan_payload(url, request_data.get("ip_address"))
            threats.extend(url_threats)
        
        # Scan request body
        body = request_data.get("body", "")
        if body:
            body_threats = self.signature_detector.scan_payload(body, request_data.get("ip_address"))
            threats.extend(body_threats)
        
        # Scan headers
        headers = request_data.get("headers", {})
        for header_name, header_value in headers.items():
            if isinstance(header_value, str):
                header_threats = self.signature_detector.scan_payload(
                    f"{header_name}: {header_value}", request_data.get("ip_address")
                )
                threats.extend(header_threats)
        
        # Add request context to threats
        for threat in threats:
            threat.user_id = request_data.get("user_id")
            threat.session_id = request_data.get("session_id")
            threat.target_endpoint = request_data.get("endpoint")
            threat.user_agent = request_data.get("user_agent")
        
        return threats
    
    def _run_behavioral_analysis(self, request_data: Dict[str, Any], user_id: str) -> List[ThreatEvent]:
        """Run behavioral analysis"""
        
        threats = []
        
        try:
            # Prepare activity data
            current_time = datetime.utcnow()
            activity = {
                "timestamp": current_time,
                "login_hour": current_time.hour,
                "ip_address": request_data.get("ip_address"),
                "user_agent": request_data.get("user_agent"),
                "endpoint": request_data.get("endpoint"),
                "method": request_data.get("method"),
                "country": request_data.get("country"),
                "city": request_data.get("city")
            }
            
            # Analyze behavior
            behavioral_threat = self.behavioral_analyzer.analyze_user_behavior(user_id, activity)
            if behavioral_threat:
                threats.append(behavioral_threat)
            
            # Update profile
            self.behavioral_analyzer.update_user_profile(user_id, activity)
        
        except Exception as e:
            self.logger.error(f"Error in behavioral analysis: {str(e)}")
        
        return threats
    
    def _check_rate_limiting(self, ip_address: str) -> Optional[ThreatEvent]:
        """Check for rate limiting violations"""
        
        try:
            # This is a simplified implementation
            # In a real system, you would track request rates more accurately
            current_time = datetime.utcnow()
            
            # Get recent activities for this IP
            recent_activities = [
                activity for activity in self.behavioral_analyzer.ip_activities[ip_address]
                if current_time - activity.get("timestamp", current_time) < timedelta(minutes=1)
            ]
            
            request_count = len(recent_activities)
            
            return self.behavioral_analyzer.detect_rate_limit_violation(ip_address, request_count)
        
        except Exception as e:
            self.logger.error(f"Error checking rate limiting: {str(e)}")
            return None
    
    def _process_threat(self, threat: ThreatEvent):
        """Process detected threat"""
        
        try:
            with self.threat_lock:
                # Store threat
                self.active_threats[threat.event_id] = threat
                self.threat_history.append(threat)
            
            # Log to audit system
            if self.audit_logger:
                self.audit_logger.log_security_event(
                    event_type=EventType.SECURITY_ALERT,
                    severity=self._map_threat_severity_to_audit_severity(threat.severity),
                    message=f"Threat detected: {threat.threat_type}",
                    threat_indicators=[ind.value for ind in threat.indicators],
                    risk_score=threat.confidence,
                    ip_address=threat.source_ip,
                    user_id=threat.user_id,
                    metadata={
                        "threat_id": threat.event_id,
                        "threat_type": threat.threat_type,
                        "detection_method": threat.detection_method,
                        "detector_name": threat.detector_name,
                        "confidence": threat.confidence,
                        "description": threat.description
                    }
                )
            
            # Trigger alerts
            self._trigger_alerts(threat)
            
            # Auto-mitigation
            if self.auto_mitigation_enabled:
                self._auto_mitigate_threat(threat)
            
            self.logger.warning(
                f"Threat detected: {threat.threat_type} (severity: {threat.severity}, "
                f"confidence: {threat.confidence:.2f}) from {threat.source_ip or 'unknown'}"
            )
        
        except Exception as e:
            self.logger.error(f"Error processing threat: {str(e)}")
    
    def _trigger_alerts(self, threat: ThreatEvent):
        """Trigger alert handlers"""
        
        # Check if threat meets alert threshold
        severity_levels = {
            ThreatSeverity.INFO: 0,
            ThreatSeverity.LOW: 1,
            ThreatSeverity.MEDIUM: 2,
            ThreatSeverity.HIGH: 3,
            ThreatSeverity.CRITICAL: 4
        }
        
        if severity_levels.get(threat.severity, 0) >= severity_levels.get(self.alert_threshold, 2):
            for handler in self.alert_handlers:
                try:
                    handler(threat)
                except Exception as e:
                    self.logger.error(f"Alert handler {handler.__name__} failed: {str(e)}")
    
    def _auto_mitigate_threat(self, threat: ThreatEvent):
        """Auto-mitigate threat based on type and severity"""
        
        try:
            mitigation_actions = []
            
            # High-severity threats from specific IPs
            if threat.severity in [ThreatSeverity.HIGH, ThreatSeverity.CRITICAL] and threat.source_ip:
                # In a real implementation, you would integrate with firewall/WAF
                mitigation_actions.append(f"Block IP {threat.source_ip}")
                self.logger.warning(f"Auto-mitigation: Would block IP {threat.source_ip}")
            
            # Brute force attacks
            if threat.threat_type == ThreatType.BRUTE_FORCE:
                mitigation_actions.append("Increase authentication delays")
                mitigation_actions.append("Require CAPTCHA")
            
            # Rate limiting violations
            if threat.threat_type == ThreatType.RATE_LIMIT_VIOLATION:
                mitigation_actions.append("Apply rate limiting")
            
            # Update threat with mitigation actions
            threat.mitigation_actions.extend(mitigation_actions)
            
            if mitigation_actions:
                self.logger.info(f"Auto-mitigation actions for {threat.event_id}: {mitigation_actions}")
        
        except Exception as e:
            self.logger.error(f"Error in auto-mitigation: {str(e)}")
    
    def _map_threat_severity_to_audit_severity(self, threat_severity: ThreatSeverity) -> EventSeverity:
        """Map threat severity to audit event severity"""
        
        mapping = {
            ThreatSeverity.CRITICAL: EventSeverity.CRITICAL,
            ThreatSeverity.HIGH: EventSeverity.HIGH,
            ThreatSeverity.MEDIUM: EventSeverity.MEDIUM,
            ThreatSeverity.LOW: EventSeverity.LOW,
            ThreatSeverity.INFO: EventSeverity.INFO
        }
        
        return mapping.get(threat_severity, EventSeverity.MEDIUM)

# Example usage and testing
if __name__ == "__main__":
    import sys
    import os
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize threat detector
    detector = ThreatDetector()
    
    # Add a simple alert handler
    def simple_alert_handler(threat: ThreatEvent):
        print(f"ALERT: {threat.threat_type} detected from {threat.source_ip} (severity: {threat.severity})")
    
    detector.add_alert_handler(simple_alert_handler)
    
    # Test signature detection
    print("\n=== Testing Signature Detection ===")
    
    # Test SQL injection
    sql_payload = "SELECT * FROM users WHERE id = 1' OR '1'='1"
    sql_threats = detector.scan_payload(sql_payload, "192.168.1.100")
    print(f"SQL injection test: {len(sql_threats)} threats detected")
    
    # Test XSS
    xss_payload = "<script>alert('XSS')</script>"
    xss_threats = detector.scan_payload(xss_payload, "192.168.1.101")
    print(f"XSS test: {len(xss_threats)} threats detected")
    
    # Test directory traversal
    traversal_payload = "../../../etc/passwd"
    traversal_threats = detector.scan_payload(traversal_payload, "192.168.1.102")
    print(f"Directory traversal test: {len(traversal_threats)} threats detected")
    
    # Test request scanning
    print("\n=== Testing Request Scanning ===")
    
    malicious_request = {
        "ip_address": "192.168.1.200",
        "user_agent": "Mozilla/5.0 (compatible; scanner)",
        "url": "http://example.com/login?user=admin'--",
        "method": "POST",
        "headers": {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Forwarded-For": "10.0.0.1"
        },
        "body": "username=admin&password=' OR 1=1--",
        "user_id": "test_user",
        "session_id": "sess_123"
    }
    
    request_threats = detector.scan_request(malicious_request)
    print(f"Malicious request test: {len(request_threats)} threats detected")
    
    # Test authentication events
    print("\n=== Testing Authentication Events ===")
    
    # Simulate multiple failed login attempts
    for i in range(6):
        auth_threats = detector.report_authentication_event(
            user_id="admin",
            ip_address="192.168.1.300",
            success=False,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        )
        if auth_threats:
            print(f"Failed login attempt {i+1}: {len(auth_threats)} threats detected")
    
    # Test behavioral analysis
    print("\n=== Testing Behavioral Analysis ===")
    
    # Normal user activity
    normal_request = {
        "ip_address": "192.168.1.50",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "url": "http://example.com/dashboard",
        "method": "GET",
        "user_id": "normal_user",
        "endpoint": "/dashboard",
        "country": "US",
        "city": "New York"
    }
    
    # Establish normal pattern
    for _ in range(5):
        detector.scan_request(normal_request)
    
    # Anomalous activity
    anomalous_request = normal_request.copy()
    anomalous_request.update({
        "ip_address": "10.0.0.1",  # Different IP
        "country": "RU",  # Different country
        "user_agent": "curl/7.68.0"  # Different user agent
    })
    
    anomaly_threats = detector.scan_request(anomalous_request)
    print(f"Anomalous behavior test: {len(anomaly_threats)} threats detected")
    
    # Display statistics
    print("\n=== Threat Detection Statistics ===")
    stats = detector.get_threat_statistics()
    for key, value in stats.items():
        print(f"{key}: {value}")
    
    # Display active threats
    print("\n=== Active Threats ===")
    active_threats = detector.get_active_threats()
    for threat in active_threats[:5]:  # Show first 5
        print(f"- {threat.event_id}: {threat.threat_type} ({threat.severity}) from {threat.source_ip}")
    
    print(f"\nTotal active threats: {len(active_threats)}")
    
    # Test threat status updates
    if active_threats:
        print("\n=== Testing Threat Status Updates ===")
        test_threat = active_threats[0]
        print(f"Updating threat {test_threat.event_id} to resolved")
        detector.update_threat_status(
            test_threat.event_id,
            ThreatStatus.RESOLVED,
            "Manually verified as resolved"
        )
        
        updated_active = detector.get_active_threats()
        print(f"Active threats after update: {len(updated_active)}")
    
    print("\n=== Threat Detection Testing Complete ===")