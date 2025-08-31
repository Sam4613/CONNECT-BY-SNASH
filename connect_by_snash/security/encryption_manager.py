# Connect by Snash - Encryption Manager
# Advanced Encryption and Key Management System

import asyncio
import hashlib
import hmac
import secrets
import time
import uuid
import json
import base64
import struct
import os
import threading
from typing import Dict, List, Optional, Any, Union, Callable, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import logging
from collections import defaultdict
from pathlib import Path

# Cryptographic imports
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization, padding as crypto_padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.asymmetric import rsa, padding, ec, dh
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305, AESOCB3
from cryptography.hazmat.backends import default_backend
from cryptography.x509 import load_pem_x509_certificate, CertificateBuilder, Name, NameAttribute
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography import x509
import jwt
from functools import wraps
import weakref

class KeyType(str, Enum):
    """Cryptographic key types"""
    SYMMETRIC = "symmetric"
    ASYMMETRIC_PRIVATE = "asymmetric_private"
    ASYMMETRIC_PUBLIC = "asymmetric_public"
    MASTER = "master"
    DERIVED = "derived"
    EPHEMERAL = "ephemeral"
    SIGNING = "signing"
    ENCRYPTION = "encryption"
    KEK = "key_encryption_key"  # Key Encryption Key
    DEK = "data_encryption_key"  # Data Encryption Key

class KeyUsage(str, Enum):
    """Key usage types"""
    ENCRYPT = "encrypt"
    DECRYPT = "decrypt"
    SIGN = "sign"
    VERIFY = "verify"
    KEY_WRAP = "key_wrap"
    KEY_UNWRAP = "key_unwrap"
    DERIVE = "derive"
    AGREE = "agree"
    MAC = "mac"
    VERIFY_MAC = "verify_mac"

class KeyStatus(str, Enum):
    """Key lifecycle status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    EXPIRED = "expired"
    REVOKED = "revoked"
    COMPROMISED = "compromised"
    PENDING_ACTIVATION = "pending_activation"
    PENDING_DELETION = "pending_deletion"

class EncryptionMode(str, Enum):
    """Encryption modes"""
    AES_GCM = "aes_gcm"
    AES_CBC = "aes_cbc"
    AES_CTR = "aes_ctr"
    AES_OCB = "aes_ocb"
    CHACHA20_POLY1305 = "chacha20_poly1305"
    RSA_OAEP = "rsa_oaep"
    RSA_PSS = "rsa_pss"
    ECDH = "ecdh"
    ECDSA = "ecdsa"

@dataclass
class KeyMetadata:
    """Comprehensive key metadata"""
    key_id: str
    key_type: KeyType
    key_usage: Set[KeyUsage]
    algorithm: str
    key_size: int
    
    # Lifecycle
    status: KeyStatus = KeyStatus.ACTIVE
    created_at: datetime = field(default_factory=datetime.utcnow)
    activated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    
    # Usage tracking
    usage_count: int = 0
    max_usage: Optional[int] = None
    last_used: Optional[datetime] = None
    
    # Security attributes
    security_level: str = "high"
    classification: str = "confidential"
    access_policy: Dict[str, Any] = field(default_factory=dict)
    
    # Key derivation
    parent_key_id: Optional[str] = None
    derivation_method: Optional[str] = None
    derivation_params: Dict[str, Any] = field(default_factory=dict)
    
    # Hardware security
    hsm_backed: bool = False
    hsm_key_id: Optional[str] = None
    
    # Compliance
    fips_140_2_level: Optional[int] = None
    common_criteria_level: Optional[str] = None
    
    def is_valid(self) -> bool:
        """Check if key is valid for use"""
        if self.status not in [KeyStatus.ACTIVE]:
            return False
        
        if self.expires_at and datetime.utcnow() > self.expires_at:
            return False
        
        if self.max_usage and self.usage_count >= self.max_usage:
            return False
        
        return True
    
    def can_perform_operation(self, operation: KeyUsage) -> bool:
        """Check if key can perform specific operation"""
        return self.is_valid() and operation in self.key_usage
    
    def increment_usage(self):
        """Increment usage counter"""
        self.usage_count += 1
        self.last_used = datetime.utcnow()

@dataclass
class EncryptedData:
    """Encrypted data container with metadata"""
    ciphertext: bytes
    algorithm: str
    key_id: str
    
    # Encryption parameters
    iv: Optional[bytes] = None
    nonce: Optional[bytes] = None
    tag: Optional[bytes] = None
    salt: Optional[bytes] = None
    
    # Additional authenticated data
    aad: Optional[bytes] = None
    
    # Metadata
    timestamp: datetime = field(default_factory=datetime.utcnow)
    version: str = "1.0"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "ciphertext": base64.b64encode(self.ciphertext).decode('utf-8'),
            "algorithm": self.algorithm,
            "key_id": self.key_id,
            "iv": base64.b64encode(self.iv).decode('utf-8') if self.iv else None,
            "nonce": base64.b64encode(self.nonce).decode('utf-8') if self.nonce else None,
            "tag": base64.b64encode(self.tag).decode('utf-8') if self.tag else None,
            "salt": base64.b64encode(self.salt).decode('utf-8') if self.salt else None,
            "aad": base64.b64encode(self.aad).decode('utf-8') if self.aad else None,
            "timestamp": self.timestamp.isoformat(),
            "version": self.version
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EncryptedData':
        """Create from dictionary"""
        return cls(
            ciphertext=base64.b64decode(data["ciphertext"]),
            algorithm=data["algorithm"],
            key_id=data["key_id"],
            iv=base64.b64decode(data["iv"]) if data.get("iv") else None,
            nonce=base64.b64decode(data["nonce"]) if data.get("nonce") else None,
            tag=base64.b64decode(data["tag"]) if data.get("tag") else None,
            salt=base64.b64decode(data["salt"]) if data.get("salt") else None,
            aad=base64.b64decode(data["aad"]) if data.get("aad") else None,
            timestamp=datetime.fromisoformat(data["timestamp"]),
            version=data.get("version", "1.0")
        )

class KeyStore:
    """Secure key storage with encryption at rest"""
    
    def __init__(self, storage_path: str, master_key: bytes):
        self.storage_path = Path(storage_path)
        self.master_key = master_key
        self.logger = logging.getLogger(__name__)
        
        # Create storage directory
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # In-memory cache
        self._key_cache: Dict[str, bytes] = {}
        self._metadata_cache: Dict[str, KeyMetadata] = {}
        
        # Synchronization
        self._lock = threading.RLock()
        
        # Load existing keys
        self._load_keys()
        
        self.logger.info(f"KeyStore initialized at {self.storage_path}")
    
    def store_key(self, key_id: str, key_data: bytes, metadata: KeyMetadata) -> bool:
        """Store key with metadata
        
        Args:
            key_id: Unique key identifier
            key_data: Raw key data
            metadata: Key metadata
            
        Returns:
            bool: Storage success
        """
        
        try:
            with self._lock:
                # Encrypt key data with master key
                encrypted_key = self._encrypt_key_data(key_data)
                
                # Store encrypted key
                key_file = self.storage_path / f"{key_id}.key"
                with open(key_file, "wb") as f:
                    f.write(encrypted_key)
                
                # Store metadata
                metadata_file = self.storage_path / f"{key_id}.meta"
                with open(metadata_file, "w") as f:
                    json.dump(self._serialize_metadata(metadata), f, indent=2)
                
                # Update cache
                self._key_cache[key_id] = key_data
                self._metadata_cache[key_id] = metadata
                
                # Set secure file permissions
                os.chmod(key_file, 0o600)
                os.chmod(metadata_file, 0o600)
                
                self.logger.info(f"Stored key: {key_id}")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to store key {key_id}: {str(e)}")
            return False
    
    def retrieve_key(self, key_id: str) -> Optional[Tuple[bytes, KeyMetadata]]:
        """Retrieve key and metadata
        
        Args:
            key_id: Key identifier
            
        Returns:
            Optional[Tuple[bytes, KeyMetadata]]: Key data and metadata
        """
        
        try:
            with self._lock:
                # Check cache first
                if key_id in self._key_cache and key_id in self._metadata_cache:
                    return self._key_cache[key_id], self._metadata_cache[key_id]
                
                # Load from disk
                key_file = self.storage_path / f"{key_id}.key"
                metadata_file = self.storage_path / f"{key_id}.meta"
                
                if not key_file.exists() or not metadata_file.exists():
                    return None
                
                # Load and decrypt key
                with open(key_file, "rb") as f:
                    encrypted_key = f.read()
                
                key_data = self._decrypt_key_data(encrypted_key)
                
                # Load metadata
                with open(metadata_file, "r") as f:
                    metadata_dict = json.load(f)
                
                metadata = self._deserialize_metadata(metadata_dict)
                
                # Update cache
                self._key_cache[key_id] = key_data
                self._metadata_cache[key_id] = metadata
                
                return key_data, metadata
                
        except Exception as e:
            self.logger.error(f"Failed to retrieve key {key_id}: {str(e)}")
            return None
    
    def delete_key(self, key_id: str) -> bool:
        """Delete key and metadata
        
        Args:
            key_id: Key identifier
            
        Returns:
            bool: Deletion success
        """
        
        try:
            with self._lock:
                # Remove from cache
                self._key_cache.pop(key_id, None)
                self._metadata_cache.pop(key_id, None)
                
                # Remove files
                key_file = self.storage_path / f"{key_id}.key"
                metadata_file = self.storage_path / f"{key_id}.meta"
                
                if key_file.exists():
                    key_file.unlink()
                
                if metadata_file.exists():
                    metadata_file.unlink()
                
                self.logger.info(f"Deleted key: {key_id}")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to delete key {key_id}: {str(e)}")
            return False
    
    def list_keys(self) -> List[str]:
        """List all stored key IDs
        
        Returns:
            List[str]: Key identifiers
        """
        
        with self._lock:
            key_files = list(self.storage_path.glob("*.key"))
            return [f.stem for f in key_files]
    
    def get_metadata(self, key_id: str) -> Optional[KeyMetadata]:
        """Get key metadata
        
        Args:
            key_id: Key identifier
            
        Returns:
            Optional[KeyMetadata]: Key metadata
        """
        
        with self._lock:
            if key_id in self._metadata_cache:
                return self._metadata_cache[key_id]
            
            result = self.retrieve_key(key_id)
            if result:
                return result[1]
            
            return None
    
    def update_metadata(self, key_id: str, metadata: KeyMetadata) -> bool:
        """Update key metadata
        
        Args:
            key_id: Key identifier
            metadata: Updated metadata
            
        Returns:
            bool: Update success
        """
        
        try:
            with self._lock:
                # Check if key exists
                if key_id not in self._metadata_cache:
                    result = self.retrieve_key(key_id)
                    if not result:
                        return False
                
                # Update metadata file
                metadata_file = self.storage_path / f"{key_id}.meta"
                with open(metadata_file, "w") as f:
                    json.dump(self._serialize_metadata(metadata), f, indent=2)
                
                # Update cache
                self._metadata_cache[key_id] = metadata
                
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to update metadata for key {key_id}: {str(e)}")
            return False
    
    def _encrypt_key_data(self, key_data: bytes) -> bytes:
        """Encrypt key data with master key"""
        
        # Use AES-GCM for key encryption
        aesgcm = AESGCM(self.master_key)
        nonce = secrets.token_bytes(12)
        
        ciphertext = aesgcm.encrypt(nonce, key_data, None)
        
        # Prepend nonce to ciphertext
        return nonce + ciphertext
    
    def _decrypt_key_data(self, encrypted_data: bytes) -> bytes:
        """Decrypt key data with master key"""
        
        # Extract nonce and ciphertext
        nonce = encrypted_data[:12]
        ciphertext = encrypted_data[12:]
        
        # Decrypt with AES-GCM
        aesgcm = AESGCM(self.master_key)
        return aesgcm.decrypt(nonce, ciphertext, None)
    
    def _serialize_metadata(self, metadata: KeyMetadata) -> Dict[str, Any]:
        """Serialize metadata to dictionary"""
        
        return {
            "key_id": metadata.key_id,
            "key_type": metadata.key_type,
            "key_usage": list(metadata.key_usage),
            "algorithm": metadata.algorithm,
            "key_size": metadata.key_size,
            "status": metadata.status,
            "created_at": metadata.created_at.isoformat(),
            "activated_at": metadata.activated_at.isoformat() if metadata.activated_at else None,
            "expires_at": metadata.expires_at.isoformat() if metadata.expires_at else None,
            "revoked_at": metadata.revoked_at.isoformat() if metadata.revoked_at else None,
            "usage_count": metadata.usage_count,
            "max_usage": metadata.max_usage,
            "last_used": metadata.last_used.isoformat() if metadata.last_used else None,
            "security_level": metadata.security_level,
            "classification": metadata.classification,
            "access_policy": metadata.access_policy,
            "parent_key_id": metadata.parent_key_id,
            "derivation_method": metadata.derivation_method,
            "derivation_params": metadata.derivation_params,
            "hsm_backed": metadata.hsm_backed,
            "hsm_key_id": metadata.hsm_key_id,
            "fips_140_2_level": metadata.fips_140_2_level,
            "common_criteria_level": metadata.common_criteria_level
        }
    
    def _deserialize_metadata(self, data: Dict[str, Any]) -> KeyMetadata:
        """Deserialize metadata from dictionary"""
        
        return KeyMetadata(
            key_id=data["key_id"],
            key_type=KeyType(data["key_type"]),
            key_usage=set(KeyUsage(u) for u in data["key_usage"]),
            algorithm=data["algorithm"],
            key_size=data["key_size"],
            status=KeyStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            activated_at=datetime.fromisoformat(data["activated_at"]) if data.get("activated_at") else None,
            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
            revoked_at=datetime.fromisoformat(data["revoked_at"]) if data.get("revoked_at") else None,
            usage_count=data.get("usage_count", 0),
            max_usage=data.get("max_usage"),
            last_used=datetime.fromisoformat(data["last_used"]) if data.get("last_used") else None,
            security_level=data.get("security_level", "high"),
            classification=data.get("classification", "confidential"),
            access_policy=data.get("access_policy", {}),
            parent_key_id=data.get("parent_key_id"),
            derivation_method=data.get("derivation_method"),
            derivation_params=data.get("derivation_params", {}),
            hsm_backed=data.get("hsm_backed", False),
            hsm_key_id=data.get("hsm_key_id"),
            fips_140_2_level=data.get("fips_140_2_level"),
            common_criteria_level=data.get("common_criteria_level")
        )
    
    def _load_keys(self):
        """Load existing keys into cache"""
        
        try:
            key_files = list(self.storage_path.glob("*.key"))
            
            for key_file in key_files:
                key_id = key_file.stem
                
                try:
                    result = self.retrieve_key(key_id)
                    if result:
                        self.logger.debug(f"Loaded key: {key_id}")
                except Exception as e:
                    self.logger.error(f"Failed to load key {key_id}: {str(e)}")
            
            self.logger.info(f"Loaded {len(self._key_cache)} keys from storage")
            
        except Exception as e:
            self.logger.error(f"Failed to load keys: {str(e)}")

class EncryptionManager:
    """Advanced Encryption Manager for Snash.World Security Framework
    
    Provides comprehensive encryption, decryption, key management,
    and cryptographic operations with enterprise-grade security.
    """
    
    def __init__(self, storage_path: str = "./keys", master_key: Optional[bytes] = None):
        self.logger = logging.getLogger(__name__)
        
        # Initialize master key
        if master_key is None:
            master_key = self._initialize_master_key(storage_path)
        
        self.master_key = master_key
        
        # Initialize key store
        self.key_store = KeyStore(storage_path, master_key)
        
        # Encryption engines
        self._aes_gcm = AESGCM
        self._chacha20_poly1305 = ChaCha20Poly1305
        self._aes_ocb = AESOCB3
        
        # Key rotation settings
        self.key_rotation_interval = timedelta(days=90)
        self.auto_rotate_keys = True
        
        # Performance metrics
        self.encryption_count = 0
        self.decryption_count = 0
        self.key_generation_count = 0
        
        # Start background tasks
        self._start_background_tasks()
        
        self.logger.info("EncryptionManager initialized")
    
    def _initialize_master_key(self, storage_path: str) -> bytes:
        """Initialize or load master key"""
        
        master_key_file = Path(storage_path) / "master.key"
        
        if master_key_file.exists():
            # Load existing master key
            try:
                with open(master_key_file, "rb") as f:
                    encrypted_master_key = f.read()
                
                # For simplicity, we'll use a derived key from environment
                # In production, this should use HSM or secure key derivation
                kdf_key = os.environ.get("SNASH_KDF_KEY", "default_kdf_key").encode()
                
                kdf = HKDF(
                    algorithm=hashes.SHA384(),
                    length=32,
                    salt=b"snash_master_key_salt",
                    info=b"snash_master_key_info",
                    backend=default_backend()
                )
                
                derived_key = kdf.derive(kdf_key)
                
                # Decrypt master key
                aesgcm = AESGCM(derived_key)
                nonce = encrypted_master_key[:12]
                ciphertext = encrypted_master_key[12:]
                
                master_key = aesgcm.decrypt(nonce, ciphertext, None)
                
                self.logger.info("Master key loaded from file")
                return master_key
                
            except Exception as e:
                self.logger.error(f"Failed to load master key: {str(e)}")
                # Generate new master key if loading fails
        
        # Generate new master key
        master_key = secrets.token_bytes(32)
        
        try:
            # Create storage directory
            Path(storage_path).mkdir(parents=True, exist_ok=True)
            
            # Derive encryption key
            kdf_key = os.environ.get("SNASH_KDF_KEY", "default_kdf_key").encode()
            
            kdf = HKDF(
                algorithm=hashes.SHA384(),
                length=32,
                salt=b"snash_master_key_salt",
                info=b"snash_master_key_info",
                backend=default_backend()
            )
            
            derived_key = kdf.derive(kdf_key)
            
            # Encrypt and save master key
            aesgcm = AESGCM(derived_key)
            nonce = secrets.token_bytes(12)
            ciphertext = aesgcm.encrypt(nonce, master_key, None)
            
            with open(master_key_file, "wb") as f:
                f.write(nonce + ciphertext)
            
            # Set secure permissions
            os.chmod(master_key_file, 0o600)
            
            self.logger.info("Master key generated and saved")
            
        except Exception as e:
            self.logger.error(f"Failed to save master key: {str(e)}")
        
        return master_key
    
    def generate_key(
        self,
        key_type: KeyType,
        algorithm: str,
        key_size: int = 256,
        usage: Optional[Set[KeyUsage]] = None,
        expires_in: Optional[timedelta] = None,
        classification: str = "confidential"
    ) -> str:
        """Generate a new cryptographic key
        
        Args:
            key_type: Type of key to generate
            algorithm: Cryptographic algorithm
            key_size: Key size in bits
            usage: Allowed key usage
            expires_in: Key expiration duration
            classification: Security classification
            
        Returns:
            str: Generated key ID
        """
        
        try:
            key_id = f"snash_{uuid.uuid4().hex}"
            
            # Generate key material based on type and algorithm
            if key_type == KeyType.SYMMETRIC:
                if algorithm in ["aes", "aes-gcm", "aes-cbc", "aes-ctr"]:
                    key_data = secrets.token_bytes(key_size // 8)
                elif algorithm == "chacha20":
                    key_data = secrets.token_bytes(32)  # ChaCha20 uses 256-bit keys
                else:
                    raise ValueError(f"Unsupported symmetric algorithm: {algorithm}")
            
            elif key_type in [KeyType.ASYMMETRIC_PRIVATE, KeyType.SIGNING, KeyType.ENCRYPTION]:
                if algorithm == "rsa":
                    private_key = rsa.generate_private_key(
                        public_exponent=65537,
                        key_size=key_size,
                        backend=default_backend()
                    )
                    key_data = private_key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.PKCS8,
                        encryption_algorithm=serialization.NoEncryption()
                    )
                elif algorithm in ["ecdsa", "ecdh"]:
                    if key_size == 256:
                        curve = ec.SECP256R1()
                    elif key_size == 384:
                        curve = ec.SECP384R1()
                    elif key_size == 521:
                        curve = ec.SECP521R1()
                    else:
                        raise ValueError(f"Unsupported ECC key size: {key_size}")
                    
                    private_key = ec.generate_private_key(curve, default_backend())
                    key_data = private_key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.PKCS8,
                        encryption_algorithm=serialization.NoEncryption()
                    )
                else:
                    raise ValueError(f"Unsupported asymmetric algorithm: {algorithm}")
            
            elif key_type == KeyType.DERIVED:
                # Generate base key material for derivation
                key_data = secrets.token_bytes(32)
            
            else:
                raise ValueError(f"Unsupported key type: {key_type}")
            
            # Create metadata
            metadata = KeyMetadata(
                key_id=key_id,
                key_type=key_type,
                key_usage=usage or {KeyUsage.ENCRYPT, KeyUsage.DECRYPT},
                algorithm=algorithm,
                key_size=key_size,
                classification=classification,
                expires_at=datetime.utcnow() + expires_in if expires_in else None
            )
            
            # Store key
            if self.key_store.store_key(key_id, key_data, metadata):
                self.key_generation_count += 1
                self.logger.info(f"Generated {key_type} key: {key_id}")
                return key_id
            else:
                raise Exception("Failed to store key")
                
        except Exception as e:
            self.logger.error(f"Key generation failed: {str(e)}")
            raise
    
    def encrypt(
        self,
        data: Union[str, bytes],
        key_id: Optional[str] = None,
        mode: EncryptionMode = EncryptionMode.AES_GCM,
        associated_data: Optional[bytes] = None
    ) -> EncryptedData:
        """Encrypt data using specified key and mode
        
        Args:
            data: Data to encrypt
            key_id: Key ID (None for master key)
            mode: Encryption mode
            associated_data: Additional authenticated data
            
        Returns:
            EncryptedData: Encrypted data container
        """
        
        try:
            if isinstance(data, str):
                data = data.encode('utf-8')
            
            # Get key
            if key_id:
                result = self.key_store.retrieve_key(key_id)
                if not result:
                    raise ValueError(f"Key not found: {key_id}")
                
                key_data, metadata = result
                
                if not metadata.can_perform_operation(KeyUsage.ENCRYPT):
                    raise ValueError(f"Key cannot perform encryption: {key_id}")
                
                metadata.increment_usage()
                self.key_store.update_metadata(key_id, metadata)
            else:
                key_data = self.master_key
                key_id = "master"
            
            # Perform encryption based on mode
            if mode == EncryptionMode.AES_GCM:
                return self._encrypt_aes_gcm(data, key_data, key_id, associated_data)
            elif mode == EncryptionMode.AES_CBC:
                return self._encrypt_aes_cbc(data, key_data, key_id)
            elif mode == EncryptionMode.AES_CTR:
                return self._encrypt_aes_ctr(data, key_data, key_id)
            elif mode == EncryptionMode.CHACHA20_POLY1305:
                return self._encrypt_chacha20_poly1305(data, key_data, key_id, associated_data)
            else:
                raise ValueError(f"Unsupported encryption mode: {mode}")
                
        except Exception as e:
            self.logger.error(f"Encryption failed: {str(e)}")
            raise
        finally:
            self.encryption_count += 1
    
    def decrypt(self, encrypted_data: EncryptedData) -> bytes:
        """Decrypt data using encrypted data container
        
        Args:
            encrypted_data: Encrypted data container
            
        Returns:
            bytes: Decrypted data
        """
        
        try:
            # Get key
            if encrypted_data.key_id == "master":
                key_data = self.master_key
            else:
                result = self.key_store.retrieve_key(encrypted_data.key_id)
                if not result:
                    raise ValueError(f"Key not found: {encrypted_data.key_id}")
                
                key_data, metadata = result
                
                if not metadata.can_perform_operation(KeyUsage.DECRYPT):
                    raise ValueError(f"Key cannot perform decryption: {encrypted_data.key_id}")
                
                metadata.increment_usage()
                self.key_store.update_metadata(encrypted_data.key_id, metadata)
            
            # Perform decryption based on algorithm
            if encrypted_data.algorithm == EncryptionMode.AES_GCM:
                return self._decrypt_aes_gcm(encrypted_data, key_data)
            elif encrypted_data.algorithm == EncryptionMode.AES_CBC:
                return self._decrypt_aes_cbc(encrypted_data, key_data)
            elif encrypted_data.algorithm == EncryptionMode.AES_CTR:
                return self._decrypt_aes_ctr(encrypted_data, key_data)
            elif encrypted_data.algorithm == EncryptionMode.CHACHA20_POLY1305:
                return self._decrypt_chacha20_poly1305(encrypted_data, key_data)
            else:
                raise ValueError(f"Unsupported decryption algorithm: {encrypted_data.algorithm}")
                
        except Exception as e:
            self.logger.error(f"Decryption failed: {str(e)}")
            raise
        finally:
            self.decryption_count += 1
    
    def _encrypt_aes_gcm(
        self,
        data: bytes,
        key: bytes,
        key_id: str,
        associated_data: Optional[bytes] = None
    ) -> EncryptedData:
        """Encrypt using AES-GCM"""
        
        aesgcm = self._aes_gcm(key)
        nonce = secrets.token_bytes(12)
        
        ciphertext = aesgcm.encrypt(nonce, data, associated_data)
        
        return EncryptedData(
            ciphertext=ciphertext,
            algorithm=EncryptionMode.AES_GCM,
            key_id=key_id,
            nonce=nonce,
            aad=associated_data
        )
    
    def _decrypt_aes_gcm(self, encrypted_data: EncryptedData, key: bytes) -> bytes:
        """Decrypt using AES-GCM"""
        
        aesgcm = self._aes_gcm(key)
        return aesgcm.decrypt(encrypted_data.nonce, encrypted_data.ciphertext, encrypted_data.aad)
    
    def _encrypt_aes_cbc(self, data: bytes, key: bytes, key_id: str) -> EncryptedData:
        """Encrypt using AES-CBC"""
        
        iv = secrets.token_bytes(16)
        
        # Add PKCS7 padding
        padder = crypto_padding.PKCS7(128).padder()
        padded_data = padder.update(data) + padder.finalize()
        
        cipher = Cipher(
            algorithms.AES(key),
            modes.CBC(iv),
            backend=default_backend()
        )
        
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(padded_data) + encryptor.finalize()
        
        return EncryptedData(
            ciphertext=ciphertext,
            algorithm=EncryptionMode.AES_CBC,
            key_id=key_id,
            iv=iv
        )
    
    def _decrypt_aes_cbc(self, encrypted_data: EncryptedData, key: bytes) -> bytes:
        """Decrypt using AES-CBC"""
        
        cipher = Cipher(
            algorithms.AES(key),
            modes.CBC(encrypted_data.iv),
            backend=default_backend()
        )
        
        decryptor = cipher.decryptor()
        padded_data = decryptor.update(encrypted_data.ciphertext) + decryptor.finalize()
        
        # Remove PKCS7 padding
        unpadder = crypto_padding.PKCS7(128).unpadder()
        return unpadder.update(padded_data) + unpadder.finalize()
    
    def _encrypt_aes_ctr(self, data: bytes, key: bytes, key_id: str) -> EncryptedData:
        """Encrypt using AES-CTR"""
        
        nonce = secrets.token_bytes(16)
        
        cipher = Cipher(
            algorithms.AES(key),
            modes.CTR(nonce),
            backend=default_backend()
        )
        
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(data) + encryptor.finalize()
        
        return EncryptedData(
            ciphertext=ciphertext,
            algorithm=EncryptionMode.AES_CTR,
            key_id=key_id,
            nonce=nonce
        )
    
    def _decrypt_aes_ctr(self, encrypted_data: EncryptedData, key: bytes) -> bytes:
        """Decrypt using AES-CTR"""
        
        cipher = Cipher(
            algorithms.AES(key),
            modes.CTR(encrypted_data.nonce),
            backend=default_backend()
        )
        
        decryptor = cipher.decryptor()
        return decryptor.update(encrypted_data.ciphertext) + decryptor.finalize()
    
    def _encrypt_chacha20_poly1305(
        self,
        data: bytes,
        key: bytes,
        key_id: str,
        associated_data: Optional[bytes] = None
    ) -> EncryptedData:
        """Encrypt using ChaCha20-Poly1305"""
        
        chacha = self._chacha20_poly1305(key)
        nonce = secrets.token_bytes(12)
        
        ciphertext = chacha.encrypt(nonce, data, associated_data)
        
        return EncryptedData(
            ciphertext=ciphertext,
            algorithm=EncryptionMode.CHACHA20_POLY1305,
            key_id=key_id,
            nonce=nonce,
            aad=associated_data
        )
    
    def _decrypt_chacha20_poly1305(self, encrypted_data: EncryptedData, key: bytes) -> bytes:
        """Decrypt using ChaCha20-Poly1305"""
        
        chacha = self._chacha20_poly1305(key)
        return chacha.decrypt(encrypted_data.nonce, encrypted_data.ciphertext, encrypted_data.aad)
    
    def derive_key(
        self,
        parent_key_id: str,
        derivation_info: bytes,
        key_length: int = 32,
        algorithm: str = "hkdf"
    ) -> str:
        """Derive new key from parent key
        
        Args:
            parent_key_id: Parent key identifier
            derivation_info: Key derivation information
            key_length: Derived key length
            algorithm: Key derivation algorithm
            
        Returns:
            str: Derived key ID
        """
        
        try:
            # Get parent key
            result = self.key_store.retrieve_key(parent_key_id)
            if not result:
                raise ValueError(f"Parent key not found: {parent_key_id}")
            
            parent_key_data, parent_metadata = result
            
            if not parent_metadata.can_perform_operation(KeyUsage.DERIVE):
                raise ValueError(f"Parent key cannot derive keys: {parent_key_id}")
            
            # Derive key
            if algorithm == "hkdf":
                hkdf = HKDF(
                    algorithm=hashes.SHA384(),
                    length=key_length,
                    salt=None,
                    info=derivation_info,
                    backend=default_backend()
                )
                derived_key_data = hkdf.derive(parent_key_data)
            else:
                raise ValueError(f"Unsupported key derivation algorithm: {algorithm}")
            
            # Create derived key
            derived_key_id = f"snash_derived_{uuid.uuid4().hex}"
            
            metadata = KeyMetadata(
                key_id=derived_key_id,
                key_type=KeyType.DERIVED,
                key_usage={KeyUsage.ENCRYPT, KeyUsage.DECRYPT},
                algorithm="aes",
                key_size=key_length * 8,
                parent_key_id=parent_key_id,
                derivation_method=algorithm,
                derivation_params={"info": base64.b64encode(derivation_info).decode('utf-8')}
            )
            
            # Store derived key
            if self.key_store.store_key(derived_key_id, derived_key_data, metadata):
                # Update parent key usage
                parent_metadata.increment_usage()
                self.key_store.update_metadata(parent_key_id, parent_metadata)
                
                self.logger.info(f"Derived key from {parent_key_id}: {derived_key_id}")
                return derived_key_id
            else:
                raise Exception("Failed to store derived key")
                
        except Exception as e:
            self.logger.error(f"Key derivation failed: {str(e)}")
            raise
    
    def rotate_key(self, key_id: str) -> str:
        """Rotate existing key
        
        Args:
            key_id: Key to rotate
            
        Returns:
            str: New key ID
        """
        
        try:
            # Get existing key metadata
            metadata = self.key_store.get_metadata(key_id)
            if not metadata:
                raise ValueError(f"Key not found: {key_id}")
            
            # Generate new key with same parameters
            new_key_id = self.generate_key(
                key_type=metadata.key_type,
                algorithm=metadata.algorithm,
                key_size=metadata.key_size,
                usage=metadata.key_usage,
                classification=metadata.classification
            )
            
            # Mark old key as inactive
            metadata.status = KeyStatus.INACTIVE
            self.key_store.update_metadata(key_id, metadata)
            
            self.logger.info(f"Rotated key {key_id} -> {new_key_id}")
            return new_key_id
            
        except Exception as e:
            self.logger.error(f"Key rotation failed: {str(e)}")
            raise
    
    def revoke_key(self, key_id: str, reason: str = "manual_revocation") -> bool:
        """Revoke key
        
        Args:
            key_id: Key to revoke
            reason: Revocation reason
            
        Returns:
            bool: Revocation success
        """
        
        try:
            metadata = self.key_store.get_metadata(key_id)
            if not metadata:
                return False
            
            metadata.status = KeyStatus.REVOKED
            metadata.revoked_at = datetime.utcnow()
            metadata.access_policy["revocation_reason"] = reason
            
            success = self.key_store.update_metadata(key_id, metadata)
            
            if success:
                self.logger.info(f"Revoked key {key_id}: {reason}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Key revocation failed: {str(e)}")
            return False
    
    def get_key_info(self, key_id: str) -> Optional[Dict[str, Any]]:
        """Get key information
        
        Args:
            key_id: Key identifier
            
        Returns:
            Optional[Dict[str, Any]]: Key information
        """
        
        metadata = self.key_store.get_metadata(key_id)
        if not metadata:
            return None
        
        return {
            "key_id": metadata.key_id,
            "key_type": metadata.key_type,
            "algorithm": metadata.algorithm,
            "key_size": metadata.key_size,
            "status": metadata.status,
            "created_at": metadata.created_at.isoformat(),
            "expires_at": metadata.expires_at.isoformat() if metadata.expires_at else None,
            "usage_count": metadata.usage_count,
            "last_used": metadata.last_used.isoformat() if metadata.last_used else None,
            "classification": metadata.classification,
            "is_valid": metadata.is_valid()
        }
    
    def list_keys(self, status: Optional[KeyStatus] = None) -> List[Dict[str, Any]]:
        """List keys with optional status filter
        
        Args:
            status: Filter by key status
            
        Returns:
            List[Dict[str, Any]]: Key information list
        """
        
        key_ids = self.key_store.list_keys()
        keys_info = []
        
        for key_id in key_ids:
            info = self.get_key_info(key_id)
            if info and (status is None or info["status"] == status):
                keys_info.append(info)
        
        return keys_info
    
    def cleanup_expired_keys(self) -> int:
        """Clean up expired and revoked keys
        
        Returns:
            int: Number of keys cleaned up
        """
        
        cleaned_count = 0
        key_ids = self.key_store.list_keys()
        
        for key_id in key_ids:
            metadata = self.key_store.get_metadata(key_id)
            if metadata and (metadata.status in [KeyStatus.EXPIRED, KeyStatus.REVOKED]):
                # Check if key has been revoked/expired for sufficient time
                cutoff_time = datetime.utcnow() - timedelta(days=30)
                
                should_delete = False
                if metadata.status == KeyStatus.EXPIRED and metadata.expires_at and metadata.expires_at < cutoff_time:
                    should_delete = True
                elif metadata.status == KeyStatus.REVOKED and metadata.revoked_at and metadata.revoked_at < cutoff_time:
                    should_delete = True
                
                if should_delete:
                    if self.key_store.delete_key(key_id):
                        cleaned_count += 1
                        self.logger.info(f"Cleaned up key: {key_id}")
        
        return cleaned_count
    
    def _start_background_tasks(self):
        """Start background maintenance tasks"""
        
        async def maintenance_loop():
            while True:
                try:
                    # Clean up expired keys
                    cleaned = self.cleanup_expired_keys()
                    if cleaned > 0:
                        self.logger.info(f"Cleaned up {cleaned} expired keys")
                    
                    # Auto-rotate keys if enabled
                    if self.auto_rotate_keys:
                        await self._auto_rotate_keys()
                    
                except Exception as e:
                    self.logger.error(f"Maintenance task failed: {str(e)}")
                
                # Run maintenance every hour
                await asyncio.sleep(3600)
        
        asyncio.create_task(maintenance_loop())
    
    async def _auto_rotate_keys(self):
        """Automatically rotate keys approaching expiration"""
        
        try:
            key_ids = self.key_store.list_keys()
            rotation_threshold = datetime.utcnow() + timedelta(days=7)  # Rotate 7 days before expiry
            
            for key_id in key_ids:
                metadata = self.key_store.get_metadata(key_id)
                if metadata and metadata.expires_at and metadata.expires_at < rotation_threshold:
                    if metadata.status == KeyStatus.ACTIVE:
                        try:
                            new_key_id = self.rotate_key(key_id)
                            self.logger.info(f"Auto-rotated key {key_id} -> {new_key_id}")
                        except Exception as e:
                            self.logger.error(f"Auto-rotation failed for key {key_id}: {str(e)}")
                            
        except Exception as e:
            self.logger.error(f"Auto-rotation process failed: {str(e)}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get encryption manager statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        key_ids = self.key_store.list_keys()
        status_counts = defaultdict(int)
        
        for key_id in key_ids:
            metadata = self.key_store.get_metadata(key_id)
            if metadata:
                status_counts[metadata.status] += 1
        
        return {
            "total_keys": len(key_ids),
            "key_status_counts": dict(status_counts),
            "encryption_count": self.encryption_count,
            "decryption_count": self.decryption_count,
            "key_generation_count": self.key_generation_count,
            "supported_algorithms": [
                EncryptionMode.AES_GCM,
                EncryptionMode.AES_CBC,
                EncryptionMode.AES_CTR,
                EncryptionMode.CHACHA20_POLY1305
            ]
        }