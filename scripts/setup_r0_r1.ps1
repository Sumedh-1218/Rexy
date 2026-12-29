[CmdletBinding()]
param([switch]$PrepareOnly)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$previous=$env:PYTHONUTF8
Push-Location $root
try {
    $env:PYTHONUTF8='1'
    $py=Join-Path $root 'server\.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath '.\Start-Rexy.cmd') -or !(Test-Path -LiteralPath '.\client\package-lock.json')) {
        throw 'Merge into the complete Rexy 1.0 project before setup.'
    }
    if (!(Test-Path -LiteralPath $py)) {
        & python.exe -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,13) else 1)"
        if ($LASTEXITCODE -ne 0) { throw 'Install 64-bit Python 3.13 and reopen PowerShell.' }
        & python.exe -m venv 'server\.venv'
        if ($LASTEXITCODE -ne 0) { throw 'Cannot create the local environment.' }
    }
    & $py -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,13) else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'The existing environment needs Python 3.13.' }
    & $py -B .\scripts\retire_dumps.py
    if ($LASTEXITCODE -ne 0) { throw 'Could not check older generated listings.' }
    & $py -m pip install --disable-pip-version-check -r .\server\requirements-test.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not install the pinned backend and verification packages.' }
    & $py -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Package conflict. See docs\R0_R1.md.' }
    if (Test-Path -LiteralPath '.env') {
        & $py -B .\scripts\storage_env.py --upgrade
    } else {
        & $py -B .\scripts\storage_env.py --new
    }
    if ($LASTEXITCODE -ne 0) { throw 'Storage configuration needs review. See docs\R1_1.md.' }
    if (!(Test-Path -LiteralPath 'client\node_modules\vite\bin\vite.js')) {
        & npm.cmd --prefix .\client ci --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'Install Node and check npm connectivity.' }
    }
    if (Get-Command docker.exe -ErrorAction SilentlyContinue) {
        & docker.exe compose up -d --wait postgres redis
        if ($LASTEXITCODE -ne 0) { Write-Warning 'Storage unavailable. Start Docker Desktop and retry for durable memory.' }
    } else { Write-Warning 'Install Docker Desktop for durable memory.' }
    Write-Output 'R0 SETUP READY'
    if (!$PrepareOnly) { & .\Start-Rexy.cmd }
}
finally { $env:PYTHONUTF8=$previous; Pop-Location }
