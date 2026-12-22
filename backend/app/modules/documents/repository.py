"""SQLAlchemy repository for AI03b documents, chunks, and pgvector embeddings."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.documents import Document, DocumentChunk, DocumentEmbedding


@dataclass(frozen=True)
class ChunkWithDocument:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    doc_code: str
    title: str
    doc_type: str
    version: str
    source_filename: str
    page_number: int | None
    locator: str
    chunk_ref: str
    chunk_index: int
    content: str
    token_count: int
    vector_score: float | None = None


def get_document_by_code(
    session: Session, *, organisation_id: uuid.UUID, doc_code: str
) -> Document | None:
    stmt = select(Document).where(
        Document.organisation_id == organisation_id,
        Document.doc_code == doc_code,
    )
    return session.scalar(stmt)


def get_document_by_id_or_code(
    session: Session, *, organisation_id: uuid.UUID, identifier: str
) -> Document | None:
    try:
        parsed_uuid = uuid.UUID(identifier)
        by_id = session.scalar(
            select(Document).where(
                Document.organisation_id == organisation_id,
                Document.id == parsed_uuid,
            )
        )
        if by_id is not None:
            return by_id
    except ValueError:
        pass
    return get_document_by_code(session, organisation_id=organisation_id, doc_code=identifier)


def list_documents(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    doc_type: str | None = None,
) -> list[Document]:
    stmt = select(Document).where(Document.organisation_id == organisation_id)
    if doc_type:
        stmt = stmt.where(Document.doc_type == doc_type)
    stmt = stmt.order_by(Document.doc_code.asc())
    return list(session.scalars(stmt).all())


def count_indexed_documents(session: Session, *, organisation_id: uuid.UUID) -> int:
    stmt = select(func.count(Document.id)).where(
        Document.organisation_id == organisation_id,
        Document.index_status == "indexed",
    )
    return int(session.scalar(stmt) or 0)


def count_embeddings_for_document(
    session: Session, *, document_id: uuid.UUID, model_name: str
) -> int:
    stmt = (
        select(func.count(DocumentEmbedding.id))
        .join(DocumentChunk, DocumentChunk.id == DocumentEmbedding.chunk_id)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentEmbedding.model_name == model_name,
        )
    )
    return int(session.scalar(stmt) or 0)


def list_document_chunks(
    session: Session, *, organisation_id: uuid.UUID, document_id: uuid.UUID
) -> list[DocumentChunk]:
    stmt = (
        select(DocumentChunk)
        .where(
            DocumentChunk.organisation_id == organisation_id,
            DocumentChunk.document_id == document_id,
        )
        .order_by(DocumentChunk.chunk_index.asc())
    )
    return list(session.scalars(stmt).all())


def upsert_document_record(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    doc_code: str,
    title: str,
    doc_type: str,
    version: str,
    effective_date: date | None,
    source_filename: str,
    mime_type: str,
    sha256: str,
    page_count: int,
    chunk_count: int,
    index_status: str,
    error_message: str | None,
    is_synthetic: bool,
    chunking_config: dict[str, Any],
    metadata_json: dict[str, Any],
) -> Document:
    existing = get_document_by_code(
        session, organisation_id=organisation_id, doc_code=doc_code
    )
    if existing is None:
        doc = Document(
            organisation_id=organisation_id,
            doc_code=doc_code,
            title=title,
            doc_type=doc_type,
            version=version,
            effective_date=effective_date,
            source_filename=source_filename,
            mime_type=mime_type,
            sha256=sha256,
            page_count=page_count,
            chunk_count=chunk_count,
            index_status=index_status,
            error_message=error_message,
            is_synthetic=is_synthetic,
            chunking_config=chunking_config,
            metadata_json=metadata_json,
        )
        session.add(doc)
        session.flush()
        return doc

    existing.title = title
    existing.doc_type = doc_type
    existing.version = version
    existing.effective_date = effective_date
    existing.source_filename = source_filename
    existing.mime_type = mime_type
    existing.sha256 = sha256
    existing.page_count = page_count
    existing.chunk_count = chunk_count
    existing.index_status = index_status
    existing.error_message = error_message
    existing.is_synthetic = is_synthetic
    existing.chunking_config = chunking_config
    existing.metadata_json = metadata_json
    session.flush()
    return existing


def replace_chunks_and_embeddings(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    document_id: uuid.UUID,
    chunk_rows: list[dict[str, Any]],
    vectors: list[list[float]],
    model_name: str,
    model_version: str,
    dimensions: int,
) -> None:
    session.execute(
        delete(DocumentChunk).where(
            DocumentChunk.organisation_id == organisation_id,
            DocumentChunk.document_id == document_id,
        )
    )
    session.flush()

    for row, vec in zip(chunk_rows, vectors, strict=True):
        chunk = DocumentChunk(
            organisation_id=organisation_id,
            document_id=document_id,
            chunk_index=row["chunk_index"],
            chunk_ref=row["chunk_ref"],
            page_number=row["page_number"],
            locator=row["locator"],
            content=row["content"],
            token_count=row["token_count"],
            char_start=row["char_start"],
            char_end=row["char_end"],
            content_sha256=row["content_sha256"],
        )
        session.add(chunk)
        session.flush()
        emb = DocumentEmbedding(
            organisation_id=organisation_id,
            chunk_id=chunk.id,
            model_name=model_name,
            model_version=model_version,
            dimensions=dimensions,
            embedding=vec,
        )
        session.add(emb)
    session.flush()


def search_chunks_by_vector(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    query_vector: list[float],
    model_name: str,
    limit: int,
    doc_type: str | None = None,
    doc_code: str | None = None,
) -> list[ChunkWithDocument]:
    distance_expr = DocumentEmbedding.embedding.cosine_distance(query_vector)
    stmt = (
        select(
            DocumentChunk,
            Document,
            (1.0 - distance_expr).label("similarity"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(DocumentEmbedding, DocumentEmbedding.chunk_id == DocumentChunk.id)
        .where(
            DocumentChunk.organisation_id == organisation_id,
            Document.index_status == "indexed",
            DocumentEmbedding.model_name == model_name,
        )
    )
    if doc_type:
        stmt = stmt.where(Document.doc_type == doc_type)
    if doc_code:
        stmt = stmt.where(Document.doc_code == doc_code)

    stmt = stmt.order_by(distance_expr.asc()).limit(limit)
    rows = session.execute(stmt).all()
    results: list[ChunkWithDocument] = []
    for chunk, doc, similarity in rows:
        results.append(
            ChunkWithDocument(
                chunk_id=chunk.id,
                document_id=doc.id,
                doc_code=doc.doc_code,
                title=doc.title,
                doc_type=doc.doc_type,
                version=doc.version,
                source_filename=doc.source_filename,
                page_number=chunk.page_number,
                locator=chunk.locator,
                chunk_ref=chunk.chunk_ref,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                token_count=chunk.token_count,
                vector_score=float(similarity) if similarity is not None else 0.0,
            )
        )
    return results


def load_indexed_chunks(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    doc_type: str | None = None,
    doc_code: str | None = None,
) -> list[ChunkWithDocument]:
    stmt = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.organisation_id == organisation_id,
            Document.index_status == "indexed",
        )
    )
    if doc_type:
        stmt = stmt.where(Document.doc_type == doc_type)
    if doc_code:
        stmt = stmt.where(Document.doc_code == doc_code)

    stmt = stmt.order_by(Document.doc_code.asc(), DocumentChunk.chunk_index.asc())
    rows = session.execute(stmt).all()
    return [
        ChunkWithDocument(
            chunk_id=chunk.id,
            document_id=doc.id,
            doc_code=doc.doc_code,
            title=doc.title,
            doc_type=doc.doc_type,
            version=doc.version,
            source_filename=doc.source_filename,
            page_number=chunk.page_number,
            locator=chunk.locator,
            chunk_ref=chunk.chunk_ref,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            token_count=chunk.token_count,
        )
        for chunk, doc in rows
    ]
