[CmdletBinding()]
param(
    [ValidateSet('Preflight','Live','PublicTools','Docker','History')]
    [string]$Check = 'Preflight'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'server\.venv\Scripts\python.exe'
$report = Join-Path $root 'docs\VERIFICATION.md'
if ($env:OS -ne 'Windows_NT') { throw 'Record Windows checks on the Windows host.' }
if (!(Test-Path -LiteralPath $report -PathType Leaf) -or !(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Apply R1.1 and prepare Python 3.13 with scripts\setup_r0_r1.ps1 -PrepareOnly.'
}
$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes("Rexy R1.1 $env:COMPUTERNAME")
    $machine = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').Substring(0,10)
} finally { $sha.Dispose() }
$state = 'FAIL'
$label = $Check
$prior = $env:PYTHONUTF8
$skips = 0
Push-Location $root
try {
    $env:PYTHONUTF8 = '1'
    if ($Check -eq 'History') {
        & $python -B .\scripts\scan_repo_secrets.py --history
        if ($LASTEXITCODE -ne 0) { throw 'Review history privately. Do not push or tag.' }
        $label = 'S-06 Git history and index'
    } elseif ($Check -eq 'Docker') {
        if (!(Get-Command docker.exe -ErrorAction SilentlyContinue)) { throw 'Open Docker Desktop.' }
        $socket = New-Object System.Net.Sockets.TcpClient
        try {
            try { $socket.Connect('127.0.0.1',8765) } catch [System.Net.Sockets.SocketException] {}
            if ($socket.Connected) { throw 'Stop the native or container API on 8765 before this test.' }
        } finally { $socket.Dispose() }
        & docker.exe compose --profile api config --quiet
        if ($LASTEXITCODE -ne 0) { throw 'Check local storage settings.' }
        try {
            & docker.exe compose --profile api up -d --build --wait --wait-timeout 180
            if ($LASTEXITCODE -ne 0) { throw 'Check Desktop host networking and the storage password.' }
            $reply = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 6
            if ($reply.status -ne 'ok') { throw 'Container API did not report healthy storage.' }
        } finally {
            & docker.exe compose --profile api stop app
            if ($LASTEXITCODE -ne 0) { throw 'Check container status. Stop app before the native launch.' }
        }
        $label = 'S-03 container build and health'
    } else {
        $flags = @{}
        if ($Check -eq 'Live') { $flags.Live = $true }
        if ($Check -eq 'PublicTools') { $flags.PublicTools = $true }
        $expected = @{Preflight='R0 R1 PREFLIGHT PASS';Live='R0 R1 LIVE PASS';PublicTools='R1 PUBLIC TOOLS 10/10 PASS'}
        $seen = $false
        & .\scripts\verify_r0_r1.ps1 @flags | ForEach-Object {
            if ("$_" -eq $expected[$Check]) { $seen = $true }
            if ("$_" -match '^SKIP\s') { $skips++ }
            Write-Output $_
        }
        if (!$seen) { throw 'Preflight result missing.' }
        $label = "S-02 $Check"
    }
    $state = 'PASS'
} finally {
    $env:PYTHONUTF8 = $prior
    Pop-Location
    $when = [DateTime]::UtcNow.ToString('yyyy-MM-dd HH:mm:ss')
    $line = "- $when UTC | Windows $machine | $label | $state | optional skips $skips"
    [IO.File]::AppendAllText($report, $line + [Environment]::NewLine, [Text.UTF8Encoding]::new($false))
    Write-Output $line
}
