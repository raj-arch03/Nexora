"""Document ingestion, idempotent re-indexing, and metadata listing services (AI03b)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.exceptions import NotFoundError, ValidationFailedError
from app.models.documents import Document, DocumentChunk
from app.modules.documents import repository as repo
from app.modules.documents.chunker import (
    DEFAULT_OVERLAP_TOKENS,
    DEFAULT_TARGET_TOKENS,
    chunk_pages,
)
from app.modules.documents.embeddings import (
    EmbeddingProvider,
    get_embedding_provider,
)
from app.modules.documents.extractor import extract_document
from app.services.finance_reporting import resolve_workspace


@dataclass(frozen=True)
class IngestItemResult:
    doc_code: str
    filename: str
    action: str  # indexed | skipped_unchanged | empty | unsupported | scanned_no_text | error
    index_status: str
    page_count: int
    chunk_count: int
    error_message: str | None = None


@dataclass(frozen=True)
class IngestCorpusResult:
    corpus_version: str
    embedding_model: str
    embedding_dim: int
    total_documents: int
    indexed_count: int
    skipped_count: int
    failed_count: int
    total_chunks: int
    latency_ms: int
    items: list[IngestItemResult]


def resolve_corpus_dir() -> Path:
    raw = get_settings().documents_corpus_dir
    candidate = Path(raw)
    if candidate.is_absolute():
        return candidate
    # Resolve relative to repo root when running locally or /workspace in Docker.
    for base in (Path.cwd(), Path.cwd().parent, Path("/workspace")):
        resolved = base / candidate
        if resolved.exists():
            return resolved
    return candidate


def ingest_single_document(
    session: Session,
    *,
    file_path: Path,
    doc_code: str,
    title: str,
    doc_type: str,
    version: str = "1.0",
    effective_date: date | None = None,
    is_synthetic: bool = True,
    provider: EmbeddingProvider | None = None,
    target_tokens: int = DEFAULT_TARGET_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    force: bool = False,
) -> IngestItemResult:
    org = resolve_workspace(session)
    active_provider = provider or get_embedding_provider()

    extraction = extract_document(file_path)
    chunking_cfg = {
        "target_tokens": target_tokens,
        "overlap_tokens": overlap_tokens,
        "tokenizer": "identifier_preserving_regex_v1",
    }

    if extraction.status != "ok":
        repo.upsert_document_record(
            session,
            organisation_id=org.id,
            doc_code=doc_code,
            title=title,
            doc_type=doc_type,
            version=version,
            effective_date=effective_date,
            source_filename=file_path.name,
            mime_type=extraction.mime_type,
            sha256=extraction.sha256,
            page_count=extraction.page_count,
            chunk_count=0,
            index_status="failed" if extraction.status == "error" else extraction.status,
            error_message=extraction.error_message,
            is_synthetic=is_synthetic,
            chunking_config=chunking_cfg,
            metadata_json={"synthetic": is_synthetic},
        )
        session.commit()
        return IngestItemResult(
            doc_code=doc_code,
            filename=file_path.name,
            action=extraction.status,
            index_status="failed" if extraction.status == "error" else extraction.status,
            page_count=extraction.page_count,
            chunk_count=0,
            error_message=extraction.error_message,
        )

    existing = repo.get_document_by_code(
        session, organisation_id=org.id, doc_code=doc_code
    )
    if (
        not force
        and existing is not None
        and existing.index_status == "indexed"
        and existing.sha256 == extraction.sha256
        and existing.version == version
        and repo.count_embeddings_for_document(
            session, document_id=existing.id, model_name=active_provider.model_name
        )
        == existing.chunk_count
        and existing.chunk_count > 0
    ):
        return IngestItemResult(
            doc_code=doc_code,
            filename=file_path.name,
            action="skipped_unchanged",
            index_status=existing.index_status,
            page_count=existing.page_count,
            chunk_count=existing.chunk_count,
        )

    drafts = chunk_pages(
        doc_code=doc_code,
        pages=extraction.pages,
        target_tokens=target_tokens,
        overlap_tokens=overlap_tokens,
    )
    if not drafts:
        repo.upsert_document_record(
            session,
            organisation_id=org.id,
            doc_code=doc_code,
            title=title,
            doc_type=doc_type,
            version=version,
            effective_date=effective_date,
            source_filename=file_path.name,
            mime_type=extraction.mime_type,
            sha256=extraction.sha256,
            page_count=extraction.page_count,
            chunk_count=0,
            index_status="empty",
            error_message="No non-empty chunks produced.",
            is_synthetic=is_synthetic,
            chunking_config=chunking_cfg,
            metadata_json={"synthetic": is_synthetic},
        )
        session.commit()
        return IngestItemResult(
            doc_code=doc_code,
            filename=file_path.name,
            action="empty",
            index_status="empty",
            page_count=extraction.page_count,
            chunk_count=0,
            error_message="No non-empty chunks produced.",
        )

    embed_result = active_provider.embed_texts([d.content for d in drafts])

    doc = repo.upsert_document_record(
        session,
        organisation_id=org.id,
        doc_code=doc_code,
        title=title,
        doc_type=doc_type,
        version=version,
        effective_date=effective_date,
        source_filename=file_path.name,
        mime_type=extraction.mime_type,
        sha256=extraction.sha256,
        page_count=extraction.page_count,
        chunk_count=len(drafts),
        index_status="indexed",
        error_message=None,
        is_synthetic=is_synthetic,
        chunking_config=chunking_cfg,
        metadata_json={"synthetic": is_synthetic, "embed_latency_ms": embed_result.latency_ms},
    )

    chunk_rows = [
        {
            "chunk_index": d.chunk_index,
            "chunk_ref": d.chunk_ref,
            "page_number": d.page_number,
            "locator": d.locator,
            "content": d.content,
            "token_count": d.token_count,
            "char_start": d.char_start,
            "char_end": d.char_end,
            "content_sha256": d.content_sha256,
        }
        for d in drafts
    ]
    repo.replace_chunks_and_embeddings(
        session,
        organisation_id=org.id,
        document_id=doc.id,
        chunk_rows=chunk_rows,
        vectors=embed_result.vectors,
        model_name=embed_result.model_name,
        model_version=embed_result.model_version,
        dimensions=embed_result.dimensions,
    )
    session.commit()

    return IngestItemResult(
        doc_code=doc_code,
        filename=file_path.name,
        action="indexed",
        index_status="indexed",
        page_count=extraction.page_count,
        chunk_count=len(drafts),
    )


def ingest_corpus(
    session: Session,
    *,
    corpus_dir: Path | None = None,
    provider: EmbeddingProvider | None = None,
    force: bool = False,
) -> IngestCorpusResult:
    target_dir = corpus_dir or resolve_corpus_dir()
    manifest_path = target_dir / "manifest.json"
    if not manifest_path.exists():
        raise ValidationFailedError(
            f"Corpus manifest not found at {manifest_path}",
            details={"manifest_path": str(manifest_path)},
        )

    manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("documents", [])
    active_provider = provider or get_embedding_provider()

    import time

    t0 = time.monotonic()
    items: list[IngestItemResult] = []
    indexed_count = 0
    skipped_count = 0
    failed_count = 0
    total_chunks = 0

    for entry in entries:
        eff_raw = entry.get("effective_date")
        eff_date = date.fromisoformat(eff_raw) if isinstance(eff_raw, str) and eff_raw else None
        res = ingest_single_document(
            session,
            file_path=target_dir / str(entry["filename"]),
            doc_code=str(entry["doc_code"]),
            title=str(entry["title"]),
            doc_type=str(entry["doc_type"]),
            version=str(entry.get("version", "1.0")),
            effective_date=eff_date,
            is_synthetic=bool(manifest.get("synthetic_only", True)),
            provider=active_provider,
            force=force,
        )
        items.append(res)
        total_chunks += res.chunk_count
        if res.action == "indexed":
            indexed_count += 1
        elif res.action == "skipped_unchanged":
            skipped_count += 1
        else:
            failed_count += 1

    return IngestCorpusResult(
        corpus_version=str(manifest.get("corpus_version", "unknown")),
        embedding_model=active_provider.model_name,
        embedding_dim=active_provider.expected_dim,
        total_documents=len(items),
        indexed_count=indexed_count,
        skipped_count=skipped_count,
        failed_count=failed_count,
        total_chunks=total_chunks,
        latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
        items=items,
    )


def list_workspace_documents(
    session: Session, *, doc_type: str | None = None
) -> list[Document]:
    org = resolve_workspace(session)
    return repo.list_documents(session, organisation_id=org.id, doc_type=doc_type)


def get_workspace_document_detail(
    session: Session, *, identifier: str
) -> tuple[Document, list[DocumentChunk]]:
    org = resolve_workspace(session)
    doc = repo.get_document_by_id_or_code(
        session, organisation_id=org.id, identifier=identifier
    )
    if doc is None:
        raise NotFoundError(
            f"Document '{identifier}' was not found.",
            details={"identifier": identifier},
        )
    chunks = repo.list_document_chunks(
        session, organisation_id=org.id, document_id=doc.id
    )
    return doc, chunks


def get_indexed_document_count(session: Session) -> int:
    org = resolve_workspace(session)
    return repo.count_indexed_documents(session, organisation_id=org.id)
