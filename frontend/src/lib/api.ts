import type {
  Citation,
  ClaimVerification,
  ConversationDetail,
  ConversationInfo,
  DocumentInfo,
  ExportFormat,
  HealthResponse,
  ParagraphChunk,
  PipelineStepTrace,
  QueryRequest,
  QueryResponse,
  StarterQuestion,
  WorkspaceInfo,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed with status ${res.status}`;
    try {
      const err = await res.json();
      if (typeof err?.detail === "string") {
        message = err.detail;
      }
    } catch {
      // keep fallback message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  return handleJson<HealthResponse>(res);
}

// --- Workspaces ---
export async function listWorkspaces(): Promise<WorkspaceInfo[]> {
  const res = await fetch(`${API_BASE}/api/workspaces`, { cache: "no-store" });
  return handleJson<WorkspaceInfo[]>(res);
}

export async function createWorkspace(
  name: string,
  description = ""
): Promise<WorkspaceInfo> {
  const res = await fetch(`${API_BASE}/api/workspaces`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, description }),
  });
  return handleJson<WorkspaceInfo>(res);
}

export async function deleteWorkspace(workspaceId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/workspaces/${encodeURIComponent(workspaceId)}`, {
    method: "DELETE",
  });
  await handleJson<{ status: string }>(res);
}

// --- Documents ---
export async function listDocuments(workspaceId?: string): Promise<DocumentInfo[]> {
  const qs = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
  const res = await fetch(`${API_BASE}/api/documents${qs}`, { cache: "no-store" });
  return handleJson<DocumentInfo[]>(res);
}

export async function getDocumentChunks(docId: string): Promise<ParagraphChunk[]> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}/chunks`, {
    cache: "no-store",
  });
  return handleJson<ParagraphChunk[]>(res);
}

export async function uploadDocument(
  file: File,
  workspaceId = "default"
): Promise<DocumentInfo> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(
    `${API_BASE}/api/documents/upload?workspace_id=${encodeURIComponent(workspaceId)}`,
    { method: "POST", body: formData }
  );
  return handleJson<DocumentInfo>(res);
}

export async function ingestUrl(
  url: string,
  workspaceId = "default",
  title?: string
): Promise<DocumentInfo> {
  const res = await fetch(`${API_BASE}/api/documents/ingest-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, workspace_id: workspaceId, title: title || null }),
  });
  return handleJson<DocumentInfo>(res);
}

export async function toggleDocumentActive(
  docId: string,
  isActive: boolean
): Promise<DocumentInfo> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_active: isActive }),
  });
  return handleJson<DocumentInfo>(res);
}

export async function deleteDocument(docId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "DELETE",
  });
  await handleJson<{ status: string }>(res);
}

// --- Samples ---
export async function getStarterQuestions(): Promise<StarterQuestion[]> {
  const res = await fetch(`${API_BASE}/api/samples/starter-questions`, { cache: "no-store" });
  return handleJson<StarterQuestion[]>(res);
}

export async function loadSampleWorkspace(workspaceId = "default"): Promise<DocumentInfo[]> {
  const res = await fetch(
    `${API_BASE}/api/samples/load?workspace_id=${encodeURIComponent(workspaceId)}`,
    { method: "POST" }
  );
  return handleJson<DocumentInfo[]>(res);
}

// --- Persistent Chat History ---
export async function listConversations(workspaceId?: string): Promise<ConversationInfo[]> {
  const qs = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : "";
  const res = await fetch(`${API_BASE}/api/conversations${qs}`, { cache: "no-store" });
  return handleJson<ConversationInfo[]>(res);
}

export async function getConversation(conversationId: string): Promise<ConversationDetail> {
  const res = await fetch(
    `${API_BASE}/api/conversations/${encodeURIComponent(conversationId)}`,
    { cache: "no-store" }
  );
  return handleJson<ConversationDetail>(res);
}

export async function deleteConversation(conversationId: string): Promise<void> {
  const res = await fetch(
    `${API_BASE}/api/conversations/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" }
  );
  await handleJson<{ status: string }>(res);
}

// --- Streaming Query & Live Verification ---
export interface StreamHandlers {
  onTrace?: (step: PipelineStepTrace) => void;
  onCitations?: (citations: Citation[]) => void;
  onToken?: (delta: string) => void;
  onClaimVerified?: (claim: ClaimVerification) => void;
  onDone?: (response: QueryResponse) => void;
}

export async function streamQueryDocuments(
  payload: QueryRequest,
  handlers: StreamHandlers
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    let msg = `Stream failed with status ${res.status}`;
    try {
      const err = await res.json();
      if (typeof err?.detail === "string") msg = err.detail;
    } catch {
      // keep fallback
    }
    throw new Error(msg);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      let eventName = "message";
      let dataLine = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLine += line.slice(5).trim();
        }
      }
      if (!dataLine) continue;
      const parsed = JSON.parse(dataLine);
      if (eventName === "trace") handlers.onTrace?.(parsed as PipelineStepTrace);
      else if (eventName === "citations") handlers.onCitations?.(parsed as Citation[]);
      else if (eventName === "token") handlers.onToken?.(String(parsed.delta ?? ""));
      else if (eventName === "claim_verified") handlers.onClaimVerified?.(parsed as ClaimVerification);
      else if (eventName === "done") handlers.onDone?.(parsed as QueryResponse);
    }
  }
}

// --- Export Verified Report ---
export async function exportReport(params: {
  format: ExportFormat;
  conversationId?: string | null;
  workspaceId?: string | null;
  title?: string;
  responses?: QueryResponse[];
}): Promise<void> {
  const res = await fetch(`${API_BASE}/api/export/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      format: params.format,
      conversation_id: params.conversationId || null,
      workspace_id: params.workspaceId || null,
      title: params.title || "CitationRAG Verified Report",
      responses: params.responses || [],
    }),
  });
  if (!res.ok) {
    throw new Error(`Export failed with status ${res.status}`);
  }
  const blob = await res.blob();
  const ext = params.format === "markdown" ? "md" : params.format;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `citationrag_verified_report.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function getDocumentPdfUrl(docId: string): string {
  return `${API_BASE}/api/documents/${encodeURIComponent(docId)}/pdf`;
}

export function getPageImageUrl(docId: string, pageNumber: number, dpi = 150): string {
  return `${API_BASE}/api/documents/${encodeURIComponent(docId)}/pages/${pageNumber}/image?dpi=${dpi}`;
}
