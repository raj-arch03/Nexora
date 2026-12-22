"""Pydantic v2 schemas for AI03b Document Corpus and Hybrid RAG endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DocumentSummary(BaseModel):
    id: str
    doc_code: str
    title: str
    doc_type: str
    version: str
    effective_date: date | None = None
    source_filename: str
    mime_type: str
    sha256: str
    page_count: int
    chunk_count: int
    index_status: str
    error_message: str | None = None
    is_synthetic: bool
    ingested_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentSummary]
    total: int
    indexed_count: int
    corpus_version: str = "bluebird-docs-v1.0.0"


class DocumentChunkItem(BaseModel):
    chunk_index: int
    chunk_ref: str
    page_number: int | None = None
    locator: str
    content: str
    token_count: int


class DocumentDetailResponse(BaseModel):
    document: DocumentSummary
    chunks: list[DocumentChunkItem]


class IngestCorpusRequest(BaseModel):
    force: bool = False


class IngestItemSummary(BaseModel):
    doc_code: str
    filename: str
    action: str
    index_status: str
    page_count: int
    chunk_count: int
    error_message: str | None = None


class IngestCorpusResponse(BaseModel):
    corpus_version: str
    embedding_model: str
    embedding_dim: int
    total_documents: int
    indexed_count: int
    skipped_count: int
    failed_count: int
    total_chunks: int
    latency_ms: int
    items: list[IngestItemSummary]


class DocumentSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    mode: Literal["hybrid", "vector", "lexical"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)
    doc_type: str | None = None
    doc_code: str | None = None

    @field_validator("query")
    @classmethod
    def _strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be blank.")
        return cleaned


class DocumentSearchHitItem(BaseModel):
    chunk_ref: str
    doc_code: str
    title: str
    doc_type: str
    version: str
    source_filename: str
    page_number: int | None = None
    locator: str
    passage: str
    retrieval_method: Literal["hybrid", "vector", "lexical"]
    rrf_score: float | None = None
    vector_score: float | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    lexical_rank: int | None = None


class DocumentSearchResponseSchema(BaseModel):
    query: str
    mode: Literal["hybrid", "vector", "lexical"]
    top_k: int
    rrf_k: int
    latency_ms: int
    hits: list[DocumentSearchHitItem]
