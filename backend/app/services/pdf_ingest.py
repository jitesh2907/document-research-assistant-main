from __future__ import annotations

import re
from pathlib import Path
import pymupdf as fitz

from app.models import BoundingBox, ParagraphChunk
from app.services.ocr_service import OCRService


_WHITESPACE_RE = re.compile(r"\s+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'])")
_FIGURE_RE = re.compile(r"^(?:fig(?:ure)?|chart|diagram|exhibit)\s*\d+[:.\s-]", re.IGNORECASE)


def _clean_text(text: str) -> str:
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def _normalize_rect(rect: fitz.Rect, width: float, height: float) -> BoundingBox:
    w = max(width, 1.0)
    h = max(height, 1.0)
    return BoundingBox(
        x0=round(max(0.0, min(1.0, rect.x0 / w)), 5),
        y0=round(max(0.0, min(1.0, rect.y0 / h)), 5),
        x1=round(max(0.0, min(1.0, rect.x1 / w)), 5),
        y1=round(max(0.0, min(1.0, rect.y1 / h)), 5),
    )


def _merge_boxes(boxes: list[BoundingBox]) -> BoundingBox:
    return BoundingBox(
        x0=min(b.x0 for b in boxes),
        y0=min(b.y0 for b in boxes),
        x1=max(b.x1 for b in boxes),
        y1=max(b.y1 for b in boxes),
    )


def rows_to_markdown_table(rows: list[list[str | None]]) -> str:
    """Convert a 2D table grid into clean GitHub-Flavored Markdown."""
    cleaned_rows: list[list[str]] = []
    for row in rows:
        cells = [_WHITESPACE_RE.sub(" ", str(c or "")).strip().replace("|", "\\|") for c in row]
        if any(cells):
            cleaned_rows.append(cells)
    if not cleaned_rows:
        return ""
    col_count = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_count - len(r)) for r in cleaned_rows]
    header = "| " + " | ".join(padded[0]) + " |"
    sep = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, sep, *body])


def _overlap_ratio(inner: BoundingBox, outer: BoundingBox) -> float:
    ix0 = max(inner.x0, outer.x0)
    iy0 = max(inner.y0, outer.y0)
    ix1 = min(inner.x1, outer.x1)
    iy1 = min(inner.y1, outer.y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    inter_area = (ix1 - ix0) * (iy1 - iy0)
    inner_area = max(1e-8, (inner.x1 - inner.x0) * (inner.y1 - inner.y0))
    return inter_area / inner_area


def _split_long_paragraph(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    sentences = _SENTENCE_SPLIT_RE.split(text)
    if len(sentences) <= 1:
        words = text.split(" ")
        parts: list[str] = []
        current: list[str] = []
        cur_len = 0
        for word in words:
            if cur_len + len(word) + 1 > max_chars and current:
                parts.append(" ".join(current))
                current = [word]
                cur_len = len(word)
            else:
                current.append(word)
                cur_len += len(word) + 1
        if current:
            parts.append(" ".join(current))
        return parts

    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if buf_len + len(sent) + 1 > max_chars and buf:
            chunks.append(" ".join(buf))
            buf = [sent]
            buf_len = len(sent)
        else:
            buf.append(sent)
            buf_len += len(sent) + 1
    if buf:
        chunks.append(" ".join(buf))
    return chunks


def _search_phrase_rects(
    page: fitz.Page,
    snippet: str,
    width: float,
    height: float,
) -> list[BoundingBox]:
    cleaned = _WHITESPACE_RE.sub(" ", snippet).strip()
    if len(cleaned) < 12:
        return []
    probes = [cleaned[:90]]
    if len(cleaned) > 120:
        probes.append(cleaned[-90:])

    found: list[BoundingBox] = []
    for probe in probes:
        rects = page.search_for(probe)
        for r in rects:
            found.append(_normalize_rect(r, width, height))
    return found


def extract_pdf_paragraphs(
    pdf_path: Path,
    doc_id: str,
    filename: str,
    max_chars: int = 1200,
    min_chars: int = 30,
    ocr_service: OCRService | None = None,
) -> tuple[str, int, list[ParagraphChunk], dict[str, int]]:
    """Extract PDF paragraphs, Markdown tables, figures, and OCR fallback with normalized bboxes."""
    doc = fitz.open(str(pdf_path))
    ocr = ocr_service or OCRService()
    ocr_pages = 0
    table_count = 0

    try:
        title = (doc.metadata.get("title") or "").strip() or Path(filename).stem
        page_count = doc.page_count
        chunks: list[ParagraphChunk] = []

        for page_idx in range(page_count):
            page = doc[page_idx]
            page_num = page_idx + 1
            width = float(page.rect.width)
            height = float(page.rect.height)
            para_counter = 0

            # 1. Detect structured tables first so we preserve columns/rows as Markdown.
            table_boxes: list[BoundingBox] = []
            try:
                table_finder = page.find_tables()
                for t_idx, table in enumerate(getattr(table_finder, "tables", [])):
                    rows = table.extract()
                    md_table = rows_to_markdown_table(rows)
                    if not md_table:
                        continue
                    t_rect = fitz.Rect(table.bbox)
                    norm_tbox = _normalize_rect(t_rect, width, height)
                    table_boxes.append(norm_tbox)
                    table_count += 1
                    chunks.append(
                        ParagraphChunk(
                            chunk_id=f"{doc_id}:p{page_num}:para{para_counter}",
                            doc_id=doc_id,
                            filename=filename,
                            page_number=page_num,
                            paragraph_index=para_counter,
                            text=md_table,
                            bbox=norm_tbox,
                            rects=[norm_tbox],
                            page_width=width,
                            page_height=height,
                            char_count=len(md_table),
                            chunk_kind="table",
                            section_label=f"Table {t_idx + 1}",
                            ocr_used=False,
                        )
                    )
                    para_counter += 1
            except Exception:
                # Non-fatal if a PDF page has malformed table drawings.
                pass

            # 2. Extract non-table text blocks in reading order.
            raw_blocks = page.get_text("blocks")
            text_blocks = [
                b for b in raw_blocks if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()
            ]
            text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))

            selectable_chars = sum(len(_clean_text(str(b[4]))) for b in text_blocks)

            # 3. OCR fallback for scanned PDF pages with virtually zero selectable text.
            if selectable_chars < 15:
                pix = page.get_pixmap(dpi=180, alpha=False)
                ocr_blocks = ocr.extract_text_blocks(pix.tobytes("png"))
                if ocr_blocks:
                    ocr_pages += 1
                    for ob in ocr_blocks:
                        cleaned_ocr = _clean_text(ob.text)
                        if len(cleaned_ocr) < min_chars:
                            continue
                        chunks.append(
                            ParagraphChunk(
                                chunk_id=f"{doc_id}:p{page_num}:para{para_counter}",
                                doc_id=doc_id,
                                filename=filename,
                                page_number=page_num,
                                paragraph_index=para_counter,
                                text=cleaned_ocr,
                                bbox=ob.bbox,
                                rects=[ob.bbox],
                                page_width=width,
                                page_height=height,
                                char_count=len(cleaned_ocr),
                                chunk_kind="ocr",
                                section_label="OCR Scanned Page",
                                ocr_used=True,
                            )
                        )
                        para_counter += 1
                continue

            pending_text: list[str] = []
            pending_boxes: list[BoundingBox] = []

            def flush_pending() -> None:
                nonlocal para_counter, pending_text, pending_boxes
                if not pending_text:
                    return
                merged_text = _clean_text(" ".join(pending_text))
                merged_boxes = list(pending_boxes)
                pending_text = []
                pending_boxes = []

                if len(merged_text) < min_chars:
                    return

                chunk_kind = "figure" if _FIGURE_RE.match(merged_text) else "paragraph"
                section_label = "Figure Caption" if chunk_kind == "figure" else ""

                sub_texts = _split_long_paragraph(merged_text, max_chars=max_chars)
                for sub in sub_texts:
                    if len(sub) < min_chars:
                        continue
                    sub_rects = (
                        _search_phrase_rects(page, sub, width, height)
                        if len(sub_texts) > 1
                        else []
                    )
                    rects = sub_rects if sub_rects else merged_boxes
                    bbox = _merge_boxes(rects)
                    chunks.append(
                        ParagraphChunk(
                            chunk_id=f"{doc_id}:p{page_num}:para{para_counter}",
                            doc_id=doc_id,
                            filename=filename,
                            page_number=page_num,
                            paragraph_index=para_counter,
                            text=sub,
                            bbox=bbox,
                            rects=rects,
                            page_width=width,
                            page_height=height,
                            char_count=len(sub),
                            chunk_kind=chunk_kind,
                            section_label=section_label,
                            ocr_used=False,
                        )
                    )
                    para_counter += 1

            for block in text_blocks:
                x0, y0, x1, y1, raw_text = (
                    float(block[0]),
                    float(block[1]),
                    float(block[2]),
                    float(block[3]),
                    str(block[4]),
                )
                cleaned = _clean_text(raw_text)
                if not cleaned:
                    continue
                box = _normalize_rect(fitz.Rect(x0, y0, x1, y1), width, height)

                # Skip text already captured inside a Markdown table block.
                if any(_overlap_ratio(box, tb) > 0.55 for tb in table_boxes):
                    continue

                if pending_text and (
                    len(" ".join(pending_text)) < 120
                    and len(" ".join(pending_text)) + len(cleaned) <= max_chars
                ):
                    pending_text.append(cleaned)
                    pending_boxes.append(box)
                else:
                    flush_pending()
                    pending_text = [cleaned]
                    pending_boxes = [box]

            flush_pending()

            if para_counter == 0 and text_blocks:
                combined = _clean_text(" ".join(str(b[4]) for b in text_blocks))
                if combined:
                    boxes = [
                        _normalize_rect(fitz.Rect(b[0], b[1], b[2], b[3]), width, height)
                        for b in text_blocks
                    ]
                    chunks.append(
                        ParagraphChunk(
                            chunk_id=f"{doc_id}:p{page_num}:para0",
                            doc_id=doc_id,
                            filename=filename,
                            page_number=page_num,
                            paragraph_index=0,
                            text=combined[:max_chars],
                            bbox=_merge_boxes(boxes),
                            rects=boxes,
                            page_width=width,
                            page_height=height,
                            char_count=min(len(combined), max_chars),
                        )
                    )

        return title, page_count, chunks, {"ocr_pages": ocr_pages, "table_count": table_count}
    finally:
        doc.close()


def find_quote_bounding_boxes(
    pdf_path: Path,
    page_number: int,
    quote: str,
) -> list[BoundingBox]:
    """Find exact normalized bounding boxes on a PDF page for a cited quote."""
    cleaned = _WHITESPACE_RE.sub(" ", quote).strip()
    if len(cleaned) < 8 or not pdf_path.exists():
        return []

    doc = fitz.open(str(pdf_path))
    try:
        if page_number < 1 or page_number > doc.page_count:
            return []
        page = doc[page_number - 1]
        width = float(page.rect.width)
        height = float(page.rect.height)

        rects = page.search_for(cleaned)
        if not rects and len(cleaned) > 64:
            words = cleaned.split(" ")
            for span in (12, 8, 5):
                if len(words) >= span:
                    rects = page.search_for(" ".join(words[:span]))
                    if rects:
                        break
        return [_normalize_rect(r, width, height) for r in rects]
    finally:
        doc.close()


def render_page_png(pdf_path: Path, page_number: int, dpi: int = 150) -> bytes:
    """Render a PDF page to PNG bytes for preview or fallback viewers."""
    doc = fitz.open(str(pdf_path))
    try:
        if page_number < 1 or page_number > doc.page_count:
            raise ValueError(f"Page {page_number} out of range (1..{doc.page_count})")
        page = doc[page_number - 1]
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()
