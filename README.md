# Rexy · R1.1 stabilization candidate

Rexy runs on the local machine. This update keeps the R0/R1 agent loop, approvals, vault, voice stack, UI and launchers. Weather and nutrition lookups report unavailable data without example values. Storage credentials are private to the installation.

## Start on Windows

Use 64-bit Python 3.13, Node 24, Git for Windows and Docker Desktop with Linux containers. For an existing R0/R1 installation, first use the [upgrade and rollback guide](docs/R1_1.md). For a **new** checkout without a previous database or .env, run the setup once.

~~~powershell
Set-Location 'D:\Sumedh\Rexy'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_r0_r1.ps1
~~~

For later starts run `docker compose up -d --wait postgres redis` and `.\Start-Rexy.cmd`. Open [Rexy](http://127.0.0.1:1420/) and check [API health](http://127.0.0.1:8765/health).

See [verification](docs/VERIFICATION.md), [public sources](docs/apis.md), [configuration](docs/CONFIGURATION.md) and [the R0/R1 architecture](docs/R0_R1.md). Keep local settings, voice, data, credentials and backups out of Git. This candidate has no release tag.
