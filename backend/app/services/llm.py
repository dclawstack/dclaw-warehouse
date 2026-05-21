"""LLM provider abstraction with OpenRouter (cloud) primary + Ollama (local) fallback.

Per REVISED-PRD §4: cloud goes through OpenRouter (Kimi K2.5 default), local
fallback through Ollama on Apple Silicon. Per §9, copilot must fall back to
local Ollama when cloud is unavailable.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMResponse:
    text: str
    provider: str  # "openrouter" | "ollama" | "stub"
    model: str


class LLMUnavailable(Exception):
    """Raised when no LLM provider can be reached."""


class LLMProvider(Protocol):
    name: str
    model: str

    async def complete(self, messages: list[ChatMessage]) -> str: ...


class OpenRouterProvider:
    name = "openrouter"

    def __init__(self, api_key: str, model: str, base_url: str, timeout: float):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def complete(self, messages: list[ChatMessage]) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/dclawstack/dclaw-warehouse",
            "X-Title": "DClaw Warehouse Copilot",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "response_format": {"type": "json_object"},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
        return data["choices"][0]["message"]["content"]


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def complete(self, messages: list[ChatMessage]) -> str:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "format": "json",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
        return data["message"]["content"]


async def chat(messages: list[ChatMessage]) -> LLMResponse:
    """Try OpenRouter first; fall back to Ollama; raise if both fail."""
    cloud_err: Exception | None = None
    if settings.openrouter_api_key:
        provider = OpenRouterProvider(
            api_key=settings.openrouter_api_key,
            model=settings.openrouter_model,
            base_url=settings.openrouter_base_url,
            timeout=settings.llm_timeout_seconds,
        )
        try:
            text = await provider.complete(messages)
            return LLMResponse(text=text, provider=provider.name, model=provider.model)
        except Exception as e:
            cloud_err = e
            logger.warning("OpenRouter call failed, falling back to Ollama: %s", e)

    local = OllamaProvider(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout=settings.llm_timeout_seconds,
    )
    try:
        text = await local.complete(messages)
        return LLMResponse(text=text, provider=local.name, model=local.model)
    except Exception as e:
        raise LLMUnavailable(
            f"Both LLM providers unavailable. cloud={cloud_err!r} local={e!r}"
        ) from e


def parse_json_response(text: str) -> dict:
    """Best-effort parse of a JSON LLM response. Returns {} on failure."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        return {}
