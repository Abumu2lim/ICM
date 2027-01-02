import json
from typing import Any

import httpx

from ..base import LLMProvider


class OpenAIProvider(LLMProvider):
    """Any OpenAI-compatible /v1 server."""

    def __init__(self, base_url: str, model: str = "", api_key: str = "none",
                 timeout: float = 600):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.timeout = timeout

    def _payload(self, messages, kwargs) -> dict[str, Any]:
        payload = {"messages": messages, **kwargs}
        if self.model:
            payload.setdefault("model", self.model)
        return payload

    last_usage: dict | None = None  # exact token counts of the last generate()

    def generate(self, messages, **kwargs) -> str:
        response = httpx.post(f"{self.base_url}/chat/completions", headers=self.headers,
                              json=self._payload(messages, kwargs), timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        self.last_usage = data.get("usage")
        return data["choices"][0]["message"]["content"] or ""

    def stream(self, messages, **kwargs):
        """Yield ("content" | "reasoning", text) pieces as the model writes."""
        payload = self._payload(messages, {**kwargs, "stream": True})
        with httpx.stream("POST", f"{self.base_url}/chat/completions", headers=self.headers,
                          json=payload, timeout=self.timeout) as response:
            if response.status_code >= 400:
                response.read()
                raise RuntimeError(response.text[:300])
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                choices = json.loads(data).get("choices") or []
                delta = (choices[0].get("delta") or {}) if choices else {}
                reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                if reasoning:
                    yield "reasoning", reasoning
                if delta.get("content"):
                    yield "content", delta["content"]

    async def agenerate(self, messages, **kwargs) -> str:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions", headers=self.headers,
                json=self._payload(messages, kwargs))
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"] or ""

    def list_models(self) -> list[str]:
        response = httpx.get(f"{self.base_url}/models", headers=self.headers, timeout=10)
        response.raise_for_status()
        return [item["id"] for item in response.json().get("data", [])]
