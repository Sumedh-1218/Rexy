[CmdletBinding()]
param([switch]$RequireOllama, [switch]$RequireVoice)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run Start-Rexy.cmd in the merged Rexy folder first.'
}
function Invoke-RexyStepTenCheck([string]$FileName, [string[]]$Flags) {
    & $python -B (Join-Path $PSScriptRoot $FileName) @Flags
    if ($LASTEXITCODE -ne 0) { throw "$FileName failed." }
}
$options = @()
if ($RequireOllama) { $options += '--require-ollama' }
Invoke-RexyStepTenCheck -FileName 'verify_offline.py' -Flags $options
Invoke-RexyStepTenCheck -FileName 'verify_router.py' -Flags @()
if ($RequireVoice) {
    Invoke-RexyStepTenCheck -FileName 'verify_voice.py' -Flags @('--require-local')
}
& npm.cmd --prefix (Join-Path $root 'client') run build
if ($LASTEXITCODE -ne 0) { throw 'Client build failed.' }
Write-Output 'PASS  Client build'
Write-Output 'STEP 10 OK'
