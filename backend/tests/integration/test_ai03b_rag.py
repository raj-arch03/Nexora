"""Integration tests for AI03b document ingestion, hybrid RAG, citations, and regression."""

from __future__ import annotations

import json
import re
from collections.abc import Generator
from pathlib import Path

import pdfplumber
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.generator import generate_grounded_answer
from app.ai.providers.base import LLMChatMessage
from app.ai.providers.fake import FakeLLMProvider
from app.config.settings import get_settings
from app.models.business import Organisation
from app.modules.documents.embeddings import FakeEmbeddingProvider
from app.modules.documents.retrieval import search_documents
from app.modules.documents.service import ingest_corpus, ingest_single_document, resolve_corpus_dir


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    with Session(engine) as session:
        org_exists = (
            session.execute(
                select(Organisation.id).where(Organisation.slug == "bluebird-stationers")
            ).scalar_one_or_none()
            is not None
        )
        if not org_exists:
            engine.dispose()
            pytest.skip("Bluebird dataset not seeded in PostgreSQL.")
        yield session
    engine.dispose()


def test_idempotent_corpus_ingestion_and_version_update(
    db_session: Session, tmp_path: Path
) -> None:
    provider = FakeEmbeddingProvider(model_name="test-ai03b-1024", expected_dim=1024)
    corpus_dir = resolve_corpus_dir()
    if not (corpus_dir / "manifest.json").exists():
        pytest.skip("Synthetic document corpus not generated yet.")

    first = ingest_corpus(db_session, corpus_dir=corpus_dir, provider=provider, force=True)
    assert first.total_documents == 6
    assert first.indexed_count == 6
    assert first.failed_count == 0
    assert first.total_chunks >= 10

    second = ingest_corpus(db_session, corpus_dir=corpus_dir, provider=provider, force=False)
    assert second.indexed_count == 0
    assert second.skipped_count == 6

    # Version / content update replaces chunks cleanly without duplicate doc_code rows.
    temp_doc = tmp_path / "temp_policy.md"
    temp_doc.write_text("# Temp Policy\nVersion 1.0 SUP-01 Net 30.", encoding="utf-8")
    r1 = ingest_single_document(
        db_session,
        file_path=temp_doc,
        doc_code="DOC-TEST-VER",
        title="Temp Versioned Policy",
        doc_type="test_policy",
        version="1.0",
        provider=provider,
    )
    assert r1.action == "indexed"

    temp_doc.write_text("# Temp Policy\nVersion 2.0 SUP-01 Net 45 updated.", encoding="utf-8")
    r2 = ingest_single_document(
        db_session,
        file_path=temp_doc,
        doc_code="DOC-TEST-VER",
        title="Temp Versioned Policy",
        doc_type="test_policy",
        version="2.0",
        provider=provider,
    )
    assert r2.action == "indexed"

    # Re-running with same v2 content skips cleanly.
    r3 = ingest_single_document(
        db_session,
        file_path=temp_doc,
        doc_code="DOC-TEST-VER",
        title="Temp Versioned Policy",
        doc_type="test_policy",
        version="2.0",
        provider=provider,
    )
    assert r3.action == "skipped_unchanged"


def test_vector_lexical_hybrid_and_metadata_filter_and_pdf_parity(db_session: Session) -> None:
    provider = FakeEmbeddingProvider(model_name="test-ai03b-1024", expected_dim=1024)
    corpus_dir = resolve_corpus_dir()
    if not (corpus_dir / "manifest.json").exists():
        pytest.skip("Synthetic document corpus not generated yet.")
    ingest_corpus(db_session, corpus_dir=corpus_dir, provider=provider, force=False)

    vec = search_documents(
        db_session,
        query="supplier payment terms SUP-01 Net 30",
        mode="vector",
        top_k=3,
        provider=provider,
    )
    assert len(vec.hits) >= 1
    assert all(h.vector_score is not None for h in vec.hits)

    lex = search_documents(
        db_session,
        query="BB-SPC-021 incomplete valuation",
        mode="lexical",
        top_k=3,
        provider=provider,
    )
    assert len(lex.hits) >= 1
    assert lex.hits[0].doc_code in ("DOC-INV-004", "DOC-RPT-006")

    hyb = search_documents(
        db_session,
        query="supplier payment terms Net 30",
        mode="hybrid",
        top_k=3,
        doc_type="payment_terms",
        provider=provider,
    )
    assert len(hyb.hits) >= 1
    assert all(h.doc_type == "payment_terms" for h in hyb.hits)
    assert hyb.hits[0].rrf_score is not None

    # Verify actual PDF text matches retrieved passage.
    pdf_path = corpus_dir / "02_supplier_payment_terms_bluebird.pdf"
    with pdfplumber.open(pdf_path) as pdf:
        full_pdf_text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    assert "Net 30 days" in full_pdf_text
    assert hyb.hits[0].passage[:60] in full_pdf_text


def test_chat_document_rag_citations_and_missing_bank_account_and_regression(
    db_session: Session,
) -> None:
    provider = FakeEmbeddingProvider(model_name="test-ai03b-1024", expected_dim=1024)
    corpus_dir = resolve_corpus_dir()
    if not (corpus_dir / "manifest.json").exists():
        pytest.skip("Synthetic document corpus not generated yet.")
    ingest_corpus(db_session, corpus_dir=corpus_dir, provider=provider, force=False)

    # Ensure retrieval calls inside generator use FakeEmbeddingProvider for unit/CI determinism.
    import app.modules.documents.retrieval as ret_mod

    orig_get_provider = ret_mod.get_embedding_provider
    ret_mod.get_embedding_provider = lambda: provider
    try:

        def _responder(msgs: list[LLMChatMessage]) -> str:
            payload = msgs[-1].content
            question_line = payload.splitlines()[0].lower()
            ev_ids = sorted(set(re.findall(r"EV-DOC-\d+|ev_[0-9a-f]{12}", payload)))
            if "bank account" in question_line:
                return json.dumps(
                    {
                        "status": "abstained",
                        "answer": (
                            "Insufficient evidence: supplier bank account numbers are not recorded "
                            "in Bluebird Stationers policy documents."
                        ),
                        "cited_evidence_ids": ev_ids[:1],
                        "abstention_reason": "missing_evidence_in_corpus",
                    }
                )
            return json.dumps(
                {
                    "status": "answered",
                    "answer": f"Grounded answer citing {', '.join(ev_ids[:2])}.",
                    "cited_evidence_ids": ev_ids[:2],
                    "abstention_reason": None,
                }
            )

        llm = FakeLLMProvider(responder=_responder)

        for q in (
            "What are the supplier payment terms?",
            "What is the returns policy?",
            "What purchasing approvals are required?",
            "Which document describes inventory handling?",
        ):
            res = generate_grounded_answer(
                session=db_session,
                provider=llm,
                question=q,
                conversation_history=[],
                conversation_state={},
            )
            assert res.status == "answered"
            assert any(c in ("documents", "document_analyst") for c in res.components_invoked)
            assert len(res.cited_evidence_ids) >= 1

        bank_res = generate_grounded_answer(
            session=db_session,
            provider=llm,
            question="What is the supplier's unrecorded bank account?",
            conversation_history=[],
            conversation_state={},
        )
        assert bank_res.status == "abstained"
        assert "not recorded" in bank_res.answer.lower()

        # Structured business retrieval regression: ProfitPilot October 2026 net profit.
        fin_res = generate_grounded_answer(
            session=db_session,
            provider=llm,
            question="What was our net profit in October 2026?",
            conversation_history=[],
            conversation_state={},
        )
        assert fin_res.status == "answered"
        assert any(c in ("profitpilot", "finance_analyst") for c in fin_res.components_invoked)
        assert any(ev.facts.get("net_profit_pre_tax") == "-49158.01" for ev in fin_res.evidence)
    finally:
        ret_mod.get_embedding_provider = orig_get_provider
