"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, XCircle, ShieldCheck } from "lucide-react";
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

  const supportedCount = claims.filter((c) => c.verdict === "supported").length;
  const partialCount = claims.filter((c) => c.verdict === "partially_supported").length;
  const strippedCount = strippedClaims.length;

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
        const isSupported = v === "supported";

        return (
          <button
            key={idx}
            type="button"
            onClick={() => onSelectCitation(citation)}
            onMouseEnter={() => onHoverCitation?.(citation)}
            onMouseLeave={() => onHoverCitation?.(null)}
            title={`${citation.filename} • Page ${citation.page_number} • ${
              isSupported ? "🟢 Directly Verified" : "🟡 Inferred Synthesis"
            }`}
            className={`mx-0.5 inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-bold align-baseline transition-all cursor-pointer ${
              isActive
                ? "bg-amber-500 text-white shadow-xs ring-2 ring-amber-300"
                : isSupported
                ? "bg-emerald-100 text-emerald-950 hover:bg-emerald-200 border border-emerald-300"
                : "bg-amber-100 text-amber-950 hover:bg-amber-200 border border-amber-300"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isActive ? "bg-white" : isSupported ? "bg-emerald-600" : "bg-amber-500"
              }`}
            />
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

  const paragraphs = answer
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);

  return (
    <div className="space-y-3.5">
      {/* Phase 2: Traffic-Light Trust Badges Header */}
      {claims.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 pb-2.5 border-b border-slate-100 text-xs">
          <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1">
            <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
            Phase 2 Trust Badges:
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
            {supportedCount} Directly Verified
          </span>
          {partialCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
              <AlertTriangle className="h-3 w-3 text-amber-600" />
              {partialCount} Inferred Cross-Section
            </span>
          )}
          {strippedCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[11px] font-bold text-rose-800">
              <XCircle className="h-3 w-3 text-rose-600" />
              {strippedCount} Hallucinations Stripped
            </span>
          )}
        </div>
      )}

      {/* Answer Body with Clickable Footnotes */}
      <div className="space-y-2.5 text-sm leading-relaxed text-slate-800">
        {paragraphs.map((para, pIdx) => {
          if (para.startsWith("#")) {
            const headingLevel = para.match(/^#+/)?.[0].length || 1;
            const headingText = para.replace(/^#+\s*/, "");
            return headingLevel <= 2 ? (
              <h3 key={pIdx} className="font-bold text-slate-900 text-sm mt-3 mb-1">
                {renderInline(headingText)}
              </h3>
            ) : (
              <h4 key={pIdx} className="font-semibold text-slate-900 text-xs mt-2 mb-1">
                {renderInline(headingText)}
              </h4>
            );
          }

          if (para.startsWith("- ") || para.startsWith("* ")) {
            const items = para.split(/\n(?=[- *])/);
            return (
              <ul key={pIdx} className="list-disc pl-5 space-y-1">
                {items.map((item, iIdx) => (
                  <li key={iIdx}>
                    {renderInline(item.replace(/^[- *]\s*/, ""))}
                  </li>
                ))}
              </ul>
            );
          }

          if (/^\d+\.\s/.test(para)) {
            const items = para.split(/\n(?=\d+\.\s)/);
            return (
              <ol key={pIdx} className="list-decimal pl-5 space-y-1">
                {items.map((item, iIdx) => (
                  <li key={iIdx}>
                    {renderInline(item.replace(/^\d+\.\s*/, ""))}
                  </li>
                ))}
              </ol>
            );
          }

          return <p key={pIdx}>{renderInline(para)}</p>;
        })}
      </div>

      {/* Red / Stripped Hallucination Notice */}
      {strippedClaims.length > 0 && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900 space-y-1.5 shadow-xs">
          <div className="font-bold flex items-center gap-1.5 text-rose-950">
            <XCircle className="h-4 w-4 text-rose-600" />
            Phase 2 Protection: Removed Unsupported Claims (Not Found in Documents)
          </div>
          {strippedClaims.map((sc) => (
            <div key={sc.claim_id} className="text-[11px] text-rose-800 pl-5">
              • “{sc.claim_text}” — <span className="italic">{sc.rationale}</span>
            </div>
          ))}
        </div>
      )}

      {/* Citations List with Hybrid Scores & Verdict Badges */}
      {citations.length > 0 && (
        <div className="border-t border-slate-200 pt-3">
          <div className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2 flex items-center justify-between">
            <span>Verified Sources ({citations.length} cited chunks)</span>
            <span className="text-[10px] text-slate-400 font-normal">Click footnote to jump • Hover to glow</span>
          </div>
          <div className="space-y-1.5">
            {citations.map((cit) => {
              const isActive = activeCitationId === cit.citation_id;
              const v = verdictByCitation.get(cit.citation_id) ?? "supported";
              const isSupported = v === "supported";

              return (
                <button
                  key={cit.chunk_id}
                  type="button"
                  onClick={() => onSelectCitation(cit)}
                  onMouseEnter={() => onHoverCitation?.(cit)}
                  onMouseLeave={() => onHoverCitation?.(null)}
                  className={`w-full text-left rounded-lg border px-3 py-2 transition-all cursor-pointer ${
                    isActive
                      ? "border-amber-400 bg-amber-50/90 shadow-xs ring-2 ring-amber-200"
                      : "border-slate-200 bg-white hover:border-amber-300 hover:bg-amber-50/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`inline-flex h-5 min-w-5 items-center justify-center rounded px-1.5 font-mono font-bold text-[11px] ${
                          isActive
                            ? "bg-amber-500 text-white"
                            : isSupported
                            ? "bg-emerald-100 text-emerald-900 border border-emerald-300"
                            : "bg-amber-100 text-amber-900 border border-amber-300"
                        }`}
                      >
                        [{cit.citation_id}]
                      </span>
                      <span className="font-semibold text-slate-900 truncate">
                        {cit.filename}
                      </span>
                      <span className="text-slate-500 shrink-0 text-[11px]">
                        p.{cit.page_number}
                        {cit.section_label ? ` • ${cit.section_label}` : ""}
                        {cit.ocr_used ? " • OCR" : ""}
                      </span>
                      <span
                        className={`hidden sm:inline-flex rounded-full px-1.5 py-0.2 text-[10px] font-bold ${
                          isSupported
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {isSupported ? "🟢 Verified" : "🟡 Inferred"}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-500 shrink-0">
                      <span>RRF {cit.rrf_score.toFixed(4)}</span>
                      <span>•</span>
                      <span>Dense {cit.dense_score.toFixed(2)}</span>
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
