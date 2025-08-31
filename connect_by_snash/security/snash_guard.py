# Connect by Snash - SnashGuard Security Framework
# Advanced Security Protection and Threat Mitigation System

import asyncio
import hashlib
import hmac
import secrets
import time
import uuid
import json
import re
from typing import Dict, List, Optional, Any, Union, Callable, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import threading
import logging
from collections import defaultdict, deque
import ipaddress
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
import jwt
import bcrypt
from passlib.context import CryptContext
import pyotp
from functools import wraps
import weakref

class SecurityLevel(str, Enum):
    """Security level enumeration"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    MAXIMUM = "maximum"

class ThreatLevel(str, Enum):
    """Threat level enumeration"""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    SEVERE = "severe"

class AttackType(str, Enum):
    """Attack type enumeration"""
    BRUTE_FORCE = "brute_force"
    SQL_INJECTION = "sql_injection"
    XSS = "xss"
    CSRF = "csrf"
    DDoS = "ddos"
    MALWARE = "malware"
    PHISHING = "phishing"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    SUSPICIOUS_BEHAVIOR = "suspicious_behavior"
    ANOMALOUS_TRAFFIC = "anomalous_traffic"

class SecurityAction(str, Enum):
    """Security action enumeration"""
    ALLOW = "allow"
    BLOCK = "block"
    QUARANTINE = "quarantine"
    MONITOR = "monitor"
    ALERT = "alert"
    RATE_LIMIT = "rate_limit"
    CHALLENGE = "challenge"
    REDIRECT = "redirect"
    LOG_ONLY = "log_only"

@dataclass
class SecurityContext:
    """Security context for requests and operations"""
    context_id: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Request details
    request_method: Optional[str] = None
    request_path: Optional[str] = None
    request_headers: Dict[str, str] = field(default_factory=dict)
    request_body: Optional[str] = None
    
    # Authentication details
    authenticated: bool = False
    auth_method: Optional[str] = None
    permissions: Set[str] = field(default_factory=set)
    roles: Set[str] = field(default_factory=set)
    
    # Temporal context
    timestamp: datetime = field(default_factory=datetime.utcnow)
    timezone: Optional[str] = None
    
    # Risk assessment
    risk_score: float = 0.0
    threat_indicators: List[str] = field(default_factory=list)
    anomaly_score: float = 0.0
    
    # Behavioral context
    previous_requests: List[Dict[str, Any]] = field(default_factory=list)
    session_duration: Optional[timedelta] = None
    request_frequency: float = 0.0
    
    # Geolocation context
    country: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    
    # Device context
    device_fingerprint: Optional[str] = None
    device_type: Optional[str] = None
    browser_fingerprint: Optional[str] = None

@dataclass
class SecurityEvent:
    """Security event record"""
    event_id: str
    event_type: AttackType
    threat_level: ThreatLevel
    
    # Event details
    description: str
    source_ip: Optional[str] = None
    target: Optional[str] = None
    user_id: Optional[str] = None
    
    # Detection details
    detection_method: str = "unknown"
    confidence_score: float = 0.0
    false_positive_probability: float = 0.0
    
    # Temporal information
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration: Optional[timedelta] = None
    
    # Response information
    action_taken: Optional[SecurityAction] = None
    response_time: Optional[timedelta] = None
    
    # Additional context
    context: Dict[str, Any] = field(default_factory=dict)
    indicators: List[str] = field(default_factory=list)
    related_events: List[str] = field(default_factory=list)
    
    # Investigation status
    investigated: bool = False
    investigation_notes: Optional[str] = None
    resolved: bool = False
    resolution_notes: Optional[str] = None

@dataclass
class SecurityRule:
    """Security rule definition"""
    rule_id: str
    name: str
    description: str
    
    # Rule conditions
    attack_types: List[AttackType] = field(default_factory=list)
    threat_threshold: ThreatLevel = ThreatLevel.MEDIUM
    
    # Pattern matching
    ip_patterns: List[str] = field(default_factory=list)
    url_patterns: List[str] = field(default_factory=list)
    header_patterns: Dict[str, str] = field(default_factory=dict)
    body_patterns: List[str] = field(default_factory=list)
    
    # Behavioral conditions
    max_requests_per_minute: Optional[int] = None
    max_failed_attempts: Optional[int] = None
    suspicious_user_agents: List[str] = field(default_factory=list)
    
    # Actions
    action: SecurityAction = SecurityAction.BLOCK
    action_config: Dict[str, Any] = field(default_factory=dict)
    
    # Rule metadata
    enabled: bool = True
    priority: int = 0
    tags: List[str] = field(default_factory=list)
    
    # Performance tracking
    execution_count: int = 0
    match_count: int = 0
    false_positive_count: int = 0
    
    # Temporal constraints
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None

class RateLimiter:
    """Advanced rate limiting with multiple algorithms"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Rate limiting storage
        self.token_buckets: Dict[str, Dict[str, Any]] = {}
        self.sliding_windows: Dict[str, deque] = {}
        self.fixed_windows: Dict[str, Dict[str, Any]] = {}
        
        # Configuration
        self.default_rate_limit = config.get("default_rate_limit", 100)  # requests per minute
        self.burst_limit = config.get("burst_limit", 10)
        self.window_size = config.get("window_size", 60)  # seconds
        
        # Cleanup task
        self._cleanup_task = None
        self._start_cleanup_task()
    
    def _start_cleanup_task(self):
        """Start background cleanup task"""
        async def cleanup_loop():
            while True:
                await asyncio.sleep(300)  # Cleanup every 5 minutes
                self._cleanup_expired_entries()
        
        self._cleanup_task = asyncio.create_task(cleanup_loop())
    
    def check_rate_limit(
        self,
        identifier: str,
        limit: Optional[int] = None,
        window: Optional[int] = None,
        algorithm: str = "token_bucket"
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check if request is within rate limits
        
        Args:
            identifier: Unique identifier (IP, user ID, etc.)
            limit: Rate limit (requests per window)
            window: Time window in seconds
            algorithm: Rate limiting algorithm
            
        Returns:
            Tuple[bool, Dict[str, Any]]: (allowed, metadata)
        """
        
        limit = limit or self.default_rate_limit
        window = window or self.window_size
        
        if algorithm == "token_bucket":
            return self._check_token_bucket(identifier, limit, window)
        elif algorithm == "sliding_window":
            return self._check_sliding_window(identifier, limit, window)
        elif algorithm == "fixed_window":
            return self._check_fixed_window(identifier, limit, window)
        else:
            self.logger.error(f"Unknown rate limiting algorithm: {algorithm}")
            return False, {"error": "Unknown algorithm"}
    
    def _check_token_bucket(self, identifier: str, limit: int, window: int) -> Tuple[bool, Dict[str, Any]]:
        """Token bucket rate limiting"""
        
        current_time = time.time()
        
        if identifier not in self.token_buckets:
            self.token_buckets[identifier] = {
                "tokens": limit,
                "last_refill": current_time,
                "capacity": limit
            }
        
        bucket = self.token_buckets[identifier]
        
        # Refill tokens based on elapsed time
        time_elapsed = current_time - bucket["last_refill"]
        tokens_to_add = (time_elapsed / window) * limit
        bucket["tokens"] = min(bucket["capacity"], bucket["tokens"] + tokens_to_add)
        bucket["last_refill"] = current_time
        
        # Check if request can be processed
        if bucket["tokens"] >= 1:
            bucket["tokens"] -= 1
            return True, {
                "remaining_tokens": bucket["tokens"],
                "refill_time": window - (time_elapsed % window)
            }
        else:
            return False, {
                "remaining_tokens": 0,
                "retry_after": window - (time_elapsed % window)
            }
    
    def _check_sliding_window(self, identifier: str, limit: int, window: int) -> Tuple[bool, Dict[str, Any]]:
        """Sliding window rate limiting"""
        
        current_time = time.time()
        
        if identifier not in self.sliding_windows:
            self.sliding_windows[identifier] = deque()
        
        window_data = self.sliding_windows[identifier]
        
        # Remove expired entries
        while window_data and window_data[0] <= current_time - window:
            window_data.popleft()
        
        # Check if within limit
        if len(window_data) < limit:
            window_data.append(current_time)
            return True, {
                "requests_in_window": len(window_data),
                "window_reset": current_time + window
            }
        else:
            oldest_request = window_data[0]
            retry_after = oldest_request + window - current_time
            return False, {
                "requests_in_window": len(window_data),
                "retry_after": max(0, retry_after)
            }
    
    def _check_fixed_window(self, identifier: str, limit: int, window: int) -> Tuple[bool, Dict[str, Any]]:
        """Fixed window rate limiting"""
        
        current_time = time.time()
        window_start = int(current_time // window) * window
        
        if identifier not in self.fixed_windows:
            self.fixed_windows[identifier] = {}
        
        window_data = self.fixed_windows[identifier]
        
        # Clean up old windows
        expired_windows = [w for w in window_data.keys() if w < window_start - window]
        for w in expired_windows:
            del window_data[w]
        
        # Get current window count
        current_count = window_data.get(window_start, 0)
        
        if current_count < limit:
            window_data[window_start] = current_count + 1
            return True, {
                "requests_in_window": current_count + 1,
                "window_reset": window_start + window
            }
        else:
            return False, {
                "requests_in_window": current_count,
                "retry_after": window_start + window - current_time
            }
    
    def _cleanup_expired_entries(self):
        """Clean up expired rate limiting entries"""
        
        current_time = time.time()
        
        # Cleanup token buckets (remove inactive ones)
        inactive_buckets = [
            identifier for identifier, bucket in self.token_buckets.items()
            if current_time - bucket["last_refill"] > 3600  # 1 hour inactive
        ]
        for identifier in inactive_buckets:
            del self.token_buckets[identifier]
        
        # Cleanup sliding windows
        for identifier, window_data in list(self.sliding_windows.items()):
            while window_data and window_data[0] <= current_time - self.window_size:
                window_data.popleft()
            
            if not window_data:
                del self.sliding_windows[identifier]
        
        # Cleanup fixed windows
        for identifier, window_data in list(self.fixed_windows.items()):
            expired_windows = [w for w in window_data.keys() if w < current_time - self.window_size]
            for w in expired_windows:
                del window_data[w]
            
            if not window_data:
                del self.fixed_windows[identifier]

class ThreatAnalyzer:
    """Advanced threat analysis and risk assessment"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Threat patterns
        self.malicious_patterns = self._load_malicious_patterns()
        self.suspicious_user_agents = self._load_suspicious_user_agents()
        self.known_attack_signatures = self._load_attack_signatures()
        
        # Behavioral analysis
        self.user_profiles: Dict[str, Dict[str, Any]] = {}
        self.ip_reputation: Dict[str, Dict[str, Any]] = {}
        
        # Machine learning models (placeholder for future ML integration)
        self.anomaly_detector = None
        self.threat_classifier = None
        
        # Threat intelligence feeds
        self.threat_feeds: List[Dict[str, Any]] = []
        
        self.logger.info("ThreatAnalyzer initialized")
    
    def analyze_request(self, context: SecurityContext) -> Tuple[ThreatLevel, List[str], float]:
        """Analyze request for threats
        
        Args:
            context: Security context
            
        Returns:
            Tuple[ThreatLevel, List[str], float]: (threat_level, indicators, risk_score)
        """
        
        indicators = []
        risk_factors = []
        
        # Analyze IP reputation
        ip_risk = self._analyze_ip_reputation(context.ip_address)
        if ip_risk > 0.3:
            indicators.append(f"Suspicious IP reputation: {ip_risk:.2f}")
            risk_factors.append(ip_risk * 0.4)
        
        # Analyze user agent
        ua_risk = self._analyze_user_agent(context.user_agent)
        if ua_risk > 0.3:
            indicators.append(f"Suspicious user agent: {ua_risk:.2f}")
            risk_factors.append(ua_risk * 0.2)
        
        # Analyze request patterns
        pattern_risk = self._analyze_request_patterns(context)
        if pattern_risk > 0.3:
            indicators.append(f"Suspicious request patterns: {pattern_risk:.2f}")
            risk_factors.append(pattern_risk * 0.3)
        
        # Analyze behavioral anomalies
        behavior_risk = self._analyze_behavioral_anomalies(context)
        if behavior_risk > 0.3:
            indicators.append(f"Behavioral anomalies detected: {behavior_risk:.2f}")
            risk_factors.append(behavior_risk * 0.5)
        
        # Analyze payload for attacks
        payload_risk = self._analyze_payload(context)
        if payload_risk > 0.3:
            indicators.append(f"Malicious payload detected: {payload_risk:.2f}")
            risk_factors.append(payload_risk * 0.6)
        
        # Calculate overall risk score
        if risk_factors:
            risk_score = min(1.0, sum(risk_factors) / len(risk_factors))
        else:
            risk_score = 0.0
        
        # Determine threat level
        if risk_score >= 0.9:
            threat_level = ThreatLevel.SEVERE
        elif risk_score >= 0.7:
            threat_level = ThreatLevel.CRITICAL
        elif risk_score >= 0.5:
            threat_level = ThreatLevel.HIGH
        elif risk_score >= 0.3:
            threat_level = ThreatLevel.MEDIUM
        elif risk_score >= 0.1:
            threat_level = ThreatLevel.LOW
        else:
            threat_level = ThreatLevel.NONE
        
        return threat_level, indicators, risk_score
    
    def _analyze_ip_reputation(self, ip_address: Optional[str]) -> float:
        """Analyze IP reputation"""
        
        if not ip_address:
            return 0.0
        
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            
            # Check if IP is in private ranges
            if ip_obj.is_private:
                return 0.1  # Low risk for private IPs
            
            # Check cached reputation
            if ip_address in self.ip_reputation:
                rep_data = self.ip_reputation[ip_address]
                
                # Check if data is still fresh (1 hour)
                if datetime.utcnow() - rep_data["last_updated"] < timedelta(hours=1):
                    return rep_data["risk_score"]
            
            # Analyze IP characteristics
            risk_score = 0.0
            
            # Check for known malicious ranges
            if self._is_in_malicious_ranges(ip_address):
                risk_score += 0.8
            
            # Check for Tor exit nodes
            if self._is_tor_exit_node(ip_address):
                risk_score += 0.6
            
            # Check for VPN/Proxy indicators
            if self._is_vpn_or_proxy(ip_address):
                risk_score += 0.3
            
            # Cache result
            self.ip_reputation[ip_address] = {
                "risk_score": min(1.0, risk_score),
                "last_updated": datetime.utcnow()
            }
            
            return min(1.0, risk_score)
            
        except ValueError:
            # Invalid IP address
            return 0.5
    
    def _analyze_user_agent(self, user_agent: Optional[str]) -> float:
        """Analyze user agent for suspicious patterns"""
        
        if not user_agent:
            return 0.3  # Missing user agent is suspicious
        
        risk_score = 0.0
        
        # Check against known malicious user agents
        for pattern in self.suspicious_user_agents:
            if re.search(pattern, user_agent, re.IGNORECASE):
                risk_score += 0.7
                break
        
        # Check for automation indicators
        automation_patterns = [
            r'bot|crawler|spider|scraper',
            r'curl|wget|python|java',
            r'automated|script|tool'
        ]
        
        for pattern in automation_patterns:
            if re.search(pattern, user_agent, re.IGNORECASE):
                risk_score += 0.4
                break
        
        # Check for unusual characteristics
        if len(user_agent) < 10 or len(user_agent) > 500:
            risk_score += 0.3
        
        # Check for missing common browser indicators
        common_indicators = ['Mozilla', 'Chrome', 'Safari', 'Firefox', 'Edge']
        if not any(indicator in user_agent for indicator in common_indicators):
            risk_score += 0.2
        
        return min(1.0, risk_score)
    
    def _analyze_request_patterns(self, context: SecurityContext) -> float:
        """Analyze request patterns for anomalies"""
        
        risk_score = 0.0
        
        # Check request method
        if context.request_method in ['TRACE', 'CONNECT', 'OPTIONS']:
            risk_score += 0.3
        
        # Check for suspicious paths
        if context.request_path:
            suspicious_paths = [
                r'/\.\./|\.\./',  # Directory traversal
                r'/admin|/config|/backup',  # Sensitive paths
                r'/wp-admin|/phpmyadmin',  # Common CMS paths
                r'\.(php|asp|jsp|cgi)$',  # Script files
                r'/\?.*=.*script.*>',  # XSS attempts
            ]
            
            for pattern in suspicious_paths:
                if re.search(pattern, context.request_path, re.IGNORECASE):
                    risk_score += 0.5
                    break
        
        # Check headers for anomalies
        if context.request_headers:
            # Check for missing standard headers
            standard_headers = ['Host', 'Accept', 'Accept-Language']
            missing_headers = sum(1 for h in standard_headers if h not in context.request_headers)
            risk_score += missing_headers * 0.1
            
            # Check for suspicious header values
            for header, value in context.request_headers.items():
                if self._is_suspicious_header_value(header, value):
                    risk_score += 0.3
        
        # Check request frequency
        if context.request_frequency > 10:  # More than 10 requests per second
            risk_score += min(0.5, context.request_frequency / 20)
        
        return min(1.0, risk_score)
    
    def _analyze_behavioral_anomalies(self, context: SecurityContext) -> float:
        """Analyze behavioral patterns for anomalies"""
        
        if not context.user_id:
            return 0.0
        
        risk_score = 0.0
        
        # Get or create user profile
        if context.user_id not in self.user_profiles:
            self.user_profiles[context.user_id] = {
                "first_seen": datetime.utcnow(),
                "last_seen": datetime.utcnow(),
                "request_count": 0,
                "typical_hours": set(),
                "typical_ips": set(),
                "typical_user_agents": set(),
                "failed_attempts": 0
            }
        
        profile = self.user_profiles[context.user_id]
        
        # Update profile
        profile["last_seen"] = datetime.utcnow()
        profile["request_count"] += 1
        
        current_hour = datetime.utcnow().hour
        profile["typical_hours"].add(current_hour)
        
        if context.ip_address:
            profile["typical_ips"].add(context.ip_address)
        
        if context.user_agent:
            profile["typical_user_agents"].add(context.user_agent)
        
        # Analyze anomalies
        
        # Check for unusual time access
        if len(profile["typical_hours"]) > 5:  # User has established pattern
            if current_hour not in profile["typical_hours"]:
                risk_score += 0.2
        
        # Check for new IP address
        if context.ip_address and len(profile["typical_ips"]) > 2:
            if context.ip_address not in profile["typical_ips"]:
                risk_score += 0.3
        
        # Check for new user agent
        if context.user_agent and len(profile["typical_user_agents"]) > 1:
            if context.user_agent not in profile["typical_user_agents"]:
                risk_score += 0.2
        
        # Check for rapid requests
        if context.request_frequency > profile.get("avg_frequency", 1) * 5:
            risk_score += 0.4
        
        return min(1.0, risk_score)
    
    def _analyze_payload(self, context: SecurityContext) -> float:
        """Analyze request payload for malicious content"""
        
        if not context.request_body:
            return 0.0
        
        risk_score = 0.0
        payload = context.request_body.lower()
        
        # SQL Injection patterns
        sql_patterns = [
            r'union.*select',
            r'drop.*table',
            r'insert.*into',
            r'delete.*from',
            r'update.*set',
            r'exec.*xp_',
            r'sp_executesql',
            r'\bor\b.*\b1\b.*=.*\b1\b',
            r"'.*or.*'.*'.*="
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, payload, re.IGNORECASE):
                risk_score += 0.8
                break
        
        # XSS patterns
        xss_patterns = [
            r'<script.*>',
            r'javascript:',
            r'on\w+\s*=',
            r'<iframe.*>',
            r'<object.*>',
            r'<embed.*>'
        ]
        
        for pattern in xss_patterns:
            if re.search(pattern, payload, re.IGNORECASE):
                risk_score += 0.7
                break
        
        # Command injection patterns
        cmd_patterns = [
            r';\s*(rm|del|format)',
            r'\|\s*(nc|netcat)',
            r'&&\s*(wget|curl)',
            r'`.*`',
            r'\$\(.*\)'
        ]
        
        for pattern in cmd_patterns:
            if re.search(pattern, payload, re.IGNORECASE):
                risk_score += 0.8
                break
        
        # Path traversal patterns
        if re.search(r'\.\.[\/\\]', payload):
            risk_score += 0.6
        
        # Large payload (potential DoS)
        if len(context.request_body) > 1024 * 1024:  # 1MB
            risk_score += 0.3
        
        return min(1.0, risk_score)
    
    def _is_suspicious_header_value(self, header: str, value: str) -> bool:
        """Check if header value is suspicious"""
        
        # Check for injection attempts in headers
        suspicious_patterns = [
            r'<script.*>',
            r'javascript:',
            r'\.\.[\/\\]',
            r'union.*select',
            r'\bor\b.*\b1\b.*=.*\b1\b'
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                return True
        
        # Check for unusually long header values
        if len(value) > 1000:
            return True
        
        return False
    
    def _load_malicious_patterns(self) -> List[str]:
        """Load malicious patterns from configuration"""
        
        # Default patterns - in production, these would be loaded from threat intelligence feeds
        return [
            r'\b(?:union|select|insert|delete|update|drop|create|alter)\b.*\b(?:from|into|table|database)\b',
            r'<script[^>]*>.*?</script>',
            r'javascript:.*',
            r'on\w+\s*=\s*["\'].*["\']',
            r'\.\.[\/\\].*',
            r'\b(?:cmd|command|exec|system|shell)\b.*\(',
            r'\b(?:eval|setTimeout|setInterval)\b\s*\(',
        ]
    
    def _load_suspicious_user_agents(self) -> List[str]:
        """Load suspicious user agent patterns"""
        
        return [
            r'sqlmap',
            r'nikto',
            r'nessus',
            r'burp',
            r'w3af',
            r'acunetix',
            r'netsparker',
            r'masscan',
            r'nmap',
            r'zap',
            r'havij',
            r'pangolin'
        ]
    
    def _load_attack_signatures(self) -> Dict[AttackType, List[str]]:
        """Load attack signatures"""
        
        return {
            AttackType.SQL_INJECTION: [
                r'union.*select',
                r'drop.*table',
                r"'.*or.*'.*'.*=",
                r'\bor\b.*\b1\b.*=.*\b1\b'
            ],
            AttackType.XSS: [
                r'<script.*>',
                r'javascript:',
                r'on\w+\s*=',
                r'<iframe.*>'
            ],
            AttackType.CSRF: [
                r'<form.*action=.*>',
                r'<input.*type=["\']hidden["\']'
            ]
        }
    
    def _is_in_malicious_ranges(self, ip_address: str) -> bool:
        """Check if IP is in known malicious ranges"""
        # Placeholder - in production, this would check against threat intelligence feeds
        return False
    
    def _is_tor_exit_node(self, ip_address: str) -> bool:
        """Check if IP is a Tor exit node"""
        # Placeholder - in production, this would check against Tor exit node lists
        return False
    
    def _is_vpn_or_proxy(self, ip_address: str) -> bool:
        """Check if IP is from VPN or proxy service"""
        # Placeholder - in production, this would check against VPN/proxy databases
        return False

class SnashGuard:
    """SnashGuard Security Framework
    
    Advanced security protection system with threat detection,
    rate limiting, and automated response capabilities.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Security level
        self.security_level = SecurityLevel(config.get("security_level", "high"))
        
        # Core components
        self.rate_limiter = RateLimiter(config.get("rate_limiting", {}))
        self.threat_analyzer = ThreatAnalyzer(config.get("threat_analysis", {}))
        
        # Security rules
        self.security_rules: Dict[str, SecurityRule] = {}
        self.rule_groups: Dict[str, List[str]] = {}
        
        # Event tracking
        self.security_events: List[SecurityEvent] = []
        self.blocked_ips: Dict[str, datetime] = {}
        self.quarantined_users: Dict[str, datetime] = {}
        
        # Performance metrics
        self.metrics = {
            "total_requests": 0,
            "blocked_requests": 0,
            "threats_detected": 0,
            "false_positives": 0,
            "average_response_time": 0.0
        }
        
        # Synchronization
        self._lock = threading.RLock()
        
        # Initialize default rules
        self._initialize_default_rules()
        
        self.logger.info(f"SnashGuard initialized with security level: {self.security_level}")
    
    async def evaluate_request(self, context: SecurityContext) -> Tuple[SecurityAction, Dict[str, Any]]:
        """Evaluate request security and determine action
        
        Args:
            context: Security context for the request
            
        Returns:
            Tuple[SecurityAction, Dict[str, Any]]: (action, action_config)
        """
        
        start_time = datetime.utcnow()
        
        try:
            with self._lock:
                self.metrics["total_requests"] += 1
            
            # Check if IP is blocked
            if self._is_ip_blocked(context.ip_address):
                return SecurityAction.BLOCK, {
                    "reason": "IP address is blocked",
                    "block_expires": self.blocked_ips.get(context.ip_address)
                }
            
            # Check if user is quarantined
            if self._is_user_quarantined(context.user_id):
                return SecurityAction.QUARANTINE, {
                    "reason": "User is quarantined",
                    "quarantine_expires": self.quarantined_users.get(context.user_id)
                }
            
            # Check rate limits
            rate_limit_result = await self._check_rate_limits(context)
            if rate_limit_result["action"] != SecurityAction.ALLOW:
                return rate_limit_result["action"], rate_limit_result
            
            # Analyze threats
            threat_level, indicators, risk_score = self.threat_analyzer.analyze_request(context)
            
            # Update context with analysis results
            context.risk_score = risk_score
            context.threat_indicators = indicators
            
            # Evaluate security rules
            rule_results = await self._evaluate_security_rules(context, threat_level)
            
            # Determine final action
            final_action, action_config = self._determine_final_action(
                context, threat_level, rule_results
            )
            
            # Log security event if necessary
            if final_action != SecurityAction.ALLOW:
                await self._log_security_event(context, threat_level, final_action, indicators)
            
            # Update metrics
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            await self._update_metrics(final_action, execution_time)
            
            return final_action, action_config
            
        except Exception as e:
            self.logger.error(f"Security evaluation failed: {str(e)}")
            
            # Fail secure - block on error
            return SecurityAction.BLOCK, {
                "reason": "Security evaluation error",
                "error": str(e)
            }
    
    async def add_security_rule(self, rule: SecurityRule) -> bool:
        """Add a security rule
        
        Args:
            rule: Security rule to add
            
        Returns:
            bool: Success status
        """
        
        try:
            if not self._validate_security_rule(rule):
                return False
            
            with self._lock:
                self.security_rules[rule.rule_id] = rule
            
            self.logger.info(f"Added security rule: {rule.name} ({rule.rule_id})")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to add security rule {rule.rule_id}: {str(e)}")
            return False
    
    async def remove_security_rule(self, rule_id: str) -> bool:
        """Remove a security rule
        
        Args:
            rule_id: Rule ID to remove
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                if rule_id in self.security_rules:
                    del self.security_rules[rule_id]
                    
                    # Remove from rule groups
                    for group_name, rule_ids in self.rule_groups.items():
                        if rule_id in rule_ids:
                            rule_ids.remove(rule_id)
                    
                    self.logger.info(f"Removed security rule: {rule_id}")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to remove security rule {rule_id}: {str(e)}")
            return False
    
    async def block_ip(self, ip_address: str, duration: Optional[timedelta] = None) -> bool:
        """Block an IP address
        
        Args:
            ip_address: IP address to block
            duration: Block duration (None for permanent)
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                if duration:
                    self.blocked_ips[ip_address] = datetime.utcnow() + duration
                else:
                    self.blocked_ips[ip_address] = datetime.max
            
            self.logger.warning(f"Blocked IP address: {ip_address}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to block IP {ip_address}: {str(e)}")
            return False
    
    async def unblock_ip(self, ip_address: str) -> bool:
        """Unblock an IP address
        
        Args:
            ip_address: IP address to unblock
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                if ip_address in self.blocked_ips:
                    del self.blocked_ips[ip_address]
                    self.logger.info(f"Unblocked IP address: {ip_address}")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to unblock IP {ip_address}: {str(e)}")
            return False
    
    async def quarantine_user(self, user_id: str, duration: Optional[timedelta] = None) -> bool:
        """Quarantine a user
        
        Args:
            user_id: User ID to quarantine
            duration: Quarantine duration (None for permanent)
            
        Returns:
            bool: Success status
        """
        
        try:
            with self._lock:
                if duration:
                    self.quarantined_users[user_id] = datetime.utcnow() + duration
                else:
                    self.quarantined_users[user_id] = datetime.max
            
            self.logger.warning(f"Quarantined user: {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to quarantine user {user_id}: {str(e)}")
            return False
    
    def _is_ip_blocked(self, ip_address: Optional[str]) -> bool:
        """Check if IP address is blocked"""
        
        if not ip_address:
            return False
        
        with self._lock:
            if ip_address in self.blocked_ips:
                block_expires = self.blocked_ips[ip_address]
                if block_expires == datetime.max or datetime.utcnow() < block_expires:
                    return True
                else:
                    # Block expired, remove it
                    del self.blocked_ips[ip_address]
        
        return False
    
    def _is_user_quarantined(self, user_id: Optional[str]) -> bool:
        """Check if user is quarantined"""
        
        if not user_id:
            return False
        
        with self._lock:
            if user_id in self.quarantined_users:
                quarantine_expires = self.quarantined_users[user_id]
                if quarantine_expires == datetime.max or datetime.utcnow() < quarantine_expires:
                    return True
                else:
                    # Quarantine expired, remove it
                    del self.quarantined_users[user_id]
        
        return False
    
    async def _check_rate_limits(self, context: SecurityContext) -> Dict[str, Any]:
        """Check rate limits for the request"""
        
        # Check IP-based rate limiting
        if context.ip_address:
            ip_allowed, ip_metadata = self.rate_limiter.check_rate_limit(
                f"ip:{context.ip_address}",
                limit=self.config.get("ip_rate_limit", 100),
                window=60
            )
            
            if not ip_allowed:
                return {
                    "action": SecurityAction.RATE_LIMIT,
                    "reason": "IP rate limit exceeded",
                    "retry_after": ip_metadata.get("retry_after", 60)
                }
        
        # Check user-based rate limiting
        if context.user_id:
            user_allowed, user_metadata = self.rate_limiter.check_rate_limit(
                f"user:{context.user_id}",
                limit=self.config.get("user_rate_limit", 1000),
                window=60
            )
            
            if not user_allowed:
                return {
                    "action": SecurityAction.RATE_LIMIT,
                    "reason": "User rate limit exceeded",
                    "retry_after": user_metadata.get("retry_after", 60)
                }
        
        return {"action": SecurityAction.ALLOW}
    
    async def _evaluate_security_rules(self, context: SecurityContext, threat_level: ThreatLevel) -> List[Dict[str, Any]]:
        """Evaluate security rules against the context"""
        
        results = []
        
        with self._lock:
            rules = list(self.security_rules.values())
        
        for rule in rules:
            if not rule.enabled:
                continue
            
            # Check temporal constraints
            current_time = datetime.utcnow()
            if rule.valid_from and current_time < rule.valid_from:
                continue
            if rule.valid_until and current_time > rule.valid_until:
                continue
            
            # Check threat level threshold
            if threat_level.value < rule.threat_threshold.value:
                continue
            
            # Evaluate rule conditions
            rule_match = await self._evaluate_rule_conditions(rule, context)
            
            if rule_match:
                results.append({
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "action": rule.action,
                    "action_config": rule.action_config,
                    "priority": rule.priority
                })
                
                # Update rule statistics
                rule.execution_count += 1
                rule.match_count += 1
        
        # Sort by priority (higher first)
        results.sort(key=lambda x: x["priority"], reverse=True)
        
        return results
    
    async def _evaluate_rule_conditions(self, rule: SecurityRule, context: SecurityContext) -> bool:
        """Evaluate individual rule conditions"""
        
        # Check attack types
        if rule.attack_types:
            # This would be enhanced with actual attack detection logic
            pass
        
        # Check IP patterns
        if rule.ip_patterns and context.ip_address:
            for pattern in rule.ip_patterns:
                if re.search(pattern, context.ip_address):
                    return True
        
        # Check URL patterns
        if rule.url_patterns and context.request_path:
            for pattern in rule.url_patterns:
                if re.search(pattern, context.request_path, re.IGNORECASE):
                    return True
        
        # Check header patterns
        if rule.header_patterns and context.request_headers:
            for header, pattern in rule.header_patterns.items():
                header_value = context.request_headers.get(header, "")
                if re.search(pattern, header_value, re.IGNORECASE):
                    return True
        
        # Check body patterns
        if rule.body_patterns and context.request_body:
            for pattern in rule.body_patterns:
                if re.search(pattern, context.request_body, re.IGNORECASE):
                    return True
        
        # Check behavioral conditions
        if rule.max_requests_per_minute and context.request_frequency > rule.max_requests_per_minute:
            return True
        
        # Check suspicious user agents
        if rule.suspicious_user_agents and context.user_agent:
            for pattern in rule.suspicious_user_agents:
                if re.search(pattern, context.user_agent, re.IGNORECASE):
                    return True
        
        return False
    
    def _determine_final_action(
        self,
        context: SecurityContext,
        threat_level: ThreatLevel,
        rule_results: List[Dict[str, Any]]
    ) -> Tuple[SecurityAction, Dict[str, Any]]:
        """Determine final security action based on analysis results"""
        
        # If any rule matched, use the highest priority action
        if rule_results:
            highest_priority_rule = rule_results[0]
            return highest_priority_rule["action"], {
                "reason": f"Matched security rule: {highest_priority_rule['rule_name']}",
                "rule_id": highest_priority_rule["rule_id"],
                "threat_level": threat_level,
                "risk_score": context.risk_score,
                **highest_priority_rule["action_config"]
            }
        
        # No rules matched, decide based on threat level and security level
        if threat_level == ThreatLevel.SEVERE:
            return SecurityAction.BLOCK, {
                "reason": "Severe threat detected",
                "threat_level": threat_level,
                "risk_score": context.risk_score
            }
        elif threat_level == ThreatLevel.CRITICAL:
            if self.security_level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL, SecurityLevel.MAXIMUM]:
                return SecurityAction.BLOCK, {
                    "reason": "Critical threat detected",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
            else:
                return SecurityAction.CHALLENGE, {
                    "reason": "Critical threat detected - challenge required",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
        elif threat_level == ThreatLevel.HIGH:
            if self.security_level == SecurityLevel.MAXIMUM:
                return SecurityAction.BLOCK, {
                    "reason": "High threat detected in maximum security mode",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
            elif self.security_level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]:
                return SecurityAction.CHALLENGE, {
                    "reason": "High threat detected - challenge required",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
            else:
                return SecurityAction.MONITOR, {
                    "reason": "High threat detected - monitoring",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
        elif threat_level == ThreatLevel.MEDIUM:
            if self.security_level == SecurityLevel.MAXIMUM:
                return SecurityAction.CHALLENGE, {
                    "reason": "Medium threat detected in maximum security mode",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
            else:
                return SecurityAction.MONITOR, {
                    "reason": "Medium threat detected - monitoring",
                    "threat_level": threat_level,
                    "risk_score": context.risk_score
                }
        
        # Low or no threat - allow
        return SecurityAction.ALLOW, {
            "threat_level": threat_level,
            "risk_score": context.risk_score
        }
    
    async def _log_security_event(
        self,
        context: SecurityContext,
        threat_level: ThreatLevel,
        action: SecurityAction,
        indicators: List[str]
    ):
        """Log security event"""
        
        event = SecurityEvent(
            event_id=str(uuid.uuid4()),
            event_type=AttackType.SUSPICIOUS_BEHAVIOR,  # Default type
            threat_level=threat_level,
            description=f"Security action taken: {action}",
            source_ip=context.ip_address,
            target=context.request_path,
            user_id=context.user_id,
            detection_method="snash_guard",
            confidence_score=context.risk_score,
            action_taken=action,
            indicators=indicators,
            context={
                "user_agent": context.user_agent,
                "request_method": context.request_method,
                "session_id": context.session_id
            }
        )
        
        with self._lock:
            self.security_events.append(event)
            
            # Limit event history
            max_events = self.config.get("max_security_events", 10000)
            if len(self.security_events) > max_events:
                self.security_events = self.security_events[-max_events:]
        
        self.logger.warning(
            f"Security event: {action} for {context.ip_address} - "
            f"Threat: {threat_level}, Risk: {context.risk_score:.2f}"
        )
    
    async def _update_metrics(self, action: SecurityAction, execution_time: float):
        """Update security metrics"""
        
        with self._lock:
            if action != SecurityAction.ALLOW:
                self.metrics["blocked_requests"] += 1
            
            if action in [SecurityAction.BLOCK, SecurityAction.QUARANTINE]:
                self.metrics["threats_detected"] += 1
            
            # Update average response time
            current_avg = self.metrics["average_response_time"]
            total_requests = self.metrics["total_requests"]
            
            self.metrics["average_response_time"] = (
                (current_avg * (total_requests - 1)) + execution_time
            ) / total_requests
    
    def _validate_security_rule(self, rule: SecurityRule) -> bool:
        """Validate security rule configuration"""
        
        if not rule.rule_id or not rule.name:
            self.logger.error("Security rule must have ID and name")
            return False
        
        if rule.rule_id in self.security_rules:
            self.logger.error(f"Security rule with ID {rule.rule_id} already exists")
            return False
        
        # Validate temporal constraints
        if rule.valid_from and rule.valid_until:
            if rule.valid_from >= rule.valid_until:
                self.logger.error("Rule valid_from must be before valid_until")
                return False
        
        return True
    
    def _initialize_default_rules(self):
        """Initialize default security rules"""
        
        # SQL Injection protection
        sql_injection_rule = SecurityRule(
            rule_id="sql_injection_protection",
            name="SQL Injection Protection",
            description="Detect and block SQL injection attempts",
            attack_types=[AttackType.SQL_INJECTION],
            body_patterns=[
                r'union.*select',
                r'drop.*table',
                r"'.*or.*'.*'.*=",
                r'\bor\b.*\b1\b.*=.*\b1\b'
            ],
            action=SecurityAction.BLOCK,
            priority=100
        )
        
        # XSS protection
        xss_rule = SecurityRule(
            rule_id="xss_protection",
            name="XSS Protection",
            description="Detect and block XSS attempts",
            attack_types=[AttackType.XSS],
            body_patterns=[
                r'<script.*>',
                r'javascript:',
                r'on\w+\s*=',
                r'<iframe.*>'
            ],
            url_patterns=[
                r'<script.*>',
                r'javascript:'
            ],
            action=SecurityAction.BLOCK,
            priority=90
        )
        
        # Brute force protection
        brute_force_rule = SecurityRule(
            rule_id="brute_force_protection",
            name="Brute Force Protection",
            description="Detect and block brute force attacks",
            attack_types=[AttackType.BRUTE_FORCE],
            max_failed_attempts=5,
            action=SecurityAction.RATE_LIMIT,
            priority=80
        )
        
        # Add default rules
        asyncio.create_task(self.add_security_rule(sql_injection_rule))
        asyncio.create_task(self.add_security_rule(xss_rule))
        asyncio.create_task(self.add_security_rule(brute_force_rule))
    
    def get_security_events(
        self,
        limit: Optional[int] = None,
        threat_level: Optional[ThreatLevel] = None,
        event_type: Optional[AttackType] = None
    ) -> List[SecurityEvent]:
        """Get security events
        
        Args:
            limit: Maximum number of events
            threat_level: Filter by threat level
            event_type: Filter by event type
            
        Returns:
            List[SecurityEvent]: Filtered security events
        """
        
        with self._lock:
            events = self.security_events.copy()
        
        # Apply filters
        if threat_level:
            events = [e for e in events if e.threat_level == threat_level]
        
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        
        # Apply limit
        if limit:
            events = events[-limit:]
        
        return events
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get security metrics
        
        Returns:
            Dict[str, Any]: Security metrics
        """
        
        with self._lock:
            return {
                **self.metrics,
                "active_rules": len(self.security_rules),
                "blocked_ips": len(self.blocked_ips),
                "quarantined_users": len(self.quarantined_users),
                "security_events": len(self.security_events),
                "security_level": self.security_level
            }
    
    def get_blocked_ips(self) -> Dict[str, datetime]:
        """Get currently blocked IP addresses
        
        Returns:
            Dict[str, datetime]: Blocked IPs and their expiration times
        """
        
        with self._lock:
            return self.blocked_ips.copy()
    
    def get_quarantined_users(self) -> Dict[str, datetime]:
        """Get currently quarantined users
        
        Returns:
            Dict[str, datetime]: Quarantined users and their expiration times
        """
        
        with self._lock:
            return self.quarantined_users.copy()