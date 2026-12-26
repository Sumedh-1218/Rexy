# Rexy development plan

| Step | Scope in this archive | Acceptance |
| --- | --- | --- |
| 0 · Foundation | Loopback server, WebSocket, PostgreSQL with pgvector, Redis, first-boot samples and clients | Both stores ready, both health routes respond, WebSocket echo matches from Full Chat |
| 1 · Orb and shell | Seven orb states, three theme choices, accessible controls, eight agent previews, sample workspace and four setup screens | Build succeeds, shell opens, orb breathes, theme changes and visual controls respond |
| 2 · Voice in | WebAudio VAD, hold Space, hands-free phrase detection, Whisper and optional browser recognition | Transcript updates and feeds the existing local socket |
| 3 · Voice out | Sentence playback, authorized reference upload, local voices and browser fallback | Hear Echo, measure first audio and interrupt with speech or Esc |

Stop after Step 3. Keep the typed and spoken Echo until the next authorized step. No agent inference, new database schema, screen capture or account integrations are part of this release. See [device tests](docs/VOICE.md).
