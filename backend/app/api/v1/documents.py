"""FastAPI endpoints for AI03b Document Corpus ingestion, listing, and hybrid search."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.modules.documents.retrieval import search_documents
from app.modules.documents.service import (
    get_workspace_document_detail,
    ingest_corpus,
    list_workspace_documents,
)
from app.schemas.documents import (
    DocumentChunkItem,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSearchHitItem,
    DocumentSearchRequest,
    DocumentSearchResponseSchema,
    DocumentSummary,
    IngestCorpusRequest,
    IngestCorpusResponse,
    IngestItemSummary,
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _to_summary(doc: object) -> DocumentSummary:
    from app.models.documents import Document

    assert isinstance(doc, Document)
    return DocumentSummary(
        id=str(doc.id),
        doc_code=doc.doc_code,
        title=doc.title,
        doc_type=doc.doc_type,
        version=doc.version,
        effective_date=doc.effective_date,
        source_filename=doc.source_filename,
        mime_type=doc.mime_type,
        sha256=doc.sha256,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        index_status=doc.index_status,
        error_message=doc.error_message,
        is_synthetic=doc.is_synthetic,
        ingested_at=doc.ingested_at,
    )


@router.get("", response_model=DocumentListResponse)
def get_documents(
    session: Annotated[Session, Depends(get_db)],
    doc_type: str | None = Query(default=None),
) -> DocumentListResponse:
    docs = list_workspace_documents(session, doc_type=doc_type)
    indexed = sum(1 for d in docs if d.index_status == "indexed")
    return DocumentListResponse(
        items=[_to_summary(d) for d in docs],
        total=len(docs),
        indexed_count=indexed,
    )


@router.get("/{identifier}", response_model=DocumentDetailResponse)
def get_document_detail(
    identifier: str,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentDetailResponse:
    doc, chunks = get_workspace_document_detail(session, identifier=identifier)
    return DocumentDetailResponse(
        document=_to_summary(doc),
        chunks=[
            DocumentChunkItem(
                chunk_index=c.chunk_index,
                chunk_ref=c.chunk_ref,
                page_number=c.page_number,
                locator=c.locator,
                content=c.content,
                token_count=c.token_count,
            )
            for c in chunks
        ],
    )


@router.post("/ingest", response_model=IngestCorpusResponse)
def trigger_corpus_ingest(
    session: Annotated[Session, Depends(get_db)],
    req: IngestCorpusRequest | None = None,
) -> IngestCorpusResponse:
    force = req.force if req is not None else False
    result = ingest_corpus(session, force=force)
    return IngestCorpusResponse(
        corpus_version=result.corpus_version,
        embedding_model=result.embedding_model,
        embedding_dim=result.embedding_dim,
        total_documents=result.total_documents,
        indexed_count=result.indexed_count,
        skipped_count=result.skipped_count,
        failed_count=result.failed_count,
        total_chunks=result.total_chunks,
        latency_ms=result.latency_ms,
        items=[
            IngestItemSummary(
                doc_code=item.doc_code,
                filename=item.filename,
                action=item.action,
                index_status=item.index_status,
                page_count=item.page_count,
                chunk_count=item.chunk_count,
                error_message=item.error_message,
            )
            for item in result.items
        ],
    )


@router.post("/search", response_model=DocumentSearchResponseSchema)
def search_document_corpus(
    req: DocumentSearchRequest,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentSearchResponseSchema:
    resp = search_documents(
        session,
        query=req.query,
        mode=req.mode,
        top_k=req.top_k,
        doc_type=req.doc_type,
        doc_code=req.doc_code,
    )
    return DocumentSearchResponseSchema(
        query=resp.query,
        mode=resp.mode,
        top_k=resp.top_k,
        rrf_k=resp.rrf_k,
        latency_ms=resp.latency_ms,
        hits=[
            DocumentSearchHitItem(
                chunk_ref=h.chunk_ref,
                doc_code=h.doc_code,
                title=h.title,
                doc_type=h.doc_type,
                version=h.version,
                source_filename=h.source_filename,
                page_number=h.page_number,
                locator=h.locator,
                passage=h.passage,
                retrieval_method=h.retrieval_method,
                rrf_score=h.rrf_score,
                vector_score=h.vector_score,
                bm25_score=h.bm25_score,
                vector_rank=h.vector_rank,
                lexical_rank=h.lexical_rank,
            )
            for h in resp.hits
        ],
    )
