from .openai import OpenAIProvider


class OllamaProvider(OpenAIProvider):
    """Ollama through its OpenAI-compatible API (default :11434/v1)."""
