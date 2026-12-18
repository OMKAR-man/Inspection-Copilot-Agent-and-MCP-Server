"""Chat model interface. OpenAI-compatible HTTP client + a scripted model for tests."""
from __future__ import annotations

import os

import requests


class ChatLLM:
    def chat(self, messages: list[dict]) -> str:
        raise NotImplementedError


class OpenAICompatibleChat(ChatLLM):
    """Works with OpenAI, Gemini (OpenAI-compatible endpoint), Groq, Ollama, vLLM, ..."""

    def __init__(self, api_key: str, model: str, base_url: str = "https://api.openai.com/v1", timeout: int = 60):
        self.api_key, self.model, self.base_url, self.timeout = api_key, model, base_url.rstrip("/"), timeout

    def chat(self, messages: list[dict]) -> str:
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "temperature": 0, "messages": messages},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


class ScriptedLLM(ChatLLM):
    """Returns pre-written replies in order. Used for deterministic tests of the agent loop."""

    def __init__(self, replies: list[str]):
        self._replies = list(replies)
        self.calls: list[list[dict]] = []

    def chat(self, messages: list[dict]) -> str:
        self.calls.append([dict(m) for m in messages])
        if not self._replies:
            raise RuntimeError("ScriptedLLM ran out of replies")
        return self._replies.pop(0)


def build_llm() -> ChatLLM:
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise RuntimeError("Set LLM_API_KEY (and optionally LLM_MODEL, LLM_BASE_URL) to run the agent.")
    return OpenAICompatibleChat(key, os.getenv("LLM_MODEL", "gpt-4o-mini"), os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"))
