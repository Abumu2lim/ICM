import ast
import sys
from pathlib import Path

from icm import i18n
from icm.cli import main


def test_every_text_has_a_russian_translation():
    missing = []
    for path in (Path(__file__).parent.parent / "icm").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t"
                    and node.args and isinstance(node.args[0], ast.Constant)):
                text = node.args[0].value
                if text not in i18n.RU:
                    missing.append(text)
                else:
                    assert i18n.RU[text].count("{}") == text.count("{}"), text
    assert not missing


def test_language_is_saved_and_used(monkeypatch, capsys):
    monkeypatch.delenv("ICM_LANGUAGE")

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["icm", *args])
        main()
        return capsys.readouterr().out

    assert "Ничего не найдено" in run("memory")  # Russian by default
    assert "Language: en" in run("lang", "en")
    assert "Nothing found" in run("memory")
    assert "Записей в памяти: 0" in (run("lang", "ru") and run("stats"))
