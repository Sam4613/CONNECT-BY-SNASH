# Connect by Snash - Security Module
# Snash.World & Snash.Guard Security Framework

from .snash_guard import SnashGuard, SecurityLevel, ThreatLevel
from .security_protocols import SecurityProtocols, ProtocolType
from .encryption_manager import EncryptionManager, EncryptionAlgorithm
from .authentication import AuthenticationManager, AuthMethod
from .authorization import AuthorizationManager, Permission, Role
from .audit_logger import AuditLogger, AuditEvent
from .threat_detection import ThreatDetector, ThreatType
from .secure_communication import SecureCommunication, CommunicationProtocol
from .data_protection import DataProtection, ClassificationLevel
from .compliance_manager import ComplianceManager, ComplianceStandard

__all__ = [
    # Core Security
    "SnashGuard",
    "SecurityLevel",
    "ThreatLevel",
    "SecurityProtocols",
    "ProtocolType",
    
    # Encryption & Cryptography
    "EncryptionManager",
    "EncryptionAlgorithm",
    
    # Authentication & Authorization
    "AuthenticationManager",
    "AuthMethod",
    "AuthorizationManager",
    "Permission",
    "Role",
    
    # Monitoring & Auditing
    "AuditLogger",
    "AuditEvent",
    "ThreatDetector",
    "ThreatType",
    
    # Communication & Data Protection
    "SecureCommunication",
    "CommunicationProtocol",
    "DataProtection",
    "ClassificationLevel",
    
    # Compliance
    "ComplianceManager",
    "ComplianceStandard"
]

# Security Framework Version
__version__ = "1.0.0"
__security_level__ = "ENTERPRISE_GRADE"
__protocols__ = ["SNASH_WORLD", "SNASH_GUARD"]

# Initialize Security Framework
def initialize_security_framework(config: dict) -> dict:
    """Initialize the complete security framework
    
    Args:
        config: Security configuration
        
    Returns:
        dict: Initialized security components
    """
    
    components = {
        "snash_guard": SnashGuard(config.get("snash_guard", {})),
        "security_protocols": SecurityProtocols(config.get("protocols", {})),
        "encryption_manager": EncryptionManager(config.get("encryption", {})),
        "auth_manager": AuthenticationManager(config.get("authentication", {})),
        "authz_manager": AuthorizationManager(config.get("authorization", {})),
        "audit_logger": AuditLogger(config.get("audit", {})),
        "threat_detector": ThreatDetector(config.get("threat_detection", {})),
        "secure_comm": SecureCommunication(config.get("communication", {})),
        "data_protection": DataProtection(config.get("data_protection", {})),
        "compliance_manager": ComplianceManager(config.get("compliance", {}))
    }
    
    return components

# Security Headers for HTTP Responses
SECURITY_HEADERS = {
    "X-Snash-Security": "ENABLED",
    "X-Snash-Guard": "ACTIVE",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()"
}

# Default Security Configuration
DEFAULT_SECURITY_CONFIG = {
    "security_level": "HIGH",
    "encryption_algorithm": "AES_256_GCM",
    "key_rotation_interval": 86400,  # 24 hours
    "session_timeout": 3600,  # 1 hour
    "max_login_attempts": 3,
    "password_policy": {
        "min_length": 12,
        "require_uppercase": True,
        "require_lowercase": True,
        "require_numbers": True,
        "require_special_chars": True,
        "max_age_days": 90
    },
    "audit_retention_days": 365,
    "threat_detection_enabled": True,
    "compliance_standards": ["SOC2", "ISO27001", "GDPR", "HIPAA"]
}