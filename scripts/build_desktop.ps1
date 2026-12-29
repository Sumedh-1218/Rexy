[CmdletBinding()]
param([ValidateSet('dev','build')][string]$Mode='build')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
foreach ($program in @('node.exe','npm.cmd','cargo.exe','rustc.exe')) {
    if (!(Get-Command $program -ErrorAction SilentlyContinue)) {
        throw "Missing $program. Install the prerequisites in docs\CONFIGURATION.md and reopen PowerShell."
    }
}
Push-Location (Join-Path $root 'client')
try {
    if (!(Test-Path -LiteralPath 'src-tauri\tauri.conf.json')) { throw 'Tauri configuration is missing.' }
    if ($Mode -eq 'dev') {
        try { $null=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 4 }
        catch { throw 'Run .\Start-Server.cmd in another window first. Leave port 1420 free.' }
    }
    & npm.cmd ci --no-fund --no-audit
    if ($LASTEXITCODE -ne 0) { throw 'Could not install the locked client packages.' }
    & npm.cmd run tauri $Mode
    if ($LASTEXITCODE -ne 0) { throw 'Tauri failed. Check the Rust MSVC toolchain, Windows SDK and WebView2.' }
    if ($Mode -eq 'build') {
        Write-Output 'Desktop build complete. Run Start-Server.cmd before opening Rexy.'
        Get-ChildItem -Path 'src-tauri\target\release\bundle\nsis\*.exe' -ErrorAction Stop | Select-Object -ExpandProperty FullName
    }
}
finally { Pop-Location }
