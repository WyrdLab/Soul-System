#!/usr/bin/env python3
"""Write the handoff file in one step: the AI gives the few lines only it knows, code adds the rest.

    save.py [<project>] < notes        write .soul/handoff.md, then report
    save.py --check [<project>]        what is left to record before saving; writes nothing

The notes are these headings, each optional but the first; anything else is refused:

    NOW:        where things stand, two or three sentences
    NEXT:       the next action, or "nothing owed"
    OWED:       a question waiting for the owner, an open check, work not done
    RUNNING:    background work: what, where its output goes, what to do when it ends
    WATCH OUT:  what a newcomer would get wrong and no file says
    DETAILS:    paths worth opening, one line each

Code adds the clock's date, the entries added since the last save, and the plan's and the
promises' places. It keeps OWED and RUNNING from the old file when the notes leave them
out, and says so: those are the two a careless save would lose. It refuses a file over 150
lines, keeps the file it replaces in .ai/handoff-before.md, remakes the owner's page
(tools/home.py), and syncs the vault when there is one.

/soul-handoff asked the model for all of this in 4,900 words of instructions: $2.12 to
$2.32 over the 20 saves of one hard-park run (three Soul runs, 2026-12-20, Sonnet 5.5).
"""
import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief  # noqa: E402

FIELDS = ("NOW", "NEXT", "OWED", "RUNNING", "WATCH OUT", "DETAILS")
CARRIED = ("OWED", "RUNNING")
OLD_NAMES = {"OWED": "OPEN GATES", "RUNNING": "RUNNING"}  # in a file written before this tool
MAX_LINES = 150
EMPTY = re.compile(r"(?i)^(none|nothing|nothing owed|n/a|-)?\.?(\s*\[read\])?$")
_FIELD = re.compile(r"^(NOW|NEXT|OWED|RUNNING|WATCH OUT|DETAILS):[ \t]*(.*)$")


def parse(text):
    """{field: text} from the notes. ValueError names what is wrong."""
    out, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _FIELD.match(line)
        if m:
            cur = m[1]
            if cur in out:
                raise ValueError("{}: is there twice".format(cur))
            out[cur] = [m[2]]
        elif cur:
            out[cur].append(line)
        elif line.strip():
            raise ValueError("text before the first heading: {!r}".format(line[:60]))
    out = {k: "\n".join(v).strip("\n").strip() for k, v in out.items()}
    if not out.get("NOW"):
        raise ValueError("NOW: is missing: two or three sentences on where things stand")
    return out


def old_field(text, field):
    """What the file being replaced says for a field, in either layout; '' when empty."""
    for name in (field, OLD_NAMES.get(field, field)):
        m = re.search(r"(?ms)^{}(?: \([^\n]*\))?:[ \t]*(.*?)(?=^[A-Z][A-Z /-]{{2,}}(?::| \()|\Z)".format(name), text)
        if m:
            body = m[1].strip()
            return "" if EMPTY.match(body) or re.match(r"(?i)none\b[^\n]*\Z", body) else body
    return ""


# Headings the old layout had whose content is elsewhere now: the date, the plan, the record.
_REPLACED = {"WHERE WE ARE", "NEXT STEP", "NEW ENTRIES", "RECORD UP TO", "PLAN", "OPEN GATES",
             "LIVE AL", "UNCONFIRMED", "SUGGESTED ROLES / SKILLS"}


def left_behind(text):
    """Headings of the file being replaced that hold something this file has no place for."""
    out = []
    for m in re.finditer(r"(?ms)^([A-Z][A-Z /-]{2,}?)(?: \([^\n]*\))?:[ \t]*(.*?)(?=^[A-Z][A-Z /-]{2,}(?::| \()|\Z)", text):
        if m[1] not in FIELDS and m[1] not in _REPLACED and not re.match(r"(?i)\s*(none\b|\Z)", m[2]):
            out.append(m[1])
    return out


def ids(path):
    return re.findall(r"(?m)^(?:ID:\s+|## )([A-Z][A-Z0-9-]*-[A-Z]?\d+)\b", brief.text_of(path)) if path else []


def new_entries(project, old):
    """Record entries with a date after the last save's, by the entry's own date; the file
    being replaced lists those it already announced."""
    said = set(re.findall(r"\b[A-Z][A-Z0-9-]*-[A-Z]?\d+\b", old))
    seen = re.search(r"(?m)^RECORD UP TO:\s*(.*)$", old)
    marks = dict(re.findall(r"(\w+) (\S+-[A-Z]?\d+)", seen[1])) if seen else {}
    out = []
    for name in ("witness", "ideas"):
        got = ids(brief.store(project, name + ".md"))
        if name in marks and marks[name] in got:
            out += got[got.index(marks[name]) + 1:]
        elif old:  # an older layout: only the tail it did not name
            tail = []
            for i in reversed(got):
                if i in said:
                    break
                tail.append(i)
            out += tail[::-1] if len(tail) < len(got) else []
        else:
            out += got
    return out


def build(project, notes, old):
    kept = []
    for k in CARRIED:
        if k not in notes:
            was = old_field(old, k)
            if was:
                notes[k] = was
                kept.append(k)
    lines = ["# Handoff \u2014 " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    for k in FIELDS:
        if notes.get(k):
            body = notes[k]
            lines += [k + ":" + ("\n" if "\n" in body else " ") + body, ""]
    new = new_entries(project, old)
    lines.append("NEW ENTRIES: " + (", ".join(new) if new else "none"))
    last = [(n, ids(brief.store(project, n + ".md"))) for n in ("witness", "ideas")]
    lines.append("RECORD UP TO: " + (", ".join("{} {}".format(n, g[-1]) for n, g in last if g) or "empty"))
    return "\n".join(lines).rstrip() + "\n", kept, new


def check(project):
    """What the AI should settle before it saves: each line is a thing to do, or nothing."""
    out = []
    w = brief.store(project, "witness.md")
    if w:
        n, _ = brief.witness(w)
        if n:
            out.append("{} record entries are Open: set STATUS on those this session settled "
                       "(tools/witness-status.py . lists them).".format(n))
    plan = brief.store(project, "plan.md")
    if plan:
        out.append("The plan: update each item this session moved in {}.".format(
            os.path.relpath(plan, project)))
    live = brief.load("tools/promises.py").read(project)
    if live:
        out.append("Promises kept ({}): did this session hear a new one, or end one?".format(len(live)))
    return out


def sync(project):
    """The vault's own report line, or None with no vault."""
    if not os.path.islink(os.path.join(project, ".soul")):
        return None
    r = subprocess.run([sys.executable, os.path.join(brief.ROOT, "tools", "vault.py"), "sync", project],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL)
    said = (r.stdout + r.stderr).strip().replace("\n", "; ")
    return "vault: " + (said or "no answer") + ("" if r.returncode == 0 else " (exit {}: tell the owner)".format(r.returncode))


def main(argv):
    only_check = "--check" in argv
    rest = [a for a in argv if a != "--check"]
    if len(rest) > 1 or any(a.startswith("-") for a in rest):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    project = os.path.abspath(rest[0] if rest else ".")
    if only_check:
        print("\n".join("- " + x for x in check(project)) or "nothing left to record")
        return 0
    cursor, shown = brief.load("hooks/upkeep.py").cursor_of(project)
    old = brief.text_of(cursor)
    try:
        text, kept, new = build(project, parse(sys.stdin.read()), old)
        n = len(text.splitlines())
        if n > MAX_LINES:
            raise ValueError("{} lines; the most is {}. Move what happened into the record "
                             "(witness.md) and point at it".format(n, MAX_LINES))
    except ValueError as e:
        print("save.py: nothing written. {}".format(e), file=sys.stderr)
        return 1
    before = os.path.join(project, ".ai", "handoff-before.md")
    if old and not (left_behind(brief.text_of(before)) and not left_behind(old)
                    and brief.written(old) and brief.written(old)[:10] == datetime.date.today().isoformat()):
        # the second save of a day must not replace the copy whose sections it was told to carry
        os.makedirs(os.path.dirname(before), exist_ok=True)
        with open(before, "w", encoding="utf-8", newline="\n") as f:
            f.write(old)
    os.makedirs(os.path.dirname(cursor), exist_ok=True)
    with open(cursor + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(cursor + ".tmp", cursor)
    print("saved {} ({} lines)".format(shown, n))
    for k in kept:
        print("kept {} from the last one: say `{}: none` if it is over".format(k, k))
    lost = left_behind(old)
    if lost:
        print("not carried over: {}. Save again with what still holds, under OWED or DETAILS "
              "(the last file is .ai/handoff-before.md)".format(", ".join(lost)))
    gone = brief.missing(os.path.dirname(os.path.dirname(cursor)), text)
    if gone:
        print("named but not found: " + ", ".join(gone))
    if new:
        print("tell the owner: \u2600  Added {} \u2014 say no to strike any.".format(", ".join(new)))
    try:
        print("the owner's page: " + brief.load("tools/home.py").write(project))
    except Exception as e:  # the save stands without it
        print("the owner's page was not remade: {}".format(e))
    v = sync(os.path.dirname(os.path.dirname(cursor)))
    if v:
        print(v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
