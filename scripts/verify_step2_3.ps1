[CmdletBinding()]
param([switch]$RequireLocal, [switch]$AllowDegraded)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run Start-Rexy.cmd first and leave its window open.'
}
$flags = @()
if ($AllowDegraded) { $flags += '--allow-degraded' }
& $python (Join-Path $PSScriptRoot 'verify.py') @flags
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& node.exe (Join-Path $PSScriptRoot 'verify_audio.cjs')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$flags = @()
if ($RequireLocal) { $flags += '--require-local' }
& $python (Join-Path $PSScriptRoot 'verify_voice.py') @flags
exit $LASTEXITCODE
