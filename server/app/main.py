"""Local-only health and transport. Voice uses local workers."""
import asyncio
from contextlib import asynccontextmanager
from http.client import HTTPConnection
import json
import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import voice
from .db import postgres_ready

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.example")
ORIGINS = ["http://127.0.0.1:1420", "http://localhost:1420",
           "http://tauri.localhost", "https://tauri.localhost", "tauri://localhost"]
STATES = {"idle", "listening", "routing", "thinking", "speaking", "permission_gate", "offline"}
LOG = logging.getLogger("uvicorn.error")


def local_url(key):
    url = os.environ[key]
    if urlparse(url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local endpoint expected")
    return url


def redis_ready():
    with Redis.from_url(local_url("REDIS_URL"), socket_connect_timeout=1, socket_timeout=1) as client:
        return client.ping()


def ollama_ready():
    addr = urlparse(local_url("OLLAMA_HOST"))
    conn = HTTPConnection(addr.hostname, addr.port or 11434, timeout=0.8)
    try:
        conn.request("GET", "/api/tags")
        result = conn.getresponse()
        return result.status == 200 and bool(json.loads(result.read(1048576))["models"])
    finally:
        conn.close()


async def probe(fn):
    try:
        return bool(await asyncio.to_thread(fn))
    except Exception as error:
        # Only log the error class on an availability change. DSNs can contain secrets.
        return type(error).__name__


async def monitor(app):
    previous = {}
    while True:
        pg, redis, ollama = await asyncio.gather(
            probe(lambda: postgres_ready(local_url("DATABASE_URL"))),
            probe(redis_ready), probe(ollama_ready))
        for name, result in (("postgres", pg), ("redis", redis)):
            if previous.get(name) != result:
                LOG.info("%s %s", name, "ready" if result is True else result)
                previous[name] = result
            app.state.stores[name] = "ok" if result is True else "unavailable"
        app.state.ollama = ollama is True
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    app.state.stores = {"postgres": "checking", "redis": "checking"}
    app.state.ollama = False
    task = asyncio.create_task(monitor(app))
    warm = asyncio.create_task(voice.warm())
    try:
        yield
    finally:
        task.cancel()
        warm.cancel()
        await asyncio.gather(task, warm, return_exceptions=True)
        await voice.shutdown()


app = FastAPI(title="Rexy", version="0.3.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "PUT"],
                   allow_headers=["X-Rexy", "Content-Type"])
voice.routes(app, ORIGINS)


@app.get("/health")
async def health():
    if all(status == "ok" for status in app.state.stores.values()):
        return {"status": "ok"}
    return {"status": "degraded", "services": app.state.stores.copy()}


@app.get("/health/providers")
async def providers():
    keys = [name for name in ("openrouter", "gemini", "groq")
            if os.getenv(name.upper() + "_API_KEY", "").strip()]
    local = os.getenv("LOCAL_ONLY", "false").lower() == "true" or os.getenv("REXY_MODE") == "offline"
    return {"online": keys, "offline": ["ollama"] if app.state.ollama else [],
            "active": "online" if keys and not local else "local",
            "online_check": "configured_only", "services": app.state.stores.copy()}


@app.websocket("/ws")
async def websocket(ws: WebSocket, user_id: int = 1):
    if user_id != 1 or ws.headers.get("origin") not in [None, *ORIGINS]:
        await ws.close(code=1008)
        return
    await ws.accept()
    state = "idle"
    warned = False
    output = None
    options = {}

    async def stop_output():
        nonlocal output
        if output:
            output.cancel()
            await asyncio.gather(output, return_exceptions=True)
            output = None

    await ws.send_json({"type": "state", "orb": state})
    try:
        while True:
            packet = await ws.receive()
            if packet["type"] == "websocket.disconnect":
                return
            raw = packet.get("text")
            if raw is None or len(raw) > 16384:
                await ws.close(code=1003 if raw is None else 1009)
                return
            try:
                msg = json.loads(raw)
            except (ValueError, RecursionError):
                await ws.send_text(raw)
                continue
            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong"})
            elif kind == "echo" or kind is None:
                await ws.send_text(raw)
            elif kind == "voice_options":
                options = msg
            elif kind in ("voice_preview", "user_message"):
                preview = kind == "voice_preview"
                text = voice.PREVIEW if preview else msg.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 1000:
                    await ws.send_json({"type": "error", "code": "invalid_text", "message": "Check text length"})
                    continue
                await stop_output()
                await ws.send_json({"type": "voice_start", "id": options.get("id")})
                output = asyncio.create_task(voice.reply(ws, text.strip(), options, preview))
                options = {}
            elif kind in ("state", "interrupt"):
                if kind == "interrupt":
                    await stop_output()
                requested = "idle" if kind == "interrupt" else msg.get("orb", state)
                if isinstance(requested, str) and requested in STATES:
                    state = requested
                await ws.send_json({"type": "state", "orb": state})
            elif not warned:
                LOG.info("Ignored unsupported socket event")
                warned = True
    except WebSocketDisconnect:
        return
    finally:
        await stop_output()
