from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path

import openpyxl
import pymupdf as fitz
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pptx import Presentation

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.main import create_app
from app.services.llm_client import LLMClient
from app.services.ocr_service import OCRService
from app.services.pdf_ingest import extract_pdf_paragraphs
from app.services.rag_graph import ResearchRAGGraph
from app.services.sample_workspace import create_built_in_sample_pdfs
from app.services.universal_ingest import (
    extract_youtube_video_id,
    ingest_file_by_extension,
    parse_html_to_document,
)


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    data_dir = tmp_path / "data"
    upload_dir = data_dir / "uploads"
    qdrant_path = data_dir / "qdrant"
    data_dir.mkdir(parents=True, exist_ok=True)
    upload_dir.mkdir(parents=True, exist_ok=True)
    qdrant_path.mkdir(parents=True, exist_ok=True)
    return Settings(
        data_dir=data_dir,
        upload_dir=upload_dir,
        qdrant_path=qdrant_path,
        metadata_path=data_dir / "documents.json",
        db_path=data_dir / "assistant.db",
        llm_provider="extractive",
        inference_mode="local",
        auto_load_samples=False,
    )


def test_pdf_table_and_bbox_extraction(tmp_path: Path) -> None:
    paths = create_built_in_sample_pdfs(tmp_path / "samples")
    fin_pdf = paths[1]
    title, page_count, chunks, stats = extract_pdf_paragraphs(
        pdf_path=fin_pdf,
        doc_id="fin_doc",
        filename=fin_pdf.name,
    )
    assert "Financial" in title
    assert page_count == 2
    assert stats["table_count"] >= 1

    table_chunks = [c for c in chunks if c.chunk_kind == "table"]
    assert len(table_chunks) >= 1
    assert "| Q3 FY2025 | $146.5M | 74.6% | $29.8M |" in table_chunks[0].text
    for chunk in chunks:
        assert 0.0 <= chunk.bbox.x0 < chunk.bbox.x1 <= 1.0
        assert 0.0 <= chunk.bbox.y0 < chunk.bbox.y1 <= 1.0


def test_universal_file_loaders_and_url_parsers(tmp_path: Path) -> None:
    docx_path = tmp_path / "memo.docx"
    docx = DocxDocument()
    docx.add_heading("Architecture Review", level=1)
    docx.add_paragraph("Hybrid search combines dense embeddings with BM25 lexical scoring.")
    tbl = docx.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Metric"
    tbl.cell(0, 1).text = "Value"
    tbl.cell(1, 0).text = "P95 Latency"
    tbl.cell(1, 1).text = "41 ms"
    docx.save(str(docx_path))

    docx_res = ingest_file_by_extension(docx_path, "d_docx", "memo.docx")
    assert docx_res.source_type == "docx"
    assert docx_res.table_count == 1
    assert any("P95 Latency" in c.text and "|" in c.text for c in docx_res.chunks)

    pptx_path = tmp_path / "deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Q4 Roadmap"
    slide.placeholders[1].text = "Deploy Qdrant vector cluster and RapidOCR pipeline."
    prs.save(str(pptx_path))

    pptx_res = ingest_file_by_extension(pptx_path, "d_pptx", "deck.pptx")
    assert pptx_res.source_type == "pptx"
    assert any("RapidOCR" in c.text for c in pptx_res.chunks)

    xlsx_path = tmp_path / "metrics.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Revenue"
    ws.append(["Quarter", "Revenue"])
    ws.append(["Q3", "$146.5M"])
    wb.save(str(xlsx_path))

    xlsx_res = ingest_file_by_extension(xlsx_path, "d_xlsx", "metrics.xlsx")
    assert xlsx_res.source_type == "xlsx"
    assert any("$146.5M" in c.text for c in xlsx_res.chunks)

    csv_path = tmp_path / "rates.csv"
    csv_path.write_text("Tier,Uptime\nEnterprise,99.95%\n", encoding="utf-8")
    csv_res = ingest_file_by_extension(csv_path, "d_csv", "rates.csv")
    assert csv_res.source_type == "csv"
    assert "99.95%" in csv_res.chunks[0].text

    md_path = tmp_path / "notes.md"
    md_path.write_text("# Summary\n\nAES-256 encryption protects stored chunks.\n", encoding="utf-8")
    md_res = ingest_file_by_extension(md_path, "d_md", "notes.md")
    assert md_res.source_type == "markdown"
    assert "AES-256" in md_res.chunks[0].text

    html_res = parse_html_to_document(
        "<html><head><title>Spec</title></head><body><h1>API</h1><p>Rate limit is 1200 requests per minute across tenants.</p></body></html>",
        url="https://example.com/spec",
        doc_id="d_url",
    )
    assert html_res.source_type == "url"
    assert any("1200 requests" in c.text for c in html_res.chunks)
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_ocr_fallback_on_image_and_scanned_pdf(tmp_path: Path) -> None:
    ocr = OCRService()
    if ocr.backend_name == "unavailable":
        pytest.skip("No local OCR backend available")

    img_path = tmp_path / "scan.png"
    img = Image.new("RGB", (900, 260), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((40, 80), "QUARTERLY AUDIT REPORT 2025", fill=(0, 0, 0))
    draw.text((40, 140), "TOTAL VERIFIED REVENUE 146 MILLION", fill=(0, 0, 0))
    img.save(str(img_path))

    scanned_pdf = tmp_path / "scanned.pdf"
    pdf = fitz.open()
    page = pdf.new_page(width=900, height=260)
    page.insert_image(fitz.Rect(0, 0, 900, 260), filename=str(img_path))
    pdf.save(str(scanned_pdf))
    pdf.close()

    res = ingest_file_by_extension(scanned_pdf, "d_scan", "scanned.pdf", ocr_service=ocr)
    assert res.ocr_pages >= 1
    assert any(c.ocr_used for c in res.chunks)
    combined = " ".join(c.text.upper() for c in res.chunks)
    assert "AUDIT" in combined or "REVENUE" in combined


def test_dual_mode_inference_routing(test_settings: Settings) -> None:
    test_settings.groq_api_key = "gsk-test-secret"
    llm = LLMClient(test_settings)

    prov, _, mode = asyncio.run(
        llm.resolve_provider(override="groq", inference_mode="local")
    )
    assert mode == "local"
    assert prov in ("ollama", "extractive")

    prov2, label2, mode2 = asyncio.run(
        llm.resolve_provider(
            override="groq",
            inference_mode="cloud",
            api_key="gsk-user-byok",
            model_override="llama-3.3-70b-versatile",
        )
    )
    assert mode2 == "cloud"
    assert prov2 == "groq"
    assert label2 == "groq:llama-3.3-70b-versatile"


def test_workspaces_workflows_streaming_persistence_and_exports(
    tmp_path: Path, test_settings: Settings
) -> None:
    test_settings.auto_load_samples = True
    app = create_app(custom_settings=test_settings)

    with TestClient(app) as client:
        from app.main import state

        state.embedder._use_fallback = True
        state.embedder.backend_name = "hashed-ngram-384d-offline"

        # 1. Verify sample workspace + SQLite workspaces
        ws_list = client.get("/api/workspaces").json()
        assert len(ws_list) == 1
        assert ws_list[0]["workspace_id"] == "default"
        assert ws_list[0]["document_count"] == 3

        # Create a custom workspace ("Tax & Invoices") and upload a CSV into it
        new_ws = client.post(
            "/api/workspaces",
            json={"name": "Tax & Invoices", "description": "Q3 tax filings"},
        )
        assert new_ws.status_code == 200
        tax_ws_id = new_ws.json()["workspace_id"]

        csv_bytes = b"Category,Amount\nFederal Estimated Tax,$42500\nState Tax,$8900\n"
        up_resp = client.post(
            f"/api/documents/upload?workspace_id={tax_ws_id}",
            files={"file": ("q3_tax.csv", io.BytesIO(csv_bytes), "text/csv")},
        )
        assert up_resp.status_code == 200
        tax_doc_id = up_resp.json()["doc_id"]

        # Query scoped to Tax workspace only retrieves from Tax workspace
        tax_q = client.post(
            "/api/query",
            json={
                "question": "What is the Federal Estimated Tax amount?",
                "workspace_id": tax_ws_id,
                "inference_mode": "local",
                "llm_provider": "extractive",
            },
        )
        assert tax_q.status_code == 200
        assert "$42500" in tax_q.json()["answer"]

        # Toggling off the only active doc in Tax workspace blocks querying
        tog = client.patch(f"/api/documents/{tax_doc_id}", json={"is_active": False})
        assert tog.status_code == 200 and tog.json()["is_active"] is False
        empty_q = client.post(
            "/api/query",
            json={"question": "Tax?", "workspace_id": tax_ws_id},
        )
        assert empty_q.status_code == 400

        # 2. One-Click Executive Summary & Contradiction Finder on default workspace
        exec_resp = client.post(
            "/api/workflows/executive-summary",
            json={"workspace_id": "default", "inference_mode": "local", "llm_provider": "extractive"},
        )
        assert exec_resp.status_code == 200, exec_resp.text
        exec_data = exec_resp.json()
        assert exec_data["workflow_mode"] == "executive_summary"
        assert len(exec_data["citations"]) >= 3
        assert exec_data["conversation_id"] is not None

        contra_resp = client.post(
            "/api/workflows/contradiction-finder",
            json={
                "workspace_id": "default",
                "conversation_id": exec_data["conversation_id"],
                "inference_mode": "local",
                "llm_provider": "extractive",
            },
        )
        assert contra_resp.status_code == 200, contra_resp.text
        assert contra_resp.json()["workflow_mode"] == "contradiction_finder"
        assert len(contra_resp.json()["document_groups"]) >= 2

        # 3. Streaming SSE endpoint (/api/query/stream)
        with client.stream(
            "POST",
            "/api/query/stream",
            json={
                "question": "What was Q3 FY2025 revenue and gross margin?",
                "workspace_id": "default",
                "conversation_id": exec_data["conversation_id"],
                "inference_mode": "local",
                "llm_provider": "extractive",
            },
        ) as stream_res:
            assert stream_res.status_code == 200
            raw_sse = "".join(stream_res.iter_text())
        assert "event: trace" in raw_sse
        assert "event: citations" in raw_sse
        assert "event: token" in raw_sse
        assert "event: claim_verified" in raw_sse
        assert "event: done" in raw_sse
        assert "$146.5M" in raw_sse

        # 4. Persistent SQLite conversation history
        conv_detail = client.get(f"/api/conversations/{exec_data['conversation_id']}").json()
        assert conv_detail["message_count"] == 6  # 3 turns * (user + assistant)

        # 5. Export Verified Report in Markdown, Word (.docx), and PDF
        md_exp = client.post(
            "/api/export/report",
            json={"format": "markdown", "conversation_id": exec_data["conversation_id"]},
        )
        assert md_exp.status_code == 200
        assert "# CitationRAG Verified Research Report" in md_exp.text
        assert "$146.5M" in md_exp.text

        docx_exp = client.post(
            "/api/export/report",
            json={"format": "docx", "conversation_id": exec_data["conversation_id"]},
        )
        assert docx_exp.status_code == 200
        parsed_docx = DocxDocument(io.BytesIO(docx_exp.content))
        assert any("$146.5M" in p.text for p in parsed_docx.paragraphs)

        pdf_exp = client.post(
            "/api/export/report",
            json={"format": "pdf", "conversation_id": exec_data["conversation_id"]},
        )
        assert pdf_exp.status_code == 200
        parsed_pdf = fitz.open(stream=pdf_exp.content, filetype="pdf")
        pdf_text = "\n".join(pg.get_text() for pg in parsed_pdf)
        parsed_pdf.close()
        assert "$146.5M" in pdf_text

    # 6. Verify SQLite persistence survives full app restart!
    app2 = create_app(custom_settings=test_settings)
    with TestClient(app2) as client2:
        ws_after = client2.get("/api/workspaces").json()
        assert len(ws_after) == 2
        convs_after = client2.get("/api/conversations?workspace_id=default").json()
        assert len(convs_after) == 1
        assert convs_after[0]["message_count"] == 6
