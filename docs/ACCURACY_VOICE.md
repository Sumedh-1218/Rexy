# Rexy · Accuracy & Voice

For the Windows Python 3.13 project at Step 9 or Step 10. The upgrade uses your existing launcher, packages, permissions, model router and local voice installations. No database migration or model download is required. The complete manifest and source blocks are in `docs/ACCURACY_VOICE_FILES.md`.

## Install

Stop the existing server and Vite processes with Ctrl+C. Keep PostgreSQL and Redis running. Back up any custom edits to the listed files, especially `.env.example`. Run in Windows PowerShell 5.1.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
Expand-Archive -LiteralPath "$HOME\Downloads\rexy-accuracy-voice.zip" -DestinationPath 'D:\Sumedh\Rexy' -Force
.\Start-Rexy.cmd
~~~

Open http://127.0.0.1:1420/ and press Ctrl+F5 to reload the audio worklet. Use a second PowerShell window.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_accuracy_voice.ps1
.\server\.venv\Scripts\python.exe .\scripts\report_metrics.py --limit 50
~~~

Expect `ACCURACY 20/20` and `ACCURACY AND VOICE OK`. The default run checks the live API and streams a local preview to the test socket if Piper is present. A skipped preview needs a browser test. Add `-OfflineTestsOnly` for isolated fixtures and a client build without a live server. Add `-RequireVoice` instead for the optional installed Whisper and Piper integration test. That check makes a synthetic voice turn on this installation. No external account or paid model is needed for the isolated suite.

## Setup

No changes to `.env` are needed. Saved browser choices override startup defaults. To set different defaults, edit the matching names manually, then restart. Keep your existing keys and addresses.

~~~ini
DECIDER_MODE=heuristic
DECIDER_TIMEOUT_MS=1500
STT_MODE=auto
WHISPER_LOCAL_URL=http://127.0.0.1:8178/v1/audio/transcriptions
VOICE_BARGE_IN=true
VOICE_PARTIAL_TRANSCRIPTS=true
VOICE_TTS_STREAMING=true
~~~

- In Settings → Voice, test the microphone, choose English or another supported language, then test speech. A mic check measures levels locally. Allow the microphone to monitor for interruptions during speech. Headphones help separate the two voices. Browser synthesis lacks a digital echo reference, so its suppression depends more on the microphone and browser.
- `auto` prefers installed faster-whisper. Browser Web Speech requires a supported browser and consent and may send speech off device. Local-only mode disables that choice. `faster_whisper` requires the existing local model. `whisper_local` requires your own running OpenAI-compatible transcription service on HTTP loopback. Set the URL to the listener's exact path. Only `127.0.0.1` and `[::1]` are allowed. Requests send 16 kHz mono WAV, language and model `whisper-1` without credentials or redirects. The service is separate from Rexy.
- `fast_model` optionally consults a locally installed Ollama model for uncertain intent. It has a 1.5 second maximum wait. Unavailable or invalid output falls back to deterministic classification. The planner accepts only registered specialist dispatches. It cannot supply shell commands, arbitrary tool arguments or approvals.
- Partial checks run every 200 ms when recognition is available. One local decode runs at a time. Recognition speed and browser interim events determine the actual transcript rate. Stable or high-confidence complete speech can prepare a plan. A changed transcript or context invalidates that plan. Execution waits for final submission.
- All model-dependent features retain their existing availability rules. Cloning uses only `assets/voice/reference.wav`. Local voice models, operating system speech services and machine load affect latency.

## Acceptance on the target PC

1. Open System Status. Check the WebSocket, PostgreSQL, Redis and provider mode. Test Light, Dark and Auto, bot lock, drag, peek and task history. On Step 10 also switch offline and restore the original mode.
2. In Auto, ask “What is cashflow and how do I control it?” Expect Finance and a sourced table if rows exist. Seed rows are labeled. Missing evidence should give a retry and import suggestion. Ask “What about that?” and then “Open”. The latter should ask one question. Check Research citations and Health measurements against their sources.
3. Ask “My dining cap is 5000 per month”. Approve only if you want to save this fact. Start a new conversation, ask “What is my dining cap?” and propose a different value. Cancel it and verify the first value remains. Chat profile writes require confirmation. Competing edits are rejected when the original value changed.
4. Try “show schedule”, “open finance”, “dark mode”, “reset mascot”, “mute”, “unmute”, “repeat that” and “new chat”. Persistent changes open review. “Clear chat” starts a fresh conversation and keeps saved history. Use mock mail and calendar for action tests, cancel a pending draft, check Audit, and try Screen with the mock frame.
5. Hold Space and speak a complete query slowly. Look for a partial, possibly “Thinking early”, and a single final reply. Enable wake mode and say “Hey Rexy, show my finance”. Unaddressed background speech should stay idle. Test Esc and “Rexy stop” during a long reply, then speak over a reply. Confirm immediate mute, interruption feedback and a fresh listening turn. Stop also cancels pending approvals. Test the microphone permission denied path.
6. Make several voice turns with the tab visible, wait for playback to end and reopen System Status. Inspect `GET /api/metrics/recent?limit=50` or run the report again. Targets are under 100 ms for instant dispatch before human approval, at most 200 ms for barge-in, and at most 1500 ms online or 2000 ms local for first audio. Synthetic worklet timings and a server chunk are separate checks. Use the browser readings to assess your machine.

## Reading metrics

`logs/voice_metrics.jsonl` stores a UTC observation time, relative milliseconds, categorical results and counters. It excludes transcripts, prompts, audio and credentials. It is separate from normal conversation memory and audit. Missing stages are null. The report uses nearest-rank p50 and p95 over available samples. Voice latency starts at the reported endpoint, typed latency at receipt. STT endpoint delay ends at submission. First audio is client playback feedback received by the socket. Browser TTS uses its start event. These timestamps include messaging overhead and cannot measure physical speaker output. Barge-in timing uses the audio worklet's speech onset estimate. An empty sample set displays a dash. If gaps or suspension appear, bring the tab to the foreground, check the input device and run the microphone test again.
