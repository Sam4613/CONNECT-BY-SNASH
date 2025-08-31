# -*- coding: utf-8 -*-
"""
Connect by Snash - RAG System Utilities

Comprehensive utility functions and helpers for the RAG system including:
- Text processing and normalization
- Document format detection and conversion
- Performance monitoring and profiling
- Data validation and sanitization
- Caching and serialization helpers
- Mathematical and statistical utilities
- File system operations
- Network and API utilities
- Security and encryption helpers
- Logging and debugging tools

Author: Snash World Team
Version: 1.0.0
"""

import os
import re
import json
import pickle
import gzip
import hashlib
import time
import asyncio
import logging
import mimetypes
import unicodedata
import statistics
from typing import Dict, List, Optional, Any, Union, Tuple, Callable, Set, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from functools import wraps, lru_cache
from collections import defaultdict, Counter
from urllib.parse import urlparse, urljoin
from contextlib import contextmanager
import tempfile
import shutil
import uuid
import base64
import hmac
import secrets

# Optional imports
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    import nltk
    from nltk.tokenize import sent_tokenize, word_tokenize
    from nltk.corpus import stopwords
    from nltk.stem import PorterStemmer, WordNetLemmatizer
    NLTK_AVAILABLE = True
except ImportError:
    NLTK_AVAILABLE = False

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False

try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False

logger = logging.getLogger(__name__)

# Constants
DEFAULT_ENCODING = 'utf-8'
MAX_TEXT_LENGTH = 1000000
DEFAULT_CHUNK_SIZE = 8192
SUPPORTED_LANGUAGES = ['en', 'es', 'fr', 'de', 'it', 'pt', 'ru', 'zh', 'ja', 'ko']
COMMON_STOPWORDS = {
    'en': {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them'}
}

@dataclass
class TextStats:
    """Text statistics"""
    char_count: int = 0
    word_count: int = 0
    sentence_count: int = 0
    paragraph_count: int = 0
    avg_word_length: float = 0.0
    avg_sentence_length: float = 0.0
    readability_score: float = 0.0
    language: str = 'unknown'
    encoding: str = 'utf-8'
    
@dataclass
class ProcessingMetrics:
    """Processing performance metrics"""
    operation: str
    start_time: float
    end_time: float
    duration: float
    memory_usage: float = 0.0
    cpu_usage: float = 0.0
    items_processed: int = 0
    errors: int = 0
    success_rate: float = 0.0
    
    @property
    def throughput(self) -> float:
        """Items processed per second"""
        return self.items_processed / self.duration if self.duration > 0 else 0.0

class PerformanceMonitor:
    """Performance monitoring utility"""
    
    def __init__(self):
        self.metrics: List[ProcessingMetrics] = []
        self.active_operations: Dict[str, float] = {}
        
    @contextmanager
    def monitor(self, operation: str):
        """Context manager for monitoring operations"""
        start_time = time.time()
        operation_id = f"{operation}_{uuid.uuid4().hex[:8]}"
        self.active_operations[operation_id] = start_time
        
        try:
            yield operation_id
        finally:
            end_time = time.time()
            duration = end_time - start_time
            
            metrics = ProcessingMetrics(
                operation=operation,
                start_time=start_time,
                end_time=end_time,
                duration=duration
            )
            
            self.metrics.append(metrics)
            self.active_operations.pop(operation_id, None)
    
    def get_stats(self, operation: Optional[str] = None) -> Dict[str, Any]:
        """Get performance statistics"""
        filtered_metrics = self.metrics
        if operation:
            filtered_metrics = [m for m in self.metrics if m.operation == operation]
        
        if not filtered_metrics:
            return {}
        
        durations = [m.duration for m in filtered_metrics]
        throughputs = [m.throughput for m in filtered_metrics if m.throughput > 0]
        
        return {
            'total_operations': len(filtered_metrics),
            'avg_duration': statistics.mean(durations),
            'min_duration': min(durations),
            'max_duration': max(durations),
            'median_duration': statistics.median(durations),
            'avg_throughput': statistics.mean(throughputs) if throughputs else 0.0,
            'total_items_processed': sum(m.items_processed for m in filtered_metrics),
            'total_errors': sum(m.errors for m in filtered_metrics),
            'success_rate': statistics.mean([m.success_rate for m in filtered_metrics if m.success_rate > 0])
        }

class TextProcessor:
    """Advanced text processing utilities"""
    
    def __init__(self, language: str = 'en'):
        self.language = language
        self.stemmer = None
        self.lemmatizer = None
        self.nlp = None
        self.stopwords = set()
        
        self._initialize_processors()
    
    def _initialize_processors(self):
        """Initialize NLP processors"""
        try:
            # Initialize NLTK components
            if NLTK_AVAILABLE:
                try:
                    self.stemmer = PorterStemmer()
                    self.lemmatizer = WordNetLemmatizer()
                    
                    # Download required NLTK data
                    nltk.download('punkt', quiet=True)
                    nltk.download('stopwords', quiet=True)
                    nltk.download('wordnet', quiet=True)
                    
                    if self.language in stopwords.fileids():
                        self.stopwords = set(stopwords.words(self.language))
                    else:
                        self.stopwords = COMMON_STOPWORDS.get(self.language, set())
                        
                except Exception as e:
                    logger.warning(f"Failed to initialize NLTK: {e}")
            
            # Initialize spaCy
            if SPACY_AVAILABLE:
                try:
                    model_map = {
                        'en': 'en_core_web_sm',
                        'es': 'es_core_news_sm',
                        'fr': 'fr_core_news_sm',
                        'de': 'de_core_news_sm'
                    }
                    
                    model_name = model_map.get(self.language, 'en_core_web_sm')
                    self.nlp = spacy.load(model_name)
                    
                except Exception as e:
                    logger.warning(f"Failed to load spaCy model: {e}")
            
            # Fallback to common stopwords
            if not self.stopwords:
                self.stopwords = COMMON_STOPWORDS.get(self.language, COMMON_STOPWORDS['en'])
                
        except Exception as e:
            logger.error(f"Failed to initialize text processors: {e}")
    
    def normalize_text(self, text: str, 
                      lowercase: bool = True,
                      remove_punctuation: bool = False,
                      remove_numbers: bool = False,
                      remove_extra_whitespace: bool = True,
                      normalize_unicode: bool = True) -> str:
        """Normalize text with various options"""
        if not text:
            return ""
        
        try:
            # Unicode normalization
            if normalize_unicode:
                text = unicodedata.normalize('NFKC', text)
            
            # Lowercase
            if lowercase:
                text = text.lower()
            
            # Remove punctuation
            if remove_punctuation:
                text = re.sub(r'[^\w\s]', ' ', text)
            
            # Remove numbers
            if remove_numbers:
                text = re.sub(r'\d+', '', text)
            
            # Remove extra whitespace
            if remove_extra_whitespace:
                text = re.sub(r'\s+', ' ', text).strip()
            
            return text
            
        except Exception as e:
            logger.error(f"Text normalization failed: {e}")
            return text
    
    def tokenize_sentences(self, text: str) -> List[str]:
        """Tokenize text into sentences"""
        if not text:
            return []
        
        try:
            if NLTK_AVAILABLE:
                return sent_tokenize(text, language=self.language)
            else:
                # Simple sentence splitting
                sentences = re.split(r'[.!?]+', text)
                return [s.strip() for s in sentences if s.strip()]
                
        except Exception as e:
            logger.error(f"Sentence tokenization failed: {e}")
            return [text]
    
    def tokenize_words(self, text: str, remove_stopwords: bool = False) -> List[str]:
        """Tokenize text into words"""
        if not text:
            return []
        
        try:
            if NLTK_AVAILABLE:
                words = word_tokenize(text, language=self.language)
            else:
                # Simple word splitting
                words = re.findall(r'\b\w+\b', text.lower())
            
            if remove_stopwords:
                words = [w for w in words if w.lower() not in self.stopwords]
            
            return words
            
        except Exception as e:
            logger.error(f"Word tokenization failed: {e}")
            return text.split()
    
    def extract_keywords(self, text: str, max_keywords: int = 10) -> List[Tuple[str, float]]:
        """Extract keywords with scores"""
        if not text:
            return []
        
        try:
            # Simple TF-IDF-like approach
            words = self.tokenize_words(text, remove_stopwords=True)
            word_freq = Counter(words)
            
            # Calculate scores (simple frequency for now)
            total_words = len(words)
            keyword_scores = []
            
            for word, freq in word_freq.most_common(max_keywords):
                if len(word) > 2:  # Filter short words
                    score = freq / total_words
                    keyword_scores.append((word, score))
            
            return keyword_scores
            
        except Exception as e:
            logger.error(f"Keyword extraction failed: {e}")
            return []
    
    def extract_entities(self, text: str) -> List[Tuple[str, str]]:
        """Extract named entities"""
        if not text or not self.nlp:
            return []
        
        try:
            doc = self.nlp(text)
            entities = [(ent.text, ent.label_) for ent in doc.ents]
            return entities
            
        except Exception as e:
            logger.error(f"Entity extraction failed: {e}")
            return []
    
    def calculate_readability(self, text: str) -> float:
        """Calculate readability score (Flesch Reading Ease)"""
        if not text:
            return 0.0
        
        try:
            sentences = self.tokenize_sentences(text)
            words = self.tokenize_words(text)
            
            if not sentences or not words:
                return 0.0
            
            # Count syllables (approximation)
            syllable_count = 0
            for word in words:
                syllable_count += max(1, len(re.findall(r'[aeiouAEIOU]', word)))
            
            # Flesch Reading Ease formula
            avg_sentence_length = len(words) / len(sentences)
            avg_syllables_per_word = syllable_count / len(words)
            
            score = 206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)
            return max(0.0, min(100.0, score))
            
        except Exception as e:
            logger.error(f"Readability calculation failed: {e}")
            return 0.0
    
    def get_text_stats(self, text: str) -> TextStats:
        """Get comprehensive text statistics"""
        if not text:
            return TextStats()
        
        try:
            sentences = self.tokenize_sentences(text)
            words = self.tokenize_words(text)
            paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
            
            stats = TextStats(
                char_count=len(text),
                word_count=len(words),
                sentence_count=len(sentences),
                paragraph_count=len(paragraphs),
                language=self.language
            )
            
            if words:
                stats.avg_word_length = sum(len(w) for w in words) / len(words)
            
            if sentences and words:
                stats.avg_sentence_length = len(words) / len(sentences)
            
            stats.readability_score = self.calculate_readability(text)
            
            return stats
            
        except Exception as e:
            logger.error(f"Text stats calculation failed: {e}")
            return TextStats()

class FileUtils:
    """File system utilities"""
    
    @staticmethod
    def detect_encoding(file_path: str) -> str:
        """Detect file encoding"""
        try:
            import chardet
            
            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)  # Read first 10KB
                result = chardet.detect(raw_data)
                return result.get('encoding', DEFAULT_ENCODING)
                
        except ImportError:
            # Fallback without chardet
            encodings = ['utf-8', 'utf-16', 'latin-1', 'cp1252']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        f.read(1000)
                    return encoding
                except UnicodeDecodeError:
                    continue
            
            return DEFAULT_ENCODING
            
        except Exception as e:
            logger.error(f"Encoding detection failed: {e}")
            return DEFAULT_ENCODING
    
    @staticmethod
    def read_file_safe(file_path: str, max_size: int = MAX_TEXT_LENGTH) -> str:
        """Safely read file with encoding detection and size limits"""
        try:
            # Check file size
            file_size = os.path.getsize(file_path)
            if file_size > max_size:
                logger.warning(f"File {file_path} is too large ({file_size} bytes)")
                return ""
            
            # Detect encoding
            encoding = FileUtils.detect_encoding(file_path)
            
            # Read file
            with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read(max_size)
            
            return content
            
        except Exception as e:
            logger.error(f"Failed to read file {file_path}: {e}")
            return ""
    
    @staticmethod
    def get_file_info(file_path: str) -> Dict[str, Any]:
        """Get comprehensive file information"""
        try:
            path = Path(file_path)
            stat = path.stat()
            
            # Detect MIME type
            mime_type, _ = mimetypes.guess_type(file_path)
            
            return {
                'path': str(path.absolute()),
                'name': path.name,
                'stem': path.stem,
                'suffix': path.suffix,
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_ctime),
                'modified': datetime.fromtimestamp(stat.st_mtime),
                'accessed': datetime.fromtimestamp(stat.st_atime),
                'mime_type': mime_type,
                'is_text': mime_type and mime_type.startswith('text/'),
                'encoding': FileUtils.detect_encoding(file_path) if path.exists() else None
            }
            
        except Exception as e:
            logger.error(f"Failed to get file info for {file_path}: {e}")
            return {}
    
    @staticmethod
    def create_temp_file(content: str, suffix: str = '.txt') -> str:
        """Create temporary file with content"""
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False, encoding='utf-8') as f:
                f.write(content)
                return f.name
                
        except Exception as e:
            logger.error(f"Failed to create temp file: {e}")
            return ""
    
    @staticmethod
    def safe_remove(file_path: str) -> bool:
        """Safely remove file"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to remove file {file_path}: {e}")
            return False
    
    @staticmethod
    def ensure_directory(directory: str) -> bool:
        """Ensure directory exists"""
        try:
            Path(directory).mkdir(parents=True, exist_ok=True)
            return True
            
        except Exception as e:
            logger.error(f"Failed to create directory {directory}: {e}")
            return False
    
    @staticmethod
    def copy_file_safe(src: str, dst: str) -> bool:
        """Safely copy file"""
        try:
            # Ensure destination directory exists
            FileUtils.ensure_directory(os.path.dirname(dst))
            
            shutil.copy2(src, dst)
            return True
            
        except Exception as e:
            logger.error(f"Failed to copy file {src} to {dst}: {e}")
            return False

class CacheUtils:
    """Caching utilities"""
    
    @staticmethod
    def generate_cache_key(*args, **kwargs) -> str:
        """Generate cache key from arguments"""
        try:
            # Create a string representation of all arguments
            key_parts = []
            
            for arg in args:
                if isinstance(arg, (str, int, float, bool)):
                    key_parts.append(str(arg))
                else:
                    key_parts.append(str(hash(str(arg))))
            
            for k, v in sorted(kwargs.items()):
                if isinstance(v, (str, int, float, bool)):
                    key_parts.append(f"{k}={v}")
                else:
                    key_parts.append(f"{k}={hash(str(v))}")
            
            # Create hash of the key
            key_string = "|".join(key_parts)
            return hashlib.md5(key_string.encode()).hexdigest()
            
        except Exception as e:
            logger.error(f"Cache key generation failed: {e}")
            return str(uuid.uuid4())
    
    @staticmethod
    def serialize_data(data: Any, compression: bool = True) -> bytes:
        """Serialize data for caching"""
        try:
            serialized = pickle.dumps(data)
            
            if compression:
                serialized = gzip.compress(serialized)
            
            return serialized
            
        except Exception as e:
            logger.error(f"Data serialization failed: {e}")
            return b""
    
    @staticmethod
    def deserialize_data(data: bytes, compression: bool = True) -> Any:
        """Deserialize cached data"""
        try:
            if compression:
                data = gzip.decompress(data)
            
            return pickle.loads(data)
            
        except Exception as e:
            logger.error(f"Data deserialization failed: {e}")
            return None
    
    @staticmethod
    def is_cache_valid(cache_time: datetime, ttl: int) -> bool:
        """Check if cache is still valid"""
        try:
            age = (datetime.now() - cache_time).total_seconds()
            return age < ttl
            
        except Exception as e:
            logger.error(f"Cache validation failed: {e}")
            return False

class SecurityUtils:
    """Security and encryption utilities"""
    
    @staticmethod
    def generate_salt(length: int = 32) -> bytes:
        """Generate cryptographic salt"""
        return secrets.token_bytes(length)
    
    @staticmethod
    def hash_password(password: str, salt: Optional[bytes] = None) -> Tuple[str, bytes]:
        """Hash password with salt"""
        if salt is None:
            salt = SecurityUtils.generate_salt()
        
        # Use PBKDF2 for password hashing
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        key = kdf.derive(password.encode())
        return base64.b64encode(key).decode(), salt
    
    @staticmethod
    def verify_password(password: str, hashed: str, salt: bytes) -> bool:
        """Verify password against hash"""
        try:
            expected_hash, _ = SecurityUtils.hash_password(password, salt)
            return hmac.compare_digest(expected_hash, hashed)
            
        except Exception as e:
            logger.error(f"Password verification failed: {e}")
            return False
    
    @staticmethod
    def encrypt_data(data: str, key: Optional[bytes] = None) -> Tuple[bytes, bytes]:
        """Encrypt data with Fernet"""
        if not CRYPTOGRAPHY_AVAILABLE:
            raise ImportError("cryptography package required for encryption")
        
        if key is None:
            key = Fernet.generate_key()
        
        f = Fernet(key)
        encrypted = f.encrypt(data.encode())
        
        return encrypted, key
    
    @staticmethod
    def decrypt_data(encrypted_data: bytes, key: bytes) -> str:
        """Decrypt data with Fernet"""
        if not CRYPTOGRAPHY_AVAILABLE:
            raise ImportError("cryptography package required for decryption")
        
        f = Fernet(key)
        decrypted = f.decrypt(encrypted_data)
        
        return decrypted.decode()
    
    @staticmethod
    def generate_api_key(length: int = 32) -> str:
        """Generate API key"""
        return secrets.token_urlsafe(length)
    
    @staticmethod
    def sanitize_input(text: str, max_length: int = 10000) -> str:
        """Sanitize user input"""
        if not text:
            return ""
        
        # Truncate if too long
        if len(text) > max_length:
            text = text[:max_length]
        
        # Remove potentially dangerous characters
        text = re.sub(r'[<>"\'\/\\]', '', text)
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    @staticmethod
    def detect_pii(text: str) -> List[Tuple[str, str]]:
        """Detect potential PII in text"""
        pii_patterns = {
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'phone': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
            'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
            'credit_card': r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b',
            'ip_address': r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
        }
        
        detected_pii = []
        
        for pii_type, pattern in pii_patterns.items():
            matches = re.finditer(pattern, text)
            for match in matches:
                detected_pii.append((pii_type, match.group()))
        
        return detected_pii

class MathUtils:
    """Mathematical and statistical utilities"""
    
    @staticmethod
    def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0
        
        try:
            if NUMPY_AVAILABLE:
                v1 = np.array(vec1)
                v2 = np.array(vec2)
                
                dot_product = np.dot(v1, v2)
                norm1 = np.linalg.norm(v1)
                norm2 = np.linalg.norm(v2)
                
                if norm1 == 0 or norm2 == 0:
                    return 0.0
                
                return dot_product / (norm1 * norm2)
            else:
                # Manual calculation
                dot_product = sum(a * b for a, b in zip(vec1, vec2))
                norm1 = sum(a * a for a in vec1) ** 0.5
                norm2 = sum(b * b for b in vec2) ** 0.5
                
                if norm1 == 0 or norm2 == 0:
                    return 0.0
                
                return dot_product / (norm1 * norm2)
                
        except Exception as e:
            logger.error(f"Cosine similarity calculation failed: {e}")
            return 0.0
    
    @staticmethod
    def euclidean_distance(vec1: List[float], vec2: List[float]) -> float:
        """Calculate Euclidean distance between two vectors"""
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return float('inf')
        
        try:
            if NUMPY_AVAILABLE:
                v1 = np.array(vec1)
                v2 = np.array(vec2)
                return np.linalg.norm(v1 - v2)
            else:
                return sum((a - b) ** 2 for a, b in zip(vec1, vec2)) ** 0.5
                
        except Exception as e:
            logger.error(f"Euclidean distance calculation failed: {e}")
            return float('inf')
    
    @staticmethod
    def normalize_vector(vector: List[float]) -> List[float]:
        """Normalize vector to unit length"""
        if not vector:
            return []
        
        try:
            if NUMPY_AVAILABLE:
                v = np.array(vector)
                norm = np.linalg.norm(v)
                if norm == 0:
                    return vector
                return (v / norm).tolist()
            else:
                norm = sum(x * x for x in vector) ** 0.5
                if norm == 0:
                    return vector
                return [x / norm for x in vector]
                
        except Exception as e:
            logger.error(f"Vector normalization failed: {e}")
            return vector
    
    @staticmethod
    def calculate_percentiles(values: List[float], percentiles: List[float] = [25, 50, 75, 90, 95, 99]) -> Dict[float, float]:
        """Calculate percentiles for a list of values"""
        if not values:
            return {}
        
        try:
            if NUMPY_AVAILABLE:
                return {p: np.percentile(values, p) for p in percentiles}
            else:
                sorted_values = sorted(values)
                n = len(sorted_values)
                result = {}
                
                for p in percentiles:
                    index = (p / 100) * (n - 1)
                    if index.is_integer():
                        result[p] = sorted_values[int(index)]
                    else:
                        lower = int(index)
                        upper = lower + 1
                        weight = index - lower
                        result[p] = sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight
                
                return result
                
        except Exception as e:
            logger.error(f"Percentile calculation failed: {e}")
            return {}
    
    @staticmethod
    def moving_average(values: List[float], window_size: int) -> List[float]:
        """Calculate moving average"""
        if not values or window_size <= 0:
            return []
        
        try:
            if len(values) < window_size:
                return [statistics.mean(values)] * len(values)
            
            result = []
            for i in range(len(values) - window_size + 1):
                window = values[i:i + window_size]
                result.append(statistics.mean(window))
            
            return result
            
        except Exception as e:
            logger.error(f"Moving average calculation failed: {e}")
            return []

class ValidationUtils:
    """Data validation utilities"""
    
    @staticmethod
    def is_valid_email(email: str) -> bool:
        """Validate email address"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    @staticmethod
    def is_valid_url(url: str) -> bool:
        """Validate URL"""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except Exception:
            return False
    
    @staticmethod
    def is_valid_json(text: str) -> bool:
        """Validate JSON string"""
        try:
            json.loads(text)
            return True
        except (json.JSONDecodeError, TypeError):
            return False
    
    @staticmethod
    def validate_text_length(text: str, min_length: int = 0, max_length: int = MAX_TEXT_LENGTH) -> bool:
        """Validate text length"""
        if not isinstance(text, str):
            return False
        
        length = len(text)
        return min_length <= length <= max_length
    
    @staticmethod
    def validate_file_type(file_path: str, allowed_types: List[str]) -> bool:
        """Validate file type"""
        try:
            _, ext = os.path.splitext(file_path.lower())
            return ext in [t.lower() for t in allowed_types]
        except Exception:
            return False
    
    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Sanitize filename for safe file system operations"""
        # Remove or replace invalid characters
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        
        # Remove leading/trailing dots and spaces
        filename = filename.strip('. ')
        
        # Limit length
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255-len(ext)] + ext
        
        return filename or 'unnamed'

class AsyncUtils:
    """Asynchronous operation utilities"""
    
    @staticmethod
    async def run_with_timeout(coro, timeout: float):
        """Run coroutine with timeout"""
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"Operation timed out after {timeout} seconds")
            raise
    
    @staticmethod
    async def batch_process(items: List[Any], 
                          process_func: Callable,
                          batch_size: int = 10,
                          max_concurrent: int = 5) -> List[Any]:
        """Process items in batches with concurrency control"""
        results = []
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def process_batch(batch):
            async with semaphore:
                if asyncio.iscoroutinefunction(process_func):
                    return await process_func(batch)
                else:
                    return process_func(batch)
        
        # Create batches
        batches = [items[i:i + batch_size] for i in range(0, len(items), batch_size)]
        
        # Process batches concurrently
        tasks = [process_batch(batch) for batch in batches]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Flatten results
        for batch_result in batch_results:
            if isinstance(batch_result, Exception):
                logger.error(f"Batch processing error: {batch_result}")
                continue
            
            if isinstance(batch_result, list):
                results.extend(batch_result)
            else:
                results.append(batch_result)
        
        return results
    
    @staticmethod
    def run_in_thread(func: Callable, *args, **kwargs):
        """Run synchronous function in thread pool"""
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, func, *args, **kwargs)

# Decorators
def retry(max_attempts: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """Retry decorator with exponential backoff"""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {current_delay}s...")
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(f"All {max_attempts} attempts failed")
            
            raise last_exception
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {current_delay}s...")
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(f"All {max_attempts} attempts failed")
            
            raise last_exception
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

def measure_time(func):
    """Decorator to measure function execution time"""
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            return result
        finally:
            duration = time.time() - start_time
            logger.debug(f"{func.__name__} took {duration:.3f} seconds")
    
    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            return result
        finally:
            duration = time.time() - start_time
            logger.debug(f"{func.__name__} took {duration:.3f} seconds")
    
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    else:
        return sync_wrapper

# Global instances
performance_monitor = PerformanceMonitor()
text_processor = TextProcessor()

# Utility functions
def get_system_info() -> Dict[str, Any]:
    """Get system information"""
    import platform
    import psutil
    
    try:
        return {
            'platform': platform.platform(),
            'python_version': platform.python_version(),
            'cpu_count': psutil.cpu_count(),
            'memory_total': psutil.virtual_memory().total,
            'memory_available': psutil.virtual_memory().available,
            'disk_usage': psutil.disk_usage('/').percent if os.name != 'nt' else psutil.disk_usage('C:\\').percent
        }
    except ImportError:
        return {
            'platform': platform.platform(),
            'python_version': platform.python_version()
        }

def format_bytes(bytes_value: int) -> str:
    """Format bytes in human readable format"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.1f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.1f} PB"

def format_duration(seconds: float) -> str:
    """Format duration in human readable format"""
    if seconds < 1:
        return f"{seconds*1000:.1f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"

def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text with suffix"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix

def deep_merge_dicts(dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dictionaries"""
    result = dict1.copy()
    
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value
    
    return result

def flatten_dict(d: Dict[str, Any], parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
    """Flatten nested dictionary"""
    items = []
    
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    
    return dict(items)