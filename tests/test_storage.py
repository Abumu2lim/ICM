import sqlite3

from icm.storage import SQLiteStore


def test_v01_database_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE memories(id INTEGER PRIMARY KEY, content TEXT, category TEXT,"
               "importance REAL, embedding TEXT, metadata TEXT DEFAULT '{}', created_at TEXT)")
    db.execute("INSERT INTO memories(content) VALUES('old fact')")
    db.commit()
    db.close()
    assert SQLiteStore(str(path)).all_memories()[0]["content"] == "old fact"
