# Put the dashboard on the Pico and restart it.
#
#   .\tools\deploy.ps1           Development: compile core/, drivers/ and apps/
#                                to .mpy and copy them (plus main.py, config.py).
#   .\tools\deploy.ps1 -Frozen   Release: build a MicroPython firmware with
#                                core/, drivers/ and apps/ frozen in (Docker,
#                                see build_firmware.ps1), flash it, and copy only
#                                main.py and config.py. Frozen code runs from
#                                flash and leaves the most RAM free.
#   -Port COM5                   instead of auto-detecting the Pico
#   .\tools\deploy.ps1 -SetTime  Only copy the PC's time to the clock module
#                                (e.g. after a daylight saving change).
#
# Every deploy also copies the PC's local time to the clock module (DS3231).
#
# Files on the Pico's filesystem are imported before frozen ones, so a
# development deploy on top of a frozen firmware overrides it (handy while
# iterating); -Frozen removes those files again.
# Why compile at all: compiling ~60 KB of source on the Pico at boot needs a
# lot of free RAM and could fail with a MemoryError before anything is drawn.
#
# Requires: pip install mpremote mpy-cross==1.29.0.post2
#   (mpy-cross must match the MicroPython version on the Pico)
# The autostart agent task holds the COM port: it is stopped first and started
# again afterwards. A manually started agent must be stopped by hand (Ctrl-C).

param([string]$Port = "auto", [switch]$Frozen, [switch]$SetTime)

function Get-SetTimeCode {
    # Python run on the Pico: the PC's local time, taken right before sending
    $t = Get-Date
    "from core.rtc import set_now; set_now($($t.Year), $($t.Month), $($t.Day), $($t.Hour), $($t.Minute), $($t.Second))"
}

$ErrorActionPreference = "Stop"
$fw = (Resolve-Path (Join-Path $PSScriptRoot "..\firmware")).Path
$build = Join-Path $PSScriptRoot "..\build"
$uf2 = Join-Path $build "picodash-firmware.uf2"
$Packages = "core", "drivers", "apps"

# ---- compile / build ----
if ($SetTime) {
    # nothing to build
}
elseif ($Frozen) {
    & (Join-Path $PSScriptRoot "build_firmware.ps1")
}
else {
    foreach ($pkg in $Packages) {
        $dir = Join-Path $build $pkg
        if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
        # includes sub-packages such as apps/offroad/
        foreach ($src in Get-ChildItem (Join-Path $fw $pkg) -Filter *.py -Recurse) {
            $rel = $src.FullName.Substring($fw.Length + 1).Replace("\", "/")
            $out = Join-Path $build ($rel -replace "\.py$", ".mpy")
            New-Item -ItemType Directory -Force (Split-Path $out) | Out-Null
            # -s keeps the short path in tracebacks (e.g. "apps/clock.py")
            python -m mpy_cross -s $rel -o $out $src.FullName
            if ($LASTEXITCODE -ne 0) { throw "mpy-cross failed on $rel" }
        }
    }
    Write-Host "Compiled firmware to $((Resolve-Path $build).Path)"
}
Copy-Item (Join-Path $fw "main.py"), (Join-Path $fw "config.py") $build

# ---- copy ----
$TaskName = "PicoPcDashboard Agent"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
$wasRunning = $task -and $task.State -eq "Running"
if ($wasRunning) {
    Write-Host "Stopping agent task..."
    Stop-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 1
}

function Wait-Until([scriptblock]$cond, [int]$seconds, [string]$what) {
    for ($i = 0; $i -lt $seconds * 2; $i++) {
        $r = & $cond
        if ($r) { return $r }
        Start-Sleep -Milliseconds 500
    }
    throw "Timed out waiting for $what"
}

Push-Location $build
try {
    $ErrorActionPreference = "Continue"
    if ($SetTime) {
        mpremote connect $Port exec (Get-SetTimeCode) + reset
        return
    }
    if ($Frozen) {
        Write-Host "Rebooting the Pico into its bootloader..."
        mpremote connect $Port bootloader
        $drive = Wait-Until {
            (Get-Volume -ErrorAction SilentlyContinue |
                Where-Object FileSystemLabel -eq "RPI-RP2" |
                Select-Object -First 1).DriveLetter
        } 20 "the RPI-RP2 drive"
        Write-Host "Flashing $uf2 to ${drive}:"
        Copy-Item $uf2 "${drive}:\"
        # the Pico reboots by itself into the new firmware
        Wait-Until {
            Get-CimInstance Win32_PnPEntity -Filter "Name like '%(COM%'" |
                Where-Object { $_.PNPDeviceID -like "*VID_2E8A*" }
        } 30 "the Pico's COM port" | Out-Null
        Start-Sleep -Seconds 2
    }
    # wipe the package folders: in development a leftover .py would be
    # imported instead of the new .mpy; with -Frozen any file would shadow
    # the frozen code. tests/ stays on the PC.
    $wipe = Join-Path $build "_wipe.py"
    Set-Content -Path $wipe -Encoding ascii -Value @"
import os
def rm(p):
    try:
        for f in os.listdir(p):
            rm(p + '/' + f)
        os.rmdir(p)
    except OSError:
        try:
            os.remove(p)
        except OSError:
            pass
for d in ('core', 'drivers', 'apps'):
    rm(d)
"@
    mpremote connect $Port run $wipe
    if ($Frozen) {
        mpremote connect $Port cp main.py config.py :
    }
    else {
        mpremote connect $Port cp -r core drivers apps : + cp main.py config.py :
    }
    # the new firmware boots once with the old main.py before the copy;
    # a crash there is not one of this version: forget it
    mpremote connect $Port exec "import os; 'error.log' in os.listdir() and os.remove('error.log')"
    # the time is taken right before it is sent (copying can take a while)
    mpremote connect $Port exec (Get-SetTimeCode) + reset
}
finally {
    Pop-Location
    if ($wasRunning) {
        Start-Sleep -Seconds 2   # let the Pico re-enumerate after reset
        Start-ScheduledTask -TaskName $TaskName
        Write-Host "Agent task restarted"
    }
}
