#!/usr/bin/env python3
"""Add one entry to this project's record: the AI gives the words, code does the rest.

    note.py [<project>] idea    < text      first line the title, the rest optional
    note.py [<project>] witness < fields    WHAT: and TYPE:, then any of WHERE: FILES:
                                            MATTERS: CONSEQUENCE: STATUS: REPLACES:
                                            RESTS ON:
    note.py [<project>] status <id> < words the new STATUS of an entry that is there
    --code THERMAL   the short code for the ids, only when the project has none yet

Code finds the record, takes the next free id under a lock, writes the date from the clock,
keeps the file's own layout and line endings, checks what a reporting pipeline reads (the
TYPE word, the headline's length), and reads the entry back. It refuses rather than writes a
bad entry. REPLACES: <id>, or <id> (<the part>), marks the older entry as replaced and lists
the files that still cite it; a Decision without it is shown the older decisions it looks
like. RESTS ON: <id>, or a few words, names what the entry holds only as long as; when that is
replaced or let go, the entry is listed as open again. In the long-project test the shortened skill marked the replaced decision in 0 of 3
runs, the old 4,900 words in 3 of 3 (2026-12-20). It never starts a record in a project that has none (exit 3: what to do then
is in skills/soul-capture/details.md).
"""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import record  # noqa: E402
from record import Refuse  # noqa: E402

TYPES = ("Result", "Milestone", "Outside", "Decision", "Finding", "Problem", "Concern", "Work")
HIGHLIGHT = TYPES[:3]
FIELDS = ("WHERE", "WHAT", "TYPE", "FILES", "MATTERS", "CONSEQUENCE", "STATUS", "REPLACES", "RESTS ON")
HEADLINE = 150
_FIELD = re.compile(r"^({}):[ \t]*(.*)$".format("|".join(FIELDS)))


def fields(text):
    out, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _FIELD.match(line)
        if m:
            if m[1] in out:
                raise Refuse(1, m[1] + ": is there twice")
            cur = m[1]
            out[cur] = [m[2]]
        elif cur:
            out[cur].append(line)
        elif line.strip():
            raise Refuse(1, "text before the first field: {!r}".format(line[:60]))
    out = {k: "\n".join(v).strip() for k, v in out.items()}
    return {k: v for k, v in out.items() if v}


def witness_entry(eid, text):
    f = fields(text)
    for need in ("WHAT", "TYPE"):
        if need not in f:
            raise Refuse(1, need + ": is missing")
    word = re.match(r"\w*", f["TYPE"])[0]
    if word not in TYPES:
        raise Refuse(1, "TYPE starts with one of: " + ", ".join(TYPES))
    head = re.match(r"(?s).*?(?:[.!?][\"\u201d')]*(?=\s|$)|$)", re.sub(r"\s+", " ", f["WHAT"]))[0]
    if len(head) > HEADLINE:
        raise Refuse(1, "the first sentence of WHAT is {} characters; the most is {}. Put a short "
                        "headline sentence first and leave the owner's words whole after it"
                        .format(len(head), HEADLINE))
    if word in HIGHLIGHT and "MATTERS" not in f:
        raise Refuse(1, "a {} needs MATTERS: one plain sentence, who gains and what they can now "
                        "do, then its source in parentheses; or `unknown`".format(word))
    f.setdefault("STATUS", "Resolved" if word in HIGHLIGHT + ("Decision", "Work") else "Open")
    rows = [("ID", eid), ("WHEN", datetime.date.today().isoformat())]
    rows += [(k, f[k]) for k in FIELDS if k in f and k != "REPLACES"]
    body = "\n".join("{:<13}{}".format(k + ":", re.sub(r"\n[ \t]*", "\n" + " " * 13, v)) for k, v in rows)
    if "```" in body:
        raise Refuse(1, "leave out ``` fences: the entry is kept in one")
    return "```\n" + body + "\n```\n"


def idea_entry(eid, text, store):
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").strip().split("\n")]
    title, rest = lines[0].strip(), "\n".join(lines[1:]).strip()
    if not title:
        raise Refuse(1, "give the idea: its first line is the title")
    if re.search(r"(?m)^\s*(?:```|~~~)", text):
        raise Refuse(1, "leave out ``` fences: an open one hides the entries after it")
    if _field_style(store):
        out = "```\nID:        {}\nSTATUS:    Raw\nIDEA:      {}\n".format(eid, title)
        return out + (re.sub(r"(?m)^(?=.)", " " * 11, rest) + "\n" if rest else "") + "```\n"
    if re.findall(r"(?m)^(- \*\*|#{2,4} )[A-Z][A-Z0-9_-]*-I\d+", store)[-1:] == ["- **"]:
        return "- **{}** \u2014 {}\n  STATUS:    Raw\n".format(eid, title) + (
            re.sub(r"(?m)^(?=.)", "  ", rest) + "\n" if rest else "")
    return "## {} \u2014 {}\nSTATUS:    Raw\n".format(eid, title) + ("\n" + rest + "\n" if rest else "")


def _field_style(store):
    starts = re.findall(r"(?m)^(ID:\s+|- \*\*|#{2,4} )[A-Z][A-Z0-9_-]*-I\d+", store)
    return bool(starts) and starts[-1].startswith("ID:")


# ---------------------------------------------------------------- an entry that is there

_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[A-Z]?\d+"
_STARTS = re.compile(r"(?:ID:\s+|#{1,6}\s+|[-*]\s+\*\*)(" + _ID + r")(?![\w-])")
_STATUS = re.compile(r"^(\s*(?:[-*]\s+)?(?:\*\*STATUS:\*\*|STATUS:)\s*)(.*)$")


def _lines_of(text, eid):
    """(first, last + 1) of the entry's lines, None when it is not there."""
    lines = text.split("\n")
    starts = [(i, m[1]) for i, m in ((i, _STARTS.match(ln)) for i, ln in enumerate(lines)) if m]
    for n, (i, found) in enumerate(starts):
        if found == eid:
            end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
            fence = next((j for j in range(i, end) if lines[j].lstrip().startswith("```")), end)
            return i, fence if lines[i].startswith("ID:") else end
    return None


def state(text, eid):
    """The entry's STATUS as one line; '' when it has none; None when the entry is not there."""
    at = _lines_of(text, eid)
    if not at:
        return None
    lines = text.replace("\r", "").split("\n")
    for i in range(*at):
        m = _STATUS.match(lines[i])
        if m:
            more = []
            for ln in lines[i + 1:at[1]]:
                if not (ln[:1].isspace() and ln.strip()):
                    break
                more.append(ln.strip())
            return " ".join([m[2].strip()] + more)
    return ""


def restate(text, eid, value):
    """The store's text with that entry's STATUS now `value`, on one line."""
    at = _lines_of(text, eid)
    eol = record.eol_of(text)
    lines = text.replace("\r\n", "\n").split("\n")
    for i in range(*at):
        m = _STATUS.match(lines[i])
        if m:
            end = i + 1
            while end < at[1] and lines[end][:1].isspace() and lines[end].strip():
                end += 1
            lines[i:end] = [m[1] + value]
            return eol.join(lines)
    style = "- **STATUS:** " if re.match(r"#", lines[at[0]]) and re.search(
        r"(?m)^- \*\*WHEN:\*\*", "\n".join(lines[slice(*at)])) else "STATUS:    "
    lines.insert(at[0] + 1, ("  " if lines[at[0]].startswith("- ") else "") + style + value)
    return eol.join(lines)


def replaced(text, old, part, new):
    """The old entry's STATUS once `new` replaced it, in the log's two forms
    (operations/witness-log-format.md). What the line said before is kept."""
    now = state(text, old)
    if now is None:
        raise Refuse(1, "REPLACES names {}, which is not in this log".format(old))
    if re.search(r"\bby\b[^;]*\b" + re.escape(new) + r"\b", now):
        return now
    if part:
        if re.search(r"(?i);\s*superseded in part:", now):
            return "{}; {} by {}".format(now, part, new)
        return "{}; superseded in part: {} by {}".format(now or "Resolved", part, new)
    said = "" if re.fullmatch(r"\w*", now) else "; before: " + re.sub(r"\bby\b", "from", now)
    return "Superseded by {}{}".format(new, said)


def citing(project, eid):
    """Project files that name the entry, its own record aside: ['path:line', ...]."""
    here = re.compile(r"(?<![\w-])" + re.escape(eid) + r"(?!\d)")
    listed = record.vault()._git(project, "ls-files") or ""
    names = [n for n in listed.splitlines() if re.search(r"\.(md|txt|py|js|ts|tsx|mo|c|h|cpp|rs|go|java|sh|ya?ml|toml|json|html|css)$", n)][:3000]
    names = [n for n in names if not re.match(r"\.(soul|ai)/", n)]
    plan = record.plan_of(project)
    paths = [(os.path.relpath(plan, project), plan)] if plan else []
    paths += [(n, os.path.join(project, n)) for n in names if os.path.join(project, n) != plan
              and os.path.basename(n) not in ("witness.md", "ideas.md", "handoff.md")]
    out = []
    for name, path in paths:
        for n, line in enumerate(record.text_of(path).split("\n"), 1):
            if here.search(line):
                out.append("{}:{}  {}".format(name.replace(os.sep, "/"), n, line.strip()[:90]))
                break
    return out


def alike(text, what, skip):
    """Up to three standing decisions that share the rarest words with this one."""
    found = [e for e in record.load("tools/witness-status.py").entries(text)
             if (e["type"] or "").startswith("Decision") and e["id"] != skip
             and not (e["status"] or "").startswith(("Superseded", "Declined"))]
    words = lambda t: {w[:6] for w in re.findall(r"[a-z]{4,}", (t or "").lower())}
    all_of = [(e, words(e["what_full"])) for e in found]
    mine = words(what)
    count = {w: sum(w in have for _, have in all_of) for w in mine}
    score = lambda have: sum(1 / count[w] for w in mine & have)
    best = sorted(((score(have), e) for e, have in all_of if len(mine & have) > 1), key=lambda x: -x[0])[:3]
    return [(e["id"], re.sub(r"\s+", " ", e["what_full"] or "")[:110]) for s, e in best if s >= 0.5]


def set_status(project, eid, value):
    """One entry's STATUS, the one edit the record allows. Returns the lines to print."""
    value = re.sub(r"\s+", " ", value).strip()
    mode = "ideas" if re.search(r"-I\d+$", eid) else "witness"
    path = record.store(project, mode + ".md")
    if not value:
        raise Refuse(1, "give the new STATUS on stdin")
    tool = record.load("tools/{}-status.py".format(mode))
    word = re.match(r"\w*", value)[0]
    good = tool.WORDS if mode == "ideas" else ("Open", "Resolved", "Superseded", "Declined", "Escalated", "Closed")
    if word not in good or (mode == "ideas" and not re.match(r"\w+( — .*)?$", value)):
        raise Refuse(1, "the STATUS starts with one of: {}{}".format(
            ", ".join(good), "; a note goes after ` — `" if mode == "ideas" else ""))
    if not path:
        raise Refuse(1, "there is no {}.md here".format(mode))
    path = os.path.realpath(path)
    with record.lock(path):
        text = record.exact(path)
        was = state(text, eid)
        if was is None:
            raise Refuse(1, "{} is not in {}.md".format(eid, mode))
        named = re.match(r"(?i)superseded by (" + _ID + r")", value)
        if named and state(text, named[1]) is None:
            raise Refuse(1, "{} is not in {}.md".format(named[1], mode))
        record.write(path, restate(text, eid, value))
        if state(record.exact(path), eid) != value:
            raise Refuse(1, "{} did not read back; look at {}".format(eid, path))
    return ["{}: {} (was: {})".format(eid, value, was or "none")] + (
        cites(project, eid) if named else []) + (
        record.resting(project, eid) if re.match(r"(?i)superseded|declined", value) else [])


def cites(project, eid):
    still = citing(project, eid)
    return ["still citing {}, so look whether each holds:".format(eid)] + ["  " + c for c in still[:12]] + (
        ["  ... {} more".format(len(still) - 12)] if len(still) > 12 else []) if still else []


def add(project, mode, text, code=None):
    name = {"idea": "ideas.md", "witness": "witness.md"}[mode]
    other = {"idea": "witness.md", "witness": "ideas.md"}[mode]
    path, beside = record.store(project, name), record.store(project, other)
    if os.path.dirname(path or beside or "") == project and not (
            beside or path.endswith("witness.md")) and not re.search(
            r"(?m)^(?:ID:\s+|- \*\*|#{2,4} )[A-Z][A-Z0-9_-]*-I\d+", record.exact(path)):
        path = None  # a root ideas.md with no Soul ids may be the owner's own file
    if not path and not beside:
        raise Refuse(3, "this project has no Soul record here; see skills/soul-capture/details.md, "
                        "Where it writes")
    if not path:
        path = os.path.join(os.path.dirname(beside), name)
    path = os.path.realpath(path)  # a store that is itself a link: the real file gets the entry
    name = {"idea": "ideas", "witness": "witness"}[mode]
    with record.lock(path):
        mine = record.exact(path)
        mark = "-I" if mode == "idea" else "-"
        start = record.prefix_of(name, mine, record.exact(beside) if beside else "") or (code and code + mark)
        if not start:
            raise Refuse(1, "no short code yet: ask the owner for one, suggesting one from the "
                            "folder name (never SOUL), and pass --code")
        # any mention counts, so a struck or moved id is never reused; the header's examples do not
        said = re.sub(r"(?m)^#.*\bIDs:? .*$", "", mine)
        used = [int(n) for n in re.findall(r"\b{}(\d+)\b".format(re.escape(start)), said)]
        eid = "{}{:03d}".format(start, max(used, default=0) + 1)
        entry = witness_entry(eid, text) if mode == "witness" else idea_entry(eid, text, mine)
        marks = []
        if mode == "witness" and "REPLACES" in fields(text):
            for one in re.split(r"[,;]\s*(?=" + _ID + r")", fields(text)["REPLACES"]):
                m = re.fullmatch(r"(" + _ID + r")(?:\s*[(:\u2014-]\s*(.+?)\)?)?", one.strip().rstrip("."))
                if not m:
                    raise Refuse(1, "REPLACES is an entry's id, or an id and the part in brackets: "
                                    "REPLACES: {}012 (the start time)".format(start))
                marks.append((m[1], replaced(mine, m[1], m[2], eid)))
        if not mine:
            mine = "# {} \u2014 {} \u00b7 IDs {}001, {}002, \u2026\n".format(
                "Ideas" if mode == "idea" else "Witness log",
                os.path.basename(os.path.realpath(project)), start, start)
            new = mine + "\n" + entry
        else:
            eol = "\r\n" if "\r\n" in mine else "\n"
            gap = "" if mine.endswith(("\n\n", "\r\n\r\n")) else eol if mine.endswith("\n") else eol * 2
            new = mine + (gap + entry.replace("\n", eol) if eol == "\r\n" else gap + entry)
        for old, value in marks:
            new = restate(new, old, value)
        record.write(path, new)
        back = record.exact(path)
        if state(back, eid) is None or len(back) < len(mine) or not (marks or back.startswith(mine)) or any(
                state(back, o) != v for o, v in marks):
            raise Refuse(1, "{} did not read back; look at {}".format(eid, path))
    inside = os.path.relpath(path, os.path.realpath(project)).replace(os.sep, "/")
    after = []
    for old, value in marks:
        after += ["{} is now: {}".format(old, value)] + cites(project, old) + record.resting(project, old)
    f = fields(text) if mode == "witness" else {}
    if f.get("TYPE", "").startswith("Decision") and not marks:
        near = alike(mine, f["WHAT"], eid)
        if near:
            after.append("Does it replace one of these? Then `note.py . status <its id>` with "
                         "`Superseded by {}` on stdin:".format(eid))
            after += ["  {}  {}".format(*n) for n in near]
    if f.get("TYPE", "").startswith("Milestone"):
        after.append("A routine merge or pull request is Work, not a Milestone: correct TYPE if this is one.")
    if record.broken_link(project):
        after.append("The .soul link here is broken, so this went to the project's own folder: tell the "
                     "owner, /soul-init repairs it.")
    return (eid, inside if not inside.startswith("..") else ".soul/" + os.path.basename(path),
            entry + ("\n" + "\n".join(after) + "\n" if after else ""))


def main(argv):
    code = None
    if "--code" in argv:
        i = argv.index("--code")
        code = (argv[i + 1:i + 2] or [""])[0]
        argv = argv[:i] + argv[i + 2:]
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]*", code) or code == "SOUL":
            print("note.py: a code is capitals and digits, and not SOUL", file=sys.stderr)
            return 2
    target = None
    if len(argv) >= 2 and argv[-2] == "status" and re.fullmatch(_ID, argv[-1]):
        target, argv = argv[-1], argv[:-1]
    if not argv or argv[-1] not in ("idea", "witness") + (("status",) if target else ()) or len(argv) > 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    here = os.path.abspath(argv[0] if len(argv) == 2 else ".")
    try:
        project = record.need_home(here)
        if os.path.realpath(project) != os.path.realpath(here) and record.vault().main_project(here) != project:
            # the owner's rule: a capture from a subfolder is offered first, not written
            raise Refuse(1, "the record is in {}. Tell the owner in one line what you would keep, and "
                            "add it there on their yes".format(project))
        if target:
            print("\n".join(set_status(project, target, sys.stdin.read())))
            return 0
        eid, where, entry = add(project, argv[-1], sys.stdin.read(), code)
    except Refuse as e:
        print("note.py: nothing written. {}".format(e.args[1]), file=sys.stderr)
        return e.args[0]
    except OSError as e:
        print("note.py: nothing written. {}".format(e), file=sys.stderr)
        return 1
    print("Added {} to {}\n\n{}".format(eid, where, entry), end="")
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        import winutf8
        winutf8.ensure()
    sys.exit(main(sys.argv[1:]))
