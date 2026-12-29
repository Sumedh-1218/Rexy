[CmdletBinding()]
param([switch]$Live,[switch]$PublicTools)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$py=Join-Path $root 'server\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'Run scripts\setup_r0_r1.ps1 -PrepareOnly first.' }
$previous=$env:PYTHONUTF8
$public=$env:REXY_R1_PUBLIC_TESTS
function Invoke-RexyPhaseCheck([string[]]$Options) {
    & $py -B @Options
    if ($LASTEXITCODE -ne 0) { throw 'R0/R1 verification stopped. Check the first failure above.' }
}
Push-Location $root
try {
    $env:PYTHONUTF8='1'
    $env:REXY_R1_PUBLIC_TESTS='0'
    Invoke-RexyPhaseCheck @('scripts/scan_repo_secrets.py')
    Invoke-RexyPhaseCheck @('-m','pip','check')
    if (Get-Command docker.exe -ErrorAction SilentlyContinue) {
        & docker.exe compose --profile api config --quiet
        if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
    }
    Invoke-RexyPhaseCheck @('-m','pytest','-q','tests/r01','--ignore=tests/r01/test_online.py','--tb=short')
    & node.exe (Join-Path $PSScriptRoot 'verify_r1_ui.cjs')
    if ($LASTEXITCODE -ne 0) { throw 'R1 React and UI state tests failed.' }
    & (Join-Path $PSScriptRoot 'verify_final_release.ps1') -Live:$Live
    Write-Output 'R0 R1 PREFLIGHT PASS'
    if ($Live) {
        Invoke-RexyPhaseCheck @('scripts/verify_r1_live.py')
        Write-Output 'R0 R1 LIVE PASS'
    }
    if ($PublicTools) {
        Invoke-RexyPhaseCheck @('scripts/verify_r1_live.py','--check-public-policy')
        $env:REXY_R1_PUBLIC_TESTS='1'
        Invoke-RexyPhaseCheck @('-m','pytest','-q','tests/r01/test_online.py','--tb=short')
        Write-Output 'R1 PUBLIC TOOLS 10/10 PASS'
    }
}
finally {
    $env:PYTHONUTF8=$previous
    $env:REXY_R1_PUBLIC_TESTS=$public
    Pop-Location
}
