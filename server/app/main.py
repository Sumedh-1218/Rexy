"""Local-only health and transport. Voice uses local workers."""
import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import voice, instant, metrics
from .decide.partials import Partials
from fastapi import Query
from .models.router import NOTICES, MODES
from .db import postgres_ready
from .db.config import storage_url
from .memory.store import Store
from .orchestrator import api
from .orchestrator.core import Core, AGENTS

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
load_dotenv(ROOT / ".env.example")
ORIGINS = ["http://127.0.0.1:1420", "http://localhost:1420",
           "http://tauri.localhost", "https://tauri.localhost", "tauri://localhost"]
STATES = {"idle", "listening", "routing", "thinking", "speaking", "permission_gate", "offline"}
LOG = logging.getLogger("uvicorn.error")


def local_url(key):
    url = storage_url(os.environ) if key == "DATABASE_URL" else os.environ[key]
    if urlparse(url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local endpoint expected")
    return url


def redis_ready():
    with Redis.from_url(local_url("REDIS_URL"), socket_connect_timeout=1, socket_timeout=1) as client:
        return client.ping()


async def probe(fn):
    try:
        return bool(await asyncio.to_thread(fn))
    except Exception as error:
        # Only log the error class on an availability change. DSNs can contain secrets.
        return type(error).__name__


async def monitor(app):
    previous = {}
    while True:
        pg, redis = await asyncio.gather(
            probe(lambda: postgres_ready(local_url("DATABASE_URL"))),
            probe(redis_ready))
        for name, result in (("postgres", pg), ("redis", redis)):
            if previous.get(name) != result:
                LOG.info("%s %s", name, "ready" if result is True else result)
                previous[name] = result
            app.state.stores[name] = "ok" if result is True else "unavailable"
        await asyncio.sleep(5)


async def expire_reviews(core):
    while True:
        try:
            await core.gate.expire()
        except Exception as exc:
            LOG.warning("Approval storage unavailable (%s)",type(exc).__name__)
        await asyncio.sleep(.25)


@asynccontextmanager
async def lifespan(app):
    app.state.stores = {"postgres": "checking", "redis": "checking"}
    db, cache = local_url("DATABASE_URL"), local_url("REDIS_URL")
    app.state.core = Core(Store(db, cache, app.state.stores))
    pg, redis, _ = await asyncio.gather(probe(lambda: postgres_ready(db)), probe(redis_ready),
                                        asyncio.to_thread(app.state.core.encoder.load))
    app.state.stores.update(postgres="ok" if pg is True else "unavailable", redis="ok" if redis is True else "unavailable")
    core=app.state.core
    options=await api.access(core,core.store.options)
    core.router.setup(options)
    core.hub.load(options)
    timer=asyncio.create_task(expire_reviews(core))
    await core.router.check()
    watch=asyncio.create_task(core.router.monitor())
    task = asyncio.create_task(monitor(app))
    warm = asyncio.create_task(voice.warm())
    try:
        yield
    finally:
        timer.cancel()
        watch.cancel()
        task.cancel()
        warm.cancel()
        await asyncio.gather(timer, watch, task, warm, return_exceptions=True)
        await voice.shutdown()


app = FastAPI(title="Rexy", version="1.0.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["X-Rexy", "Content-Type"])
voice.routes(app, ORIGINS)
api.routes(app, ORIGINS)


@app.get("/api/metrics/recent")
async def recent_metrics(limit:int=Query(50,ge=1,le=500)):
    return await asyncio.to_thread(metrics.recent,limit)


@app.get("/health")
async def health():
    if all(status == "ok" for status in app.state.stores.values()):
        return {"status": "ok"}
    return {"status": "degraded", "services": app.state.stores.copy()}


@app.get("/health/providers")
async def providers():
    result=await asyncio.to_thread(app.state.core.router.status)
    from .tools.public import enabled
    return dict(**result,public_tools=enabled(dict(hub=app.state.core.hub)),agent_loop="llm_tools" if os.getenv("AGENT_LOOP_MODE","llm_tools")=="llm_tools" else "legacy",encoder=app.state.core.encoder.version,services=app.state.stores.copy())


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

    core = app.state.core
    cid = None
    reported=core.router.mode
    partials=Partials()
    clocks={}

    def finish_clock(uid):
        if uid in clocks:
            clock,timer=clocks.pop(uid)
            timer.cancel()
            clock.finish()

    async def announce(force=False):
        nonlocal reported
        mode=core.router.mode
        if force or reported!=mode:
            await ws.send_json(dict(type="mode_changed",mode=mode,requested=core.router.policy,
                                    message=NOTICES[mode],speak=reported!=mode))
            reported=mode

    async def respond(text, opts, spoken, manual, rid, preview, local_only,meta,draft):
        stream=None
        clock=metrics.Clock(meta.get("observation"))
        token=metrics.CURRENT.set(clock)
        uid=opts.get("id")
        tracked=spoken and type(uid)==int and opts.get("feedback") is True
        if tracked:
            finish_clock(uid)
            if len(clocks)>=8:
                finish_clock(next(iter(clocks)))
            clocks[uid]=(clock,asyncio.get_running_loop().call_later(180,finish_clock,uid))
        async def emit(**event):
            nonlocal cid
            if event["type"] == "conversation_created":
                cid = event["conversation_id"]
            if rid is not None:
                event["request_id"] = rid
            await ws.send_json(event)
            if stream and event["type"]=="token":
                stream.feed(event["text"])
        try:
            if spoken:
                await emit(type="voice_start", id=opts.get("id"))
            if not preview:
                source=meta.get("wake_state","push") if spoken else "text"
                if not core.local.is_addressed(text,source).addressed:
                    clock.update(error="unaddressed")
                    await emit(type="state",orb="idle")
                    await emit(type="voice_end",browser=[],provider="ignored")
                    return
                command=instant.parse(text)
                if command:
                    text=await instant.respond(core,command,emit,clock)
                    if command=="repeat":
                        opts={**opts,"muted":True}
                else:
                    if spoken and opts.get("client_stream") is True and opts.get("streaming") is True and not opts.get("muted"):
                        stream=voice.SentenceStream(ws,opts)
                    text=await core.turn(text,cid,manual,emit,local_only,mode=meta.get("decider"),draft=draft,wake_state=source)
                await announce()
            if stream:
                await stream.finish()
            elif spoken:
                await voice.reply(ws, text, opts, preview)
            else:
                await emit(type="state", orb="idle")
        except asyncio.CancelledError:
            clock.update(error="cancelled")
            raise
        except HTTPException as exc:
            clock.update(error="unavailable")
            await emit(type="error",code="action_blocked",message=exc.detail)
            await emit(type="state",orb="idle")
        except (WebSocketDisconnect, OSError):
            return
        except Exception as exc:
            clock.update(error="unavailable")
            LOG.warning("Turn unavailable (%s)", type(exc).__name__)
            await emit(type="error", code="turn_failed", message="Please retry the last request.")
            await emit(type="state", orb="idle")

        finally:
            if stream:
                await stream.close()
            metrics.CURRENT.reset(token)
            if not tracked:
                clock.finish()
            elif clock.data["error"] in ("unaddressed","unavailable","cancelled"):
                finish_clock(uid)

    async def stop_output():
        nonlocal output
        if output:
            output.cancel()
            await asyncio.gather(output, return_exceptions=True)
            output = None

    notifications=asyncio.Queue(maxsize=128)
    decisions=set()
    async def deliver(entry):
        request=entry.pop("request",None)
        await ws.send_json(dict(type="audit",entry=entry))
        if request:
            await ws.send_json(request)
        elif entry["approval_status"]!="pending":
            await ws.send_json(dict(type="message",final=True,action_result=True,agent=entry["agent"],
                 text=entry["output"],cards=[],citations=[],approval_id=entry["approval_id"]))
            if entry["approval_status"] in ("failed","unknown"):
                await ws.send_json(dict(type="error",code="execution_failed",message=entry["output"]))

    async def pump():
        while True:
            event=await notifications.get()
            if event["type"]=="audit":
                await deliver(dict(event["entry"]))
            else:
                await ws.send_json(event)

    async def decide(msg):
        try:
            uid=msg.get("approval_id")
            if type(uid) is not int:
                raise HTTPException(422,"Check the approval ID.")
            entry=await core.gate.decide(uid,msg,notifications)
            await deliver(entry)
        except (WebSocketDisconnect,OSError,RuntimeError):
            return
        except Exception as exc:
            detail=exc.detail if isinstance(exc,HTTPException) else "Review unavailable. Refresh before retrying."
            if ws.client_state.name=="CONNECTED":
                await ws.send_json(dict(type="error",code="review_failed",message=detail,approval_id=msg.get("approval_id")))

    async def halt():
        nonlocal options
        options={}
        partials.draft=None
        for job in list(core.vision_jobs):
            job.cancel()
        for job in list(core.outputs):
            job.cancel()
        core.gate.notify(dict(type="stopped"),notifications)
        try:
            await asyncio.gather(stop_output(),core.gate.expire(True))
        except Exception:
            await ws.send_json(dict(type="error",code="stop_storage",message="Stopped. Check audit after storage reconnects."))
        await ws.send_json(dict(type="state",orb="idle",stopped=True))

    pump_task=asyncio.create_task(pump())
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
                await announce()
            elif kind == "echo" or kind is None:
                await ws.send_text(raw)
            elif kind=="transcript":
                part=await partials.observe(msg,cid,core.gate.epoch)
                if part:
                    await ws.send_json(part)
            elif kind=="voice_feedback":
                uid=msg.get("id")
                event=msg.get("event")
                if type(uid)==int and uid in clocks:
                    clock=clocks[uid][0]
                    clock.feedback(event,msg.get("ms"))
                    if event in ("end","barge_in","cancelled"):
                        if event=="cancelled":
                            clock.update(error="cancelled")
                        finish_clock(uid)
                elif event in ("suspended","audio_drop"):
                    warning=metrics.Clock()
                    warning.feedback(event)
                    warning.finish()
            elif kind == "voice_options":
                options = msg
            elif kind == "set_mode":
                if msg.get("mode") in MODES:
                    await api.configure(core,"mode",msg["mode"])
                    await announce(True)
                else:
                    await ws.send_json(dict(type="error",code="invalid_mode",message="Select Auto, Online or Offline."))
            elif kind=="watch_actions":
                core.gate.listeners.add(notifications)
                await ws.send_json(dict(type="pending",items=core.gate.pending()))
            elif kind=="approval":
                if len(decisions)<4:
                    job=asyncio.create_task(decide(msg))
                    decisions.add(job)
                    job.add_done_callback(decisions.discard)
            elif ((kind=="interrupt" and msg.get("cancel_pending") is True) or
                  (kind=="user_message" and instant.parse(msg.get("text"))=="stop" and
                   core.local.is_addressed(msg["text"],msg.get("wake_state","text")).addressed)):
                await halt()
                if kind=="user_message":
                    clock=metrics.Clock(msg.get("observation"))
                    async def stopped(**event):
                        await ws.send_json(dict(**event,request_id=msg.get("request_id")))
                    await instant.respond(core,"stop",stopped,clock)
                    if msg.get("mode")=="voice":
                        await ws.send_json(dict(type="voice_end",browser=[],provider="stopped"))
                    await stopped(type="state",orb="idle")
                    clock.finish()
            elif kind == "new_conversation":
                await stop_output()
                options = {}
                cid = await api.access(core, core.store.conversation)
                await ws.send_json(dict(type="conversation_created", conversation_id=cid))
            elif kind in ("voice_preview", "mode_notice", "read_aloud", "user_message", "screen_capture"):
                preview = kind in ("voice_preview","mode_notice","read_aloud")
                text = voice.PREVIEW if kind=="voice_preview" else msg.get("text")
                if kind=="mode_notice":
                    text=NOTICES[core.router.mode]
                rid = msg.get("request_id")
                if type(rid) is not int:
                    rid = None
                manual = msg.get("agent")
                if kind == "screen_capture":
                    text, manual = "Screen access", "vision"
                if not isinstance(manual, str) or manual not in AGENTS:
                    manual = None
                if not isinstance(text, str) or not text.strip() or len(text) > 1000 or "\0" in text:
                    await ws.send_json(dict(type="error", code="invalid_text", message="Check text length", request_id=rid))
                    continue
                await stop_output()
                supplied = msg.get("conversation_id")
                if type(supplied) is int and -2147483648 < supplied < 2147483648:
                    cid = supplied
                spoken = preview or msg.get("mode") == "voice"
                draft=partials.draft if spoken and not preview else None
                partials.draft=None
                output = asyncio.create_task(respond(text.strip(), options, spoken, manual, rid, preview,
                                                      msg.get("local_only") is True,msg,draft))
                core.outputs.add(output)
                output.add_done_callback(core.outputs.discard)
                options = {}
            elif kind in ("state", "interrupt"):
                if kind == "interrupt":
                    partials.draft=None
                    options = {}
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
        for uid in list(clocks):
            finish_clock(uid)
        core.gate.listeners.discard(notifications)
        pump_task.cancel()
        await stop_output()
        await asyncio.gather(pump_task,*decisions,return_exceptions=True)
