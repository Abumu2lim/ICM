import httpx

from ..base import EmbeddingProviderBase


class RemoteEmbeddingProvider(EmbeddingProviderBase):
    """OpenAI-compatible /v1/embeddings (LM Studio can serve it)."""

    def __init__(self, base_url: str, model_name: str, api_key: str = "lm-studio"):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.headers = {"Authorization": f"Bearer {api_key}"}

    def encode(self, text: str) -> list[float]:
        return self.encode_many([text])[0]

    def encode_many(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(f"{self.base_url}/embeddings", headers=self.headers,
                              json={"model": self.model_name, "input": texts}, timeout=60)
        response.raise_for_status()
        data = sorted(response.json()["data"], key=lambda item: item["index"])
        return [item["embedding"] for item in data]
