"""Interactive server checks. Never overwrite the owner's reference or activate the mic."""
import argparse
from array import array
import base64
import io
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import wave

from websockets.sync.client import connect
from verify import get, require

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from app import voice


def audio_request(route, data, method="POST", origin="http://127.0.0.1:1420"):
    request = Request("http://127.0.0.1:8765/api/voice/" + route, data=data, method=method,
                      headers={"Content-Type": "application/octet-stream", "X-Rexy": "voice", "Origin": origin})
    with urlopen(request, timeout=55) as result:
        return json.load(result)


def guards():
    for origin, code in (("https://invalid.example", 403), ("http://127.0.0.1:1420", 422)):
        try:
            audio_request("reference", b"invalid", "PUT", origin)
        except HTTPError as exc:
            require(exc.code == code, "Unexpected WAV guard response")
        else:
            raise RuntimeError("Invalid upload accepted")
    with patch.dict(os.environ, VOICE_SAMPLE_PATH="../reference.wav"):
        try:
            voice.safe_path()
        except ValueError:
            pass
        else:
            raise RuntimeError("Reference path outside voice folder accepted")
    print("PASS  Origin, WAV and reference path guards")


def read_pcm(raw):
    with wave.open(io.BytesIO(raw)) as f:
        require(f.getnchannels() == 1 and f.getsampwidth() == 2, "Unexpected WAV format")
        rate = f.getframerate()
        samples = array("h", f.readframes(f.getnframes()))
        require(samples and max(samples) > 100, "Silent audio")
        return array("h", (samples[int(i * rate / 16000)] for i in range(len(samples) * 16000 // rate))).tobytes()


def check(strict):
    info = get("/api/voice")
    print("INPUT ", info["stt"] or "browser opt-in")
    print("OUTPUT", ", ".join(info["providers"]))
    guards()
    local = "piper" in info["providers"]
    with connect("ws://127.0.0.1:8765/ws?user_id=1", origin="http://127.0.0.1:1420",
                 proxy=None, max_size=8_000_000, close_timeout=3) as ws:
        def read():
            return json.loads(ws.recv(timeout=55))

        def send(**data):
            ws.send(json.dumps(data))

        require(read() == {"type": "state", "orb": "idle"}, "Missing hello")
        send(type="state", orb="listening")
        require(read()["orb"] == "listening", "Listening state")
        send(type="voice_options", provider="browser", id=1)
        text = "Good morning, this is a test of the microphone."
        send(type="user_message", mode="voice", text=text)
        frames = []
        while True:
            event = read()
            if event["type"] == "voice_end":
                reply = "".join(x["text"] for x in frames if x["type"] == "token")
                require(reply and event["browser"] == list(voice.sentences(reply)), "Browser output mismatch")
                break
            frames.append(event)
        require([x["orb"] for x in frames if x["type"] == "state"] == ["routing", "thinking", "speaking"], "Orb states")
        require(any(x["type"] == "routing" for x in frames), "Missing routing")
        require([x["text"] for x in frames if x["type"] == "message" and x["final"]] == [reply], "Final reply")
        print("PASS  Voice states, tokens, final reply and browser fallback")
        send(type="voice_options", provider="piper" if local else "browser", id=2)
        start = time.monotonic()
        send(type="voice_preview")
        chunks = []
        first = None
        while True:
            event = read()
            if event["type"] == "voice_end":
                if local:
                    require(len(chunks) == 2, "Expected two Piper preview chunks")
                else:
                    require(" ".join(event["browser"]) == voice.PREVIEW, "Preview text mismatch")
                break
            if event["type"] == "tts_chunk":
                if first is None:
                    first = round(1000 * (time.monotonic() - start))
                require(event["seq"] == len(chunks)+1 and event["mime"] == "audio/wav", "Chunk order")
                chunks.append(read_pcm(base64.b64decode(event["audio_b64"], validate=True)))
        print("PASS  Preview transport")
        send(type="voice_options", provider="piper" if local else "browser", id=3)
        send(type="voice_preview")
        require(read()["type"] == "voice_start", "Missing turn")
        send(type="interrupt")
        while read().get("orb") != "idle":
            pass
        send(type="ping")
        require(read() == {"type": "pong"}, "Stale audio after interrupt")
        print("PASS  Interrupt and ping")
        if local:
            print(f"Piper first WebSocket audio chunk: {first} ms")
            require(first <= 2000, "Piper first chunk exceeded 2000 ms. Check CPU load and repeat.")
        if local and info["stt"]:
            heard = audio_request("stt", b"".join(chunks))["text"].lower()
            require("here" in heard or "hello" in heard, "Whisper did not recognize the synthesized preview")
            print("PASS  Piper WAV to local Whisper")
        elif strict:
            raise RuntimeError("Install Piper and Whisper with scripts/setup_voice.py tiny piper first.")
        else:
            print("SKIP  Local round trip requires Piper and Whisper")
    print("VOICE CHECKS OK - complete device tests in docs/VOICE.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-local", action="store_true")
    try:
        check(parser.parse_args().require_local)
    except Exception as exc:
        sys.exit(f"FAIL  {exc}")
