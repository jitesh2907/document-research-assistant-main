"use client";

import React, { useState } from "react";
import {
  Layers,
  ShieldCheck,
  Search,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  X,
  Sparkles,
  Split,
  FileCheck2,
  Globe2,
  PackageCheck,
  Download,
  FolderOpen,
  Cloud,
  FileText,
  Boxes,
} from "lucide-react";

export function PhaseBanner() {
  const [modalOpen, setModalOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<
    "phase1" | "phase2" | "phase3" | "phase4"
  >("phase1");

  return (
    <>
      {/* Top Interactive Phase Status Bar */}
      <div className="bg-slate-900 text-slate-100 border-b border-slate-800 px-4 py-2 shrink-0">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            {/* Phase 1 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 px-2 py-0.5 text-[11px] font-medium text-indigo-200">
              <span className="rounded bg-indigo-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 1
              </span>
              <span className="font-semibold text-white">Core MVP:</span>
              <span className="text-slate-300 hidden md:inline">
                Hybrid Search (Dense + BM25) • LangGraph • Split Viewer
              </span>
            </div>

            {/* Phase 2 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 px-2 py-0.5 text-[11px] font-medium text-emerald-200">
              <span className="rounded bg-emerald-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 2
              </span>
              <span className="font-semibold text-white">Trust UX:</span>
              <span className="text-slate-300 hidden md:inline">
                Bounding-Box Highlights • Green/Amber/Red Traffic Lights
              </span>
            </div>

            {/* Phase 3 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 border border-amber-400/30 px-2 py-0.5 text-[11px] font-medium text-amber-200">
              <span className="rounded bg-amber-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 3
              </span>
              <span className="font-semibold text-white">Universal Access:</span>
              <span className="text-slate-300 hidden md:inline">
                BYOK Cloud Toggle • .docx/.pptx/OCR • Workspaces
              </span>
            </div>

            {/* Phase 4 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/15 border border-sky-400/30 px-2 py-0.5 text-[11px] font-medium text-sky-200">
              <span className="rounded bg-sky-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 4
              </span>
              <span className="font-semibold text-white">Distribution:</span>
              <span className="text-slate-300 hidden md:inline">
                Docker Compose • Demo Docs • PDF/MD/DOCX Export
              </span>
            </div>
          </div>

          {/* Interactive Info Button */}
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 px-2.5 py-1 text-[11px] font-semibold text-slate-200 transition-colors cursor-pointer"
          >
            <HelpCircle className="h-3.5 w-3.5 text-indigo-400" />
            Phase Roadmap &amp; Architecture
          </button>
        </div>
      </div>

      {/* Interactive Phase Architecture Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="w-full max-w-4xl rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[88vh]">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
              <div className="flex items-center gap-2.5">
                <div className="rounded-lg bg-indigo-600 p-2 text-white">
                  <Layers className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Product Roadmap &amp; Phase Architecture
                  </h3>
                  <p className="text-xs text-slate-500">
                    4-Phase Engineering Framework: From Core MVP to Portfolio-Ready Distribution
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* 4 Tabs */}
            <div className="flex flex-wrap border-b border-slate-200 bg-slate-100/70 px-6 pt-2 gap-1">
              <button
                type="button"
                onClick={() => setActiveTab("phase1")}
                className={`flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase1"
                    ? "border-indigo-600 text-indigo-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <Search className="h-3.5 w-3.5" />
                Phase 1: Core MVP
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("phase2")}
                className={`flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase2"
                    ? "border-emerald-600 text-emerald-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Phase 2: Trust UX
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("phase3")}
                className={`flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase3"
                    ? "border-amber-600 text-amber-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <Globe2 className="h-3.5 w-3.5" />
                Phase 3: Universal Access
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("phase4")}
                className={`flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase4"
                    ? "border-sky-600 text-sky-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <PackageCheck className="h-3.5 w-3.5" />
                Phase 4: Distribution
              </button>
            </div>

            {/* Modal Content */}
            <div className="p-6 overflow-y-auto space-y-4 text-xs text-slate-700 leading-relaxed">
              {activeTab === "phase1" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-4 space-y-2">
                    <h4 className="text-sm font-bold text-indigo-950 flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-indigo-600" />
                      Phase 1: Proving the Core Value Proposition
                    </h4>
                    <p className="text-indigo-900">
                      Phase 1 builds the foundational hybrid search, self-reflection grading, and side-by-side reading engines that make document research accurate and verifiable.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Search className="h-4 w-4 text-indigo-600" />
                        1. Hybrid Search
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Fuses <strong>FastEmbed dense vectors</strong> (BAAI/bge-small-en-v1.5) with <strong>BM25 sparse tokens</strong> via <strong>Reciprocal Rank Fusion (RRF)</strong>. Solves lexical mismatch and retrieves accurate tables, numbers, and clauses.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <FileCheck2 className="h-4 w-4 text-emerald-600" />
                        2. LangGraph Verifier
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Stateful <strong>LangGraph pipeline</strong>: Query Decomposition &rarr; Hybrid Retrieval &rarr; Document Relevance Grader &rarr; Answer Synthesis &rarr; Self-Reflection Verification &rarr; Revision.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Split className="h-4 w-4 text-amber-600" />
                        3. Split PDF Viewer
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Synchronized side-by-side layout. Clicking any citation jumps directly to the cited page, auto-centers the viewport, and renders high-DPI canvas or fallback images.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "phase2" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-4 space-y-2">
                    <h4 className="text-sm font-bold text-emerald-950 flex items-center gap-2">
                      <ShieldCheck className="h-4 w-4 text-emerald-600" />
                      Phase 2: Making Verification Visually Impressive &amp; Intuitive
                    </h4>
                    <p className="text-emerald-900">
                      Phase 2 transforms robotic bracket citations into visual trust. Users never have to wonder if a claim is accurate—the exact sentence glows directly on the document page with confidence color coding.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <div className="h-3 w-3 rounded-sm bg-yellow-400 border border-emerald-600" />
                        Bounding-Box Document Highlighting
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        During ingestion, PyMuPDF extracts exact paragraph and table boundaries: <code>(x0, y0, x1, y1)</code> normalized to 0.0–1.0. Hovering or clicking footnotes triggers glowing pulse overlays directly over the physical text.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                        Traffic-Light Claim Badges
                      </div>
                      <div className="space-y-1.5 text-[11px]">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded bg-emerald-100 text-emerald-800 px-2 py-0.5 font-bold">
                            <CheckCircle2 className="h-3 w-3 text-emerald-600" /> Green • Verified
                          </span>
                          <span>Direct textual and numeric match with source text.</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded bg-amber-100 text-amber-800 px-2 py-0.5 font-bold">
                            <AlertTriangle className="h-3 w-3 text-amber-600" /> Amber • Inferred
                          </span>
                          <span>Multi-hop inference synthesized across sections.</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded bg-rose-100 text-rose-800 px-2 py-0.5 font-bold">
                            <XCircle className="h-3 w-3 text-rose-600" /> Red • Stripped
                          </span>
                          <span>Unsupported claims are automatically removed.</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "phase3" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-amber-100 bg-amber-50/50 p-4 space-y-2">
                    <h4 className="text-sm font-bold text-amber-950 flex items-center gap-2">
                      <Globe2 className="h-4 w-4 text-amber-600" />
                      Phase 3: Universal Access (Making It Useful for Everyone &amp; Messy Files)
                    </h4>
                    <p className="text-amber-900">
                      Eliminates setup friction for non-developers and handles messy real-world business formats—scanned receipts, slide decks, spreadsheets, and web links.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Cloud className="h-4 w-4 text-amber-600" />
                        1. Dual-Mode BYOK Inference
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Switch between <strong>100% Private Local</strong> (Ollama on your GPU) and <strong>BYOK Cloud</strong> (Groq for blazing speed, OpenAI, or Gemini). Non-developers can run instant queries without installing Python or local models.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <FileText className="h-4 w-4 text-indigo-600" />
                        2. .docx / .pptx / OCR Support
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Universal file loaders support <code>.docx</code>, <code>.pptx</code> slides, <code>.xlsx</code> / <code>.csv</code> tables, <code>.md</code>, web URLs, and YouTube transcripts. Automated <strong>RapidOCR fallback</strong> extracts scanned PDFs and images.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <FolderOpen className="h-4 w-4 text-emerald-600" />
                        3. Smart Workspaces
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Organize documents into dedicated collections (e.g., <em>Semester 3 Notes</em>, <em>Tax &amp; Invoices</em>, <em>Thesis Papers</em>). Toggle individual files active/inactive to scope research queries precisely.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "phase4" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-4 space-y-2">
                    <h4 className="text-sm font-bold text-sky-950 flex items-center gap-2">
                      <PackageCheck className="h-4 w-4 text-sky-600" />
                      Phase 4: Distribution (Turning It Into a Shareable, Portfolio-Ready Product)
                    </h4>
                    <p className="text-sky-900">
                      Package the entire stack into a turnkey distribution with zero configuration required, built-in domain demo files, and multi-format report exports.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Boxes className="h-4 w-4 text-sky-600" />
                        1. One-Command Docker Compose
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Bundles FastAPI backend, Qdrant vector engine, and Next.js React 19 frontend into a single <code>docker compose up --build</code> file with automatic healthchecks and volume persistence.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <FileCheck2 className="h-4 w-4 text-emerald-600" />
                        2. Pre-loaded Demo Docs
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Ships with 3 pre-loaded domain documents (Research Paper, Q3 Financial Report with ruled tables, Enterprise SLA Contract) and suggested starter prompts ready to verify within 5 seconds.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Download className="h-4 w-4 text-amber-600" />
                        3. Multi-Format Report Export
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Export complete research threads or executive summaries into <strong>Markdown (<code>.md</code>)</strong>, Microsoft <strong>Word (<code>.docx</code>)</strong>, or publication-grade <strong>PDF (<code>.pdf</code>)</strong> with verified footnotes and ratings.
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-3">
              <span className="text-[11px] text-slate-500">
                4-Phase Architecture: Hybrid Search &bull; Bounding Boxes &bull; Universal Formats &bull; Docker
              </span>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 cursor-pointer"
              >
                Close Roadmap
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
