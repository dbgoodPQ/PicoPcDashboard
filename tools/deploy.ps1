# Copy the firmware to the Pico and restart it.
# Requires: pip install mpremote   (and the host agent must NOT be running - it holds the COM port)
# Usage: .\tools\deploy.ps1            (auto-detect)
#        .\tools\deploy.ps1 -Port COM5

param([string]$Port = "auto")

$fw = Join-Path $PSScriptRoot "..\firmware"
Push-Location $fw
try {
    mpremote connect $Port cp -r core drivers apps tests : + cp main.py config.py : + reset
}
finally {
    Pop-Location
}
