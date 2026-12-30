from icm import ICM, Settings


def make(tmp_path):
    return ICM(str(tmp_path / "l.db"), Settings())


def test_archive_and_restore(tmp_path):
    icm = make(tmp_path)
    mid = icm.add_memory("База проекта PostgreSQL")
    assert icm.store.archive(mid)
    assert icm.search_memory("база проекта") == [] == icm.memory.list()
    assert icm.memory.list(include_inactive=True)[0].status == "archived"
    assert icm.store.restore(mid)
    assert icm.search_memory("база проекта")[0].id == mid


def test_only_tasks_can_be_done(tmp_path):
    icm = make(tmp_path)
    fact = icm.add_memory("факт")
    task = icm.add_memory("задача", type="task")
    assert not icm.store.complete(fact)
    assert icm.store.complete(task)
    assert [m.id for m in icm.memory.list()] == [fact]


def test_expired_memory_is_hidden_until_restored(tmp_path):
    icm = make(tmp_path)
    mid = icm.add_memory("Временный порт 9000", days=1)
    assert icm.memory.list()
    icm.store.set_expiry(mid, -1)
    assert icm.search_memory("временный порт") == []
    assert icm.store.restore(mid) and icm.memory.list()[0].id == mid
