from icm import ICM, Settings


def make(tmp_path):
    return ICM(str(tmp_path / "v.db"), Settings())


def test_update_keeps_history(tmp_path):
    icm = make(tmp_path)
    mid = icm.add_memory("Порт сервиса 9443")
    assert icm.memory.update(mid, "Порт сервиса 8080")
    assert icm.memory.list()[0].content == "Порт сервиса 8080"
    assert [r["content"] for r in icm.store.history(mid)] == ["Порт сервиса 9443"]
    assert not icm.memory.update(mid, "Порт сервиса 8080")
    assert not icm.memory.update(999, "x")
    icm.store.delete_memory(mid)
    assert icm.store.history(mid) == []


def test_possible_contradiction_is_reported(tmp_path):
    icm = make(tmp_path)
    old = icm.add_memory("База проекта PostgreSQL")
    icm.add_memory("Кот любит рыбу")
    new = icm.add_memory("База проекта MySQL")
    assert [m.id for m in icm.memory.similar("База проекта MySQL", exclude_id=new)] == [old]
