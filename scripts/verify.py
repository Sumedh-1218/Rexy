"""The same checks, messages and exit codes for both Windows shells."""
import argparse
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]
FILES = """
.env.example docker-compose.yml PLAN.md README.md docs/ASSUMPTIONS.md docs/SOURCES.md docs/BUILD_LOG.md
scripts/verify_step0_1.ps1 scripts/verify_step0_1.sh server/run.py server/requirements.txt
server/app/main.py server/app/db/__init__.py server/app/db/migrations/0001_init.sql
client/package.json client/package-lock.json client/tsconfig.json client/vite.config.ts
client/index.html client/src/main.tsx client/src/App.tsx client/src/theme.css client/src/styles.css
client/src/components/Orb.tsx client/src/components/liquid.ts client/src/components/AgentRail.tsx
client/src/components/ChatStream.tsx client/src/pages/Workspace.tsx client/src/pages/Panels.tsx
client/src-tauri/Cargo.toml client/src-tauri/build.rs client/src-tauri/tauri.conf.json
client/src-tauri/src/main.rs client/src-tauri/icons/icon.ico client/src-tauri/icons/icon.png
""".split()


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def get(path):
    conn = HTTPConnection("127.0.0.1", 8765, timeout=4)
    try:
        conn.request("GET", path)
        res = conn.getresponse()
        require(res.status == 200, f"{path} returned HTTP {res.status}")
        return json.loads(res.read())
    finally:
        conn.close()


def transport():
    with connect("ws://127.0.0.1:8765/ws?user_id=1", origin="http://127.0.0.1:1420",
                 open_timeout=4, close_timeout=2, proxy=None) as ws:
        def expect(expected):
            require(json.loads(ws.recv(timeout=4)) == expected, f"Unexpected {expected['type']} response")
        expect({"type": "state", "orb": "idle"})
        ws.send('{"type":"unknown"}')
        ws.send('{"type":"ping"}')
        expect({"type": "pong"})
        payload = {"type": "echo", "text": "Hello Rexy 123"}
        ws.send(json.dumps(payload))
        expect(payload)
        for state in ["listening", "routing", "thinking", "speaking", "permission_gate", "offline"]:
            frame = {"type": "state", "orb": state}
            ws.send(json.dumps(frame))
            expect(frame)
        ws.send('{"type":"interrupt"}')
        expect({"type": "state", "orb": "idle"})


def verify(allow_degraded):
    for path in FILES + [f"server/app/db/seed/{table}_sample.csv" for table in
                         ("finance", "health", "tasks", "contacts", "meetings", "journal")]:
        f = ROOT / path
        require(f.is_file() and f.stat().st_size, f"Missing or empty file {path}")
    for path in ["knowledge", "assets/voice"]:
        require((ROOT / path).is_dir(), f"Missing directory {path}")
    print("PASS  Project files", flush=True)

    for attempt in range(16):
        try:
            health = get("/health")
        except OSError:
            if attempt == 15:
                raise RuntimeError("Start server/run.py in a separate window on 127.0.0.1:8765.")
        else:
            if health == {"status": "ok"} or (allow_degraded and attempt >= 1):
                break
        time.sleep(1)
    ready = health == {"status": "ok"}
    require(ready or health.get("status") == "degraded", "Unexpected health response")
    print("PASS  GET /health (ok)" if ready else "WARN  GET /health (degraded)")
    providers = get("/health/providers")
    require(all(isinstance(providers.get(key), list) for key in ["online", "offline"])
            and providers.get("active") in {"local", "online", "offline"}, "Invalid providers summary")
    print("PASS  GET /health/providers")
    stores = providers.get("services", {})
    ready = ready and all(stores.get(k) == "ok" for k in ("postgres", "redis"))
    print("PASS  PostgreSQL + pgvector and Redis" if ready else "WARN  Storage unavailable")
    transport()
    print("PASS  WebSocket echo, ping/pong, states and interrupt", flush=True)

    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    require(npm, "Install Node.js LTS and reopen the terminal.")
    result = subprocess.run([npm, "run", "build"], cwd=ROOT / "client",
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    if result.returncode:
        print(result.stdout.decode("utf8", errors="replace"))
        raise RuntimeError("Client build failed. Run npm ci in client and try again.")
    require((ROOT / "client/dist/index.html").is_file(), "Missing client build")
    print("PASS  TypeScript and Vite production build")
    if not ready:
        print("STEP 0 INCOMPLETE - start Docker services and verify again")
    else:
        print("STEP 0 OK")
    print("STEP 1 BUILD OK - check orb and themes in the app")
    return 0 if ready or allow_degraded else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-degraded", action="store_true")
    try:
        sys.exit(verify(parser.parse_args().allow_degraded))
    except Exception as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        sys.exit(1)
