"""PC agent: collects stats and streams them to the Pico over USB serial.

Usage:
    python agent.py              # auto-detect the Pico
    python agent.py --port COM5  # explicit port
    python agent.py -v           # also log every message sent / received

Runs fine without a console (pythonw.exe, used by the autostart task).
Log file: %LOCALAPPDATA%\\PicoPcDashboard\\agent.log
"""

import argparse
import json
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler

import psutil
import serial
from serial.tools import list_ports

PICO_VID = 0x2E8A  # Raspberry Pi
PROTOCOL_VERSION = 1
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                       "PicoPcDashboard")
LOG_FILE = os.path.join(APP_DIR, "agent.log")
MUTEX_NAME = "Local\\PicoPcDashboardAgent"

log = logging.getLogger("agent")


def setup_logging(verbose):
    os.makedirs(APP_DIR, exist_ok=True)
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=2,
                             encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    if sys.stdout is not None:  # None under pythonw.exe
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        log.addHandler(ch)


def acquire_single_instance():
    """Return a handle if we are the only agent running, else None."""
    if os.name != "nt":
        return True
    import ctypes
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle  # keep a reference for the process lifetime


def find_pico_port():
    for p in list_ports.comports():
        if p.vid == PICO_VID:
            return p.device
    return None


def collect():
    vm = psutil.virtual_memory()
    return {
        "v": PROTOCOL_VERSION,
        "cpu": round(psutil.cpu_percent(interval=None), 1),
        "cores": psutil.cpu_count(logical=True),
        "ram": round(vm.percent, 1),
        "ram_used": round((vm.total - vm.available) / 1024 ** 3, 2),
        "ram_total": round(vm.total / 1024 ** 3, 2),
    }


def run(port_arg, interval):
    psutil.cpu_percent(interval=None)  # prime: first call always returns 0
    ser = None
    searching_logged = False
    while True:
        try:
            if ser is None:
                port = port_arg or find_pico_port()
                if not port:
                    if not searching_logged:
                        log.info("Pico not found, waiting for it...")
                        searching_logged = True
                    time.sleep(2)
                    continue
                ser = serial.Serial(port, 115200, timeout=0, write_timeout=1)
                ser.dtr = True
                searching_logged = False
                log.info("Connected to %s", port)

            payload = json.dumps(collect(), separators=(",", ":"))
            ser.write((payload + "\n").encode())
            log.debug(">> %s", payload)

            waiting = ser.in_waiting
            if waiting:
                incoming = ser.read(waiting).decode(errors="replace").rstrip()
                log.debug("<< %s", incoming)

            time.sleep(interval)
        except (serial.SerialException, OSError) as e:
            log.warning("Serial error: %s - reconnecting", e)
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass
            ser = None
            time.sleep(2)
        except Exception:
            # Never die silently in the background; log and keep going.
            log.exception("Unexpected error - retrying in 5 s")
            ser = None
            time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description="Pico PC Dashboard agent")
    ap.add_argument("--port", help="serial port (default: auto-detect Pico)")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between updates")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    setup_logging(args.verbose)
    lock = acquire_single_instance()
    if lock is None:
        log.info("Another agent is already running - exiting")
        sys.exit(0)

    log.info("Agent started (pid %d)", os.getpid())
    try:
        run(args.port, args.interval)
    except KeyboardInterrupt:
        log.info("Agent stopped")
        sys.exit(0)


if __name__ == "__main__":
    main()
