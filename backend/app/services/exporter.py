from __future__ import annotations

import io
import textwrap
from datetime import datetime, timezone

import pymupdf as fitz
from docx import Document as DocxDocument

from app.models import ExportFormat, QueryResponse


def _verdict_label(verdict: str, stripped: bool = False) -> str:
    if stripped or verdict == "unsupported":
        return "RED • UNSUPPORTED"
    if verdict == "partially_supported":
        return "AMBER • INFERRED"
    return "GREEN • VERIFIED"


def render_report_markdown(
    title: str,
    responses: list[QueryResponse],
    workspace_name: str = "Research Workspace",
) -> bytes:
    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Workspace:** {workspace_name}",
        f"- **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Turns Included:** {len(responses)}",
        "",
        "---",
        "",
    ]

    for idx, resp in enumerate(responses, start=1):
        lines.extend(
            [
                f"## {idx}. {resp.question}",
                "",
                f"**Mode:** `{resp.workflow_mode}` | **Overall Verdict:** `{_verdict_label(resp.overall_verdict)}` | **Hallucination Risk:** `{resp.hallucination_risk.upper()}` | **Engine:** `{resp.model_used}`",
                "",
                "### Verified Answer",
                "",
                resp.answer,
                "",
                "### Claim Verification Breakdown",
                "",
                "| # | Status | Score | Claim | Rationale |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for cl in resp.claims:
            claim_safe = cl.claim_text.replace("|", "\\|").replace("\n", " ")
            rat_safe = cl.rationale.replace("|", "\\|").replace("\n", " ")
            lines.append(
                f"| {cl.claim_id} | {_verdict_label(cl.verdict)} | {round(cl.support_score * 100)}% | {claim_safe} | {rat_safe} |"
            )

        if resp.stripped_claims:
            lines.extend(["", "### Stripped / Unsupported Claims", ""])
            for sc in resp.stripped_claims:
                lines.append(f"- **[STRIPPED]** {sc.claim_text} — _{sc.rationale}_")

        if resp.citations:
            lines.extend(["", "### Verified Source Footnotes", ""])
            for cit in resp.citations:
                quote_clean = cit.quote.replace("\n", " ")
                lines.append(
                    f"- **[{cit.citation_id}]** `{cit.filename}` (Page {cit.page_number}, {cit.chunk_kind}) — \"{quote_clean}\""
                )

        lines.extend(["", "---", ""])

    return "\n".join(lines).encode("utf-8")


def render_report_docx(
    title: str,
    responses: list[QueryResponse],
    workspace_name: str = "Research Workspace",
) -> bytes:
    doc = DocxDocument()
    doc.add_heading(title, level=0)
    meta = doc.add_paragraph()
    meta.add_run(f"Workspace: {workspace_name}  |  ").bold = True
    meta.add_run(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    for idx, resp in enumerate(responses, start=1):
        doc.add_heading(f"{idx}. {resp.question}", level=1)
        badge_para = doc.add_paragraph()
        badge_para.add_run(
            f"Workflow: {resp.workflow_mode} | Verdict: {_verdict_label(resp.overall_verdict)} | Risk: {resp.hallucination_risk.upper()} | Engine: {resp.model_used}"
        ).italic = True

        doc.add_heading("Verified Answer", level=2)
        doc.add_paragraph(resp.answer)

        if resp.claims:
            doc.add_heading("Traffic-Light Claim Verification", level=2)
            tbl = doc.add_table(rows=1, cols=4)
            hdr = tbl.rows[0].cells
            hdr[0].text = "Claim"
            hdr[1].text = "Status"
            hdr[2].text = "Confidence"
            hdr[3].text = "Rationale"
            for cl in resp.claims:
                row = tbl.add_row().cells
                row[0].text = cl.claim_text
                row[1].text = _verdict_label(cl.verdict)
                row[2].text = f"{round(cl.support_score * 100)}%"
                row[3].text = cl.rationale

        if resp.stripped_claims:
            doc.add_heading("Stripped / Unsupported Claims", level=2)
            for sc in resp.stripped_claims:
                doc.add_paragraph(
                    f"[STRIPPED] {sc.claim_text} — {sc.rationale}",
                    style="List Bullet",
                )

        if resp.citations:
            doc.add_heading("Verified Source Footnotes", level=2)
            for cit in resp.citations:
                doc.add_paragraph(
                    f"[{cit.citation_id}] {cit.filename} (Page {cit.page_number}, {cit.chunk_kind}): \"{cit.quote}\"",
                    style="List Bullet",
                )

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_report_pdf(
    title: str,
    responses: list[QueryResponse],
    workspace_name: str = "Research Workspace",
) -> bytes:
    """Render a clean multi-page PDF report using PyMuPDF."""
    doc = fitz.open()
    page_w, page_h = 612.0, 792.0
    margin_x, margin_top, margin_bottom = 48.0, 50.0, 52.0
    line_height = 14.5

    page = doc.new_page(width=page_w, height=page_h)
    y = margin_top

    def ensure_space(needed: float) -> None:
        nonlocal page, y
        if y + needed > page_h - margin_bottom:
            page = doc.new_page(width=page_w, height=page_h)
            y = margin_top

    def write_block(text: str, fontsize: float = 10.5, bold: bool = False, indent: float = 0.0) -> None:
        nonlocal y
        max_chars = max(38, int((page_w - 2 * margin_x - indent) / (fontsize * 0.52)))
        for raw_line in text.splitlines() or [""]:
            wrapped = textwrap.wrap(raw_line, width=max_chars) or [""]
            for line in wrapped:
                ensure_space(line_height + 4)
                page.insert_text(
                    fitz.Point(margin_x + indent, y),
                    line,
                    fontsize=fontsize,
                    fontname="helv" if not bold else "hebo",
                )
                y += line_height * (fontsize / 10.5)
        y += 4.0

    write_block(title, fontsize=16, bold=True)
    write_block(
        f"Workspace: {workspace_name} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        fontsize=9.5,
    )
    y += 6.0

    for idx, resp in enumerate(responses, start=1):
        write_block(f"{idx}. {resp.question}", fontsize=12.5, bold=True)
        write_block(
            f"Verdict: {_verdict_label(resp.overall_verdict)} | Risk: {resp.hallucination_risk.upper()} | Mode: {resp.workflow_mode}",
            fontsize=9.5,
        )
        write_block("Answer:", fontsize=10.5, bold=True)
        write_block(resp.answer, fontsize=10.0, indent=8.0)

        if resp.claims:
            write_block("Claim Verification:", fontsize=10.5, bold=True)
            for cl in resp.claims:
                write_block(
                    f"- [{_verdict_label(cl.verdict)} | {round(cl.support_score * 100)}%] {cl.claim_text}",
                    fontsize=9.5,
                    indent=10.0,
                )

        if resp.stripped_claims:
            write_block("Stripped Unsupported Claims:", fontsize=10.5, bold=True)
            for sc in resp.stripped_claims:
                write_block(
                    f"- [STRIPPED] {sc.claim_text} ({sc.rationale})",
                    fontsize=9.5,
                    indent=10.0,
                )

        if resp.citations:
            write_block("Footnotes:", fontsize=10.5, bold=True)
            for cit in resp.citations:
                write_block(
                    f"[{cit.citation_id}] {cit.filename} (p.{cit.page_number}): \"{cit.quote}\"",
                    fontsize=9.0,
                    indent=10.0,
                )
        y += 8.0

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def export_verified_report(
    fmt: ExportFormat,
    title: str,
    responses: list[QueryResponse],
    workspace_name: str = "Research Workspace",
) -> tuple[bytes, str, str]:
    """Return (file_bytes, media_type, file_extension) for the requested export format."""
    if fmt == "docx":
        return (
            render_report_docx(title, responses, workspace_name),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "docx",
        )
    if fmt == "pdf":
        return (
            render_report_pdf(title, responses, workspace_name),
            "application/pdf",
            "pdf",
        )
    return (
        render_report_markdown(title, responses, workspace_name),
        "text/markdown; charset=utf-8",
        "md",
    )
