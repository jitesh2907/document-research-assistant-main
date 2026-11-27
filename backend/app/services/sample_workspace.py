from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf as fitz

from app.config import Settings
from app.models import DocumentInfo, StarterQuestion
from app.services.hybrid_store import HybridStore
from app.services.ocr_service import OCRService
from app.services.universal_ingest import ingest_file_by_extension


STARTER_QUESTIONS: list[StarterQuestion] = [
    StarterQuestion(
        question="What was Q3 FY2025 revenue and gross margin in the financial report, and how does the SLA uptime target compare in the legal contract?",
        description="Cross-document table + legal clause lookup",
        category="Cross-Document",
    ),
    StarterQuestion(
        question="Compare the RRF recall@10 improvement in the research paper with the reduction in unsupported claims from self-reflection verification.",
        description="Multi-hop synthesis across research metrics",
        category="Multi-Hop",
    ),
    StarterQuestion(
        question="What is the maximum liability cap and security breach notification window in the Enterprise SLA contract?",
        description="Exact clause extraction with bounding-box jump",
        category="Legal",
    ),
    StarterQuestion(
        question="Does any document mention quantum encryption key rotation in 2027?",
        description="Hallucination test (expects Red / Unsupported warning)",
        category="Trust Test",
    ),
]


def _draw_table_on_page(
    page: fitz.Page,
    x0: float,
    y0: float,
    col_widths: list[float],
    row_height: float,
    rows: list[list[str]],
) -> None:
    """Draw a real ruled table on a PyMuPDF page so page.find_tables() detects it cleanly."""
    for r_idx, row in enumerate(rows):
        ry0 = y0 + r_idx * row_height
        ry1 = ry0 + row_height
        cx = x0
        for c_idx, cell_text in enumerate(row):
            cw = col_widths[c_idx]
            rect = fitz.Rect(cx, ry0, cx + cw, ry1)
            fill = (0.93, 0.95, 0.98) if r_idx == 0 else None
            page.draw_rect(rect, color=(0.35, 0.4, 0.5), fill=fill, width=0.8)
            page.insert_textbox(
                fitz.Rect(cx + 6, ry0 + 6, cx + cw - 4, ry1 - 4),
                cell_text,
                fontsize=10,
            )
            cx += cw


def create_built_in_sample_pdfs(output_dir: Path) -> list[Path]:
    """Create 3 built-in sample PDFs: Research Paper, Q3 Financial Report (with table), and Legal Contract."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Research Paper PDF
    research_pdf = output_dir / "hybrid_rag_research_paper.pdf"
    doc1 = fitz.open()
    doc1.set_metadata({"title": "Hybrid Retrieval and Self-Reflection RAG"})
    p1 = doc1.new_page()
    p1.insert_textbox(
        fitz.Rect(50, 45, 545, 95),
        "Hybrid Retrieval and Self-Reflection Verification in Multi-Hop RAG\nResearch Paper • AI Systems Lab",
        fontsize=14,
    )
    p1.insert_textbox(
        fitz.Rect(50, 108, 545, 215),
        (
            "Dense vector embeddings capture semantic paraphrasing across technical corpora, "
            "but frequently miss exact domain identifiers such as BioASQ-9b, error codes, and SKU IDs. "
            "Combining dense BGE-small vectors with BM25 lexical scoring via Reciprocal Rank Fusion (RRF, k=60) "
            "improved multi-hop recall@10 by 18.4% at 34 ms average latency on CPU."
        ),
        fontsize=11,
    )
    p2 = doc1.new_page()
    p2.insert_textbox(
        fitz.Rect(50, 50, 545, 175),
        (
            "Adding a LangGraph self-reflection verifier node that grades every claim against its cited "
            "source paragraphs reduced unsupported claims from 21.5% to 3.1% across scientific benchmarks. "
            "When a claim fails entailment or introduces an ungrounded number, the revision node strips it."
        ),
        fontsize=11,
    )
    doc1.save(str(research_pdf))
    doc1.close()

    # 2. Financial Report PDF with a genuine ruled table
    fin_pdf = output_dir / "q3_fy2025_financial_report.pdf"
    doc2 = fitz.open()
    doc2.set_metadata({"title": "Q3 FY2025 Cloud Infrastructure Financial Report"})
    fp1 = doc2.new_page()
    fp1.insert_textbox(
        fitz.Rect(50, 45, 545, 95),
        "Acme Cloud Corp — Q3 FY2025 Financial Performance Report\nInvestor Relations Summary",
        fontsize=14,
    )
    fp1.insert_textbox(
        fitz.Rect(50, 105, 545, 175),
        (
            "Total revenue accelerated in Q3 FY2025 driven by enterprise AI storage contracts and "
            "dedicated vector database deployments. Operating discipline lifted net cash generation."
        ),
        fontsize=11,
    )
    _draw_table_on_page(
        fp1,
        x0=50,
        y0=195,
        col_widths=[120, 120, 120, 130],
        row_height=30,
        rows=[
            ["Quarter", "Revenue ($M)", "Gross Margin", "Operating Income ($M)"],
            ["Q1 FY2025", "$118.4M", "71.2%", "$19.6M"],
            ["Q2 FY2025", "$129.0M", "72.8%", "$23.1M"],
            ["Q3 FY2025", "$146.5M", "74.6%", "$29.8M"],
        ],
    )
    fp2 = doc2.new_page()
    fp2.insert_textbox(
        fitz.Rect(50, 50, 545, 175),
        (
            "Management raised full-year FY2025 capital expenditure guidance to $42.0M to expand "
            "regional GPU and Qdrant indexing clusters across North America and Europe."
        ),
        fontsize=11,
    )
    doc2.save(str(fin_pdf))
    doc2.close()

    # 3. Legal Contract PDF
    legal_pdf = output_dir / "enterprise_sla_contract.pdf"
    doc3 = fitz.open()
    doc3.set_metadata({"title": "Enterprise Data Processing and SLA Agreement"})
    lp1 = doc3.new_page()
    lp1.insert_textbox(
        fitz.Rect(50, 45, 545, 95),
        "Enterprise Data Processing & Service Level Agreement (SLA)\nMaster Contract Exhibit B",
        fontsize=14,
    )
    lp1.insert_textbox(
        fitz.Rect(50, 110, 545, 225),
        (
            "Section 3.1 Availability Commitment: Provider guarantees a Monthly Uptime Percentage "
            "of at least 99.95% for all production API endpoints. If uptime drops below 99.95%, "
            "Customer is eligible for a 10% service credit on the affected monthly invoice."
        ),
        fontsize=11,
    )
    lp1.insert_textbox(
        fitz.Rect(50, 240, 545, 365),
        (
            "Section 7.2 Security & Breach Notification: Provider shall notify Customer within 24 hours "
            "of confirming any unauthorized access to Customer Data. All indexed embeddings and source "
            "documents remain encrypted at rest using AES-256."
        ),
        fontsize=11,
    )
    lp2 = doc3.new_page()
    lp2.insert_textbox(
        fitz.Rect(50, 50, 545, 195),
        (
            "Section 9.4 Limitation of Liability & Termination: Except for confidentiality breaches, "
            "each party's aggregate liability is capped at 12 months of fees paid prior to the claim. "
            "Either party may terminate for convenience with 60 days prior written notice."
        ),
        fontsize=11,
    )
    doc3.save(str(legal_pdf))
    doc3.close()

    return [research_pdf, fin_pdf, legal_pdf]


def load_sample_workspace(
    settings: Settings,
    store: HybridStore,
    ocr_service: OCRService,
    sample_dir: Path | None = None,
    workspace_id: str = "default",
) -> list[DocumentInfo]:
    """Generate and index the 3 built-in sample documents into the store."""
    target_dir = sample_dir or (settings.data_dir / "sample_papers")
    paths = create_built_in_sample_pdfs(target_dir)
    loaded: list[DocumentInfo] = []

    for path in paths:
        raw_bytes = path.read_bytes()
        doc_id = hashlib.sha256(raw_bytes).hexdigest()[:16]
        dest = settings.upload_dir / f"{doc_id}.pdf"
        dest.write_bytes(raw_bytes)

        res = ingest_file_by_extension(
            file_path=dest,
            doc_id=doc_id,
            filename=path.name,
            max_chars=settings.chunk_max_chars,
            min_chars=settings.chunk_min_chars,
            ocr_service=ocr_service,
        )
        doc_info = DocumentInfo(
            doc_id=doc_id,
            workspace_id=workspace_id,
            filename=path.name,
            title=res.title,
            source_type=res.source_type,
            page_count=res.page_count,
            chunk_count=len(res.chunks),
            file_size_bytes=len(raw_bytes),
            is_sample=True,
            is_active=True,
            ocr_pages=res.ocr_pages,
            table_count=res.table_count,
        )
        store.ingest_document(doc_info, res.chunks)
        loaded.append(doc_info)

    return loaded
