"""Saved conversations, in the same database as the memory."""


class Sessions:
    def __init__(self, store):
        self.store = store

    def save(self, chat_id: int | None, messages: list[dict]) -> int:
        """Append messages; a chat is created on its first save."""
        with self.store.connect() as db:
            if chat_id is None:
                title = " ".join(messages[0]["content"].split())[:60]
                chat_id = db.execute("INSERT INTO chats(title) VALUES(?)", (title,)).lastrowid
            db.executemany("INSERT INTO chat_messages(chat_id, role, content) VALUES(?,?,?)",
                           [(chat_id, m["role"], m["content"]) for m in messages])
            db.execute("UPDATE chats SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (chat_id,))
        return chat_id

    def list(self):
        with self.store.connect() as db:
            return db.execute(
                "SELECT c.id, c.title, c.updated_at, COUNT(m.id) AS messages FROM chats c "
                "LEFT JOIN chat_messages m ON m.chat_id=c.id "
                "GROUP BY c.id ORDER BY c.updated_at DESC, c.id DESC").fetchall()

    def messages(self, chat_id: int):
        with self.store.connect() as db:
            rows = db.execute("SELECT role, content FROM chat_messages WHERE chat_id=? ORDER BY id",
                              (chat_id,)).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in rows]

    def delete(self, chat_id: int) -> bool:
        with self.store.connect() as db:
            db.execute("DELETE FROM chat_messages WHERE chat_id=?", (chat_id,))
            db.execute("DELETE FROM chat_state WHERE chat_id=?", (chat_id,))
            return db.execute("DELETE FROM chats WHERE id=?", (chat_id,)).rowcount > 0
