import sys

from icm import ICM, Settings
from icm.cli import main


def test_memory_is_the_same_from_any_folder(tmp_path, monkeypatch):
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
    monkeypatch.chdir(tmp_path / "one")
    ICM(settings=Settings()).add_memory("общая запись")
    monkeypatch.chdir(tmp_path / "two")
    assert ICM(settings=Settings()).memory.list()[0].content == "общая запись"


def test_import_from_old_folder_never_overwrites(tmp_path, monkeypatch, capsys):
    old = tmp_path / "icm-v030"
    ICM(str(old / "data" / "icm.sqlite3"), Settings()).add_memory("старая запись")
    (old / ".env").write_text("ICM_CONTEXT_LIMIT=16000\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["icm", "init", "--from", str(old)])
    main()
    settings = Settings.from_env()
    assert settings.context_limit == 16000
    assert ICM(settings=settings).memory.list()[0].content == "старая запись"
    try:
        main()
    except SystemExit as exc:
        assert "nothing overwritten" in str(exc)
    else:
        raise AssertionError("second import must refuse")
