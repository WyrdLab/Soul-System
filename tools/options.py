#!/usr/bin/env python3
"""Everything /soul-next chooses from, in one read: the plan, the open ideas, the open
record entries, what waits for the owner, the stage, and what Soul holds for a yes.

    options.py [<project>]

It runs Soul's own status tools side by side and prints each one's answer under a heading. A
part with nothing to say is left out; a part that fails says so, so silence means empty.
"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import record  # noqa: E402

LINES = 40  # of one tool's answer
OLDEST = 3
NEWEST = 8  # of a long list: the newest are the likeliest next
_ROW = re.compile(r"^  [A-Z][A-Z0-9_-]*-[A-Z]*\d+\s")


def trim(text):
    """A status tool's list, shortened from the old end: what is Maturing stays, and the newest
    of the rest; its count line and its flags stay whole."""
    lines = text.split("\n")
    oldest = OLDEST if "witness" in lines[0] else 0  # "close or keep" is about the old ones
    rows = [i for i, ln in enumerate(lines) if _ROW.match(ln) and not re.match(r"  \S+\s+Maturing\b", ln)]
    drop = set(rows[oldest:-NEWEST] if len(rows) > oldest + NEWEST else [])
    if not drop:
        return text
    first = min(drop)
    return "\n".join("  ... {} {}".format(len(drop), "between" if oldest else "older") if i == first else ln
                     for i, ln in enumerate(lines) if i == first or i not in drop)


def tool(project, name, *args):
    """A tool's answer. None: it had nothing to read (exit 2 is every status tool's word for it)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(record.ROOT, "tools", name), *args],
                           cwd=project, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "could not be read: {}".format(type(e).__name__)
    if r.returncode == 2 and not r.stdout.strip():
        return None
    if r.returncode not in (0, 1):
        return "could not be read: {}".format((r.stderr.strip().splitlines() or ["no reason given"])[-1][:200])
    lines = r.stdout.rstrip()
    if name == "plan-status.py" and "--summary" not in args:  # its list is in the summary already
        lines = "\n".join(ln for ln in lines.split("\n")[1:] if not ln.startswith(("Now:", "Next", "  ")))
    lines = (trim(lines) if name != "plan-status.py" else lines).splitlines()
    most = 100 if name == "plan-status.py" else LINES  # the owner's plan is shown whole
    return "\n".join(lines[:most] + (["... {} lines more: tools/{}".format(len(lines) - most, name)]
                                      if len(lines) > most else []))


def stage(project):
    for rel in ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md", "AGENTS.override.md", "AGENTS.md"):
        m = re.search(r"(?m)^\*\*Stage:.*(?:\n(?!\s*$|#).*)*", record.text_of(os.path.join(project, rel)))
        if m:
            last = re.match(r"\*\*Stage:\W*released", m[0], re.I)
            return m[0] + ("\n(the last stage: show only `Stage: released since <date>`, no trigger)" if last else "")
    return None


def source_repo(project):
    """The Soul System's own repo: the only place a mining backlog can be acted on."""
    return (all(os.path.isfile(os.path.join(project, p)) for p in ("operations/CLAUDE.md", "SYSTEM-VERSION.md"))
            and '"name": "soul-system"' in record.text_of(os.path.join(project, ".claude-plugin", "plugin.json")))


def gather(project):
    up = record.load("hooks/upkeep.py")
    cursor, _, lead = record.handoff_of(project)
    plan = record.plan_of(lead)
    outside = record.vault().answer(lead, "plan") or ""  # as written: a path's capitals count
    jobs = [("PLAN (show this block as it is)", "plan-status.py", (lead, "--summary")) if plan else None,
            ("PLAN, what it flags", "plan-status.py", (lead,)) if plan else None,
            ("IDEAS", "ideas-status.py", (project,)) if record.store(project, "ideas.md") else None,
            ("RECORD ENTRIES STILL OPEN", "witness-status.py", (project,)) if record.store(project, "witness.md") else None,
            ("UPSTREAM NOTES NOT MINED", "upstream-status.py", ()) if source_repo(project) else None]
    jobs = [j for j in jobs if j]
    with ThreadPoolExecutor(5) as pool:
        said = list(pool.map(lambda j: tool(project, j[1], *j[2]), jobs))
    hand = "" if record.steps_out(cursor) else record.text_of(cursor)
    out = [("WAITING FOR THE OWNER", record.part(hand, "ASK")), ("NEXT STEP AGREED", record.part(hand, "NEXT")),
           ("RUNNING", record.part(hand, "RUNNING")), ("OPEN WORK, FROM THE HANDOFF", record.part(hand, "OWED"))]
    out += [(j[0], s) for j, s in zip(jobs, said)]
    if not plan and outside and outside.lower() != "off":
        gone = "://" not in outside and not os.path.exists(os.path.join(lead, os.path.expanduser(outside)))
        out.append(("PLAN", "kept outside Soul at {} ({})".format(outside, "nothing is there: ask once where it went"
                                                                  if gone else "not read here")))
    if source_repo(project):
        out.append(("FINDINGS STILL OPEN", "\n".join(sorted(os.listdir(d))) if os.path.isdir(d := os.path.join(
            project, ".soul", "findings", "open")) else ""))
    due = up.mind_due(project)
    out += [("STAGE", stage(project)), ("HELD FOR A YES", up.held_note(project, True)),
            ("MIND", "due: {} new record entries since it was last distilled, {}".format(*due) if due else
             "refreshed today" if re.search(r"Last distilled:\*\*\s*" + time.strftime("%Y-%m-%d"),
                                            record.text_of(record.store(project, "mind.md") or "")) else None)]
    return [(h, s) for h, s in out if s]


def main(argv):
    if len(argv) > 1 or argv[:1] == ["-h"]:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        home = record.home(argv[0] if argv else ".")
        parts = gather(home) if home else []
    except record.Refuse as e:
        print("options.py: {}".format(e.args[1]), file=sys.stderr)
        return e.args[0]
    print("\n\n".join("== {}\n{}".format(*p) for p in parts) or "Nothing is recorded yet: ask the owner what they want next.")
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        import winutf8
        winutf8.ensure()
    sys.exit(main(sys.argv[1:]))
