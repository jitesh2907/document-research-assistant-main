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
} from "lucide-react";

export function PhaseBanner() {
  const [modalOpen, setModalOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<"phase1" | "phase2">("phase1");

  return (
    <>
      {/* Top Interactive Phase Status Bar */}
      <div className="bg-slate-900 text-slate-100 border-b border-slate-800 px-4 py-2 shrink-0">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            {/* Phase 1 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 px-2.5 py-1 text-[11px] font-medium text-indigo-200">
              <span className="rounded bg-indigo-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 1
              </span>
              <span className="font-semibold text-white">Core MVP:</span>
              <span className="text-slate-300">
                Hybrid Search (Dense + BM25) • LangGraph Verifier • Split PDF Viewer
              </span>
            </div>

            {/* Phase 2 Badge */}
            <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 px-2.5 py-1 text-[11px] font-medium text-emerald-200">
              <span className="rounded bg-emerald-500 text-white px-1.5 py-0.2 font-mono font-bold text-[9px]">
                PHASE 2
              </span>
              <span className="font-semibold text-white">Trust UX:</span>
              <span className="text-slate-300">
                Bounding-Box Highlights • Green/Amber/Red Traffic Lights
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
            Phase Specifications &amp; Architecture
          </button>
        </div>
      </div>

      {/* Interactive Phase Architecture Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="w-full max-w-3xl rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[85vh]">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
              <div className="flex items-center gap-2.5">
                <div className="rounded-lg bg-indigo-600 p-2 text-white">
                  <Layers className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    System Architecture &amp; Phase Roadmap
                  </h3>
                  <p className="text-xs text-slate-500">
                    Core MVP guarantees and Trust UX verification implementation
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

            {/* Tabs */}
            <div className="flex border-b border-slate-200 bg-slate-100/70 px-6 pt-2">
              <button
                type="button"
                onClick={() => setActiveTab("phase1")}
                className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase1"
                    ? "border-indigo-600 text-indigo-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <Search className="h-3.5 w-3.5" />
                Phase 1: Core MVP (Hybrid Search + LangGraph + Split Viewer)
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("phase2")}
                className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-bold transition-colors cursor-pointer ${
                  activeTab === "phase2"
                    ? "border-emerald-600 text-emerald-700 bg-white rounded-t-lg"
                    : "border-transparent text-slate-600 hover:text-slate-900"
                }`}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Phase 2: Trust UX (Bounding Boxes + Traffic Lights)
              </button>
            </div>

            {/* Modal Content */}
            <div className="p-6 overflow-y-auto space-y-4 text-xs text-slate-700 leading-relaxed">
              {activeTab === "phase1" ? (
                <div className="space-y-4">
                  <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-4 space-y-2">
                    <h4 className="text-sm font-bold text-indigo-950 flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-indigo-600" />
                      Phase 1: Proving the Core Value Proposition
                    </h4>
                    <p className="text-indigo-900">
                      Phase 1 delivers the foundational retrieval, grading, and side-by-side reading engines that make document research fast, accurate, and completely verifiable.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <Search className="h-4 w-4 text-indigo-600" />
                        1. Hybrid Search
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        Fuses <strong>FastEmbed dense vectors</strong> (BAAI/bge-small-en-v1.5) with <strong>BM25 sparse tokens</strong> via <strong>Reciprocal Rank Fusion (RRF)</strong>. Solves lexical vocabulary mismatch and retrieves accurate tables, numbers, and clauses.
                      </p>
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1.5">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5">
                        <FileCheck2 className="h-4 w-4 text-emerald-600" />
                        2. LangGraph Verifier
                      </div>
                      <p className="text-slate-600 text-[11px]">
                        A stateful <strong>LangGraph pipeline</strong> executes: Query Decomposition &rarr; Hybrid Retrieval &rarr; Document Relevance Grader &rarr; Answer Synthesis &rarr; Self-Reflection Verification &rarr; Revision.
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
              ) : (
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
            </div>

            {/* Modal Footer */}
            <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-3">
              <span className="text-[11px] text-slate-500">
                Active in current workspace: Dense Qdrant + BM25 &bull; LangGraph Verifier &bull; PyMuPDF
              </span>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 cursor-pointer"
              >
                Close Guide
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
