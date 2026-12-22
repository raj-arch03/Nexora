"""Deterministic identifier-preserving tokenization and page-aware chunking."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from app.modules.documents.extractor import ExtractedPage

DEFAULT_TARGET_TOKENS = 400
DEFAULT_OVERLAP_TOKENS = 60

# Preserves hyphenated SKUs/codes (BB-PEN-001, INV-2026-0311, SUP-01, RET-2026-012)
# and decimal/currency numbers as single tokens so BM25 lexical matching stays exact.
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-_/\.][A-Za-z0-9]+)*")


@dataclass(frozen=True)
class ChunkDraft:
    chunk_index: int
    chunk_ref: str
    page_number: int | None
    locator: str
    content: str
    token_count: int
    char_start: int
    char_end: int
    content_sha256: str


def tokenize_for_rag(text: str) -> list[str]:
    """Identifier-preserving lowercase tokenizer for chunk counting and BM25."""
    return [m.group(0).lower() for m in _TOKEN_RE.finditer(text)]


def chunk_pages(
    *,
    doc_code: str,
    pages: list[ExtractedPage],
    target_tokens: int = DEFAULT_TARGET_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> list[ChunkDraft]:
    """Split extracted pages into deterministic overlapping chunks preserving page locators."""
    if target_tokens <= 0:
        raise ValueError("target_tokens must be positive")
    if overlap_tokens < 0 or overlap_tokens >= target_tokens:
        raise ValueError("overlap_tokens must be in [0, target_tokens)")

    chunks: list[ChunkDraft] = []
    global_idx = 0
    step = target_tokens - overlap_tokens

    for page in pages:
        matches = list(_TOKEN_RE.finditer(page.text))
        if not matches:
            continue

        start_tok = 0
        page_chunk_idx = 0
        while start_tok < len(matches):
            end_tok = min(start_tok + target_tokens, len(matches))
            char_start = matches[start_tok].start()
            char_end = matches[end_tok - 1].end()
            snippet = page.text[char_start:char_end].strip()
            tok_count = end_tok - start_tok

            if snippet:
                chunk_ref = f"{doc_code}#p{page.page_number}-c{page_chunk_idx}"
                locator = f"Page {page.page_number}, chunk {page_chunk_idx + 1}"
                chunks.append(
                    ChunkDraft(
                        chunk_index=global_idx,
                        chunk_ref=chunk_ref,
                        page_number=page.page_number,
                        locator=locator,
                        content=snippet,
                        token_count=tok_count,
                        char_start=char_start,
                        char_end=char_end,
                        content_sha256=hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
                    )
                )
                global_idx += 1
                page_chunk_idx += 1

            if end_tok >= len(matches):
                break
            start_tok += step

    return chunks
