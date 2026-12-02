# Build a MicroPython firmware (.uf2) with core/, drivers/ and apps/ frozen
# in, using Docker (no local toolchain needed). Frozen code runs from flash,
# which leaves much more RAM free than loading .py/.mpy files.
# Requires: Docker Desktop running. The first build downloads the MicroPython
# source and the toolchain (a few minutes); later builds are much faster.
# Output: build\picodash-firmware.uf2   (flash it with deploy.ps1 -Frozen)
# Usage: .\tools\build_firmware.ps1

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$cfg = Join-Path $PSScriptRoot "firmware"
$out = Join-Path $root "build"
New-Item -ItemType Directory -Force $out | Out-Null
# CPython caches must not end up in the firmware
Get-ChildItem (Join-Path $root "firmware") -Recurse -Directory -Filter __pycache__ |
    Remove-Item -Recurse -Force

$image = "picodash-mpy-build"
# docker/git print progress on stderr: judge success by exit code only
$ErrorActionPreference = "Continue"
docker build -q -t $image $cfg | Out-Null
if ($LASTEXITCODE -ne 0) { throw "docker build failed (is Docker Desktop running?)" }

docker run --rm `
    -v picodash-mpy-src:/src `
    -v "$(Join-Path $root 'firmware'):/fw:ro" `
    -v "${cfg}:/cfg:ro" `
    -v "${out}:/out" `
    $image sh /cfg/build.sh
if ($LASTEXITCODE -ne 0) { throw "firmware build failed" }
Write-Host "Firmware: $(Join-Path $out 'picodash-firmware.uf2')"
