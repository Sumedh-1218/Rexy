# Rexy R1.1 | The post-install checklist

Complete [local database setup](R1_1.md) before the first Compose command. Existing volumes retain their original role credential. Never publish a rendered Compose configuration or your local settings file.

Use this guide for the existing Windows Python 3.13 installation in `D:\Sumedh\Rexy`. Everything below the first two sections is optional. No online account, paid provider or local language model is required for the basic workspace. Keep your existing `.env`, storage and voice file.

## 1. Start with the local workspace

Run in Windows PowerShell 5.1. Keep Docker Desktop running with Linux containers. If the two existing containers are healthy, skip the Docker command.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
docker compose up -d --wait
.\Start-Rexy.cmd
~~~

Open http://127.0.0.1:1420/ in Edge or Chrome. Press Ctrl+F5 after installing the overlay. The launcher uses the existing server environment and client lockfile. If a port is busy, close earlier Rexy processes first.

1. In the four-screen wizard, continue past Welcome. Check the display name. The default is Sumedh Nikam. Review the proposed profile change and press **Approve name** to write it. Existing confirmed names are prefilled. A private name is managed in Memory.
2. Play the sample or choose **Skip sample**. Skipping selects an available preset or a local Windows voice and leaves the WAV intact.
3. Open Permissions. Click **Speak to test**, allow microphone access, and speak for five seconds. Check the device name and meter. If blocked, open browser site controls beside the address bar, allow Microphone, and reload. In Windows Settings → Privacy & security → Microphone enable access for desktop apps. Check Sound → Input for the selected device and volume.
4. Test sharing if wanted. The test stops the selected stream immediately. Actual one-frame review uses Ctrl+Shift+S, the Screen button, paste, or a file you select. Each capture needs your choice. Notifications are optional and use generic text. Rexy alerts require the page to be running. Google stays in mock mode with blank keys.
5. Choose **Open workspace**. Rerun from Settings → General → Profile & setup. Revoke access under Settings → Permissions. To remove a browser grant, also clear that permission in the browser's site controls. Device use times are session-based. Alert time and alert opt-in are browser-local.
6. In Settings → Voice, enable browser recognition only if you accept that the browser vendor may process audio. Wake listens while the tab is visible after a user gesture. Say “Rexy, show my finance” or hold Space outside a text box. Press Esc to interrupt. For speech without internet, install the local pair in section 4.

## 2. Verify

Open Settings → Diagnostics → **Run Self-Check**. Check the 13 rows, expand a row for remedies and use **Copy summary** for support. Run **Speak to test**, **Play test tone**, **Test TTS** and confirm audible playback. The summary excludes keys, names, input-device labels, transcripts, inbox content and screenshots.

- PASS means that check was satisfied. WARN covers optional services, untested devices, missing samples and latency targets. FAIL calls for the listed remedy. Browser permissions, installed voices and connected accounts vary. All-green results require the optional capabilities and enough measured turns.
- LOCAL uses deterministic tools or an installed Ollama model. OFFLINE means the user or privacy policy blocked online model traffic. ONLINE means an eligible provider passed its probe. A valid credential does not guarantee free capacity. Auto rechecks at startup and every 60 seconds.
- Test the **Briefing** button or say “Rexy, daily briefing”. Enable automatic opening in Settings → General → Morning briefing. Weather now uses Open-Meteo with an explicit fallback. See [public tool settings](apis.md). Connected Gmail checks up to five unread inbox threads. The daily briefing never sends a message. It shows urgent counts and withholds live subjects.
- Try mock urgent mail and cancel a draft. Verify it in Data Vault → Audit. Change one preference in Memory and ask about it in a fresh chat. Review Finance row labels before interpreting sample data.
- In another window run the live verification and inspect the timing summary.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_final_release.ps1 -Live
.\server\.venv\Scripts\python.exe .\scripts\report_metrics.py
~~~

Expect `FINAL PREFLIGHT PASS` and `FINAL LIVE PASS`. A skipped optional local voice preview is expected on browser-only installations. For actual first audio, make voice turns and speak over a reply. Inspect System Status. A dash means there is no sample yet. A latency over 200 ms for interruption, 1.5 seconds for online first audio or 2 seconds for local first audio warrants a repeat test with headphones and a lightweight preset.

## 3. Optional online reasoning

Close the running client and server with Ctrl+C before restarting. In PowerShell open the existing file. Do not share a screenshot of its contents.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
if (!(Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
notepad.exe '.\.env'
~~~

Edit existing values in place. Add a missing variable once. Keep the filename `.env` without a .txt extension. Keep every unused key empty.

- [OpenRouter](https://openrouter.ai/keys) supplies `OPENROUTER_API_KEY`. Set `OPENROUTER_MODEL=openrouter/free` or copy an available model ID ending exactly in `:free`. Rexy rejects other OpenRouter model names.
- [Google AI Studio](https://aistudio.google.com/apikey) supplies `GEMINI_API_KEY`. [Groq](https://console.groq.com/keys) supplies `GROQ_API_KEY`. In Settings → Models confirm the free tier for each eligible account you choose. Rexy cannot verify account billing.
- Set `REXY_MODE=auto` and `LOCAL_ONLY=false` if you want online routing. Saved settings take precedence for mode. Turn off Local-only in Privacy and select Auto in Offline. Save, restart `.\Start-Rexy.cmd` and inspect Settings → General → Configuration status. Model settings show availability details. Do not put credentials in client files, chat, logs or public repositories.

## 4. Optional local reasoning and speech

Install [Ollama for Windows](https://ollama.com/download/windows) and open it. In Settings → Offline, use the pull command suggested for your RAM and VRAM. This example uses the small published Gemma 3 tag.

~~~powershell
ollama pull gemma3:1b
ollama list
~~~

The default service address is `OLLAMA_HOST=http://localhost:11434`. If Ollama is stopped, open the app or use `ollama serve` in a separate console. Leave `OLLAMA_MODEL=` blank for automatic selection or use an installed exact tag. Replace older `gemma3:2b` examples with a tag listed by Ollama. An explicitly selected model in Settings takes priority. Refresh, press **Test local model**, then choose Offline. The recommended and selected tags are logged in `docs\SOURCES.md`. The free local fallback remains available when Ollama is absent. Set `OLLAMA_VISION_MODEL` to an installed image-capable model if desired.

For internet-independent voice, stop Rexy and run the following once while connected. Skip installation for models you already have.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py tiny piper
.\Start-Rexy.cmd
~~~

Select Faster Whisper and Piper under Voice. Auto uses an installed local recognizer first. Web Speech availability varies by browser and can require internet. The alternative `whisper_local` requires your own OpenAI-compatible transcription listener at `WHISPER_LOCAL_URL=http://127.0.0.1:8178/v1/audio/transcriptions`. Only HTTP loopback IP addresses are accepted. No redirects or credentials are sent. Configure `DECIDER_MODE=fast_model` for optional local intent inference with a 1500 ms limit. Heuristics remain available.

For cloning, use only an authorized recording. Choose a clean 3–30 second, mono, 16-bit PCM WAV at 16–24 kHz, at most 1.5 MB. Save it as `D:\Sumedh\Rexy\assets\voice\reference.wav` or approve the upload in Voice. No other path can be used to clone. Selecting a sample does not install a cloning engine.

- Piper and Kokoro are presets. The optional experimental F5 path is CPU intensive and uses non-commercial model weights. Review [F5 model terms](https://huggingface.co/SWivid/F5-TTS) before using it. Its local reconstruction can reduce fidelity.
- To install it, close Rexy, run `.\server\.venv\Scripts\python.exe .\scripts\setup_voice.py f5tts` from the project root and restart. Enter the sample transcript in Voice or use local Whisper. Select F5, press **Test TTS** and check the displayed provider. The default order is F5, Kokoro, Piper, local browser speech. Windows voice availability varies. Install an English speech voice under Windows language or speech settings if none is available.
- To verify installed engines, add `-RequireVoice` to the live verification command. This sends a synthetic test turn. Use `-RequireOllama` to additionally require an installed chat model.

## 5. Optional Google accounts

1. In [Google Cloud Console](https://console.cloud.google.com/) create or select a project. Under APIs & Services → Library enable **Gmail API** and **Google Calendar API**.
2. In Google Auth Platform configure Branding, Audience and Data Access. Supply the app and support information. For an external testing project add the Gmail address you will use under Test users.
3. Declare only the scopes you intend to use. Gmail Read uses `gmail.readonly`, Gmail Send uses `gmail.send`, Calendar Read uses `calendar.readonly` and Calendar Write uses `calendar.events`. The scope prefix is `https://www.googleapis.com/auth/`. Rexy also uses `openid` to keep grants tied to the same account.
4. Under Clients create an OAuth client of type **Web application**. Register `http://localhost:8765/oauth/callback` exactly as an authorized redirect URI. Use the same hostname in both places.
5. In `.env` fill `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` and set `GOOGLE_REDIRECT_URI=http://localhost:8765/oauth/callback`. Restart Rexy. Use Auto and turn off Local-only for live connections.
6. In Settings → Permissions click **Connect** separately for each required permission using the same account. Confirm the status. A redirection error usually means a hostname, port or path mismatch. Windows stores tokens using DPAPI for the current user.
7. Pause an individual scope to block it locally. **Revoke** disconnects all four grants after confirmation. Revoke from the Google account as well if remote revocation was unconfirmed. Only approve real sends and calendar changes you actually intend.

## 6. Optional Windows desktop shell

Install Visual Studio Build Tools with Desktop development with C++, a Windows SDK, WebView2 Runtime, and stable Rust for MSVC. Reopen PowerShell. The browser launcher remains the default. Stop it before desktop development. In the first console run `.\Start-Server.cmd` from the project folder. The separate FastAPI server is also required for an installed desktop shell.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_desktop.ps1 -Mode dev
~~~

Stop dev with Ctrl+C. Use the following command to build a Windows NSIS installer.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_desktop.ps1 -Mode build
~~~

The helper uses `npm.cmd ci` with the lockfile, followed by `npm.cmd run tauri dev` or `npm.cmd run tauri build`. Output goes to `client\src-tauri\target\release\bundle\nsis`. The installer contains the shell only. Initial Rust and npm downloads require a network connection. Screen and voice APIs depend on the installed WebView2 runtime. For unsupported permissions, use the browser client.
