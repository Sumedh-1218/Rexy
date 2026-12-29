# Remaining verification and limitations

| Area | Limits and remedy |
| --- | --- |
| Windows | PowerShell 5.1, the Windows launchers, WebView2, MSVC, Rust and NSIS need a Windows host. The Tauri configuration was validated against the installed v2 schema. No installer is supplied. |
| Physical audio | A synthetic microphone and worklet timings cannot establish the latency of a physical device. Test the target microphone, wake phrase, speaker, echo cancellation and interruption using Diagnostics. |
| Offline speech | Browser recognition can require internet. Use the installed Whisper and Piper pair for independent local operation. A valid recording alone cannot clone a voice. |
| Accounts | Live OAuth, Windows DPAPI and provider quotas depend on the owner’s machine and accounts. Verification uses local mocks. Browser and OS notification policies can suppress alerts. |
| Storage | When storage fails, session memory can be temporary and audited changes can be unavailable. Diagnostics shows the affected service. Keep existing Docker volumes. |
| Evidence | R1.1 distinguishes verified weather from unavailable data. Finance uses up to 500 records. Unread Gmail checks up to five threads. Recognition and redaction are fallible. Review every draft and screen region. |
| Security checks | The scanner checks known secret values and patterns in working files, Git index and local logs. Use the explicit history scan for reachable objects. Pattern checks cannot prove that every secret is absent. Avoid sharing raw logs. |
| Custom edits | The installer refuses unrecognized edits to targets or guards. Review and apply the Git patch manually on a branch if needed. See [the evidence ledger](VERIFICATION.md). |
