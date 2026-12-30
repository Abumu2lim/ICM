import json
import logging

from ..models import MemoryRecord
from ..utils.scoring import cosine, lexical_score
from .conflict import find_similar
from .lifecycle import ACTIVE, created_within, state
from .scoring import rank, usage_score
from .types import MemoryType

log = logging.getLogger("icm")


class MemoryEngine:
    def __init__(self, store, embeddings=None, min_score: float = 0.2):
        self.store = store
        self.embeddings = embeddings
        self.min_score = min_score

    def _encode(self, text: str):
        if not self.embeddings:
            return None
        try:
            return self.embeddings.encode(text)
        except Exception as exc:  # fall back to word matching
            log.warning("Embeddings unavailable: %s", exc)
            return None

    def add(self, content, category="general", importance=0.5, metadata=None,
            type="fact", days=None) -> int:
        memory_type = MemoryType.parse(type)
        if not content.strip():
            raise ValueError("Memory content cannot be empty")
        vector = self._encode(content)
        model = self.embeddings.model_name if vector else None
        if days is not None and days <= 0:
            raise ValueError("days must be positive")
        memory_id = self.store.insert_memory(
            content, category, max(0.0, min(1.0, float(importance))), vector,
            metadata or {}, model, memory_type.value)
        if days is not None:
            self.store.set_expiry(memory_id, days)
        return memory_id

    def list(self, limit: int = 100, type: str | None = None,
             include_inactive: bool = False, since_days=None) -> list[MemoryRecord]:
        rows = [r for r in self.store.all_memories()
                if created_within(r["created_at"], since_days)]
        if not include_inactive:
            rows = [r for r in rows if state(r["status"], r["expires_at"]) == ACTIVE]
        if type:
            wanted = MemoryType.parse(type).value
            rows = [r for r in rows if r["type"] == wanted]
        return [self._record(row, None) for row in rows[:limit]]

    def search(self, query: str, limit: int = 8, category: str | None = None,
               type: str | None = None, since_days=None):
        wanted = MemoryType.parse(type).value if type else None
        if not query.strip() or limit <= 0:
            return []
        vector = self._encode(query)
        found = []
        for row in self.store.all_memories():
            if state(row["status"], row["expires_at"]) != ACTIVE:
                continue
            if not created_within(row["created_at"], since_days):
                continue
            if category and row["category"] != category:
                continue
            if wanted and row["type"] != wanted:
                continue
            # Words decide whether a memory is relevant at all. Measured on E5,
            # unrelated pairs scored as high as related ones, so no similarity
            # threshold works. Meaning only reorders what already matched.
            score = lexical_score(query, row["content"])
            if score >= self.min_score:
                if (vector and row["embedding"]
                        and row["embedding_model"] == self.embeddings.model_name):
                    score = (score + cosine(vector, json.loads(row["embedding"]))) / 2
                usage = usage_score(row["use_count"], row["last_used_at"])
                found.append(self._record(row, rank(score, row["importance"], usage)))
        return sorted(found, key=lambda m: m.score, reverse=True)[:limit]

    def update(self, memory_id: int, content: str) -> bool:
        if not content.strip():
            raise ValueError("Memory content cannot be empty")
        vector = self._encode(content)
        model = self.embeddings.model_name if vector else None
        return self.store.update_content(memory_id, content, vector, model)

    def similar(self, content: str, exclude_id: int | None = None):
        """Active memories that may duplicate or contradict the content."""
        records = [self._record(r, None) for r in self.store.all_memories()
                   if r["id"] != exclude_id
                   and state(r["status"], r["expires_at"]) == ACTIVE]
        return find_similar(content, records)

    def mark_used(self, ids) -> None:
        """Call only when memories really go into a request, not on manual search."""
        self.store.mark_used(ids)

    @staticmethod
    def _record(row, score) -> MemoryRecord:
        return MemoryRecord(row["id"], row["content"], row["category"], row["importance"],
                            row["created_at"], json.loads(row["metadata"]), score,
                            type=row["type"], use_count=row["use_count"],
                            status=state(row["status"], row["expires_at"]))
