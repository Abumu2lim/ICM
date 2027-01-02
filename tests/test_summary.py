from icm import ICM, Settings, chat
from icm.providers.llm.lm_studio import LMStudioProvider
from icm.summary import SummaryState, code_blocks

NOTES = "SUMMARY:\nКалькулятор на Django.\nFACTS:\n- Technology: Django"


def test_newer_code_replaces_older_and_shell_is_skipped():
    old = {"content": "```python\nimport x\na = 1\nb = 2\nc = 3\nold\n```\n```bash\npip install x\n```"}
    new = {"content": "```python\nimport x, y\na = 1\nb = 2\nc = 3\nnew\n```\n```html\n<select>\n```"}
    assert code_blocks([old, new]) == ["```python\nimport x, y\na = 1\nb = 2\nc = 3\nnew\n```", "```html\n<select>\n```"]


def test_summary_mode_sends_notes_and_survives_reopening(monkeypatch, capsys):
    sent = []

    def stream(self, messages, **kwargs):
        sent.append(messages)
        yield "content", "```python\nimport django\n```"

    monkeypatch.setattr(LMStudioProvider, "stream", stream)
    monkeypatch.setattr(LMStudioProvider, "generate", lambda self, *a, **k: NOTES)
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: None)

    def session(*lines):
        answers = iter([*lines, "/exit"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
        chat.run()
        return capsys.readouterr().out

    session("/summary on", *[f"вопрос {i}" for i in range(7)])
    last = sent[-1]
    assert last[0]["role"] == "system" and "Django" in last[0]["content"]
    assert "import django" in last[0]["content"] and len(last) == 8  # notes + 3 old-enough turns + new question
    assert "Technology: Django" in session("/chat 1", "/summary")
    store = ICM(settings=Settings.from_env()).store
    assert SummaryState.load(store, 1).current["covered"] > 0


def test_failed_update_keeps_full_history(tmp_path, monkeypatch):
    monkeypatch.setattr(LMStudioProvider, "generate", lambda self, *a, **k: "")
    icm, state = ICM(str(tmp_path / "s.db"), Settings()), SummaryState()
    history = [{"role": "user", "content": str(i)} for i in range(6)]
    assert state.update(icm, history, 3) == 0
    assert state.view(icm, history) == history


def test_clear_preserve_carries_notes_to_a_new_chat(monkeypatch, capsys):
    sent, ok = [], [False]

    def stream(self, messages, **kwargs):
        sent.append(messages)
        yield "content", "```python\nimport django\n```"

    monkeypatch.setattr(LMStudioProvider, "stream", stream)
    monkeypatch.setattr(LMStudioProvider, "generate", lambda self, *a, **k: NOTES if ok[0] else "")
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: None)

    def session(*lines):
        answers = iter([*lines, "/exit"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
        chat.run()
        return capsys.readouterr().out

    assert "не очищен" not in session("калькулятор", "/clear --preserve", "дальше")
    assert len(sent[-1]) == 3  # no summary: nothing was cleared
    ok[0] = True
    session("калькулятор", "/clear --preserve", "/chat", "что мы делали?", "ещё")
    assert "import django" in sent[-1][0]["content"] and "Django" in sent[-1][0]["content"]
    assert len(sent[-1]) == 4
    sessions = chat.Sessions(ICM(settings=Settings.from_env()).store)
    assert len(sessions.list()) == 3
