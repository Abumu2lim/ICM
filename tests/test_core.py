import json

import httpx
from fastapi.testclient import TestClient

from icm import ICM, Settings
from icm.proxy import create_app


def test_proxy_shrinks_request_and_streams(tmp_path):
    seen = {}

    def upstream(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, content=b"data: [DONE]\n\n",
                              headers={"content-type": "text/event-stream"})

    icm = ICM(str(tmp_path / "p.db"), Settings(context_limit=3000,
                                               reserved_output_tokens=1000))
    client = TestClient(create_app(icm, httpx.MockTransport(upstream)))
    messages = [{"role": "user", "content": "слово " * 300} for _ in range(20)]
    response = client.post("/v1/chat/completions",
                           json={"messages": messages, "stream": True, "seed": 7})
    assert response.text == "data: [DONE]\n\n"
    assert len(seen["messages"]) < 20 and seen["seed"] == 7
    assert icm.stats()["tokens_saved"] > 0
    assert client.get("/").status_code == 404
    assert client.post("/v1/chat/completions", json={}).status_code == 400
