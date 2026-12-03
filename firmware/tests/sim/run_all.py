"""Run every sim test (plain CPython, no Pico needed). Exit code 1 on failure.
Usage: python firmware/tests/sim/run_all.py
"""

import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
failed = []
for path in sorted(glob.glob(os.path.join(here, "test_*.py"))):
    name = os.path.basename(path)
    r = subprocess.run([sys.executable, path], cwd=here, capture_output=True,
                       text=True)
    print(("PASS  " if r.returncode == 0 else "FAIL  ") + name)
    if r.returncode != 0:
        failed.append(name)
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
print("\n%d failed" % len(failed) if failed else "\nall passed")
sys.exit(1 if failed else 0)
