"""Local release checks. Never print source lines, credentials or personal values."""
import asyncio
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from unittest.mock import patch
from verify import FILES, get, require, transport

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))


def scans():
    from dotenv import dotenv_values
    keys=("OPENROUTER_API_KEY","GEMINI_API_KEY","GROQ_API_KEY","GOOGLE_CLIENT_SECRET")
    sample=dotenv_values(ROOT/".env.example",interpolate=False)
    require(all(sample.get(k)=="" for k in (*keys,"GOOGLE_CLIENT_ID")),"Nonblank example credentials")
    require(sample.get("SERVER_HOST")=="127.0.0.1" and sample.get("PII_REDACTION")=="true","Unsafe defaults")
    rules=(ROOT/".gitignore").read_text().splitlines()
    require({".env","assets/voice/*","logs/"}.issubset(rules),"Missing ignore rules")
    runtime=dotenv_values(ROOT/".env",interpolate=False) if (ROOT/".env").exists() else {}
    secrets={v.encode() for k in keys for v in (os.getenv(k),runtime.get(k)) if v and len(v)>=8}
    suspect=re.compile(rb"(?:-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|(?:sk-or-v1-|sk-proj-|AIza|gsk_|ghp_|GOCSPX-|ya29\.)[a-zA-Z0-9_-]{18,}|(?:refresh_token|access_token|client_secret|api_key)[\"']?\s*[:=]\s*[\"']?[a-zA-Z0-9_-]{22,})",re.I)
    def inspect(stream):
        tail=b""
        while part:=stream.read(262144):
            block=tail+part
            require(not any(secret in block for secret in secrets) and not suspect.search(block),
                    "Potential secret detected. Inspect local logs and tracked files privately, remove the value and rotate the credential.")
            tail=block[-4096:]
    for folder,dirs,files in os.walk(ROOT):
        dirs[:]=[d for d in dirs if d not in (".git","node_modules","target",".venv","data","dist") and not (Path(folder)/d).is_symlink()]
        for name in files:
            p=Path(folder)/name
            if not p.is_symlink() and (p.suffix.lower()==".log" or "logs" in p.relative_to(ROOT).parts):
                with p.open("rb") as stream:
                    inspect(stream)
    if shutil.which("git") and subprocess.run(["git","rev-parse","--is-inside-work-tree"],cwd=ROOT,capture_output=True).returncode==0:
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=ROOT,stderr=subprocess.DEVNULL)
        require(not git("ls-files","-z","--",".env"),"Remove .env from the index")
        for name in git("ls-files","-z").decode().split("\0"):
            if not name:
                continue
            require(not (name.startswith("assets/voice/") and name!="assets/voice/README.md"),"Voice recording tracked")
            p=ROOT/name
            if p.is_file() and not p.is_symlink():
                with p.open("rb") as stream:
                    inspect(stream)
        objects=[item.split()[1] for item in git("ls-files","-s","-z").split(b"\0") if item and not item.startswith(b"160000")]
        import tempfile
        with tempfile.TemporaryFile() as input_ids:
            input_ids.write(b"\n".join(objects)+b"\n" if objects else b"")
            input_ids.seek(0)
            with subprocess.Popen(["git","cat-file","--batch"],cwd=ROOT,stdin=input_ids,stdout=subprocess.PIPE) as batch:
                inspect(batch.stdout)
                require(batch.wait()==0,"Could not inspect the Git index")
        require(subprocess.run(["git","check-ignore","-q",".env"],cwd=ROOT).returncode==0,"Git includes .env")
        require(subprocess.run(["git","check-ignore","-q","assets/voice/reference.wav"],cwd=ROOT).returncode==0,"Git includes audio")
        print("PASS  Tracked files and index scanned")
    else:
        require(not (ROOT/".git").exists(),"Cannot check the Git index. Install Git and retry.")
        print("SKIP  No Git worktree. Checked ignore rules and local logs.")
    print("PASS  Secret pattern scan and private paths")


def structure():
    files=FILES+"""Start-Rexy.cmd README.md BUILD_LOG.md PROGRESS.md docs/ASSUMPTIONS.md docs/BLOCKERS.md
        docs/BUILD_REPORT.md docs/SOURCES.md docs/CONFIGURATION.md docs/R0_R1.md
        scripts/build_desktop.ps1 scripts/verify_accuracy_voice.ps1 server/app/release.py
        client/src/pages/Onboarding.tsx client/src/pages/Permissions.tsx client/src/pages/Diagnostics.tsx
        client/src/pages/Briefing.tsx client/src/pages/Devices.tsx client/src/pages/Offline.tsx
        client/src/components/Molten.tsx client/src/components/Mascot.tsx server/app/models/offline.py
        server/app/orchestrator/planner.py server/app/metrics.py server/app/voice/loopback.py""".split()
    require(all((ROOT/f).is_file() and (ROOT/f).stat().st_size for f in files),"Incomplete overlay or missing baseline")
    def read(path):return (ROOT/path).read_text(encoding="utf8")
    for path,tokens in {
        "client/src/theme.css":["#030305","#FF9E2C","#FFB800","#FF6B00","#FFD580","#FFF6EA","#B8A99A","#FF4FD8"],
        "client/src/components/Orb.tsx":["Molten","audioAmplitude","prefers-reduced-motion"],
        "client/src/pages/Diagnostics.tsx":["Run Self-Check","Copy summary","Test TTS"],
        "client/src/pages/Devices.tsx":["getUserMedia","getDisplayMedia","requestPermission","createAnalyser"],
        "client/src/pages/Onboarding.tsx":["Approve name","Skip sample","Open workspace","Permissions"],
        "client/src/App.tsx":["DailyTrigger","Specialist","PermissionGate","Windows"],
        "docs/CONFIGURATION.md":["GOOGLE_REDIRECT_URI","OPENROUTER_API_KEY","ollama pull","reference.wav"]
    }.items():
        require(all(k in read(path) for k in tokens),"Incomplete "+path)
    cfg=json.loads(read("client/src-tauri/tauri.conf.json"))
    require(cfg["build"]["devUrl"]=="http://127.0.0.1:1420" and cfg["build"]["frontendDist"]=="../dist"
            and cfg["bundle"]["active"] and "nsis" in cfg["bundle"]["targets"],"Desktop configuration")
    print("PASS  Foundation, UI, Step 10, onboarding, diagnostics, docs and desktop settings")


async def fixtures():
    from test_accuracy_suite import fixture
    from app import release,voice,instant
    from types import SimpleNamespace
    c=fixture()
    c.router.disabled=[]
    with patch.object(voice,"reference",return_value=(None,None,"")),patch.object(voice,"stt",return_value=None):
        status=release.diagnostics(SimpleNamespace(state=SimpleNamespace(core=c,stores=c.store.status)))
    require(not any(status["keys"].values()) and not status["google"]["configured"],"Blank-key behavior")
    result=await release.briefing(c,True)
    require(result["mail"]["urgent"]==2 and result["cash"]["net"]==7250 and result["health"]["steps"]==6300,
            "Briefing evidence")
    c.hub.revoked.add("read")
    require((await release.briefing(c,True))["mail"] is None,"Revoked service read")
    require(instant.parse("Rexy, show my daily briefing")=="briefing","Briefing command")
    from app.main import app
    app.state.core=c
    handlers={r.path:r.endpoint for r in app.routes if getattr(r,"methods",None) and "POST" in r.methods}
    version=release.owner(c.store,None)["version"]
    q=await handlers["/api/setup/profile"]({"name":"Example User","version":version})
    require(not c.store.facts and q["preview"]["key"]=="name","Ungated profile")
    await c.gate.decide(q["approval_id"],dict(decision="approve",revision=q["revision"],payload_hash=q["payload_hash"],expected=q["preview"]))
    require(release.owner(c.store,None)["name"]=="Example User","Profile save")
    print("PASS  Blank keys, gated profile, mock briefing, permission revocation")
    messages=[]
    first=asyncio.Event()
    class Speaker:
        async def send_json(self,event):
            messages.append(event)
            if event["type"]=="voice_sentence":
                first.set()
    output=voice.SentenceStream(Speaker(),{"provider":"browser","streaming":True})
    try:
        output.feed("Hello, ")
        output.feed("Sumedh. ")
        await asyncio.wait_for(first.wait(),2)
        output.feed("Ready.")
        await output.finish()
    finally:
        await output.close()
    require([m["text"] for m in messages if m["type"]=="voice_sentence"]==["Hello, Sumedh.","Ready."]
            and messages[-1]["type"]=="voice_end","Streaming order")
    print("PASS  First sentence reaches browser before final token")


def live():
    transport()
    require(get("/health")=={"status":"ok"},"Storage health")
    info=get("/health/providers")
    report=get("/api/diagnostics")
    require(report["version"]=="1.0.0" and report["mode"] in ("online","offline","local"),"Old API detected")
    require(set(info["keys"])=={"openrouter","gemini","groq"} and all(type(v)==bool for v in info["keys"].values()),"Key presence flags")
    require(set(report["google"]["scopes"])=={"read","send","calendar_read","calendar_write"},"Google scope flags")
    require("first_audio" in report["stats"] and "barge_in" in report["stats"],"Voice metrics")
    require("notifications" in get("/api/permissions")["permissions"],"Device settings")
    print("PASS  Live HTTP, WebSocket, provider flags, permissions and diagnostics")


if __name__=="__main__":
    scans()
    if "--live" in sys.argv:live()
    else:
        structure()
        asyncio.run(fixtures())
