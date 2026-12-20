#!/usr/bin/env python3
"""Write the handoff file in one step: the AI gives the few lines only it knows, code adds the rest.

    save.py [<project>] < notes        write .soul/handoff.md, then report
    save.py --check [<project>]        what to settle first, and what is still owed; writes nothing

The notes are these headings, each optional but the first; anything else is refused:

    NOW:        where things stand, two or three sentences
    NEXT:       the next action, or "nothing owed"
    ASK:        what only the owner can do: a question, a thing to look at. Written to them
    OWED:       an open check, work not done
    RUNNING:    background work: what, where its output goes, what to do when it ends
    WATCH OUT:  what a newcomer would get wrong and no file says
    DETAILS:    paths worth opening, one line each

Code adds the clock's date and the entries added since the last save. Every part
but NOW and NEXT stays from the old file when the notes leave it out. Each line of the old file
that is not in the new one is printed, so nothing owed disappears unsaid. It refuses a file over 150 lines,
keeps the last five files it replaced in .ai/handoff-before/, remakes the owner's page
(tools/home.py), and syncs the vault when there is one.

/soul-handoff asked the model for all of this in 4,900 words of instructions: $2.12 to $2.32
over the 20 saves of one hard-park run (three Soul runs, 2026-12-20, Sonnet 5.5).
"""
import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief  # noqa: E402
import record  # noqa: E402
from record import FIELDS, Refuse  # noqa: E402

CARRIED = ("ASK", "OWED", "RUNNING", "WATCH OUT", "DETAILS")
MAX_LINES = 150
KEEP = 5  # replaced files
_FIELD = re.compile(r"^({}):[ \t]*(.*)$".format("|".join(FIELDS)))
# Written anew each time, or found by code: the old text of these goes without a word.
_SILENT = {"NOW", "WHERE WE ARE", "NEW ENTRIES", "RECORD UP TO", "PLAN", "UNCONFIRMED"}
ROOM = 8000  # characters of left-out text printed; the rest is named by its file


def parse(text):
    """{field: text} from the notes. Refuse names what is wrong."""
    out, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _FIELD.match(line)
        if m:
            cur = m[1]
            if cur in out:
                raise Refuse(1, "{}: is there twice".format(cur))
            out[cur] = [m[2]]
        elif re.match(r"(NEW ENTRIES|RECORD UP TO)\b", line):
            raise Refuse(1, "leave out {}: code writes it".format(line.split(":")[0]))
        elif cur:
            out[cur].append(line)
        elif line.strip():
            raise Refuse(1, "text before the first heading: {!r}".format(line[:60]))
    out = {k: "\n".join(v).strip("\n").strip() for k, v in out.items()}
    if not out.get("NOW"):
        raise Refuse(1, "NOW: is missing: two or three sentences on where things stand")
    return out


def _same(text):
    return re.sub(r"\W+", " ", re.sub(r"\[(?:read|inherited)[^\]]*\]", "", text)).strip().lower()


def merge(notes, old):
    """(the notes with what carries over, [what carried], [(part, line) of the old file that is
    in no part of the new one])."""
    kept, gone = [], []
    given = dict(notes)
    for name, _, body in record.parts(old):
        field = next((k for k in CARRIED + ("NEXT",) if name == k or name in record.ALIAS.get(k, ())), None)
        if field in CARRIED and field not in given and not record.is_empty(body):
            notes[field] = notes[field] + "\n" + body if field in notes else body
            kept += [(field, i) for i in record.items(body)]
    there = {_same(i) for v in notes.values() for i in record.items(v) + v.split("\n")}
    for name, _, body in record.parts(old):
        if name not in _SILENT and not record.is_empty(body):
            gone += [(name or "a line outside every heading", i) for i in record.items(body) if _same(i) not in there]
    return notes, kept, gone


def told(kept, gone, where):
    """What the AI is told about the old file: nothing it held goes unsaid."""
    out = []
    if kept:
        out.append("carried over, not checked again. Save again without what is over:")
        out += ["  {}: {}".format(k, brief.cut(i, 200)) for k, i in kept]
    if gone:
        out.append("in the old file and not in this one. Save again with any that still holds:")
        room = ROOM
        for n, (k, i) in enumerate(gone):
            room -= len(i)
            if room < 0:
                out.append("  ... and {} more: read {}".format(len(gone) - n, where or "the old file"))
                break
            out.append("  {}: {}".format(k, i))
        else:
            out.append("  (the old file: {})".format(where) if where else "")
    return [o for o in out if o]


def new_entries(project, old, repo):
    """Entries added since the last save. The file holds the last ids it knew, per repo; an
    older file holds only a date, so there only witness entries that are surely later count."""
    got = record.ids_of(project)
    for name, tag, body in record.parts(old):
        if name == "RECORD UP TO" and tag.strip("[]") == repo:
            marks = dict(re.findall(r"(witness|ideas) (\S+?)(?:,|$)", body))
            return [i for n in ("witness", "ideas") for i in
                    (got[n][len(got[n]) - got[n][::-1].index(marks[n]):] if marks.get(n) in got[n] else
                     got[n] if n not in marks else [])]
    if not old.strip():
        return got["witness"] + got["ideas"]
    if repo:
        return []  # the lead's file, and this repo's first save into it: nothing to compare with
    when = brief.written(old) or "9999"
    path = record.store(project, "witness.md")
    found = record.load("tools/witness-status.py").entries(record.text_of(path)) if path else []
    out = []
    for e in found:
        day = re.match(r"\d{4}-\d\d-\d\d", e["when"] or "")
        # An entry has a day and no hour: on the handoff's own day it counts only when that
        # file gives no hour either, and never when the file already names it.
        later = day and (day[0] > when[:10] or (day[0] == when))
        if later and not re.search(re.escape(e["id"]) + r"\b", old):
            out.append(e["id"])
    return out


def build(project, notes, old, repo):
    notes, kept, gone = merge(notes, old)
    lines = ["# Handoff \u2014 " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    for k in FIELDS:
        if notes.get(k):
            lines += [k + ":" + ("\n" if "\n" in notes[k] else " ") + notes[k], ""]
    new = new_entries(project, old, repo)
    lines.append("NEW ENTRIES: " + (", ".join(new) if new else "none"))
    tag = " [{}]".format(repo) if repo else ""
    last = record.ids_of(project)
    lines.append("RECORD UP TO{}: {}".format(tag, ", ".join(
        "{} {}".format(n, last[n][-1]) for n in ("witness", "ideas") if last[n]) or "empty"))
    lines += ["RECORD UP TO{}: {}".format(" " + t if t else "", b) for n, t, b in record.parts(old)
              if n == "RECORD UP TO" and t.strip("[]") != repo]  # the other repos' places
    return "\n".join(lines).rstrip() + "\n", kept, gone, new


def check(project):
    """What to settle before a save."""
    out = []
    n, _ = brief.witness(project)
    if n:
        out.append("- {} record entries are Open: set STATUS on those this session settled "
                   "(tools/witness-status.py . lists them).".format(n))
    cursor, _, keeper = record.handoff_of(project)
    plan = record.plan_of(keeper)
    if plan and record.load("hooks/upkeep.py").upkeep_answer(project, "plan") != "off":
        out.append("- The plan: update each item this session moved in {}.".format(
            plan if keeper != project else os.path.relpath(plan, project).replace(os.sep, "/")))
    live = record.load("tools/promises.py").read(project)
    if live:
        out.append("- Promises kept ({}): did this session hear a new one, or end one?".format(len(live)))
    old = record.text_of(cursor)
    for name, _, body in record.parts(old):
        if name not in _SILENT | {"NEXT", "NEXT STEP", "NEXT STEPS"} and not record.is_empty(body):
            out.append("- {} now. Check each; write the ones that still hold:\n{}".format(
                name or "Outside every heading", "\n".join("    - " + i for i in record.items(body))))
    return out


def sync(project):
    """The vault's own report line, or None with no vault."""
    if not record.vault().is_link(os.path.join(project, ".soul")):
        return None
    r = subprocess.run([sys.executable, os.path.join(record.ROOT, "tools", "vault.py"), "sync", project],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL)
    said = (r.stdout + r.stderr).strip().replace("\n", "; ")
    return "vault: " + (said or "no answer") + ("" if r.returncode == 0 else
                                                " (exit {}: tell the owner)".format(r.returncode))


def keep_replaced(keeper, old):
    """Put the replaced file in .ai/handoff-before/, where git does not pick it up. Returns its
    path, or None when there is nothing to keep or no place git ignores."""
    if not old.strip() or not record.private(keeper, "handoff-before/x"):
        return None
    folder = os.path.join(keeper, ".ai", "handoff-before")
    name = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f.md")
    record.write(os.path.join(folder, name), old)
    for n in sorted(n for n in os.listdir(folder) if re.fullmatch(r"\d{8}-\d{6}-\d{6}\.md", n))[:-KEEP]:
        os.remove(os.path.join(folder, n))
    return os.path.join(folder, name)


def save(project, text):
    """Returns the lines to print."""
    notes = parse(text)
    cursor, shown, keeper = record.handoff_of(project)
    if record.steps_out(cursor):
        raise Refuse(1, "{} is a link to a file elsewhere".format(shown))
    repo = "" if os.path.realpath(keeper) == os.path.realpath(project) else os.path.basename(os.path.realpath(project))
    with record.lock(cursor):
        old = record.exact(cursor)
        body, left, gone, new = build(project, notes, old, repo)
        n = len(body.splitlines())
        if n > MAX_LINES:
            raise Refuse(1, "{} lines; the most is {}. Move what happened into the record (witness.md) "
                            "and point at it".format(n, MAX_LINES))
        where = keep_replaced(keeper, old)
        record.write(cursor, body)
    out = ["saved {} ({} lines){}".format(shown if project == os.path.abspath(".") else cursor, n,
                                          "; it replaced the one of " + brief.written(old) if brief.written(old) else "")]
    if old.strip() and not where:
        out.append("the replaced file was not kept: git does not ignore .ai/ here")
    out += told(left, gone, where)
    lost = brief.missing(keeper, body)
    if lost:
        out.append("named but not found: " + ", ".join(lost))
    if new:
        out.append("tell the owner: \u2600  Added {} \u2014 say no to strike any.".format(", ".join(new)))
    try:
        out.append("the owner's page: " + record.load("tools/home.py").write(project))
    except Exception as e:  # the save stands without it
        out.append("the owner's page was not remade: {}".format(e.args[1] if isinstance(e, Refuse) else e))
    v = sync(keeper)
    return out + ([v] if v else [])


def main(argv):
    only_check = "--check" in argv
    rest = [a for a in argv if a != "--check"]
    if len(rest) > 1 or any(a.startswith("-") for a in rest):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    try:
        project = record.need_home(rest[0] if rest else ".")
        if only_check:
            print("\n".join(check(project)) or "nothing left to record")
        else:
            print("\n".join(save(project, sys.stdin.read())))
    except Refuse as e:
        print("save.py: nothing written. {}".format(e.args[1]), file=sys.stderr)
        return e.args[0]
    except OSError as e:
        print("save.py: not finished. {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        import winutf8
        winutf8.ensure()
    sys.exit(main(sys.argv[1:]))
