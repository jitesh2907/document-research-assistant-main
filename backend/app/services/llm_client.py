from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Dual-mode async LLM adapter: 100% Private Local (Ollama/Extractive) or BYOK Cloud (Groq/OpenAI/Gemini)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def resolve_provider(
        self,
        override: str | None = None,
        inference_mode: str | None = None,
        api_key: str | None = None,
        ollama_base_url: str | None = None,
        model_override: str | None = None,
    ) -> tuple[str, str, Literal["local", "cloud"]]:
        mode = (inference_mode or self.settings.inference_mode or "auto").lower()
        choice = (override or self.settings.llm_provider or "auto").lower()
        ollama_url = (ollama_base_url or self.settings.ollama_base_url).rstrip("/")

        # Strict Private Local Mode: never allow external cloud API calls.
        if mode == "local":
            if choice == "extractive":
                return "extractive", "local-extractive-nli", "local"
            if choice in ("ollama", "auto") and await self._is_ollama_available(ollama_url):
                m = model_override or self.settings.ollama_model
                return "ollama", f"ollama:{m}", "local"
            return "extractive", "local-extractive-nli", "local"

        if choice == "extractive":
            return "extractive", "local-extractive-nli", "local"

        if choice == "ollama":
            if await self._is_ollama_available(ollama_url):
                m = model_override or self.settings.ollama_model
                return "ollama", f"ollama:{m}", "local"
            return "extractive", "local-extractive-nli", "local"

        groq_key = api_key if (choice == "groq" and api_key) else self.settings.groq_api_key
        openai_key = api_key if (choice == "openai" and api_key) else self.settings.openai_api_key
        gemini_key = api_key if (choice == "gemini" and api_key) else self.settings.gemini_api_key

        if choice == "groq" and groq_key:
            m = model_override or self.settings.groq_model
            return "groq", f"groq:{m}", "cloud"
        if choice == "openai" and openai_key:
            m = model_override or self.settings.openai_model
            return "openai", f"openai:{m}", "cloud"
        if choice == "gemini" and gemini_key:
            m = model_override or self.settings.gemini_model
            return "gemini", f"gemini:{m}", "cloud"

        if mode == "cloud":
            if groq_key:
                m = model_override or self.settings.groq_model
                return "groq", f"groq:{m}", "cloud"
            if openai_key:
                m = model_override or self.settings.openai_model
                return "openai", f"openai:{m}", "cloud"
            if gemini_key:
                m = model_override or self.settings.gemini_model
                return "gemini", f"gemini:{m}", "cloud"

        # Auto mode precedence
        if groq_key:
            return "groq", f"groq:{model_override or self.settings.groq_model}", "cloud"
        if openai_key:
            return "openai", f"openai:{model_override or self.settings.openai_model}", "cloud"
        if gemini_key:
            return "gemini", f"gemini:{model_override or self.settings.gemini_model}", "cloud"
        if await self._is_ollama_available(ollama_url):
            return "ollama", f"ollama:{model_override or self.settings.ollama_model}", "local"

        return "extractive", "local-extractive-nli", "local"

    async def _is_ollama_available(self, ollama_url: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                resp = await client.get(f"{ollama_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        provider_override: str | None = None,
        inference_mode: str | None = None,
        api_key: str | None = None,
        ollama_base_url: str | None = None,
        model_override: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, Literal["local", "cloud"]]:
        provider, label, mode_used = await self.resolve_provider(
            override=provider_override,
            inference_mode=inference_mode,
            api_key=api_key,
            ollama_base_url=ollama_base_url,
            model_override=model_override,
        )
        if provider == "extractive":
            return None, label, "local"

        ollama_url = (ollama_base_url or self.settings.ollama_base_url).rstrip("/")
        try:
            if provider == "groq":
                key = api_key or self.settings.groq_api_key
                model_name = model_override or self.settings.groq_model
                raw = await self._call_openai_compat(
                    url="https://api.groq.com/openai/v1/chat/completions",
                    api_key=key,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    model=model_name,
                )
                return self._parse_json(raw), f"groq:{model_name}", "cloud"

            if provider == "openai":
                key = api_key or self.settings.openai_api_key
                model_name = model_override or self.settings.openai_model
                raw = await self._call_openai_compat(
                    url="https://api.openai.com/v1/chat/completions",
                    api_key=key,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    model=model_name,
                )
                return self._parse_json(raw), f"openai:{model_name}", "cloud"

            if provider == "gemini":
                key = api_key or self.settings.gemini_api_key
                model_name = model_override or self.settings.gemini_model
                raw = await self._call_gemini(system_prompt, user_prompt, model_name, key)
                return self._parse_json(raw), f"gemini:{model_name}", "cloud"

            if provider == "ollama":
                model_name = model_override or self.settings.ollama_model
                raw = await self._call_ollama(system_prompt, user_prompt, model_name, ollama_url)
                return self._parse_json(raw), f"ollama:{model_name}", "local"
        except Exception as exc:
            logger.warning("LLM call (%s) failed, falling back to local grounded mode: %s", label, exc)
        return None, "local-extractive-nli", "local"

    async def _call_openai_compat(
        self,
        url: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def _call_ollama(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        ollama_url: str,
    ) -> str:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{ollama_url}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.1},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["message"]["content"]

    async def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        api_key: str,
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    return parsed if isinstance(parsed, dict) else None
                except json.JSONDecodeError:
                    return None
            return None
