"""Reproducible synthetic document corpus generator for Bluebird Stationers (AI03b).

Generates 5 multi-page PDF documents (using ReportLab) and 1 Markdown monthly
report into ``data/synthetic/documents/corpus/`` plus a ``manifest.json`` with
SHA-256 checksums. Every document is clearly labelled synthetic and stays
consistent with the Bluebird Stationers PostgreSQL seed.

Supplier bank account numbers are deliberately omitted from all documents so
missing-evidence abstention can be verified deterministically.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

CORPUS_VERSION = "bluebird-docs-v1.0.0"
EFFECTIVE_DATE = "2026-10-01"
SYNTHETIC_BANNER = (
    "SYNTHETIC DEMONSTRATION DOCUMENT — BLUEBIRD STATIONERS (FICTIONAL SME). "
    "NOT A REAL LEGAL, FINANCIAL, OR TAX RECORD."
)

BASE_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BASE_DIR / "corpus"


@dataclass(frozen=True)
class DocumentSpec:
    doc_code: str
    filename: str
    title: str
    doc_type: str
    version: str
    effective_date: str
    pages: list[list[str]]
    is_markdown: bool = False


DOCUMENTS: list[DocumentSpec] = [
    DocumentSpec(
        doc_code="DOC-SUP-001",
        filename="01_supplier_agreement_paperworld_sup01.pdf",
        title="Master Supplier Agreement — PaperWorld (SUP-01)",
        doc_type="supplier_agreement",
        version="1.0",
        effective_date="2026-01-15",
        pages=[
            [
                "Master Supplier Agreement — PaperWorld (SUP-01)",
                "Document ID: DOC-SUP-001 | Version: 1.0 | Effective Date: 2026-01-15 | Page 1 of 2",
                (
                    "1. Parties and Scope. This synthetic Master Supplier Agreement is entered into "
                    "between Bluebird Stationers (Kolkata, India; currency INR) and PaperWorld "
                    "(Supplier Code: SUP-01, Kolkata). It governs wholesale procurement of stationery "
                    "stock items including BB-PEN-001 (Blue Gel Pen Box of 10) and BB-NBK-014 "
                    "(Spiral A4 Notebook 200 Pages)."
                ),
                (
                    "2. Lead Times and Delivery. SUP-01 shall deliver confirmed purchase orders to "
                    "the Bluebird Stationers central warehouse within 5 business days of PO approval. "
                    "Partial shipments are permitted only when documented on the delivery challan and "
                    "recorded against the receiving purchase order in SupplyIQ."
                ),
                (
                    "3. Pricing and Cost Provenance. Unit purchase prices are denominated in INR "
                    "excluding GST. Any receipt lacking a verified supplier invoice unit cost must be "
                    "flagged as incomplete cost rather than recorded as INR 0.00."
                ),
            ],
            [
                "Master Supplier Agreement — PaperWorld (SUP-01) (Continued)",
                "Document ID: DOC-SUP-001 | Version: 1.0 | Effective Date: 2026-01-15 | Page 2 of 2",
                (
                    "4. Quality Inspection and Returns. Bluebird Stationers inspects incoming stock "
                    "within 48 hours of receipt. Damaged cartons or short quantities are logged as "
                    "supplier return adjustments and reconciled against purchase invoices."
                ),
                (
                    "5. Payment Reference and Banking Security. Invoices from SUP-01 are settled "
                    "under the Bluebird Stationers Supplier Payment Terms Policy (DOC-FIN-002) on "
                    "Net 30 terms. For security, supplier bank account numbers and IFSC codes are "
                    "never stored in policy documents or AI retrieval corpora."
                ),
            ],
        ],
    ),
    DocumentSpec(
        doc_code="DOC-FIN-002",
        filename="02_supplier_payment_terms_bluebird.pdf",
        title="Bluebird Stationers Supplier Payment Terms Policy",
        doc_type="payment_terms",
        version="1.0",
        effective_date="2026-04-01",
        pages=[
            [
                "Bluebird Stationers — Supplier Payment Terms Policy",
                "Document ID: DOC-FIN-002 | Version: 1.0 | Effective Date: 2026-04-01 | Page 1 of 2",
                (
                    "1. Standard Credit Terms by Supplier. Bluebird Stationers maintains the "
                    "following approved credit terms in INR for its six active suppliers: "
                    "SUP-01 PaperWorld (Kolkata): Net 30 days from invoice date; "
                    "SUP-02 InkCraft India (Pune): Net 15 days from invoice date; "
                    "SUP-03 DeskPro Goods (Ahmedabad): Net 30 days from invoice date."
                ),
                (
                    "2. Additional Suppliers. SUP-04 BindMate Supplies (Hyderabad): Net 45 days; "
                    "SUP-05 PackFast Logistics (Cuttack): Net 15 days; "
                    "SUP-06 PaperWorld Distributors (Kolkata): Net 30 days. "
                    "Open payable invoices such as PINV-2026-088 are tracked by due date in ProfitPilot."
                ),
            ],
            [
                "Bluebird Stationers — Supplier Payment Terms Policy (Continued)",
                "Document ID: DOC-FIN-002 | Version: 1.0 | Effective Date: 2026-04-01 | Page 2 of 2",
                (
                    "3. Early Settlement and Partial Payments. A 1.5% early-payment discount applies "
                    "only when pre-agreed in writing and settled within 7 days of invoice receipt. "
                    "Partial payments reduce the outstanding payable balance on the payment date "
                    "through explicit payment allocations."
                ),
                (
                    "4. Payment Controls. All supplier disbursements require human finance approval "
                    "before execution. Banking details (account numbers, IFSC codes) are maintained "
                    "exclusively in the offline treasury register and are not present in this policy."
                ),
            ],
        ],
    ),
    DocumentSpec(
        doc_code="DOC-GOV-003",
        filename="03_purchasing_approval_policy.pdf",
        title="Purchasing Approval and Procurement Governance Policy",
        doc_type="purchasing_policy",
        version="1.0",
        effective_date="2026-05-01",
        pages=[
            [
                "Purchasing Approval and Procurement Governance Policy",
                "Document ID: DOC-GOV-003 | Version: 1.0 | Effective Date: 2026-05-01 | Page 1 of 2",
                (
                    "1. Approval Thresholds (INR). Every purchase order at Bluebird Stationers "
                    "requires human sign-off based on total order value excluding tax: "
                    "Tier 1 (up to INR 15,000.00): Store Manager approval; "
                    "Tier 2 (INR 15,000.01 to INR 50,000.00): Operations Lead approval; "
                    "Tier 3 (above INR 50,000.00): Finance Director or Business Owner approval."
                ),
                (
                    "2. Reorder and Stockout Replenishment. Low-stock items (such as BB-PEN-001 when "
                    "on-hand quantity falls below its reorder level of 50 units) and stockout items "
                    "(such as BB-INK-030) generate reorder alerts in SupplyIQ, but purchase orders "
                    "are never issued automatically without human confirmation."
                ),
            ],
            [
                "Purchasing Approval and Procurement Governance Policy (Continued)",
                "Document ID: DOC-GOV-003 | Version: 1.0 | Effective Date: 2026-05-01 | Page 2 of 2",
                (
                    "3. Three-Way Match. Prior to settling supplier invoices (e.g. PINV-2026-088), "
                    "accounts payable must match the approved purchase order, the warehouse stock "
                    "receipt movement, and the supplier invoice quantities and unit costs."
                ),
                (
                    "4. Audit Trail. Approval records, sales invoices (such as INV-2026-0311), and "
                    "amendments are append-only. Cancelled purchase orders are retained for audit "
                    "visibility and excluded from active stock commitments."
                ),
            ],
        ],
    ),
    DocumentSpec(
        doc_code="DOC-INV-004",
        filename="04_inventory_handling_policy.pdf",
        title="Inventory Handling, Costing, and Ageing Policy (inv-defs-v1)",
        doc_type="inventory_policy",
        version="1.0",
        effective_date="2026-06-01",
        pages=[
            [
                "Inventory Handling, Costing, and Ageing Policy (inv-defs-v1)",
                "Document ID: DOC-INV-004 | Version: 1.0 | Effective Date: 2026-06-01 | Page 1 of 2",
                (
                    "1. Weighted-Average Costing. Bluebird Stationers values inventory using "
                    "weighted-average cost under inv-defs-v1. Receipts recalculate average unit cost "
                    "from existing stock value plus receipt value divided by total units. Missing "
                    "cost inputs (such as SKU BB-SPC-021) produce an incomplete valuation rather than "
                    "assuming zero cost."
                ),
                (
                    "2. Stock Movements and Ledger Integrity. All receipts, sales issues, customer "
                    "returns, and manual adjustments are recorded in the append-only stock movement "
                    "ledger. Physical replacements such as RET-2026-012 (2.000 units of BB-STP-007) "
                    "are logged as physical stock movements even when no monetary refund is issued."
                ),
            ],
            [
                "Inventory Handling, Costing, and Ageing Policy (Continued)",
                "Document ID: DOC-INV-004 | Version: 1.0 | Effective Date: 2026-06-01 | Page 2 of 2",
                (
                    "3. Dead Stock and New-Product Grace Period. Under approved decision O-9, a SKU "
                    "is classified as dead stock if it has positive stock on hand and zero sales "
                    "activity for 90 consecutive days (for example, BB-CRT-088). Newly introduced "
                    "products receive a 90-day grace period from launch before dead-stock flags apply "
                    "(for example, BB-NEW-050)."
                ),
                (
                    "4. Inventory Ageing Buckets. Stock age is reported in five buckets: 0-30 days, "
                    "31-60 days, 61-90 days, 91-180 days, and over 180 days. Reorder alerts trigger "
                    "when available stock is at or below the configured reorder threshold."
                ),
            ],
        ],
    ),
    DocumentSpec(
        doc_code="DOC-RET-005",
        filename="05_returns_and_refunds_policy.pdf",
        title="Customer Returns, Replacements, and Refunds Policy (fin-defs-v1)",
        doc_type="returns_policy",
        version="1.0",
        effective_date="2026-07-01",
        pages=[
            [
                "Customer Returns, Replacements, and Refunds Policy (fin-defs-v1)",
                "Document ID: DOC-RET-005 | Version: 1.0 | Effective Date: 2026-07-01 | Page 1 of 2",
                (
                    "1. Return Eligibility Window. Customers may return unopened or defective "
                    "stationery items within 14 calendar days of the original invoice date with a "
                    "valid Bluebird Stationers invoice reference."
                ),
                (
                    "2. Refund Recognition Date. Approved monetary refunds are recognized in "
                    "ProfitPilot on the refund date, not retroactively on the original sale date. "
                    "For example, refund BS-202610-R201 for 2.000 units of BB-PEN-001 (INR 240.00) "
                    "reduces October 2026 net revenue on its refund date."
                ),
            ],
            [
                "Customer Returns, Replacements, and Refunds Policy (Continued)",
                "Document ID: DOC-RET-005 | Version: 1.0 | Effective Date: 2026-07-01 | Page 2 of 2",
                (
                    "3. Physical Replacements Without Refund. When a customer receives an even "
                    "exchange for a defective item without a credit note, a physical return movement "
                    "is recorded in SupplyIQ (for example, RET-2026-012 for 2.000 units of BB-STP-007) "
                    "with zero financial refund impact."
                ),
                (
                    "4. Cancelled Sales. Sales marked cancelled are excluded completely from revenue, "
                    "COGS, and demand forecasting series under fin-defs-v1."
                ),
            ],
        ],
    ),
    DocumentSpec(
        doc_code="DOC-RPT-006",
        filename="06_monthly_business_report_oct2026.md",
        title="Monthly Business Report — October 2026 (Synthetic)",
        doc_type="monthly_report",
        version="1.0",
        effective_date="2026-10-31",
        is_markdown=True,
        pages=[
            [
                "# Bluebird Stationers — Monthly Business Report (October 2026)",
                "",
                f"> {SYNTHETIC_BANNER}",
                "",
                "**Document ID:** DOC-RPT-006 | **Version:** 1.0 | **As-Of Reference Date:** 2026-10-31",
                "",
                "## 1. Financial Summary (fin-defs-v1, October 2026: 2026-10-01 to 2026-11-01)",
                "- **Net Revenue:** INR 42,645.00 (reflecting refund BS-202610-R201 of INR 240.00 on BB-PEN-001)",
                "- **Cost of Goods Sold (COGS):** INR 30,653.01",
                "- **Gross Profit:** INR 11,991.99",
                "- **Operating Expenses:** INR 61,150.00",
                "- **Simplified Net Profit:** INR -49,158.01",
                "",
                "## 2. Inventory Snapshot (inv-defs-v1, as of 2026-10-31)",
                "- **Known Inventory Valuation:** INR 58,717.00 (complete valuation is incomplete/null because SKU BB-SPC-021 has missing cost history)",
                "- **Low Stock Alerts:** BB-PEN-001 (42.000 units on hand, reorder threshold 50.000), BB-NBK-014 (44.000 units on hand)",
                "- **Stockouts:** BB-INK-030 (0.000 units on hand)",
                "- **Dead Stock (90-day inactivity):** BB-CRT-088",
                "- **New Product Grace Period (90 days):** BB-NEW-050",
                "",
                "## 3. Operational Notes",
                "- Physical replacement RET-2026-012 processed 2.000 units of BB-STP-007 without monetary refund.",
                "- All supplier payments follow DOC-FIN-002 (SUP-01 Net 30, SUP-02 Net 15, SUP-03 Net 30, SUP-04 Net 45, SUP-05 Net 15, SUP-06 Net 30).",
            ]
        ],
    ),
]


def _write_pdf(spec: DocumentSpec, output_path: Path) -> None:
    styles = getSampleStyleSheet()
    banner_style = ParagraphStyle(
        "SyntheticBanner",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        spaceAfter=6,
    )
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=9,
        leading=12,
        spaceAfter=10,
    )
    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14.5,
        spaceAfter=10,
    )

    story: list[Any] = []
    for page_idx, paragraphs in enumerate(spec.pages):
        if page_idx > 0:
            story.append(PageBreak())
        story.append(Paragraph(SYNTHETIC_BANNER, banner_style))
        for para_idx, text in enumerate(paragraphs):
            if para_idx == 0:
                story.append(Paragraph(text, title_style))
            elif para_idx == 1:
                story.append(Paragraph(text, meta_style))
            else:
                story.append(Paragraph(text, body_style))
        story.append(Spacer(1, 4 * mm))

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=spec.title,
        author="Nexora Synthetic Corpus Generator",
    )
    doc.build(story)


def generate_corpus(target_dir: Path = CORPUS_DIR) -> dict[str, Any]:
    target_dir.mkdir(parents=True, exist_ok=True)
    manifest_entries: list[dict[str, Any]] = []

    for spec in DOCUMENTS:
        out_path = target_dir / spec.filename
        if spec.is_markdown:
            content = "\n".join(spec.pages[0]) + "\n"
            out_path.write_text(content, encoding="utf-8")
        else:
            _write_pdf(spec, out_path)

        sha256 = hashlib.sha256(out_path.read_bytes()).hexdigest()
        manifest_entries.append(
            {
                "doc_code": spec.doc_code,
                "filename": spec.filename,
                "title": spec.title,
                "doc_type": spec.doc_type,
                "version": spec.version,
                "effective_date": spec.effective_date,
                "page_count": len(spec.pages),
                "format": "markdown" if spec.is_markdown else "pdf",
                "sha256": sha256,
            }
        )

    manifest = {
        "corpus_version": CORPUS_VERSION,
        "organisation_slug": "bluebird-stationers",
        "synthetic_only": True,
        "document_count": len(manifest_entries),
        "documents": manifest_entries,
    }
    (target_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    result = generate_corpus()
    print(f"Generated {result['document_count']} synthetic documents ({result['corpus_version']})")
    for entry in result["documents"]:
        print(f"  - {entry['doc_code']}: {entry['filename']} ({entry['page_count']} pages)")
