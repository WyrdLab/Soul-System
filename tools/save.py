#!/usr/bin/env python3
"""Write the handoff file in one step: the AI gives the few lines only it knows, code adds the rest.

    save.py [<project>] < notes        write .soul/handoff.md, then report
    save.py --check [<project>]        what to settle, and what is still owed; writes nothing (a save
                                       prints the same list, less the old parts, after writing)

The notes are these headings, each optional but the first; anything else is refused:

    NOW:        where things stand, two or three sentences
    NEXT:       the next action, a line for each piece of work in hand, or "nothing owed"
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
NOTHING = re.compile(r"(?i)(?:none|nothing)\b")
_FIELD = re.compile(r"^({}):[ \t]*(.*)$".format("|".join(FIELDS)))
# Found by code: the old text of these goes without a word.
_SILENT = {"NEW ENTRIES", "RECORD UP TO"}
_NOW = ("NOW", "WHERE WE ARE")
# A heading in another dress ("## ASK:", "**OWED:**") is the heading. Any other label that asks for a
# place of its own is refused under NOW and NEXT: it became part of the text above it, and the next save dropped it
# (review, 2026-12-22). Not every capital word: "README: ..." is a line of DETAILS.
_DRESSED = re.compile(r"^(?:#{{1,6}}[ \t]+(?:\*\*|__)?|\*\*|__)({})(?:(?::(?:\*\*|__)?|(?:\*\*|__):)[ \t]*(.*)|(?:\*\*|__)?[ \t]*)$".format(
    "|".join(FIELDS)))
_STRAY = re.compile(r"^(?:#{{1,6}}[ \t]+)?(?:\*\*|__)?({}|BLOCKED|BLOCKERS?|TODO|QUESTIONS?|WAITING|PENDING|DECIDE)(?:\*\*|__)?:".format(
    "|".join(a for k in record.ALIAS.values() for a in k)))
# Every later session reads the handoff on every turn (the start page carries it): in the ten-promise park
# (2026-12-20) one note's WATCH OUT reached 3,000 characters, most of it rules park.py's check already held,
# and ASK 1,900, a pile of "say if you want". A note past these is told so; it is never refused.
LONG = {"WATCH OUT": 1500, "ASK": 1000}
ROOM = 8000  # characters of left-out text printed; the rest is named by its file


def parse(text):
    """{field: text} from the notes. Refuse names what is wrong."""
    out, at, cur = {}, {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _FIELD.match(line) or _DRESSED.match(line)
        if m:
            cur = m[1]
            if cur in out:
                raise Refuse(1, "{}: is there twice".format(cur))
            rest = m[2] or ""
            out[cur], at[cur] = [rest], len(line) - len(rest)
        elif re.match(r"(NEW ENTRIES|RECORD UP TO)\b", line):
            raise Refuse(1, "leave out {}: code writes it".format(line.split(":")[0]))
        elif cur in ("NOW", "NEXT") and _STRAY.match(line):  # in a list it is a line of the list, and carries
            raise Refuse(1, "{}: is not a heading here. The next step goes under NEXT, what waits for the owner under "
                            "ASK, open work under OWED, a warning under WATCH OUT".format(_STRAY.match(line)[1]))
        elif cur:
            out[cur].append(line)
        elif line.strip():
            raise Refuse(1, "text before the first heading: {!r}".format(line[:60]))
    out = {k: record.block(v, at[k]) for k, v in out.items()}
    if not out.get("NOW"):
        raise Refuse(1, "NOW: is missing: two or three sentences on where things stand")
    return out


def _same(text):
    """For telling whether a line is still there: wording aside, but "-5 K" is not "+5 K"."""
    text = re.sub(r"(?<![\w.])([-+<>=~\u2212])(?=\s?\d)", lambda m: " sign{} ".format(ord(m[1])), text)
    return re.sub(r"\W+", " ", re.sub(r"\[(?:read|inherited|unchecked)[^\]]*\]", "", text)).strip().lower()


def merge(notes, old):
    """(the notes with what carries over, [what carried], [(part, line) of the old file that is
    in no part of the new one])."""
    kept, gone = [], []
    given = dict(notes)
    for name, _, body in record.parts(old):
        field = next((k for k in CARRIED + ("NEXT",) if name == k or name in record.ALIAS.get(k, ())), None)
        if field in CARRIED and field not in given and not record.is_empty(body):
            body = aged(body, old) if field in _CHECKED_EACH_TIME else body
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
    was = [i for k, i in gone if k in _NOW]
    gone = [(k, i) for k, i in gone if k not in _NOW]
    if was:
        out.append("the NOW this save replaced. Something in it that still holds (a warning, an open choice) goes "
                   "under WATCH OUT, ASK or OWED: save again with it.")
        out += ["  " + i for i in was]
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
    """What this session added. A second save in one session keeps the first one's list: the
    owner is told of every entry once more at the next start, and may strike any (SOUL-A031)."""
    new = record.later_entries(project, old, repo)
    gone = record.struck(project)
    if record.same_session(old):
        before = "".join(b for n, _, b in record.parts(old) if n == "NEW ENTRIES")
        listed = [] if record.is_empty(before) else [i for i in re.split(r",\s*", before) if i]
        new = listed + [i for i in new if i not in listed]
    return [i for i in new if i not in gone]


_AGE = re.compile(r"\s*\[unchecked since (\d{4}-\d\d-\d\d), (\d+) saves?\]")
_CHECKED_EACH_TIME = ("OWED", "RUNNING")
TOO_OLD = 3


def aged(body, old):
    """A carried part, each line marked with how long nobody has looked at it. An open check is
    a claim: two projects acted on a stale one (SOUL-F061, F067)."""
    same = record.same_session(old)
    today = datetime.date.today().isoformat()

    def mark(text):
        m = _AGE.search(text)
        if same:  # this session wrote it, or looked at it: nothing is older
            return text.rstrip()  # the join adds the line break: with both, each save added a blank line
        since, n = (m[1], int(m[2]) + 1) if m else (today, 1)
        return "{} [unchecked since {}, {} save{}]".format(_AGE.sub("", text).rstrip(), since, n, "" if n == 1 else "s")

    lead = r"(?:[-*]|\d+[.)]|\(\d+\))[ \t]"
    starts = [m.start() for m in re.finditer(r"(?m)^" + lead, body)]
    if not starts:
        return mark(body)
    cuts = ([0] if starts[0] else []) + starts + [len(body)]
    return "\n".join(mark(body[i:j]) if body[i:j].strip() else "" for i, j in zip(cuts, cuts[1:]))


def overdue(text):
    return [i for f in _CHECKED_EACH_TIME for i in record.items(record.part(text, f))
            if _AGE.search(i) and int(_AGE.search(i)[2]) >= TOO_OLD]


def build(project, notes, old, repo):
    notes, kept, gone = merge(notes, old)
    beside(notes, old)
    lines = ["# Handoff \u2014 " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    for k in FIELDS:
        if notes.get(k):
            lines += [k + ":" + ("\n" if "\n" in notes[k] else " ") + notes[k], ""]
    new = new_entries(project, old, repo)
    lines.append("NEW ENTRIES: " + (", ".join(new) if new else "none"))
    tag = " [{}]".format(repo) if repo else ""
    last = record.ids_of(project)
    lines.append("RECORD UP TO{}: {}".format(tag, ", ".join(
        "{} {}".format(n, last[n][-1]) for n in ("witness", "ideas") if last[n]) or "empty") +
        (", session " + record.session() if record.session() else ""))
    lines += ["RECORD UP TO{}: {}".format(" " + t if t else "", b) for n, t, b in record.parts(old)
              if n == "RECORD UP TO" and t.strip("[]") != repo]  # the other repos' places
    return "\n".join(lines).rstrip() + "\n", kept, gone, new


def ideas_to_settle(project, hand, repo=""):
    """Ideas this session may have built: those being developed, and those its new record
    entries or the plan's current items name."""
    path = record.store(project, "ideas.md")
    if not path:
        return []
    status = record.load("tools/ideas-status.py")
    live = {i["id"]: i for i in status.report(path, record.text_of(path))["open"]}
    log, plan = record.store(project, "witness.md"), record.plan_of(project)
    new = record.later_entries(project, hand, repo)
    said = " ".join(e["what_full"] + " " + (e["status_full"] or "") for e in record.load("tools/witness-status.py")
                    .entries(record.text_of(log)) if e["id"] in new) if log else ""
    if plan:
        ps = record.load("tools/plan-status.py")
        busy = {i["id"] for i in ps.report(plan, record.text_of(plan))["now"]}
        said += " ".join(ln for ln in record.text_of(plan).splitlines() if any("[" + b + "]" in ln for b in busy))
    ids = [i for i, e in live.items() if e["state"] == "Maturing" or re.search(re.escape(i) + r"(?!\d)", said)]
    if not ids:
        return []
    return ["- Ideas this session built, parked or declined? `note.py . status <id>` with Raw, Maturing, "
            "Parked, Built or Declined, then ` \u2014 <note>` (built in part stays `Maturing \u2014 built in part "
            "(what is left)`):\n" + "\n".join("    {}  {}  {}".format(i, live[i]["state"], live[i]["title"]) for i in ids[:8]) + (
                "\n    ... and {} more: tools/ideas-status.py".format(len(ids) - 8) if len(ids) > 8 else "")]


def plan_lines(project, keeper):
    """The plan's upkeep, and what plan-status.py flags in it."""
    up = record.load("hooks/upkeep.py")
    plan = record.plan_of(keeper)
    where = record.vault().answer(keeper, "plan") or ""
    if plan and where.lower() != "off":
        shown = plan if keeper != project else os.path.relpath(plan, project).replace(os.sep, "/")
        out = ["- The plan, {}: the status word of each item this session moved; new follow-ups, each with "
               "its source; items that rested on a replaced decision; a Done item leaves once its record entry "
               "exists; the `Updated:` line.".format(shown)]
        ps = record.load("tools/plan-status.py")
        said = ps.text_report(ps.report(plan, record.text_of(plan)))
        flags = [ln for ln in said[1:] if not ln.startswith(("Now:", "Next", "  ", "Updated "))]
        return out + ["    to fix there: " + ln for ln in flags]
    if where.lower() == "off" or plan:
        return []
    if where:
        path = os.path.expanduser(where)
        if "://" not in where and not os.path.exists(os.path.join(keeper, path)):
            return ["- The plan is recorded as kept at {}, and nothing is there. In a save the owner asked for, "
                    "ask once where it went and record it (`init-status.py record . plan '<x>'`, or `off`); in any "
                    "other, name it under OWED.".format(where)]
        return []
    # `upkeep: off` stops what Soul starts by itself; the offer is made only in a save the owner typed.
    # In a repo inside a lead repo the plan is the lead's: nothing is offered from here.
    if os.path.realpath(keeper) != os.path.realpath(project) or os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "0":
        return []
    own = os.path.isfile(os.path.join(keeper, "plan.md"))
    return ["- " + ("Soul keeps no plan here (the plan.md at the root is the project's own, never edited: the owner "
                    "may name it, `init-status.py record . plan plan.md`)." if own else "No plan.md yet.") + " If open work goes on into the next session AND the owner typed this save: ask "
            "once whether to start one (details.md, step 1). Never in a save a reminder or a script started."]


def check(project, after=False):
    """What to settle before a save; after=True: what to settle once it is saved (the save already
    printed the old lines it dropped, so the old file's parts are not listed again)."""
    out = []
    n, _ = brief.witness(project)
    if n:
        out.append("- {} record entries are Open: set STATUS on those this session settled "
                   "(tools/witness-status.py . lists them).".format(n))
    cursor, _, keeper = record.handoff_of(project)
    old = record.text_of(cursor)
    out.append("- A decision that replaced an earlier one: is the old entry marked? "
               "(`note.py . status <old id>`, `Superseded by <new id>`; ask when you only infer it)")
    out += ideas_to_settle(project, old, "" if os.path.realpath(keeper) == os.path.realpath(project)
                           else os.path.basename(os.path.realpath(project)))
    out += plan_lines(project, keeper)
    due = record.load("hooks/upkeep.py").mind_due(project)
    if due:
        out.append("- The Mind is due: {} record entries since {}. Run /soul-distill{}.".format(
            *due, " only if the owner wants it: upkeep is off here"
            if record.load("hooks/upkeep.py").upkeep_answer(project) == "off" else " now"))
    try:
        live = record.load("tools/promises.py").read(project)
    except Refuse as e:
        live, _ = [], out.append("- The promises cannot be read: {}. Tell the owner.".format(e.args[1]))
    if live:
        out.append("- Promises kept ({}): did this session hear a new one, or end one?".format(len(live)))
    for name, _, body in ([] if after else record.parts(old)):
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
                                                " (exit {}: tell the owner, word for word; never stash, reset "
                                                "or remove a lock yourself. details.md says what each exit means)"
                                                .format(r.returncode))


def keep_replaced(keeper, old):
    """Put the replaced file in .ai/handoff-before/, where git does not pick it up. Returns its
    path, or None when there is nothing to keep or no place git ignores."""
    if not old.strip() or not record.private(keeper, "handoff-before/x"):
        return None
    folder = os.path.join(keeper, ".ai", "handoff-before")
    name = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f.md")
    try:
        record.write(os.path.join(folder, name), old)
    except OSError:  # a folder it may not write: the save itself still goes on
        return None
    for n in sorted(n for n in os.listdir(folder) if re.fullmatch(r"\d{8}-\d{6}-\d{6}\.md", n))[:-KEEP]:
        os.remove(os.path.join(folder, n))
    return os.path.join(folder, name)


def beside(notes, old):
    """Another session saved here after this one began: its next step is not this one's to replace, so
    it stays in NEXT, a line of its own (SOUL-324, Q146). Where no start is known: as before."""
    began, when = record.began(), record.written(old)
    if not began or not when or len(when) < 16 or when < began or record.same_session(old) or not record.saved_by(old):
        return
    mine = notes.get("NEXT", "")
    there = {_same(i) for i in record.items(mine)}
    more = [i for i in record.items(record.part(old, "NEXT")) if _same(i) not in there and not NOTHING.match(i)]
    if more:
        first = [] if NOTHING.match(mine.strip() or "none") else record.items(mine)
        notes["NEXT"] = "\n".join("- " + re.sub(r"\s*\n\s*", " ", i) for i in first + more)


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
            raise Refuse(1, "{} lines; the most is {}{}. Move what happened into the record (witness.md) "
                            "and point at it".format(n, MAX_LINES, "; {} of the lines carried over from the old file, "
                                                     "because the notes left their part out".format(
                                                         sum(len(i.split("\n")) for _, i in left)) if left else ""))
        where = keep_replaced(keeper, old)
        record.write(cursor, body)
    out = ["saved {} ({} lines){}".format(cursor, n,
                                          "; it replaced the one of " + record.written(old) if record.written(old) else "")]
    if old.strip() and not where:
        out.append("the replaced file was not kept: .ai/ cannot be written here, or git does not ignore it")
    out += told(left, gone, where)
    lost = brief.missing(keeper, body)
    if lost:
        out.append("named but not found: " + ", ".join(lost))
    if new:
        out.append("tell the owner: \u2600  Added {} \u2014 say no to strike any. (Leave out those they "
                   "dictated.) On a no, mark it, never delete it: `note.py . status <id>` with `Declined by the owner "
                   "<date>` (an idea: `Declined \u2014 by the owner <date>`).".format(", ".join(new)))
    for part, most in LONG.items():
        size = len(record.part(body, part))
        if size > most:
            out.append("{} is {} characters (keep it under {}): every turn of every later session reads it. {}".format(
                part, size, most, "Keep what no file says; a rule a check in the code holds goes in a comment at that "
                "check" if part == "WATCH OUT" else "Keep what blocks work or waits on the owner; fold the rest into "
                "one line, or drop what they let pass"))
    settle = check(project, after=True)
    if not new:  # in the council-deck test (2026-12-22) three projects of 11 sessions ended with 0, 0 and 1 entries
        settle.insert(0, "- No record entry was added since the last save. Did the owner decide, turn down or change something, "
                         "or leave a choice to you? Record each with its reason (`note.py . witness`, TYPE: Decision): the work "
                         "shows what was done, not why, nor what was turned down. Nothing decided: go on.")
    if settle:  # one call where there were two: --check, then the save (2026-12-21, cost)
        out.append("settle these in the record now (save again only if the note changes):")
        out += settle
    late = overdue(body)
    if late:
        out.append("nobody has checked these for {} saves or more. Check each now, or drop it, and save again "
                   "with OWED and RUNNING as they then stand:".format(TOO_OLD))
        out += ["  " + brief.cut(i, 200) for i in late]
    if not old.strip() and not record.vault().is_link(os.path.join(keeper, ".soul")) and record.git(
            keeper, "rev-parse", "--git-dir") and not record.git(keeper, "check-ignore", ".soul/handoff.md"):
        out.append("git tracks .soul/handoff.md here, and it holds the owner's words: say so once, and offer to "
                   "add it to .gitignore.")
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
