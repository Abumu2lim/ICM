import json
import sys

import httpx
from fastapi.testclient import TestClient

from icm import ICM, Settings
from icm.cli import main
from icm.proxy import create_app


def chain(tmp_path, handler, **settings):
    icm = ICM(str(tmp_path / "i.db"), Settings(**settings))
    return icm, TestClient(create_app(icm, httpx.MockTransport(handler)))


def ask(client, *messages):
    return client.post("/v1/chat/completions", json={"model": "m", "messages": list(messages)})


def user(text):
    return {"role": "user", "content": text}


def test_memory_lifecycle_through_proxy(tmp_path):
    sent = []

    def upstream(request):
        sent.append(json.loads(request.content)["messages"][-1]["content"])
        return httpx.Response(200, json={"choices": []})

    icm, client = chain(tmp_path, upstream)
    mid = icm.add_memory("База проекта PostgreSQL")
    ask(client, user("какая база проекта?"))
    ask(client, user("Привет!"))
    icm.store.archive(mid)
    ask(client, user("какая база проекта?"))
    assert "PostgreSQL" in sent[0]
    assert sent[1] == "Привет!"
    assert sent[2] == "какая база проекта?"


def test_long_chat_keeps_old_fact(tmp_path):
    seen = {}

    def upstream(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": []})

    _, client = chain(tmp_path, upstream, context_limit=3000, reserved_output_tokens=1000)
    messages = [user("Порт сервиса оплаты 9443"), {"role": "assistant", "content": "Принято."}]
    for i in range(30):
        messages += [user(f"Шаг {i}. " + "детали " * 80),
                     {"role": "assistant", "content": "Ответ " * 60}]
    messages.append(user("какой порт у сервиса оплаты?"))
    assert ask(client, *messages).status_code == 200
    assert len(seen["messages"]) < len(messages)
    assert "9443" in json.dumps(seen["messages"], ensure_ascii=False)


def test_unreachable_server_gives_clear_error(tmp_path):
    def upstream(request):
        raise httpx.ConnectError("refused")

    _, client = chain(tmp_path, upstream)
    response = ask(client, user("hi"))
    assert response.status_code == 502
    assert "unreachable" in response.json()["error"]["message"]


def test_cli_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ICM_DB_PATH", str(tmp_path / "cli.db"))

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["icm-ctx", *args])
        main()
        return capsys.readouterr().out

    assert "id 1" in run("remember", "Доделать отчёт", "--type", "task")
    assert "done" in run("done", "1")
    assert "Nothing found" in run("memory")
    assert "restored" in run("restore", "1")
    run("update", "1", "Отправить отчёт")
    assert "Доделать отчёт" in run("history", "1")
