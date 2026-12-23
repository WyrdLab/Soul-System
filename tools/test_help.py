"""The command lists a user reads must name every command, and no command that is gone.

FENCE: `/soul-help` used to build its list by reading the plugin's folder at run time. In a
user's own project Claude Code asks before reading there; refused, it listed 8 of the 15
commands (measured 2026-12-14, the installed 3.24.0 and this branch). The list is now written
into the skill, and this test is what keeps it, and the tables in docs/commands.md and README.md, complete.

Run: python3 tools/test_help.py  (exit 0 = PASS)
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROW = {"skills/soul-help/SKILL.md": r"^- `/(soul-[a-z]+)` \S",
       "docs/commands.md": r"^\| `/(soul-[a-z]+)` \| \S",
       "README.md": r"^\| `/(soul-[a-z]+)` \| \S"}


def listed(name):
    """The commands that have a line of their own in the file, repeats kept."""
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        text = f.read()
    if name.startswith("skills/"):  # only the page it prints, not the instructions
        text = text.split("\n## The page\n", 1)[1].split("\n---\n", 1)[0]
        text += "\n- `/soul-help` is the page itself" * ("with `/soul-help`" in text)
    return re.findall(ROW[name], text, re.M)


def main():
    folder = os.path.join(ROOT, "skills")
    real = {d for d in os.listdir(folder)
            if os.path.isfile(os.path.join(folder, d, "SKILL.md"))}
    bad = 0 if real else 1
    for name in ROW:
        got = listed(name)
        for what, wrong in (("missing", real - set(got)), ("gone", set(got) - real),
                            ("twice", {c for c in got if got.count(c) > 1})):
            print("{} {}: {}".format("FAIL" if wrong else "PASS", name,
                                     what + (" " + ", ".join(sorted(wrong)) if wrong else ": none")))
            bad += bool(wrong)
    print("{} commands on disk; {}".format(len(real), "FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
