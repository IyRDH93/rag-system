from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class DataType(str, Enum):
    structured = "structured"
    semi_structured = "semi-structured"
    unstructured = "unstructured"


class DocumentStatus(str, Enum):
    processing = "processing"
    ready = "ready"
    error = "error"


class DocumentInfo(BaseModel):
    id: str
    filename: str
    file_type: str
    data_type: DataType
    chunk_count: int
    status: DocumentStatus
    uploaded_at: str
    size_bytes: int
    collection_name: str


class DocumentUploadResponse(BaseModel):
    success: bool
    document_id: str
    filename: str
    chunk_count: int
    data_type: DataType
    message: str


class FolderProcessRequest(BaseModel):
    folder_path: str
    collection_name: Optional[str] = None
    recursive: bool = True


class FolderProcessResponse(BaseModel):
    success: bool
    processed_count: int
    failed_count: int
    message: str
    details: List[Dict[str, Any]] = []


class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]
    total: int


class ChatRequest(BaseModel):
    question: str
    collection_name: Optional[str] = None  # None = search all
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2048
    top_k_docs: int = 10


class SourceChunk(BaseModel):
    content: str
    source: str
    score: float
    metadata: Dict[str, Any] = {}


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceChunk]
    model_used: str
    collection_searched: str
    tokens_used: Optional[int] = None


class ModelInfo(BaseModel):
    name: str
    size: Optional[str] = None
    modified_at: Optional[str] = None
    digest: Optional[str] = None
    is_available: bool = True


class SettingsResponse(BaseModel):
    current_model: str
    available_models: List[ModelInfo]
    ollama_connected: bool
    chunk_size: int
    chunk_overlap: int
    max_context_docs: int


class StatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    collections: List[Dict[str, Any]]
    storage_size_mb: float
