"""PC agent: records what the Pico prints over USB serial (boot message,
crash tracebacks, debug lines) in a log file.

Usage:
    python agent.py              # auto-detect the Pico
    python agent.py --port COM5  # explicit port
    python agent.py -v           # also log repeated serial errors

Runs fine without a console (pythonw.exe, used by the autostart task).
Log file: %LOCALAPPDATA%\\PicoPcDashboard\\agent.log
"""

import argparse
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler

import serial
from serial.tools import list_ports

PICO_VID = 0x2E8A  # Raspberry Pi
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


def close_quietly(ser):
    if ser is not None:
        try:
            ser.close()
        except Exception:
            pass


class PicoOutput:
    """Collects what the Pico prints (boot message, crash tracebacks, debug
    lines) and logs it line by line, so it ends up in agent.log."""

    MAX = 4096
    LINES_PER_MIN = 30     # a runaway print loop can't flood the log

    def __init__(self):
        self.buf = ""
        self.window = time.monotonic()
        self.count = 0

    def feed(self, text):
        self.buf = (self.buf + text)[-self.MAX:]
        *lines, self.buf = self.buf.split("\n")
        for line in lines:
            line = line.strip()
            if not line or line.startswith((">>>", "...")):
                continue   # REPL prompts
            now = time.monotonic()
            if now - self.window >= 60:
                if self.count > self.LINES_PER_MIN:
                    log.info("pico: (%d more lines skipped)",
                             self.count - self.LINES_PER_MIN)
                self.window, self.count = now, 0
            self.count += 1
            if self.count <= self.LINES_PER_MIN:
                log.info("pico: %s", line)


def run(port_arg, interval):
    ser = None
    searching_logged = False
    last_error = None          # log a repeating serial error only once
    pico_out = PicoOutput()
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
                ser = serial.Serial(port, 115200, timeout=0)
                ser.dtr = True     # the Pico only sends while DTR is set
                searching_logged = False
                last_error = None
                pico_out = PicoOutput()
                log.info("Connected to %s", port)

            waiting = ser.in_waiting   # raises once the Pico is unplugged
            if waiting:
                pico_out.feed(ser.read(waiting).decode(errors="replace"))
            time.sleep(interval)
        except (serial.SerialException, OSError) as e:
            msg = str(e)
            if msg != last_error:
                log.warning("Serial error: %s - reconnecting", msg)
                last_error = msg
            else:
                log.debug("Serial error again: %s", msg)
            close_quietly(ser)
            ser = None
            time.sleep(2)
        except Exception:
            # Never die silently in the background; log and keep going.
            log.exception("Unexpected error - retrying in 5 s")
            close_quietly(ser)     # else the port stays open and every
            ser = None             # reconnect fails with "access denied"
            time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description="Pico PC Dashboard log reader")
    ap.add_argument("--port", help="serial port (default: auto-detect Pico)")
    ap.add_argument("--interval", type=float, default=0.2,
                    help="seconds between reads")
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
