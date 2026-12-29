[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run Start-Rexy.cmd first and leave its window open.'
}
& $python (Join-Path $PSScriptRoot 'verify_router.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python (Join-Path $PSScriptRoot 'verify_agents.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& npm.cmd --prefix (Join-Path $root 'client') run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output 'PASS  Client build'
Write-Output 'STEPS 6-7 OK'
