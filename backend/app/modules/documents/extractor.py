"""Deterministic text extraction for PDF (pdfplumber) and UTF-8 Markdown/text files."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pdfplumber

ExtractionStatus = Literal["ok", "empty", "unsupported", "scanned_no_text", "error"]

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".md": "text/markdown",
    ".txt": "text/plain",
}


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractionResult:
    status: ExtractionStatus
    mime_type: str
    sha256: str
    page_count: int
    pages: list[ExtractedPage]
    error_message: str | None = None


def extract_document(file_path: Path) -> ExtractionResult:
    """Extract per-page text deterministically without executing active content."""
    if not file_path.exists() or not file_path.is_file():
        return ExtractionResult(
            status="error",
            mime_type="application/octet-stream",
            sha256="",
            page_count=0,
            pages=[],
            error_message=f"File not found: {file_path.name}",
        )

    raw_bytes = file_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    suffix = file_path.suffix.lower()

    if suffix not in SUPPORTED_EXTENSIONS:
        return ExtractionResult(
            status="unsupported",
            mime_type="application/octet-stream",
            sha256=sha256,
            page_count=0,
            pages=[],
            error_message=f"Unsupported file extension '{suffix}'. Allowed: .pdf, .md, .txt.",
        )

    mime_type = SUPPORTED_EXTENSIONS[suffix]
    if len(raw_bytes) == 0:
        return ExtractionResult(
            status="empty",
            mime_type=mime_type,
            sha256=sha256,
            page_count=0,
            pages=[],
            error_message="Document file is empty (0 bytes).",
        )

    if suffix in (".md", ".txt"):
        try:
            text = raw_bytes.decode("utf-8").strip()
        except UnicodeDecodeError as exc:
            return ExtractionResult(
                status="error",
                mime_type=mime_type,
                sha256=sha256,
                page_count=0,
                pages=[],
                error_message=f"UTF-8 decoding failed: {exc}",
            )
        if not text:
            return ExtractionResult(
                status="empty",
                mime_type=mime_type,
                sha256=sha256,
                page_count=1,
                pages=[],
                error_message="Document contains whitespace only.",
            )
        return ExtractionResult(
            status="ok",
            mime_type=mime_type,
            sha256=sha256,
            page_count=1,
            pages=[ExtractedPage(page_number=1, text=text)],
        )

    # PDF extraction via pdfplumber
    try:
        pages: list[ExtractedPage] = []
        with pdfplumber.open(file_path) as pdf:
            total_pages = len(pdf.pages)
            if total_pages == 0:
                return ExtractionResult(
                    status="empty",
                    mime_type=mime_type,
                    sha256=sha256,
                    page_count=0,
                    pages=[],
                    error_message="PDF has zero pages.",
                )
            for idx, page in enumerate(pdf.pages, start=1):
                extracted = (page.extract_text() or "").strip()
                if extracted:
                    pages.append(ExtractedPage(page_number=idx, text=extracted))
    except Exception as exc:
        return ExtractionResult(
            status="error",
            mime_type=mime_type,
            sha256=sha256,
            page_count=0,
            pages=[],
            error_message=f"PDF extraction failed: {exc}",
        )

    if not pages:
        return ExtractionResult(
            status="scanned_no_text",
            mime_type=mime_type,
            sha256=sha256,
            page_count=total_pages,
            pages=[],
            error_message=(
                "PDF contains no extractable text layer "
                "(likely scanned image PDF; OCR not enabled)."
            ),
        )

    return ExtractionResult(
        status="ok",
        mime_type=mime_type,
        sha256=sha256,
        page_count=total_pages,
        pages=pages,
    )
