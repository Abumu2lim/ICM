from icm import ICM, Settings, chat
from icm.providers.llm.lm_studio import LMStudioProvider
from icm.sessions import Sessions


def test_chat_is_saved_reopened_and_deleted(monkeypatch, capsys):
    sent = []

    def stream(self, messages, **kwargs):
        sent.append(messages)
        yield "content", "ответ"

    monkeypatch.setattr(LMStudioProvider, "stream", stream)
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: None)

    def session(*lines):
        answers = iter([*lines, "/exit"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
        chat.run()
        return capsys.readouterr().out

    session("первый вопрос", "второй вопрос")
    assert "первый вопрос" in session("/chat")
    session("/chat 1", "третий вопрос")
    assert [m["role"] for m in sent[-1]] == ["user", "assistant"] * 2 + ["user"]
    store = ICM(settings=Settings.from_env()).store
    assert len(Sessions(store).messages(1)) == 6
    session("/chat delete 1")
    assert Sessions(store).list() == [] and Sessions(store).messages(1) == []
