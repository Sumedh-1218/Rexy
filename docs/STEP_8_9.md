# Rexy · Actions and screen review

Apply to the verified Windows Step 7 tree. This overlay keeps the launcher, .env, models, voice sample, client dependencies and Docker volumes in place. It adds a transactional migration on first startup. Keep a current backup of your Step 7 folder and database. Stop the old launcher with Ctrl+C before extracting.

## Install and check

Use Windows PowerShell 5.1 in a regular account. The first check needs the existing Step 7 virtual environment and installed client packages. It runs the real approval graph against an isolated mock owner, tests Windows encryption with random bytes and builds the client.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
Expand-Archive -LiteralPath "$HOME\Downloads\rexy-step-8-9.zip" -DestinationPath 'D:\Sumedh\Rexy' -Force
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step8_9.ps1
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed. Check the first error above.' }
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and retry.' }
.\Start-Rexy.cmd
~~~

Open http://127.0.0.1:1420/ and refresh with Ctrl+F5. In a second PowerShell tab run the following. Keep the browser idle during verification. The live check creates local chat/trace records and cancels its own mock drafts. It does not approve live actions, read a connected Google inbox, use a screen or change an appointment. Enable the default specialists and allow mock Email Read/Send first.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step8_9.ps1 -Live
Invoke-RestMethod 'http://127.0.0.1:8765/health'
Invoke-RestMethod 'http://127.0.0.1:8765/api/audit_log?limit=10' | ConvertTo-Json -Depth 4
~~~

Expected final lines are STEPS 8-9 OK and LIVE CHECKS OK. The first check also prints PASS  Windows DPAPI round trip. The health status is ok when both stores are available. An obsolete Compose version warning from Step 0 is harmless.

## Acceptance in mock mode

Keep both Google variables blank for these tests. Choose Auto in the mascot picker. Use Full Chat to see the cards.

1. Ask “Check my email and draft replies to anything urgent”. Expect Comms, two separately timed requests and a visible Mock label. Edit the body of the first draft, choose Review changes, inspect the updated preview and approve once. Reject the second. No delivery occurs. Data Vault → Audit and System Status → View audit log show the decisions. Expand a row to check the approval ID and hash. Edits generate a new pending hash. A short executing entry records the dispatch boundary.
2. Ask “Schedule dentist next Tuesday 4pm”. Check the date, 16:00–16:30 IST, title, guests and location. Approve. Daily Ops refreshes. Ask again to see conflict handling, then cancel. Try “Move dentist next Tuesday 5pm” and “Cancel dentist”. Approve each only to change the mock event. Names must match one editable event. The parser uses the next occurrence of the weekday. Use the editor to set guests and location.
3. Try “Write a note: Sunday meeting” or “Run python squares.py”. No journal write or fixed demo execution occurs before approval. Delete, run and other immutable previews allow approval or cancellation. Arbitrary filesystem writes and shell commands stay unavailable.
4. Leave one request open for 60 seconds. It should close with cancelled status. Under Settings → Permissions choose another timeout for future requests. Start triage again, then press Esc, use Stop all or say “Rexy, stop” with voice input active. Typing “Rexy, stop” in chat also works. During a review, type it outside the edit fields or use Esc. Pending requests cancel. Stopping cannot retract a request already sent to a provider. Check external state before retrying a failed or unknown action.
5. Press Ctrl+Shift+S, choose Screen, or say “Look at my screen and tell me what's wrong with this spreadsheet”. Select Share one frame and choose a window. The browser may require a click. Paste, drop or select a PNG, JPEG or WebP if the chooser is unavailable. The desktop client tries the capture_screen_once bridge when supplied by a host and otherwise uses the same browser flow. No desktop rebuild or native plugin is included.
6. Try Use current screen preview · mock → Analyze sample. The generated sheet has a known zero divisor. Expect Screen/Vision, a D4 highlight, #DIV/0!, an IF guard, task entry and result chips. Fix formula offers guidance. It never edits the sheet. A real screenshot is analyzed independently and can return no boxes when evidence is weak.
7. Use Settings → Permissions to turn on blur. A real preview blurs its top 12%. Drag over additional private areas. Choose Analyze locally. Check that the full-size preview goes away after analysis and the smaller image expires after 45 seconds. An unused frame expires after 90 seconds. Raw images, OCR and screen answers stay out of saved chat, memory and audit. The screen question is recorded as a private turn. Findings stay in the open chat until you clear it or refresh.
8. Confirm System Status shows connected WebSocket and healthy stores. Ask “What is cashflow and how do I control it?” and confirm Finance and three controls. Try a personal preference and recall it in a new conversation. Test the three themes, mascot drag, edge peek, manual lock, Co-Pilot, Tasks, SPACE, wake phrase, preview and speech interruption. The original WAV must be named assets/voice/reference.wav for cloning. A differently named recording is listed in Voice for review but cannot be cloned. Use Save reference only with an authorized recording.

## Optional real Google access

1. In your own Google Cloud project, enable Gmail API and Google Calendar API, configure the OAuth consent screen and add the owner as a test user if needed. Create a Desktop app OAuth client. Keep its credentials private. Never paste them into chat or commit .env.
2. Edit the existing GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET entries in the root .env. Set GOOGLE_REDIRECT_URI=http://127.0.0.1:8765/oauth/callback on its own line. The original localhost callback is accepted as well. Leave SERVER_HOST at 127.0.0.1. Restart Rexy. Use Auto or Online in Models and disable Local-only only when you want external access.
3. Under Settings → Permissions connect each needed capability separately. Each request includes openid to check the same opaque account identifier, plus just one service scope. Email Read requests gmail.readonly, Email Send requests gmail.send, Calendar Read requests calendar.readonly, and Calendar Write requests calendar.events. Calendar changes require both permissions to recheck conflicts. Real replies require a live read grant. Use the same Google account for each connection. Refresh the panel after consent.
4. The callback uses a one-use state with a five-minute deadline and PKCE. Windows DPAPI protects the token file at %LOCALAPPDATA%\Rexy\google.dpapi for the signed-in Windows user. Tokens do not enter browser storage, logs or audit payloads. Pause blocks a capability inside Rexy. Revoke clears all Google tokens and attempts project-wide revocation. If offline or unconfirmed, remove Rexy from the Google account's connections page as well. Browser site permissions require separate revocation in the browser.
5. The live connector inspects up to five recent unread inbox threads using metadata and snippets. It uses urgency keywords. Review the original thread before sending. With PII redaction on, type the full recipient in the review editor when needed. Approval of a LIVE preview can send a real email or notify Calendar attendees. Mock previews never become live after a connection change. The live calendar uses the primary calendar, the next 60 days for Daily Ops and a fresh target-time check before writes. Only individually owned, timed, non-recurring events with a complete guest list can be changed. Mock events live in PostgreSQL when available. In degraded mode simulations are temporary and live mutations are blocked.

## Screen analysis and privacy

Local analysis uses a loaded OLLAMA_VISION_MODEL or Tesseract on PATH or in Program Files\Tesseract-OCR. Without either, the browser detects long grid edges and estimates table dimensions. A mock label distinguishes that path. It does not read cell contents. Cloud vision requires a one-request opt-in on the preview and an eligible free OpenRouter or Gemini configuration under the existing model controls. Image and question may reach more than one eligible provider during fallback. Providers may retain data. If the image includes personal data, mask it or keep the request local. Pattern detection and blur cannot guarantee anonymity.

## Integration contract

Run one owner process. REST writes require X-Rexy: core and an approved local origin. For /ws send watch_actions to subscribe to review resolution and expiry notifications. Existing user_message, interrupt, state, routing, token, message and voice flows remain supported. To cancel all, send an interrupt with cancel_pending true. An ordinary interrupt stops output only, so switching voice providers does not discard a review.

GET /api/approvals?status=pending returns the current previews. Use POST /api/approvals/{id}/decide or a WebSocket approval frame with approval_id and decision. Edits accept edited fields, return a new revision and require a separate approval using that revision. The UI also submits the preview's payload_hash. Both are checked when supplied. Edits never restart the clock. Unknown fields, stale versions, duplicate approvals, changed provider bindings and disabled agents fail closed. GET /api/audit_log?limit=100 returns metadata. The database stores a redacted action_json with field names and a digest. Full drafts remain in process memory during review. Restart cancels unresolved previews and flags interrupted dispatches as unknown. No automatic replay.

Manual settings, voice file selection and direct Memory viewer controls are owner operations. The existing non-sensitive memory extraction remains enabled. Sensitive facts and agent-proposed writes use the gate. Keep the local account trusted and never forward the loopback ports.

## Reference links

- [Google Desktop OAuth and revocation](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) and [sending mail](https://developers.google.com/workspace/gmail/api/guides/sending)
- [Calendar permissions](https://developers.google.com/workspace/calendar/api/auth) and [event queries](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)
- [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)
- [Display capture](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia)
