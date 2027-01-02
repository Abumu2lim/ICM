from .config import Settings, save_env
from .engines.compression import Compressor
from .engines.context import ContextEngine
from .memory import MemoryEngine
from .providers.embeddings.local import LocalEmbeddingProvider
from .providers.embeddings.remote import RemoteEmbeddingProvider
from .providers.llm.lm_studio import LMStudioProvider
from .providers.llm.ollama import OllamaProvider
from .providers.llm.openai import OpenAIProvider
from .providers.tokenizers.tiktoken import TiktokenTokenizer
from .storage import SQLiteStore

LLM = {"lm_studio": LMStudioProvider, "ollama": OllamaProvider, "openai": OpenAIProvider}


class ICM:
    def __init__(self, db_path: str | None = None, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        s = self.settings
        self.store = SQLiteStore(db_path or s.resolved_db_path())
        self.tokenizer = TiktokenTokenizer()
        self.llm = LLM[s.llm_provider](s.base_url, s.model, s.api_key)
        embeddings = None
        if s.embedding_enabled:
            embeddings = (
                RemoteEmbeddingProvider(s.base_url, s.embedding_model, s.api_key)
                if s.embedding_provider == "remote"
                else LocalEmbeddingProvider(s.embedding_model))
        self.memory = MemoryEngine(self.store, embeddings, s.memory_min_score)
        self.context = ContextEngine(
            s, self.tokenizer, self.memory,
            Compressor(self.tokenizer, s.compression_mode, self.llm))

    def add_memory(self, content, category="general", importance=0.5, metadata=None,
                   type="fact", days=None):
        return self.memory.add(content, category, importance, metadata, type, days)

    def search_memory(self, query, limit=8, category=None, type=None, since_days=None):
        return self.memory.search(query, limit, category, type, since_days)

    def build_context(self, messages, query=None, token_budget=None, **kwargs):
        return self.context.build(messages, query, token_budget, **kwargs)

    def refresh_context(self, model: str | None = None) -> None:
        """Follow the context size of the model loaded in LM Studio."""
        s = self.settings
        if not s.context_auto or s.llm_provider != "lm_studio":
            return
        length = self.llm.loaded_context_length(model)
        if length and length != s.context_limit:
            s.context_limit = length
            save_env("ICM_CONTEXT_LIMIT", length)

    def stats(self):
        return self.store.stats()
