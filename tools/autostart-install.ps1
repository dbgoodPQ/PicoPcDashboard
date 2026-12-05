# Register the PC agent to start automatically when you sign in to Windows.
# Creates a per-user Task Scheduler task (no admin needed) running
# pythonw.exe host\agent.py (no console window), then starts it now.
#
# Usage: .\tools\autostart-install.ps1
# Log:   %LOCALAPPDATA%\PicoPcDashboard\agent.log

$ErrorActionPreference = "Stop"
$TaskName = "PicoPcDashboard Agent"

$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { throw "python.exe not found on PATH" }
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "pythonw.exe not found next to $python" }

$hostDir = (Resolve-Path (Join-Path $PSScriptRoot "..\host")).Path
$agent = Join-Path $hostDir "agent.py"

& $python -c "import psutil, serial" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "Missing packages. Run: python -m pip install -r host\requirements.txt"
}

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$agent`"" -WorkingDirectory $hostDir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings `
    -Description "Records what the Pico PC Dashboard prints (crash and debug log)" -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "Installed and started '$TaskName'"
Write-Host "  runs: $pythonw `"$agent`""
Write-Host "  log:  $env:LOCALAPPDATA\PicoPcDashboard\agent.log"
