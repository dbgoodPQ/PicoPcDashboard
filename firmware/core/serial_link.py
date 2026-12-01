# Non-blocking reader for JSON lines sent by the PC agent over USB serial.
# See docs/protocol.md.

import sys
import time
import json
import select


class SerialLink:
    MAX_LINE = 512
    MAX_CHARS_PER_POLL = 1024

    def __init__(self, timeout_ms=3000):
        self.timeout_ms = timeout_ms
        self.data = {}
        self.last_rx = None
        self.rx_count = 0
        self._buf = []
        self._poll = select.poll()
        self._poll.register(sys.stdin, select.POLLIN)

    def poll(self):
        n = 0
        while n < self.MAX_CHARS_PER_POLL and self._poll.poll(0):
            ch = sys.stdin.read(1)
            n += 1
            if ch == "\n":
                self._handle("".join(self._buf))
                self._buf = []
            elif ch != "\r":
                if len(self._buf) < self.MAX_LINE:
                    self._buf.append(ch)
                else:
                    self._buf = []  # garbage / overflow: drop line

    def _handle(self, line):
        line = line.strip()
        if not line.startswith("{"):
            return
        try:
            msg = json.loads(line)
        except ValueError:
            return
        if not isinstance(msg, dict):
            return
        self.data.update(msg)
        self.last_rx = time.ticks_ms()
        self.rx_count += 1

    def connected(self):
        if self.last_rx is None:
            return False
        return time.ticks_diff(time.ticks_ms(), self.last_rx) < self.timeout_ms

    def get(self, key, default=None):
        return self.data.get(key, default)

    def send(self, obj):
        """Send a JSON line back to the PC (for future use)."""
        sys.stdout.write(json.dumps(obj) + "\n")
