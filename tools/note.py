#!/usr/bin/env python3
"""Add one entry to this project's record: the AI gives the words, code does the rest.

    note.py [<project>] idea    < text      first line the title, the rest optional
    note.py [<project>] witness < fields    WHAT: and TYPE:, then any of WHERE: FILES:
                                            MATTERS: CONSEQUENCE: STATUS: REPLACES:
    note.py [<project>] status <id> < words the new STATUS of an entry that is there
    --code THERMAL   the short code for the ids, only when the project has none yet

Code finds the record, takes the next free id under a lock, writes the date from the clock,
keeps the file's own layout and line endings, checks what a reporting pipeline reads (the
TYPE word, the headline's length), and reads the entry back. It refuses rather than writes a
bad entry. REPLACES: <id>, or <id> (<the part>), marks the older entry as replaced and lists
the files that still cite it; a Decision without it is shown the older decisions it looks
like. It starts the file it needs in a project that uses Soul and has none yet. In the long-project test the shortened skill marked the replaced decision in 0 of 3
runs, the old 4,900 words in 3 of 3 (2026-12-20). A project that does not use Soul gets no
file (exit 3: what to do then is in skills/soul-capture/details.md).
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
FIELDS = ("WHERE", "WHAT", "TYPE", "FILES", "MATTERS", "CONSEQUENCE", "STATUS", "REPLACES")
HEADLINE = 150
_OWN = re.compile(r"(?m)^#{2,6}\s+([A-Z]+\d{2,})\b")  # "## W001 ...": a log numbered another way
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

_ID = record.load("tools/witness-status.py").ID  # SOUL-123, T-I004, HL-W123


def _entries(mode, text):
    """The store's entries as its own status tool reads them, so an edit lands on the line that
    tool counts: id, the first line, the STATUS line and how many there are, its whole text."""
    text = text[1:] if text.startswith("\ufeff") else text  # as the status tools read it
    if mode == "witness":
        return [dict(id=e["id"], line=e["line"], at=e["status_line"], count=e["statuses"], says=e["status_full"],
                     shape="heading" if e["heading"] else "field", rest=(e["when"], e["what_full"], e["matters_full"]))
                for e in record.load("tools/witness-status.py").entries(text)]
    return [dict(id=i["id"], line=i["line"], at=i["state_line"], count=len(i["states"]), says="".join(i["states"][:1]),
                 shape=i["shape"], rest=i["title"]) for i in record.load("tools/ideas-status.py").ideas(text)]


def _one(mode, text, eid):
    """That entry. Refuse when it is not there, or when it is unclear which line counts."""
    got = [e for e in _entries(mode, text) if e["id"] == eid]
    if not got:
        raise Refuse(1, "{} is not an entry in {}.md".format(eid, "ideas" if mode == "idea" else mode))
    if len(got) > 1:
        raise Refuse(1, "{} entries have the id {} (lines {}): change the right one by hand".format(
            len(got), eid, ", ".join(str(e["line"] + 1) for e in got)))
    if got[0]["count"] > 1:
        raise Refuse(1, "{} has {} lines that read as STATUS (a quoted one counts too): change the right "
                        "one by hand, near line {}".format(eid, got[0]["count"], got[0]["at"] + 1))
    return got[0]


def restate(mode, text, eid, value):
    """The text with that entry's STATUS now `value`: one line changed or one line added, every
    other line as it was. The result is read back by the status tool before anyone writes it.
    (The first version found the line by itself; a review had it delete an idea's body, a quoted
    line and 86 lines of an old STATUS, 2026-12-20.)"""
    e = _one(mode, text, eid)
    lines = text.splitlines(keepends=True)
    eol = record.eol_of(text)
    if e["at"] is not None:
        old = lines[e["at"]]
        end = old[len(old.splitlines()[0]):]  # \n, \r\n or any other break splitlines knows
        lines[e["at"]] = re.match(r"[ \t]*(?:[-*][ \t]+)?(?:\*\*STATUS:\*\*|STATUS:)[ \t]*", old.lstrip("\ufeff"))[0] + (
            " " if old.rstrip().endswith(":") else "") + value + end
    elif mode == "witness":
        raise Refuse(1, "{} has no STATUS line: add one by hand as its last field, then this works".format(eid))
    else:
        at = e["line"] + 1
        if e["shape"] == "list":  # after the item's own lines: its title may wrap
            tool = record.load("tools/ideas-status.py")
            while at < len(lines) and lines[at].strip() and not any(r.match(lines[at]) for r in (
                    tool.LIST_ITEM_RE, tool.HEADING_RE, tool.FENCE_RE, tool.FIELD_START_RE)):
                at += 1
        if not lines[at - 1].endswith("\n"):
            lines[at - 1] += eol
        lines.insert(at, ("  " if e["shape"] == "list" else "") + "STATUS:    " + value + eol)
    new = "".join(lines)
    _same_but(mode, text, new, {eid: value})
    return new


def _same_but(mode, old, new, changed, added=None):
    """Refuse unless `new` reads as `old` with only these STATUS values changed and `added` last."""
    was, now = _entries(mode, old), _entries(mode, new)
    if added:
        if mode == "witness" and was and all(e["shape"] == "heading" for e in was) and len(now) < len(was) + 1:
            raise Refuse(1, "this older log has entries under headings with no date, and a new-style entry would hide "
                            "them from Soul's status tool. Add it by hand in the log's own layout: a heading with the "
                            "id {}, then `- **WHEN:** <today>`, `- **TYPE:**` and `- **STATUS:**` lines".format(added))
        if [e["id"] for e in now[len(was):]] != [added]:
            raise Refuse(1, "the new entry would not read back: is a ``` fence left open in {}.md?".format(
                "ideas" if mode == "idea" else mode))
        if now.pop()["count"] > 1:
            raise Refuse(1, "a line in the text reads as a second STATUS: reword it")
    good = len(was) == len(now) and all(
        a["id"] == b["id"] and a["rest"] == b["rest"] and
        (b["says"].startswith(changed[a["id"]]) if a["id"] in changed else a["says"] == b["says"])
        for a, b in zip(was, now))
    if not good:
        raise Refuse(1, "that would change how another entry reads; make the change by hand")


def keeping(mode, text, eid, value):
    """(the STATUS to write, what it said). A record entry's old note stays behind the new word;
    an idea's line is replaced, as its own rule says (soul-capture), and is printed."""
    e = _one(mode, text, eid)
    said = e["says"]
    first = text.splitlines()[e["at"]] if e["at"] is not None else ""
    first = re.sub(r"^\s*(?:[-*]\s+)?(?:\*\*STATUS:\*\*|STATUS:)\s*", "", first).strip()
    if mode == "witness" and not re.fullmatch(r"\w*", said) and said != value:
        value += "; before: " + first
    return value, said


def replaced(text, old, part, new):
    """The old entry's STATUS once `new` replaced it, in the log's two forms
    (operations/witness-log-format.md). What the line said before is kept."""
    now = _one("witness", text, old)["says"]
    done = (re.escape(part) + r"\s+by\b[^;]*" if part else r"(?i)^superseded by\b[^;]*") + r"(?<![\w-])" + re.escape(new) + r"(?!\d)"
    if re.search(done, now):
        return now
    if not part:
        return keeping("witness", text, old, "Superseded by " + new)[0]
    e = _one("witness", text, old)
    line = re.sub(r"^\s*(?:[-*]\s+)?(?:\*\*STATUS:\*\*|STATUS:)\s*", "", text.splitlines()[e["at"]]).strip() if e["at"] is not None else ""
    if line != now:  # the mark goes at the end of a wrapped line only by hand
        raise Refuse(1, "{}'s STATUS runs over several lines: add `; superseded in part: {} by {}` at its end "
                        "by hand, then save this entry without REPLACES".format(old, part, new))
    if re.search(r"(?i);\s*superseded in part:[^;]*(?:;[^;]*\bby\b[^;]*)*$", now):
        return "{}; {} by {}".format(now, part, new)
    return "{}; superseded in part: {} by {}".format(now or "Resolved", part, new)


def citing(project, eid):
    """Project files that name the entry, its own record aside: ['path:line', ...]."""
    here = re.compile(r"(?<![\w-])" + re.escape(eid) + r"(?!\d)")
    listed = record.git(project, "ls-files") or ""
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
    good = record.load("tools/ideas-status.py").WORDS if mode == "ideas" else (
        "Open", "Resolved", "Superseded", "Declined", "Escalated", "Closed")
    if re.match(r"\w*", value)[0] not in good or (mode == "ideas" and not re.match(r"\w+( \u2014 .*)?$", value)):
        raise Refuse(1, "the STATUS starts with one of: {}{}".format(
            ", ".join(good), "; a note goes after ` \u2014 `" if mode == "ideas" else ""))
    if not path:
        raise Refuse(1, "there is no {}.md here".format(mode))
    path = os.path.realpath(path)
    gone = mode == "witness" and re.search(r"(?i)superseded", value)
    with record.lock(path):
        text = record.exact(path)
        if gone:  # the mark is read by witness-status.py: write only one it reads as good
            ws = record.load("tools/witness-status.py")
            found = ws.entries(text[1:] if text.startswith("\ufeff") else text)
            for f in found:
                if f["id"] == eid:
                    f["status_full"] = value
            bad, form = ws.bad_superseded(found)
            by = [i for c in re.findall(r"(?i)\bby\s+([^;]*)", value) for i in re.findall(_ID, c)]
            if not by or eid in by or form.count(eid) or any(a == eid for a, _ in bad):
                raise Refuse(1, "write `Superseded by <id>` or `<word>; superseded in part: <part> by <id>`, each id "
                                "an entry in this log, never a file{}".format(
                                    "; not entries here: " + ", ".join(b for a, b in bad if a == eid) if bad else ""))
        value, was = keeping(mode, text, eid, value)
        kept = _one(mode, text, eid)
        record.write(path, restate(mode, text, eid, value))
    out = ["{}: {}{}".format(eid, value, " (was: {})".format(was) if mode == "ideas" or len(was) < 300 else " (its old words stay in the file)")]
    under = text.splitlines()[kept["at"] + 1:kept["at"] + 2] if kept["at"] is not None else []
    if mode == "ideas" and kept["shape"] == "field" and under and under[0][:1].isspace() and under[0].strip():
        out.append("the lines under the old STATUS were kept: look whether they still fit")
    return out + (cites(project, eid) if gone else [])


def cites(project, eid):
    still = citing(project, eid)
    return ["still citing {}, so look whether each holds:".format(eid)] + ["  " + c for c in still[:12]] + (
        ["  ... {} more".format(len(still) - 12)] if len(still) > 12 else []) if still else []


def add(project, mode, text, code=None):
    name = {"idea": "ideas.md", "witness": "witness.md"}[mode]
    other = {"idea": "witness.md", "witness": "ideas.md"}[mode]
    path, beside = record.store(project, name), record.store(project, other)
    path, beside = (None if p == os.path.join(project, "witness.md") and record.text_of(p).strip() and not (
        record.has_record(project) or record.entry_ids("witness", record.text_of(p)) or _OWN.search(record.text_of(p)))
        else p for p in (path, beside))  # a root witness.md in no format of Soul's is the owner's own file
    if os.path.dirname(path or beside or "") == project and not (
            beside or path.endswith("witness.md")) and not re.search(
            r"(?m)^(?:ID:\s+|- \*\*|#{2,4} )[A-Z][A-Z0-9_-]*-I\d+", record.exact(path)):
        path = None  # a root ideas.md with no Soul ids may be the owner's own file
    if not path and not beside:
        # main() found that the project uses Soul (its rules copy, its settings): a missing file is
        # started, never a reason to say nothing. Refused until 2026-12-22, so a capture there was lost.
        elsewhere = record.vault().check(project)
        if elsewhere["vault_has"]:
            raise Refuse(1, record.vault().check_line(elsewhere))
        path = os.path.join(project, ".soul", name)
    if not path:
        path = os.path.join(os.path.dirname(beside), name)
    path = os.path.realpath(path)  # a store that is itself a link: the real file gets the entry
    name = {"idea": "ideas", "witness": "witness"}[mode]
    with record.lock(path):
        mine = record.exact(path)
        mark = "-I" if mode == "idea" else "-"
        start = record.prefix_of(name, mine, record.exact(beside) if beside else "") or (code and code + mark)
        own = None if start else _OWN.search(mine)
        if own:
            raise Refuse(1, "this file numbers its entries its own way ({}), which this tool does not read: add the "
                            "entry by hand in that layout, with the next number".format(own[1]))
        if not start:
            raise Refuse(1, "no short code yet: ask the owner for one, suggesting one from the "
                            "folder name (never SOUL), and pass --code")
        # any mention counts, so a struck or moved id is never reused; the header's examples do not
        said = re.sub(r"(?m)^#.*\bIDs:? .*$", "", mine)
        # nor is one that left the file for an archive: the handoff and the archives remember it
        folder = os.path.join(os.path.dirname(path), name)
        said += record.text_of(os.path.join(os.path.dirname(path), "handoff.md")) + "".join(
            record.text_of(os.path.join(folder, n)) for n in (os.listdir(folder) if os.path.isdir(folder) else [])
            if n.endswith(".md"))
        used = [int(n) for n in re.findall(r"\b{}(\d+)\b".format(re.escape(start)), said)]
        eid = "{}{:03d}".format(start, max(used, default=0) + 1)
        entry = witness_entry(eid, text) if mode == "witness" else idea_entry(eid, text, mine)
        marks = []
        if mode == "witness" and "REPLACES" in fields(text):
            for one in re.split(r"[,;]\s*(?=" + _ID + r")", fields(text)["REPLACES"]):
                m = re.fullmatch(r"(" + _ID + r")(?:\s*\(([^()]+(?:\([^()]*\)[^()]*)*)\))?", one.strip().rstrip("."))
                if not m:
                    raise Refuse(1, "REPLACES is an entry's id, or an id and the part in brackets: "
                                    "REPLACES: {}012 (the start time)".format(start))
                marks.append((m[1], m[2]))
        if not mine:
            mine = "# {} \u2014 {} \u00b7 IDs {}001, {}002, \u2026\n".format(
                "Ideas" if mode == "idea" else "Witness log",
                os.path.basename(os.path.realpath(project)), start, start)
            new = mine + "\n" + entry
        else:
            eol = "\r\n" if "\r\n" in mine else "\n"
            gap = "" if mine.endswith(("\n\n", "\r\n\r\n")) else eol if mine.endswith("\n") else eol * 2
            new = mine + (gap + entry.replace("\n", eol) if eol == "\r\n" else gap + entry)
        _same_but(name, mine if record.exact(path) else "", new, {}, eid)  # checked before the write, so
        done = []                                                          # "nothing written" is true
        for old, part in marks:
            value = replaced(new, old, part, eid)
            new = restate("witness", new, old, value)
            done.append((old, value))
        record.write(path, new)
    try:
        inside = os.path.relpath(path, os.path.realpath(project)).replace(os.sep, "/")
    except ValueError:  # Windows, a vault on another drive: the entry is written by now
        inside = ".."
    after = []
    for old, value in done:
        after += ["{} is now: {}".format(old, value)] + cites(project, old)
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
