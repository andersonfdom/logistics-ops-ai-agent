"""Pluggable LLM layer.

Default mode is deterministic / extractive: no LLM, no network, no key.
An OpenAI-compatible provider is available only when LLM_API_KEY is set
in the environment. Keys are never hardcoded and never logged.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Protocol


class LLMProvider(Protocol):
    name: str
    is_llm: bool

    def complete(self, prompt: str) -> str: ...


class DeterministicProvider:
    """Extractive fallback: returns the supplied context verbatim.

    The agent uses this when no LLM is configured. It never invents
    text beyond the retrieved runbook excerpts.
    """

    name = "deterministic-extractive"
    is_llm = False

    def complete(self, prompt: str) -> str:
        return prompt


class OpenAICompatibleProvider:
    name = "openai-compatible"
    is_llm = True

    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ["LLM_API_KEY"]
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("LLM_MODEL", "gpt-4o-mini")

    def complete(self, prompt: str) -> str:
        payload = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"]


def get_llm_provider() -> LLMProvider:
    """Return an LLM provider only if a key is configured, else the
    deterministic extractive provider. Never raises for a missing key."""
    if os.environ.get("LLM_API_KEY"):
        try:
            return OpenAICompatibleProvider()
        except Exception:
            return DeterministicProvider()
    return DeterministicProvider()


def mode_label(provider: LLMProvider) -> str:
    return "llm" if provider.is_llm else "extractive/no-LLM"
