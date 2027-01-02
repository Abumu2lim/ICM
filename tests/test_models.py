import sys

import httpx
import pytest

from icm import ICM, Settings
from icm.cli import main
from icm.control import ModelControl, bar
from icm.providers.llm.lm_studio import LMStudioProvider


class Fake:
    def __init__(self, fail=None):
        self.loaded, self.fail = {"a": 8192}, fail

    def models(self):
        return [{"type": "llm", "key": k, "max_context_length": 100000,
                 "loaded_instances": [{"id": k, "config": {"context_length": self.loaded[k]}}]
                 if k in self.loaded else []} for k in ("a", "b")]

    def load(self, key, length):
        if key == self.fail:
            raise httpx.ConnectError("out of memory")
        self.loaded[key] = length

    def unload(self, instance_id):
        del self.loaded[instance_id]


def test_switch_and_rollback():
    llm = Fake()
    ModelControl(llm).switch("b", 4096)
    assert llm.loaded == {"b": 4096}
    llm = Fake(fail="b")
    with pytest.raises(RuntimeError, match="restored"):
        ModelControl(llm).switch("b", 4096)
    assert llm.loaded == {"a": 8192}
    assert bar(50, 100, 10).startswith("█████░░░░░")


def test_context_follows_model_and_is_saved(monkeypatch):
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: 32768)
    settings = Settings.from_env()
    ICM(settings=settings).refresh_context()
    assert settings.context_limit == 32768
    assert Settings.from_env().context_limit == 32768


def test_context_command_changes_size(monkeypatch, capsys):
    fake = Fake()
    for name in ("models", "load", "unload"):
        monkeypatch.setattr(LMStudioProvider, name, lambda self, *a, n=name: getattr(fake, n)(*a))
    answers = iter(["y", "16000"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    monkeypatch.setattr(sys, "argv", ["icm", "context"])
    main()
    assert fake.loaded == {"a": 16000}
    assert Settings.from_env().context_limit == 16000
    assert "0/8192" in capsys.readouterr().out


def test_switching_model_does_not_carry_huge_context(monkeypatch):
    fake = Fake()
    fake.loaded = {"a": 86272}
    for name in ("models", "load", "unload"):
        monkeypatch.setattr(LMStudioProvider, name, lambda self, *a, n=name: getattr(fake, n)(*a))
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    monkeypatch.setattr(sys, "argv", ["icm", "model", "b"])
    main()
    assert fake.loaded == {"b": 16384}
