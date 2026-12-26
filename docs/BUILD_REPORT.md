# Voice build report · Steps 2–3

The baseline was Rexy-Windows-Complete-0-1.zip. The provided master source was the PDF version of Master Build Specification v2. Scope ends at spoken Echo. No model or private audio is included.

## Tested in a Linux runner

- CPython 3.13.14, Node 24, Vite production build and Chromium 138. Postgres 16 with pgvector and Redis 7 were run as local services. Healthy and degraded storage were exercised. Original WebSocket Echo, ping, state and interrupt checks passed.
- Installed Whisper Tiny and Piper Lessac in a separate environment. Verified SHA-256 and loaded both offline. Piper generated a WAV that Whisper transcribed. In the last local run the first preview chunk arrived over the socket in 185 ms. The Chromium preview scheduled its first buffer in 985 ms, below the 1500 ms target on this runner.
- Synthetic microphone fed into real WebAudio capture, VAD, Whisper, socket, Piper and playback. The partial transcript was “Good morning”. The final was “Good morning, this is a test of the microphone.” Wake input “Rexy, tell me about the weather today” produced the Echo “tell me about the weather today.” Escape returned to idle and released the track. A synthetic voice during playback triggered mute. The worklet tests measured 53 ms at 44.1 kHz and 54 ms at 48 kHz with the fixed test signal. Explicit stop muted the next render block.
- A separate no-model run checked the browser consent UI, typed and spoken Echo, onboarding upload with a generated WAV and the two-sentence preview using browser speech test doubles. Invalid WAV, untrusted origin and out-of-folder reference settings were rejected.
- The optional Kokoro and F5 package sets were dependency-resolved for Windows x64 Python 3.13. Their full synthesis, clone fidelity, cold-start latency and Windows device output were not tested. F5 uses local Griffin-Lim and may be slower and less natural than the original neural decoder.

## Still requires the Windows device

Run the PowerShell wrapper and the device checklist in VOICE.md. The tests here used the wrapper's Python and Node commands directly. Native Windows speech recognition, installed voices, microphone quality, acoustic latency, keyboard-to-device latency, echo cancellation and Tauri WebView behavior depend on the user's device. No physical sub-200 ms claim is made. Check each provider independently.
