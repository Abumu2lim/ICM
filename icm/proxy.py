"""OpenAI-compatible proxy: client -> ICM (shrinks history) -> LM Studio."""
import json
import logging

import httpx
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response, StreamingResponse

from .core import ICM

log = logging.getLogger("icm")


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": {"message": message, "type": "icm_error"}}, status)


def create_app(icm: ICM | None = None, transport=None) -> FastAPI:
    manager = icm or ICM()
    s = manager.settings
    app = FastAPI(title="ICM", version="0.3.5")

    def client():
        return httpx.AsyncClient(
            base_url=s.base_url.rstrip("/") + "/", transport=transport,
            headers={"Authorization": f"Bearer {s.api_key}"},
            timeout=httpx.Timeout(600, connect=10))

    async def forward(method: str, path: str, body: bytes | None = None, stream=False):
        upstream = client()
        try:
            request = upstream.build_request(
                method, path, content=body, headers={"Content-Type": "application/json"})
            response = await upstream.send(request, stream=stream)
        except httpx.HTTPError as exc:
            await upstream.aclose()
            return error(502, f"LLM server is unreachable at {s.base_url}: {exc}")
        media = response.headers.get("content-type", "application/json")
        if not stream:
            await upstream.aclose()
            return Response(response.content, response.status_code, media_type=media)

        async def chunks():
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()
                await upstream.aclose()

        return StreamingResponse(chunks(), response.status_code, media_type=media)

    @app.get("/v1/models")
    async def models():
        return await forward("GET", "models")

    @app.post("/v1/embeddings")
    async def embeddings(request: Request):
        return await forward("POST", "embeddings", await request.body())

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        try:
            payload = await request.json()
            extra = 0
            if payload.get("tools"):
                extra = manager.tokenizer.count_text(json.dumps(payload["tools"]))
            await run_in_threadpool(manager.refresh_context, payload.get("model"))
            budget = None
            requested = payload.get("max_completion_tokens") or payload.get("max_tokens")
            if isinstance(requested, int) and requested > 0:
                reserve = min(requested, s.context_limit // 2)
                budget = s.context_limit - reserve
            result = await run_in_threadpool(
                manager.build_context, payload.get("messages"),
                token_budget=budget, extra_tokens=extra)
        except (ValueError, AttributeError, KeyError, TypeError) as exc:
            return error(400, str(exc))
        payload["messages"] = result.messages
        manager.store.record_usage(result.estimated_tokens + extra, result.saved_tokens)
        log.info("tokens %s -> %s (saved %s) %s", result.original_tokens,
                 result.estimated_tokens, result.saved_tokens, " ".join(result.warnings))
        return await forward("POST", "chat/completions",
                             json.dumps(payload, ensure_ascii=False).encode(),
                             stream=bool(payload.get("stream")))

    return app
