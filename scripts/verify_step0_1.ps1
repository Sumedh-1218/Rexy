[CmdletBinding()]
param([switch]$AllowDegraded)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Missing server environment. Follow the setup steps in README.md.'
}
$flags = @()
if ($AllowDegraded) { $flags += '--allow-degraded' }
& $python (Join-Path $PSScriptRoot 'verify.py') @flags
exit $LASTEXITCODE
