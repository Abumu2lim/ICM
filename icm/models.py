from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class MemoryRecord:
    id: int
    content: str
    category: str
    importance: float
    created_at: str
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float | None = None
    type: str = "fact"
    use_count: int = 0
    status: str = "active"


@dataclass(slots=True)
class ContextResult:
    messages: list[dict[str, Any]]
    estimated_tokens: int
    original_tokens: int
    budget: int
    memory_ids: list[int] = field(default_factory=list)
    compression_applied: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def saved_tokens(self) -> int:
        return max(0, self.original_tokens - self.estimated_tokens)

    @property
    def text(self) -> str:
        return "\n".join(str(m.get("content") or "") for m in self.messages)
