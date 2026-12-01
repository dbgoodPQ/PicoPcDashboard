# Copy the firmware to the Pico and restart it.
# Requires: pip install mpremote
# If the autostart agent task is running it is stopped first (it holds the
# COM port) and started again afterwards. A manually started agent must be
# stopped by hand (Ctrl-C).
# Usage: .\tools\deploy.ps1            (auto-detect)
#        .\tools\deploy.ps1 -Port COM5

param([string]$Port = "auto")

$TaskName = "PicoPcDashboard Agent"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
$wasRunning = $task -and $task.State -eq "Running"
if ($wasRunning) {
    Write-Host "Stopping agent task..."
    Stop-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 1
}

$fw = Join-Path $PSScriptRoot "..\firmware"
Push-Location $fw
try {
    mpremote connect $Port cp -r core drivers apps tests : + cp main.py config.py : + reset
}
finally {
    Pop-Location
    if ($wasRunning) {
        Start-Sleep -Seconds 2   # let the Pico re-enumerate after reset
        Start-ScheduledTask -TaskName $TaskName
        Write-Host "Agent task restarted"
    }
}
