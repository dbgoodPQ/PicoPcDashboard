"""Claude plan usage on the PC side: the status line script saves the
limits Claude Code passes it, the agent turns them into cl5 / cl7 keys."""

import importlib.util
import io
import json
import os
import sys
import tempfile

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "..", "..", "..", "host")
failed = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        failed.append(msg)


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(HOST, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sl = load("claude_statusline")
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "usage.json")
sl.USAGE_FILE = path
NOW = 1_800_000_000


def run_statusline(session):
    """Run the script's main() with `session` on stdin; its output."""
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(session).encode()))
    out, sys.stdout = sys.stdout, io.StringIO()
    try:
        sl.time.time = lambda: NOW
        sl.main()
        return sys.stdout.getvalue().strip()
    finally:
        sys.stdout = out


print("status line")
text = run_statusline({"rate_limits": {
    "five_hour": {"used_percentage": 23.5, "resets_at": NOW + 8040},
    "seven_day": {"used_percentage": 41.2, "resets_at": NOW + 3 * 86400}}})
check(text == "5h 24% | week 41%", "shows the usage: %r" % text)
saved = json.load(open(path))
check(saved["five_hour"] == {"used_percentage": 23.5,
                             "resets_at": NOW + 8040},
      "saves the 5-hour window")
text = run_statusline({"model": {"display_name": "Opus"}})
check(text == "5h 24% | week 41%" and json.load(open(path)) == saved,
      "no rate_limits (before the first reply): keeps the last values")
run_statusline({"rate_limits": {
    "seven_day": {"used_percentage": 50, "resets_at": NOW + 86400}}})
saved = json.load(open(path))
check(saved["five_hour"]["used_percentage"] == 23.5 and
      saved["seven_day"]["used_percentage"] == 50,
      "a window left out keeps its last values")
sys.stdin = io.TextIOWrapper(io.BytesIO(b"not json"))
out, sys.stdout = sys.stdout, io.StringIO()
sl.main()
sys.stdout = out
check(True, "bad input: no exception")

print("agent")
try:
    agent = load("agent")
except ImportError as e:            # psutil / pyserial not installed here
    agent = None
    print("  skip agent checks (%s)" % e)
if agent is not None:
    u = agent.claude_usage(path, now=NOW)
    check(u == {"cl5": 24, "cl5r": 8040, "cl7": 50, "cl7r": 86400},
          "sends %% and seconds to reset: %s" % u)
    u = agent.claude_usage(path, now=NOW + 9000)
    check(u["cl5"] == 0 and u["cl5r"] == -1 and u["cl7"] == 50,
          "a window past its reset counts as 0 %%: %s" % u)
    check(agent.claude_usage(os.path.join(tmp, "none.json")) == {},
          "no file: nothing sent (the page stays hidden)")

if failed:
    print("FAILED:", len(failed))
    sys.exit(1)
print("CLAUDE USAGE OK")
