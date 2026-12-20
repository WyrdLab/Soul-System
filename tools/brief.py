#!/usr/bin/env python3
"""Where this project stands, gathered by code before the owner's first message.

    brief.py [<project>]        print it
    brief.py session-start      Claude Code's SessionStart hook (JSON on stdin)

It does what /soul-resume asked the model to do by hand: load the handoff file, look up
the newest record entries, the plan's current items, the open entries, the commits made
after the handoff was written, the changed files, and the files the handoff names that are
gone. Measured on the hard park (2026-12-20, three Soul runs of 20 sessions, Sonnet 5.5):
/soul-resume cost $1.87 to $1.98 a run, about a fifth of the whole run.

Facts only, each from a file or from git, none from a model. A fact that cannot be read is
left out or said to be unreadable. It fails open: any error prints nothing, and
/soul-resume still works.
"""
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = 9500      # characters of context in all; the harness keeps about 10,000
HANDOFF = 6000  # of them for the handoff file
GIT_S = 4       # seconds for one git call: a slow disk must not hold up the start


def load(rel):
    spec = importlib.util.spec_from_file_location(re.sub(r"\W", "_", rel), os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def text_of(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def git(project, *args):
    """git's output, or None when it failed or took too long."""
    try:
        r = subprocess.run(["git", "-C", project, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=GIT_S,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def store(project, name):
    for p in (os.path.join(project, ".soul", name), os.path.join(project, name)):
        if os.path.isfile(p):
            return p
    return None


def written(text):
    """The handoff's own date, 'YYYY-MM-DD HH:MM', or the day alone, or None."""
    m = re.search(r"^#.*?(\d{4}-\d\d-\d\d)(?:[ T](\d\d:\d\d))?", text, re.M)
    return m and (m[1] + (" " + m[2] if m[2] else ""))


def missing(project, text):
    """Files the handoff names in backticks that are not there. Only plain relative paths
    with an extension count: a command, a pattern or a path elsewhere is not judged."""
    out = []
    for name in re.findall(r"`([^`\n]+)`", text):
        if (re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*\.[A-Za-z][A-Za-z0-9]{0,5}", name)
                and ("/" in name or name.endswith((".md", ".py")))
                and name not in out and not os.path.exists(os.path.join(project, name))
                and not os.path.exists(os.path.join(project, ".soul", name))):
            out.append(name)
    return out


def witness(path):
    """(number still open, [(id, one line)] for the newest three)."""
    ws = load("tools/witness-status.py")
    found = ws.entries(text_of(path))
    found = found[0] if isinstance(found, tuple) else found
    text = text_of(path)
    blocks = re.split(r"(?m)^(?=ID:\s)", text)[1:]
    last = []
    for b in blocks[-3:]:
        eid = b.split("\n", 1)[0][3:].strip()
        what = re.search(r"(?ms)^WHAT:\s*(.*?)(?=^\S|\Z)", b)
        line = re.sub(r"\s+", " ", what[1]).strip() if what else ""
        last.append((eid, line if len(line) <= 170 else line[:167].rsplit(" ", 1)[0] + " ..."))
    still = sum(1 for b in blocks if re.search(r"(?m)^STATUS:\s*Open\b", b))
    return (still if blocks else 0), last


def gather(project):
    up = load("hooks/upkeep.py")
    cursor, shown = up.cursor_of(project)
    base = os.path.dirname(os.path.dirname(cursor))
    hand = text_of(cursor)
    when = written(hand)
    f = {"shown": shown, "handoff": hand.strip(), "when": when, "missing": missing(base, hand)}
    with ThreadPoolExecutor(3) as pool:
        log = pool.submit(git, project, "log", "-n", "30", "--format=%cd\t%h %s",
                          "--date=format:%Y-%m-%d %H:%M")
        dirty = pool.submit(git, project, "status", "--porcelain")
        branch = pool.submit(git, project, "rev-parse", "--abbrev-ref", "HEAD")
        log, dirty, branch = log.result(), dirty.result(), branch.result()
    f["branch"] = (branch or "").strip()
    f["dirty"] = None if dirty is None else len(dirty.splitlines())
    f["git"] = branch is not None or log is not None or os.path.exists(os.path.join(project, ".git"))
    f["since"] = [ln.split("\t", 1)[1] for ln in (log or "").splitlines()
                  if when and "\t" in ln and ln.split("\t", 1)[0][:len(when)] > when]
    w = store(project, "witness.md")
    f["open"], f["last"] = witness(w) if w else (0, [])
    f["plan"] = []
    plan = store(base, "plan.md")
    if plan and os.path.dirname(plan) == os.path.dirname(store(base, "witness.md") or plan):
        ps = load("tools/plan-status.py")
        rep = ps.report(plan, text_of(plan))
        f["plan"] = [re.sub(r"\s{2,}", "  ", ps._item_line(i, 6).strip()) for i in (rep.get("now") or [])[:4]]
    f["promises"] = load("tools/promises.py").read(project)
    return f


def context(f):
    """What the AI is told."""
    out = ["[Soul] Where this project stands, gathered just now from its files and git. This is "
           "/soul-resume's work, already done: do not repeat it or read these files again to "
           "check it. Asked where things stand, answer from it in two or three lines; given a "
           "task, start the task. What the handoff says is the last session's claim: check a "
           "claim before you build on it."]
    if f["since"]:
        out.append("Commits made after the handoff was written ({}): {}{}".format(
            len(f["since"]), "; ".join(f["since"][:8]), "; ..." if len(f["since"]) > 8 else ""))
    if f["missing"]:
        out.append("Named in the handoff but not found: " + ", ".join(f["missing"][:8]))
    if f["dirty"]:
        out.append("Uncommitted: {} file{} on {}.".format(
            f["dirty"], "" if f["dirty"] == 1 else "s", f["branch"] or "this branch"))
    elif f["dirty"] is None and f["git"]:
        out.append("Git gave no answer in time: the uncommitted files are unknown.")
    if f["plan"]:
        out.append("Plan, in hand now:\n" + "\n".join("  " + p for p in f["plan"]))
    if f["last"]:
        out.append("Newest record entries{}:\n{}".format(
            " ({} still open in all)".format(f["open"]) if f["open"] else "",
            "\n".join("  {} {}".format(*e) for e in f["last"])))
    hand = f["handoff"]
    if hand:
        room = min(HANDOFF, CAP - len("\n\n".join(out)) - 200)
        if len(hand) > room:
            hand = hand[:room].rsplit("\n", 1)[0] + "\n(cut here: read the rest of {})".format(f["shown"])
        out.append("The handoff, {}:\n{}".format(f["shown"], hand))
    else:
        out.append("No handoff file yet.")
    return "\n\n".join(out)


def next_step(hand):
    m = re.search(r"(?ms)^(?:#+\s*)?NEXT(?: STEPS?)?(?::|$)[ \t]*(.*?)(?=^(?:#+ )?[A-Z][A-Z /-]{3,}(?::|$| ?\()|\Z)", hand)
    if not m:
        return ""
    text = re.sub(r"\[(?:read|inherited)\]", "", re.sub(r"\s+", " ", m[1])).strip(" -")
    text = re.sub(r"^1\. ", "", text)
    if re.match(r"(?i)(none|nothing)\b", text):
        return ""
    return text if len(text) <= 130 else text[:127].rsplit(" ", 1)[0] + " ..."


def for_owner(f):
    """One line the owner sees, or nothing when there is nothing to say."""
    bits = []
    step = next_step(f["handoff"])
    if step:
        bits.append("next: " + step)
    if f["promises"]:
        bits.append("{} promise{} kept in view".format(
            len(f["promises"]), "" if len(f["promises"]) == 1 else "s"))
    return "\u2600  Picked up where you left off" + (" \u00b7 " + " \u00b7 ".join(bits) if bits else "")


def session_start(data):
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ""
    if not os.path.isdir(project) or data.get("source") in ("resume", "compact"):
        return None  # a resumed chat holds it; after a summary, upkeep.py speaks
    if not load("hooks/pre-completion-verify.py")._is_soul_project(project):
        return None
    f = gather(project)
    if not f["handoff"] and not f["last"]:
        return None
    return {"systemMessage": for_owner(f),
            "hookSpecificOutput": {"hookEventName": "SessionStart",
                                   "additionalContext": context(f)}}


def main(argv):
    if argv[:1] == ["session-start"]:
        try:
            out = session_start(json.load(sys.stdin))
            if out:
                print(json.dumps(out))
        except Exception:
            pass  # fail open: /soul-resume still works
        return 0
    f = gather(os.path.abspath(argv[0] if argv else "."))
    print(for_owner(f) + "\n\n" + context(f))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
