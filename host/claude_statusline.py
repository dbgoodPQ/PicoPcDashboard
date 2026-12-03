"""Claude Code status line: saves your plan's usage limits for the Pico.

Claude Code runs this after each reply and passes the session data as JSON
on stdin. For claude.ai Pro / Max / Ultra subscribers that includes
`rate_limits`: the 5-hour and 7-day windows, each with `used_percentage`
and `resets_at` (Unix seconds). They are saved to USAGE_FILE, which the PC
agent reads and sends to the Pico, and shown in the status line as
"5h 23% | week 41%".

Setup, in ~/.claude/settings.json:
    "statusLine": {"type": "command",
                   "command": "python C:/path/to/host/claude_statusline.py"}

It never fails: bad or missing data prints nothing and keeps the last
saved values.
"""

import json
import os
import sys
import time

USAGE_FILE = os.path.join(os.path.expanduser("~"), ".claude",
                          "picodash-usage.json")
WINDOWS = (("five_hour", "5h"), ("seven_day", "week"))


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, data):
    """Write atomically, so the agent never reads half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def update(saved, limits, now):
    """Merge the windows present in `limits` into `saved` (a window Claude
    Code leaves out keeps its last values)."""
    for key, _ in WINDOWS:
        w = limits.get(key)
        if not isinstance(w, dict):
            continue
        pct, reset = w.get("used_percentage"), w.get("resets_at")
        if isinstance(pct, (int, float)) and isinstance(reset, (int, float)):
            saved[key] = {"used_percentage": float(pct),
                          "resets_at": int(reset)}
    saved["updated"] = int(now)
    return saved


def status_text(saved, now):
    parts = []
    for key, label in WINDOWS:
        w = saved.get(key)
        if w and w["resets_at"] > now:
            parts.append("%s %d%%" % (label, round(w["used_percentage"])))
    return " | ".join(parts)


def main():
    try:
        session = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        limits = session.get("rate_limits")
    except (OSError, ValueError, AttributeError):
        return
    now = time.time()
    saved = load(USAGE_FILE)
    if isinstance(limits, dict):
        try:
            save(USAGE_FILE, update(saved, limits, now))
        except OSError:
            pass
    print(status_text(saved, now))


if __name__ == "__main__":
    main()
