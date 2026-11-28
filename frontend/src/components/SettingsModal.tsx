"use client";

import React from "react";
import { Cloud, Lock, X, Cpu, CheckCircle2, AlertCircle, Sparkles, KeyRound } from "lucide-react";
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
  gemini: "gemini-2.0-flash",
};

const MODEL_PRESETS: Record<string, string[]> = {
  groq: [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
  ],
  openai: ["gpt-4o-mini", "gpt-4o"],
  gemini: ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
  ollama: ["llama3.1:8b", "mistral:7b", "phi3:mini", "qwen2.5:7b"],
};

export function SettingsModal({
  open,
  settings,
  onChange,
  onClose,
}: SettingsModalProps) {
  if (!open) return null;

  const isLocal = settings.inferenceMode === "local";
  const hasKey = settings.apiKey.trim().length > 0;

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

  const currentPresets = MODEL_PRESETS[settings.llmProvider] || [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4 animate-in fade-in duration-100">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden">
        {/* Header with Inference Settings Badge */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 bg-slate-50">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded bg-indigo-600 text-white px-2 py-0.5 font-mono font-semibold text-[10px] tracking-wide">
                ENGINE
              </span>
              <h2 className="text-sm font-bold text-slate-900">
                Dual-Mode Inference Settings
              </h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Switch between 100% Private Local AI and Bring-Your-Own-Key Cloud APIs.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {/* Mode Switcher Cards */}
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setMode("local")}
              className={`rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                isLocal
                  ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-200 shadow-xs"
                  : "border-slate-200 hover:border-slate-300 bg-white"
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Lock className="h-4 w-4 text-emerald-600" />
                100% Private Local
              </div>
              <p className="mt-1 text-[11px] text-slate-600">
                Runs via local Ollama or offline grounded NLI. Zero external data calls.
              </p>
            </button>

            <button
              type="button"
              onClick={() => setMode("cloud")}
              className={`rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                !isLocal
                  ? "border-indigo-500 bg-indigo-50/70 ring-2 ring-indigo-200 shadow-xs"
                  : "border-slate-200 hover:border-slate-300 bg-white"
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Cloud className="h-4 w-4 text-indigo-600" />
                BYOK Cloud Mode
              </div>
              <p className="mt-1 text-[11px] text-slate-600">
                Instant inference via Groq, OpenAI, or Gemini for low-end laptops without GPU.
              </p>
            </button>
          </div>

          {/* Local Settings Panel */}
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
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-800"
                >
                  <option value="ollama">Ollama (auto-falls back to Local NLI if offline)</option>
                  <option value="extractive">Zero-LLM Offline Grounded NLI</option>
                </select>
              </div>
              {settings.llmProvider !== "extractive" && (
                <div className="space-y-2.5">
                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <label className="block text-[11px] font-medium text-slate-600 mb-1">
                        Ollama Base URL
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
                        Model Name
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

                  {/* Preset Pills */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10px] text-slate-500 font-semibold uppercase">Presets:</span>
                    {MODEL_PRESETS.ollama.map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => onChange({ ...settings, model: m })}
                        className={`rounded px-1.5 py-0.5 text-[10px] font-mono cursor-pointer transition-colors ${
                          settings.model === m
                            ? "bg-emerald-600 text-white font-bold"
                            : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            /* Cloud Settings Panel */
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
                    className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-800"
                  >
                    <option value="groq">Groq (Ultra-fast Llama-3)</option>
                    <option value="openai">OpenAI (GPT-4o Mini)</option>
                    <option value="gemini">Google Gemini (Gemini 2.0)</option>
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

              {/* Model Presets */}
              {currentPresets.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[10px] text-slate-500 font-semibold uppercase">Presets:</span>
                  {currentPresets.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => onChange({ ...settings, model: m })}
                      className={`rounded px-1.5 py-0.5 text-[10px] font-mono cursor-pointer transition-colors ${
                        settings.model === m
                          ? "bg-indigo-600 text-white font-bold"
                          : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
              )}

              {/* API Key Input */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="block text-xs font-semibold text-slate-700">
                    API Key
                  </label>
                  {hasKey ? (
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                      Key Saved in Browser
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-700">
                      <AlertCircle className="h-3 w-3 text-amber-600" />
                      Key Needed
                    </span>
                  )}
                </div>
                <div className="relative">
                  <KeyRound className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                  <input
                    type="password"
                    value={settings.apiKey}
                    onChange={(e) => onChange({ ...settings, apiKey: e.target.value })}
                    placeholder="Paste Groq (gsk_...), OpenAI (sk-...), or Gemini (AIza...) key..."
                    className="w-full rounded-lg border border-slate-200 bg-white pl-8 pr-3 py-1.5 text-xs font-mono focus:border-indigo-400 focus:outline-none"
                  />
                </div>
                <p className="text-[10px] text-slate-500 mt-1">
                  🔒 Stored strictly in your browser session storage. Never sent to any intermediate server.
                </p>
              </div>
            </div>
          )}

          {/* Footer Info */}
          <div className="flex items-center justify-between pt-1">
            <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-500">
              <Cpu className="h-3.5 w-3.5 text-slate-400" />
              Dense embeddings &amp; BM25 always execute 100% locally.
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
