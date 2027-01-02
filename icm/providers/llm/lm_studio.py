import httpx

from .openai import OpenAIProvider


class LMStudioProvider(OpenAIProvider):
    def loaded_context_length(self, model: str | None = None) -> int | None:
        """Context size of the loaded model, from LM Studio's native REST API."""
        root = self.base_url.removesuffix("/v1")
        try:
            response = httpx.get(f"{root}/api/v0/models", headers=self.headers, timeout=5)
            response.raise_for_status()
            loaded = [m for m in response.json().get("data", [])
                      if m.get("state") == "loaded" and m.get("type") != "embeddings"]
        except (httpx.HTTPError, ValueError):
            return None
        wanted = model or self.model
        if wanted:
            loaded = [m for m in loaded if m.get("id") == wanted] or loaded
        sizes = [m["loaded_context_length"] for m in loaded if m.get("loaded_context_length")]
        return min(sizes) if sizes else None

    # LM Studio native REST API v1: models, load, unload.
    def _api(self) -> str:
        return self.base_url.removesuffix("/v1") + "/api/v1/models"

    def models(self) -> list[dict]:
        response = httpx.get(self._api(), headers=self.headers, timeout=10)
        response.raise_for_status()
        return response.json()["models"]

    def load(self, key: str, context_length: int) -> None:
        httpx.post(f"{self._api()}/load", headers=self.headers, timeout=self.timeout,
                   json={"model": key, "context_length": context_length}).raise_for_status()

    def unload(self, instance_id: str) -> None:
        httpx.post(f"{self._api()}/unload", headers=self.headers, timeout=120,
                   json={"instance_id": instance_id}).raise_for_status()
