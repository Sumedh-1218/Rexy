[CmdletBinding()]
param([switch]$Live)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Existing Step 7 environment missing. Run Start-Rexy.cmd first.'
}
$check = Join-Path $PSScriptRoot 'verify_actions.py'
if ($Live) {
    & $python -B $check --live
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    & $python -B $check
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & npm.cmd --prefix (Join-Path $root 'client') run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Output 'PASS  Client build'
    Write-Output 'STEPS 8-9 OK'
}
