# Toolchain image for building MicroPython (rp2 port) with the dashboard
# code frozen in. Used by tools/build_firmware.ps1.
FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      gcc-arm-none-eabi libnewlib-arm-none-eabi libstdc++-arm-none-eabi-newlib \
      build-essential cmake python3 git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
