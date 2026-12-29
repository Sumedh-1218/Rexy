[CmdletBinding()]
param([switch]$Live,[switch]$RequireOllama,[switch]$RequireVoice)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$python=Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'This update needs the existing Python 3.13 environment. Run Start-Rexy.cmd once to prepare it.'
}
function Invoke-RexyReleaseTest([string]$Name,[string[]]$Options) {
    & $python -B (Join-Path $PSScriptRoot $Name) @Options
    if ($LASTEXITCODE -ne 0) { throw "$Name failed. See the check above." }
}
$previousUtf8=$env:PYTHONUTF8
Push-Location $root
try {
    $env:PYTHONUTF8='1'
    Invoke-RexyReleaseTest 'test_final_release.py' @()
    Invoke-RexyReleaseTest 'verify_offline.py' @('--fixtures-only')
    & (Join-Path $PSScriptRoot 'verify_accuracy_voice.ps1') -OfflineTestsOnly
    Write-Output 'FINAL PREFLIGHT PASS'
    if ($Live -or $RequireOllama -or $RequireVoice) {
        $options=@()
        if ($RequireOllama) { $options=@('--require-ollama') }
        Invoke-RexyReleaseTest 'verify_offline.py' $options
        Invoke-RexyReleaseTest 'verify_voice_transport.py' @('--live')
        Invoke-RexyReleaseTest 'test_final_release.py' @('--live')
        if ($RequireVoice) { Invoke-RexyReleaseTest 'verify_voice.py' @('--require-local') }
        Write-Output 'FINAL LIVE PASS'
    }
}
finally { $env:PYTHONUTF8=$previousUtf8; Pop-Location }
