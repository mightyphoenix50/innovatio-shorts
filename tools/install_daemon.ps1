# Removes the old Telegram approval listener from this PC. Approvals are gone: Shorts are now scheduled on
# YouTube automatically by the "Produce episodes" GitHub workflow, so nothing needs to run here.
# Run (from the project root):   powershell -ExecutionPolicy Bypass -File tools\install_daemon.ps1 -Remove
param([switch]$Remove)
$ErrorActionPreference = "Stop"
$taskName = "YT Shorts approval daemon"

Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -like "*telegram_daemon.py*" } |
    ForEach-Object { Write-Host "Stopping running listener (PID $($_.ProcessId))"; Stop-Process -Id $_.ProcessId -Force }
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}
Write-Host "Removed. Nothing needs to run on this PC any more."
