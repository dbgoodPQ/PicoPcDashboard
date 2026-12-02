#!/bin/sh
# Runs inside the Docker container (see tools/build_firmware.ps1).
# /src  : Docker volume caching the MicroPython source and build
# /fw   : the repo's firmware/ folder (read-only)
# /cfg  : this folder (manifest.py)
# /out  : where firmware.uf2 is written
set -e
MPY_VERSION="${MPY_VERSION:-v1.29.0}"
BOARD=RPI_PICO

cd /src
if [ ! -f "micropython-$MPY_VERSION/.clone-ok" ]; then
    rm -rf "micropython-$MPY_VERSION"       # an interrupted earlier clone
    git clone -q --depth 1 --branch "$MPY_VERSION" \
        https://github.com/micropython/micropython.git "micropython-$MPY_VERSION"
    touch "micropython-$MPY_VERSION/.clone-ok"
fi
cd "micropython-$MPY_VERSION"
make -C mpy-cross -j"$(nproc)" >/dev/null
make -C ports/rp2 BOARD=$BOARD submodules >/dev/null
# the frozen code changes every build: drop the cached frozen output
rm -rf ports/rp2/build-$BOARD/frozen_mpy ports/rp2/build-$BOARD/frozen_content.c
make -C ports/rp2 BOARD=$BOARD FROZEN_MANIFEST=/cfg/manifest.py -j"$(nproc)"
cp ports/rp2/build-$BOARD/firmware.uf2 /out/picodash-firmware.uf2
echo "BUILD OK"
