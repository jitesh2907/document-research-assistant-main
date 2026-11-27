from __future__ import annotations

import io
import logging
import shutil
from dataclasses import dataclass

import numpy as np
from PIL import Image

from app.models import BoundingBox

logger = logging.getLogger(__name__)


@dataclass
class OCRBlock:
    text: str
    bbox: BoundingBox
    confidence: float = 1.0


class OCRService:
    """Multi-backend OCR fallback using RapidOCR (ONNX) or system Tesseract if available."""

    def __init__(self) -> None:
        self._rapidocr = None
        self._rapidocr_checked = False
        self.backend_name = self._detect_backend()

    def _detect_backend(self) -> str:
        try:
            import rapidocr_onnxruntime  # noqa: F401

            return "rapidocr-onnxruntime"
        except Exception:
            if shutil.which("tesseract"):
                return "tesseract"
            return "unavailable"

    def _get_rapidocr(self):
        if not self._rapidocr_checked:
            self._rapidocr_checked = True
            try:
                from rapidocr_onnxruntime import RapidOCR

                self._rapidocr = RapidOCR()
                self.backend_name = "rapidocr-onnxruntime"
            except Exception as exc:
                logger.warning("RapidOCR initialization failed: %s", exc)
                self._rapidocr = None
        return self._rapidocr

    def extract_text_blocks(self, image_bytes: bytes) -> list[OCRBlock]:
        """Extract text lines/blocks with normalized [0, 1] bounding boxes from image bytes."""
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        width, height = img.size
        w = max(float(width), 1.0)
        h = max(float(height), 1.0)

        engine = self._get_rapidocr()
        if engine is not None:
            try:
                arr = np.asarray(img)
                result, _ = engine(arr)
                if not result:
                    return []
                blocks: list[OCRBlock] = []
                for item in result:
                    # RapidOCR returns [4-point polygon, text, confidence]
                    poly, text, conf = item[0], str(item[1]).strip(), float(item[2])
                    if not text:
                        continue
                    xs = [float(pt[0]) for pt in poly]
                    ys = [float(pt[1]) for pt in poly]
                    bbox = BoundingBox(
                        x0=round(max(0.0, min(1.0, min(xs) / w)), 5),
                        y0=round(max(0.0, min(1.0, min(ys) / h)), 5),
                        x1=round(max(0.0, min(1.0, max(xs) / w)), 5),
                        y1=round(max(0.0, min(1.0, max(ys) / h)), 5),
                    )
                    blocks.append(OCRBlock(text=text, bbox=bbox, confidence=conf))
                return self._group_lines_into_paragraphs(blocks)
            except Exception as exc:
                logger.warning("RapidOCR extraction failed: %s", exc)

        # Optional system tesseract fallback if present
        if shutil.which("tesseract"):
            try:
                import subprocess
                import tempfile
                from pathlib import Path

                with tempfile.TemporaryDirectory() as td:
                    img_path = Path(td) / "page.png"
                    img.save(img_path)
                    proc = subprocess.run(
                        ["tesseract", str(img_path), "stdout", "--psm", "3"],
                        capture_output=True,
                        text=True,
                        timeout=25,
                    )
                    text = proc.stdout.strip()
                    if text:
                        return [
                            OCRBlock(
                                text=para.strip(),
                                bbox=BoundingBox(x0=0.05, y0=0.05, x1=0.95, y1=0.95),
                                confidence=0.8,
                            )
                            for para in text.split("\n\n")
                            if para.strip()
                        ]
            except Exception as exc:
                logger.warning("Tesseract OCR fallback failed: %s", exc)

        return []

    @staticmethod
    def _group_lines_into_paragraphs(blocks: list[OCRBlock]) -> list[OCRBlock]:
        """Group vertically close OCR lines into coherent paragraphs with merged bboxes."""
        if not blocks:
            return []
        blocks.sort(key=lambda b: (b.bbox.y0, b.bbox.x0))
        grouped: list[OCRBlock] = []
        current_texts: list[str] = [blocks[0].text]
        cur_box = blocks[0].bbox
        confs: list[float] = [blocks[0].confidence]

        for blk in blocks[1:]:
            vertical_gap = blk.bbox.y0 - cur_box.y1
            line_height = max(0.012, cur_box.y1 - cur_box.y0)
            if vertical_gap <= max(0.035, line_height * 1.8) and len(" ".join(current_texts)) < 900:
                current_texts.append(blk.text)
                cur_box = BoundingBox(
                    x0=min(cur_box.x0, blk.bbox.x0),
                    y0=min(cur_box.y0, blk.bbox.y0),
                    x1=max(cur_box.x1, blk.bbox.x1),
                    y1=max(cur_box.y1, blk.bbox.y1),
                )
                confs.append(blk.confidence)
            else:
                grouped.append(
                    OCRBlock(
                        text=" ".join(current_texts).strip(),
                        bbox=cur_box,
                        confidence=sum(confs) / len(confs),
                    )
                )
                current_texts = [blk.text]
                cur_box = blk.bbox
                confs = [blk.confidence]

        grouped.append(
            OCRBlock(
                text=" ".join(current_texts).strip(),
                bbox=cur_box,
                confidence=sum(confs) / len(confs),
            )
        )
        return grouped
