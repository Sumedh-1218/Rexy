# Rexy 1.0 · Consolidated build report

The release is an incremental merge for Windows Step 9 plus Accuracy & Voice, with or without Step 10. New features do not require an API key. The launcher, actual environment, voice sample, package lock and storage volumes are retained.

## Implementation and evidence

| Stage | Status | Evidence or boundary |
| --- | --- | --- |
| 0 Foundation | Integrated | Loopback HTTP, provider summary, echo, WebSocket ping, PostgreSQL, pgvector and Redis |
| 1 Orb and shell | Integrated | TypeScript and production build, WebGL, CSS fallback, themes and small-screen browser checks |
| 2 Speech input | Integrated | Partial/final transport, wake variants, synthetic microphone and level detection. User device test remains |
| 3 Speech output | Integrated | Verified sentence queue, browser fallback, synthetic echo and barge-in. Real voices require device checks |
| 4 Orchestration | Integrated | Routing for eight agents, manual override, follow-up, clarification, planning and interrupt |
| 5 Memory | Integrated | Confirmation, second-session recall, cancellation, edit and delete in isolated storage |
| 6 Finance and router | Integrated | Evidence-backed cash flow, missing rows, limits, mock rate retries and fallback |
| 7 Specialists | Integrated | All eight routes and role-specific cards. No live external actions during fixture tests |
| 8 Actions | Integrated | Mock scope flow, draft edit, approval, cancellation, stale revision, expiry and audit |
| 9 Perception | Integrated | Ephemeral sample image, local highlights, layout detection and consent flow |
| Accuracy & Voice | Integrated | 20 deterministic cases, counters, instant command grammar, partial plan reuse and revision |
| 10 Offline mode | Integrated | Loopback model inventory, hardware recommendations, 60-second polling, template fallback and simulated provider recovery |
| Dark Orange UI | Integrated | WebGL molten orb, responsive glow and state handling. Light shader retained |
| 11 Setup and support | Integrated | Four screens, confirmed name, voice sample path, permissions, notification opt-in, configuration status and Daily Briefing |
| Diagnostics | Integrated | 13 rows, troubleshooting, copy summary, input, output and timing checks |
| Desktop | Build-ready configuration | Tauri 2 schema checked. Windows compilation and signing were not performed |

Testing used disposable local services and blank keys. Browser tests used Chromium, a synthetic audio input and software rendering. The isolated worklet muted synthetic interruption at 79 ms at 44.1 kHz and 67 ms at 48 kHz. These figures exclude device buffering and server cancellation. On-device targets are 200 ms for barge-in and 1500 / 2000 ms for first online / local audio. View actual samples in System Status.

## Running and configuration

Launch `.\Start-Rexy.cmd` in `D:\Sumedh\Rexy`. Open http://127.0.0.1:1420/. Run `scripts\verify_final_release.ps1` before launch and again with `-Live` afterwards. Only the optional stronger checks require specific models.

Use [CONFIGURATION.md](CONFIGURATION.md) as the single setup checklist. It covers free provider keys in the project-root `.env`, automatic Ollama selection, local voice, the Google Web application callback and individual scope grants. The service endpoints are `/health`, `/health/providers`, `/ws`, `/api/diagnostics`, `/api/briefing` and `/api/metrics/recent`. [BLOCKERS.md](BLOCKERS.md) describes limitations. [SOURCES.md](SOURCES.md) records the local model choice.

## Five-minute demo

1. In Auto, hold Space and ask “What is cashflow and how do I control it?” If voice is unavailable, type it. Verify the Finance mascot, task, sourced table and three controls. With an empty ledger, expect an import suggestion.
2. Check that Gmail Send is Mock. Ask “Check my email and draft replies to anything urgent.” Edit one mock draft, review the new preview, approve it and cancel the other. Inspect Audit. Do not perform this demo against live recipients.
3. In Settings → Offline switch to Offline. Check the amber badge and the single switch notice if speech is available. Test an installed model or observe local templates. Restore Auto.
4. Press Ctrl+Shift+S. Choose the mock spreadsheet, analyze it and inspect the highlighted region and source. Close the card.
5. Say “My dining cap is 5000 per month.” If you want that fact, approve the preview. Create a new chat and ask for the dining cap. Check the memory chip and remove the fact afterwards if it was for demonstration only.
6. Open Daily Briefing by voice or button. Inspect priorities, source labels, mail count, cash flow and activity rings. Run the self-check and copy its summary.
