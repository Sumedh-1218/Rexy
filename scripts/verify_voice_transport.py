"""A synthetic in-process socket test, plus an optional live local audio measurement."""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import AsyncMock,patch
from verify import get,require
from verify_core import socket


def live():
    require(get("/health")["status"]=="ok","Start Docker storage and the Rexy server first")
    require(isinstance(get("/health/providers"),dict),"Model router status")
    require("stats" in get("/api/metrics/recent?limit=1"),"Updated metrics API")
    info=get("/api/voice")
    require("defaults" in info,"Restart FastAPI after merging the overlay")
    with socket() as ws:
        ws.send('{"type":"ping"}')
        require(json.loads(ws.recv(timeout=4))["type"]=="pong","WebSocket ping")
        print("PASS  Live health, WebSocket, voice and metrics endpoints")
        if "piper" not in info["providers"]:
            print("SKIP  Piper unavailable. Use Test TTS in Settings, then run report_metrics.py.")
            return
        ws.send('{"type":"voice_options","provider":"piper","streaming":true,"id":62}')
        start=time.perf_counter()
        ws.send('{"type":"voice_preview"}')
        first=None
        chunks=0
        while True:
            event=json.loads(ws.recv(timeout=55))
            if event["type"]=="tts_chunk":
                if first is None:
                    first=round(1000*(time.perf_counter()-start))
                chunks+=1
            if event["type"]=="voice_end":
                break
        require(chunks>=2 and first is not None,"Piper preview did not stream both sentences")
        print(f"First local TTS chunk {first} ms (server to socket, excludes speaker playback)")
        require(first<=2000,"Local first chunk exceeded 2 seconds. Check load and retry.")


async def simulated():
    from test_accuracy_suite import fixture
    from app import metrics
    with patch("dotenv.load_dotenv"):
        from app.main import websocket,app
    from app import voice
    from starlette.requests import Request
    app.state.core=fixture()
    transcribe=next(r.endpoint for r in app.routes if r.path=="/api/voice/stt")
    async def pcm():
        return {"type":"http.request","body":bytes(6400),"more_body":False}
    def req():
        return Request({"type":"http","headers":[(b"x-rexy",b"voice")]},pcm)
    with patch.object(voice,"stt",return_value="tiny"),patch.object(voice,"worker") as model:
        model.return_value.call=AsyncMock(return_value=dict(text="Rexy",confidence=.93))
        first=await transcribe(req(),"en","faster_whisper",True)
        require(first["confidence"]==.93 and first["partial"] and not first["final"],"Partial STT")
        with patch.object(voice.loopback,"transcribe",return_value="Rexy stop") as local:
            final=await transcribe(req(),"en","whisper_local",False)
            local.assert_called_once_with(bytes(6400),"en",False)
            require(final["text"]=="Rexy stop" and final["final"],"Local STT")
    print("PASS  STT PCM endpoints and confidence with stubbed engines")
    outgoing=asyncio.Queue()
    incoming=asyncio.Queue()

    class Socket:
        headers={}
        async def accept(self):
            pass
        async def receive(self):
            return await incoming.get()
        async def send_json(self,e):
            await outgoing.put(e)

    def send(kind,**kw):
        incoming.put_nowait(dict(type="websocket.receive",text=json.dumps(dict(type=kind,**kw))))
    async def read(kind):
        while True:
            m=await asyncio.wait_for(outgoing.get(),2)
            require(m["type"]!="error","WebSocket error")
            if m["type"]==kind:
                return m
    worker=asyncio.create_task(websocket(Socket()))
    try:
        await read("state")
        for final in [False,False,True]:
            send("transcript",text="Rexy, explain my cashflow",turn=4,wake_state="wake",final=final)
            m=await read("transcript")
            require(m["partial"]!=final and m["addressed"],"Transcript state")
        require(m["early"] and not app.state.core.store.messages,"Speculative execution")
        send("voice_options",id=5,feedback=True,streaming=True,provider="browser")
        send("user_message",mode="voice",text="Rexy, explain my cashflow",request_id=9,wake_state="wake",
             observation=dict(elapsed=630,partial=205,endpoint=460))
        msg=await read("message")
        require(msg["grounded"] and msg["agent"]=="finance","Voice dispatch")
        require("early_plan" in app.state.core.store.runs[0]["trace_json"]["steps"],"Early draft not reused")
        require((await read("voice_end"))["browser"],"Browser fallback")
        send("voice_feedback",id=5,event="audio_start")
        send("voice_feedback",id=5,event="end")
        send("user_message",mode="voice",text="background conversation",wake_state="wake")
        require((await read("voice_end"))["provider"]=="ignored","Ambient speech routed")
        send("user_message",text="dark mode")
        request=await read("approval_request")
        await read("message")
        send("approval",approval_id=request["approval_id"],decision="approve")
        require((await read("audit"))["entry"]["approval_status"]=="approved","UI gate")
        await read("message")
        send("user_message",text="Draft a reply to email 1")
        await read("approval_request")
        await read("message")
        send("user_message",mode="voice",text="hey Rexy stop")
        await read("instant")
        require((await read("voice_end"))["provider"]=="stopped","Voice stop did not close the turn")
        require(not app.state.core.gate.pending(),"Kill switch")
        data=metrics.recent()
        require(data["stats"]["first_audio"]["n"]==1 and data["stats"]["stt_endpoint"]["p50"]==170,"Clock feedback")
        require("cashflow" not in metrics.PATH.read_text(),"Transcript reached metrics")
        print("PASS  WS partial before final, draft reuse, wake, UI approval, stop, feedback clocks")
    finally:
        await incoming.put({"type":"websocket.disconnect"})
        await worker


if __name__=="__main__":
    if "--live" in sys.argv:
        live()
    else:
        from test_accuracy_suite import metrics
        with tempfile.TemporaryDirectory() as folder,patch.object(metrics,"PATH",Path(folder)/"metrics.jsonl"):
            asyncio.run(simulated())
