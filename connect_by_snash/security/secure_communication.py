# Connect by Snash - Secure Communication
# Advanced Secure Communication and Network Security System

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
import socket
import ssl
import struct
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable, AsyncGenerator
from urllib.parse import urlparse

# Cryptographic imports
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa, padding, ec
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.backends import default_backend
    from cryptography.x509 import load_pem_x509_certificate
except ImportError:
    print("Warning: cryptography library not found. Install with: pip install cryptography")
    # Fallback implementations would go here

# Import security components
from .encryption_manager import EncryptionManager, KeyType
from .audit_logger import AuditLogger, EventType, EventCategory, EventSeverity

class ProtocolType(str, Enum):
    """Communication protocol types"""
    SNASH_SECURE = "snash_secure"  # Proprietary Snash.World protocol
    TLS_1_3 = "tls_1_3"
    DTLS_1_3 = "dtls_1_3"
    WEBSOCKET_SECURE = "websocket_secure"
    HTTP_SECURE = "https"
    MQTT_SECURE = "mqtts"
    CUSTOM_ENCRYPTED = "custom_encrypted"

class MessageType(str, Enum):
    """Message types for secure communication"""
    HANDSHAKE = "handshake"
    KEY_EXCHANGE = "key_exchange"
    DATA = "data"
    CONTROL = "control"
    HEARTBEAT = "heartbeat"
    ERROR = "error"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    SESSION_MANAGEMENT = "session_management"
    FILE_TRANSFER = "file_transfer"
    STREAMING = "streaming"

class SecurityLevel(str, Enum):
    """Security levels for communication"""
    MINIMAL = "minimal"      # Basic encryption
    STANDARD = "standard"    # Standard security
    HIGH = "high"           # High security with additional protections
    MAXIMUM = "maximum"     # Maximum security with all protections
    QUANTUM_SAFE = "quantum_safe"  # Quantum-resistant algorithms

class ConnectionState(str, Enum):
    """Connection states"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    HANDSHAKING = "handshaking"
    AUTHENTICATING = "authenticating"
    CONNECTED = "connected"
    SECURED = "secured"
    ERROR = "error"
    CLOSING = "closing"
    CLOSED = "closed"

@dataclass
class SecureMessage:
    """Secure message structure"""
    message_id: str
    timestamp: datetime
    message_type: MessageType
    
    # Sender/receiver information
    sender_id: Optional[str] = None
    receiver_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # Message content
    payload: bytes = b""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Security information
    encryption_algorithm: Optional[str] = None
    signature: Optional[bytes] = None
    mac: Optional[bytes] = None
    
    # Protocol information
    protocol_version: str = "1.0"
    compression: Optional[str] = None
    
    def to_bytes(self) -> bytes:
        """Serialize message to bytes"""
        
        message_data = {
            "message_id": self.message_id,
            "timestamp": self.timestamp.isoformat(),
            "message_type": self.message_type,
            "sender_id": self.sender_id,
            "receiver_id": self.receiver_id,
            "session_id": self.session_id,
            "payload": base64.b64encode(self.payload).decode('utf-8'),
            "metadata": self.metadata,
            "encryption_algorithm": self.encryption_algorithm,
            "signature": base64.b64encode(self.signature).decode('utf-8') if self.signature else None,
            "mac": base64.b64encode(self.mac).decode('utf-8') if self.mac else None,
            "protocol_version": self.protocol_version,
            "compression": self.compression
        }
        
        return json.dumps(message_data).encode('utf-8')
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'SecureMessage':
        """Deserialize message from bytes"""
        
        try:
            message_data = json.loads(data.decode('utf-8'))
            
            return cls(
                message_id=message_data["message_id"],
                timestamp=datetime.fromisoformat(message_data["timestamp"]),
                message_type=MessageType(message_data["message_type"]),
                sender_id=message_data.get("sender_id"),
                receiver_id=message_data.get("receiver_id"),
                session_id=message_data.get("session_id"),
                payload=base64.b64decode(message_data["payload"]),
                metadata=message_data.get("metadata", {}),
                encryption_algorithm=message_data.get("encryption_algorithm"),
                signature=base64.b64decode(message_data["signature"]) if message_data.get("signature") else None,
                mac=base64.b64decode(message_data["mac"]) if message_data.get("mac") else None,
                protocol_version=message_data.get("protocol_version", "1.0"),
                compression=message_data.get("compression")
            )
        except Exception as e:
            raise ValueError(f"Failed to deserialize message: {str(e)}")

@dataclass
class SecureConnection:
    """Secure connection information"""
    connection_id: str
    created_at: datetime
    last_activity: datetime
    
    # Connection details
    local_address: Tuple[str, int]
    remote_address: Tuple[str, int]
    protocol: ProtocolType
    security_level: SecurityLevel
    
    # State information
    state: ConnectionState = ConnectionState.DISCONNECTED
    session_id: Optional[str] = None
    
    # Security information
    encryption_key: Optional[bytes] = None
    mac_key: Optional[bytes] = None
    cipher_suite: Optional[str] = None
    
    # Authentication
    authenticated: bool = False
    user_id: Optional[str] = None
    
    # Statistics
    bytes_sent: int = 0
    bytes_received: int = 0
    messages_sent: int = 0
    messages_received: int = 0
    
    # Error tracking
    error_count: int = 0
    last_error: Optional[str] = None
    
    def update_activity(self):
        """Update last activity timestamp"""
        self.last_activity = datetime.utcnow()
    
    def is_expired(self, timeout_seconds: int = 3600) -> bool:
        """Check if connection has expired"""
        return (datetime.utcnow() - self.last_activity).total_seconds() > timeout_seconds

class SnashSecureProtocol:
    """Snash.World proprietary secure communication protocol"""
    
    PROTOCOL_VERSION = "1.0"
    MAGIC_BYTES = b"SNSH"
    
    def __init__(self, encryption_manager: EncryptionManager):
        self.logger = logging.getLogger(__name__)
        self.encryption_manager = encryption_manager
        
        # Protocol configuration
        self.max_message_size = 1024 * 1024  # 1MB
        self.heartbeat_interval = 30  # seconds
        self.handshake_timeout = 10  # seconds
    
    def create_handshake_message(self, connection_id: str, public_key: bytes) -> SecureMessage:
        """Create handshake message"""
        
        handshake_data = {
            "protocol_version": self.PROTOCOL_VERSION,
            "connection_id": connection_id,
            "public_key": base64.b64encode(public_key).decode('utf-8'),
            "supported_ciphers": ["AES-256-GCM", "ChaCha20-Poly1305"],
            "supported_hashes": ["SHA-256", "SHA-384", "SHA-512"],
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return SecureMessage(
            message_id=f"handshake_{uuid.uuid4().hex}",
            timestamp=datetime.utcnow(),
            message_type=MessageType.HANDSHAKE,
            payload=json.dumps(handshake_data).encode('utf-8'),
            protocol_version=self.PROTOCOL_VERSION
        )
    
    def create_key_exchange_message(
        self,
        connection_id: str,
        encrypted_session_key: bytes,
        key_derivation_params: Dict[str, Any]
    ) -> SecureMessage:
        """Create key exchange message"""
        
        key_exchange_data = {
            "connection_id": connection_id,
            "encrypted_session_key": base64.b64encode(encrypted_session_key).decode('utf-8'),
            "key_derivation_params": key_derivation_params,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return SecureMessage(
            message_id=f"keyexchange_{uuid.uuid4().hex}",
            timestamp=datetime.utcnow(),
            message_type=MessageType.KEY_EXCHANGE,
            payload=json.dumps(key_exchange_data).encode('utf-8'),
            protocol_version=self.PROTOCOL_VERSION
        )
    
    def encrypt_message(
        self,
        message: SecureMessage,
        encryption_key: bytes,
        mac_key: bytes
    ) -> SecureMessage:
        """Encrypt message payload and add MAC"""
        
        try:
            # Encrypt payload
            encrypted_payload = self.encryption_manager.encrypt(
                message.payload,
                encryption_key,
                algorithm="AES-256-GCM"
            )
            
            # Create new message with encrypted payload
            encrypted_message = SecureMessage(
                message_id=message.message_id,
                timestamp=message.timestamp,
                message_type=message.message_type,
                sender_id=message.sender_id,
                receiver_id=message.receiver_id,
                session_id=message.session_id,
                payload=encrypted_payload.data,
                metadata=message.metadata,
                encryption_algorithm="AES-256-GCM",
                protocol_version=message.protocol_version,
                compression=message.compression
            )
            
            # Calculate MAC over the entire message
            message_bytes = encrypted_message.to_bytes()
            mac = hmac.new(mac_key, message_bytes, hashlib.sha256).digest()
            encrypted_message.mac = mac
            
            return encrypted_message
            
        except Exception as e:
            self.logger.error(f"Failed to encrypt message: {str(e)}")
            raise
    
    def decrypt_message(
        self,
        encrypted_message: SecureMessage,
        encryption_key: bytes,
        mac_key: bytes
    ) -> SecureMessage:
        """Decrypt message payload and verify MAC"""
        
        try:
            # Verify MAC
            received_mac = encrypted_message.mac
            encrypted_message.mac = None  # Remove MAC for verification
            
            message_bytes = encrypted_message.to_bytes()
            expected_mac = hmac.new(mac_key, message_bytes, hashlib.sha256).digest()
            
            if not hmac.compare_digest(received_mac, expected_mac):
                raise ValueError("MAC verification failed")
            
            # Decrypt payload
            encrypted_data = type('EncryptedData', (), {
                'data': encrypted_message.payload,
                'nonce': b'',  # Would be extracted from encrypted data in real implementation
                'tag': b''     # Would be extracted from encrypted data in real implementation
            })()
            
            decrypted_payload = self.encryption_manager.decrypt(
                encrypted_data,
                encryption_key,
                algorithm="AES-256-GCM"
            )
            
            # Create decrypted message
            decrypted_message = SecureMessage(
                message_id=encrypted_message.message_id,
                timestamp=encrypted_message.timestamp,
                message_type=encrypted_message.message_type,
                sender_id=encrypted_message.sender_id,
                receiver_id=encrypted_message.receiver_id,
                session_id=encrypted_message.session_id,
                payload=decrypted_payload,
                metadata=encrypted_message.metadata,
                protocol_version=encrypted_message.protocol_version,
                compression=encrypted_message.compression
            )
            
            return decrypted_message
            
        except Exception as e:
            self.logger.error(f"Failed to decrypt message: {str(e)}")
            raise
    
    def create_heartbeat_message(self, connection_id: str) -> SecureMessage:
        """Create heartbeat message"""
        
        heartbeat_data = {
            "connection_id": connection_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "alive"
        }
        
        return SecureMessage(
            message_id=f"heartbeat_{uuid.uuid4().hex}",
            timestamp=datetime.utcnow(),
            message_type=MessageType.HEARTBEAT,
            payload=json.dumps(heartbeat_data).encode('utf-8'),
            protocol_version=self.PROTOCOL_VERSION
        )
    
    def validate_message(self, message: SecureMessage) -> bool:
        """Validate message format and constraints"""
        
        try:
            # Check message size
            if len(message.payload) > self.max_message_size:
                self.logger.warning(f"Message too large: {len(message.payload)} bytes")
                return False
            
            # Check protocol version
            if message.protocol_version != self.PROTOCOL_VERSION:
                self.logger.warning(f"Unsupported protocol version: {message.protocol_version}")
                return False
            
            # Check timestamp (not too old or in future)
            now = datetime.utcnow()
            time_diff = abs((now - message.timestamp).total_seconds())
            if time_diff > 300:  # 5 minutes tolerance
                self.logger.warning(f"Message timestamp out of range: {time_diff} seconds")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Message validation error: {str(e)}")
            return False

class SecureChannel:
    """Secure communication channel"""
    
    def __init__(
        self,
        connection: SecureConnection,
        protocol: SnashSecureProtocol,
        encryption_manager: EncryptionManager
    ):
        self.logger = logging.getLogger(__name__)
        self.connection = connection
        self.protocol = protocol
        self.encryption_manager = encryption_manager
        
        # Message queues
        self.outbound_queue: asyncio.Queue = asyncio.Queue()
        self.inbound_queue: asyncio.Queue = asyncio.Queue()
        
        # Event handlers
        self.message_handlers: Dict[MessageType, List[Callable]] = defaultdict(list)
        self.error_handlers: List[Callable] = []
        
        # Background tasks
        self.tasks: List[asyncio.Task] = []
        
        # Statistics
        self.stats = {
            "messages_sent": 0,
            "messages_received": 0,
            "bytes_sent": 0,
            "bytes_received": 0,
            "errors": 0,
            "last_heartbeat": None
        }
    
    async def start(self):
        """Start secure channel"""
        
        try:
            self.logger.info(f"Starting secure channel {self.connection.connection_id}")
            
            # Start background tasks
            self.tasks.append(asyncio.create_task(self._message_sender()))
            self.tasks.append(asyncio.create_task(self._message_receiver()))
            self.tasks.append(asyncio.create_task(self._heartbeat_sender()))
            
            self.connection.state = ConnectionState.CONNECTED
            
        except Exception as e:
            self.logger.error(f"Failed to start secure channel: {str(e)}")
            self.connection.state = ConnectionState.ERROR
            raise
    
    async def stop(self):
        """Stop secure channel"""
        
        try:
            self.logger.info(f"Stopping secure channel {self.connection.connection_id}")
            
            self.connection.state = ConnectionState.CLOSING
            
            # Cancel background tasks
            for task in self.tasks:
                task.cancel()
            
            # Wait for tasks to complete
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
            self.connection.state = ConnectionState.CLOSED
            
        except Exception as e:
            self.logger.error(f"Error stopping secure channel: {str(e)}")
    
    async def send_message(self, message: SecureMessage):
        """Send message through secure channel"""
        
        try:
            # Validate message
            if not self.protocol.validate_message(message):
                raise ValueError("Message validation failed")
            
            # Add to outbound queue
            await self.outbound_queue.put(message)
            
        except Exception as e:
            self.logger.error(f"Failed to send message: {str(e)}")
            await self._handle_error(e)
    
    async def receive_message(self, timeout: Optional[float] = None) -> Optional[SecureMessage]:
        """Receive message from secure channel"""
        
        try:
            if timeout:
                return await asyncio.wait_for(self.inbound_queue.get(), timeout=timeout)
            else:
                return await self.inbound_queue.get()
                
        except asyncio.TimeoutError:
            return None
        except Exception as e:
            self.logger.error(f"Failed to receive message: {str(e)}")
            await self._handle_error(e)
            return None
    
    def add_message_handler(self, message_type: MessageType, handler: Callable):
        """Add message handler"""
        
        self.message_handlers[message_type].append(handler)
        self.logger.debug(f"Added handler for {message_type}: {handler.__name__}")
    
    def remove_message_handler(self, message_type: MessageType, handler: Callable):
        """Remove message handler"""
        
        if handler in self.message_handlers[message_type]:
            self.message_handlers[message_type].remove(handler)
            self.logger.debug(f"Removed handler for {message_type}: {handler.__name__}")
    
    def add_error_handler(self, handler: Callable):
        """Add error handler"""
        
        self.error_handlers.append(handler)
        self.logger.debug(f"Added error handler: {handler.__name__}")
    
    async def _message_sender(self):
        """Background task for sending messages"""
        
        while self.connection.state in [ConnectionState.CONNECTED, ConnectionState.SECURED]:
            try:
                # Get message from queue
                message = await self.outbound_queue.get()
                
                # Encrypt message if connection is secured
                if (self.connection.state == ConnectionState.SECURED and 
                    self.connection.encryption_key and 
                    self.connection.mac_key):
                    
                    encrypted_message = self.protocol.encrypt_message(
                        message,
                        self.connection.encryption_key,
                        self.connection.mac_key
                    )
                    message_to_send = encrypted_message
                else:
                    message_to_send = message
                
                # Serialize and send
                message_bytes = message_to_send.to_bytes()
                
                # In a real implementation, this would send over the network
                # For now, we'll simulate by logging
                self.logger.debug(f"Sending message: {message.message_type} ({len(message_bytes)} bytes)")
                
                # Update statistics
                self.stats["messages_sent"] += 1
                self.stats["bytes_sent"] += len(message_bytes)
                self.connection.messages_sent += 1
                self.connection.bytes_sent += len(message_bytes)
                self.connection.update_activity()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in message sender: {str(e)}")
                await self._handle_error(e)
    
    async def _message_receiver(self):
        """Background task for receiving messages"""
        
        while self.connection.state in [ConnectionState.CONNECTED, ConnectionState.SECURED]:
            try:
                # In a real implementation, this would receive from the network
                # For now, we'll simulate by waiting
                await asyncio.sleep(1)
                
                # Simulate receiving a heartbeat response
                if self.stats["last_heartbeat"]:
                    heartbeat_response = self.protocol.create_heartbeat_message(
                        self.connection.connection_id
                    )
                    heartbeat_response.message_type = MessageType.HEARTBEAT
                    heartbeat_response.sender_id = "remote"
                    
                    await self._process_received_message(heartbeat_response)
                    self.stats["last_heartbeat"] = None
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in message receiver: {str(e)}")
                await self._handle_error(e)
    
    async def _heartbeat_sender(self):
        """Background task for sending heartbeats"""
        
        while self.connection.state in [ConnectionState.CONNECTED, ConnectionState.SECURED]:
            try:
                # Send heartbeat
                heartbeat = self.protocol.create_heartbeat_message(self.connection.connection_id)
                await self.send_message(heartbeat)
                
                self.stats["last_heartbeat"] = datetime.utcnow()
                
                # Wait for next heartbeat
                await asyncio.sleep(self.protocol.heartbeat_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in heartbeat sender: {str(e)}")
                await self._handle_error(e)
    
    async def _process_received_message(self, message: SecureMessage):
        """Process received message"""
        
        try:
            # Decrypt message if connection is secured
            if (self.connection.state == ConnectionState.SECURED and 
                message.encryption_algorithm and
                self.connection.encryption_key and 
                self.connection.mac_key):
                
                decrypted_message = self.protocol.decrypt_message(
                    message,
                    self.connection.encryption_key,
                    self.connection.mac_key
                )
                processed_message = decrypted_message
            else:
                processed_message = message
            
            # Validate message
            if not self.protocol.validate_message(processed_message):
                self.logger.warning(f"Received invalid message: {message.message_id}")
                return
            
            # Update statistics
            message_bytes = message.to_bytes()
            self.stats["messages_received"] += 1
            self.stats["bytes_received"] += len(message_bytes)
            self.connection.messages_received += 1
            self.connection.bytes_received += len(message_bytes)
            self.connection.update_activity()
            
            # Call message handlers
            handlers = self.message_handlers.get(processed_message.message_type, [])
            for handler in handlers:
                try:
                    await handler(processed_message)
                except Exception as e:
                    self.logger.error(f"Message handler {handler.__name__} failed: {str(e)}")
            
            # Add to inbound queue
            await self.inbound_queue.put(processed_message)
            
        except Exception as e:
            self.logger.error(f"Error processing received message: {str(e)}")
            await self._handle_error(e)
    
    async def _handle_error(self, error: Exception):
        """Handle channel error"""
        
        self.stats["errors"] += 1
        self.connection.error_count += 1
        self.connection.last_error = str(error)
        
        # Call error handlers
        for handler in self.error_handlers:
            try:
                await handler(error)
            except Exception as e:
                self.logger.error(f"Error handler {handler.__name__} failed: {str(e)}")

class SecureCommunication:
    """Advanced Secure Communication System for Snash.World Security Framework
    
    Provides comprehensive secure communication capabilities:
    - Multiple protocol support (Snash.World proprietary, TLS, DTLS, WebSocket)
    - End-to-end encryption with multiple algorithms
    - Secure key exchange and management
    - Message authentication and integrity
    - Connection management and monitoring
    - Real-time secure messaging
    """
    
    def __init__(
        self,
        encryption_manager: EncryptionManager,
        audit_logger: Optional[AuditLogger] = None
    ):
        self.logger = logging.getLogger(__name__)
        self.encryption_manager = encryption_manager
        self.audit_logger = audit_logger
        
        # Protocol handlers
        self.snash_protocol = SnashSecureProtocol(encryption_manager)
        
        # Connection management
        self.connections: Dict[str, SecureConnection] = {}
        self.channels: Dict[str, SecureChannel] = {}
        self.connection_lock = threading.Lock()
        
        # Configuration
        self.default_security_level = SecurityLevel.HIGH
        self.connection_timeout = 3600  # 1 hour
        self.max_connections = 1000
        
        # Statistics
        self.stats = {
            "total_connections": 0,
            "active_connections": 0,
            "messages_sent": 0,
            "messages_received": 0,
            "bytes_transferred": 0,
            "security_violations": 0
        }
        
        # Background tasks
        self.cleanup_task: Optional[asyncio.Task] = None
        
        self.logger.info("SecureCommunication initialized")
    
    async def start(self):
        """Start secure communication system"""
        
        try:
            self.logger.info("Starting secure communication system")
            
            # Start background tasks
            self.cleanup_task = asyncio.create_task(self._cleanup_expired_connections())
            
            self.logger.info("Secure communication system started")
            
        except Exception as e:
            self.logger.error(f"Failed to start secure communication system: {str(e)}")
            raise
    
    async def stop(self):
        """Stop secure communication system"""
        
        try:
            self.logger.info("Stopping secure communication system")
            
            # Stop all channels
            for channel in list(self.channels.values()):
                await channel.stop()
            
            # Cancel cleanup task
            if self.cleanup_task:
                self.cleanup_task.cancel()
                try:
                    await self.cleanup_task
                except asyncio.CancelledError:
                    pass
            
            # Clear connections
            with self.connection_lock:
                self.connections.clear()
                self.channels.clear()
            
            self.logger.info("Secure communication system stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping secure communication system: {str(e)}")
    
    async def create_connection(
        self,
        remote_address: Tuple[str, int],
        protocol: ProtocolType = ProtocolType.SNASH_SECURE,
        security_level: SecurityLevel = None,
        local_address: Optional[Tuple[str, int]] = None
    ) -> str:
        """Create secure connection
        
        Args:
            remote_address: Remote endpoint address
            protocol: Communication protocol
            security_level: Security level
            local_address: Local address (optional)
            
        Returns:
            str: Connection ID
        """
        
        try:
            # Check connection limits
            with self.connection_lock:
                if len(self.connections) >= self.max_connections:
                    raise ValueError("Maximum connections exceeded")
            
            # Generate connection ID
            connection_id = f"conn_{uuid.uuid4().hex}"
            
            # Set default security level
            if security_level is None:
                security_level = self.default_security_level
            
            # Set default local address
            if local_address is None:
                local_address = ("0.0.0.0", 0)
            
            # Create connection
            connection = SecureConnection(
                connection_id=connection_id,
                created_at=datetime.utcnow(),
                last_activity=datetime.utcnow(),
                local_address=local_address,
                remote_address=remote_address,
                protocol=protocol,
                security_level=security_level,
                state=ConnectionState.CONNECTING
            )
            
            # Store connection
            with self.connection_lock:
                self.connections[connection_id] = connection
                self.stats["total_connections"] += 1
                self.stats["active_connections"] += 1
            
            # Perform handshake
            await self._perform_handshake(connection)
            
            # Create secure channel
            channel = SecureChannel(connection, self.snash_protocol, self.encryption_manager)
            self.channels[connection_id] = channel
            
            # Start channel
            await channel.start()
            
            # Log connection creation
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.CONNECTION_ESTABLISHED,
                    category=EventCategory.NETWORK_ACTIVITY,
                    severity=EventSeverity.INFO,
                    message=f"Secure connection established: {connection_id}",
                    metadata={
                        "connection_id": connection_id,
                        "remote_address": f"{remote_address[0]}:{remote_address[1]}",
                        "protocol": protocol,
                        "security_level": security_level
                    }
                )
            
            self.logger.info(
                f"Created secure connection {connection_id} to {remote_address[0]}:{remote_address[1]} "
                f"using {protocol} with {security_level} security"
            )
            
            return connection_id
            
        except Exception as e:
            self.logger.error(f"Failed to create connection: {str(e)}")
            
            # Clean up on failure
            if 'connection_id' in locals():
                await self.close_connection(connection_id)
            
            raise
    
    async def close_connection(self, connection_id: str):
        """Close secure connection
        
        Args:
            connection_id: Connection identifier
        """
        
        try:
            with self.connection_lock:
                if connection_id not in self.connections:
                    self.logger.warning(f"Connection {connection_id} not found")
                    return
                
                connection = self.connections[connection_id]
            
            # Stop channel
            if connection_id in self.channels:
                await self.channels[connection_id].stop()
                del self.channels[connection_id]
            
            # Update connection state
            connection.state = ConnectionState.CLOSED
            
            # Remove connection
            with self.connection_lock:
                del self.connections[connection_id]
                self.stats["active_connections"] -= 1
            
            # Log connection closure
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.CONNECTION_TERMINATED,
                    category=EventCategory.NETWORK_ACTIVITY,
                    severity=EventSeverity.INFO,
                    message=f"Secure connection closed: {connection_id}",
                    metadata={
                        "connection_id": connection_id,
                        "duration_seconds": (datetime.utcnow() - connection.created_at).total_seconds(),
                        "bytes_sent": connection.bytes_sent,
                        "bytes_received": connection.bytes_received,
                        "messages_sent": connection.messages_sent,
                        "messages_received": connection.messages_received
                    }
                )
            
            self.logger.info(f"Closed secure connection {connection_id}")
            
        except Exception as e:
            self.logger.error(f"Error closing connection {connection_id}: {str(e)}")
    
    async def send_message(
        self,
        connection_id: str,
        message_type: MessageType,
        payload: bytes,
        receiver_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Send message through secure connection
        
        Args:
            connection_id: Connection identifier
            message_type: Type of message
            payload: Message payload
            receiver_id: Receiver identifier
            metadata: Additional metadata
            
        Returns:
            str: Message ID
        """
        
        try:
            # Get channel
            if connection_id not in self.channels:
                raise ValueError(f"Connection {connection_id} not found or not active")
            
            channel = self.channels[connection_id]
            connection = self.connections[connection_id]
            
            # Create message
            message = SecureMessage(
                message_id=f"msg_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                message_type=message_type,
                sender_id=connection.user_id,
                receiver_id=receiver_id,
                session_id=connection.session_id,
                payload=payload,
                metadata=metadata or {},
                protocol_version=self.snash_protocol.PROTOCOL_VERSION
            )
            
            # Send message
            await channel.send_message(message)
            
            # Update statistics
            self.stats["messages_sent"] += 1
            self.stats["bytes_transferred"] += len(payload)
            
            self.logger.debug(
                f"Sent message {message.message_id} ({message_type}) "
                f"through connection {connection_id}"
            )
            
            return message.message_id
            
        except Exception as e:
            self.logger.error(f"Failed to send message: {str(e)}")
            raise
    
    async def receive_message(
        self,
        connection_id: str,
        timeout: Optional[float] = None
    ) -> Optional[SecureMessage]:
        """Receive message from secure connection
        
        Args:
            connection_id: Connection identifier
            timeout: Receive timeout in seconds
            
        Returns:
            Optional[SecureMessage]: Received message or None if timeout
        """
        
        try:
            # Get channel
            if connection_id not in self.channels:
                raise ValueError(f"Connection {connection_id} not found or not active")
            
            channel = self.channels[connection_id]
            
            # Receive message
            message = await channel.receive_message(timeout)
            
            if message:
                # Update statistics
                self.stats["messages_received"] += 1
                self.stats["bytes_transferred"] += len(message.payload)
                
                self.logger.debug(
                    f"Received message {message.message_id} ({message.message_type}) "
                    f"from connection {connection_id}"
                )
            
            return message
            
        except Exception as e:
            self.logger.error(f"Failed to receive message: {str(e)}")
            raise
    
    def get_connection_info(self, connection_id: str) -> Optional[Dict[str, Any]]:
        """Get connection information
        
        Args:
            connection_id: Connection identifier
            
        Returns:
            Optional[Dict[str, Any]]: Connection information
        """
        
        with self.connection_lock:
            if connection_id not in self.connections:
                return None
            
            connection = self.connections[connection_id]
            
            return {
                "connection_id": connection.connection_id,
                "created_at": connection.created_at.isoformat(),
                "last_activity": connection.last_activity.isoformat(),
                "local_address": f"{connection.local_address[0]}:{connection.local_address[1]}",
                "remote_address": f"{connection.remote_address[0]}:{connection.remote_address[1]}",
                "protocol": connection.protocol,
                "security_level": connection.security_level,
                "state": connection.state,
                "authenticated": connection.authenticated,
                "user_id": connection.user_id,
                "session_id": connection.session_id,
                "bytes_sent": connection.bytes_sent,
                "bytes_received": connection.bytes_received,
                "messages_sent": connection.messages_sent,
                "messages_received": connection.messages_received,
                "error_count": connection.error_count,
                "last_error": connection.last_error
            }
    
    def get_active_connections(self) -> List[Dict[str, Any]]:
        """Get list of active connections
        
        Returns:
            List[Dict[str, Any]]: Active connections
        """
        
        with self.connection_lock:
            return [
                self.get_connection_info(conn_id)
                for conn_id in self.connections.keys()
                if self.connections[conn_id].state in [
                    ConnectionState.CONNECTED,
                    ConnectionState.SECURED
                ]
            ]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get communication statistics
        
        Returns:
            Dict[str, Any]: Statistics
        """
        
        with self.connection_lock:
            stats = dict(self.stats)
            stats["active_connections"] = len([
                conn for conn in self.connections.values()
                if conn.state in [ConnectionState.CONNECTED, ConnectionState.SECURED]
            ])
            
            return stats
    
    async def _perform_handshake(self, connection: SecureConnection):
        """Perform secure handshake
        
        Args:
            connection: Connection to handshake
        """
        
        try:
            self.logger.debug(f"Starting handshake for connection {connection.connection_id}")
            
            connection.state = ConnectionState.HANDSHAKING
            
            # Generate key pair for this connection
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
                backend=default_backend()
            )
            
            public_key = private_key.public_key()
            public_key_bytes = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            
            # Create handshake message
            handshake_msg = self.snash_protocol.create_handshake_message(
                connection.connection_id,
                public_key_bytes
            )
            
            # In a real implementation, this would be sent over the network
            # For now, we'll simulate the handshake completion
            
            # Generate session keys
            session_key = secrets.token_bytes(32)  # 256-bit key
            mac_key = secrets.token_bytes(32)      # 256-bit MAC key
            
            # Store keys in connection
            connection.encryption_key = session_key
            connection.mac_key = mac_key
            connection.cipher_suite = "AES-256-GCM"
            
            # Generate session ID
            connection.session_id = f"sess_{uuid.uuid4().hex}"
            
            # Update connection state
            connection.state = ConnectionState.SECURED
            connection.update_activity()
            
            self.logger.info(f"Handshake completed for connection {connection.connection_id}")
            
        except Exception as e:
            self.logger.error(f"Handshake failed for connection {connection.connection_id}: {str(e)}")
            connection.state = ConnectionState.ERROR
            connection.last_error = str(e)
            raise
    
    async def _cleanup_expired_connections(self):
        """Background task to clean up expired connections"""
        
        while True:
            try:
                current_time = datetime.utcnow()
                expired_connections = []
                
                with self.connection_lock:
                    for conn_id, connection in self.connections.items():
                        if connection.is_expired(self.connection_timeout):
                            expired_connections.append(conn_id)
                
                # Close expired connections
                for conn_id in expired_connections:
                    self.logger.info(f"Closing expired connection {conn_id}")
                    await self.close_connection(conn_id)
                
                # Wait before next cleanup
                await asyncio.sleep(60)  # Check every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in connection cleanup: {str(e)}")
                await asyncio.sleep(60)

# Example usage and testing
if __name__ == "__main__":
    import sys
    import os
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    async def test_secure_communication():
        """Test secure communication system"""
        
        print("\n=== Testing Secure Communication ===")
        
        # Initialize components
        encryption_manager = EncryptionManager()
        secure_comm = SecureCommunication(encryption_manager)
        
        try:
            # Start system
            await secure_comm.start()
            
            # Create connection
            print("\n--- Creating Secure Connection ---")
            conn_id = await secure_comm.create_connection(
                remote_address=("192.168.1.100", 8080),
                protocol=ProtocolType.SNASH_SECURE,
                security_level=SecurityLevel.HIGH
            )
            print(f"Created connection: {conn_id}")
            
            # Get connection info
            conn_info = secure_comm.get_connection_info(conn_id)
            print(f"Connection info: {json.dumps(conn_info, indent=2)}")
            
            # Send messages
            print("\n--- Sending Messages ---")
            
            # Send data message
            msg_id1 = await secure_comm.send_message(
                conn_id,
                MessageType.DATA,
                b"Hello, secure world!",
                metadata={"priority": "high"}
            )
            print(f"Sent data message: {msg_id1}")
            
            # Send control message
            msg_id2 = await secure_comm.send_message(
                conn_id,
                MessageType.CONTROL,
                json.dumps({"command": "status", "params": {}}).encode('utf-8')
            )
            print(f"Sent control message: {msg_id2}")
            
            # Receive messages (simulated)
            print("\n--- Receiving Messages ---")
            
            # In a real implementation, messages would be received from the network
            # For testing, we'll simulate by checking the channel
            
            await asyncio.sleep(2)  # Wait for heartbeats
            
            # Get statistics
            print("\n--- Communication Statistics ---")
            stats = secure_comm.get_statistics()
            for key, value in stats.items():
                print(f"{key}: {value}")
            
            # Get active connections
            print("\n--- Active Connections ---")
            active_conns = secure_comm.get_active_connections()
            print(f"Active connections: {len(active_conns)}")
            
            # Close connection
            print("\n--- Closing Connection ---")
            await secure_comm.close_connection(conn_id)
            print(f"Closed connection: {conn_id}")
            
        finally:
            # Stop system
            await secure_comm.stop()
        
        print("\n=== Secure Communication Testing Complete ===")
    
    # Run test
    asyncio.run(test_secure_communication())