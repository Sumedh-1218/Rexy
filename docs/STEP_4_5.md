# Rexy Core and Memory

This overlay targets the merged Windows Python 3.13 build with Steps 2–3, UI overhaul and bot polish. Stop Rexy with Ctrl+C in its launcher. Leave Docker Desktop running. Keep a copy of any personal code changes before replacing the listed files. The launcher, .env, assets, model files, installed packages and Docker volumes are excluded.

## Apply in Windows PowerShell 5.1

Save the ZIP in Downloads. In the first window run

```powershell
Set-Location 'D:\Sumedh\Rexy'
Expand-Archive -LiteralPath "$HOME\Downloads\rexy-step-4-5.zip" -DestinationPath 'D:\Sumedh\Rexy' -Force
.\Start-Rexy.cmd
```

Keep it open. Use [Rexy](http://127.0.0.1:1420/) and refresh an old tab with Ctrl+F5. The launcher applies migration 0002 after the original schema under a PostgreSQL transaction and advisory lock. Existing rows stay in place. The default owner label Friend becomes Sumedh Nikam.

In a second window run

```powershell
Set-Location 'D:\Sumedh\Rexy'
Invoke-RestMethod 'http://127.0.0.1:8765/health'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step4_5.ps1
```

Expect status ok, CORE CHECKS OK and STEPS 4-5 OK. The verifier uses a unique temporary favorite and removes it. It cancels its own private candidate. Normal test turns, traces and audit metadata remain. It never clears your memory. Append -AllowDegraded only for an intentional storage outage test. For an extra voice regression check run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_step2_3.ps1`.

## Acceptance

1. In Auto, ask “What is cashflow and how do I control it?” Look for Finance, a task window and an entry in Tasks. In Full Chat inspect the three controls, source, balances, transaction rows, sparkline and expandable execution trace. With the four unmodified sample rows, inflows are ₹85,000, outflows ₹19,770 and net change ₹65,230. The card uses up to 500 recent PostgreSQL transactions or the clearly labeled sample CSV. The original Data Vault remains a sample view.
2. Lock Coding and ask about cash flow. The agent stays Coding. Return to Auto and try “Show schedule and check my inbox”. Both specialists should appear in the reply. The calendar and inbox are mocks. “???” triggers a single clarification.
3. Use “My dining cap is 5000 per month” if you want that preference saved. Choose New conversation or reload. Ask “What is my dining cap?” Expect 5000 per month with a Memory used chip. This updates an existing dining cap, so use the automated throwaway test if you want to preserve a real cap.
4. In Settings → Memory, edit the cap and repeat the question. Delete it and ask again. Test “My salary is 12345” with fictional data only. Review, edit and discard the candidate or explicitly approve it. Private recall starts off. Toggle it to use confirmed values. Test Export JSON locally. Use Clear memory only if you intend to erase the owner’s saved memory and conversations.
5. Test both themes and Auto, mascot positioning and Co-Pilot. Hold Space outside an input and ask about cash flow. Test wake listening with “Rexy, show schedule”. Esc and barge-in should stop playback. The existing voice reference and audio transport are reused.

## Behavior and boundaries

- The loopback API uses port 8765. Core runs deterministic local skills. LOCAL is accurate even with provider keys configured. Online model selection, Ollama generation and expanded specialist integrations belong to later steps. No real email, calendar write, command execution or screen capture occurs. Mock approvals only record a decision.
- The async planner scores all eight specialists. Confidence below 0.55 asks one question. A manual lock selects one specialist. Explicit memory commands and permission checks still apply. Execution traces show stages, confidence scores, tools, timing and memory sources. The token count is a word estimate.
- WebSocket /ws accepts user_message with text and mode text or voice, plus optional agent slug, request_id and conversation_id. Omit the conversation ID for the current connection. new_conversation starts another. State, routing, step, token, approval_request and final message events precede voice playback when requested. interrupt cancels pending output. A turn already committed to storage remains in history. Echo and ping still work.
- Local routes under /api include memory, memory/export, memory/{id}, settings, conversations, conversations/{id}/messages, agent_runs, agent_runs/{id}, audit_log, approvals and approvals/{id}/decide. Send X-Rexy: core for changes. The voice routes keep their original header. This is a single-owner app with no network login. Keep it bound to loopback.
- Redis working context expires after one hour with a process-local fallback. Episodes use 384-dimensional pgvector similarity and lexical matching, up to three matches. Without PostgreSQL, temporary facts and conversations last only while the fallback process is active. They do not merge into recovered PostgreSQL. Export before recovery if needed. Sensitive saves and full erasure require PostgreSQL.
- A dining cap is a non-sensitive budgeting preference. Explicit patterns recognize names, goals, preferences, recurring topics and private facts. Detected private turns are masked in server message history and excluded from episodes. At most 32 pending requests stay in server RAM for up to 10 minutes. The current tab can still display your words. Detection is heuristic. Never enter secrets. Local storage and exported JSON can contain unencrypted personal data.
- Editing or deleting a fact removes linked saved turns and resets working context. Settings → Privacy clears the current tab. Settings → Memory → Clear memory removes the owner's facts, episodes, chats, linked runs, pending reviews and working context. It retains the owner, voice, sample tables, audit metadata and other settings. Close or refresh other tabs to remove their in-memory copies.

## Optional local embeddings

No new installation is required for offline routing. The default lexical-v1 encoder uses normalized feature hashing and a deterministic vocabulary. For neural similarity, use an authorized local copy of google/embeddinggemma-300m in data\embeddinggemma-300m with its full Sentence Transformers configuration, tokenizer and weights. Only use the publisher source allowed by Part IV.3 and follow its license. No remote code or automatic model downloads are enabled. With the launcher stopped and the files in place, install the optional package from PyPI.

```powershell
Set-Location 'D:\Sumedh\Rexy'
.\server\.venv\Scripts\python.exe -m pip install "sentence-transformers==5.1.1"
.\server\.venv\Scripts\python.exe -m pip check
.\Start-Rexy.cmd
```

Check Settings → Memory for embeddinggemma-300m-384. If unavailable, lexical-v1 stays active. The local encoder normalizes the first 384 dimensions and tags each stored vector by encoder. Older episodes remain available for lexical lookup. The application does not call external embedding APIs.
