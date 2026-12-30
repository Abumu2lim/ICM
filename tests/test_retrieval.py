from icm import ICM, Settings


class EverythingSimilar:
    """Like E5 on short texts: even unrelated pairs look almost identical."""
    model_name = "fake-e5"

    def encode(self, text):
        return [1.0, 1.0]


def make(tmp_path):
    icm = ICM(str(tmp_path / "r.db"), Settings())
    icm.memory.embeddings = EverythingSimilar()
    return icm


def test_greeting_does_not_pull_memory(tmp_path):
    icm = make(tmp_path)
    icm.add_memory("Доделать отчёт", type="task")
    assert icm.search_memory("Привет! Ответь одним предложением.") == []


def test_matching_memory_is_still_found(tmp_path):
    icm = make(tmp_path)
    mid = icm.add_memory("Доделать отчёт", type="task")
    assert [m.id for m in icm.search_memory("что там с отчётом?")] == [mid]


def test_since_filters_by_creation_date(tmp_path):
    icm = make(tmp_path)
    old = icm.add_memory("Отчёт за прошлый год")
    new = icm.add_memory("Отчёт за эту неделю")
    with icm.store.connect() as db:
        db.execute("UPDATE memories SET created_at=datetime('now','-40 days') WHERE id=?", (old,))
    assert [m.id for m in icm.memory.list(since_days=7)] == [new]
    assert [m.id for m in icm.search_memory("отчёт", since_days=7)] == [new]
    assert len(icm.search_memory("отчёт", since_days=60)) == 2
