[CmdletBinding()]
param([switch]$OfflineTestsOnly, [switch]$RequireVoice)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Start the merged project with Start-Rexy.cmd first.'
}
if ($RequireVoice -and $OfflineTestsOnly) { throw 'Use one switch at a time.' }
function Invoke-RexyVoiceCheck([string]$ScriptName, [string[]]$Flags) {
    & $python -B (Join-Path $PSScriptRoot $ScriptName) @Flags
    if ($LASTEXITCODE -ne 0) { throw "$ScriptName failed." }
}
Invoke-RexyVoiceCheck 'test_accuracy_suite.py' @()
Invoke-RexyVoiceCheck 'verify_voice_transport.py' @()
Invoke-RexyVoiceCheck 'verify_actions.py' @()
Invoke-RexyVoiceCheck 'verify_router.py' @()
& node.exe (Join-Path $PSScriptRoot 'verify_audio.cjs')
if ($LASTEXITCODE -ne 0) { throw 'Audio worklet test failed.' }
if (!$OfflineTestsOnly) {
    Invoke-RexyVoiceCheck 'verify_voice_transport.py' @('--live')
    if ($RequireVoice) {
        Invoke-RexyVoiceCheck 'verify_voice.py' @('--require-local')
    }
    Invoke-RexyVoiceCheck 'report_metrics.py' @()
}
& npm.cmd --prefix (Join-Path $root 'client') run build
if ($LASTEXITCODE -ne 0) { throw 'Client build failed.' }
Write-Output 'PASS  Client build'
Write-Output 'ACCURACY AND VOICE OK'
