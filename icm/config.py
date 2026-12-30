import os
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(slots=True)
class Settings:
    db_path: str = "./data/icm.sqlite3"
    context_limit: int = 8192
    reserved_output_tokens: int = 2048
    compression_ratio: float = 0.75
    keep_recent_turns: int = 3

    embedding_enabled: bool = False
    embedding_provider: str = "local"  # local | remote
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    memory_search_limit: int = 6
    memory_min_score: float = 0.20

    compression_enabled: bool = True
    compression_mode: str = "extractive"  # extractive | llm
    max_summary_tokens: int = 1024

    llm_provider: str = "lm_studio"  # lm_studio | ollama | openai
    base_url: str = "http://localhost:1234/v1"
    model: str = ""
    api_key: str = "lm-studio"

    proxy_host: str = "127.0.0.1"
    proxy_port: int = 8000

    @classmethod
    def from_env(cls, env_file: str = ".env") -> "Settings":
        """ICM_<FIELD> from the environment; .env is the fallback."""
        values: dict[str, str] = {}
        path = Path(env_file)
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and not key.startswith("#"):
                    values[key.strip()] = value.strip().strip("\"'")
        values.update(os.environ)

        kwargs = {}
        for item in fields(cls):
            raw = values.get(f"ICM_{item.name.upper()}")
            if raw is None or raw == "":
                continue
            kind = type(item.default)
            if kind is bool:
                kwargs[item.name] = raw.lower() in ("1", "true", "yes", "on")
            else:
                kwargs[item.name] = kind(raw)
        return cls(**kwargs)

    def __post_init__(self):
        if self.context_limit <= self.reserved_output_tokens:
            raise ValueError("context_limit must exceed reserved_output_tokens")
        if not 0 < self.compression_ratio <= 1:
            raise ValueError("compression_ratio must be in (0, 1]")
        if self.keep_recent_turns < 1:
            raise ValueError("keep_recent_turns must be at least 1")
