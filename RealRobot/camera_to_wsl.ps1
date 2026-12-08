# Give the RealSense camera to WSL (run in PowerShell as Administrator).
# Usage:  powershell -ExecutionPolicy Bypass -File C:\UnityProjects\PerceptionTestHDRP\RealRobot\camera_to_wsl.ps1
# Leave this window open: it keeps re-attaching the camera after it resets.

$line = usbipd list | Select-String "8086:" | Select-Object -First 1
if (-not $line) {
    Write-Host "RealSense not found. Check the USB cable, then run again." -ForegroundColor Red
    exit 1
}
$busid = ($line.ToString().Trim() -split "\s+")[0]
Write-Host "RealSense found at BUSID $busid" -ForegroundColor Green

if ($line.ToString() -match "Not shared") {
    usbipd bind --busid $busid
}
Write-Host "Starting WSL..."
wsl -e true
Write-Host "Attaching to WSL (keep this window open, Ctrl+C to stop)..." -ForegroundColor Green
usbipd attach --wsl --busid $busid --auto-attach
