# Rexy · Steps 6 and 7

This is an incremental update for the merged Python 3.13 build through Step 5, including both UI overlays. Back up any personal code changes first. The ZIP contains no credentials, .env, voice sample, venv, dependency tree, downloaded weights or Docker volumes. Start-Rexy.cmd still launches the updated scripts/start-rexy.cjs.

## Install in Windows PowerShell 5.1

Stop the old launcher with Ctrl+C. Save the archive in Downloads and keep Docker Desktop running.

```powershell
Set-Location 'D:\Sumedh\Rexy'
Expand-Archive -LiteralPath "$HOME\Downloads\rexy-step-6-7.zip" -DestinationPath 'D:\Sumedh\Rexy' -Force
docker compose up -d --wait
.\Start-Rexy.cmd
```

Leave this window open. Open [Rexy](http://127.0.0.1:1420/) or refresh an existing tab with Ctrl+F5. Use another PowerShell window for checks.

```powershell
Set-Location 'D:\Sumedh\Rexy'
Invoke-RestMethod 'http://127.0.0.1:8765/health'
Invoke-RestMethod 'http://127.0.0.1:8765/health/providers' | ConvertTo-Json -Depth 5
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step6_7.ps1
```

With all agents enabled, expect STEP 6 OK, STEP 7 OK and STEPS 6-7 OK. Test turns and audit entries remain in local history. The script uses simulated providers, a read-only CSV, a cancelled calendar proposal, an approved mock draft and the browser speech handoff. It never captures your screen, sends mail, saves appointments or edits your profile. It can use an installed local model. Existing Steps 0–5 verification scripts remain usable.

## Models and privacy

Settings → Models shows configured keys by provider name, reachability, the last model attempt, the token meter, mode and each specialist’s enable switch and Test button. Select Auto on the mascot before testing. The badge shows the available route. Execution trace shows the actual model or rules for a turn.

- **Auto** tries eligible cloud providers, then local Ollama and local rules. **Online** requests the same chain with visible missing-key status. **Offline** blocks cloud calls. Settings → Privacy → Local-only or LOCAL_ONLY=true overrides cloud mode. Persisted choices use the existing settings table. Connection probes run at startup, on relevant setting changes and every 60 seconds.
- Cyan ONLINE indicates an eligible provider is reachable. The probe does not validate a key or check account credit. Lavender LOCAL means automatic fallback. Amber OFFLINE means local-only mode, explicitly offline or a disconnected app. The selected local voice announces a change once in the active tab after speech becomes idle. Browsers may require a click before allowing sound.
- With no keys the local packs and templates work immediately. A failed model call falls back without discarding the card. The agent applies a 429/5xx backoff with up to two retries, then rotates providers. A failed provider is reconsidered at the next check. The local usage file server/.rexy-usage.json contains only the day, call timestamps by agent and counts. Each attempt reserves an estimated input allowance plus an output limit. Reported usage replaces the estimate when available. Unknown or interrupted requests keep their reservations. Limits reset by PC date and a rolling 60-second window. This is a local usage safeguard, not a billing guarantee.
- To configure optional providers, edit the existing .env in a text editor and restart. Keep keys private. The order is OPENROUTER_API_KEY with OPENROUTER_MODEL ending in :free or openrouter/free, GEMINI_API_KEY with gemini-3.1-flash-lite, then GROQ_API_KEY with openai/gpt-oss-20b. For a retired OpenRouter model use OPENROUTER_MODEL=openrouter/free. Paid OpenRouter IDs are blocked and the request sets zero price ceilings. Confirm the Gemini or Groq **free account** in Models before enabling that key. Disable the confirmation before changing accounts. A key alone cannot prove billing status. Never supply a paid account if zero cost is required.
- Optional local inference uses the installed OLLAMA_MODEL and OLLAMA_VISION_MODEL at the loopback OLLAMA_HOST. Use `ollama list` to check exact installed model tags and set .env accordingly. No models are downloaded. If the daemon, tags or budget are unavailable, rules remain active.
- Finance sends only a public definition prompt to eligible models. The device calculates and retains transaction amounts, categories and the three controls. Research sends public excerpts. Coding prompts stay local. Model outputs cannot execute tools. Mock mail, calendar, health, credentials and profile values are excluded from cloud prompts. Pattern-based privacy filters can miss details. Never paste secrets.
- Screen sharing defaults to this computer. The optional cloud checkbox authorizes one full image, which may include sensitive content. Hide private details first. Cloud providers may retain a submitted image. Use Offline to avoid all cloud image requests. Screen frames and OCR results are omitted from chat history, Redis and episodes. Only request metadata and a private-turn marker remain.

## Acceptance checklist

| Agent | Try in Auto | Check |
| --- | --- | --- |
| Finance | What is cashflow and how do I control it? | Definition, inflow, outflow, net, category bars, sparkline, transactions and three controls. Check spoken output by holding Space outside a text field. Typed cash flow replies also speak by default. Toggle this under General. |
| Personal Assistant | Schedule dentist next Tuesday 4pm | Next occurrence strictly after today at 16:00 IST for 30 minutes. Cancel, approve a mock or explicitly save to local Daily Ops. Overlapping local appointments are blocked. |
| Comms | Draft a reply to email 1 | In Full Chat edit the subject or body, update the draft and approve the mock. A second draft can be cancelled. No email leaves the app. |
| Research | Research React state with sources | Open a citation chip. “Research React state online” also tries the matching approved documentation page if cloud use is permitted. Cached reading packs cover a bounded set of topics. |
| Health | Show my sleep and steps | Dated metric rows with source label. “Remind me to drink water tomorrow 9am” proposes a local task. No medical diagnosis or background alarm. |
| Coding | Run python squares.py | Explicitly approve the example and check [1, 4, 9, 16, 25]. Code cards are selectable and copyable. |
| Screen/Vision | Look at my screen | Share one harmless window or use Ctrl/Cmd+Shift+S. Check the optional first-text highlight, then discard. No capture occurs before the browser chooser. |
| Meta/Life | What is my name? | Existing Step 5 name and memory recall. |

Every routed request gets a task entry. Click Full Chat in a task to inspect its cards. Check the eight mascot variants, manual lock, Co-Pilot, wake word, voice preview, Esc, recollection after reload and Light/Dark/Auto.

## Data and tool boundaries

- Finance uses the latest 500 rows. The upgrade seeds the supplied finance CSV once if the table is empty. Sample results are labeled. Original four rows total ₹85,000 in, ₹19,770 out and ₹65,230 net. Preview CSV reads at most 500 UTF-8 rows and 128 KiB, with date, category and signed amount. Dates use YYYY-MM-DD. Positive amounts are inflows. Preview changes only the displayed chart and table.
- Daily Ops reads local meetings and tasks. The local calendar uses India time. “Save locally” changes PostgreSQL after your explicit click. Mock approval creates no records outside the audit log. Gmail, Google Calendar sync, delivery and OAuth remain for Step 8. Weather is a simulation. Map links open only when clicked.
- The sandbox can read bundled examples and local Git branch metadata. Its process runner accepts only python --version, python hello.py, python squares.py and python total.py in a fresh temporary workspace. It uses isolated Python, a minimal environment, no shell and a 10-second timeout. Model-generated code is display-only. This is a restricted demo runner, not a general operating-system sandbox.
- Vision uses a single downscaled JPEG, local Tesseract when available, and optional multimodal inference. Install Tesseract separately if needed and check `tesseract --version`. If neither a compatible model nor OCR is available, the response explicitly labels the mock. A frame disappears on discard, closing the dialog or after 45 seconds. The previous browser microphone and TTS configuration remains in place.
- The API binds to 127.0.0.1. New endpoints include GET /api/daily, POST /api/finance/preview and POST /api/vision. Mutations use the earlier X-Rexy core header and origin checks. Step 5 memory and audit routes remain available.

## References

[OpenRouter free router](https://openrouter.ai/docs/guides/routing/routers/free-router) · [Price filters](https://openrouter.ai/docs/guides/routing/provider-selection) · [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) · [Groq limits](https://console.groq.com/docs/rate-limits) · [Ollama chat](https://docs.ollama.com/api/chat) · [Tesseract](https://github.com/tesseract-ocr/tesseract). Local knowledge packs include their public references where applicable.
