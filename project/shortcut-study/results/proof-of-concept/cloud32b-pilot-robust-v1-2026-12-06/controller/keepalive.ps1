$ErrorActionPreference = 'Stop'
$root = '\\wsl.localhost\Ubuntu\home\yehia\ece750-work\project\shortcut-study\assets\runtime\cloud32b-pilot-robust-v1-20261206\run-01\keeper'
$until = (Get-Date).ToUniversalTime().AddHours(10)
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Cloud32BPower {
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern uint SetThreadExecutionState(uint flags);
}
'@
$hold = [Cloud32BPower]::SetThreadExecutionState([uint32]2147483649)
if ($hold -eq 0) { throw 'Could not request temporary system wakefulness' }
$keeper = $null
try {
    $keeper = Start-Process -FilePath "$env:WINDIR\System32\wsl.exe" -ArgumentList @('-d','Ubuntu','--exec','/usr/bin/sleep','36000') -WindowStyle Hidden -PassThru
    while ((Get-Date).ToUniversalTime() -lt $until -and -not (Test-Path "$root\keepalive.stop")) {
        if ($keeper.HasExited) { throw 'WSL keep-alive process exited' }
        @{utc=(Get-Date).ToUniversalTime().ToString('o'); until_utc=$until.ToString('o'); windows_pid=$PID; wsl_client_pid=$keeper.Id; temporary_sleep_inhibitor=$true; status='running'} |
            ConvertTo-Json | Set-Content -LiteralPath "$root\keepalive.json" -Encoding UTF8
        Start-Sleep -Seconds 10
    }
} finally {
    if ($null -ne $keeper -and -not $keeper.HasExited) { Stop-Process -Id $keeper.Id }
    [void][Cloud32BPower]::SetThreadExecutionState([uint32]2147483648)
    @{utc=(Get-Date).ToUniversalTime().ToString('o'); windows_pid=$PID; temporary_sleep_inhibitor=$false; status='stopped'} |
        ConvertTo-Json | Set-Content -LiteralPath "$root\keepalive-final.json" -Encoding UTF8
}
