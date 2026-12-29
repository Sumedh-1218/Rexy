"""Self-contained local protocol fixture, then non-mutating checks of the running owner app."""
import argparse
import asyncio
import json
import os
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from websockets.sync.client import connect
from verify import get, require

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
from app.models import router, offline


class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def respond(self,data,status=200):
        raw=json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        require(self.path=="/api/tags" and "Authorization" not in self.headers,"Wrong tag request")
        self.respond({"models":self.server.tags})

    def do_POST(self):
        require(self.path=="/api/chat" and "Authorization" not in self.headers,"Wrong chat request")
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        require(body["stream"] is False and body["options"]["num_predict"]<=320,"Unbounded chat")
        self.server.chats.append(body["model"])
        self.respond({"message":{"role":"assistant","content":"Rexy ready."},"eval_count":4},self.server.code)


async def simulation(folder,host):
    hardware=dict(ram_gib=8,vram_gib=None,gpu="")
    require(offline.recommendations(hardware)[0]=="gemma3:1b","Small model recommendation")
    require(offline.recommendations(dict(ram_gib=16,vram_gib=8))[0]=="gemma3:4b","GPU recommendation")
    require(offline.recommendations(dict(ram_gib=4,vram_gib=None))[0]=="qwen2.5:0.5b","Low RAM")
    for bad in ("https://example.invalid","http://192.0.2.1:11434","http://name:pass@localhost"):
        with patch.dict(os.environ,OLLAMA_HOST=bad):
            try:
                router.local()
            except ValueError:
                continue
            raise RuntimeError("Nonlocal or credentialed host allowed")
    env={p.upper()+"_API_KEY":"" for p in router.HOSTS}
    env.update(REXY_MODE="auto",LOCAL_ONLY="false",OLLAMA_HOST="http://127.0.0.1:"+str(host.server_port),
               OLLAMA_MODEL="gemma3:2b",RATE_LIMIT_PER_MIN_PER_AGENT="30",DAILY_TOKEN_CAP="100000")
    host.tags=[dict(name="gemma3:1b",size=806000000),dict(name="llama3.2:1b"),
               dict(name="fake:cloud"),dict(name="fake:latest",remote_host="example.invalid"),
               dict(name="fake2:latest",remote_model="a"),dict(name="nomic-embed-text:latest")]
    host.chats=[]
    host.code=200
    with patch.dict(os.environ,env):
        r=router.ModelRouter(folder/"budget.json")
        r.log_path=folder/"SOURCES.md"
        r.log_path.write_text("keep this\n")
        r.hardware=hardware
        await r.check()
        require(r.mode=="local" and r.models["ollama"]=="gemma3:1b","Automatic choice")
        require(r.ready=={"gemma3:1b","llama3.2:1b"},"Unsafe chat candidate")
        require((await r.test_local())["ok"] and host.chats==["gemma3:1b"],"Loopback chat")
        log=r.log_path.read_text()
        require(log.startswith("keep this") and log.count("Selected gemma3:1b")==1,"Source log")
        r.setup({"ollama_model":"llama3.2:1b"})
        await r.check()
        require(r.models["ollama"]=="llama3.2:1b","Saved selection")
        print("PASS  Hardware tiers, loopback tags, model selection, fixed prompt and source log")
        real=router.request
        probes=[]
        status=200
        def fake(provider,path,body=None,probe=False):
            if provider=="ollama":
                return real(provider,path,body,probe)
            require(provider=="openrouter" and path=="/api/v1/key" and probe,"Unexpected provider call")
            probes.append(status)
            return status,{}
        with patch.object(router,"request",side_effect=fake):
            r.configured=["openrouter"]
            r.models["openrouter"]="openrouter/free"
            await r.check()
            require(r.mode=="online","Automatic online mode")
            require((await r.test_local())["ok"] and probes==[200],"Test used online provider")
            status=401
            await r.check()
            require(r.mode=="local" and not r.chain,"Unavailable provider")
            require(await r.complete("research","Rexy","example")=="Rexy ready.","Automatic local answer")
            status=200
            await r.check()
            require(r.mode=="online","Automatic recovery")
            r.policy="offline"
            await r.check()
            require(r.mode=="offline" and probes==[200,401,200],"Offline contacted online provider")
            r.policy="online"
            r.private=True
            await r.check()
            require(r.mode=="offline" and len(probes)==3,"Privacy override")
            host.code=500
            require(not (await r.test_local())["ok"] and r.status()["offline"]==["rules"],"Failed generation")
            host.tags=[]
            await r.check()
            require(r.service=="running" and not r.ready,"Empty installation")
            with patch.object(router,"request",side_effect=ConnectionRefusedError):
                await r.check()
                require(not r.local_status()["running"] and not await r.complete("coding","a","b"),"Missing Ollama")
        ticks=[]
        def probe(p,path,body=None,probe=False):
            require(p=="ollama" and probe,"Unexpected remote check")
            return 200,dict(models=[] if len(ticks)==1 else [dict(name="gemma3:1b")])
        async def sleep(seconds):
            require(58<=seconds<=60,"Unexpected monitor interval")
            ticks.append(r.models["ollama"])
            if len(ticks)==3:
                raise asyncio.CancelledError
        with patch.object(router,"request",side_effect=probe),patch.object(asyncio,"sleep",sleep):
            try:
                await r.monitor()
            except asyncio.CancelledError:
                pass
        require(ticks==["","","gemma3:1b"],"Monitor recovery")
        print("PASS  Simulated 60-second monitor and model recovery")
        print("PASS  Simulated online -> local -> online, privacy override and template fallback")


def live(strict):
    require(get("/health")=={"status":"ok"},"Start PostgreSQL, Redis and FastAPI")
    p=get("/health/providers")
    o=p.get("ollama",{})
    require(o.get("interval_sec")==60 and p["active"] in ("online","offline","local"),"Restart the Step 10 server")
    require((p["active"]=="online")==bool(p["available"]),"Provider chain mismatch")
    if p["local_only"] or p["requested"]=="offline":
        require(p["active"]=="offline" and not p["available"],"Privacy policy mismatch")
    with connect("ws://127.0.0.1:8765/ws?user_id=1",proxy=None,open_timeout=5,close_timeout=2) as ws:
        require(json.loads(ws.recv(timeout=4))["type"]=="state","Missing WS state")
        ws.send('{"type":"ping"}')
        require(json.loads(ws.recv(timeout=4))["type"]=="pong","Missing pong")
    print("PASS  FastAPI, PostgreSQL, Redis, provider health and WebSocket ping")
    print("MODE ",p["active"].upper(),"| Ollama",o["state"],"|",o["selected"] or "templates")
    voice=get("/api/voice")
    print("VOICE",voice["stt"] or "Whisper unavailable","|",", ".join(voice["providers"]))
    if strict:
        conn=HTTPConnection("127.0.0.1",8765,timeout=95)
        try:
            conn.request("POST","/api/models/test-local",b"{}",{"X-Rexy":"core","Content-Type":"application/json"})
            result=json.loads(conn.getresponse().read())
            require(result.get("ok") and result.get("provider")=="ollama","Ollama did not answer. See Settings > Offline.")
        finally:
            conn.close()
        print("PASS  Installed Ollama model answered on loopback")
    else:
        print("INFO  Run with -RequireOllama for live local generation.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--require-ollama",action="store_true")
    parser.add_argument("--fixtures-only",action="store_true")
    args=parser.parse_args()
    try:
        with TemporaryDirectory() as folder, ThreadingHTTPServer(("127.0.0.1",0),Fixture) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                asyncio.run(simulation(Path(folder),server))
            finally:
                server.shutdown()
        if not args.fixtures_only:
            live(args.require_ollama)
    except (RuntimeError,OSError,KeyError) as exc:
        sys.exit("FAIL  "+str(exc))
