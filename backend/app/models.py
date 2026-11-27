from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


ChunkKind = Literal["paragraph", "table", "figure", "slide", "sheet", "transcript", "ocr"]
VerdictType = Literal["supported", "partially_supported", "unsupported"]
InferenceMode = Literal["auto", "local", "cloud"]
LLMProviderName = Literal["auto", "ollama", "groq", "openai", "gemini", "extractive"]
WorkflowMode = Literal["qa", "executive_summary", "contradiction_finder"]
ExportFormat = Literal["markdown", "docx", "pdf"]


class BoundingBox(BaseModel):
    """Normalized [0, 1] bounding box on a document page or image."""

    x0: float
    y0: float
    x1: float
    y1: float


class ParagraphChunk(BaseModel):
    """A structured chunk extracted from any supported document with page and bbox provenance."""

    chunk_id: str
    doc_id: str
    workspace_id: str = "default"
    filename: str
    page_number: int = Field(..., ge=1, description="1-based page/slide/sheet number")
    paragraph_index: int = Field(..., ge=0, description="0-based chunk index on page")
    text: str
    bbox: BoundingBox
    rects: list[BoundingBox] = Field(default_factory=list)
    page_width: float = 612.0
    page_height: float = 792.0
    char_count: int
    chunk_kind: ChunkKind = "paragraph"
    section_label: str = ""
    ocr_used: bool = False


class WorkspaceInfo(BaseModel):
    """Smart workspace / folder grouping documents and conversation history."""

    workspace_id: str
    name: str
    description: str = ""
    color: str = "indigo"
    document_count: int = 0
    conversation_count: int = 0
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=240)
    color: str = Field(default="indigo", max_length=24)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=240)
    color: str | None = Field(default=None, max_length=24)


class DocumentInfo(BaseModel):
    """Metadata for an indexed document."""

    doc_id: str
    workspace_id: str = "default"
    filename: str
    title: str
    source_type: str = "pdf"
    source_url: str | None = None
    page_count: int
    chunk_count: int
    file_size_bytes: int
    is_sample: bool = False
    is_active: bool = True
    ocr_pages: int = 0
    table_count: int = 0
    uploaded_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class DocumentToggleRequest(BaseModel):
    is_active: bool | None = None
    workspace_id: str | None = None


class Citation(BaseModel):
    """A source citation attached to footnotes [1], [2], ... in the final answer."""

    citation_id: int
    chunk_id: str
    doc_id: str
    filename: str
    source_type: str = "pdf"
    page_number: int
    paragraph_index: int
    chunk_kind: ChunkKind = "paragraph"
    section_label: str = ""
    ocr_used: bool = False
    text: str
    quote: str
    bbox: BoundingBox
    rects: list[BoundingBox] = Field(default_factory=list)
    quote_rects: list[BoundingBox] = Field(default_factory=list)
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0


class ClaimVerification(BaseModel):
    """Traffic-light verification result from the LangGraph self-reflection grader."""

    claim_id: int
    claim_text: str
    citation_ids: list[int]
    verdict: VerdictType
    support_score: float = Field(..., ge=0.0, le=1.0)
    rationale: str
    matched_quote: str = ""
    verified_by: str = "hybrid-nli"
    stripped: bool = False


class DocumentCitationGroup(BaseModel):
    """Citations grouped by source document for cross-document comparison."""

    doc_id: str
    filename: str
    title: str
    source_type: str
    citations: list[Citation]
    claims_supported: int = 0
    claims_partial: int = 0


class PipelineStepTrace(BaseModel):
    """Trace entry for one node execution in the LangGraph workflow."""

    node: str
    status: Literal["completed", "retried", "skipped"]
    detail: str
    duration_ms: float


class QueryRequest(BaseModel):
    """Request payload for multi-document RAG question answering and workflows."""

    question: str = Field(..., min_length=2, max_length=2000)
    workspace_id: str | None = None
    conversation_id: str | None = None
    doc_ids: list[str] | None = None
    top_k: int = Field(default=8, ge=1, le=20)
    workflow_mode: WorkflowMode = "qa"
    inference_mode: InferenceMode | None = None
    llm_provider: LLMProviderName | None = None
    api_key: str | None = None
    ollama_base_url: str | None = None
    model: str | None = None


class WorkflowRequest(BaseModel):
    """One-click workflow request (Executive Summary or Contradiction Finder)."""

    workspace_id: str = "default"
    conversation_id: str | None = None
    doc_ids: list[str] | None = None
    focus_topic: str | None = None
    inference_mode: InferenceMode | None = None
    llm_provider: LLMProviderName | None = None
    api_key: str | None = None
    ollama_base_url: str | None = None
    model: str | None = None


class UrlIngestRequest(BaseModel):
    """Request payload for ingesting a web page or YouTube video transcript."""

    url: str = Field(..., min_length=8, max_length=2048)
    workspace_id: str = "default"
    title: str | None = None


class StarterQuestion(BaseModel):
    question: str
    description: str
    category: str


class QueryResponse(BaseModel):
    """Structured answer with footnotes, bounding-box citations, and traffic-light verification."""

    question: str
    workflow_mode: WorkflowMode = "qa"
    workspace_id: str = "default"
    conversation_id: str | None = None
    sub_queries: list[str]
    answer: str
    citations: list[Citation]
    claims: list[ClaimVerification]
    stripped_claims: list[ClaimVerification] = Field(default_factory=list)
    document_groups: list[DocumentCitationGroup] = Field(default_factory=list)
    overall_verdict: VerdictType
    hallucination_risk: Literal["low", "medium", "high"]
    pipeline_trace: list[PipelineStepTrace]
    model_used: str
    inference_mode_used: Literal["local", "cloud"] = "local"


class ChatMessageRecord(BaseModel):
    """Persisted turn in a conversation thread."""

    message_id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    workflow_mode: WorkflowMode = "qa"
    query_response: QueryResponse | None = None
    created_at: str


class ConversationInfo(BaseModel):
    """Conversation thread metadata stored in SQLite."""

    conversation_id: str
    workspace_id: str
    title: str
    message_count: int = 0
    created_at: str
    updated_at: str


class ConversationDetail(ConversationInfo):
    messages: list[ChatMessageRecord] = Field(default_factory=list)


class ExportReportRequest(BaseModel):
    """Export a conversation thread or single Q&A result to Markdown, Word, or PDF."""

    format: ExportFormat = "markdown"
    conversation_id: str | None = None
    workspace_id: str | None = None
    title: str | None = None
    responses: list[QueryResponse] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    document_count: int
    chunk_count: int
    workspace_count: int = 1
    conversation_count: int = 0
    embedding_backend: str
    llm_backend: str
    qdrant_mode: str = "local-disk"
    ocr_backend: str = "unavailable"
