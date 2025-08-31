# -*- coding: utf-8 -*-
"""
Connect by Snash - Knowledge Base

Advanced knowledge base management system providing:
- Multi-format document ingestion and processing
- Intelligent chunking and indexing strategies
- Vector and hybrid search capabilities
- Document versioning and updates
- Metadata management and filtering
- Real-time synchronization
- Knowledge graph integration

Author: Snash World Team
Version: 1.0.0
"""

import asyncio
import logging
import uuid
import json
import hashlib
import mimetypes
from typing import Dict, List, Optional, Any, Tuple, Set, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from pathlib import Path
import threading
from collections import defaultdict

# Document processing imports
import PyPDF2
import docx
import pandas as pd
from bs4 import BeautifulSoup
import markdown
import yaml

# Text processing
import re
from nltk.tokenize import sent_tokenize, word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

logger = logging.getLogger(__name__)

class DocumentType(Enum):
    """Supported document types"""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MD = "markdown"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    XLSX = "xlsx"
    XML = "xml"
    YAML = "yaml"
    CODE = "code"
    WEB = "web"
    API = "api"

class ChunkingStrategy(Enum):
    """Document chunking strategies"""
    FIXED_SIZE = "fixed_size"
    SENTENCE_BASED = "sentence_based"
    PARAGRAPH_BASED = "paragraph_based"
    SEMANTIC_BASED = "semantic_based"
    SLIDING_WINDOW = "sliding_window"
    HIERARCHICAL = "hierarchical"

class IndexingStrategy(Enum):
    """Document indexing strategies"""
    VECTOR_ONLY = "vector_only"
    KEYWORD_ONLY = "keyword_only"
    HYBRID = "hybrid"
    GRAPH_BASED = "graph_based"

@dataclass
class DocumentMetadata:
    """Document metadata structure"""
    id: str
    title: str
    source: str
    doc_type: DocumentType
    file_path: Optional[str] = None
    url: Optional[str] = None
    author: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    version: int = 1
    size_bytes: int = 0
    language: str = "en"
    tags: Set[str] = field(default_factory=set)
    custom_fields: Dict[str, Any] = field(default_factory=dict)
    checksum: Optional[str] = None
    access_count: int = 0
    last_accessed: datetime = field(default_factory=datetime.now)

@dataclass
class DocumentChunk:
    """Document chunk structure"""
    id: str
    document_id: str
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    embedding: Optional[List[float]] = None
    keywords: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    relevance_score: float = 0.0

@dataclass
class SearchResult:
    """Search result structure"""
    chunk: DocumentChunk
    document: DocumentMetadata
    score: float
    highlight: str
    context: str
    explanation: Optional[str] = None

class DocumentProcessor:
    """Document processing and extraction"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize NLP components
        try:
            import nltk
            nltk.download('punkt', quiet=True)
            nltk.download('stopwords', quiet=True)
            nltk.download('wordnet', quiet=True)
            self.lemmatizer = WordNetLemmatizer()
            self.stop_words = set(stopwords.words('english'))
        except Exception as e:
            self.logger.warning(f"NLTK initialization failed: {e}")
            self.lemmatizer = None
            self.stop_words = set()
    
    async def process_document(self, file_path: str, metadata: DocumentMetadata) -> Tuple[str, Dict[str, Any]]:
        """Process document and extract content"""
        try:
            content = ""
            processing_metadata = {}
            
            if metadata.doc_type == DocumentType.PDF:
                content, processing_metadata = await self._process_pdf(file_path)
            elif metadata.doc_type == DocumentType.DOCX:
                content, processing_metadata = await self._process_docx(file_path)
            elif metadata.doc_type == DocumentType.TXT:
                content, processing_metadata = await self._process_text(file_path)
            elif metadata.doc_type == DocumentType.MD:
                content, processing_metadata = await self._process_markdown(file_path)
            elif metadata.doc_type == DocumentType.HTML:
                content, processing_metadata = await self._process_html(file_path)
            elif metadata.doc_type == DocumentType.JSON:
                content, processing_metadata = await self._process_json(file_path)
            elif metadata.doc_type == DocumentType.CSV:
                content, processing_metadata = await self._process_csv(file_path)
            elif metadata.doc_type == DocumentType.XLSX:
                content, processing_metadata = await self._process_excel(file_path)
            elif metadata.doc_type == DocumentType.XML:
                content, processing_metadata = await self._process_xml(file_path)
            elif metadata.doc_type == DocumentType.YAML:
                content, processing_metadata = await self._process_yaml(file_path)
            else:
                content, processing_metadata = await self._process_text(file_path)
            
            # Clean and normalize content
            content = self._clean_content(content)
            
            # Extract additional metadata
            processing_metadata.update({
                "word_count": len(content.split()),
                "char_count": len(content),
                "processed_at": datetime.now().isoformat()
            })
            
            return content, processing_metadata
            
        except Exception as e:
            self.logger.error(f"Failed to process document {file_path}: {e}")
            raise
    
    async def _process_pdf(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process PDF document"""
        content = ""
        metadata = {"pages": 0}
        
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                metadata["pages"] = len(pdf_reader.pages)
                
                for page_num, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text()
                    content += f"\n\n--- Page {page_num + 1} ---\n\n{page_text}"
                
                # Extract PDF metadata
                if pdf_reader.metadata:
                    metadata.update({
                        "pdf_title": pdf_reader.metadata.get('/Title', ''),
                        "pdf_author": pdf_reader.metadata.get('/Author', ''),
                        "pdf_subject": pdf_reader.metadata.get('/Subject', ''),
                        "pdf_creator": pdf_reader.metadata.get('/Creator', '')
                    })
        
        except Exception as e:
            self.logger.error(f"PDF processing error: {e}")
            raise
        
        return content, metadata
    
    async def _process_docx(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process DOCX document"""
        content = ""
        metadata = {"paragraphs": 0}
        
        try:
            doc = docx.Document(file_path)
            
            # Extract core properties
            core_props = doc.core_properties
            metadata.update({
                "docx_title": core_props.title or '',
                "docx_author": core_props.author or '',
                "docx_subject": core_props.subject or '',
                "docx_created": core_props.created.isoformat() if core_props.created else None,
                "docx_modified": core_props.modified.isoformat() if core_props.modified else None
            })
            
            # Extract text content
            paragraphs = []
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    paragraphs.append(paragraph.text)
            
            content = "\n\n".join(paragraphs)
            metadata["paragraphs"] = len(paragraphs)
        
        except Exception as e:
            self.logger.error(f"DOCX processing error: {e}")
            raise
        
        return content, metadata
    
    async def _process_text(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process plain text document"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            metadata = {
                "lines": len(content.split('\n')),
                "encoding": "utf-8"
            }
            
            return content, metadata
        
        except UnicodeDecodeError:
            # Try different encodings
            for encoding in ['latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    with open(file_path, 'r', encoding=encoding) as file:
                        content = file.read()
                    
                    metadata = {
                        "lines": len(content.split('\n')),
                        "encoding": encoding
                    }
                    
                    return content, metadata
                except UnicodeDecodeError:
                    continue
            
            raise ValueError(f"Could not decode file {file_path}")
    
    async def _process_markdown(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process Markdown document"""
        content, metadata = await self._process_text(file_path)
        
        # Convert markdown to HTML then extract text
        html_content = markdown.markdown(content)
        soup = BeautifulSoup(html_content, 'html.parser')
        text_content = soup.get_text()
        
        # Extract markdown-specific metadata
        headers = re.findall(r'^#+\s+(.+)$', content, re.MULTILINE)
        metadata.update({
            "headers": headers,
            "header_count": len(headers),
            "format": "markdown"
        })
        
        return text_content, metadata
    
    async def _process_html(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process HTML document"""
        content, metadata = await self._process_text(file_path)
        
        soup = BeautifulSoup(content, 'html.parser')
        
        # Extract metadata from HTML
        title = soup.find('title')
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        
        metadata.update({
            "html_title": title.get_text() if title else '',
            "html_description": meta_desc.get('content', '') if meta_desc else '',
            "html_keywords": meta_keywords.get('content', '') if meta_keywords else '',
            "format": "html"
        })
        
        # Extract clean text
        text_content = soup.get_text(separator='\n', strip=True)
        
        return text_content, metadata
    
    async def _process_json(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process JSON document"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            
            # Convert JSON to readable text
            content = json.dumps(data, indent=2, ensure_ascii=False)
            
            metadata = {
                "format": "json",
                "keys": list(data.keys()) if isinstance(data, dict) else [],
                "structure_type": type(data).__name__
            }
            
            return content, metadata
        
        except Exception as e:
            self.logger.error(f"JSON processing error: {e}")
            raise
    
    async def _process_csv(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process CSV document"""
        try:
            df = pd.read_csv(file_path)
            
            # Convert to readable text
            content = df.to_string(index=False)
            
            metadata = {
                "format": "csv",
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": df.columns.tolist()
            }
            
            return content, metadata
        
        except Exception as e:
            self.logger.error(f"CSV processing error: {e}")
            raise
    
    async def _process_excel(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process Excel document"""
        try:
            # Read all sheets
            excel_file = pd.ExcelFile(file_path)
            content_parts = []
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                content_parts.append(f"\n\n--- Sheet: {sheet_name} ---\n\n")
                content_parts.append(df.to_string(index=False))
            
            content = "".join(content_parts)
            
            metadata = {
                "format": "excel",
                "sheets": excel_file.sheet_names,
                "sheet_count": len(excel_file.sheet_names)
            }
            
            return content, metadata
        
        except Exception as e:
            self.logger.error(f"Excel processing error: {e}")
            raise
    
    async def _process_xml(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process XML document"""
        content, metadata = await self._process_text(file_path)
        
        soup = BeautifulSoup(content, 'xml')
        text_content = soup.get_text(separator='\n', strip=True)
        
        metadata.update({
            "format": "xml",
            "root_tag": soup.find().name if soup.find() else None
        })
        
        return text_content, metadata
    
    async def _process_yaml(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Process YAML document"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
            
            # Convert YAML to readable text
            content = yaml.dump(data, default_flow_style=False, allow_unicode=True)
            
            metadata = {
                "format": "yaml",
                "keys": list(data.keys()) if isinstance(data, dict) else [],
                "structure_type": type(data).__name__
            }
            
            return content, metadata
        
        except Exception as e:
            self.logger.error(f"YAML processing error: {e}")
            raise
    
    def _clean_content(self, content: str) -> str:
        """Clean and normalize content"""
        # Remove excessive whitespace
        content = re.sub(r'\n\s*\n', '\n\n', content)
        content = re.sub(r'[ \t]+', ' ', content)
        
        # Remove control characters
        content = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', content)
        
        return content.strip()

class DocumentChunker:
    """Document chunking strategies"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Chunking parameters
        self.chunk_size = config.get("chunk_size", 1000)
        self.chunk_overlap = config.get("chunk_overlap", 200)
        self.min_chunk_size = config.get("min_chunk_size", 100)
        self.max_chunk_size = config.get("max_chunk_size", 2000)
    
    async def chunk_document(self, content: str, document_id: str, 
                           strategy: ChunkingStrategy = ChunkingStrategy.SENTENCE_BASED) -> List[DocumentChunk]:
        """Chunk document using specified strategy"""
        try:
            if strategy == ChunkingStrategy.FIXED_SIZE:
                return await self._chunk_fixed_size(content, document_id)
            elif strategy == ChunkingStrategy.SENTENCE_BASED:
                return await self._chunk_sentence_based(content, document_id)
            elif strategy == ChunkingStrategy.PARAGRAPH_BASED:
                return await self._chunk_paragraph_based(content, document_id)
            elif strategy == ChunkingStrategy.SLIDING_WINDOW:
                return await self._chunk_sliding_window(content, document_id)
            elif strategy == ChunkingStrategy.HIERARCHICAL:
                return await self._chunk_hierarchical(content, document_id)
            else:
                return await self._chunk_sentence_based(content, document_id)
        
        except Exception as e:
            self.logger.error(f"Chunking failed: {e}")
            raise
    
    async def _chunk_fixed_size(self, content: str, document_id: str) -> List[DocumentChunk]:
        """Fixed-size chunking"""
        chunks = []
        start = 0
        chunk_index = 0
        
        while start < len(content):
            end = min(start + self.chunk_size, len(content))
            
            # Adjust end to word boundary if not at document end
            if end < len(content):
                while end > start and content[end] not in ' \n\t':
                    end -= 1
            
            chunk_content = content[start:end].strip()
            
            if len(chunk_content) >= self.min_chunk_size:
                chunk = DocumentChunk(
                    id=str(uuid.uuid4()),
                    document_id=document_id,
                    content=chunk_content,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end
                )
                chunks.append(chunk)
                chunk_index += 1
            
            start = max(start + self.chunk_size - self.chunk_overlap, end)
        
        return chunks
    
    async def _chunk_sentence_based(self, content: str, document_id: str) -> List[DocumentChunk]:
        """Sentence-based chunking"""
        try:
            sentences = sent_tokenize(content)
        except:
            # Fallback to simple sentence splitting
            sentences = re.split(r'[.!?]+', content)
        
        chunks = []
        current_chunk = ""
        current_sentences = []
        chunk_index = 0
        start_char = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # Check if adding this sentence would exceed chunk size
            if len(current_chunk + sentence) > self.chunk_size and current_chunk:
                # Create chunk from current sentences
                chunk_content = current_chunk.strip()
                if len(chunk_content) >= self.min_chunk_size:
                    end_char = start_char + len(chunk_content)
                    chunk = DocumentChunk(
                        id=str(uuid.uuid4()),
                        document_id=document_id,
                        content=chunk_content,
                        chunk_index=chunk_index,
                        start_char=start_char,
                        end_char=end_char
                    )
                    chunks.append(chunk)
                    chunk_index += 1
                
                # Start new chunk with overlap
                overlap_sentences = current_sentences[-2:] if len(current_sentences) > 2 else current_sentences
                current_chunk = " ".join(overlap_sentences) + " " + sentence
                current_sentences = overlap_sentences + [sentence]
                start_char = end_char - len(" ".join(overlap_sentences))
            else:
                current_chunk += " " + sentence if current_chunk else sentence
                current_sentences.append(sentence)
        
        # Add final chunk
        if current_chunk.strip() and len(current_chunk.strip()) >= self.min_chunk_size:
            chunk = DocumentChunk(
                id=str(uuid.uuid4()),
                document_id=document_id,
                content=current_chunk.strip(),
                chunk_index=chunk_index,
                start_char=start_char,
                end_char=start_char + len(current_chunk)
            )
            chunks.append(chunk)
        
        return chunks
    
    async def _chunk_paragraph_based(self, content: str, document_id: str) -> List[DocumentChunk]:
        """Paragraph-based chunking"""
        paragraphs = content.split('\n\n')
        chunks = []
        current_chunk = ""
        chunk_index = 0
        start_char = 0
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            
            # Check if adding this paragraph would exceed chunk size
            if len(current_chunk + paragraph) > self.chunk_size and current_chunk:
                # Create chunk
                chunk_content = current_chunk.strip()
                if len(chunk_content) >= self.min_chunk_size:
                    end_char = start_char + len(chunk_content)
                    chunk = DocumentChunk(
                        id=str(uuid.uuid4()),
                        document_id=document_id,
                        content=chunk_content,
                        chunk_index=chunk_index,
                        start_char=start_char,
                        end_char=end_char
                    )
                    chunks.append(chunk)
                    chunk_index += 1
                    start_char = end_char
                
                current_chunk = paragraph
            else:
                current_chunk += "\n\n" + paragraph if current_chunk else paragraph
        
        # Add final chunk
        if current_chunk.strip() and len(current_chunk.strip()) >= self.min_chunk_size:
            chunk = DocumentChunk(
                id=str(uuid.uuid4()),
                document_id=document_id,
                content=current_chunk.strip(),
                chunk_index=chunk_index,
                start_char=start_char,
                end_char=start_char + len(current_chunk)
            )
            chunks.append(chunk)
        
        return chunks
    
    async def _chunk_sliding_window(self, content: str, document_id: str) -> List[DocumentChunk]:
        """Sliding window chunking"""
        chunks = []
        step_size = self.chunk_size - self.chunk_overlap
        chunk_index = 0
        
        for start in range(0, len(content), step_size):
            end = min(start + self.chunk_size, len(content))
            
            # Adjust to word boundary
            if end < len(content):
                while end > start and content[end] not in ' \n\t':
                    end -= 1
            
            chunk_content = content[start:end].strip()
            
            if len(chunk_content) >= self.min_chunk_size:
                chunk = DocumentChunk(
                    id=str(uuid.uuid4()),
                    document_id=document_id,
                    content=chunk_content,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end
                )
                chunks.append(chunk)
                chunk_index += 1
        
        return chunks
    
    async def _chunk_hierarchical(self, content: str, document_id: str) -> List[DocumentChunk]:
        """Hierarchical chunking (sections, subsections, paragraphs)"""
        # Simple hierarchical chunking based on headers
        sections = re.split(r'\n\s*#{1,6}\s+', content)
        chunks = []
        chunk_index = 0
        
        for section in sections:
            section = section.strip()
            if not section:
                continue
            
            if len(section) <= self.max_chunk_size:
                # Section fits in one chunk
                if len(section) >= self.min_chunk_size:
                    chunk = DocumentChunk(
                        id=str(uuid.uuid4()),
                        document_id=document_id,
                        content=section,
                        chunk_index=chunk_index,
                        start_char=0,  # Would need to calculate actual position
                        end_char=len(section)
                    )
                    chunks.append(chunk)
                    chunk_index += 1
            else:
                # Split large section using sentence-based chunking
                section_chunks = await self._chunk_sentence_based(section, document_id)
                for chunk in section_chunks:
                    chunk.chunk_index = chunk_index
                    chunks.append(chunk)
                    chunk_index += 1
        
        return chunks

class KnowledgeBase:
    """Advanced knowledge base management"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.processor = DocumentProcessor(config)
        self.chunker = DocumentChunker(config)
        
        # Storage
        self.documents: Dict[str, DocumentMetadata] = {}
        self.chunks: Dict[str, DocumentChunk] = {}
        self.document_chunks: Dict[str, List[str]] = defaultdict(list)  # doc_id -> chunk_ids
        
        # Indexing
        self.keyword_index: Dict[str, Set[str]] = defaultdict(set)  # keyword -> chunk_ids
        self.tag_index: Dict[str, Set[str]] = defaultdict(set)  # tag -> doc_ids
        
        # Configuration
        self.chunking_strategy = ChunkingStrategy(config.get("chunking_strategy", "sentence_based"))
        self.indexing_strategy = IndexingStrategy(config.get("indexing_strategy", "hybrid"))
        
        # Threading
        self.lock = threading.RLock()
        
        # Metrics
        self.metrics = {
            "documents_indexed": 0,
            "chunks_created": 0,
            "searches_performed": 0,
            "updates_processed": 0
        }
        
        self.logger.info("Knowledge Base initialized")
    
    async def add_document(self, file_path: str, metadata: Optional[DocumentMetadata] = None) -> str:
        """Add document to knowledge base"""
        try:
            # Generate document ID
            doc_id = str(uuid.uuid4())
            
            # Create metadata if not provided
            if metadata is None:
                file_path_obj = Path(file_path)
                doc_type = self._detect_document_type(file_path)
                
                metadata = DocumentMetadata(
                    id=doc_id,
                    title=file_path_obj.stem,
                    source=file_path,
                    doc_type=doc_type,
                    file_path=file_path,
                    size_bytes=file_path_obj.stat().st_size if file_path_obj.exists() else 0
                )
            else:
                metadata.id = doc_id
            
            # Calculate checksum
            metadata.checksum = await self._calculate_checksum(file_path)
            
            # Process document
            content, processing_metadata = await self.processor.process_document(file_path, metadata)
            metadata.custom_fields.update(processing_metadata)
            
            # Chunk document
            chunks = await self.chunker.chunk_document(content, doc_id, self.chunking_strategy)
            
            with self.lock:
                # Store document
                self.documents[doc_id] = metadata
                
                # Store chunks
                chunk_ids = []
                for chunk in chunks:
                    self.chunks[chunk.id] = chunk
                    chunk_ids.append(chunk.id)
                    
                    # Index chunk keywords
                    await self._index_chunk_keywords(chunk)
                
                self.document_chunks[doc_id] = chunk_ids
                
                # Index document tags
                for tag in metadata.tags:
                    self.tag_index[tag].add(doc_id)
                
                # Update metrics
                self.metrics["documents_indexed"] += 1
                self.metrics["chunks_created"] += len(chunks)
            
            self.logger.info(f"Document {doc_id} added with {len(chunks)} chunks")
            return doc_id
            
        except Exception as e:
            self.logger.error(f"Failed to add document {file_path}: {e}")
            raise
    
    async def search(self, query: str, filters: Optional[Dict[str, Any]] = None, 
                   limit: int = 10) -> List[SearchResult]:
        """Search knowledge base"""
        try:
            with self.lock:
                # Get candidate chunks based on keyword matching
                candidate_chunks = await self._get_candidate_chunks(query, filters)
                
                # Score and rank chunks
                scored_chunks = await self._score_chunks(query, candidate_chunks)
                
                # Sort by score and limit results
                scored_chunks.sort(key=lambda x: x[1], reverse=True)
                top_chunks = scored_chunks[:limit]
                
                # Create search results
                results = []
                for chunk_id, score in top_chunks:
                    chunk = self.chunks[chunk_id]
                    document = self.documents[chunk.document_id]
                    
                    # Generate highlight and context
                    highlight = self._generate_highlight(chunk.content, query)
                    context = self._generate_context(chunk, query)
                    
                    result = SearchResult(
                        chunk=chunk,
                        document=document,
                        score=score,
                        highlight=highlight,
                        context=context
                    )
                    results.append(result)
                
                # Update metrics
                self.metrics["searches_performed"] += 1
                
                return results
        
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            raise
    
    async def update_document(self, doc_id: str, file_path: str) -> bool:
        """Update existing document"""
        try:
            if doc_id not in self.documents:
                return False
            
            # Check if document has changed
            new_checksum = await self._calculate_checksum(file_path)
            old_metadata = self.documents[doc_id]
            
            if old_metadata.checksum == new_checksum:
                self.logger.info(f"Document {doc_id} unchanged, skipping update")
                return True
            
            # Remove old chunks
            await self.remove_document(doc_id)
            
            # Re-add document with same ID
            old_metadata.updated_at = datetime.now()
            old_metadata.version += 1
            old_metadata.checksum = new_checksum
            
            await self.add_document(file_path, old_metadata)
            
            # Update metrics
            self.metrics["updates_processed"] += 1
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update document {doc_id}: {e}")
            return False
    
    async def remove_document(self, doc_id: str) -> bool:
        """Remove document from knowledge base"""
        try:
            with self.lock:
                if doc_id not in self.documents:
                    return False
                
                # Remove chunks
                chunk_ids = self.document_chunks.get(doc_id, [])
                for chunk_id in chunk_ids:
                    if chunk_id in self.chunks:
                        chunk = self.chunks[chunk_id]
                        # Remove from keyword index
                        for keyword in chunk.keywords:
                            self.keyword_index[keyword].discard(chunk_id)
                        del self.chunks[chunk_id]
                
                # Remove from document chunks mapping
                if doc_id in self.document_chunks:
                    del self.document_chunks[doc_id]
                
                # Remove from tag index
                document = self.documents[doc_id]
                for tag in document.tags:
                    self.tag_index[tag].discard(doc_id)
                
                # Remove document
                del self.documents[doc_id]
                
                return True
        
        except Exception as e:
            self.logger.error(f"Failed to remove document {doc_id}: {e}")
            return False
    
    def get_document(self, doc_id: str) -> Optional[DocumentMetadata]:
        """Get document metadata"""
        return self.documents.get(doc_id)
    
    def get_document_chunks(self, doc_id: str) -> List[DocumentChunk]:
        """Get all chunks for a document"""
        chunk_ids = self.document_chunks.get(doc_id, [])
        return [self.chunks[chunk_id] for chunk_id in chunk_ids if chunk_id in self.chunks]
    
    def list_documents(self, filters: Optional[Dict[str, Any]] = None) -> List[DocumentMetadata]:
        """List documents with optional filters"""
        documents = list(self.documents.values())
        
        if filters:
            # Apply filters
            if 'doc_type' in filters:
                documents = [doc for doc in documents if doc.doc_type == filters['doc_type']]
            
            if 'tags' in filters:
                required_tags = set(filters['tags'])
                documents = [doc for doc in documents if required_tags.issubset(doc.tags)]
            
            if 'author' in filters:
                documents = [doc for doc in documents if doc.author == filters['author']]
        
        return documents
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get knowledge base statistics"""
        with self.lock:
            doc_types = defaultdict(int)
            total_size = 0
            
            for doc in self.documents.values():
                doc_types[doc.doc_type.value] += 1
                total_size += doc.size_bytes
            
            return {
                "total_documents": len(self.documents),
                "total_chunks": len(self.chunks),
                "total_size_bytes": total_size,
                "document_types": dict(doc_types),
                "unique_keywords": len(self.keyword_index),
                "unique_tags": len(self.tag_index),
                **self.metrics
            }
    
    def _detect_document_type(self, file_path: str) -> DocumentType:
        """Detect document type from file extension"""
        file_path_obj = Path(file_path)
        extension = file_path_obj.suffix.lower()
        
        type_mapping = {
            '.pdf': DocumentType.PDF,
            '.docx': DocumentType.DOCX,
            '.doc': DocumentType.DOCX,
            '.txt': DocumentType.TXT,
            '.md': DocumentType.MD,
            '.markdown': DocumentType.MD,
            '.html': DocumentType.HTML,
            '.htm': DocumentType.HTML,
            '.json': DocumentType.JSON,
            '.csv': DocumentType.CSV,
            '.xlsx': DocumentType.XLSX,
            '.xls': DocumentType.XLSX,
            '.xml': DocumentType.XML,
            '.yaml': DocumentType.YAML,
            '.yml': DocumentType.YAML,
            '.py': DocumentType.CODE,
            '.js': DocumentType.CODE,
            '.java': DocumentType.CODE,
            '.cpp': DocumentType.CODE,
            '.c': DocumentType.CODE
        }
        
        return type_mapping.get(extension, DocumentType.TXT)
    
    async def _calculate_checksum(self, file_path: str) -> str:
        """Calculate file checksum"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            self.logger.error(f"Failed to calculate checksum for {file_path}: {e}")
            return ""
    
    async def _index_chunk_keywords(self, chunk: DocumentChunk) -> None:
        """Extract and index keywords from chunk"""
        # Simple keyword extraction (in production, would use NLP)
        words = re.findall(r'\b\w+\b', chunk.content.lower())
        
        # Filter out stop words and short words
        keywords = set()
        for word in words:
            if len(word) > 2 and word not in {'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}:
                keywords.add(word)
        
        chunk.keywords = keywords
        
        # Add to keyword index
        for keyword in keywords:
            self.keyword_index[keyword].add(chunk.id)
    
    async def _get_candidate_chunks(self, query: str, filters: Optional[Dict[str, Any]]) -> Set[str]:
        """Get candidate chunks for search"""
        query_words = set(re.findall(r'\b\w+\b', query.lower()))
        candidate_chunks = set()
        
        # Find chunks with matching keywords
        for word in query_words:
            if word in self.keyword_index:
                candidate_chunks.update(self.keyword_index[word])
        
        # Apply filters
        if filters:
            filtered_chunks = set()
            
            for chunk_id in candidate_chunks:
                chunk = self.chunks[chunk_id]
                document = self.documents[chunk.document_id]
                
                # Check document type filter
                if 'doc_type' in filters and document.doc_type != filters['doc_type']:
                    continue
                
                # Check tag filter
                if 'tags' in filters:
                    required_tags = set(filters['tags'])
                    if not required_tags.issubset(document.tags):
                        continue
                
                filtered_chunks.add(chunk_id)
            
            candidate_chunks = filtered_chunks
        
        return candidate_chunks
    
    async def _score_chunks(self, query: str, candidate_chunks: Set[str]) -> List[Tuple[str, float]]:
        """Score candidate chunks"""
        query_words = set(re.findall(r'\b\w+\b', query.lower()))
        scored_chunks = []
        
        for chunk_id in candidate_chunks:
            chunk = self.chunks[chunk_id]
            
            # Calculate keyword overlap score
            chunk_words = set(re.findall(r'\b\w+\b', chunk.content.lower()))
            overlap = len(query_words.intersection(chunk_words))
            keyword_score = overlap / len(query_words) if query_words else 0
            
            # Calculate position score (earlier chunks get higher score)
            position_score = 1.0 / (chunk.chunk_index + 1)
            
            # Calculate length score (prefer medium-length chunks)
            length_score = min(1.0, len(chunk.content) / 1000)
            
            # Combine scores
            total_score = keyword_score * 0.7 + position_score * 0.2 + length_score * 0.1
            
            scored_chunks.append((chunk_id, total_score))
        
        return scored_chunks
    
    def _generate_highlight(self, content: str, query: str) -> str:
        """Generate highlighted snippet"""
        query_words = re.findall(r'\b\w+\b', query.lower())
        
        # Find best sentence containing query words
        sentences = sent_tokenize(content) if sent_tokenize else content.split('.')
        
        best_sentence = ""
        max_matches = 0
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            matches = sum(1 for word in query_words if word in sentence_lower)
            
            if matches > max_matches:
                max_matches = matches
                best_sentence = sentence.strip()
        
        # Highlight query words (simple version)
        highlighted = best_sentence
        for word in query_words:
            pattern = re.compile(re.escape(word), re.IGNORECASE)
            highlighted = pattern.sub(f"**{word}**", highlighted)
        
        return highlighted[:200] + "..." if len(highlighted) > 200 else highlighted
    
    def _generate_context(self, chunk: DocumentChunk, query: str) -> str:
        """Generate context around the chunk"""
        # Simple context generation
        context_parts = []
        
        # Add document title
        document = self.documents[chunk.document_id]
        context_parts.append(f"Document: {document.title}")
        
        # Add chunk position
        if chunk.chunk_index > 0:
            context_parts.append(f"Section {chunk.chunk_index + 1}")
        
        # Add content preview
        preview = chunk.content[:100] + "..." if len(chunk.content) > 100 else chunk.content
        context_parts.append(preview)
        
        return " | ".join(context_parts)