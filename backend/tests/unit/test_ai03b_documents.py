"""Unit tests for AI03b document extraction, deterministic chunking, embeddings, and BM25."""

from __future__ import annotations

import uuid
from pathlib import Path

import httpx
import pytest
from reportlab.pdfgen import canvas

from app.modules.documents.chunker import chunk_pages, tokenize_for_rag
from app.modules.documents.embeddings import (
    EmbeddingUnavailableError,
    FakeEmbeddingProvider,
    OllamaEmbeddingProvider,
)
from app.modules.documents.extractor import ExtractedPage, extract_document
from app.modules.documents.repository import ChunkWithDocument
from app.modules.documents.retrieval import _lexical_rank


def test_extract_empty_and_unsupported_files(tmp_path: Path) -> None:
    empty_md = tmp_path / "empty.md"
    empty_md.write_text("   \n\t ", encoding="utf-8")
    res_empty = extract_document(empty_md)
    assert res_empty.status == "empty"

    zero_pdf = tmp_path / "zero.pdf"
    zero_pdf.write_bytes(b"")
    assert extract_document(zero_pdf).status == "empty"

    bad_ext = tmp_path / "notes.exe"
    bad_ext.write_text("binary", encoding="utf-8")
    res_bad = extract_document(bad_ext)
    assert res_bad.status == "unsupported"


def test_extract_scanned_pdf_without_text(tmp_path: Path) -> None:
    scanned_pdf = tmp_path / "scanned.pdf"
    c = canvas.Canvas(str(scanned_pdf))
    # Draw a vector rectangle with zero text layer to simulate a scanned PDF.
    c.rect(50, 700, 200, 50)
    c.showPage()
    c.save()

    res = extract_document(scanned_pdf)
    assert res.status == "scanned_no_text"
    assert res.page_count == 1
    assert res.pages == []


def test_tokenize_preserves_business_identifiers() -> None:
    tokens = tokenize_for_rag("Check BB-PEN-001, INV-2026-0311, SUP-01, and RET-2026-012 today.")
    assert "bb-pen-001" in tokens
    assert "inv-2026-0311" in tokens
    assert "sup-01" in tokens
    assert "ret-2026-012" in tokens


def test_deterministic_chunking_preserves_pages_and_overlap() -> None:
    words_p1 = " ".join(f"word{i}" for i in range(450))
    words_p2 = "Bluebird SUP-01 Net 30 terms for BB-PEN-001."
    pages = [
        ExtractedPage(page_number=1, text=words_p1),
        ExtractedPage(page_number=2, text=words_p2),
    ]
    c1 = chunk_pages(doc_code="DOC-TEST-01", pages=pages, target_tokens=400, overlap_tokens=60)
    c2 = chunk_pages(doc_code="DOC-TEST-01", pages=pages, target_tokens=400, overlap_tokens=60)

    assert c1 == c2
    assert len(c1) == 3
    assert c1[0].chunk_ref == "DOC-TEST-01#p1-c0"
    assert c1[0].token_count == 400
    assert c1[1].chunk_ref == "DOC-TEST-01#p1-c1"
    assert c1[1].token_count == 110  # 450 - (400 - 60) = 110
    assert c1[2].chunk_ref == "DOC-TEST-01#p2-c0"
    assert c1[2].page_number == 2


def test_ollama_embedding_dimension_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    class _WrongDimResp:
        status_code = 200
        text = "{}"

        def json(self) -> dict[str, object]:
            return {"model": "qwen3-embedding:0.6b", "embeddings": [[0.1] * 512]}

    class _FakeClient:
        def __init__(self, timeout: float) -> None:
            del timeout

        def __enter__(self) -> _FakeClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def post(self, url: str, json: dict[str, object]) -> _WrongDimResp:
            del url, json
            return _WrongDimResp()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    provider = OllamaEmbeddingProvider(
        base_url="http://localhost:11434",
        model_name="qwen3-embedding:0.6b",
        expected_dim=1024,
    )
    with pytest.raises(EmbeddingUnavailableError, match="expected 1024, got 512"):
        provider.embed_texts(["test query"])


def test_fake_embedding_provider_dimension_and_determinism() -> None:
    provider = FakeEmbeddingProvider(expected_dim=1024)
    r1 = provider.embed_texts(["SUP-01 Net 30 payment terms"])
    r2 = provider.embed_texts(["SUP-01 Net 30 payment terms"])
    assert r1.dimensions == 1024
    assert len(r1.vectors[0]) == 1024
    assert r1.vectors == r2.vectors


def test_lexical_rank_matches_exact_sku_and_doc_code() -> None:
    doc_id = uuid.uuid4()
    chunks = [
        ChunkWithDocument(
            chunk_id=uuid.uuid4(),
            document_id=doc_id,
            doc_code="DOC-FIN-002",
            title="Payment Terms",
            doc_type="payment_terms",
            version="1.0",
            source_filename="02.pdf",
            page_number=1,
            locator="Page 1, chunk 1",
            chunk_ref="DOC-FIN-002#p1-c0",
            chunk_index=0,
            content="SUP-01 PaperWorld has Net 30 credit terms on PINV-2026-088.",
            token_count=10,
        ),
        ChunkWithDocument(
            chunk_id=uuid.uuid4(),
            document_id=doc_id,
            doc_code="DOC-INV-004",
            title="Inventory Policy",
            doc_type="inventory_policy",
            version="1.0",
            source_filename="04.pdf",
            page_number=1,
            locator="Page 1, chunk 1",
            chunk_ref="DOC-INV-004#p1-c0",
            chunk_index=0,
            content="BB-PEN-001 low stock threshold is 50 units; BB-SPC-021 has incomplete cost.",
            token_count=13,
        ),
    ]
    ranked = _lexical_rank(chunks, "BB-SPC-021 incomplete cost", limit=5)
    assert len(ranked) == 1
    assert ranked[0][0].chunk_ref == "DOC-INV-004#p1-c0"
