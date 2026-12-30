import sqlite3

VERSION = 2


def migrate(db: sqlite3.Connection) -> None:
    """Create the schema, or upgrade a v0.1 database without losing rows."""
    db.execute(
        """CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            importance REAL NOT NULL DEFAULT 0.5,
            embedding TEXT,
            metadata TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(memories)")}
    if "embedding_model" not in columns:
        db.execute("ALTER TABLE memories ADD COLUMN embedding_model TEXT")
    db.execute(
        """CREATE TABLE IF NOT EXISTS usage_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            memory_tokens INTEGER NOT NULL DEFAULT 0,
            compression_saved_tokens INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(f"PRAGMA user_version = {VERSION}")
