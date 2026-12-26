# Rexy for Windows | Steps 0 through 3

This is the merged Windows project. The voice ZIP is an incremental update for the complete 0–1 Python 3.13 release. Keep the existing server, client, launcher, lockfile and installation.

**Start with [Voice setup and checks](docs/VOICE.md)** for offline speech, browser opt-in, reference upload and verification. Use the steps below for the underlying shell and storage.

## Quick start

1. Keep your installed Python 3.13.14 and Node.js LTS with npm. The launcher looks for the working `python` command first. No separate `py` launcher is required.
2. Close earlier Rexy windows. Back up any source files you edited. Extract all contents directly into `D:\Sumedh\Rexy`. Allow the new release to replace the previous supplied files. Your .env, REXY_MASTER.md and database volume are outside the ZIP. Do not run from the ZIP preview.
3. Double-click `Start-Rexy.cmd`. It creates server\.venv if needed, installs the Python requirements and runs npm ci when needed. The first launch refreshes generated client/node_modules from the original lockfile. Keep this window open. No global Python or npm packages are installed.
4. Go to [Rexy](http://127.0.0.1:1420/) if the browser did not open automatically. In Full Chat send `Hello Rexy`. You should see `Rexy · Echo` and the same text. In Orb Focus select the sun or moon to switch the visual theme.
5. To enable storage, open Docker Desktop in Linux container mode, wait for its engine, then double-click `Start-Storage.cmd`. It starts PostgreSQL with pgvector and Redis. The backend rechecks automatically every five seconds. The first install may take longer while Docker downloads both images. The Compose version warning can be ignored.

The orb, samples and echo work without Docker. Storage stays degraded until the two services are ready. The app shows previews for screen, approvals and agents. Voice is active after setup. No external accounts, AI models or voice data are required.

## Check the foundation in PowerShell 5.1

Keep the combined launcher running and open PowerShell.

```powershell
Set-Location 'D:\Sumedh\Rexy'
.\server\.venv\Scripts\python.exe --version
.\server\.venv\Scripts\python.exe .\scripts\verify.py
```

Use `--allow-degraded` after verify.py to check just the browser build and server without the stores. That path reports STEP 0 INCOMPLETE. The PowerShell wrapper is also available as `powershell.exe -NoProfile -File .\scripts\verify_step0_1.ps1`. If scripts are restricted, use the direct Python command above.

## If setup stops

- Check that Start-Rexy.cmd, client, server and scripts share the same parent folder. Keep the terminal open and look for the first error.
- If Python is missing, check `python --version` in a new terminal. If a previous environment uses a different version, close Rexy and rename only `server\.venv` to an unused backup name. The next launch creates a fresh one. Keep the rest of server intact.
- For occupied ports, stop the previous copy. Use only the combined launcher for browser mode. To open the interface alone, run `node .\scripts\start-rexy.cjs browser` from the project folder.
- If Docker is unavailable, continue with the browser preview. A green Docker status requires both stores to pass health checks. See [sources](docs/SOURCES.md) for installers.
- If you want a fresh npm installation, stop Rexy and run `npm.cmd --prefix .\client ci` from the project folder. Restart with Start-Rexy.cmd.
- For a manual launch, follow the next section instead of using the combined launcher. Stop if any command fails.

## Manual PowerShell setup

Window A

```powershell
Set-Location 'D:\Sumedh\Rexy'
if (!(Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
python -m venv .\server\.venv
.\server\.venv\Scripts\python.exe -m pip install -r .\server\requirements.txt
.\server\.venv\Scripts\python.exe .\server\run.py
```

Window B, with Docker Desktop running for full checks

```powershell
Set-Location 'D:\Sumedh\Rexy'
npm.cmd --prefix .\client ci
docker compose up -d --wait
.\server\.venv\Scripts\python.exe .\scripts\verify.py
npm.cmd --prefix .\client run dev -- --open
```

Expected strict verification output with both stores ready

```text
PASS  Project files
PASS  GET /health (ok)
PASS  GET /health/providers
PASS  PostgreSQL + pgvector and Redis
PASS  WebSocket echo, ping/pong, states and interrupt
PASS  TypeScript and Vite production build
STEP 0 OK
STEP 1 BUILD OK - check orb and themes in the app
```

## Shell acceptance checks

1. In Full Chat, send `Hello Rexy`. The card labelled Rexy · Echo must show exactly the same text. System status shows both stores as ok, the socket connected and a recent pong.
2. In Orb Focus, watch the four-second breathing cycle. Select the sun for pink-violet Luminous Glass, moon for amber/cyan Deep Space Telemetry, then monitor for Auto. Reduced motion intentionally keeps the orb still.
3. Select Set up and finish Welcome, Your name, Voice sample and Permissions. Reopen setup from the profile button or Settings.
4. Hold Space outside a text field and release. Click the mic or the orb to start or finish recording. Escape stops it. Commands lets you preview all seven states, including the approval ring. Agent drawers can preview routing. Open Daily Ops and try all six Data Vault tabs. Sample entries are read-only.
5. The command menu opens with Ctrl+K. Ctrl+Shift+S previews screen access, Ctrl+Shift+T cycles themes, Ctrl+L opens status and Ctrl+, opens settings. On macOS use Cmd. Browsers can reserve shortcuts. The matching buttons remain available.
6. With the server stopped the UI should switch to OFFLINE. Restart it and wait for automatic reconnection. With no API keys you should see LOCAL. ONLINE indicates configured keys only.

## Optional Windows desktop run

Stop the combined launcher with Ctrl+C. Double-click `Start-Server.cmd` and leave its window open. Open a second PowerShell window for the commands below. The Tauri CLI starts Vite itself. The first run compiles Rust dependencies and may take several minutes.

```powershell
Set-Location 'D:\Sumedh\Rexy\client'
npm.cmd run tauri -- dev
```

Confirm the same shell and checks in the desktop window. Browser and desktop profile preferences can differ. This release does not include an installer.

## Git Bash alternative on Windows

Use these commands only if you prefer a manual setup. Omit the Docker command if you are running without storage.

```bash
cd /d/Sumedh/Rexy
test -f .env || cp .env.example .env
python -m venv server/.venv
server/.venv/Scripts/python.exe -m pip install -r server/requirements.txt
npm --prefix client ci
docker compose up -d --wait
server/.venv/Scripts/python.exe server/run.py
```

In a second Git Bash window

```bash
cd /d/Sumedh/Rexy
bash scripts/verify_step0_1.sh
npm --prefix client run dev -- --open
```

For browser-only verification without stores, append `--allow-degraded` to the Bash verifier. For Tauri stop Vite, run `cd /d/Sumedh/Rexy/client` and then `npm run tauri -- dev`.

## Later launches and shutdown

On later launches, use `Start-Rexy.cmd` again. Stop it with Ctrl+C. From the repository root use `docker compose stop` to retain local data. Do not remove the PostgreSQL volume to troubleshoot a startup failure.

If the backend stays degraded, check `docker compose ps` and the service logs. Free ports 5432, 6379, 8765 and 1420 before starting. Use the shipped .env.example values for this local setup. The sample loader runs once on a fresh schema. If WebGL 2 is unavailable the shell uses a CSS orb. If the Node build fails, check the Node LTS installation and rerun `npm.cmd --prefix .\client ci`.
