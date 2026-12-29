# Rexy UI overlay for Steps 0–3

Use the merged Windows installation. Stop Rexy with Ctrl+C, leave Docker Desktop running, and save any edits to the files listed below before applying. The overlay leaves your .env, launcher, voice folder, models, package locks and databases in place. It adds no dependencies.

## Apply from Windows PowerShell 5.1

Save the ZIP in Downloads. Run these lines in order.

```powershell
Set-Location 'D:\Sumedh\Rexy'
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\rexy-ui-overhaul.zip" -DestinationPath . -Force
.\Start-Rexy.cmd
```

Keep the window open. Visit [Rexy](http://127.0.0.1:1420/) in Edge or Chrome. Press Ctrl+F5 once if an older tab was open.

## Check the running installation

In a second PowerShell window run the existing Step 0–3 checks.

```powershell
Set-Location 'D:\Sumedh\Rexy'
Invoke-RestMethod 'http://127.0.0.1:8765/health'
Invoke-RestMethod 'http://127.0.0.1:8765/api/voice' | Select-Object referencePath, reference, referenceNote, stt, providers
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step2_3.ps1
```

Expect health status `ok`, `STEP 0 OK`, `STEP 1 BUILD OK` and `VOICE CHECKS OK`. Check for SKIP or WARN lines. Add `-RequireLocal` to the final command to require the Piper and Whisper round trip.

## Voice sample

Settings → Voice and Profile & setup → Voice sample use the same local service. Open either again to refresh the path. Detection prefers `assets/voice/reference.wav`, then the first supported filename alphabetically. It skips hidden dotfiles and links. An invalid first choice shows a reason. Move it aside or select a valid reference. A file can be detected without being usable.

- Standard input is non-silent, mono, 16-bit PCM WAV at 16–24 kHz, 3–30 seconds. Only use an authorized recording. Keep the default VOICE_SAMPLE_PATH.
- If local Whisper is installed, its existing PyAV decoder can also prepare WAV, MP3, FLAC, M4A, AAC, OGG, WebM, Opus, AIFF and WMA when the codec is supported. It reads up to 32 MB and prepares up to 30 seconds in memory. Detection never overwrites the source. The separate Save reference button explicitly replaces reference.wav.
- Choose **F5 · Reference** for cloning. **Automatic** follows your TTS_PROVIDER preference and tries F5 first when that preference is auto. Supply the exact sample words if local Whisper is unavailable or inaccurate. Test voice should say “Hello, I am Rexy. I am here for you.” Confirm the displayed engine is f5tts. Piper, Kokoro and browser voices are presets.
- For optional model installation and F5 limitations, see [VOICE.md](VOICE.md). No model is downloaded by this update. Browser recognition remains opt-in.

## Acceptance checklist

- [ ] System Status shows a connected WebSocket, PostgreSQL and Redis. Full Chat returns a single Echo reply. Ctrl+K opens commands.
- [ ] Orb Focus shows one specialist and no permanent sidebars. Toggle Light, Dark and Auto. Auto uses light from 07:00 to 19:00 local time. Check the pink glass orb, cyan and amber scan rings, reduced motion and narrow layouts.
- [ ] In Auto, try budget, sleep, schedule, email, research, debug, screen and journal in separate messages. Check the matching bot each time. Click it, lock Coding, type “my budget”, then choose Auto switch. The lock survives reload.
- [ ] Type “open finance table”, “show schedule” and “open data vault”. Check all six tabs. Drag a header, resize at the lower right, pin, minimize, restore from Tasks and close. Focus the header or resize grip and use arrow keys for keyboard control.
- [ ] Check each sent message gets a processing window and a result or error. Untouched successes minimize after about six seconds. Reopen a closed result from Tasks. Recent history is in this tab only and clears on reload.
- [ ] Type “I am confused” or make two unclear attempts. Check the Co-Pilot chips, pin and dismiss. Dismissal quiets automatic tips for 90 seconds. Try Manual only, Off and both detail levels in Settings. Review Permissions.
- [ ] Use Test voice in Settings and onboarding. Verify the detected path and provider. With the text box unfocused, hold Space, say “open finance table”, then release. Check live transcript, listening → thinking → speaking → idle, amplitude response, Finance task and spoken Echo.
- [ ] Enable Listen for “Rexy” and try “Rexy, show schedule”. Check Esc and speaking over playback separately with headphones. The 200 ms target depends on device and engine. Esc also turns off wake listening.

## Files in the overlay

```text
client/public/sky.svg
client/src/App.tsx
client/src/styles.css
client/src/components/Orb.tsx
client/src/components/Robot.tsx
client/src/components/Windows.tsx
client/src/components/liquid.ts
client/src/lib/voice.ts
client/src/lib/ws.ts
client/src/pages/Panels.tsx
client/src/pages/VoiceSettings.tsx
client/src/pages/Workspace.tsx
client/src/stores/desk.ts
server/app/voice/__init__.py
server/app/voice/worker.py
docs/UI-OVERHAUL.md
```

Routing uses local English keywords and the last relevant topic. The task windows report actual UI actions and Echo results. Tables and calendar entries remain sample data. No model router, memory, real agent execution or external actions have been added.
