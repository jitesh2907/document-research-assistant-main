"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  FileText,
  ZoomIn,
  ZoomOut,
  Highlighter,
  ExternalLink,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
} from "lucide-react";
import { getDocumentChunks, getDocumentPdfUrl, getPageImageUrl } from "@/lib/api";
import type {
  BoundingBox,
  Citation,
  ClaimVerification,
  DocumentInfo,
  ParagraphChunk,
  VerdictType,
} from "@/lib/types";

interface PdfViewerPaneProps {
  documents: DocumentInfo[];
  activeDocId: string | null;
  activePage: number;
  activeCitation: Citation | null;
  previewCitation: Citation | null;
  claims?: ClaimVerification[];
  onSelectDoc: (docId: string) => void;
  onChangePage: (page: number) => void;
}

function MarkdownChunkBody({ text, kind }: { text: string; kind: string }) {
  if (kind === "table" || text.trim().startsWith("|")) {
    const lines = text
      .split("\n")
      .map((l) => l.trim())
      .filter((l) => l.startsWith("|"));
    if (lines.length >= 3) {
      const parseRow = (line: string) =>
        line
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());
      const headers = parseRow(lines[0]);
      const rows = lines.slice(2).map(parseRow);
      return (
        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-xs">
            <thead>
              <tr className="bg-slate-100 border-b border-slate-300">
                {headers.map((h, i) => (
                  <th key={i} className="px-2.5 py-1.5 text-left font-semibold text-slate-800">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={ri} className="border-b border-slate-200 last:border-0">
                  {r.map((cell, ci) => (
                    <td key={ci} className="px-2.5 py-1.5 text-slate-700">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }
  }
  return (
    <pre className="whitespace-pre-wrap font-sans text-xs leading-6 text-slate-800">
      {text}
    </pre>
  );
}

export function PdfViewerPane({
  documents,
  activeDocId,
  activePage,
  activeCitation,
  previewCitation,
  claims = [],
  onSelectDoc,
  onChangePage,
}: PdfViewerPaneProps) {
  const [zoom, setZoom] = useState(1.1);
  const [pdfjsError, setPdfjsError] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [canvasSize, setCanvasSize] = useState({ width: 680, height: 880 });
  const [chunks, setChunks] = useState<ParagraphChunk[]>([]);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const highlightRef = useRef<HTMLDivElement | null>(null);
  const pdfDocRef = useRef<unknown>(null);
  const loadedDocIdRef = useRef<string | null>(null);

  const focusedCitation = previewCitation ?? activeCitation;
  const currentDoc = documents.find((d) => d.doc_id === activeDocId) ?? null;
  const maxPages = currentDoc?.page_count ?? 1;
  const isPdf = currentDoc?.source_type === "pdf";
  const isImage = currentDoc?.source_type === "image";

  // Derive verdict (Green/Amber) for the focused citation
  const activeVerdict: VerdictType = useMemo(() => {
    if (!focusedCitation) return "supported";
    const matchingClaim = claims.find((cl) =>
      cl.citation_ids.includes(focusedCitation.citation_id)
    );
    return matchingClaim?.verdict ?? "supported";
  }, [focusedCitation, claims]);

  // Reset fallback state when switching documents.
  useEffect(() => {
    setPdfjsError(false);
  }, [activeDocId]);

  // Load structured chunks for non-PDF / non-image formats.
  useEffect(() => {
    if (!currentDoc || isPdf || isImage) {
      setChunks([]);
      return;
    }
    let cancelled = false;
    getDocumentChunks(currentDoc.doc_id)
      .then((res) => {
        if (!cancelled) setChunks(res);
      })
      .catch(() => {
        if (!cancelled) setChunks([]);
      });
    return () => {
      cancelled = true;
    };
  }, [currentDoc, isPdf, isImage]);

  // Render PDF page via pdfjs-dist canvas (with PNG page fallback if worker unavailable).
  useEffect(() => {
    if (!activeDocId || !isPdf) return;
    let cancelled = false;

    async function renderPage() {
      setRendering(true);
      try {
        const pdfjsLib = await import("pdfjs-dist");
        pdfjsLib.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";

        if (loadedDocIdRef.current !== activeDocId || !pdfDocRef.current) {
          const loadingTask = pdfjsLib.getDocument(getDocumentPdfUrl(activeDocId!));
          pdfDocRef.current = await loadingTask.promise;
          loadedDocIdRef.current = activeDocId;
        }

        const pdfDoc = pdfDocRef.current as {
          numPages: number;
          getPage: (n: number) => Promise<{
            getViewport: (opts: { scale: number }) => { width: number; height: number };
            render: (opts: { canvasContext: CanvasRenderingContext2D; viewport: unknown }) => {
              promise: Promise<void>;
            };
          }>;
        };

        const safePage = Math.max(1, Math.min(activePage, pdfDoc.numPages));
        const page = await pdfDoc.getPage(safePage);
        if (cancelled) return;

        const viewport = page.getViewport({ scale: zoom });
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.floor(viewport.width * dpr);
        canvas.height = Math.floor(viewport.height * dpr);
        canvas.style.width = `${viewport.width}px`;
        canvas.style.height = `${viewport.height}px`;
        setCanvasSize({ width: viewport.width, height: viewport.height });

        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        await page.render({ canvasContext: ctx, viewport }).promise;
        if (!cancelled) setPdfjsError(false);
      } catch {
        if (!cancelled) setPdfjsError(true);
      } finally {
        if (!cancelled) setRendering(false);
      }
    }

    renderPage();
    return () => {
      cancelled = true;
    };
  }, [activeDocId, activePage, zoom, isPdf]);

  // Smoothly scroll the highlighted paragraph into view when jumping to a citation.
  useEffect(() => {
    if (!focusedCitation || !highlightRef.current) return;
    if (
      focusedCitation.doc_id === activeDocId &&
      focusedCitation.page_number === activePage
    ) {
      const timer = setTimeout(() => {
        highlightRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "center",
        });
      }, 120);
      return () => clearTimeout(timer);
    }
  }, [focusedCitation, activeDocId, activePage, rendering, chunks.length]);

  const showCitationHere =
    focusedCitation &&
    focusedCitation.doc_id === activeDocId &&
    focusedCitation.page_number === activePage;

  const paragraphBoxes: BoundingBox[] = showCitationHere
    ? focusedCitation.rects.length > 0
      ? focusedCitation.rects
      : [focusedCitation.bbox]
    : [];

  const quoteBoxes: BoundingBox[] = showCitationHere ? focusedCitation.quote_rects : [];
  const pageChunks = chunks.filter((c) => c.page_number === activePage);

  if (!currentDoc) {
    return (
      <div className="h-full flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/70 p-8 text-center">
        <FileText className="h-10 w-10 text-slate-300 mb-3" />
        <p className="text-sm font-medium text-slate-700">No document selected</p>
        <p className="text-xs text-slate-500 mt-1 max-w-xs">
          Click any starter question or upload a PDF, Word, PowerPoint, Excel, image, or URL to inspect exact highlighted citations.
        </p>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
      {/* Document Tabs */}
      <div className="flex items-center gap-1.5 overflow-x-auto border-b border-slate-200 bg-slate-50 px-3 py-2 shrink-0">
        {documents.map((doc) => {
          const selected = doc.doc_id === activeDocId;
          return (
            <button
              key={doc.doc_id}
              type="button"
              onClick={() => {
                onSelectDoc(doc.doc_id);
                onChangePage(1);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium whitespace-nowrap transition-colors cursor-pointer ${
                selected
                  ? "bg-slate-900 text-white shadow-xs"
                  : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-100"
              }`}
            >
              <span className="uppercase text-[10px] font-mono opacity-75">
                {doc.source_type}
              </span>
              <span className="max-w-[155px] truncate">{doc.filename}</span>
            </button>
          );
        })}
      </div>

      {/* Viewer Controls & Phase 2 Trust Highlights */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-3 py-2 bg-white shrink-0">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={activePage <= 1}
            onClick={() => onChangePage(Math.max(1, activePage - 1))}
            className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
            aria-label="Previous page"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="text-xs font-medium text-slate-700 px-1.5">
            {currentDoc.source_type === "pptx"
              ? `Slide ${activePage} / ${maxPages}`
              : currentDoc.source_type === "xlsx"
              ? `Sheet ${activePage} / ${maxPages}`
              : `Page ${activePage} / ${maxPages}`}
          </span>
          <button
            type="button"
            disabled={activePage >= maxPages}
            onClick={() => onChangePage(Math.min(maxPages, activePage + 1))}
            className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
            aria-label="Next page"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        {/* Phase 2: Bounding-box Active Badge & Retrieval Scores */}
        {showCitationHere && (
          <div className="flex flex-wrap items-center gap-1.5">
            <div
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                activeVerdict === "supported"
                  ? "bg-emerald-50 border-emerald-300 text-emerald-900"
                  : "bg-amber-50 border-amber-300 text-amber-900"
              }`}
            >
              <Highlighter className="h-3 w-3" />
              <span>[{focusedCitation.citation_id}]</span>
              <span>{activeVerdict === "supported" ? "🟢 Verified" : "🟡 Inferred"}</span>
              <span>• Para {focusedCitation.paragraph_index + 1}</span>
              {focusedCitation.ocr_used && <span className="text-[10px] uppercase font-mono">(OCR)</span>}
            </div>
            <div className="hidden sm:inline-flex items-center gap-1 rounded bg-slate-100 border border-slate-200 px-2 py-0.5 text-[10px] font-mono text-slate-600">
              <span>RRF: {(focusedCitation.rrf_score * 100).toFixed(1)}</span>
              <span className="opacity-40">|</span>
              <span>Vec: {focusedCitation.dense_score.toFixed(2)}</span>
              <span className="opacity-40">|</span>
              <span>BM25: {focusedCitation.bm25_score.toFixed(2)}</span>
            </div>
          </div>
        )}

        <div className="flex items-center gap-1.5">
          {currentDoc.source_url && (
            <a
              href={currentDoc.source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-[11px] text-indigo-700 hover:bg-indigo-50"
            >
              Source <ExternalLink className="h-3 w-3" />
            </a>
          )}
          {(isPdf || isImage) && (
            <>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.75, +(z - 0.15).toFixed(2)))}
                className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 cursor-pointer"
                aria-label="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <span className="text-xs font-mono text-slate-600 w-11 text-center">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(2.0, +(z + 0.15).toFixed(2)))}
                className="rounded-md border border-slate-200 p-1 text-slate-600 hover:bg-slate-100 cursor-pointer"
                aria-label="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Viewport Canvas with Bounding-Box Overlays */}
      <div className="flex-1 overflow-auto bg-slate-200/70 p-4 flex justify-center items-start">
        {isPdf || isImage ? (
          <div
            className="relative bg-white shadow-md border border-slate-300"
            style={
              isPdf && !pdfjsError
                ? { width: canvasSize.width, height: canvasSize.height }
                : { width: `${Math.round(680 * zoom)}px` }
            }
          >
            {isPdf && !pdfjsError ? (
              <canvas ref={canvasRef} className="block" />
            ) : (
              <img
                src={getPageImageUrl(currentDoc.doc_id, activePage, 150)}
                alt={`${currentDoc.filename} page ${activePage}`}
                className="block w-full h-auto"
              />
            )}

            {/* Phase 2: Translucent Bounding-Box Highlighting with Floating Tag */}
            {paragraphBoxes.map((box, idx) => {
              const isGreen = activeVerdict === "supported";
              const borderClasses = isGreen
                ? "border-emerald-500 bg-emerald-400/20 ring-4 ring-emerald-400/30"
                : "border-amber-500 bg-amber-400/25 ring-4 ring-amber-400/30";

              return (
                <div
                  key={`para-${idx}`}
                  ref={idx === 0 ? highlightRef : undefined}
                  className={`pointer-events-none absolute rounded-sm border-2 citation-highlight-pulse transition-all ${borderClasses}`}
                  style={{
                    left: `${box.x0 * 100}%`,
                    top: `${box.y0 * 100}%`,
                    width: `${Math.max(0.8, (box.x1 - box.x0) * 100)}%`,
                    height: `${Math.max(0.8, (box.y1 - box.y0) * 100)}%`,
                  }}
                >
                  {/* Floating Tag over Bounding Box */}
                  {idx === 0 && focusedCitation && (
                    <div
                      className={`absolute -top-7 left-0 pointer-events-auto z-20 flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[10px] font-bold text-white shadow-md whitespace-nowrap ${
                        isGreen ? "bg-emerald-600" : "bg-amber-600"
                      }`}
                    >
                      <span>[{focusedCitation.citation_id}]</span>
                      <span>{isGreen ? "🟢 Verified Claim" : "🟡 Inferred Synthesis"}</span>
                      <span className="opacity-80">Para {focusedCitation.paragraph_index + 1}</span>
                    </div>
                  )}
                </div>
              );
            })}

            {/* Exact Quote Highlighting Overlay */}
            {quoteBoxes.map((box, idx) => (
              <div
                key={`quote-${idx}`}
                className="pointer-events-none absolute rounded-xs bg-yellow-400/40 border border-yellow-500/60 mix-blend-multiply"
                style={{
                  left: `${box.x0 * 100}%`,
                  top: `${box.y0 * 100}%`,
                  width: `${Math.max(0.8, (box.x1 - box.x0) * 100)}%`,
                  height: `${Math.max(0.8, (box.y1 - box.y0) * 100)}%`,
                }}
              />
            ))}
          </div>
        ) : (
          <div className="w-full max-w-2xl bg-white rounded-xl border border-slate-300 shadow-sm p-6 space-y-4">
            <div className="border-b border-slate-200 pb-2">
              <h3 className="text-sm font-bold text-slate-900">{currentDoc.title}</h3>
              <p className="text-[11px] text-slate-500">
                {currentDoc.filename} • Section {activePage} of {maxPages}
              </p>
            </div>
            {pageChunks.length === 0 ? (
              <p className="text-xs text-slate-400">Loading document sections...</p>
            ) : (
              pageChunks.map((chunk) => {
                const isCited =
                  focusedCitation && focusedCitation.chunk_id === chunk.chunk_id;
                const isGreen = activeVerdict === "supported";

                return (
                  <div
                    key={chunk.chunk_id}
                    ref={isCited ? highlightRef : undefined}
                    className={`rounded-lg border p-3.5 transition-all ${
                      isCited
                        ? isGreen
                          ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-300/80"
                          : "border-amber-500 bg-amber-50/70 ring-2 ring-amber-300/80"
                        : "border-slate-200 bg-slate-50/40"
                    }`}
                  >
                    {isCited && focusedCitation && (
                      <div className="flex items-center gap-1.5 mb-2">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold text-white ${
                            isGreen ? "bg-emerald-600" : "bg-amber-600"
                          }`}
                        >
                          [{focusedCitation.citation_id}] {isGreen ? "🟢 Verified" : "🟡 Inferred"}
                        </span>
                        <span className="text-[10px] text-slate-500 font-mono">
                          RRF: {(focusedCitation.rrf_score * 100).toFixed(1)}
                        </span>
                      </div>
                    )}
                    {chunk.section_label && (
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                        {chunk.section_label}
                      </div>
                    )}
                    <MarkdownChunkBody text={chunk.text} kind={chunk.chunk_kind} />
                  </div>
                );
              })
            )}
          </div>
        )}
      </div>
    </div>
  );
}
