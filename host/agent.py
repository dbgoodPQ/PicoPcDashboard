"""PC agent: collects stats and streams them to the Pico over USB serial.

Usage:
    python agent.py              # auto-detect the Pico
    python agent.py --port COM5  # explicit port
    python agent.py -v           # print what is sent / received
"""

import argparse
import json
import sys
import time

import psutil
import serial
from serial.tools import list_ports

PICO_VID = 0x2E8A  # Raspberry Pi
PROTOCOL_VERSION = 1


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


def run(port_arg, interval, verbose):
    psutil.cpu_percent(interval=None)  # prime: first call always returns 0
    ser = None
    while True:
        try:
            if ser is None:
                port = port_arg or find_pico_port()
                if not port:
                    print("Pico not found, retrying...")
                    time.sleep(2)
                    continue
                ser = serial.Serial(port, 115200, timeout=0, write_timeout=1)
                ser.dtr = True
                print(f"Connected to {port}")

            payload = json.dumps(collect(), separators=(",", ":"))
            ser.write((payload + "\n").encode())
            if verbose:
                print(">>", payload)

            waiting = ser.in_waiting
            if waiting:
                incoming = ser.read(waiting)
                if verbose:
                    print("<<", incoming.decode(errors="replace").rstrip())

            time.sleep(interval)
        except (serial.SerialException, OSError) as e:
            print(f"Serial error: {e} - reconnecting")
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass
            ser = None
            time.sleep(2)


def main():
    ap = argparse.ArgumentParser(description="Pico PC Dashboard agent")
    ap.add_argument("--port", help="serial port (default: auto-detect Pico)")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between updates")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    try:
        run(args.port, args.interval, args.verbose)
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
