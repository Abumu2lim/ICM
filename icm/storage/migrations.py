import sqlite3

VERSION = 8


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
    if "type" not in columns:  # v0.2 memories become facts
        db.execute("ALTER TABLE memories ADD COLUMN type TEXT NOT NULL DEFAULT 'fact'")
    if "use_count" not in columns:
        db.execute("ALTER TABLE memories ADD COLUMN use_count INTEGER NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE memories ADD COLUMN last_used_at TEXT")
    if "status" not in columns:
        db.execute("ALTER TABLE memories ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        db.execute("ALTER TABLE memories ADD COLUMN expires_at TEXT")
    db.execute(
        """CREATE TABLE IF NOT EXISTS memory_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS chat_state "
               "(chat_id INTEGER PRIMARY KEY, versions TEXT NOT NULL)")
    db.execute(
        """CREATE TABLE IF NOT EXISTS usage_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            memory_tokens INTEGER NOT NULL DEFAULT 0,
            compression_saved_tokens INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(f"PRAGMA user_version = {VERSION}")
