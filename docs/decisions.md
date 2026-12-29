# Release decisions

- 2026-12-28 · R1.1 first. PRD v0.2 sections 3, 5 and 13 put stabilization before L1 or R2. No command expansion, language switch, device access or remote binding here.
- 2026-12-28 · Use a ZIP as transport for a Git patch to support the requested Windows handoff. No source dump, private data, automatic commits or release tags.
- 2026-12-28 · Preserve the existing role on upgrade. Moving the current setting is separate from owner-approved credential rotation, which changes a running database.
- 2026-12-28 · Keep provider responses unavailable when evidence fails. Permit one bounded retry for a transient read error, timeout or gateway failure. Respect Retry-After and refuse redirects.
- 2026-12-28 · Use the pinned Python 3.13.18 slim Bookworm container base listed in the official manifest. Retain Python 3.13.14 compatibility for the Windows app.
- 2026-12-28 · Treat the R1.1 gate as open until Windows, Docker, full local history and CI evidence are reviewed. No change to cloud permissions, free-provider policy or token cap. A monthly spend cap is still an owner decision (D11).
