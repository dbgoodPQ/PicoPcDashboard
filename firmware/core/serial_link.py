"""Non-blocking reader for JSON lines sent by the PC agent over USB serial.
See docs/protocol.md.
"""

import sys
import time
import json
import select


class SerialLink:
    """Reads the PC agent's JSON lines from USB serial without blocking; the
    last values are kept in `data`."""

    MAX_LINE = 512
    MAX_CHARS_PER_POLL = 1024

    def __init__(self, timeout_ms=3000):
        self.timeout_ms = timeout_ms
        self.data = {}
        self.last_rx = None
        self.rx_count = 0
        # fixed buffer allocated once: a growing list of characters needed a
        # 1 KB block mid-run, which failed on a fragmented heap
        self._line = bytearray(self.MAX_LINE)
        self._n = 0
        self._poll = select.poll()
        self._poll.register(sys.stdin, select.POLLIN)

    def poll(self):
        """Read what has arrived (at most MAX_CHARS_PER_POLL characters) and
        handle complete lines."""
        n = 0
        while n < self.MAX_CHARS_PER_POLL and self._poll.poll(0):
            ch = sys.stdin.read(1)
            n += 1
            if ch == "\n":
                if 0 < self._n <= self.MAX_LINE:
                    self._handle(self._line[:self._n].decode())
                self._n = 0
            elif ch != "\r":
                c = ord(ch)
                if self._n < self.MAX_LINE and c < 128:
                    self._line[self._n] = c
                    self._n += 1
                else:
                    # overflow / non-ASCII: drop the line
                    self._n = self.MAX_LINE + 1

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
        """True while the PC sent data within the last timeout_ms."""
        if self.last_rx is None:
            return False
        return time.ticks_diff(time.ticks_ms(), self.last_rx) < self.timeout_ms

    def get(self, key, default=None):
        """The last value the PC sent for `key`."""
        return self.data.get(key, default)

    def send(self, obj):
        """Send a JSON line back to the PC (for future use)."""
        sys.stdout.write(json.dumps(obj) + "\n")
