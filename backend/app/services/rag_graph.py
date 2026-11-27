from __future__ import annotations

import asyncio
import re
import time
from collections.abc import AsyncIterator
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.config import Settings
from app.models import (
    Citation,
    ClaimVerification,
    DocumentCitationGroup,
    PipelineStepTrace,
    QueryResponse,
    VerdictType,
    WorkflowMode,
)
from app.services.embeddings import cosine_similarity
from app.services.hybrid_store import HybridStore, RetrievedChunk
from app.services.llm_client import LLMClient
from app.services.pdf_ingest import find_quote_bounding_boxes


_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "as", "is", "are", "was", "were", "be", "been", "being",
    "that", "this", "these", "those", "it", "its", "which", "who", "whom", "what",
    "how", "when", "where", "why", "do", "does", "did", "can", "could", "would",
    "should", "may", "might", "will", "shall", "both", "between", "compare",
    "compared", "versus", "vs", "across", "about", "into", "than", "then",
}

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?")
_CITATION_TAG_RE = re.compile(r"\[(\d+)\]")


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in _TOKEN_RE.findall(text.lower())
        if tok not in _STOPWORDS and len(tok) > 1
    }


def _split_statements(text: str, chunk_kind: str = "paragraph") -> list[str]:
    """Split prose or Markdown tables into verifiable atomic statements."""
    if chunk_kind == "table" or text.lstrip().startswith("|"):
        lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
        if len(lines) >= 3:
            headers = [c.strip() for c in lines[0].strip("|").split("|")]
            statements: list[str] = []
            for row_line in lines[2:]:
                cells = [c.strip() for c in row_line.strip("|").split("|")]
                pairs = [f"{h}: {v}" for h, v in zip(headers, cells) if h and v]
                if pairs:
                    statements.append("; ".join(pairs) + ".")
            if statements:
                return statements
    parts = [s.strip() for s in _SENTENCE_RE.split(text.strip()) if s.strip()]
    return parts if parts else ([text.strip()] if text.strip() else [])


def _pick_best_quote(query_or_claim: str, chunk_text: str, chunk_kind: str = "paragraph") -> str:
    if chunk_kind == "table" or chunk_text.lstrip().startswith("|"):
        lines = [ln.strip() for ln in chunk_text.splitlines() if ln.strip().startswith("|")]
        if len(lines) >= 3:
            q_tokens = _content_tokens(query_or_claim)
            best_row = lines[2]
            best_overlap = -1.0
            for row_line in lines[2:]:
                overlap = len(q_tokens & _content_tokens(row_line))
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_row = row_line
            cells = [c.strip() for c in best_row.strip("|").split("|") if c.strip()]
            return " | ".join(cells) if cells else best_row

    sentences = _split_statements(chunk_text, chunk_kind)
    if not sentences:
        return chunk_text[:240]
    q_tokens = _content_tokens(query_or_claim)
    if not q_tokens:
        return sentences[0]
    best_sent = sentences[0]
    best_score = -1.0
    for sent in sentences:
        s_tokens = _content_tokens(sent)
        if not s_tokens:
            continue
        overlap = len(q_tokens & s_tokens) / max(1, len(q_tokens))
        if overlap > best_score:
            best_score = overlap
            best_sent = sent
    return best_sent


class DraftClaim(TypedDict):
    claim_text: str
    citation_ids: list[int]


class RAGState(TypedDict):
    question: str
    workflow_mode: WorkflowMode
    workspace_id: str
    doc_ids: list[str] | None
    top_k: int
    inference_mode: str | None
    provider_override: str | None
    api_key: str | None
    ollama_base_url: str | None
    model_override: str | None

    sub_queries: list[str]
    retrieved: list[RetrievedChunk]
    rewrite_count: int
    needs_rewrite: bool

    citations: list[Citation]
    answer: str
    draft_claims: list[DraftClaim]
    claims: list[ClaimVerification]
    stripped_claims: list[ClaimVerification]
    verification_retries: int
    needs_revision: bool
    model_used: str
    inference_mode_used: Literal["local", "cloud"]
    trace: list[PipelineStepTrace]


class ResearchRAGGraph:
    """LangGraph workflow supporting Q&A, Executive Summaries, Contradiction Finder, and Streaming."""

    def __init__(
        self,
        settings: Settings,
        store: HybridStore,
        llm: LLMClient,
    ) -> None:
        self.settings = settings
        self.store = store
        self.llm = llm
        self._graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(RAGState)
        builder.add_node("decompose_query", self._node_decompose_query)
        builder.add_node("retrieve", self._node_retrieve)
        builder.add_node("grade_documents", self._node_grade_documents)
        builder.add_node("rewrite_query", self._node_rewrite_query)
        builder.add_node("synthesize_answer", self._node_synthesize_answer)
        builder.add_node("verify_citations", self._node_verify_citations)
        builder.add_node("revise_answer", self._node_revise_answer)

        builder.add_edge(START, "decompose_query")
        builder.add_edge("decompose_query", "retrieve")
        builder.add_edge("retrieve", "grade_documents")
        builder.add_conditional_edges(
            "grade_documents",
            self._route_after_grade,
            {"rewrite": "rewrite_query", "synthesize": "synthesize_answer"},
        )
        builder.add_edge("rewrite_query", "retrieve")
        builder.add_edge("synthesize_answer", "verify_citations")
        builder.add_conditional_edges(
            "verify_citations",
            self._route_after_verify,
            {"revise": "revise_answer", "finish": END},
        )
        builder.add_edge("revise_answer", "verify_citations")
        return builder.compile()

    @staticmethod
    def _route_after_grade(state: RAGState) -> Literal["rewrite", "synthesize"]:
        if state["needs_rewrite"] and state["rewrite_count"] < 1:
            return "rewrite"
        return "synthesize"

    @staticmethod
    def _route_after_verify(state: RAGState) -> Literal["revise", "finish"]:
        if state["needs_revision"] and state["verification_retries"] <= 1:
            return "revise"
        return "finish"

    async def _call_llm(
        self,
        state: RAGState,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[dict[str, Any] | None, str, Literal["local", "cloud"]]:
        return await self.llm.complete_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            provider_override=state.get("provider_override"),
            inference_mode=state.get("inference_mode"),
            api_key=state.get("api_key"),
            ollama_base_url=state.get("ollama_base_url"),
            model_override=state.get("model_override"),
        )

    async def _node_decompose_query(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        question = state["question"].strip()
        wf = state["workflow_mode"]

        if wf == "executive_summary":
            sub_queries = [
                question,
                "key findings metrics results revenue conclusions",
                "commitments terms architecture recommendations",
            ]
            _, model_used, mode_used = await self.llm.resolve_provider(
                override=state.get("provider_override"),
                inference_mode=state.get("inference_mode"),
                api_key=state.get("api_key"),
                ollama_base_url=state.get("ollama_base_url"),
                model_override=state.get("model_override"),
            )
        elif wf == "contradiction_finder":
            sub_queries = [
                question,
                "percentage target latency revenue uptime cap notice days",
                "limitations differences comparison conflicting metrics dates",
            ]
            _, model_used, mode_used = await self.llm.resolve_provider(
                override=state.get("provider_override"),
                inference_mode=state.get("inference_mode"),
                api_key=state.get("api_key"),
                ollama_base_url=state.get("ollama_base_url"),
                model_override=state.get("model_override"),
            )
        else:
            system_prompt = (
                "You decompose complex multi-hop research questions into 1 to 3 concise, "
                'self-contained search sub-queries. Return JSON: {"sub_queries": ["..."]}.'
            )
            llm_json, model_used, mode_used = await self._call_llm(
                state, system_prompt, f"Question: {question}"
            )
            sub_queries = []
            if llm_json and isinstance(llm_json.get("sub_queries"), list):
                sub_queries = [
                    str(q).strip() for q in llm_json["sub_queries"] if str(q).strip()
                ][:3]
            if not sub_queries:
                sub_queries = self._heuristic_decompose(question)
            if question not in sub_queries:
                sub_queries = [question] + [
                    q for q in sub_queries if q.lower() != question.lower()
                ]
            sub_queries = sub_queries[:4]

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="decompose_query",
                status="completed",
                detail=f"Workflow '{wf}' generated {len(sub_queries)} sub-queries",
                duration_ms=elapsed,
            )
        ]
        return {
            "sub_queries": sub_queries,
            "model_used": model_used,
            "inference_mode_used": mode_used,
            "trace": trace,
        }

    @staticmethod
    def _heuristic_decompose(question: str) -> list[str]:
        cleaned = question.strip().rstrip("?")
        parts = re.split(
            r"\s+(?:and|versus|vs\.?|compared\s+to|while|whereas)\s+|;\s*|\?\s+",
            cleaned,
            flags=re.IGNORECASE,
        )
        sub_queries = [p.strip() for p in parts if len(_content_tokens(p)) >= 2]
        if len(sub_queries) <= 1:
            return [question]
        return sub_queries[:3]

    async def _node_retrieve(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        sub_queries = state["sub_queries"] or [state["question"]]
        top_k = state["top_k"]
        wf = state["workflow_mode"]

        target_doc_ids = self.store.resolve_target_doc_ids(
            workspace_id=state["workspace_id"],
            doc_ids=state.get("doc_ids"),
            only_active=True,
        )

        merged: dict[str, RetrievedChunk] = {}
        per_doc_best: dict[str, list[RetrievedChunk]] = {}

        for sq in sub_queries:
            hits = self.store.hybrid_search(
                query=sq,
                doc_ids=target_doc_ids,
                workspace_id=state["workspace_id"],
                top_k_dense=self.settings.top_k_dense,
                top_k_bm25=self.settings.top_k_bm25,
                top_k_fused=max(top_k, 10),
                rrf_k=self.settings.rrf_k,
            )
            for hit in hits:
                cid = hit.chunk.chunk_id
                existing = merged.get(cid)
                if existing is None or hit.rrf_score > existing.rrf_score:
                    merged[cid] = hit
                per_doc_best.setdefault(hit.chunk.doc_id, []).append(hit)

        # For Executive Summary / Contradiction Finder, guarantee every active doc contributes chunks.
        if wf in ("executive_summary", "contradiction_finder") and target_doc_ids:
            for did in target_doc_ids:
                if did not in per_doc_best:
                    doc_chunks = self.store.get_document_chunks(did)
                    for ch in doc_chunks[:2]:
                        rc = RetrievedChunk(chunk=ch, dense_score=0.5, bm25_score=0.5, rrf_score=0.015)
                        merged[ch.chunk_id] = rc
                        per_doc_best.setdefault(did, []).append(rc)

        ranked = sorted(
            merged.values(),
            key=lambda h: (h.rrf_score, h.dense_score, h.bm25_score),
            reverse=True,
        )

        selected: list[RetrievedChunk] = []
        seen_ids: set[str] = set()
        if len(per_doc_best) > 1 and top_k >= len(per_doc_best):
            # Take up to 2 top chunks per doc in summary/contradiction workflows
            cap_per_doc = 2 if wf in ("executive_summary", "contradiction_finder") else 1
            for doc_hits in per_doc_best.values():
                doc_hits.sort(key=lambda h: h.rrf_score, reverse=True)
                for best_hit in doc_hits[:cap_per_doc]:
                    if len(selected) < top_k and best_hit.chunk.chunk_id not in seen_ids:
                        selected.append(best_hit)
                        seen_ids.add(best_hit.chunk.chunk_id)

        for hit in ranked:
            if len(selected) >= top_k:
                break
            if hit.chunk.chunk_id not in seen_ids:
                selected.append(hit)
                seen_ids.add(hit.chunk.chunk_id)

        selected.sort(key=lambda h: h.rrf_score, reverse=True)
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="retrieve",
                status="retried" if state["rewrite_count"] > 0 else "completed",
                detail=f"Hybrid search retrieved {len(selected)} chunks across {len({h.chunk.doc_id for h in selected})} document(s)",
                duration_ms=elapsed,
            )
        ]
        return {"retrieved": selected, "trace": trace}

    async def _node_grade_documents(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        retrieved = state["retrieved"]
        wf = state["workflow_mode"]
        q_tokens = _content_tokens(" ".join(state["sub_queries"]))

        if wf in ("executive_summary", "contradiction_finder") and retrieved:
            needs_rewrite = False
            detail = f"Multi-document workflow '{wf}' collected {len(retrieved)} source chunks"
        elif not retrieved:
            needs_rewrite = state["rewrite_count"] < self.settings.max_rewrites
            detail = (
                "No candidate chunks found; triggering query rewrite"
                if needs_rewrite
                else "No candidate chunks found"
            )
        else:
            covered_tokens: set[str] = set()
            for hit in retrieved:
                covered_tokens |= _content_tokens(hit.chunk.text)
            coverage = len(q_tokens & covered_tokens) / max(1, len(q_tokens))
            needs_rewrite = coverage < 0.35 and state["rewrite_count"] < self.settings.max_rewrites
            detail = f"Sub-query term coverage {coverage:.0%}; " + (
                "rewriting query" if needs_rewrite else "evidence sufficient"
            )

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="grade_documents",
                status="completed",
                detail=detail,
                duration_ms=elapsed,
            )
        ]
        return {"needs_rewrite": needs_rewrite, "trace": trace}

    async def _node_rewrite_query(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        question = state["question"]
        keywords = sorted(_content_tokens(question))
        expanded = " ".join(keywords) if keywords else question

        system_prompt = (
            "Rewrite the search query into 2 keyword-rich technical search queries. "
            'Return JSON: {"sub_queries": ["..."]}.'
        )
        llm_json, _, _ = await self._call_llm(
            state, system_prompt, f"Original question: {question}"
        )
        new_queries = [question, expanded]
        if llm_json and isinstance(llm_json.get("sub_queries"), list):
            new_queries.extend(str(q).strip() for q in llm_json["sub_queries"] if str(q).strip())

        deduped = list(dict.fromkeys(q for q in new_queries if q))[:4]
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="rewrite_query",
                status="completed",
                detail=f"Expanded into {len(deduped)} reformulated queries",
                duration_ms=elapsed,
            )
        ]
        return {
            "sub_queries": deduped,
            "rewrite_count": state["rewrite_count"] + 1,
            "needs_rewrite": False,
            "trace": trace,
        }

    def _build_citations(self, retrieved: list[RetrievedChunk], query: str) -> list[Citation]:
        citations: list[Citation] = []
        for idx, hit in enumerate(retrieved, start=1):
            doc = self.store.get_document(hit.chunk.doc_id)
            source_type = doc.source_type if doc else "pdf"
            quote = _pick_best_quote(query, hit.chunk.text, hit.chunk.chunk_kind)
            quote_rects = []
            if source_type == "pdf":
                pdf_path = self.settings.upload_dir / f"{hit.chunk.doc_id}.pdf"
                quote_rects = find_quote_bounding_boxes(
                    pdf_path=pdf_path,
                    page_number=hit.chunk.page_number,
                    quote=quote,
                )
            citations.append(
                Citation(
                    citation_id=idx,
                    chunk_id=hit.chunk.chunk_id,
                    doc_id=hit.chunk.doc_id,
                    filename=hit.chunk.filename,
                    source_type=source_type,
                    page_number=hit.chunk.page_number,
                    paragraph_index=hit.chunk.paragraph_index,
                    chunk_kind=hit.chunk.chunk_kind,
                    section_label=hit.chunk.section_label,
                    ocr_used=hit.chunk.ocr_used,
                    text=hit.chunk.text,
                    quote=quote,
                    bbox=hit.chunk.bbox,
                    rects=hit.chunk.rects,
                    quote_rects=quote_rects,
                    dense_score=hit.dense_score,
                    bm25_score=hit.bm25_score,
                    rrf_score=hit.rrf_score,
                )
            )
        return citations

    async def _node_synthesize_answer(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        retrieved = state["retrieved"]
        question = state["question"]
        wf = state["workflow_mode"]

        if not retrieved:
            elapsed = round((time.perf_counter() - t0) * 1000, 2)
            trace = list(state["trace"]) + [
                PipelineStepTrace(
                    node="synthesize_answer",
                    status="completed",
                    detail="No active chunks matched the request",
                    duration_ms=elapsed,
                )
            ]
            return {
                "citations": [],
                "answer": "Your active workspace documents do not contain evidence for this request.",
                "draft_claims": [],
                "trace": trace,
            }

        citations = self._build_citations(retrieved, question)
        context_block = "\n\n".join(
            f"[{c.citation_id}] ({c.filename}, p.{c.page_number}, {c.chunk_kind} {c.paragraph_index + 1}): {c.text}"
            for c in citations
        )

        if wf == "executive_summary":
            task_instruction = (
                "Generate a concise Executive Summary Brief as bullet points covering key findings across every "
                "source document. Every bullet MUST end with inline footnote citations like [1]."
            )
        elif wf == "contradiction_finder":
            task_instruction = (
                "Act as a Contradiction & Gap Finder across the provided documents. Identify conflicting numbers, "
                "dates, targets, or policies between documents AND note topics covered in one file but missing in others. "
                "Every finding MUST cite exact sources with [1], [2], etc."
            )
        else:
            task_instruction = (
                "Answer the question using ONLY the numbered source excerpts below. If the sources do not cover "
                "part of the question, state explicitly that your documents do not mention it. Every factual "
                "statement MUST include inline footnote citations like [1] or [1][2]."
            )

        system_prompt = (
            f"{task_instruction}\nReturn valid JSON with keys:\n"
            "{\n"
            '  "answer": "Formatted answer or bulleted brief with inline [n] footnotes",\n'
            '  "claims": [{"claim_text": "Single verifiable statement without [n] tags", "citation_ids": [1]}]\n'
            "}"
        )
        llm_json, model_used, mode_used = await self._call_llm(
            state,
            system_prompt,
            f"Request: {question}\n\nSources:\n{context_block}",
        )

        answer = ""
        draft_claims: list[DraftClaim] = []
        valid_ids = {c.citation_id for c in citations}

        if llm_json and isinstance(llm_json.get("answer"), str) and llm_json["answer"].strip():
            answer = llm_json["answer"].strip()
            raw_claims = llm_json.get("claims")
            if isinstance(raw_claims, list):
                for item in raw_claims:
                    if not isinstance(item, dict):
                        continue
                    ctext = str(item.get("claim_text", "")).strip()
                    cids = [
                        int(cid)
                        for cid in item.get("citation_ids", [])
                        if isinstance(cid, int) and cid in valid_ids
                    ]
                    if ctext:
                        draft_claims.append({"claim_text": ctext, "citation_ids": cids})

        if not answer or not draft_claims:
            if wf == "executive_summary":
                answer, draft_claims = self._extractive_executive_summary(citations)
            elif wf == "contradiction_finder":
                answer, draft_claims = self._extractive_contradiction_finder(citations)
            else:
                answer, draft_claims = self._grounded_extractive_synthesis(
                    question=question,
                    sub_queries=state["sub_queries"],
                    citations=citations,
                )

        claim_text_by_cid: dict[int, list[str]] = {}
        for dc in draft_claims:
            for cid in dc["citation_ids"]:
                claim_text_by_cid.setdefault(cid, []).append(dc["claim_text"])

        for cit in citations:
            joined = " ".join(claim_text_by_cid.get(cit.citation_id, [])) or question
            cit.quote = _pick_best_quote(joined, cit.text, cit.chunk_kind)
            if cit.source_type == "pdf":
                pdf_path = self.settings.upload_dir / f"{cit.doc_id}.pdf"
                cit.quote_rects = find_quote_bounding_boxes(
                    pdf_path=pdf_path,
                    page_number=cit.page_number,
                    quote=cit.quote,
                )

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="synthesize_answer",
                status="completed",
                detail=f"Synthesized {len(draft_claims)} cited statements ({wf}) using {model_used}",
                duration_ms=elapsed,
            )
        ]
        return {
            "citations": citations,
            "answer": answer,
            "draft_claims": draft_claims,
            "model_used": model_used,
            "inference_mode_used": mode_used,
            "trace": trace,
        }

    def _extractive_executive_summary(
        self, citations: list[Citation]
    ) -> tuple[str, list[DraftClaim]]:
        """Generate a structured bullet-point Executive Brief covering every cited document."""
        by_doc: dict[str, list[Citation]] = {}
        for cit in citations:
            by_doc.setdefault(cit.doc_id, []).append(cit)

        bullets: list[str] = []
        draft_claims: list[DraftClaim] = []
        for doc_cits in by_doc.values():
            for cit in doc_cits[:2]:
                stmts = _split_statements(cit.text, cit.chunk_kind)
                if not stmts:
                    continue
                chosen = max(stmts, key=lambda s: len(_NUMBER_RE.findall(s)) * 20 + len(s))
                clean = chosen.rstrip(".")
                bullets.append(
                    f"• **{cit.filename} (p.{cit.page_number}):** {clean} [{cit.citation_id}]."
                )
                draft_claims.append(
                    {"claim_text": f"{clean}.", "citation_ids": [cit.citation_id]}
                )

        answer = "Executive Summary Brief:\n" + "\n".join(bullets)
        return answer, draft_claims

    def _extractive_contradiction_finder(
        self, citations: list[Citation]
    ) -> tuple[str, list[DraftClaim]]:
        """Identify numeric/date/policy divergences and coverage gaps across documents."""
        by_doc: dict[str, list[Citation]] = {}
        for cit in citations:
            by_doc.setdefault(cit.doc_id, []).append(cit)

        findings: list[str] = []
        draft_claims: list[DraftClaim] = []

        # Collect numeric statements per document to spotlight distinct/conflicting figures.
        numeric_cits: list[tuple[Citation, str, list[str]]] = []
        for cit in citations:
            nums = _NUMBER_RE.findall(cit.text)
            if nums:
                stmt = _pick_best_quote(" ".join(nums), cit.text, cit.chunk_kind).rstrip(".")
                numeric_cits.append((cit, stmt, nums))

        if len(by_doc) >= 2:
            doc_lists = list(by_doc.values())
            for i in range(len(doc_lists)):
                c1 = doc_lists[i][0]
                s1 = _pick_best_quote("percentage rate days million cap", c1.text, c1.chunk_kind).rstrip(".")
                findings.append(
                    f"• **Source Baseline ({c1.filename}, p.{c1.page_number}):** {s1} [{c1.citation_id}]."
                )
                draft_claims.append({"claim_text": f"{s1}.", "citation_ids": [c1.citation_id]})

            # Highlight cross-document metric differences & gaps
            for cit, stmt, nums in numeric_cits[:3]:
                if all(cit.citation_id not in dc["citation_ids"] for dc in draft_claims):
                    findings.append(
                        f"• **Cross-Source Metric ({cit.filename}, p.{cit.page_number} — {', '.join(nums[:3])}):** {stmt} [{cit.citation_id}]."
                    )
                    draft_claims.append({"claim_text": f"{stmt}.", "citation_ids": [cit.citation_id]})

            doc_names = [cits[0].filename for cits in doc_lists]
            gap_text = (
                f"Coverage Note: Compared {len(doc_lists)} active documents ({', '.join(doc_names)}); "
                f"verify whether metrics in {doc_names[0]} are scoped separately from {doc_names[1]}."
            )
            findings.append(f"• {gap_text} [{doc_lists[0][0].citation_id}][{doc_lists[1][0].citation_id}].")
            draft_claims.append(
                {
                    "claim_text": f"Compared {len(doc_lists)} active documents across cited sources.",
                    "citation_ids": [doc_lists[0][0].citation_id, doc_lists[1][0].citation_id],
                }
            )
        else:
            for cit, stmt, _ in numeric_cits[:3]:
                findings.append(f"• **{cit.filename} (p.{cit.page_number}):** {stmt} [{cit.citation_id}].")
                draft_claims.append({"claim_text": f"{stmt}.", "citation_ids": [cit.citation_id]})

        if not findings and citations:
            stmt = citations[0].quote.rstrip(".")
            findings.append(f"• **{citations[0].filename} (p.{citations[0].page_number}):** {stmt} [{citations[0].citation_id}].")
            draft_claims.append({"claim_text": f"{stmt}.", "citation_ids": [citations[0].citation_id]})

        answer = "Contradiction & Gap Analysis:\n" + "\n".join(findings)
        return answer, draft_claims

    def _grounded_extractive_synthesis(
        self,
        question: str,
        sub_queries: list[str],
        citations: list[Citation],
    ) -> tuple[str, list[DraftClaim]]:
        query_terms = _content_tokens(question + " " + " ".join(sub_queries))
        scored_statements: list[tuple[float, Citation, str]] = []
        seen_statements: set[str] = set()

        for cit in citations:
            for stmt in _split_statements(cit.text, cit.chunk_kind):
                norm = stmt.lower().strip()
                if len(stmt) < 20 or norm in seen_statements:
                    continue
                seen_statements.add(norm)
                s_tokens = _content_tokens(stmt)
                if not s_tokens:
                    continue
                overlap = len(query_terms & s_tokens) / max(1, len(query_terms))
                score = overlap * 0.75 + cit.rrf_score * 10.0
                scored_statements.append((score, cit, stmt))

        scored_statements.sort(key=lambda x: x[0], reverse=True)

        chosen: list[tuple[Citation, str]] = []
        used_docs: set[str] = set()
        used_cids: set[int] = set()

        for _, cit, stmt in scored_statements:
            if len(chosen) >= 4:
                break
            if cit.doc_id not in used_docs:
                chosen.append((cit, stmt))
                used_docs.add(cit.doc_id)
                used_cids.add(cit.citation_id)

        for _, cit, stmt in scored_statements:
            if len(chosen) >= 5:
                break
            if cit.citation_id not in used_cids:
                chosen.append((cit, stmt))
                used_cids.add(cit.citation_id)

        for _, cit, stmt in scored_statements:
            if len(chosen) >= 5:
                break
            if (cit, stmt) not in chosen:
                chosen.append((cit, stmt))

        if not chosen and citations:
            chosen = [(citations[0], citations[0].quote)]

        answer_parts: list[str] = []
        draft_claims: list[DraftClaim] = []
        for cit, stmt in chosen:
            clean_stmt = stmt.rstrip(".")
            answer_parts.append(f"{clean_stmt} [{cit.citation_id}].")
            draft_claims.append(
                {
                    "claim_text": f"{clean_stmt}.",
                    "citation_ids": [cit.citation_id],
                }
            )

        return " ".join(answer_parts), draft_claims

    async def _node_verify_citations(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        citations_by_id = {c.citation_id: c for c in state["citations"]}
        draft_claims = state["draft_claims"]

        if not draft_claims:
            elapsed = round((time.perf_counter() - t0) * 1000, 2)
            trace = list(state["trace"]) + [
                PipelineStepTrace(
                    node="verify_citations",
                    status="completed",
                    detail="No claims to verify",
                    duration_ms=elapsed,
                )
            ]
            return {"claims": [], "needs_revision": False, "trace": trace}

        llm_grades: dict[int, dict[str, Any]] = {}
        provider, _, _ = await self.llm.resolve_provider(
            override=state.get("provider_override"),
            inference_mode=state.get("inference_mode"),
            api_key=state.get("api_key"),
            ollama_base_url=state.get("ollama_base_url"),
            model_override=state.get("model_override"),
        )
        if provider != "extractive":
            claims_payload = [
                {
                    "claim_id": idx + 1,
                    "claim_text": dc["claim_text"],
                    "cited_sources": [
                        {"citation_id": cid, "text": citations_by_id[cid].text}
                        for cid in dc["citation_ids"]
                        if cid in citations_by_id
                    ],
                }
                for idx, dc in enumerate(draft_claims)
            ]
            system_prompt = (
                "You are a strict citation verification grader. For each claim, verify whether "
                "the cited source texts directly entail every fact, number, and entity in the claim. "
                'Return JSON: {"grades": [{"claim_id": 1, "verdict": "supported"|"partially_supported"|"unsupported", '
                '"support_score": 0.0-1.0, "rationale": "...", "matched_quote": "verbatim quote"}]}'
            )
            llm_json, _, _ = await self._call_llm(state, system_prompt, str(claims_payload))
            if llm_json and isinstance(llm_json.get("grades"), list):
                for g in llm_json["grades"]:
                    if isinstance(g, dict) and isinstance(g.get("claim_id"), int):
                        llm_grades[g["claim_id"]] = g

        verified_claims: list[ClaimVerification] = []
        any_unsupported = False

        for idx, dc in enumerate(draft_claims, start=1):
            claim_text = dc["claim_text"]
            cids = [cid for cid in dc["citation_ids"] if cid in citations_by_id]
            if not cids:
                cids = [
                    int(m)
                    for m in _CITATION_TAG_RE.findall(claim_text)
                    if int(m) in citations_by_id
                ]

            if not cids:
                any_unsupported = True
                verified_claims.append(
                    ClaimVerification(
                        claim_id=idx,
                        claim_text=claim_text,
                        citation_ids=[],
                        verdict="unsupported",
                        support_score=0.0,
                        rationale="Claim has no mapped citation reference.",
                        matched_quote="",
                        verified_by="deterministic-grounding",
                    )
                )
                continue

            combined_source = " ".join(citations_by_id[cid].text for cid in cids)
            det_score, det_verdict, det_rationale, best_quote = self._deterministic_entailment(
                claim_text=claim_text,
                cited_chunks=[citations_by_id[cid] for cid in cids],
                combined_source=combined_source,
            )

            llm_grade = llm_grades.get(idx)
            if llm_grade:
                llm_verdict = llm_grade.get("verdict", det_verdict)
                if llm_verdict not in ("supported", "partially_supported", "unsupported"):
                    llm_verdict = det_verdict
                try:
                    llm_score = float(llm_grade.get("support_score", det_score))
                except (TypeError, ValueError):
                    llm_score = det_score
                llm_score = max(0.0, min(1.0, llm_score))

                verdict_rank = {"unsupported": 0, "partially_supported": 1, "supported": 2}
                final_verdict: VerdictType = (
                    det_verdict
                    if verdict_rank[det_verdict] < verdict_rank[llm_verdict]
                    else llm_verdict
                )
                final_score = round(
                    min(llm_score, det_score)
                    if det_verdict == "unsupported"
                    else (0.6 * llm_score + 0.4 * det_score),
                    3,
                )
                rationale = str(llm_grade.get("rationale") or det_rationale)
                quote = str(llm_grade.get("matched_quote") or best_quote)
                verified_by = "llm+deterministic-nli"
            else:
                final_verdict = det_verdict
                final_score = round(det_score, 3)
                rationale = det_rationale
                quote = best_quote
                verified_by = "hybrid-semantic-lexical-nli"

            if len(cids) > 1 and final_verdict == "supported" and final_score < 0.85:
                final_verdict = "partially_supported"
                rationale = f"Synthesized across {len(cids)} cited sources ({rationale})."

            if final_verdict == "unsupported":
                any_unsupported = True

            verified_claims.append(
                ClaimVerification(
                    claim_id=idx,
                    claim_text=claim_text,
                    citation_ids=cids,
                    verdict=final_verdict,
                    support_score=final_score,
                    rationale=rationale,
                    matched_quote=quote,
                    verified_by=verified_by,
                )
            )

        needs_revision = (
            any_unsupported
            and state["verification_retries"] < self.settings.max_verification_retries
        )
        supported_cnt = sum(1 for c in verified_claims if c.verdict == "supported")
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="verify_citations",
                status="retried" if state["verification_retries"] > 0 else "completed",
                detail=(
                    f"Verified {len(verified_claims)} claims ({supported_cnt} green/supported); "
                    + ("stripping unsupported claims" if needs_revision else "verification complete")
                ),
                duration_ms=elapsed,
            )
        ]
        return {
            "claims": verified_claims,
            "needs_revision": needs_revision,
            "trace": trace,
        }

    def _deterministic_entailment(
        self,
        claim_text: str,
        cited_chunks: list[Citation],
        combined_source: str,
    ) -> tuple[float, VerdictType, str, str]:
        claim_clean = _CITATION_TAG_RE.sub("", claim_text).strip()
        claim_tokens = _content_tokens(claim_clean)
        source_tokens = _content_tokens(combined_source)

        claim_nums = set(_NUMBER_RE.findall(claim_clean))
        source_nums = set(_NUMBER_RE.findall(combined_source))
        missing_nums = claim_nums - source_nums
        if missing_nums:
            return (
                0.22,
                "unsupported",
                f"Numeric value(s) {sorted(missing_nums)} not found in cited source paragraph(s).",
                cited_chunks[0].quote if cited_chunks else "",
            )

        token_recall = len(claim_tokens & source_tokens) / max(1, len(claim_tokens))

        vecs = self.store.embedder.embed_texts([claim_clean] + [c.text for c in cited_chunks])
        claim_vec = vecs[0]
        max_cos = max((cosine_similarity(claim_vec, v) for v in vecs[1:]), default=0.0)

        normalized_claim = re.sub(r"\s+", " ", claim_clean.lower()).strip(" .")
        normalized_src = re.sub(r"\s+", " ", combined_source.lower())
        exact_bonus = (
            0.2 if (len(normalized_claim) >= 20 and normalized_claim in normalized_src) else 0.0
        )

        score = min(1.0, 0.55 * token_recall + 0.45 * max_cos + exact_bonus)
        best_quote = _pick_best_quote(
            claim_clean,
            combined_source,
            cited_chunks[0].chunk_kind if cited_chunks else "paragraph",
        )

        if score >= 0.62 and token_recall >= 0.5:
            verdict: VerdictType = "supported"
            rationale = (
                f"Directly verified in source "
                f"(token overlap {token_recall:.0%}, semantic similarity {max_cos:.2f})."
            )
        elif score >= 0.38 and token_recall >= 0.3:
            verdict = "partially_supported"
            rationale = (
                f"Partially inferred from cited text "
                f"(token overlap {token_recall:.0%}, semantic similarity {max_cos:.2f})."
            )
        else:
            verdict = "unsupported"
            rationale = (
                f"Your documents do not directly support this claim "
                f"(token overlap {token_recall:.0%}, semantic similarity {max_cos:.2f})."
            )
        return score, verdict, rationale, best_quote

    async def _node_revise_answer(self, state: RAGState) -> dict[str, Any]:
        t0 = time.perf_counter()
        citations = state["citations"]
        kept_claims: list[DraftClaim] = []
        newly_stripped: list[ClaimVerification] = list(state.get("stripped_claims", []))

        for claim in state["claims"]:
            if claim.verdict != "unsupported":
                kept_claims.append(
                    {
                        "claim_text": claim.claim_text,
                        "citation_ids": claim.citation_ids,
                    }
                )
            else:
                newly_stripped.append(claim.model_copy(update={"stripped": True}))

        if not kept_claims and citations:
            answer, kept_claims = self._grounded_extractive_synthesis(
                question=state["question"],
                sub_queries=state["sub_queries"],
                citations=citations,
            )
        else:
            parts = []
            for kc in kept_claims:
                tags = "".join(f"[{cid}]" for cid in kc["citation_ids"])
                text = _CITATION_TAG_RE.sub("", kc["claim_text"]).strip().rstrip(".")
                parts.append(f"{text} {tags}.")
            answer = " ".join(parts)

        if newly_stripped and not answer:
            answer = "Your documents do not mention verified facts to answer this question."

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        trace = list(state["trace"]) + [
            PipelineStepTrace(
                node="revise_answer",
                status="completed",
                detail=(
                    f"Stripped {len(newly_stripped)} unsupported claim(s); "
                    f"retained {len(kept_claims)} verified claim(s)"
                ),
                duration_ms=elapsed,
            )
        ]
        return {
            "answer": answer,
            "draft_claims": kept_claims,
            "stripped_claims": newly_stripped,
            "verification_retries": state["verification_retries"] + 1,
            "needs_revision": False,
            "trace": trace,
        }

    def _build_document_groups(
        self,
        citations: list[Citation],
        claims: list[ClaimVerification],
    ) -> list[DocumentCitationGroup]:
        by_doc: dict[str, list[Citation]] = {}
        for cit in citations:
            by_doc.setdefault(cit.doc_id, []).append(cit)

        groups: list[DocumentCitationGroup] = []
        for doc_id, doc_cits in by_doc.items():
            doc = self.store.get_document(doc_id)
            cit_ids = {c.citation_id for c in doc_cits}
            supported = sum(
                1
                for cl in claims
                if cl.verdict == "supported" and any(cid in cit_ids for cid in cl.citation_ids)
            )
            partial = sum(
                1
                for cl in claims
                if cl.verdict == "partially_supported"
                and any(cid in cit_ids for cid in cl.citation_ids)
            )
            groups.append(
                DocumentCitationGroup(
                    doc_id=doc_id,
                    filename=doc.filename if doc else doc_cits[0].filename,
                    title=doc.title if doc else doc_cits[0].filename,
                    source_type=doc.source_type if doc else doc_cits[0].source_type,
                    citations=doc_cits,
                    claims_supported=supported,
                    claims_partial=partial,
                )
            )
        return groups

    def _finalize_response(self, final_state: RAGState, conversation_id: str | None) -> QueryResponse:
        claims: list[ClaimVerification] = final_state["claims"]
        stripped_claims: list[ClaimVerification] = final_state["stripped_claims"]
        citations: list[Citation] = final_state["citations"]

        if not claims:
            overall_verdict: VerdictType = "unsupported"
            hallucination_risk: Literal["low", "medium", "high"] = "high"
        elif any(c.verdict == "unsupported" for c in claims):
            overall_verdict = "unsupported"
            hallucination_risk = "high"
        elif all(c.verdict == "supported" for c in claims) and not stripped_claims:
            overall_verdict = "supported"
            hallucination_risk = "low"
        else:
            overall_verdict = "partially_supported"
            hallucination_risk = "medium"

        return QueryResponse(
            question=final_state["question"],
            workflow_mode=final_state["workflow_mode"],
            workspace_id=final_state["workspace_id"],
            conversation_id=conversation_id,
            sub_queries=final_state["sub_queries"],
            answer=final_state["answer"],
            citations=citations,
            claims=claims,
            stripped_claims=stripped_claims,
            document_groups=self._build_document_groups(citations, claims),
            overall_verdict=overall_verdict,
            hallucination_risk=hallucination_risk,
            pipeline_trace=final_state["trace"],
            model_used=final_state["model_used"],
            inference_mode_used=final_state["inference_mode_used"],
        )

    async def run(
        self,
        question: str,
        workspace_id: str = "default",
        conversation_id: str | None = None,
        doc_ids: list[str] | None = None,
        top_k: int = 8,
        workflow_mode: WorkflowMode = "qa",
        inference_mode: str | None = None,
        provider_override: str | None = None,
        api_key: str | None = None,
        ollama_base_url: str | None = None,
        model_override: str | None = None,
    ) -> QueryResponse:
        initial_state: RAGState = {
            "question": question,
            "workflow_mode": workflow_mode,
            "workspace_id": workspace_id,
            "doc_ids": doc_ids,
            "top_k": top_k,
            "inference_mode": inference_mode,
            "provider_override": provider_override,
            "api_key": api_key,
            "ollama_base_url": ollama_base_url,
            "model_override": model_override,
            "sub_queries": [],
            "retrieved": [],
            "rewrite_count": 0,
            "needs_rewrite": False,
            "citations": [],
            "answer": "",
            "draft_claims": [],
            "claims": [],
            "stripped_claims": [],
            "verification_retries": 0,
            "needs_revision": False,
            "model_used": "local-extractive-nli",
            "inference_mode_used": "local",
            "trace": [],
        }
        final_state = await self._graph.ainvoke(initial_state)
        return self._finalize_response(final_state, conversation_id=conversation_id)

    async def stream_run(
        self,
        question: str,
        workspace_id: str = "default",
        conversation_id: str | None = None,
        doc_ids: list[str] | None = None,
        top_k: int = 8,
        workflow_mode: WorkflowMode = "qa",
        inference_mode: str | None = None,
        provider_override: str | None = None,
        api_key: str | None = None,
        ollama_base_url: str | None = None,
        model_override: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Stream LangGraph steps, answer tokens, and per-claim live verification badges."""
        state: RAGState = {
            "question": question,
            "workflow_mode": workflow_mode,
            "workspace_id": workspace_id,
            "doc_ids": doc_ids,
            "top_k": top_k,
            "inference_mode": inference_mode,
            "provider_override": provider_override,
            "api_key": api_key,
            "ollama_base_url": ollama_base_url,
            "model_override": model_override,
            "sub_queries": [],
            "retrieved": [],
            "rewrite_count": 0,
            "needs_rewrite": False,
            "citations": [],
            "answer": "",
            "draft_claims": [],
            "claims": [],
            "stripped_claims": [],
            "verification_retries": 0,
            "needs_revision": False,
            "model_used": "local-extractive-nli",
            "inference_mode_used": "local",
            "trace": [],
        }

        state.update(await self._node_decompose_query(state))
        yield {"event": "trace", "data": state["trace"][-1].model_dump()}

        state.update(await self._node_retrieve(state))
        yield {"event": "trace", "data": state["trace"][-1].model_dump()}

        state.update(await self._node_grade_documents(state))
        yield {"event": "trace", "data": state["trace"][-1].model_dump()}

        if state["needs_rewrite"] and state["rewrite_count"] < 1:
            state.update(await self._node_rewrite_query(state))
            yield {"event": "trace", "data": state["trace"][-1].model_dump()}
            state.update(await self._node_retrieve(state))
            yield {"event": "trace", "data": state["trace"][-1].model_dump()}

        state.update(await self._node_synthesize_answer(state))
        yield {"event": "trace", "data": state["trace"][-1].model_dump()}
        yield {
            "event": "citations",
            "data": [c.model_dump() for c in state["citations"]],
        }

        # Stream tokens smoothly by sentence/word chunks so UI renders immediately
        tokens = re.findall(r"\S+\s*", state["answer"])
        batch: list[str] = []
        for tok in tokens:
            batch.append(tok)
            if len(batch) >= 3:
                yield {"event": "token", "data": {"delta": "".join(batch)}}
                batch = []
                await asyncio.sleep(0.01)
        if batch:
            yield {"event": "token", "data": {"delta": "".join(batch)}}

        # Verify claims and emit each verification badge live
        state.update(await self._node_verify_citations(state))
        yield {"event": "trace", "data": state["trace"][-1].model_dump()}
        for claim in state["claims"]:
            yield {"event": "claim_verified", "data": claim.model_dump()}
            await asyncio.sleep(0.01)

        if state["needs_revision"] and state["verification_retries"] <= 1:
            state.update(await self._node_revise_answer(state))
            yield {"event": "trace", "data": state["trace"][-1].model_dump()}
            state.update(await self._node_verify_citations(state))
            yield {"event": "trace", "data": state["trace"][-1].model_dump()}

        response = self._finalize_response(state, conversation_id=conversation_id)
        yield {"event": "done", "data": response.model_dump()}
