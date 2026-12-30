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

    def generate(self, messages, **kwargs) -> str:
        response = httpx.post(f"{self.base_url}/chat/completions", headers=self.headers,
                              json=self._payload(messages, kwargs), timeout=self.timeout)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"] or ""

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
