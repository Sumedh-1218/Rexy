# Dependencies and origins

The project follows the supplied Rexy Master Build Specification v2. The environment names, schema, CSV examples and theme variables come from V.1, V.3, V.8 and V.12. The orb shader, app icon, fixtures for the UI, and component implementations were written for Rexy. Tauri CLI generated the ICO and PNG from the included SVG.

| Area | Versions and official sources |
| --- | --- |
| Windows tools | [Python 3.13.14](https://www.python.org/downloads/), [Node.js LTS](https://nodejs.org/), [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/), [Rust](https://rustup.rs/), [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) |
| Services | [pgvector/pgvector:pg16](https://github.com/pgvector/pgvector), [redis:7-alpine](https://redis.io/). These are the specified major-version tags. |
| Server | [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://pypi.org/project/uvicorn/), [websockets](https://pypi.org/project/websockets/), [psycopg](https://pypi.org/project/psycopg/), [redis-py](https://pypi.org/project/redis/), [python-dotenv](https://pypi.org/project/python-dotenv/). Direct pins in server/requirements.txt. |
| Shell | [React](https://react.dev/), [Vite](https://vite.dev/), [TypeScript](https://www.typescriptlang.org/), [Tailwind](https://tailwindcss.com/), [shadcn/ui Button pattern](https://ui.shadcn.com/docs/components/button) using Radix Slot, CVA, clsx and tailwind-merge, [Zustand](https://github.com/pmndrs/zustand) |
| Graphics | [Three.js](https://threejs.org/), [React Three Fiber](https://github.com/pmndrs/react-three-fiber), [Drei shaderMaterial](https://github.com/pmndrs/drei), [Lucide](https://lucide.dev/), [Fontsource](https://fontsource.org/) Inter and JetBrains Mono |
| Desktop | [Tauri 2](https://v2.tauri.app/). Rust dependencies in client/src-tauri/Cargo.toml and npm CLI in client/package.json. |

The npm lockfile records resolved versions and integrity hashes. Fonts are bundled locally by Vite. Fonts use SIL OFL, Lucide uses ISC with upstream icon notices, Three.js and React use MIT, Tauri uses MIT or Apache-2.0. Retain the upstream license notices when redistributing dependency binaries. This is a source archive, without installed dependencies, models or extra runtime downloads.

The npm override for three-mesh-bvh 0.8.3 avoids Drei's deprecated 0.7.x transitive dependency and supports the pinned Three.js version. Rexy imports only the shaderMaterial helper from Drei.

The Windows release pins Vite 6.4.6 and PostCSS 8.5.35 in the manifest and npm lockfile. The launcher installs this lockfile directly.

## Steps 2–3

The supplied Master Build Specification v2, especially II.7, IV.2–3, V.4 and V.10, and the Windows Python 3.13 base define this patch. The original AudioWorklet, Web Speech adapters and socket playback add no npm packages.

- Python packages come from [PyPI](https://pypi.org/). Direct pins live in scripts/setup_voice.py. Transitive wheels are resolved by pip for the host. [faster-whisper 1.2.1](https://pypi.org/project/faster-whisper/1.2.1/) uses [SYSTRAN](https://github.com/SYSTRAN/faster-whisper) CPU int8 inference.
- Model sources are [Systran Tiny](https://huggingface.co/Systran/faster-whisper-tiny), [Base](https://huggingface.co/Systran/faster-whisper-base), [Small](https://huggingface.co/Systran/faster-whisper-small), [Rhasspy Lessac](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/medium), [hexgrad Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) and [SWivid F5](https://huggingface.co/SWivid/F5-TTS). Only files in server/app/voice/models.py are fetched. That file fixes each revision and SHA-256. No example recordings are downloaded.
- [Piper 1.3.0](https://pypi.org/project/piper-tts/1.3.0/) uses GPL licensing. Review the separate Lessac model card and training-data terms before redistribution. [Kokoro 0.9.4](https://pypi.org/project/kokoro/0.9.4/) uses local Misaki/eSpeak phonemization and Apache-2.0 model weights. [F5 1.1.15](https://pypi.org/project/f5-tts/1.1.15/) model weights are CC BY-NC 4.0. Do not assume commercial rights from a code license. Review all upstream notices before distributing any runtime or models.
- The model workers are isolated from FastAPI. F5 and Kokoro use separate torch environments. No upstream web app, hosted inference API, third-party voice recording or unapproved vocoder checkpoint is needed.

## Final release

- [Ollama tags](https://docs.ollama.com/api/tags), [local chat](https://docs.ollama.com/api/chat) and [Gemma 3 catalog](https://ollama.com/library/gemma3) inform model discovery and compatible pull commands. Model sizes and hardware thresholds are recommendations. A saved model or installed environment preference takes priority.
- [OpenRouter free router](https://openrouter.ai/openrouter/free), [Gemini](https://ai.google.dev/gemini-api/docs/api-key) and [Groq](https://console.groq.com/docs/quickstart) are optional. Quotas, model availability and free-tier eligibility depend on the account.
- [Google API activation](https://developers.google.com/workspace/guides/enable-apis), [OAuth client setup](https://developers.google.com/workspace/guides/create-credentials) and [web OAuth](https://developers.google.com/identity/protocols/oauth2/web-server) cover the optional live provider.
- [Web Speech](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition), [media devices](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices) and [notifications](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API) document browser capabilities.
- [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) and [Windows installers](https://v2.tauri.app/distribute/windows-installer/) cover the optional WebView2 shell.
- Original Rexy client and server code. The decision layer and execution boundary were implemented independently. The test inbox, calendar and Pune weather are illustrative. Finance and Health use local data with source labels.

## Device model history

Rexy appends an entry when the local service state or selected model changes. This file ships without development machine records.

- Step 10 | Ollama running | RAM 15.7 GiB | VRAM 8.0 GiB | Recommended gemma3:4b | Selected local templates | https://ollama.com/library

- Step 10 | Ollama running | RAM 15.7 GiB | VRAM 8.0 GiB | Recommended gemma3:4b | Selected gemma3:4b | https://ollama.com/library
