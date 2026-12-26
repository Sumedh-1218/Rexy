"""Local voice transport. Each optional model runs outside the API environment."""
import asyncio
import base64
import io
import json
import logging
import os
from pathlib import Path
import re
import struct
import tempfile
import textwrap
import wave

from fastapi import HTTPException, Request
from .models import ROOT, installed, interpreter

LOG = logging.getLogger("uvicorn.error")
PREVIEW = "Hello, I am Rexy. I am here for you."
PROVIDERS = ("f5tts", "kokoro", "piper", "browser")
SAMPLE = ROOT / "assets" / "voice" / "reference.wav"
LIMIT = 1_500_000


def safe_path():
    path = ROOT / os.getenv("VOICE_SAMPLE_PATH", "assets/voice/reference.wav")
    if path != SAMPLE or path.resolve() != SAMPLE or path.is_symlink():
        raise ValueError("Only assets/voice/reference.wav is allowed")
    return path


def validate(raw):
    try:
        with wave.open(io.BytesIO(raw)) as f:
            rate, frames = f.getframerate(), f.getnframes()
            if (f.getnchannels() != 1 or f.getsampwidth() != 2 or not 16000 <= rate <= 24000
                    or not 3 * rate <= frames <= 30 * rate or f.getcomptype() != "NONE"):
                raise ValueError
            pcm = f.readframes(frames)
            if len(pcm) != 2 * frames or not any(pcm):
                raise ValueError
    except (EOFError, wave.Error, ValueError, struct.error, OverflowError):
        raise ValueError("Choose a non-silent mono 16-bit PCM WAV, 16–24 kHz, 3–30 seconds.") from None
    # Strip metadata and any trailing data before saving or using the sample.
    clean = io.BytesIO()
    with wave.open(clean, "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(pcm)
    return clean.getvalue()


def reference():
    try:
        path = safe_path()
        if path.is_file() and path.stat().st_size <= LIMIT:
            return validate(path.read_bytes())
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def stt():
    choices = [os.getenv("STT_MODEL"), "base", "tiny", "small"]
    return next((m for m in choices if m in ("base", "tiny", "small") and installed(m)), None)


def status():
    return {"stt": stt(), "providers": [p for p in PROVIDERS if installed(p)] + ["browser"],
            "preferred": os.getenv("TTS_PROVIDER", "auto"), "reference": bool(reference()),
            "browserInput": os.getenv("LOCAL_ONLY", "").lower() != "true" and os.getenv("REXY_MODE") != "offline",
            "wake": os.getenv("WAKE_ENGINE") != "push_to_talk"}


class Worker:
    def __init__(self, name):
        self.name = name
        self.process = None
        self.lock = asyncio.Lock()

    async def close(self):
        p, self.process = self.process, None
        if p and p.returncode is None:
            try:
                p.kill()
            except ProcessLookupError:
                pass
            await p.wait()

    async def call(self, **data):
        async with self.lock:
            try:
                async with asyncio.timeout(150 if self.name == "f5tts" else 45):
                    if self.process is None or self.process.returncode is not None:
                        self.process = await asyncio.create_subprocess_exec(
                            str(interpreter(self.name)), "-I", str(Path(__file__).with_name("worker.py")), self.name,
                            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.DEVNULL, limit=8_000_000)
                    p = self.process
                    p.stdin.write(json.dumps(data).encode() + b"\n")
                    await p.stdin.drain()
                    while line := await p.stdout.readline():
                        if line.startswith(b"{"):
                            result = json.loads(line)
                            if "error" in result:
                                raise RuntimeError(result["error"])
                            return result["value"]
                    raise RuntimeError("Worker exited")
            except (Exception, asyncio.CancelledError):
                await self.close()
                raise


workers = {}


def worker(name):
    return workers.setdefault(name, Worker(name))


async def warm():
    for name in (stt(), "piper"):
        if name and installed(name):
            try:
                await worker(name).call()
            except Exception as e:
                LOG.warning("%s unavailable (%s)", name, type(e).__name__)


async def shutdown():
    await asyncio.gather(*(w.close() for w in workers.values()))


def routes(app, origins):
    async def body(request, limit):
        if request.headers.get("origin") not in [None, *origins] or request.headers.get("x-rexy") != "voice":
            raise HTTPException(403, "Local voice client required")
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > limit:
                raise HTTPException(413, "Recording too large")
            data.extend(chunk)
        return bytes(data)

    @app.get("/api/voice")
    async def capabilities():
        return status()

    @app.put("/api/voice/reference")
    async def upload(request: Request):
        raw = await body(request, LIMIT)
        try:
            clean = validate(raw)
            path = safe_path()
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                    tmp = Path(f.name)
                    f.write(clean)
                tmp.replace(path)
            finally:
                if tmp:
                    tmp.unlink(missing_ok=True)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        except OSError:
            raise HTTPException(409, "Cannot save reference.wav. Check folder permissions.") from None
        return status()

    @app.post("/api/voice/stt")
    async def transcribe(request: Request, language: str = "en"):
        pcm = await body(request, 32_000 * 21)
        if len(pcm) < 3200 or len(pcm) % 2 or language not in ("en", "hi", "mr"):
            raise HTTPException(422, "Expected mono 16 kHz PCM and a supported language")
        name = stt()
        if name:
            try:
                text = await worker(name).call(pcm=base64.b64encode(pcm).decode(), language=language)
                return {"text": text}
            except Exception as exc:
                LOG.warning("STT unavailable (%s)", type(exc).__name__)
        raise HTTPException(503, "Local STT unavailable. Run setup_voice.py or choose browser input.")


def sentences(text):
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        yield from textwrap.wrap(sentence, width=145)


async def reply(ws, text, options, preview):
    send = ws.send_json
    await send({"type": "state", "orb": "thinking"})
    if not preview:
        for token in re.findall(r"\S+\s*", text):
            await send({"type": "token", "text": token})
            await asyncio.sleep(0)
        await send({"type": "message", "final": True, "agent": "echo", "text": text,
                    "cards": [], "citations": [], "trace_id": 0})
    preferred = options.get("provider", "auto")
    if preferred == "auto":
        preferred = os.getenv("TTS_PROVIDER", "auto")
    raw_rate = options.get("rate", 1)
    rate = min(1.3, max(.75, raw_rate)) if isinstance(raw_rate, (int, float)) else 1
    sample = reference() if preferred in ("auto", "f5tts") else None
    script = options.get("script")
    script = script.strip()[:600] if isinstance(script, str) else ""
    choices = list(PROVIDERS[PROVIDERS.index(preferred):] if preferred in PROVIDERS else PROVIDERS)
    parts = list(sentences(text))
    seq = 0
    for provider in choices:
        if provider != "browser" and not installed(provider):
            continue
        if provider == "f5tts" and not sample:
            continue
        try:
            extra = {}
            if provider == "f5tts":
                ref = base64.b64encode(sample).decode()
                if not script and stt():
                    script = await worker(stt()).call(reference=ref, language="en")
                if not script:
                    raise ValueError("Missing reference transcript")
                extra = dict(reference=ref, script=script)
            fallback = (preferred not in ("auto", provider) or
                        (preferred == "auto" and sample and provider != "f5tts"))
            if provider == "browser":
                audio = None
            else:
                audio = await worker(provider).call(text=parts[0], rate=rate, **extra)
            notice = ("Using default voice · " if fallback else "Voice · ") + provider
            await send({"type": "mode_changed", "mode": "local", "message": notice})
            LOG.info("Voice output %s", provider)
            await send({"type": "state", "orb": "speaking"})
            if audio is not None:
                while parts:
                    seq += 1
                    await send({"type": "tts_chunk", "audio_b64": audio, "mime": "audio/wav", "seq": seq})
                    parts.pop(0)
                    if parts:
                        audio = await worker(provider).call(text=parts[0], rate=rate, **extra)
            await send({"type": "voice_end", "browser": parts, "provider": provider})
            return
        except (RuntimeError, OSError, ValueError, NotImplementedError) as exc:
            LOG.warning("%s synthesis failed (%s)", provider, type(exc).__name__)
            await send({"type": "error", "code": "provider_unavailable", "message": "Using default voice"})
