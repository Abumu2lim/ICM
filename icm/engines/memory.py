import json
import logging

from ..models import MemoryRecord
from ..utils.scoring import cosine, lexical_score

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

    def add(self, content, category="general", importance=0.5, metadata=None) -> int:
        if not content.strip():
            raise ValueError("Memory content cannot be empty")
        vector = self._encode(content)
        model = self.embeddings.model_name if vector else None
        return self.store.insert_memory(
            content, category, max(0.0, min(1.0, float(importance))), vector,
            metadata or {}, model)

    def list(self, limit: int = 100) -> list[MemoryRecord]:
        return [self._record(row, None) for row in self.store.all_memories()[:limit]]

    def search(self, query: str, limit: int = 8, category: str | None = None):
        if not query.strip() or limit <= 0:
            return []
        vector = self._encode(query)
        found = []
        for row in self.store.all_memories():
            if category and row["category"] != category:
                continue
            if (vector and row["embedding"]
                    and row["embedding_model"] == self.embeddings.model_name):
                score = cosine(vector, json.loads(row["embedding"]))
            else:
                score = lexical_score(query, row["content"])
            if score >= self.min_score:  # importance never rescues an irrelevant fact
                rank = 0.9 * score + 0.1 * row["importance"]
                found.append(self._record(row, rank))
        return sorted(found, key=lambda m: m.score, reverse=True)[:limit]

    @staticmethod
    def _record(row, score) -> MemoryRecord:
        return MemoryRecord(row["id"], row["content"], row["category"], row["importance"],
                            row["created_at"], json.loads(row["metadata"]), score)
