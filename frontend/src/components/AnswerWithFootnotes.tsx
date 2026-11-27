"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { Citation, ClaimVerification, VerdictType } from "@/lib/types";

interface AnswerWithFootnotesProps {
  answer: string;
  citations: Citation[];
  claims: ClaimVerification[];
  strippedClaims: ClaimVerification[];
  activeCitationId: number | null;
  onSelectCitation: (citation: Citation) => void;
  onHoverCitation?: (citation: Citation | null) => void;
}

const VERDICT_PILL: Record<VerdictType, { dot: string; bg: string; label: string }> = {
  supported: {
    dot: "bg-emerald-500",
    bg: "bg-emerald-50 text-emerald-800 border-emerald-200",
    label: "Verified",
  },
  partially_supported: {
    dot: "bg-amber-500",
    bg: "bg-amber-50 text-amber-800 border-amber-200",
    label: "Inferred",
  },
  unsupported: {
    dot: "bg-rose-500",
    bg: "bg-rose-50 text-rose-800 border-rose-200",
    label: "Unsupported",
  },
};

export function AnswerWithFootnotes({
  answer,
  citations,
  claims,
  strippedClaims,
  activeCitationId,
  onSelectCitation,
  onHoverCitation,
}: AnswerWithFootnotesProps) {
  const citationMap = new Map<number, Citation>();
  for (const c of citations) {
    citationMap.set(c.citation_id, c);
  }

  const verdictByCitation = new Map<number, VerdictType>();
  for (const cl of claims) {
    for (const cid of cl.citation_ids) {
      if (!verdictByCitation.has(cid)) {
        verdictByCitation.set(cid, cl.verdict);
      }
    }
  }

  const renderInline = (text: string) => {
    // Tokenize [n] citations and **bold** spans cleanly.
    const tokens = text.split(/(\[\d+\]|\*\*[^*]+\*\*)/g);
    return tokens.map((tok, idx) => {
      const citMatch = /^\[(\d+)\]$/.exec(tok);
      if (citMatch) {
        const id = Number(citMatch[1]);
        const citation = citationMap.get(id);
        if (!citation) {
          return (
            <span key={idx} className="text-xs font-mono text-slate-400">
              {tok}
            </span>
          );
        }
        const isActive = activeCitationId === id;
        const v = verdictByCitation.get(id) ?? "supported";
        const dotColor = VERDICT_PILL[v].dot;

        return (
          <button
            key={idx}
            type="button"
            onClick={() => onSelectCitation(citation)}
            onMouseEnter={() => onHoverCitation?.(citation)}
            onMouseLeave={() => onHoverCitation?.(null)}
            title={`${citation.filename} • Page ${citation.page_number} • "${citation.quote}"`}
            className={`mx-0.5 inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-xs font-semibold align-baseline transition-all cursor-pointer ${
              isActive
                ? "bg-amber-500 text-white shadow-sm ring-2 ring-amber-300"
                : v === "supported"
                ? "bg-emerald-100 text-emerald-950 hover:bg-emerald-200 border border-emerald-300"
                : "bg-amber-100 text-amber-950 hover:bg-amber-200 border border-amber-300"
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${isActive ? "bg-white" : dotColor}`} />
            [{id}]
          </button>
        );
      }

      const boldMatch = /^\*\*([^*]+)\*\*$/.exec(tok);
      if (boldMatch) {
        return (
          <strong key={idx} className="font-semibold text-slate-900">
            {boldMatch[1]}
          </strong>
        );
      }

      return <React.Fragment key={idx}>{tok}</React.Fragment>;
    });
  };

  return (
    <div className="space-y-4">
      <div className="text-[14.5px] leading-7 text-slate-800 whitespace-pre-wrap">
        {renderInline(answer)}
      </div>

      {/* Traffic-Light Claim Strip */}
      {claims.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {claims.map((cl) => {
            const pill = VERDICT_PILL[cl.verdict];
            const firstCit = cl.citation_ids
              .map((cid) => citationMap.get(cid))
              .find((c): c is Citation => Boolean(c));
            return (
              <button
                key={cl.claim_id}
                type="button"
                onClick={() => firstCit && onSelectCitation(firstCit)}
                onMouseEnter={() => firstCit && onHoverCitation?.(firstCit)}
                onMouseLeave={() => onHoverCitation?.(null)}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium cursor-pointer ${pill.bg}`}
                title={cl.rationale}
              >
                {cl.verdict === "supported" ? (
                  <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                ) : cl.verdict === "partially_supported" ? (
                  <AlertTriangle className="h-3 w-3 text-amber-600" />
                ) : (
                  <XCircle className="h-3 w-3 text-rose-600" />
                )}
                Claim #{cl.claim_id}: {pill.label} ({Math.round(cl.support_score * 100)}%)
              </button>
            );
          })}
        </div>
      )}

      {/* Red / Stripped Hallucination Notice */}
      {strippedClaims.length > 0 && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-900 space-y-1">
          <div className="font-semibold flex items-center gap-1.5">
            <XCircle className="h-3.5 w-3.5 text-rose-600" />
            Removed Unsupported Claim(s) — Not Verified in Your Documents:
          </div>
          {strippedClaims.map((sc) => (
            <div key={sc.claim_id} className="text-[11px] text-rose-800 pl-5">
              • “{sc.claim_text}” — <span className="italic">{sc.rationale}</span>
            </div>
          ))}
        </div>
      )}

      {citations.length > 0 && (
        <div className="border-t border-slate-200 pt-3">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Sources (hover to preview highlight • click to jump)
          </div>
          <div className="space-y-1.5">
            {citations.map((cit) => {
              const isActive = activeCitationId === cit.citation_id;
              return (
                <button
                  key={cit.chunk_id}
                  type="button"
                  onClick={() => onSelectCitation(cit)}
                  onMouseEnter={() => onHoverCitation?.(cit)}
                  onMouseLeave={() => onHoverCitation?.(null)}
                  className={`w-full text-left rounded-lg border px-3 py-2 transition-all cursor-pointer ${
                    isActive
                      ? "border-amber-400 bg-amber-50/90 shadow-xs"
                      : "border-slate-200 bg-white hover:border-amber-300 hover:bg-amber-50/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`inline-flex h-5 min-w-5 items-center justify-center rounded px-1 font-mono font-bold ${
                          isActive
                            ? "bg-amber-500 text-white"
                            : "bg-slate-200 text-slate-800"
                        }`}
                      >
                        [{cit.citation_id}]
                      </span>
                      <span className="font-medium text-slate-900 truncate">
                        {cit.filename}
                      </span>
                      <span className="text-slate-500 shrink-0">
                        p.{cit.page_number}
                        {cit.section_label ? ` • ${cit.section_label}` : ""}
                        {cit.ocr_used ? " • OCR" : ""}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 text-[11px] font-mono text-slate-500 shrink-0">
                      <span>RRF {cit.rrf_score.toFixed(4)}</span>
                      <span>•</span>
                      <span>Vec {cit.dense_score.toFixed(2)}</span>
                      <span>•</span>
                      <span>BM25 {cit.bm25_score.toFixed(2)}</span>
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-slate-600 line-clamp-2">
                    “{cit.quote}”
                  </p>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
