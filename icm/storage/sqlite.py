import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .migrations import migrate


class SQLiteStore:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            migrate(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()  # otherwise the file stays locked on Windows

    def insert_memory(self, content, category, importance, embedding, metadata,
                      embedding_model=None) -> int:
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO memories(content,category,importance,embedding,metadata,"
                "embedding_model) VALUES(?,?,?,?,?,?)",
                (content, category, importance,
                 json.dumps(embedding) if embedding else None,
                 json.dumps(metadata, ensure_ascii=False), embedding_model))
            return cursor.lastrowid

    def all_memories(self):
        with self.connect() as db:
            return db.execute("SELECT * FROM memories ORDER BY id DESC").fetchall()

    def delete_memory(self, memory_id: int) -> bool:
        with self.connect() as db:
            return db.execute("DELETE FROM memories WHERE id=?", (memory_id,)).rowcount > 0

    def record_usage(self, input_tokens: int, saved_tokens: int) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO usage_events(input_tokens,compression_saved_tokens) "
                       "VALUES(?,?)", (input_tokens, saved_tokens))

    def stats(self) -> dict[str, int]:
        with self.connect() as db:
            memories = db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            requests, sent, saved = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), "
                "COALESCE(SUM(compression_saved_tokens),0) FROM usage_events").fetchone()
        return {"memories": memories, "requests": requests,
                "tokens_sent": sent, "tokens_saved": saved}
