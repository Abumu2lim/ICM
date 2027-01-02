import httpx

from icm import chat
from icm.providers.llm.lm_studio import LMStudioProvider


def script(monkeypatch, *lines):
    answers = iter(lines)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))


def test_chat_keeps_history_and_runs_commands(monkeypatch, capsys):
    sent = []

    def stream(self, messages, **kwargs):
        sent.append(messages)
        yield "reasoning", "hmm"
        yield "content", "Привет!"

    monkeypatch.setattr(LMStudioProvider, "stream", stream)
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: None)
    script(monkeypatch, "/remember Порт сервиса 9443", "какой порт сервиса?", "ещё раз",
           "/memory", "/nope", "/forget", "/exit")
    chat.run()
    out = capsys.readouterr().out
    assert "████" in out and "Привет!" in out and "hmm" not in out
    assert "9443" in sent[0][-1]["content"]  # memory injected
    assert [m["role"] for m in sent[1]] == ["user", "assistant", "user"]
    assert "Unknown command" in out


def test_server_error_does_not_end_chat(monkeypatch, capsys):
    def stream(self, messages, **kwargs):
        raise httpx.ConnectError("refused")
        yield

    monkeypatch.setattr(LMStudioProvider, "stream", stream)
    monkeypatch.setattr(LMStudioProvider, "models", lambda self: [])
    monkeypatch.setattr(LMStudioProvider, "loaded_context_length", lambda self, model=None: None)
    script(monkeypatch, "hi", "/exit")
    chat.run()
    assert "Error: refused" in capsys.readouterr().out


def test_stream_parses_server_events(monkeypatch):
    body = (b'data: {"choices":[{"delta":{"reasoning_content":"t"}}]}\n\n'
            b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n')
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=body)))
    monkeypatch.setattr(httpx, "stream", client.stream)
    assert list(LMStudioProvider("http://x/v1").stream([])) == [("reasoning", "t"), ("content", "ok")]
