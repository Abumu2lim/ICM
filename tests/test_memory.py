from icm import ICM, Settings


def test_only_relevant_memory_is_found(tmp_path):
    icm = ICM(str(tmp_path / "m.db"), Settings())
    wanted = icm.add_memory("Проект использует базу SQLite", importance=0.1)
    icm.add_memory("Кот любит рыбу", importance=1.0)
    assert [m.id for m in icm.search_memory("какая база SQLite?")] == [wanted]
