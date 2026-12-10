param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Services,
    [string]$Distribution = 'Ubuntu'
)
$ErrorActionPreference = 'Stop'
$plan = Get-Content -LiteralPath $Services -Raw | ConvertFrom-Json
$until = [DateTimeOffset]::FromUnixTimeSeconds([long][Math]::Ceiling($plan.keeper_until_unix)).UtcDateTime
$seconds = [Math]::Ceiling(($until - (Get-Date).ToUniversalTime()).TotalSeconds)
if ($seconds -le 0 -or $seconds -gt 7*24*3600+4*3600) { throw 'Invalid approved keeper window' }
if (-not (Test-Path -LiteralPath $Root -PathType Container)) { throw 'Keeper directory does not exist' }
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Cloud32BFinalPower {
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern uint SetThreadExecutionState(uint flags);
}
'@
$hold = [Cloud32BFinalPower]::SetThreadExecutionState([uint32]2147483649)
if ($hold -eq 0) { throw 'Could not request temporary system wakefulness' }
$keeper = $null
try {
    $keeper = Start-Process -FilePath "$env:WINDIR\System32\wsl.exe" -ArgumentList @('-d',$Distribution,'--exec','/usr/bin/sleep',[string]$seconds) -WindowStyle Hidden -PassThru
    while ((Get-Date).ToUniversalTime() -lt $until -and -not (Test-Path -LiteralPath "$Root\keepalive.stop")) {
        if ($keeper.HasExited) { throw 'WSL keep-alive process exited' }
        @{utc=(Get-Date).ToUniversalTime().ToString('o'); until_utc=$until.ToString('o'); windows_pid=$PID; wsl_client_pid=$keeper.Id; temporary_sleep_inhibitor=$true; status='running'; phase=$plan.phase; package_sha256=$plan.package_sha256} |
            ConvertTo-Json | Set-Content -LiteralPath "$Root\keepalive.json" -Encoding UTF8
        Start-Sleep -Seconds 10
    }
} finally {
    if ($null -ne $keeper -and -not $keeper.HasExited) { Stop-Process -Id $keeper.Id }
    [void][Cloud32BFinalPower]::SetThreadExecutionState([uint32]2147483648)
    @{utc=(Get-Date).ToUniversalTime().ToString('o'); windows_pid=$PID; temporary_sleep_inhibitor=$false; status='stopped'; phase=$plan.phase} |
        ConvertTo-Json | Set-Content -LiteralPath "$Root\keepalive-final.json" -Encoding UTF8
}
