import pytest

from icm import ICM, Settings, chat
from icm.manual import compress
from icm.providers.llm.lm_studio import LMStudioProvider

CODE = "```python\napp = FastAPI()\n```"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    """Never call a real LM Studio from tests."""
    def down(self, *args, **kwargs):
        raise RuntimeError("down")

    monkeypatch.setattr(LMStudioProvider, "generate", down)
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])


def talk(turns):
    history = []
    for i in range(turns):
        history += [{"role": "user", "content": f"Добавь функцию номер {i}."},
                    {"role": "assistant", "content": "Готово. " + "пояснение " * 50
                     + (CODE if i == 0 else "")}]
    return history


def test_compress_keeps_goal_code_and_recent_turns(tmp_path):
    icm = ICM(str(tmp_path / "m.db"), Settings())
    history = talk(6)
    shorter, summary = compress(icm, history, 2)
    assert shorter[1:] == history[-4:]
    assert "номер 0" in summary and CODE in summary
    assert icm.context.count(shorter) < icm.context.count(history)
    again, summary = compress(icm, shorter + talk(3)[2:], 1)
    assert "номер 0" in summary and summary.count(CODE) == 1
    assert compress(icm, talk(2), 3) is None


def test_compress_asks_first_and_settings_are_saved(monkeypatch, capsys):
    icm = ICM(settings=Settings.from_env())
    history = talk(5)
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    chat.compress_command(icm, "", history)
    assert len(history) == 10
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    chat.compress_command(icm, "", history)
    assert len(history) == 7
    chat.compress_command(icm, "auto off", history)
    chat.compress_command(icm, "threshold 8000", history)
    saved = Settings.from_env()
    assert (saved.compression_enabled, saved.compression_threshold) == (False, 8000)


def test_threshold_and_auto_off(tmp_path):
    history = talk(8) + [{"role": "user", "content": "вопрос"}]
    on = ICM(str(tmp_path / "a.db"), Settings(compression_threshold=200))
    off = ICM(str(tmp_path / "b.db"), Settings(compression_enabled=False, compression_threshold=200))
    assert on.build_context(history).compression_applied
    assert off.build_context(history).messages == history


def test_model_writes_summary_and_all_files_are_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(LMStudioProvider, "generate",
                        lambda self, *a, **k: "<think>hm</think>Калькулятор на Django.")
    files = "```python\nurls = 1\n```\nи\n```python\nviews = 2\n```"
    history = [{"role": "user", "content": "калькулятор"}, {"role": "assistant", "content": files},
               {"role": "user", "content": "спасибо"}, {"role": "assistant", "content": "ок"}]
    _, summary = compress(ICM(str(tmp_path / "f.db"), Settings()), history, 1)
    assert summary.startswith("Калькулятор") and "hm" not in summary
    assert "urls = 1" in summary and "views = 2" in summary
