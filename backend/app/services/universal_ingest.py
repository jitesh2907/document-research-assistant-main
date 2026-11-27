from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup
from PIL import Image

from app.models import BoundingBox, ChunkKind, ParagraphChunk
from app.services.ocr_service import OCRService
from app.services.pdf_ingest import extract_pdf_paragraphs, rows_to_markdown_table


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tiff", ".tif", ".bmp"}
SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".csv",
    ".md",
    ".markdown",
    ".txt",
    *IMAGE_EXTENSIONS,
}

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


@dataclass
class IngestedDocumentResult:
    title: str
    source_type: str
    page_count: int
    chunks: list[ParagraphChunk]
    ocr_pages: int = 0
    table_count: int = 0
    source_url: str | None = None


def _virtual_bbox(index_on_page: int, total_on_page: int = 6) -> BoundingBox:
    step = 1.0 / max(1, total_on_page)
    y0 = round(min(0.9, index_on_page * step + 0.02), 4)
    y1 = round(min(0.98, y0 + step * 0.85), 4)
    return BoundingBox(x0=0.05, y0=y0, x1=0.95, y1=y1)


def _paginate_entries(
    doc_id: str,
    filename: str,
    entries: list[tuple[str, ChunkKind, str]],
    per_page: int = 6,
) -> tuple[int, list[ParagraphChunk]]:
    if not entries:
        return 1, []
    chunks: list[ParagraphChunk] = []
    total_pages = (len(entries) + per_page - 1) // per_page
    for idx, (text, kind, label) in enumerate(entries):
        page_num = (idx // per_page) + 1
        para_idx = idx % per_page
        bbox = _virtual_bbox(para_idx, min(per_page, len(entries) - (page_num - 1) * per_page))
        chunks.append(
            ParagraphChunk(
                chunk_id=f"{doc_id}:p{page_num}:para{para_idx}",
                doc_id=doc_id,
                filename=filename,
                page_number=page_num,
                paragraph_index=para_idx,
                text=text,
                bbox=bbox,
                rects=[bbox],
                char_count=len(text),
                chunk_kind=kind,
                section_label=label,
                ocr_used=(kind == "ocr"),
            )
        )
    return total_pages, chunks


def extract_docx(file_path: Path, doc_id: str, filename: str) -> IngestedDocumentResult:
    from docx import Document as DocxDocument
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = DocxDocument(str(file_path))
    entries: list[tuple[str, ChunkKind, str]] = []
    table_count = 0
    title = Path(filename).stem

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if len(text) >= 15:
                if title == Path(filename).stem and para.style and "Heading" in para.style.name:
                    title = text[:120]
                entries.append((text, "paragraph", para.style.name if para.style else ""))
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            rows = [[cell.text.strip() for cell in row.cells] for row in tbl.rows]
            md = rows_to_markdown_table(rows)
            if md:
                table_count += 1
                entries.append((md, "table", f"Table {table_count}"))

    page_count, chunks = _paginate_entries(doc_id, filename, entries, per_page=6)
    return IngestedDocumentResult(
        title=title,
        source_type="docx",
        page_count=page_count,
        chunks=chunks,
        table_count=table_count,
    )


def extract_pptx(file_path: Path, doc_id: str, filename: str) -> IngestedDocumentResult:
    from pptx import Presentation

    prs = Presentation(str(file_path))
    chunks: list[ParagraphChunk] = []
    table_count = 0
    title = Path(filename).stem

    for slide_idx, slide in enumerate(prs.slides, start=1):
        slide_title = ""
        if slide.shapes.title and slide.shapes.title.text:
            slide_title = slide.shapes.title.text.strip()
            if slide_idx == 1 and slide_title:
                title = slide_title

        para_idx = 0
        text_parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_table:
                rows = [
                    [cell.text.strip() for cell in row.cells]
                    for row in shape.table.rows
                ]
                md = rows_to_markdown_table(rows)
                if md:
                    table_count += 1
                    bbox = _virtual_bbox(para_idx, 4)
                    chunks.append(
                        ParagraphChunk(
                            chunk_id=f"{doc_id}:p{slide_idx}:para{para_idx}",
                            doc_id=doc_id,
                            filename=filename,
                            page_number=slide_idx,
                            paragraph_index=para_idx,
                            text=md,
                            bbox=bbox,
                            rects=[bbox],
                            char_count=len(md),
                            chunk_kind="table",
                            section_label=f"Slide {slide_idx} Table",
                        )
                    )
                    para_idx += 1
            elif shape.has_text_frame:
                lines = [p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip()]
                if lines:
                    text_parts.append(" ".join(lines))

        combined = " — ".join(text_parts).strip()
        if combined:
            bbox = _virtual_bbox(para_idx, 4)
            chunks.append(
                ParagraphChunk(
                    chunk_id=f"{doc_id}:p{slide_idx}:para{para_idx}",
                    doc_id=doc_id,
                    filename=filename,
                    page_number=slide_idx,
                    paragraph_index=para_idx,
                    text=combined,
                    bbox=bbox,
                    rects=[bbox],
                    char_count=len(combined),
                    chunk_kind="slide",
                    section_label=f"Slide {slide_idx}" + (f": {slide_title}" if slide_title else ""),
                )
            )

    return IngestedDocumentResult(
        title=title,
        source_type="pptx",
        page_count=max(1, len(prs.slides)),
        chunks=chunks,
        table_count=table_count,
    )


def _chunk_tabular_rows(
    rows: list[list[str]],
    doc_id: str,
    filename: str,
    page_number: int,
    label_prefix: str,
    rows_per_chunk: int = 20,
) -> list[ParagraphChunk]:
    non_empty = [r for r in rows if any(str(c or "").strip() for c in r)]
    if not non_empty:
        return []
    header = non_empty[0]
    data_rows = non_empty[1:] if len(non_empty) > 1 else []
    if not data_rows:
        md = rows_to_markdown_table([header])
        bbox = _virtual_bbox(0, 1)
        return [
            ParagraphChunk(
                chunk_id=f"{doc_id}:p{page_number}:para0",
                doc_id=doc_id,
                filename=filename,
                page_number=page_number,
                paragraph_index=0,
                text=md,
                bbox=bbox,
                rects=[bbox],
                char_count=len(md),
                chunk_kind="table",
                section_label=label_prefix,
            )
        ]

    chunks: list[ParagraphChunk] = []
    num_slices = (len(data_rows) + rows_per_chunk - 1) // rows_per_chunk
    for slice_idx in range(num_slices):
        batch = data_rows[slice_idx * rows_per_chunk : (slice_idx + 1) * rows_per_chunk]
        md = rows_to_markdown_table([header, *batch])
        bbox = _virtual_bbox(slice_idx, num_slices)
        chunks.append(
            ParagraphChunk(
                chunk_id=f"{doc_id}:p{page_number}:para{slice_idx}",
                doc_id=doc_id,
                filename=filename,
                page_number=page_number,
                paragraph_index=slice_idx,
                text=md,
                bbox=bbox,
                rects=[bbox],
                char_count=len(md),
                chunk_kind="table",
                section_label=f"{label_prefix} (Rows {slice_idx * rows_per_chunk + 1}-{slice_idx * rows_per_chunk + len(batch)})",
            )
        )
    return chunks


def extract_xlsx(file_path: Path, doc_id: str, filename: str) -> IngestedDocumentResult:
    from openpyxl import load_workbook

    wb = load_workbook(str(file_path), data_only=True)
    chunks: list[ParagraphChunk] = []
    for sheet_idx, sheet_name in enumerate(wb.sheetnames, start=1):
        ws = wb[sheet_name]
        rows = [[str(cell or "") for cell in row] for row in ws.iter_rows(values_only=True)]
        chunks.extend(
            _chunk_tabular_rows(
                rows=rows,
                doc_id=doc_id,
                filename=filename,
                page_number=sheet_idx,
                label_prefix=f"Sheet: {sheet_name}",
            )
        )
    return IngestedDocumentResult(
        title=Path(filename).stem,
        source_type="xlsx",
        page_count=max(1, len(wb.sheetnames)),
        chunks=chunks,
        table_count=len(chunks),
    )


def extract_csv(file_path: Path, doc_id: str, filename: str) -> IngestedDocumentResult:
    text = file_path.read_text(encoding="utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = [list(r) for r in reader]
    chunks = _chunk_tabular_rows(
        rows=rows,
        doc_id=doc_id,
        filename=filename,
        page_number=1,
        label_prefix="CSV Table",
    )
    return IngestedDocumentResult(
        title=Path(filename).stem,
        source_type="csv",
        page_count=1,
        chunks=chunks,
        table_count=len(chunks),
    )


def extract_plain_text(
    text: str,
    doc_id: str,
    filename: str,
    source_type: str = "text",
) -> IngestedDocumentResult:
    blocks = [b.strip() for b in re.split(r"\n\s*\n+", text) if len(b.strip()) >= 20]
    entries: list[tuple[str, ChunkKind, str]] = []
    title = Path(filename).stem
    current_section = ""

    for blk in blocks:
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", blk)
        if heading_match:
            current_section = heading_match.group(2).strip()
            if title == Path(filename).stem:
                title = current_section[:120]
            continue
        entries.append((blk, "paragraph", current_section))

    if not entries and text.strip():
        entries.append((text.strip(), "paragraph", ""))

    page_count, chunks = _paginate_entries(doc_id, filename, entries, per_page=6)
    return IngestedDocumentResult(
        title=title,
        source_type=source_type,
        page_count=page_count,
        chunks=chunks,
    )


def extract_image(
    file_path: Path,
    doc_id: str,
    filename: str,
    ocr_service: OCRService | None = None,
) -> IngestedDocumentResult:
    ocr = ocr_service or OCRService()
    raw = file_path.read_bytes()
    img = Image.open(io.BytesIO(raw))
    width, height = img.size
    ocr_blocks = ocr.extract_text_blocks(raw)

    chunks: list[ParagraphChunk] = []
    for idx, ob in enumerate(ocr_blocks):
        if len(ob.text.strip()) < 10:
            continue
        chunks.append(
            ParagraphChunk(
                chunk_id=f"{doc_id}:p1:para{idx}",
                doc_id=doc_id,
                filename=filename,
                page_number=1,
                paragraph_index=idx,
                text=ob.text.strip(),
                bbox=ob.bbox,
                rects=[ob.bbox],
                page_width=float(width),
                page_height=float(height),
                char_count=len(ob.text.strip()),
                chunk_kind="ocr",
                section_label="OCR Image Region",
                ocr_used=True,
            )
        )

    return IngestedDocumentResult(
        title=Path(filename).stem,
        source_type="image",
        page_count=1,
        chunks=chunks,
        ocr_pages=1 if chunks else 0,
    )


def ingest_file_by_extension(
    file_path: Path,
    doc_id: str,
    filename: str,
    max_chars: int = 1200,
    min_chars: int = 30,
    ocr_service: OCRService | None = None,
) -> IngestedDocumentResult:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        title, page_count, chunks, stats = extract_pdf_paragraphs(
            pdf_path=file_path,
            doc_id=doc_id,
            filename=filename,
            max_chars=max_chars,
            min_chars=min_chars,
            ocr_service=ocr_service,
        )
        return IngestedDocumentResult(
            title=title,
            source_type="pdf",
            page_count=page_count,
            chunks=chunks,
            ocr_pages=stats["ocr_pages"],
            table_count=stats["table_count"],
        )
    if ext == ".docx":
        return extract_docx(file_path, doc_id, filename)
    if ext == ".pptx":
        return extract_pptx(file_path, doc_id, filename)
    if ext == ".xlsx":
        return extract_xlsx(file_path, doc_id, filename)
    if ext == ".csv":
        return extract_csv(file_path, doc_id, filename)
    if ext in (".md", ".markdown"):
        return extract_plain_text(
            file_path.read_text(encoding="utf-8", errors="replace"),
            doc_id,
            filename,
            source_type="markdown",
        )
    if ext == ".txt":
        return extract_plain_text(
            file_path.read_text(encoding="utf-8", errors="replace"),
            doc_id,
            filename,
            source_type="text",
        )
    if ext in IMAGE_EXTENSIONS:
        return extract_image(file_path, doc_id, filename, ocr_service=ocr_service)
    raise ValueError(f"Unsupported file extension: {ext}")


def extract_youtube_video_id(url: str) -> str | None:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        vid = parsed.path.strip("/").split("/")[0]
        return vid if _YOUTUBE_ID_RE.match(vid) else None
    if "youtube.com" in host:
        qs = parse_qs(parsed.query)
        if "v" in qs and _YOUTUBE_ID_RE.match(qs["v"][0]):
            return qs["v"][0]
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live") and _YOUTUBE_ID_RE.match(parts[1]):
            return parts[1]
    return None


def _format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}" if hrs else f"{mins:02d}:{secs:02d}"


async def ingest_url_source(
    url: str,
    doc_id: str,
    custom_title: str | None = None,
) -> IngestedDocumentResult:
    yt_id = extract_youtube_video_id(url)
    if yt_id:
        return _ingest_youtube_transcript(yt_id, url, doc_id, custom_title)

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(
            url,
            headers={"User-Agent": "CitationRAG/1.0 (+local-research-assistant)"},
        )
        resp.raise_for_status()
        html = resp.text

    return parse_html_to_document(html, url=url, doc_id=doc_id, custom_title=custom_title)


def parse_html_to_document(
    html: str,
    url: str,
    doc_id: str,
    custom_title: str | None = None,
) -> IngestedDocumentResult:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    title = (custom_title or "").strip()
    if not title:
        title = (soup.title.string.strip() if soup.title and soup.title.string else "") or urlparse(url).netloc

    entries: list[tuple[str, ChunkKind, str]] = []
    table_count = 0
    current_heading = ""

    for elem in soup.find_all(["h1", "h2", "h3", "p", "li", "table"]):
        if elem.name in ("h1", "h2", "h3"):
            current_heading = elem.get_text(" ", strip=True)
            continue
        if elem.name == "table":
            rows = [
                [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                for tr in elem.find_all("tr")
            ]
            md = rows_to_markdown_table(rows)
            if md:
                table_count += 1
                entries.append((md, "table", current_heading or f"Table {table_count}"))
            continue
        # Skip paragraphs nested inside tables to avoid duplication.
        if elem.find_parent("table") is not None:
            continue
        txt = elem.get_text(" ", strip=True)
        if len(txt) >= 25:
            entries.append((txt, "paragraph", current_heading))

    filename = f"{re.sub(r'[^a-zA-Z0-9._-]+', '_', title)[:60]}.url"
    page_count, chunks = _paginate_entries(doc_id, filename, entries, per_page=6)
    return IngestedDocumentResult(
        title=title,
        source_type="url",
        page_count=page_count,
        chunks=chunks,
        table_count=table_count,
        source_url=url,
    )


def _ingest_youtube_transcript(
    video_id: str,
    url: str,
    doc_id: str,
    custom_title: str | None = None,
) -> IngestedDocumentResult:
    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()
    if hasattr(api, "fetch"):
        fetched = api.fetch(video_id)
        snippets = [
            {"text": s.text, "start": s.start}
            for s in fetched
        ]
    else:
        snippets = YouTubeTranscriptApi.get_transcript(video_id)

    entries: list[tuple[str, ChunkKind, str]] = []
    buf: list[str] = []
    start_ts = 0.0
    for item in snippets:
        txt = str(item.get("text", "")).strip()
        if not txt:
            continue
        if not buf:
            start_ts = float(item.get("start", 0.0))
        buf.append(txt)
        if len(" ".join(buf)) >= 550:
            label = f"Timestamp {_format_timestamp(start_ts)}"
            entries.append((f"[{_format_timestamp(start_ts)}] " + " ".join(buf), "transcript", label))
            buf = []
    if buf:
        label = f"Timestamp {_format_timestamp(start_ts)}"
        entries.append((f"[{_format_timestamp(start_ts)}] " + " ".join(buf), "transcript", label))

    title = (custom_title or "").strip() or f"YouTube Video ({video_id})"
    page_count, chunks = _paginate_entries(doc_id, f"youtube_{video_id}.txt", entries, per_page=6)
    return IngestedDocumentResult(
        title=title,
        source_type="youtube",
        page_count=page_count,
        chunks=chunks,
        source_url=url,
    )
