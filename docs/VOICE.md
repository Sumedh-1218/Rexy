# Rexy voice · Windows steps 2 and 3

This patch targets the complete Windows Python 3.13 release. It adds voice to Echo. Rexy repeats your words. Questions, tools, memory and agent replies come later.

## Install over your working folder

1. Press Ctrl+C in the Rexy launcher. Keep Docker Desktop and the existing database containers running.
2. Back up any source files you have edited. Extract the contents directly into `D:\Sumedh\Rexy`. Allow Windows to replace matching project files. Keep the existing `.env`, `server\.venv` and `client\node_modules`. This patch contains no recordings, keys, model files or database changes.
3. Open Windows PowerShell 5.1. Choose either setup below.

### Recommended local setup

Run each command in order. Stop on an error. No administrator privileges or global Python packages are needed.

```powershell
Set-Location 'D:\Sumedh\Rexy'
.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py tiny piper
.\Start-Rexy.cmd
```

Wait for both Verified lines before starting. The first command with Python downloads packages and roughly 140 MB of model data. Keep the launcher open. On later starts only run `Start-Rexy.cmd`. The script uses the existing project's Python 3.13 to create isolated environments in `data`. It can be rerun after a failed transfer. Existing matching files are reused.

Open [Rexy](http://127.0.0.1:1420/) in Chrome or Edge. Refresh with Ctrl+F5 after installing. In Settings → Voice select Local first and Piper. Test voice, allow microphone access, then close Settings. If you want to lock out browser recognition, set `LOCAL_ONLY=true` in your existing .env and restart.

### Try it before installing models

Run `.\Start-Rexy.cmd` from the project folder. Open Settings → Voice. Select Windows / browser and Test voice. A local Windows speech voice must be available, preferably Microsoft Zira or another female voice. Only voices marked local by the browser are used. Add a Windows speech voice or install Piper if the list is empty.

If Whisper is absent, press Space once to open Settings. To use browser recognition, allow it for this session, close Settings and speak again. This can send audio to the browser vendor and may require internet. It is unavailable in some browsers or WebViews and disabled by LOCAL_ONLY or offline mode. Consent resets on reload or disconnection. A failed browser recognizer cannot transcribe offline. Install Whisper for reliable local input. Selecting Browser explicitly also requires consent. Echo text always remains available when the local socket is connected.

## Use voice

- Click the mic once to grant permission. Hold Space outside a form field or focused button, speak clearly, then release. You can also click the orb or mic and pause for about 0.6 seconds to finish. The limit is 20 seconds per turn. Short snippets under the VAD threshold are ignored.
- The bar shows interim text about every 0.84 seconds plus decode time, followed by the final transcript. Full Chat retains the complete text until reload. English is the default. The language menu controls Whisper, browser recognition and browser voice selection. The supplied Piper and Kokoro presets are English.
- Turn on Listen for “Rexy” in Voice, close the panel and say “Rexy, good morning” in one phrase. The wake fallback examines a VAD-delimited transcript for the prefix. It also accepts the name alone. Pause for the listening state before giving the next phrase. Recognition can miss accents or confuse similar words. No custom wake-word model is installed. Space works independently. Wake mode processes detected speech even before a match, so use local Whisper for privacy. Leaving the tab or pressing Esc disables wake mode. Set WAKE_ENGINE=push_to_talk to hide access to automatic wake listening.
- Press Esc during a reply or speak over it with the mic enabled. Esc cancels pending requests and audio. Interruption stops playback without submitting a new turn. For the next command hold Space. Headphones help prevent feedback. Mic tracks are released after a turn unless wake remains armed. During playback the mic is used for the local interruption gate.
- With local audio the orb follows actual output RMS. Browser synthesis provides no PCM. Its pulse follows start and word events when available. Rate applies to all providers. Warmth adjusts pitch for browser voices. Reduced motion keeps the scene restrained.

## Optional models

Close the launcher first. Run only the commands you need from the project root, then restart. Setup checks each downloaded file against a pinned SHA-256 and tests offline engine loading. See [sources](SOURCES.md).

```powershell
Set-Location 'D:\Sumedh\Rexy'
.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py base
```

The existing STT_MODEL=base preference wins when installed. The server otherwise chooses the first installed model from base, tiny and small. For small, substitute `small` in that command and set STT_MODEL=small in .env. Tiny is the fastest option on many CPUs.

**Kokoro** uses an English female Heart preset. Neural packages and models can require several GB of storage. The first synthesis can take longer than the latency target.

```powershell
.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py kokoro
```

**Optional F5 cloning** uses non-commercial SWivid weights. Review the [model terms](https://huggingface.co/SWivid/F5-TTS) before installing. This path is experimental and CPU intensive. It reconstructs the F5 mel output using local Griffin-Lim because the standard neural vocoder's publisher is outside IV.3. Expect reduced fidelity and higher latency. Avoid this provider when testing the fast Piper path.

```powershell
.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py f5tts
.\Start-Rexy.cmd
```

1. Use only an authorized recording of yourself or someone who gave permission. Use 3–30 seconds of clean mono signed 16-bit PCM WAV at 16–24 kHz, ideally 6–10 seconds of natural English without music.
2. In Settings → Voice or setup screen 3 choose Add a voice reference, choose the WAV and select Save reference. Saving overwrites the single local file `assets\voice\reference.wav`. Alternatively, place it there yourself and reopen Settings. No paths outside this file are accepted. To remove a sample, close Rexy and move the file out of the project.
3. After saving, enter the exact words in the sample for best results. This field is held only for the session. Without those words, local Whisper can transcribe the sample. No cloud transcription is used for cloning.
4. Choose F5 and Test voice. Check the provider label. Automatic tries F5 with a valid reference and transcript, then Kokoro, Piper and local browser voices. An explicit provider starts there in that sequence. Presets cannot clone. “Using default voice” indicates fallback. Without F5 installed, uploading alone cannot change the voice.

## Verify

In a second PowerShell window, leave the app running.

```powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step2_3.ps1 -RequireLocal
```

The policy option applies only to that PowerShell process. Omit -RequireLocal for the browser-only path. Use -AllowDegraded only when intentionally testing without storage. To avoid a PowerShell script entirely run these checks individually.

```powershell
.\server\.venv\Scripts\python.exe .\scripts\verify.py
node.exe .\scripts\verify_audio.cjs
.\server\.venv\Scripts\python.exe .\scripts\verify_voice.py --require-local
```

The script checks Step 0–1 health and build, the audio gate, input validation, voice socket states, tokens, final Echo, interruption, preview chunks, then a real Piper-to-Whisper round trip when both are installed. It never sends a valid replacement sample. Success ends with `VOICE CHECKS OK - complete device tests in docs/VOICE.md`. The words SKIP or WARN indicate a missing local test or degraded storage.

### Device acceptance checklist

1. Inspect [voice status](http://127.0.0.1:8765/api/voice). Look for the installed STT name and piper. The list reports installed files. The round trip tests actual operation.
2. In Orb Focus hold Space and say “Good morning, this is a test of the microphone.” Check the interim words, listening → thinking → speaking → idle, one spoken Echo and matching chat cards. Type in Full Chat and confirm ordinary spaces work.
3. In Settings and in setup screen 3, Test voice should say “Hello, I am Rexy. I am here for you.” Both sentences should play once in order. Try a valid WAV only if you want to replace your sample. An invalid file must be refused.
4. Check Settings after a turn. Target first audio under 1500 ms, fail above 2000 ms on reference hardware. The value measures submission or Space release through scheduling the first Web Audio buffer or browser start. It excludes physical device delay. The script checks a separate server-to-WebSocket threshold.
5. Run two previews. Press Esc midway through one. Speak over the next one. Verify each cuts off without a trailing sentence. Target less than 200 ms. The UI's cancel-call time excludes audio already buffered on the device. For acoustic verification record the cue and speaker output together with a second device, inspect both waveforms and measure the interval from cue to silence. Bluetooth buffering may exceed the budget.
6. Try an unrelated sentence in wake mode, then “Rexy, tell me about the weather today.” Only the second should enter chat, minus the name. Disable wake with Esc. Disconnect the internet after setup and repeat a turn with Whisper and Piper. Recheck the themes, typed Echo and both store indicators.

### Troubleshooting

- If the status endpoint returns 404, stop the old server, check the extraction folder and run the existing launcher again. If no input arrives, check the site's microphone permission and Windows Settings → Privacy & security → Microphone. Use the loopback link and keep the tab visible.
- If local setup fails, read the first error, confirm x64 Python 3.13 and free disk space, then retry the same command. A missing native library may require the Windows runtime used by that Python wheel. Use the browser path while resolving it. Never replace the working server requirements with torch packages.
- Slow or noisy responses can improve with Tiny, Piper and wired headphones. The exact wake spelling depends on STT. For browser speech errors use local Whisper. Press Esc to stop an unresponsive turn.

### Transport notes

The existing /ws?user_id=1 socket supports V.4 user_message, state, token, message, tts_chunk, mode_changed and interrupt. Voice-only extensions are voice_options (turn ID, provider, speed, optional reference words), voice_preview, voice_start and voice_end. The last event closes the synthesis queue. The client returns idle after playback. Pending audio is discarded on cancellation. Typed Echo retains its original contract. No agent is invoked.

GET /api/voice reports capabilities, POST /api/voice/stt accepts bounded 16 kHz mono PCM, and PUT /api/voice/reference validates a WAV and replaces the fixed file atomically. Audio requests require X-Rexy: voice. The server accepts the shell origins on loopback. This is a single-user development system. Local processes can access it. Captured utterances and transcript history are transient. The reference is an unencrypted private file. Browser preferences remain on this PC.
