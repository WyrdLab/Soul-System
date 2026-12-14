"""On native Windows, run a Soul tool again in Python's UTF-8 mode when it is not in it.

Windows Python reads and writes the old Windows character set by default, and Soul's tools
crashed there on an arrow (2026-12-14). tools/py.sh sets the mode; this covers a tool that was
started as plain `python`, which a model does although the skill names py.sh (same day, Sonnet).
Callers import it on Windows only, so that a tool copied on its own still runs elsewhere.
"""

import os
import subprocess
import sys


def ensure():
    if not sys.flags.utf8_mode and os.environ.get("PYTHONUTF8") != "1":
        sys.exit(subprocess.call([sys.executable, *sys.argv], env=dict(os.environ, PYTHONUTF8="1")))
