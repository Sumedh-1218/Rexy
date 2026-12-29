# Rexy · Step 10

This update applies to the merged Windows release through Step 9. It adds local model discovery, automatic switching, and the Obsidian Gold dark theme. No database migration, key, voice sample, npm dependency, Python dependency or launcher replacement is required. The existing Start-Rexy.cmd calls the updated startup helper.

## Apply in PowerShell 5.1

Stop Rexy with Ctrl+C in its launcher and keep Docker Desktop running. If you edited source files, back up those edits before merging. The archive preserves .env, your database, sample, installed models and local settings. Run from the folder containing Start-Rexy.cmd.

```powershell
Set-Location 'D:\Sumedh\Rexy'
$zip = Join-Path $HOME 'Downloads\rexy-step-10-darkorange.zip'
if (!(Test-Path -LiteralPath '.\Start-Rexy.cmd')) { throw 'Open the existing Rexy folder first.' }
Expand-Archive -LiteralPath $zip -DestinationPath 'D:\Sumedh\Rexy' -Force
.\Start-Rexy.cmd
```

Keep the launcher open. Visit http://127.0.0.1:1420/ and refresh with Ctrl+F5. Use a second PowerShell window.

```powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step10.ps1
$p = Invoke-RestMethod 'http://127.0.0.1:8765/health/providers'
$p | Select-Object active,requested,online,available,offline,checked,last_provider
$p.ollama | ConvertTo-Json -Depth 4
Get-Content -LiteralPath '.\docs\SOURCES.md' -Tail 3
```

The default verifier checks an isolated simulated provider chain, a temporary loopback HTTP fixture, actual local health, the WebSocket ping and client production build. Expected last lines are `PASS  Client build` and `STEP 10 OK`. A missing model is an allowed outcome. A missing database or Redis fails the verification. If these services are down, run `docker compose up -d --wait` from the project folder and retry.

## Prepare a local model once

1. Open Settings → Offline. Read the hardware recommendation. If a model is already selected, use **Test local model** first.
2. If necessary, install [Ollama for Windows](https://ollama.com/download/windows) while connected. Start Ollama and open a fresh PowerShell window. When it is installed but stopped, start the app or run `ollama serve` in its own window. Only one service needs to run.
3. Run the single pull command from Settings while connected. For example, this is a small text-only option.

```powershell
ollama --version
ollama list
ollama pull gemma3:1b
```

4. Click Refresh. Choose Auto or select a listed chat model. Test local model should report the model name and a short reply. The test uses a fixed prompt, never sends chat history, consumes the existing token budget, and does not call online providers. Larger models can take longer to load. If the request times out, use a smaller tag and retry after refresh.
5. With a working model, check the real local response from the second PowerShell window.

```powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step10.ps1 -RequireOllama
```

This extra check must print `PASS  Installed Ollama model answered on loopback`. A template response cannot pass it. If you have local Piper and Whisper, add `-RequireVoice` to run the earlier synthetic speech round trip. This writes a test utterance to the local chat history. No mic or voice sample upload is required. If local speech is missing, the optional Step 2–3 setup command is `.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py tiny piper` while connected. Restart after installing. Existing F5, Kokoro, and voice sample options stay available. Only the existing F5 path clones assets/voice/reference.wav.

## How switching works

- **Auto** checks eligible key-bearing providers at startup and every 60 seconds. It checks authorization without generating test text. A responsive provider gives ONLINE. Absent keys or exhausted providers give LOCAL. The previous free-tier rules, caps, PII handling and approval gate still apply. An eligible provider can still fail during generation, in which case the router rotates and falls back.
- **Online** expresses a preference. Unavailable service still falls back locally. **Offline** and Local-only privacy pause remote inference, browser recognition and connected Google access. The badge reads OFFLINE. A disconnected FastAPI socket also shows OFFLINE. Check System Status for the difference. The user's privacy override takes priority. An Auto or Online selection with no eligible keys remains LOCAL.
- The foreground UI announces a mode transition once when voice is idle. Switching to local or forced offline uses “Switching to local mode, Rexy is ready.” Remaining in the same mode is silent. A browser may require a click to allow audio. Emergency stop and barge-in remain available.
- Rexy reads OLLAMA_HOST from .env, defaulting to http://localhost:11434. Use a local HTTP loopback address. Restart after editing .env. Cloud model aliases, remote pointers and recognizable embedding-only entries are excluded from chat. No pull operation is automatic. Model choice follows a saved installed tag, then an installed OLLAMA_MODEL, then a sized family match, then local templates. A missing saved tag can be recovered on the next scan. Clear a selection with Auto. Installed models override size advice. Use locally trusted model files.
- Windows physical RAM and display-driver VRAM readings are best effort. Unknown VRAM uses CPU-oriented sizing. Below 5 GiB RAM without substantial VRAM the suggested primary is qwen2.5:0.5b. Larger devices start at gemma3:1b. Roughly 24 GiB RAM or 12 GiB RAM with 6 GiB VRAM enables a gemma3:4b recommendation. These are planning estimates. Free memory and model quantization vary. If an old .env mentions gemma3:2b, an absent tag is skipped. SOURCES.md receives a local startup selection line and changes to the choice. No keys, conversations or images are recorded there.
- The existing router only asks a model for eligible work such as local coding or a reading-pack summary. Totals, memory and approvals remain deterministic. Use **Show Python list comprehension code** to check local generation and inspect last_provider. A missing or failed model preserves the built-in examples.
- For a disconnected session, preload local models and voice assets and leave Docker running. The browser's local-only input uses Whisper. No installed voice engine means output needs a local system voice. The voice worker opts out of ONNX Runtime telemetry. A system firewall can separately control third-party applications.

## Acceptance checks

1. In Auto with blank keys, expect LOCAL. With a previously approved reachable free key, expect ONLINE. Disconnect the network with the app running. Allow one 60-second probe and one UI heartbeat. Expect LOCAL. Restore the connection and expect ONLINE only if an eligible provider is reachable. Selecting Offline should immediately show OFFLINE and survive reload. Return to Auto at the end. Local-only must be disabled for an online test.
2. In Offline, test a downloaded model. Exit the Ollama app and refresh. Expect local templates with an unavailable status. Start Ollama again and refresh. Verify the selected model returns. If the server is running with an empty model list, the panel explains the missing model.
3. With the internet disconnected, hold Space, say “What is cashflow and how do I control it?” and release. Check local transcription, Finance bot, task, card and speech. Try “Rexy” with wake enabled and Esc or spoken barge-in during playback. Check cross-session recall with an existing saved preference.
4. Switch Dark → Light → Auto. Dark uses ember dust, a gold-white core with plasma and radial sparks, bronze robot lighting, warm active tabs and amber waveforms. Light keeps the pink glass orb. Auto follows the existing local 07:00–19:00 light window. Toggle OS reduced motion and check the rings stop moving. Actual frame rate depends on WebGL hardware. The renderer varies pixel density and particle count. Without WebGL a CSS fallback appears.
5. Drag, edge-peek and restore the robot. Try a manual specialist lock, Auto, Co-Pilot, Tasks, Data Vault and System Status. With Gmail and Calendar explicitly showing Mock, draft urgent replies, edit then reject, and check Audit. Propose a dentist appointment and press Esc to cancel. Use Ctrl+Shift+S and the sample frame to verify a highlighted result. No live email, real calendar action or screen sharing is needed for these checks.

## Sources and scope

[Local tags](https://docs.ollama.com/api/tags) · [Chat](https://docs.ollama.com/api/chat) · [Gemma 3 tags](https://ollama.com/library/gemma3/tags) · [Llama 3.2](https://ollama.com/library/llama3.2) · [Qwen 2.5](https://ollama.com/library/qwen2.5) · [Gemma 3n](https://ollama.com/library/gemma3n)

The complete changed-file listing is in STEP_10_FILES.md. Step 11 remains open.
