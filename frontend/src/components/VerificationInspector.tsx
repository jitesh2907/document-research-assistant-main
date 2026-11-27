"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  ChevronDown,
  ChevronRight,
  GitBranch,
  Columns2,
  ShieldCheck,
  FileText,
} from "lucide-react";
import type { Citation, QueryResponse, VerdictType } from "@/lib/types";

interface VerificationInspectorProps {
  response: QueryResponse;
  activeCitationId: number | null;
  onSelectCitation: (citation: Citation) => void;
  onHoverCitation?: (citation: Citation | null) => void;
}

const VERDICT_META: Record<
  VerdictType,
  { label: string; badgeClass: string; icon: React.ReactNode }
> = {
  supported: {
    label: "Green • Verified",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    icon: <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />,
  },
  partially_supported: {
    label: "Amber • Inferred",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
    icon: <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />,
  },
  unsupported: {
    label: "Red • Unsupported",
    badgeClass: "bg-rose-50 text-rose-800 border-rose-200",
    icon: <XCircle className="h-3.5 w-3.5 text-rose-600" />,
  },
};

export function VerificationInspector({
  response,
  activeCitationId,
  onSelectCitation,
  onHoverCitation,
}: VerificationInspectorProps) {
  const [activeTab, setActiveTab] = useState<"claims" | "compare">("claims");
  const [showTrace, setShowTrace] = useState(false);

  const citationMap = new Map(response.citations.map((c) => [c.citation_id, c]));
  const overallMeta = VERDICT_META[response.overall_verdict];

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        {/* Header + Tabs */}
        <div className="border-b border-slate-200 px-4 pt-3 pb-2 flex flex-wrap items-center justify-between gap-2 bg-slate-50/70">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setActiveTab("claims")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold cursor-pointer ${
                activeTab === "claims"
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Traffic-Light Claims ({response.claims.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("compare")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold cursor-pointer ${
                activeTab === "compare"
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" />
              Compare by Document ({response.document_groups.length})
            </button>
          </div>

          <div className="flex items-center gap-1.5">
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${overallMeta.badgeClass}`}
            >
              {overallMeta.icon}
              {overallMeta.label}
            </span>
            <span className="rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700">
              Risk: {response.hallucination_risk.toUpperCase()}
            </span>
          </div>
        </div>

        {activeTab === "claims" ? (
          <div className="p-4 space-y-2.5">
            {response.claims.map((claim) => {
              const meta = VERDICT_META[claim.verdict];
              return (
                <div
                  key={claim.claim_id}
                  className="rounded-lg border border-slate-200/90 bg-slate-50/60 p-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-medium text-slate-800 leading-relaxed">
                      <span className="font-mono text-slate-400 mr-1.5">
                        #{claim.claim_id}
                      </span>
                      {claim.claim_text}
                    </p>
                    <span
                      className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${meta.badgeClass}`}
                    >
                      {meta.icon}
                      {Math.round(claim.support_score * 100)}%
                    </span>
                  </div>

                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                    <span>{claim.rationale}</span>
                    <div className="flex items-center gap-1">
                      {claim.citation_ids.map((cid) => {
                        const cit = citationMap.get(cid);
                        if (!cit) return null;
                        const active = activeCitationId === cid;
                        return (
                          <button
                            key={cid}
                            type="button"
                            onClick={() => onSelectCitation(cit)}
                            onMouseEnter={() => onHoverCitation?.(cit)}
                            onMouseLeave={() => onHoverCitation?.(null)}
                            className={`rounded px-1.5 py-0.5 font-mono font-semibold cursor-pointer transition-colors ${
                              active
                                ? "bg-amber-500 text-white"
                                : "bg-amber-100 text-amber-900 hover:bg-amber-200"
                            }`}
                          >
                            [{cid}] p.{cit.page_number}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              );
            })}

            {response.stripped_claims.map((sc) => (
              <div
                key={`stripped-${sc.claim_id}`}
                className="rounded-lg border border-rose-200 bg-rose-50/70 p-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-medium text-rose-900 line-through">
                    {sc.claim_text}
                  </p>
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-rose-200 bg-rose-100 px-2 py-0.5 text-[11px] font-medium text-rose-800">
                    <XCircle className="h-3 w-3 text-rose-600" />
                    Stripped
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-rose-700">{sc.rationale}</p>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-3">
            {response.document_groups.map((group) => (
              <div
                key={group.doc_id}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-2"
              >
                <div className="flex items-start justify-between gap-2 border-b border-slate-200 pb-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900 truncate">
                      <FileText className="h-3.5 w-3.5 text-slate-500 shrink-0" />
                      <span className="truncate">{group.filename}</span>
                    </div>
                    <div className="text-[11px] text-slate-500 uppercase tracking-wide mt-0.5">
                      {group.source_type} • {group.citations.length} cited excerpt(s)
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0 text-[10px] font-semibold">
                    {group.claims_supported > 0 && (
                      <span className="rounded-full bg-emerald-100 text-emerald-800 px-1.5 py-0.5">
                        {group.claims_supported} verified
                      </span>
                    )}
                    {group.claims_partial > 0 && (
                      <span className="rounded-full bg-amber-100 text-amber-800 px-1.5 py-0.5">
                        {group.claims_partial} inferred
                      </span>
                    )}
                  </div>
                </div>

                <div className="space-y-1.5">
                  {group.citations.map((cit) => {
                    const isActive = activeCitationId === cit.citation_id;
                    return (
                      <button
                        key={cit.chunk_id}
                        type="button"
                        onClick={() => onSelectCitation(cit)}
                        onMouseEnter={() => onHoverCitation?.(cit)}
                        onMouseLeave={() => onHoverCitation?.(null)}
                        className={`w-full text-left rounded-lg border p-2 text-xs transition-colors cursor-pointer ${
                          isActive
                            ? "border-amber-400 bg-amber-50"
                            : "border-slate-200 bg-white hover:border-amber-300"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 text-[11px] font-semibold text-slate-700">
                          <span>
                            [{cit.citation_id}] Page {cit.page_number}
                            {cit.section_label ? ` • ${cit.section_label}` : ""}
                          </span>
                          <span className="font-mono text-slate-400">
                            {cit.chunk_kind}
                          </span>
                        </div>
                        <p className="mt-1 text-[11px] text-slate-600 line-clamp-3">
                          {cit.quote}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Collapsible LangGraph Trace */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <button
          type="button"
          onClick={() => setShowTrace((v) => !v)}
          className="w-full flex items-center justify-between px-4 py-2.5 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          <span className="inline-flex items-center gap-2">
            <GitBranch className="h-3.5 w-3.5 text-indigo-600" />
            LangGraph Pipeline Trace ({response.inference_mode_used.toUpperCase()} • {response.model_used})
          </span>
          {showTrace ? (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-400" />
          )}
        </button>

        {showTrace && (
          <div className="border-t border-slate-200 px-4 py-3 space-y-3 bg-slate-50/50">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 mb-1">
                Sub-Queries Executed
              </div>
              <div className="flex flex-wrap gap-1.5">
                {response.sub_queries.map((sq, i) => (
                  <span
                    key={i}
                    className="rounded-md bg-white border border-slate-200 px-2 py-1 text-xs text-slate-700"
                  >
                    {sq}
                  </span>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              {response.pipeline_trace.map((step, i) => (
                <div
                  key={`${step.node}-${i}`}
                  className="flex items-center justify-between gap-2 rounded-md bg-white border border-slate-200/80 px-2.5 py-1.5 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="rounded bg-indigo-50 text-indigo-700 px-1.5 py-0.5 font-mono text-[11px] font-semibold">
                      {step.node}
                    </span>
                    <span className="text-slate-700 truncate">{step.detail}</span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400 shrink-0">
                    {step.duration_ms.toFixed(1)} ms
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
