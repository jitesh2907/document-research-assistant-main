export interface BoundingBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export type ChunkKind =
  | "paragraph"
  | "table"
  | "figure"
  | "slide"
  | "sheet"
  | "transcript"
  | "ocr";

export interface ParagraphChunk {
  chunk_id: string;
  doc_id: string;
  workspace_id: string;
  filename: string;
  page_number: number;
  paragraph_index: number;
  text: string;
  bbox: BoundingBox;
  rects: BoundingBox[];
  page_width: number;
  page_height: number;
  char_count: number;
  chunk_kind: ChunkKind;
  section_label: string;
  ocr_used: boolean;
}

export interface WorkspaceInfo {
  workspace_id: string;
  name: string;
  description: string;
  color: string;
  document_count: number;
  conversation_count: number;
  created_at: string;
}

export interface DocumentInfo {
  doc_id: string;
  workspace_id: string;
  filename: string;
  title: string;
  source_type: string;
  source_url?: string | null;
  page_count: number;
  chunk_count: number;
  file_size_bytes: number;
  is_sample: boolean;
  is_active: boolean;
  ocr_pages: number;
  table_count: number;
  uploaded_at: string;
}

export interface Citation {
  citation_id: number;
  chunk_id: string;
  doc_id: string;
  filename: string;
  source_type: string;
  page_number: number;
  paragraph_index: number;
  chunk_kind: ChunkKind;
  section_label: string;
  ocr_used: boolean;
  text: string;
  quote: string;
  bbox: BoundingBox;
  rects: BoundingBox[];
  quote_rects: BoundingBox[];
  dense_score: number;
  bm25_score: number;
  rrf_score: number;
}

export type VerdictType = "supported" | "partially_supported" | "unsupported";
export type InferenceMode = "auto" | "local" | "cloud";
export type LLMProviderName =
  | "auto"
  | "ollama"
  | "groq"
  | "openai"
  | "gemini"
  | "extractive";
export type WorkflowMode = "qa" | "executive_summary" | "contradiction_finder";
export type ExportFormat = "markdown" | "docx" | "pdf";

export interface InferenceSettings {
  inferenceMode: InferenceMode;
  llmProvider: LLMProviderName;
  apiKey: string;
  ollamaBaseUrl: string;
  model: string;
}

export interface ClaimVerification {
  claim_id: number;
  claim_text: string;
  citation_ids: number[];
  verdict: VerdictType;
  support_score: number;
  rationale: string;
  matched_quote: string;
  verified_by: string;
  stripped?: boolean;
}

export interface DocumentCitationGroup {
  doc_id: string;
  filename: string;
  title: string;
  source_type: string;
  citations: Citation[];
  claims_supported: number;
  claims_partial: number;
}

export interface PipelineStepTrace {
  node: string;
  status: "completed" | "retried" | "skipped";
  detail: string;
  duration_ms: number;
}

export interface QueryRequest {
  question: string;
  workspace_id?: string | null;
  conversation_id?: string | null;
  doc_ids?: string[] | null;
  top_k?: number;
  workflow_mode?: WorkflowMode;
  inference_mode?: InferenceMode | null;
  llm_provider?: LLMProviderName | null;
  api_key?: string | null;
  ollama_base_url?: string | null;
  model?: string | null;
}

export interface QueryResponse {
  question: string;
  workflow_mode: WorkflowMode;
  workspace_id: string;
  conversation_id?: string | null;
  sub_queries: string[];
  answer: string;
  citations: Citation[];
  claims: ClaimVerification[];
  stripped_claims: ClaimVerification[];
  document_groups: DocumentCitationGroup[];
  overall_verdict: VerdictType;
  hallucination_risk: "low" | "medium" | "high";
  pipeline_trace: PipelineStepTrace[];
  model_used: string;
  inference_mode_used: "local" | "cloud";
}

export interface ChatMessageRecord {
  message_id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  workflow_mode: WorkflowMode;
  query_response?: QueryResponse | null;
  created_at: string;
}

export interface ConversationInfo {
  conversation_id: string;
  workspace_id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationInfo {
  messages: ChatMessageRecord[];
}

export interface StarterQuestion {
  question: string;
  description: string;
  category: string;
}

export interface HealthResponse {
  status: string;
  document_count: number;
  chunk_count: number;
  workspace_count: number;
  conversation_count: number;
  embedding_backend: string;
  llm_backend: string;
  qdrant_mode: string;
  ocr_backend: string;
}
