[CmdletBinding()]
param([switch]$AllowDegraded)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run Start-Rexy.cmd first and leave it open.'
}
$flags = @()
if ($AllowDegraded) { $flags += '--allow-degraded' }
& $python (Join-Path $PSScriptRoot 'verify_core.py') @flags
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& npm.cmd --prefix (Join-Path $root 'client') run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output 'PASS  Client build'
Write-Output 'STEPS 4-5 OK'
