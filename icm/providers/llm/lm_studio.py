import httpx

from .openai import OpenAIProvider


class LMStudioProvider(OpenAIProvider):
    def loaded_context_length(self) -> int | None:
        """Context size of the loaded model, from LM Studio's native REST API."""
        root = self.base_url.removesuffix("/v1")
        try:
            response = httpx.get(f"{root}/api/v0/models", headers=self.headers, timeout=5)
            response.raise_for_status()
            loaded = [m for m in response.json().get("data", [])
                      if m.get("state") == "loaded" and m.get("type") != "embeddings"]
        except (httpx.HTTPError, ValueError):
            return None
        if self.model:
            loaded = [m for m in loaded if m.get("id") == self.model]
        sizes = [m["loaded_context_length"] for m in loaded if m.get("loaded_context_length")]
        return min(sizes) if sizes else None
