"use client";

import React from "react";
import { Cloud, Lock, X, Cpu } from "lucide-react";
import type { InferenceSettings, LLMProviderName } from "@/lib/types";

interface SettingsModalProps {
  open: boolean;
  settings: InferenceSettings;
  onChange: (next: InferenceSettings) => void;
  onClose: () => void;
}

const DEFAULT_MODELS: Record<LLMProviderName, string> = {
  auto: "",
  ollama: "llama3.1:8b",
  extractive: "local-extractive-nli",
  groq: "llama-3.3-70b-versatile",
  openai: "gpt-4o-mini",
  gemini: "gemini-2.5-flash",
};

export function SettingsModal({
  open,
  settings,
  onChange,
  onClose,
}: SettingsModalProps) {
  if (!open) return null;

  const isLocal = settings.inferenceMode === "local";

  const setMode = (mode: "local" | "cloud") => {
    const nextProvider: LLMProviderName =
      mode === "local"
        ? settings.llmProvider === "extractive"
          ? "extractive"
          : "ollama"
        : settings.llmProvider === "groq" ||
          settings.llmProvider === "openai" ||
          settings.llmProvider === "gemini"
        ? settings.llmProvider
        : "groq";
    onChange({
      ...settings,
      inferenceMode: mode,
      llmProvider: nextProvider,
      model: DEFAULT_MODELS[nextProvider],
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-xl overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Dual-Mode Inference Settings
            </h2>
            <p className="text-xs text-slate-500">
              Switch between 100% Private Local AI and Bring-Your-Own-Key Cloud APIs.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setMode("local")}
              className={`rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                isLocal
                  ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-200"
                  : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Lock className="h-4 w-4 text-emerald-600" />
                100% Private Local
              </div>
              <p className="mt-1 text-[11px] text-slate-600">
                Uses local Ollama or offline grounded NLI. Zero external API calls.
              </p>
            </button>

            <button
              type="button"
              onClick={() => setMode("cloud")}
              className={`rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                !isLocal
                  ? "border-indigo-500 bg-indigo-50/70 ring-2 ring-indigo-200"
                  : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Cloud className="h-4 w-4 text-indigo-600" />
                BYOK Cloud Mode
              </div>
              <p className="mt-1 text-[11px] text-slate-600">
                Use your own Groq, OpenAI, or Gemini key for instant answers without GPU.
              </p>
            </button>
          </div>

          {isLocal ? (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Local Engine
                </label>
                <select
                  value={settings.llmProvider === "extractive" ? "extractive" : "ollama"}
                  onChange={(e) => {
                    const p = e.target.value as LLMProviderName;
                    onChange({
                      ...settings,
                      llmProvider: p,
                      model: DEFAULT_MODELS[p],
                    });
                  }}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs"
                >
                  <option value="ollama">Ollama (auto-falls back to Local NLI if offline)</option>
                  <option value="extractive">Zero-LLM Offline Grounded NLI</option>
                </select>
              </div>
              {settings.llmProvider !== "extractive" && (
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">
                      Ollama URL
                    </label>
                    <input
                      type="text"
                      value={settings.ollamaBaseUrl}
                      onChange={(e) =>
                        onChange({ ...settings, ollamaBaseUrl: e.target.value })
                      }
                      className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">
                      Ollama Model
                    </label>
                    <input
                      type="text"
                      value={settings.model}
                      onChange={(e) => onChange({ ...settings, model: e.target.value })}
                      placeholder="llama3.1:8b"
                      className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-mono"
                    />
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Cloud Provider
                  </label>
                  <select
                    value={settings.llmProvider}
                    onChange={(e) => {
                      const p = e.target.value as LLMProviderName;
                      onChange({
                        ...settings,
                        llmProvider: p,
                        model: DEFAULT_MODELS[p],
                      });
                    }}
                    className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="groq">Groq (Ultra-fast Llama)</option>
                    <option value="openai">OpenAI</option>
                    <option value="gemini">Google Gemini</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Model
                  </label>
                  <input
                    type="text"
                    value={settings.model}
                    onChange={(e) => onChange({ ...settings, model: e.target.value })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  API Key (stored only in your browser)
                </label>
                <input
                  type="password"
                  value={settings.apiKey}
                  onChange={(e) => onChange({ ...settings, apiKey: e.target.value })}
                  placeholder="Paste Groq / OpenAI / Gemini API key..."
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-mono"
                />
              </div>
            </div>
          )}

          <div className="flex items-center justify-between pt-1">
            <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-500">
              <Cpu className="h-3.5 w-3.5" />
              Embeddings &amp; hybrid BM25 always run 100% locally.
            </span>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 cursor-pointer"
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
