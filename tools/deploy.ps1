# Compile the firmware to .mpy, copy it to the Pico and restart it.
# Requires: pip install mpremote mpy-cross==1.29.0.post2
#   (mpy-cross must match the MicroPython version on the Pico)
# core/, drivers/ and apps/ are precompiled on the PC: compiling ~60 KB of
# source on the Pico at boot needs a lot of free RAM and could fail with a
# MemoryError before anything was drawn. main.py and config.py stay plain .py
# so they can be edited directly on the Pico.
# If the autostart agent task is running it is stopped first (it holds the
# COM port) and started again afterwards. A manually started agent must be
# stopped by hand (Ctrl-C).
# Usage: .\tools\deploy.ps1            (auto-detect)
#        .\tools\deploy.ps1 -Port COM5

param([string]$Port = "auto")

$ErrorActionPreference = "Stop"
$fw = (Resolve-Path (Join-Path $PSScriptRoot "..\firmware")).Path
$build = Join-Path $PSScriptRoot "..\build"

# ---- compile ----
if (Test-Path $build) { Remove-Item $build -Recurse -Force }
foreach ($pkg in "core", "drivers", "apps") {
    New-Item -ItemType Directory -Force (Join-Path $build $pkg) | Out-Null
    foreach ($src in Get-ChildItem (Join-Path $fw $pkg) -Filter *.py) {
        $out = Join-Path $build "$pkg\$($src.BaseName).mpy"
        # -s keeps the short path in tracebacks (e.g. "apps/stats.py")
        python -m mpy_cross -s "$pkg/$($src.Name)" -o $out $src.FullName
        if ($LASTEXITCODE -ne 0) { throw "mpy-cross failed on $pkg/$($src.Name)" }
    }
}
Copy-Item (Join-Path $fw "main.py"), (Join-Path $fw "config.py") $build
Write-Host "Compiled firmware to $((Resolve-Path $build).Path)"

# ---- copy ----
$TaskName = "PicoPcDashboard Agent"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
$wasRunning = $task -and $task.State -eq "Running"
if ($wasRunning) {
    Write-Host "Stopping agent task..."
    Stop-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 1
}

Push-Location $build
try {
    # wipe the old package folders first: a leftover .py would be imported
    # instead of the new .mpy. tests/ stays on the PC.
    $ErrorActionPreference = "Continue"
    mpremote connect $Port exec "import os`nfor d in ('core','drivers','apps'):`n  try:`n    for f in os.listdir(d): os.remove(d+'/'+f)`n    os.rmdir(d)`n  except OSError: pass"
    mpremote connect $Port cp -r core drivers apps : + cp main.py config.py : + reset
}
finally {
    Pop-Location
    if ($wasRunning) {
        Start-Sleep -Seconds 2   # let the Pico re-enumerate after reset
        Start-ScheduledTask -TaskName $TaskName
        Write-Host "Agent task restarted"
    }
}
