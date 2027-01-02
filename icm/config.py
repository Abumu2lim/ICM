import os
from dataclasses import dataclass, fields
from pathlib import Path


def home() -> Path:
    """One place for memory and settings, whatever folder icm is started from."""
    return Path(os.environ.get("ICM_HOME") or Path.home() / ".icm")


def save_env(key: str, value) -> None:
    """Set one line in <home>/.env, keeping everything else."""
    path = home() / ".env"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    for index, line in enumerate(lines):
        if line.strip().startswith(f"{key}="):
            lines[index] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@dataclass(slots=True)
class Settings:
    db_path: str = "icm.sqlite3"  # relative paths are inside the ICM home folder
    context_limit: int = 8192
    context_auto: bool = False  # from_env turns it on unless ICM_CONTEXT_AUTO=false
    reserved_output_tokens: int = 2048
    compression_ratio: float = 0.75
    keep_recent_turns: int = 3

    embedding_enabled: bool = False
    embedding_provider: str = "local"  # local | remote
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    memory_search_limit: int = 6
    memory_min_score: float = 0.20

    compression_enabled: bool = True  # off: compress only when it would not fit
    history_mode: str = "standard"  # standard | summary
    summary_every: int = 3  # new old turns before the summary is rewritten
    compression_threshold: int = 0  # tokens; 0 means compression_ratio of the budget
    compression_mode: str = "extractive"  # extractive | llm
    max_summary_tokens: int = 1024

    llm_provider: str = "lm_studio"  # lm_studio | ollama | openai
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = ""
    api_key: str = "lm-studio"

    language: str = "ru"  # ru | en

    proxy_host: str = "127.0.0.1"
    proxy_port: int = 8000

    @classmethod
    def from_env(cls, env_file: str | None = None) -> "Settings":
        """ICM_<FIELD> from the environment; <home>/.env is the fallback."""
        values: dict[str, str] = {}
        path = Path(env_file) if env_file else home() / ".env"
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and not key.startswith("#"):
                    values[key.strip()] = value.strip().strip("\"'")
        values.update(os.environ)

        kwargs = {"context_auto": True}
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

    def resolved_db_path(self) -> str:
        path = Path(self.db_path).expanduser()
        return str(path if path.is_absolute() else home() / path)

    def __post_init__(self):
        if self.context_limit <= 0:
            raise ValueError("context_limit must be positive")
        if not 0 < self.compression_ratio <= 1:
            raise ValueError("compression_ratio must be in (0, 1]")
        if self.keep_recent_turns < 1:
            raise ValueError("keep_recent_turns must be at least 1")
