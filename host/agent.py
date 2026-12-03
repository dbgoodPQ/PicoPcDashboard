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

try:
    import win32pdh  # pywin32: Windows performance counters (GPU, temperature)
except ImportError:
    win32pdh = None

PICO_VID = 0x2E8A  # Raspberry Pi
PROTOCOL_VERSION = 1
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                       "PicoPcDashboard")
LOG_FILE = os.path.join(APP_DIR, "agent.log")
# written by claude_statusline.py (Claude Code's status line)
CLAUDE_USAGE_FILE = os.path.join(os.path.expanduser("~"), ".claude",
                                 "picodash-usage.json")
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


GPU_COUNTER = r"\GPU Engine(*engtype_3D)\Utilization Percentage"
TEMP_COUNTER = r"\Thermal Zone Information(*)\Temperature"  # Kelvin


class PerfCounters:
    """GPU load and ACPI temperature from Windows performance counters.
    Each value is None when not available on this machine."""

    def __init__(self):
        self.query = None
        self.gpu = None
        self.temp = None
        if win32pdh is None:
            log.info("pywin32 not installed: no GPU / temperature")
            return
        try:
            self.query = win32pdh.OpenQuery()
        except Exception as e:
            log.info("Performance counters unavailable: %s", e)
            return
        self.gpu = self._add(GPU_COUNTER)
        self.temp = self._add(TEMP_COUNTER)
        self._collect()  # prime: rate counters need two samples

    def _add(self, path):
        try:
            return win32pdh.AddCounter(self.query, path)
        except Exception as e:
            log.info("Counter %s unavailable: %s", path, e)
            return None

    def _collect(self):
        try:
            win32pdh.CollectQueryData(self.query)
            return True
        except Exception:
            return False

    @staticmethod
    def _values(counter):
        try:
            vals = win32pdh.GetFormattedCounterArray(counter, win32pdh.PDH_FMT_DOUBLE)
        except Exception:  # e.g. an instance vanished between samples
            return None
        return list(vals.values()) or None

    def read(self):
        out = {}
        if self.query is None or not self._collect():
            return out
        if self.gpu is not None:
            vals = self._values(self.gpu)
            if vals is not None:
                out["gpu"] = round(min(100.0, sum(vals)), 1)
        if self.temp is not None:
            vals = self._values(self.temp)
            if vals is not None:
                out["temp"] = round(max(vals) - 273.15, 1)
        return out


def claude_usage(path=CLAUDE_USAGE_FILE, now=None):
    """Claude plan usage for the Pico: cl5 / cl7 = % of the 5-hour / 7-day
    limit used (whole %, rounded like the status line), cl5r / cl7r = seconds until that window resets (-1 once it
    has: the window starts over, so its usage is 0). Empty without data."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    now = time.time() if now is None else now
    out = {}
    for key, short in (("five_hour", "cl5"), ("seven_day", "cl7")):
        w = data.get(key) if isinstance(data, dict) else None
        try:
            pct, left = float(w["used_percentage"]), w["resets_at"] - now
        except (TypeError, KeyError, ValueError):
            pct, left = 0.0, -1
        if left <= 0:
            pct, left = 0.0, -1
        out[short] = round(pct)
        out[short + "r"] = int(left)
    return out


class Collector:
    def __init__(self):
        psutil.cpu_percent(interval=None)  # prime: first call always returns 0
        self.perf = PerfCounters()
        self.cores = psutil.cpu_count(logical=True)
        self.prev_t = time.monotonic()
        self.prev_disk = self._disk()
        self.prev_net = self._net()

    @staticmethod
    def _disk():
        try:
            d = psutil.disk_io_counters()
            return (d.read_bytes, d.write_bytes) if d else None
        except Exception:
            return None

    @staticmethod
    def _net():
        try:
            n = psutil.net_io_counters()
            return (n.bytes_recv, n.bytes_sent) if n else None
        except Exception:
            return None

    @staticmethod
    def _rates(prev, cur, dt):
        """KB/s for each pair of byte counters, or None."""
        if prev is None or cur is None or dt <= 0:
            return None
        return [max(0, round((c - p) / 1024 / dt)) for p, c in zip(prev, cur)]

    def collect(self):
        vm = psutil.virtual_memory()
        msg = {
            "v": PROTOCOL_VERSION,
            "cpu": round(psutil.cpu_percent(interval=None), 1),
            "cores": self.cores,
            "ram": round(vm.percent, 1),
            "ram_used": round((vm.total - vm.available) / 1024 ** 3, 2),
            "ram_total": round(vm.total / 1024 ** 3, 2),
        }
        msg.update(self.perf.read())

        now = time.monotonic()
        dt = now - self.prev_t
        disk, net = self._disk(), self._net()
        r = self._rates(self.prev_disk, disk, dt)
        if r:
            msg["disk_r"], msg["disk_w"] = r
        r = self._rates(self.prev_net, net, dt)
        if r:
            msg["net_rx"], msg["net_tx"] = r
        self.prev_t, self.prev_disk, self.prev_net = now, disk, net

        try:
            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        if bat is not None:
            msg["bat"] = round(bat.percent)
            msg["plug"] = bool(bat.power_plugged)
        msg.update(claude_usage())
        return msg


def close_quietly(ser):
    if ser is not None:
        try:
            ser.close()
        except Exception:
            pass


class PicoOutput:
    """Collects what the Pico prints (boot message, crash tracebacks) and
    logs it line by line, so firmware errors end up in agent.log."""

    MAX = 4096
    LINES_PER_MIN = 30     # if the Pico sits at the REPL it echoes our data

    def __init__(self):
        self.buf = ""
        self.window = time.monotonic()
        self.count = 0

    def feed(self, text):
        self.buf = (self.buf + text)[-self.MAX:]
        *lines, self.buf = self.buf.split("\n")
        for line in lines:
            line = line.strip()
            if not line or line.startswith(("{", ">>>", "...")):
                continue   # REPL echo of our JSON / prompts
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
    collector = Collector()
    ser = None
    searching_logged = False
    last_error = None          # log a repeating serial error only once
    pico_out = PicoOutput()
    next_send = time.monotonic()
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
                last_error = None
                pico_out = PicoOutput()
                log.info("Connected to %s", port)
                next_send = time.monotonic()

            payload = json.dumps(collector.collect(), separators=(",", ":"))
            ser.write((payload + "\n").encode())
            log.debug(">> %s", payload)

            waiting = ser.in_waiting
            if waiting:
                pico_out.feed(ser.read(waiting).decode(errors="replace"))

            # fixed rate: collecting takes time, so sleep only what is left
            next_send += interval
            delay = next_send - time.monotonic()
            if delay < 0:          # fell behind (e.g. PC was asleep): resync
                next_send = time.monotonic()
                delay = 0
            time.sleep(delay)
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
