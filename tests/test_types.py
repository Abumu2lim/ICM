import sqlite3

import pytest

from icm import ICM, Settings
from icm.storage import SQLiteStore


def test_type_is_saved_and_filtered(tmp_path):
    icm = ICM(str(tmp_path / "t.db"), Settings())
    task = icm.add_memory("Доделать отчёт", type="task")
    icm.add_memory("Отчёт хранится в папке docs")
    assert [m.id for m in icm.memory.list(type="task")] == [task]
    assert [m.type for m in icm.search_memory("отчёт")].count("fact") == 1


def test_unknown_type_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        ICM(str(tmp_path / "t.db"), Settings()).add_memory("x", type="dream")


def test_v02_memories_become_facts(tmp_path):
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE memories(id INTEGER PRIMARY KEY, content TEXT, category TEXT,"
               "importance REAL, embedding TEXT, metadata TEXT DEFAULT '{}', created_at TEXT,"
               "embedding_model TEXT)")
    db.execute("INSERT INTO memories(content) VALUES('old')")
    db.commit()
    db.close()
    row = SQLiteStore(path).all_memories()[0]
    assert (row["content"], row["type"]) == ("old", "fact")
