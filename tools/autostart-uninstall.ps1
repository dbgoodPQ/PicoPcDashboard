# Stop and remove the PC agent autostart task.
# Usage: .\tools\autostart-uninstall.ps1

$TaskName = "PicoPcDashboard Agent"

$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $task) {
    Write-Host "'$TaskName' is not installed"
    return
}
Stop-ScheduledTask -TaskName $TaskName
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
Write-Host "Removed '$TaskName'"
