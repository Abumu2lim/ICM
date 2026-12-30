from icm import ICM, Settings
from icm.memory.consolidation import find_duplicates


def make(tmp_path):
    return ICM(str(tmp_path / "d.db"), Settings())


def test_only_true_duplicates_are_grouped(tmp_path):
    icm = make(tmp_path)
    for text in ("База проекта PostgreSQL", "база проекта  postgresql.",
                 "База проекта MySQL", "Температура -5", "Температура 5",
                 "Версия 1.5", "Версия 15", "Используем C", "Используем C++"):
        icm.add_memory(text)
    groups = find_duplicates(icm.memory.list())
    assert len(groups) == 1 and len(groups[0][1]) == 1


def test_merge_keeps_usage_and_is_reversible(tmp_path):
    icm = make(tmp_path)
    first, second = icm.add_memory("Факт"), icm.add_memory("факт")
    icm.store.mark_used([first, first, second])
    (keeper, extras), = find_duplicates(icm.memory.list())
    icm.store.merge(keeper.id, [r.id for r in extras])
    assert [(m.id, m.use_count) for m in icm.memory.list()] == [(first, 3)]
    assert icm.store.restore(second)
