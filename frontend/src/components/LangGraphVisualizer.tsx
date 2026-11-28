"use client";

import React, { useState } from "react";
import {
  GitBranch,
  Search,
  CheckCircle2,
  FileCheck2,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  Cpu,
  Layers,
  Sparkles,
} from "lucide-react";
import type { PipelineStepTrace } from "@/lib/types";

interface LangGraphVisualizerProps {
  pipelineTrace: PipelineStepTrace[];
  isQuerying: boolean;
  modelUsed?: string;
  inferenceModeUsed?: string;
  subQueries?: string[];
}

const GRAPH_STAGES = [
  {
    id: "decompose_query",
    label: "1. Decompose Query",
    short: "Decompose",
    icon: <Sparkles className="h-3.5 w-3.5" />,
    description: "Breaks complex question into targeted sub-queries",
  },
  {
    id: "retrieve",
    label: "2. Hybrid Search (RRF)",
    short: "Hybrid RRF",
    icon: <Search className="h-3.5 w-3.5" />,
    description: "FastEmbed dense vectors + BM25 keyword fusion",
  },
  {
    id: "grade_documents",
    label: "3. Document Grader",
    short: "Grader",
    icon: <FileCheck2 className="h-3.5 w-3.5" />,
    description: "Evaluates chunk relevance & discards noise",
  },
  {
    id: "synthesize_answer",
    label: "4. Grounded Synthesis",
    short: "Synthesize",
    icon: <Layers className="h-3.5 w-3.5" />,
    description: "Drafts answer with exact bracket citations",
  },
  {
    id: "verify_citations",
    label: "5. Traffic-Light Verifier",
    short: "Self-Reflection",
    icon: <ShieldCheck className="h-3.5 w-3.5" />,
    description: "Verifies claims against coordinates & strips hallucinations",
  },
];

export function LangGraphVisualizer({
  pipelineTrace,
  isQuerying,
  modelUsed,
  inferenceModeUsed,
  subQueries = [],
}: LangGraphVisualizerProps) {
  const [expanded, setExpanded] = useState(false);

  const completedNodeIds = new Set(pipelineTrace.map((p) => p.node));
  const latestNode = pipelineTrace.length > 0 ? pipelineTrace[pipelineTrace.length - 1].node : null;

  return (
    <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-3 shadow-xs space-y-2">
      {/* Visualizer Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-950">
          <GitBranch className="h-4 w-4 text-indigo-600" />
          <span>LangGraph Verifier Pipeline (Phase 1)</span>
          {modelUsed && (
            <span className="rounded bg-indigo-100/80 px-1.5 py-0.5 font-mono text-[10px] text-indigo-800">
              {inferenceModeUsed?.toUpperCase()} • {modelUsed}
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700 hover:text-indigo-900 cursor-pointer"
        >
          {expanded ? (
            <>
              Hide Execution Nodes <ChevronUp className="h-3.5 w-3.5" />
            </>
          ) : (
            <>
              Inspect Trace ({pipelineTrace.length} steps) <ChevronDown className="h-3.5 w-3.5" />
            </>
          )}
        </button>
      </div>

      {/* Pipeline Stages Progress Bar */}
      <div className="grid grid-cols-5 gap-1.5 text-center">
        {GRAPH_STAGES.map((stage) => {
          const isDone = completedNodeIds.has(stage.id);
          const isRunning = isQuerying && latestNode === stage.id;

          let badgeColor = "bg-white/80 border-slate-200 text-slate-400";
          if (isDone) {
            badgeColor = "bg-white border-emerald-300 text-emerald-800 shadow-xs";
          } else if (isRunning) {
            badgeColor = "bg-indigo-100 border-indigo-400 text-indigo-900 ring-2 ring-indigo-300/60 animate-pulse";
          }

          return (
            <div
              key={stage.id}
              className={`flex flex-col items-center justify-center rounded-lg border p-1.5 text-[11px] transition-all ${badgeColor}`}
              title={stage.description}
            >
              <div className="flex items-center gap-1 font-semibold truncate max-w-full">
                {isDone ? (
                  <CheckCircle2 className="h-3 w-3 text-emerald-600 shrink-0" />
                ) : isRunning ? (
                  <Cpu className="h-3 w-3 text-indigo-600 animate-spin shrink-0" />
                ) : (
                  React.cloneElement(stage.icon, {
                    className: "h-3 w-3 text-slate-400 shrink-0",
                  })
                )}
                <span className="hidden sm:inline truncate">{stage.short}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Expanded Node Trace */}
      {expanded && (
        <div className="mt-2.5 pt-2.5 border-t border-indigo-100/80 space-y-2 text-xs">
          {subQueries.length > 0 && (
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-900 block mb-1">
                Decomposed Sub-Queries (Dense + BM25 Lexical Targets)
              </span>
              <div className="flex flex-wrap gap-1">
                {subQueries.map((sq, i) => (
                  <span
                    key={i}
                    className="rounded-md bg-white border border-indigo-200/80 px-2 py-0.5 text-[11px] text-slate-700 font-mono"
                  >
                    #{i + 1} {sq}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-900 block">
              Node Execution Trace
            </span>
            {pipelineTrace.map((step, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between gap-2 rounded-md bg-white border border-slate-200 px-2.5 py-1 text-[11px]"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="rounded bg-indigo-50 border border-indigo-100 text-indigo-700 px-1.5 py-0.2 font-mono font-bold text-[10px]">
                    {step.node}
                  </span>
                  <span className="text-slate-700 truncate">{step.detail}</span>
                </div>
                <span className="font-mono text-slate-400 shrink-0">
                  {step.duration_ms.toFixed(1)} ms
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
