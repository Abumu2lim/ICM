from datetime import UTC, datetime, timedelta

from icm import ICM, Settings
from icm.memory.scoring import usage_score


def test_usage_fades_with_time():
    now = datetime(2026, 6, 1, tzinfo=UTC)
    fresh = usage_score(5, "2026-06-01 00:00:00", now)
    old = usage_score(5, str((now - timedelta(days=60)).replace(tzinfo=None)), now)
    assert fresh > old > 0 == usage_score(0, None, now)


def test_injected_memory_is_counted_and_ranks_higher(tmp_path):
    icm = ICM(str(tmp_path / "s.db"), Settings())
    used = icm.add_memory("База проекта PostgreSQL")
    other = icm.add_memory("База проекта лежит на сервере")
    icm.store.mark_used([used] * 3)
    assert icm.search_memory("база проекта")[0].id == used
    icm.build_context([{"role": "user", "content": "база проекта"}])
    counts = {m.id: m.use_count for m in icm.memory.list()}
    assert counts == {used: 4, other: 1}


def test_usage_never_adds_an_irrelevant_memory(tmp_path):
    icm = ICM(str(tmp_path / "s.db"), Settings())
    cat = icm.add_memory("Кот любит рыбу")
    icm.store.mark_used([cat] * 50)
    assert icm.search_memory("база проекта") == []
