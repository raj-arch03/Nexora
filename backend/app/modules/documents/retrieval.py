"""Vector, BM25 lexical, and RRF (k=60) hybrid retrieval over indexed documents (AI03b)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem, build_evidence
from app.config.settings import get_settings
from app.modules.documents import repository as repo
from app.modules.documents.chunker import tokenize_for_rag
from app.modules.documents.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.finance_reporting import resolve_workspace

RetrievalMode = Literal["hybrid", "vector", "lexical"]


@dataclass(frozen=True)
class DocumentSearchHit:
    chunk_ref: str
    doc_code: str
    title: str
    doc_type: str
    version: str
    source_filename: str
    page_number: int | None
    locator: str
    passage: str
    retrieval_method: RetrievalMode
    rrf_score: float | None
    vector_score: float | None
    bm25_score: float | None
    vector_rank: int | None
    lexical_rank: int | None


@dataclass(frozen=True)
class DocumentSearchResponse:
    query: str
    mode: RetrievalMode
    top_k: int
    rrf_k: int
    latency_ms: int
    hits: list[DocumentSearchHit]


def _lexical_rank(
    chunks: list[repo.ChunkWithDocument], query: str, limit: int
) -> list[tuple[repo.ChunkWithDocument, float]]:
    if not chunks:
        return []
    query_tokens = tokenize_for_rag(query)
    if not query_tokens:
        return []

    tokenized_docs = [tokenize_for_rag(c.content) for c in chunks]
    bm25 = BM25Okapi(tokenized_docs)
    raw_scores = bm25.get_scores(query_tokens)

    query_set = set(query_tokens)
    scored: list[tuple[repo.ChunkWithDocument, float]] = []
    for chunk, doc_tokens, bm25_val in zip(chunks, tokenized_docs, raw_scores, strict=True):
        overlap = len(query_set.intersection(doc_tokens))
        if overlap == 0:
            continue
        # Ensure exact identifier/token hits on small corpora stay positively scored.
        score = max(float(bm25_val), 0.0) + 0.01 * overlap
        scored.append((chunk, score))

    scored.sort(key=lambda pair: (-pair[1], pair[0].chunk_ref))
    return scored[:limit]


def search_documents(
    session: Session,
    *,
    query: str,
    mode: RetrievalMode = "hybrid",
    top_k: int | None = None,
    doc_type: str | None = None,
    doc_code: str | None = None,
    provider: EmbeddingProvider | None = None,
) -> DocumentSearchResponse:
    settings = get_settings()
    k = top_k if top_k is not None else settings.rag_top_k
    rrf_k = settings.rrf_k
    org = resolve_workspace(session)
    t0 = time.monotonic()

    candidate_limit = max(k * 3, 12)
    vector_ranked: list[repo.ChunkWithDocument] = []
    if mode in ("hybrid", "vector"):
        active_provider = provider or get_embedding_provider()
        embed_res = active_provider.embed_texts([query])
        query_vec = embed_res.vectors[0]
        vector_ranked = repo.search_chunks_by_vector(
            session,
            organisation_id=org.id,
            query_vector=query_vec,
            model_name=active_provider.model_name,
            limit=candidate_limit,
            doc_type=doc_type,
            doc_code=doc_code,
        )

    lexical_ranked: list[tuple[repo.ChunkWithDocument, float]] = []
    if mode in ("hybrid", "lexical"):
        all_chunks = repo.load_indexed_chunks(
            session,
            organisation_id=org.id,
            doc_type=doc_type,
            doc_code=doc_code,
        )
        lexical_ranked = _lexical_rank(all_chunks, query, candidate_limit)

    if mode == "vector":
        hits = [
            DocumentSearchHit(
                chunk_ref=c.chunk_ref,
                doc_code=c.doc_code,
                title=c.title,
                doc_type=c.doc_type,
                version=c.version,
                source_filename=c.source_filename,
                page_number=c.page_number,
                locator=c.locator,
                passage=c.content,
                retrieval_method="vector",
                rrf_score=None,
                vector_score=round(c.vector_score or 0.0, 6),
                bm25_score=None,
                vector_rank=idx,
                lexical_rank=None,
            )
            for idx, c in enumerate(vector_ranked[:k], start=1)
        ]
        return DocumentSearchResponse(
            query=query,
            mode=mode,
            top_k=k,
            rrf_k=rrf_k,
            latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
            hits=hits,
        )

    if mode == "lexical":
        hits = [
            DocumentSearchHit(
                chunk_ref=c.chunk_ref,
                doc_code=c.doc_code,
                title=c.title,
                doc_type=c.doc_type,
                version=c.version,
                source_filename=c.source_filename,
                page_number=c.page_number,
                locator=c.locator,
                passage=c.content,
                retrieval_method="lexical",
                rrf_score=None,
                vector_score=None,
                bm25_score=round(score, 6),
                vector_rank=None,
                lexical_rank=idx,
            )
            for idx, (c, score) in enumerate(lexical_ranked[:k], start=1)
        ]
        return DocumentSearchResponse(
            query=query,
            mode=mode,
            top_k=k,
            rrf_k=rrf_k,
            latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
            hits=hits,
        )

    # Hybrid RRF (k=60)
    by_ref: dict[str, repo.ChunkWithDocument] = {}
    vec_ranks: dict[str, tuple[int, float]] = {}
    lex_ranks: dict[str, tuple[int, float]] = {}

    for rank, chunk in enumerate(vector_ranked, start=1):
        by_ref[chunk.chunk_ref] = chunk
        vec_ranks[chunk.chunk_ref] = (rank, chunk.vector_score or 0.0)

    for rank, (chunk, bm25_score) in enumerate(lexical_ranked, start=1):
        by_ref.setdefault(chunk.chunk_ref, chunk)
        lex_ranks[chunk.chunk_ref] = (rank, bm25_score)

    rrf_scored: list[tuple[str, float]] = []
    for ref in by_ref:
        rrf = 0.0
        if ref in vec_ranks:
            rrf += 1.0 / (rrf_k + vec_ranks[ref][0])
        if ref in lex_ranks:
            rrf += 1.0 / (rrf_k + lex_ranks[ref][0])
        rrf_scored.append((ref, rrf))

    rrf_scored.sort(key=lambda item: (-item[1], item[0]))

    hits = []
    for ref, rrf in rrf_scored[:k]:
        c = by_ref[ref]
        v_rank, v_score = vec_ranks.get(ref, (None, None))
        l_rank, l_score = lex_ranks.get(ref, (None, None))
        hits.append(
            DocumentSearchHit(
                chunk_ref=c.chunk_ref,
                doc_code=c.doc_code,
                title=c.title,
                doc_type=c.doc_type,
                version=c.version,
                source_filename=c.source_filename,
                page_number=c.page_number,
                locator=c.locator,
                passage=c.content,
                retrieval_method="hybrid",
                rrf_score=round(rrf, 6),
                vector_score=round(v_score, 6) if v_score is not None else None,
                bm25_score=round(l_score, 6) if l_score is not None else None,
                vector_rank=v_rank,
                lexical_rank=l_rank,
            )
        )

    return DocumentSearchResponse(
        query=query,
        mode="hybrid",
        top_k=k,
        rrf_k=rrf_k,
        latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
        hits=hits,
    )


def search_documents_as_evidence(
    session: Session,
    *,
    query: str,
    mode: RetrievalMode = "hybrid",
    top_k: int | None = None,
    doc_type: str | None = None,
    doc_code: str | None = None,
    provider: EmbeddingProvider | None = None,
) -> list[EvidenceItem]:
    resp = search_documents(
        session,
        query=query,
        mode=mode,
        top_k=top_k,
        doc_type=doc_type,
        doc_code=doc_code,
        provider=provider,
    )
    items: list[EvidenceItem] = []
    for hit in resp.hits:
        items.append(
            build_evidence(
                source_module="documents",
                evidence_kind="document_passage",
                source_ref=hit.chunk_ref,
                units="document_passage",
                currency=None,
                data_status="ok",
                definition_version="bluebird-docs-v1.0.0",
                navigation_url=f"/nexora-ai?doc={hit.doc_code}",
                facts={
                    "doc_code": hit.doc_code,
                    "title": hit.title,
                    "doc_type": hit.doc_type,
                    "version": hit.version,
                    "source_filename": hit.source_filename,
                    "page_number": hit.page_number,
                    "locator": hit.locator,
                    "passage": hit.passage,
                    "retrieval_method": hit.retrieval_method,
                    "rrf_score": hit.rrf_score,
                    "vector_score": hit.vector_score,
                    "bm25_score": hit.bm25_score,
                },
                limitations=[
                    "Retrieved from synthetic Bluebird Stationers corpus (bluebird-docs-v1.0.0)."
                ],
            )
        )
    return items
