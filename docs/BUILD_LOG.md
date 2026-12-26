# Rexy build log

| Step | Status | Files | Verification | Remaining host check |
| --- | --- | --- | --- | --- |
| 0 Foundation | In progress | Root configuration, server/, client/src/lib/ws.ts, scripts/ | FastAPI health with stores absent, live recovery, PostgreSQL 16.2 with pgvector 0.6.2, Redis 7.2.8, repeat startup and browser echo exercised in Linux | Run the included verifier with Windows Docker Desktop |
| 1 Orb and shell | In progress | client/, docs/, PLAN.md, README.md | TypeScript and Vite build, WebGL orb, light and dark themes, chat, onboarding, drawer, settings, sample tables, keyboard controls and CSS fallback exercised in Chromium | Check breathing, theme changes and native Tauri launch on Windows |

The development checks used Python 3.13.14, Node 24 and standalone local test services. The supplied Windows instructions target Python 3.13.14 and the specified Docker images. The Tauri configuration was validated against the bundled CLI schema. PowerShell 5.1, Windows WebView2, the native Rust build and Docker Desktop were not run here. No Windows timings or GPU performance are claimed.

## Local acceptance record

Keep these steps in progress until you confirm the results on your Windows PC. Record the date, verifier exit code, echoed text match, orb motion, theme changes and desktop result. Keep personal data and credentials out of this log. No work beyond Step 1 is included.

## Steps 2–3 · Voice

Integrated microphone input, consent controls, VAD, transcript updates, a recognition-based Rexy wake phrase, optional local model workers, validated reference upload, sentence streaming and cancellation. Storage and original socket checks remain intact. See [voice setup](VOICE.md) and [test report](BUILD_REPORT.md). Work stops at spoken Echo.
