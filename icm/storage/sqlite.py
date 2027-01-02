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
                      embedding_model=None, memory_type="fact") -> int:
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO memories(content,category,importance,embedding,metadata,"
                "embedding_model,type) VALUES(?,?,?,?,?,?,?)",
                (content, category, importance,
                 json.dumps(embedding) if embedding else None,
                 json.dumps(metadata, ensure_ascii=False), embedding_model, memory_type))
            return cursor.lastrowid

    def all_memories(self):
        with self.connect() as db:
            return db.execute("SELECT * FROM memories ORDER BY id DESC").fetchall()

    def mark_used(self, ids: list[int]) -> None:
        with self.connect() as db:
            db.executemany(
                "UPDATE memories SET use_count = use_count + 1, "
                "last_used_at = CURRENT_TIMESTAMP WHERE id = ?", [(i,) for i in ids])

    def set_expiry(self, memory_id: int, days: float) -> None:
        with self.connect() as db:
            db.execute("UPDATE memories SET expires_at = datetime('now', ?) WHERE id = ?",
                       (f"{int(days * 86400):+d} seconds", memory_id))

    def archive(self, memory_id: int) -> bool:
        return self._change("UPDATE memories SET status='archived' "
                            "WHERE id=? AND status!='archived'", memory_id)

    def complete(self, memory_id: int) -> bool:
        return self._change("UPDATE memories SET status='done' "
                            "WHERE id=? AND type='task' AND status='active'", memory_id)

    def restore(self, memory_id: int) -> bool:
        # An expired date is cleared, otherwise the memory would stay hidden.
        return self._change(
            "UPDATE memories SET status='active', expires_at = CASE "
            "WHEN expires_at <= CURRENT_TIMESTAMP THEN NULL ELSE expires_at END "
            "WHERE id=? AND (status!='active' OR expires_at <= CURRENT_TIMESTAMP)",
            memory_id)

    def _change(self, sql: str, memory_id: int) -> bool:
        with self.connect() as db:
            return db.execute(sql, (memory_id,)).rowcount > 0

    def update_content(self, memory_id, content, embedding, embedding_model) -> bool:
        """Replace the text, keeping the old value in history."""
        with self.connect() as db:
            row = db.execute("SELECT content FROM memories WHERE id=?", (memory_id,)).fetchone()
            if row is None or row["content"] == content:
                return False
            db.execute("INSERT INTO memory_history(memory_id, content) VALUES(?,?)",
                       (memory_id, row["content"]))
            db.execute("UPDATE memories SET content=?, embedding=?, embedding_model=? WHERE id=?",
                       (content, json.dumps(embedding) if embedding else None,
                        embedding_model, memory_id))
            return True

    def history(self, memory_id: int):
        with self.connect() as db:
            return db.execute("SELECT content, changed_at FROM memory_history "
                              "WHERE memory_id=? ORDER BY id", (memory_id,)).fetchall()

    def merge(self, keep_id: int, extra_ids: list[int]) -> None:
        """Move usage and importance to one memory, archive the others."""
        ids = [keep_id, *extra_ids]
        marks = ",".join("?" * len(ids))
        with self.connect() as db:
            uses, importance, last = db.execute(
                "SELECT SUM(use_count), MAX(importance), MAX(last_used_at) "
                f"FROM memories WHERE id IN ({marks})", ids).fetchone()
            db.execute("UPDATE memories SET use_count=?, importance=?, last_used_at=?, "
                       "expires_at = CASE WHEN EXISTS(SELECT 1 FROM memories "
                       f"WHERE id IN ({marks}) AND expires_at IS NULL) THEN NULL "
                       "ELSE expires_at END WHERE id=?",
                       (uses, importance, last, *ids, keep_id))
            db.executemany("UPDATE memories SET status='archived' WHERE id=?",
                           [(i,) for i in extra_ids])

    def delete_memory(self, memory_id: int) -> bool:
        with self.connect() as db:
            # Permanent means permanent: old versions go too.
            db.execute("DELETE FROM memory_history WHERE memory_id=?", (memory_id,))
            return db.execute("DELETE FROM memories WHERE id=?", (memory_id,)).rowcount > 0

    def record_usage(self, input_tokens: int, saved_tokens: int) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO usage_events(input_tokens,compression_saved_tokens) "
                       "VALUES(?,?)", (input_tokens, saved_tokens))

    def last_input_tokens(self) -> int:
        with self.connect() as db:
            row = db.execute("SELECT input_tokens FROM usage_events ORDER BY id DESC LIMIT 1").fetchone()
        return row[0] if row else 0

    def stats(self) -> dict[str, int]:
        with self.connect() as db:
            memories = db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            requests, sent, saved = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), "
                "COALESCE(SUM(compression_saved_tokens),0) FROM usage_events").fetchone()
        return {"memories": memories, "requests": requests,
                "tokens_sent": sent, "tokens_saved": saved}
