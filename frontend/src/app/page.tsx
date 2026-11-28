"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  FileUp,
  Loader2,
  Search,
  Sparkles,
  Trash2,
  ShieldCheck,
  Settings,
  Lock,
  Cloud,
  Link2,
  RotateCcw,
  FolderOpen,
  Plus,
  FileText,
  Scale,
  Download,
  History,
  MessageSquarePlus,
} from "lucide-react";
import {
  createWorkspace,
  deleteConversation,
  deleteDocument,
  exportReport,
  getConversation,
  getHealth,
  getStarterQuestions,
  ingestUrl,
  listConversations,
  listDocuments,
  listWorkspaces,
  loadSampleWorkspace,
  streamQueryDocuments,
  toggleDocumentActive,
  uploadDocument,
} from "@/lib/api";
import type {
  Citation,
  ClaimVerification,
  ConversationInfo,
  DocumentInfo,
  ExportFormat,
  HealthResponse,
  InferenceSettings,
  PipelineStepTrace,
  QueryResponse,
  StarterQuestion,
  WorkflowMode,
  WorkspaceInfo,
} from "@/lib/types";
import dynamic from "next/dynamic";
import { AnswerWithFootnotes } from "@/components/AnswerWithFootnotes";
import { VerificationInspector } from "@/components/VerificationInspector";
import { SettingsModal } from "@/components/SettingsModal";
import { LangGraphVisualizer } from "@/components/LangGraphVisualizer";

const PdfViewerPane = dynamic(
  () => import("@/components/PdfViewerPane").then((mod) => mod.PdfViewerPane),
  {
    ssr: false,
    loading: () => (
      <div className="h-full flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-400">
        <Loader2 className="h-8 w-8 animate-spin text-slate-300 mb-2" />
        <span className="text-xs">Loading Document Viewer...</span>
      </div>
    ),
  }
);

const DEFAULT_INFERENCE: InferenceSettings = {
  inferenceMode: "local",
  llmProvider: "ollama",
  apiKey: "",
  ollamaBaseUrl: "http://127.0.0.1:11434",
  model: "llama3.1:8b",
};

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceInfo[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string>("default");
  const [newWorkspaceName, setNewWorkspaceName] = useState("");
  const [creatingWorkspace, setCreatingWorkspace] = useState(false);

  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [conversations, setConversations] = useState<ConversationInfo[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [threadResponses, setThreadResponses] = useState<QueryResponse[]>([]);

  const [starterQuestions, setStarterQuestions] = useState<StarterQuestion[]>([]);
  const [inference, setInference] = useState<InferenceSettings>(DEFAULT_INFERENCE);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [question, setQuestion] = useState("");
  const [urlInput, setUrlInput] = useState("");
  const [uploading, setUploading] = useState(false);
  const [ingestingUrl, setIngestingUrl] = useState(false);
  const [loadingSamples, setLoadingSamples] = useState(false);
  const [querying, setQuerying] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Live streaming state + active turn
  const [response, setResponse] = useState<QueryResponse | null>(null);
  const [streamAnswer, setStreamAnswer] = useState("");
  const [streamCitations, setStreamCitations] = useState<Citation[]>([]);
  const [streamClaims, setStreamClaims] = useState<ClaimVerification[]>([]);
  const [streamTrace, setStreamTrace] = useState<PipelineStepTrace[]>([]);

  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const [previewCitation, setPreviewCitation] = useState<Citation | null>(null);
  const [viewerDocId, setViewerDocId] = useState<string | null>(null);
  const [viewerPage, setViewerPage] = useState<number>(1);
  const [splitLayout, setSplitLayout] = useState<"standard" | "wideDoc">("standard");

  useEffect(() => {
    try {
      const saved = localStorage.getItem("citationrag_inference");
      if (saved) {
        setInference({ ...DEFAULT_INFERENCE, ...JSON.parse(saved) });
      }
    } catch {
      // ignore storage issues
    }
  }, []);

  const updateInference = (next: InferenceSettings) => {
    setInference(next);
    try {
      localStorage.setItem("citationrag_inference", JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const refreshWorkspace = useCallback(
    async (wsId = activeWorkspaceId) => {
      try {
        const [wsList, docs, convs, h, starters] = await Promise.all([
          listWorkspaces(),
          listDocuments(wsId),
          listConversations(wsId),
          getHealth(),
          getStarterQuestions(),
        ]);
        setWorkspaces(wsList);
        setDocuments(docs);
        setConversations(convs);
        setHealth(h);
        setStarterQuestions(starters);
        setViewerDocId((prev) => {
          if (docs.length === 0) return null;
          if (!prev || !docs.some((d) => d.doc_id === prev)) {
            setViewerPage(1);
            return docs[0].doc_id;
          }
          return prev;
        });
      } catch (err) {
        setError(
          err instanceof Error
            ? `${err.message} (If running on Vercel, configure NEXT_PUBLIC_API_URL in Project Settings)`
            : "Unable to connect to backend. If running on Vercel, please set NEXT_PUBLIC_API_URL in Project Settings."
        );
      }
    },
    [activeWorkspaceId]
  );

  useEffect(() => {
    refreshWorkspace(activeWorkspaceId);
  }, [activeWorkspaceId, refreshWorkspace]);

  const handleSelectWorkspace = (wsId: string) => {
    setActiveWorkspaceId(wsId);
    setActiveConversationId(null);
    setThreadResponses([]);
    setResponse(null);
    setActiveCitation(null);
    setViewerDocId(null);
  };

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWorkspaceName.trim()) return;
    setError(null);
    try {
      const created = await createWorkspace(newWorkspaceName.trim());
      setNewWorkspaceName("");
      setCreatingWorkspace(false);
      handleSelectWorkspace(created.workspace_id);
      await refreshWorkspace(created.workspace_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create workspace.");
    }
  };

  const handleOpenConversation = async (convId: string) => {
    setError(null);
    try {
      const detail = await getConversation(convId);
      setActiveConversationId(convId);
      const turns = detail.messages
        .map((m) => m.query_response)
        .filter((r): r is QueryResponse => Boolean(r));
      setThreadResponses(turns);
      const lastTurn = turns[turns.length - 1] ?? null;
      setResponse(lastTurn);
      if (lastTurn && lastTurn.citations.length > 0) {
        handleSelectCitation(lastTurn.citations[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setThreadResponses([]);
    setResponse(null);
    setActiveCitation(null);
  };

  const handleDeleteConversation = async (convId: string) => {
    try {
      await deleteConversation(convId);
      if (activeConversationId === convId) {
        handleNewChat();
      }
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete conversation.");
    }
  };

  const handleUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setError(null);
    setUploading(true);
    try {
      let lastDoc: DocumentInfo | null = null;
      for (const file of Array.from(files)) {
        lastDoc = await uploadDocument(file, activeWorkspaceId);
      }
      await refreshWorkspace();
      if (lastDoc) {
        setViewerDocId(lastDoc.doc_id);
        setViewerPage(1);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload document.");
    } finally {
      setUploading(false);
    }
  };

  const handleIngestUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim() || ingestingUrl) return;
    setError(null);
    setIngestingUrl(true);
    try {
      const doc = await ingestUrl(urlInput.trim(), activeWorkspaceId);
      setUrlInput("");
      await refreshWorkspace();
      setViewerDocId(doc.doc_id);
      setViewerPage(1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest URL.");
    } finally {
      setIngestingUrl(false);
    }
  };

  const handleLoadSamples = async () => {
    setError(null);
    setLoadingSamples(true);
    try {
      const loaded = await loadSampleWorkspace(activeWorkspaceId);
      await refreshWorkspace();
      if (loaded.length > 0) {
        setViewerDocId(loaded[0].doc_id);
        setViewerPage(1);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sample workspace.");
    } finally {
      setLoadingSamples(false);
    }
  };

  const handleToggleActive = async (doc: DocumentInfo) => {
    try {
      await toggleDocumentActive(doc.doc_id, !doc.is_active);
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle document.");
    }
  };

  const handleDelete = async (docId: string) => {
    setError(null);
    try {
      await deleteDocument(docId);
      if (viewerDocId === docId) {
        setViewerDocId(null);
        setViewerPage(1);
      }
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete document.");
    }
  };

  const handleSelectCitation = (citation: Citation) => {
    setActiveCitation(citation);
    setPreviewCitation(null);
    setViewerDocId(citation.doc_id);
    setViewerPage(citation.page_number);
  };

  const handleHoverCitation = (citation: Citation | null) => {
    setPreviewCitation(citation);
    if (citation) {
      setViewerDocId(citation.doc_id);
      setViewerPage(citation.page_number);
    }
  };

  const runStreamWorkflow = async (qText: string, workflowMode: WorkflowMode = "qa") => {
    if (!qText.trim() || querying) return;
    setError(null);
    setQuerying(true);
    setQuestion(qText);
    setResponse(null);
    setStreamAnswer("");
    setStreamCitations([]);
    setStreamClaims([]);
    setStreamTrace([]);

    try {
      await streamQueryDocuments(
        {
          question: qText.trim(),
          workspace_id: activeWorkspaceId,
          conversation_id: activeConversationId,
          top_k: workflowMode === "qa" ? 8 : 10,
          workflow_mode: workflowMode,
          inference_mode: inference.inferenceMode,
          llm_provider: inference.llmProvider,
          api_key: inference.inferenceMode === "cloud" ? inference.apiKey || null : null,
          ollama_base_url: inference.ollamaBaseUrl,
          model: inference.model || null,
        },
        {
          onTrace: (step) => setStreamTrace((prev) => [...prev, step]),
          onCitations: (cits) => {
            setStreamCitations(cits);
            if (cits.length > 0) {
              setViewerDocId(cits[0].doc_id);
              setViewerPage(cits[0].page_number);
            }
          },
          onToken: (delta) => setStreamAnswer((prev) => prev + delta),
          onClaimVerified: (cl) => setStreamClaims((prev) => [...prev, cl]),
          onDone: async (finalResp) => {
            setResponse(finalResp);
            setActiveConversationId(finalResp.conversation_id ?? null);
            setThreadResponses((prev) => [...prev, finalResp]);
            if (finalResp.citations.length > 0) {
              handleSelectCitation(finalResp.citations[0]);
            }
            await refreshWorkspace();
          },
        }
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Streaming query failed.");
    } finally {
      setQuerying(false);
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    await runStreamWorkflow(question, "qa");
  };

  const handleExport = async (format: ExportFormat) => {
    if (exporting) return;
    setError(null);
    setExporting(true);
    try {
      const wsName =
        workspaces.find((w) => w.workspace_id === activeWorkspaceId)?.name ??
        "Research Workspace";
      await exportReport({
        format,
        conversationId: activeConversationId,
        workspaceId: activeWorkspaceId,
        title: `${wsName} — Verified Research Report`,
        responses: activeConversationId ? [] : response ? [response] : threadResponses,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export report.");
    } finally {
      setExporting(false);
    }
  };

  const activeDocCount = documents.filter((d) => d.is_active).length;
  const activeWs = workspaces.find((w) => w.workspace_id === activeWorkspaceId);

  return (
    <div className="min-h-screen flex flex-col bg-slate-100 text-slate-900">
      <SettingsModal
        open={settingsOpen}
        settings={inference}
        onChange={updateInference}
        onClose={() => setSettingsOpen(false)}
      />

      {/* Top Bar */}
      <header className="border-b border-slate-200 bg-white/95 backdrop-blur-xs px-5 py-3 flex flex-wrap items-center justify-between gap-3 shadow-2xs">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-950 via-slate-900 to-indigo-900 text-white flex items-center justify-center shadow-xs ring-1 ring-slate-900/10">
            <BookOpen className="h-4 w-4 text-indigo-300" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-bold tracking-tight text-slate-900">
                CitationRAG
              </h1>
              <span className="rounded-md bg-indigo-50 border border-indigo-200/80 px-1.5 py-0.2 text-[10px] font-bold text-indigo-700 uppercase tracking-wider">
                Research Assistant
              </span>
            </div>
            <p className="text-[11px] text-slate-500">
              Grounded Multi-Document Search • Self-Reflection Verification • Split Canvas
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {/* Split View Layout Toggle */}
          <button
            type="button"
            onClick={() => setSplitLayout((prev) => (prev === "standard" ? "wideDoc" : "standard"))}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
            title="Toggle Split-Screen Layout Ratio"
          >
            <span>Split:</span>
            <span className="font-mono text-indigo-700 font-bold">
              {splitLayout === "standard" ? "50/50" : "40/60 Wide"}
            </span>
          </button>

          {health && (
            <span className="rounded-full bg-slate-100 border border-slate-200 px-2.5 py-1 text-slate-700">
              {activeDocCount}/{documents.length} active • {health.conversation_count} saved chats • OCR: {health.ocr_backend}
            </span>
          )}

          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold cursor-pointer transition-colors ${
              inference.inferenceMode === "local"
                ? "border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                : "border-indigo-300 bg-indigo-50 text-indigo-800 hover:bg-indigo-100"
            }`}
          >
            {inference.inferenceMode === "local" ? (
              <>
                <Lock className="h-3.5 w-3.5" />
                Private Local ({inference.llmProvider})
              </>
            ) : (
              <>
                <Cloud className="h-3.5 w-3.5" />
                BYOK Cloud ({inference.llmProvider})
              </>
            )}
            <Settings className="h-3.5 w-3.5 opacity-75" />
          </button>
        </div>
      </header>

      {error && (
        <div className="mx-5 mt-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError(null)}
            className="font-semibold underline ml-4 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main 3-Column Research Workspace */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 p-4 min-h-0">
        {/* Left Sidebar: Smart Workspaces, Files, & Persistent Chat History */}
        <aside className={`${splitLayout === "wideDoc" ? "lg:col-span-2" : "lg:col-span-3"} flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs overflow-y-auto`}>
          {/* Smart Workspaces / Collections */}
          <div className="space-y-2 border-b border-slate-200 pb-3">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <FolderOpen className="h-3.5 w-3.5 text-indigo-600" />
                Workspaces
              </span>
              <button
                type="button"
                onClick={() => setCreatingWorkspace((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline cursor-pointer"
              >
                <Plus className="h-3 w-3" />
                New Folder
              </button>
            </div>

            <select
              value={activeWorkspaceId}
              onChange={(e) => handleSelectWorkspace(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-800"
            >
              {workspaces.map((ws) => (
                <option key={ws.workspace_id} value={ws.workspace_id}>
                  {ws.name} ({ws.document_count} files)
                </option>
              ))}
            </select>

            {creatingWorkspace && (
              <form onSubmit={handleCreateWorkspace} className="flex gap-1.5">
                <input
                  type="text"
                  value={newWorkspaceName}
                  onChange={(e) => setNewWorkspaceName(e.target.value)}
                  placeholder="e.g., Semester 3 Notes"
                  className="flex-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white cursor-pointer"
                >
                  Create
                </button>
              </form>
            )}
          </div>

          {/* Files Header */}
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
              Files • Multi-Format ({activeDocCount}/{documents.length} active)
            </h2>
            <button
              type="button"
              onClick={handleLoadSamples}
              disabled={loadingSamples}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
              title="Load pre-loaded sample documents"
            >
              <RotateCcw className={`h-3 w-3 ${loadingSamples ? "animate-spin" : ""}`} />
              Sample Docs
            </button>
          </div>

          <label className="flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50/70 px-3 py-3 text-center hover:border-slate-400 hover:bg-slate-50 transition-colors cursor-pointer">
            {uploading ? (
              <Loader2 className="h-4 w-4 animate-spin text-slate-600 mb-1" />
            ) : (
              <FileUp className="h-4 w-4 text-slate-500 mb-1" />
            )}
            <span className="text-xs font-medium text-slate-700">
              {uploading ? "Indexing..." : `Add Files to ${activeWs?.name ?? "Workspace"}`}
            </span>
            <span className="text-[10px] text-slate-500">
              PDF (OCR), DOCX, PPTX, XLSX, CSV, MD, Images
            </span>
            <input
              type="file"
              accept=".pdf,.docx,.pptx,.xlsx,.csv,.md,.markdown,.txt,.png,.jpg,.jpeg,.webp,.tiff,.bmp"
              multiple
              disabled={uploading}
              onChange={(e) => handleUpload(e.target.files)}
              className="hidden"
            />
          </label>

          <form onSubmit={handleIngestUrl} className="flex gap-1.5">
            <div className="relative flex-1">
              <Link2 className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2" />
              <input
                type="url"
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="Paste web URL or YouTube link..."
                className="w-full rounded-lg border border-slate-200 pl-7 pr-2 py-1.5 text-xs focus:border-slate-400 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={ingestingUrl || !urlInput.trim()}
              className="rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-40 cursor-pointer"
            >
              {ingestingUrl ? "..." : "Add"}
            </button>
          </form>

          <div className="max-h-48 overflow-y-auto space-y-1.5 pr-0.5">
            {documents.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-4">
                No files in this folder yet.
              </p>
            ) : (
              documents.map((doc) => {
                const isViewing = viewerDocId === doc.doc_id;
                return (
                  <div
                    key={doc.doc_id}
                    className={`rounded-lg border p-2 transition-colors ${
                      isViewing
                        ? "border-slate-400 bg-slate-50"
                        : "border-slate-200 bg-white"
                    } ${!doc.is_active ? "opacity-55" : ""}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <label className="flex items-start gap-2 min-w-0 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={doc.is_active}
                          onChange={() => handleToggleActive(doc)}
                          className="mt-0.5 rounded border-slate-300"
                          title="Include/exclude file from active chat"
                        />
                        <div className="min-w-0">
                          <button
                            type="button"
                            onClick={() => {
                              setViewerDocId(doc.doc_id);
                              setViewerPage(1);
                            }}
                            className="text-xs font-semibold text-slate-900 hover:underline text-left truncate block max-w-[165px] cursor-pointer"
                          >
                            {doc.filename}
                          </button>
                          <div className="flex flex-wrap items-center gap-1 text-[10px] text-slate-500 mt-0.5">
                            <span className="uppercase font-mono bg-slate-100 px-1 rounded">
                              {doc.source_type}
                            </span>
                            <span>{doc.page_count}p</span>
                            {doc.table_count > 0 && (
                              <span className="bg-indigo-50 text-indigo-700 px-1 rounded">
                                {doc.table_count} tbl
                              </span>
                            )}
                            {doc.ocr_pages > 0 && (
                              <span className="bg-amber-50 text-amber-800 px-1 rounded">
                                OCR
                              </span>
                            )}
                          </div>
                        </div>
                      </label>
                      <button
                        type="button"
                        onClick={() => handleDelete(doc.doc_id)}
                        className="text-slate-400 hover:text-rose-600 p-0.5 cursor-pointer"
                        aria-label={`Delete ${doc.filename}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Persistent Chat History */}
          <div className="border-t border-slate-200 pt-3 flex-1 flex flex-col min-h-[140px]">
            <div className="flex items-center justify-between mb-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <History className="h-3.5 w-3.5 text-slate-500" />
                Saved Chats ({conversations.length})
              </span>
              <button
                type="button"
                onClick={handleNewChat}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline cursor-pointer"
              >
                <MessageSquarePlus className="h-3 w-3" />
                New Chat
              </button>
            </div>
            <div className="flex-1 overflow-y-auto space-y-1">
              {conversations.length === 0 ? (
                <p className="text-[11px] text-slate-400 py-2">
                  Questions automatically save to SQLite history.
                </p>
              ) : (
                conversations.map((conv) => (
                  <div
                    key={conv.conversation_id}
                    className={`flex items-center justify-between gap-1 rounded-lg border px-2.5 py-1.5 text-xs ${
                      activeConversationId === conv.conversation_id
                        ? "border-indigo-300 bg-indigo-50/70 font-semibold text-indigo-950"
                        : "border-slate-200 bg-white hover:bg-slate-50 text-slate-700"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => handleOpenConversation(conv.conversation_id)}
                      className="truncate text-left flex-1 cursor-pointer"
                    >
                      {conv.title}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteConversation(conv.conversation_id)}
                      className="text-slate-400 hover:text-rose-600 cursor-pointer"
                      aria-label="Delete thread"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </aside>

        {/* Center Column: Study/Work Tools, Streaming Q&A, Traffic-Light Inspector */}
        <section className="lg:col-span-4 flex flex-col gap-3 min-h-0 overflow-y-auto">
          {/* One-Click Everyday Workflows + Export Bar */}
          <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Workflows &amp; Export
              </span>
              {(response || activeConversationId) && (
                <div className="flex items-center gap-1">
                  <span className="text-[10px] text-slate-500 font-medium mr-1 hidden sm:inline">Export Report:</span>
                  <Download className="h-3 w-3 text-slate-400 mr-0.5" />
                  {(["markdown", "docx", "pdf"] as ExportFormat[]).map((fmt) => (
                    <button
                      key={fmt}
                      type="button"
                      disabled={exporting}
                      onClick={() => handleExport(fmt)}
                      className="rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700 cursor-pointer"
                      title={`Export verified findings as .${fmt.toUpperCase()}`}
                    >
                      {fmt === "markdown" ? ".MD" : `.${fmt}`}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={querying || activeDocCount === 0}
                onClick={() =>
                  runStreamWorkflow(
                    "Generate an Executive Summary Brief across all active documents",
                    "executive_summary"
                  )
                }
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50/70 hover:bg-indigo-100 px-2.5 py-2 text-xs font-semibold text-indigo-900 disabled:opacity-40 cursor-pointer"
              >
                <FileText className="h-3.5 w-3.5" />
                Executive Summary
              </button>
              <button
                type="button"
                disabled={querying || activeDocCount === 0}
                onClick={() =>
                  runStreamWorkflow(
                    "Find contradictions, conflicting numbers, dates, or coverage gaps across active documents",
                    "contradiction_finder"
                  )
                }
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50/80 hover:bg-amber-100 px-2.5 py-2 text-xs font-semibold text-amber-900 disabled:opacity-40 cursor-pointer"
              >
                <Scale className="h-3.5 w-3.5" />
                Contradiction Finder
              </button>
            </div>
          </div>

          {/* Multi-Hop Query Form */}
          <form
            onSubmit={handleAsk}
            className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs space-y-2.5"
          >
            <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
              <span className="inline-flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                Ask Across {activeDocCount} Active File(s)
              </span>
              {querying && (
                <span className="text-[11px] font-medium text-indigo-600 animate-pulse">
                  Streaming &amp; verifying...
                </span>
              )}
            </div>
            <textarea
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a cross-document question, or run a tool above..."
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:outline-none"
            />
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] text-slate-500 inline-flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                Live traffic-light verification
              </span>
              <button
                type="submit"
                disabled={querying || activeDocCount === 0 || !question.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
              >
                {querying ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Streaming...
                  </>
                ) : (
                  <>
                    <Search className="h-3.5 w-3.5" />
                    Ask &amp; Verify
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Starter Questions */}
          {starterQuestions.length > 0 && !response && !querying && (
            <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 flex items-center justify-between">
                <span>Starter Research Questions</span>
                <span className="text-[10px] text-indigo-600 font-normal">Instant citation verification</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {starterQuestions.map((sq, idx) => (
                  <button
                    key={idx}
                    type="button"
                    disabled={querying || activeDocCount === 0}
                    onClick={() => runStreamWorkflow(sq.question, "qa")}
                    className="text-left rounded-lg border border-slate-200 bg-slate-50 hover:bg-amber-50 hover:border-amber-300 px-2.5 py-1.5 text-[11px] text-slate-700 transition-colors cursor-pointer disabled:opacity-40"
                  >
                    <span className="font-semibold text-indigo-700 mr-1">
                      [{sq.category}]
                    </span>
                    {sq.question}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* LangGraph Self-Reflection Verifier Pipeline Visualizer */}
          {(querying || streamTrace.length > 0 || (response && response.pipeline_trace.length > 0)) && (
            <LangGraphVisualizer
              pipelineTrace={response ? response.pipeline_trace : streamTrace}
              isQuerying={querying}
              modelUsed={response?.model_used}
              inferenceModeUsed={response?.inference_mode_used}
              subQueries={response?.sub_queries}
            />
          )}

          {/* Live Streaming Output OR Final Verified Answer */}
          {querying ? (
            <div className="rounded-xl border border-indigo-200 bg-white p-4 shadow-xs space-y-3">
              <div className="flex items-center justify-between text-xs font-semibold text-indigo-800">
                <span>Grounded Answer Synthesis</span>
                <span className="font-mono text-[11px]">
                  {streamTrace.length > 0
                    ? streamTrace[streamTrace.length - 1].node
                    : "starting..."}
                </span>
              </div>
              {streamAnswer ? (
                <AnswerWithFootnotes
                  answer={streamAnswer}
                  citations={streamCitations}
                  claims={streamClaims}
                  strippedClaims={[]}
                  activeCitationId={
                    (previewCitation ?? activeCitation)?.citation_id ?? null
                  }
                  onSelectCitation={handleSelectCitation}
                  onHoverCitation={handleHoverCitation}
                />
              ) : (
                <p className="text-xs text-slate-500">
                  Decomposing query &amp; retrieving hybrid evidence...
                </p>
              )}
            </div>
          ) : response ? (
            <>
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between mb-2">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Verified {response.workflow_mode.replace("_", " ")}
                  </h2>
                  {threadResponses.length > 1 && (
                    <span className="text-[11px] text-slate-400">
                      Turn {threadResponses.length} in thread
                    </span>
                  )}
                </div>
                <AnswerWithFootnotes
                  answer={response.answer}
                  citations={response.citations}
                  claims={response.claims}
                  strippedClaims={response.stripped_claims}
                  activeCitationId={
                    (previewCitation ?? activeCitation)?.citation_id ?? null
                  }
                  onSelectCitation={handleSelectCitation}
                  onHoverCitation={handleHoverCitation}
                />
              </div>

              <VerificationInspector
                response={response}
                activeCitationId={
                  (previewCitation ?? activeCitation)?.citation_id ?? null
                }
                onSelectCitation={handleSelectCitation}
                onHoverCitation={handleHoverCitation}
              />
            </>
          ) : null}
        </section>

        {/* Right Pane: Split PDF Viewer with Bounding-Box Overlays */}
        <section className={`${splitLayout === "wideDoc" ? "lg:col-span-6" : "lg:col-span-5"} h-[78vh] lg:h-[calc(100vh-6.25rem)] min-h-[520px]`}>
          <PdfViewerPane
            documents={documents}
            activeDocId={viewerDocId}
            activePage={viewerPage}
            activeCitation={activeCitation}
            previewCitation={previewCitation}
            claims={response?.claims ?? streamClaims}
            onSelectDoc={(docId) => setViewerDocId(docId)}
            onChangePage={(page) => setViewerPage(page)}
          />
        </section>
      </main>
    </div>
  );
}
