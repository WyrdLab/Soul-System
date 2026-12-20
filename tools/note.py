#!/usr/bin/env python3
"""Add one entry to this project's record: the AI gives the words, code does the rest.

    note.py [<project>] idea    < text      first line the title, the rest optional
    note.py [<project>] witness < fields    WHAT: and TYPE:, then any of WHERE: FILES:
                                            MATTERS: CONSEQUENCE: STATUS:
    --code THERMAL   the short code for the ids, only when the project has none yet

Code finds the record, takes the next free id under a lock, writes the date from the clock,
keeps the file's own layout and line endings, checks what a reporting pipeline reads (the
TYPE word, the headline's length), and reads the entry back. It refuses rather than writes a
bad entry, and it never starts a record in a project that has none (exit 3: what to do then
is in skills/soul-capture/details.md).
"""
import datetime
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief  # noqa: E402

TYPES = ("Result", "Milestone", "Outside", "Decision", "Finding", "Problem", "Concern", "Work")
HIGHLIGHT = TYPES[:3]
FIELDS = ("WHERE", "WHAT", "TYPE", "FILES", "MATTERS", "CONSEQUENCE", "STATUS")
HEADLINE = 150
_FIELD = re.compile(r"^({}):[ \t]*(.*)$".format("|".join(FIELDS)))


class Refuse(Exception):
    """(exit code, what to say)."""


def raw(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def code_of(project, texts):
    for t in texts:
        found = re.findall(r"(?m)^(?:ID:\s+|#{2,4} |\s*- \*\*)([A-Z][A-Z0-9_-]*?)-I?\d+\b", t)
        if found:
            return found[-1]
    for t in texts:
        m = re.search(r"\bIDs:? ([A-Z][A-Z0-9_-]*?)-I?\d+", t)
        if m:
            return m[1]
    return None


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
    rows += [(k, f[k]) for k in FIELDS if k in f]
    body = "\n".join("{:<13}{}".format(k + ":", re.sub(r"\n[ \t]*", "\n" + " " * 13, v)) for k, v in rows)
    if "```" in body:
        raise Refuse(1, "leave out ``` fences: the entry is kept in one")
    return "```\n" + body + "\n```\n"


def idea_entry(eid, text, store):
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").strip().split("\n")]
    title, rest = lines[0].strip(), "\n".join(lines[1:]).strip()
    if not title:
        raise Refuse(1, "give the idea: its first line is the title")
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


class Lock:
    """One writer at a time. A lock older than a minute is a crashed writer's."""

    def __init__(self, path):
        self.path = path + ".lock"

    def __enter__(self):
        for _ in range(100):
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) > 60:
                        os.remove(self.path)
                        continue
                except OSError:
                    pass
                time.sleep(0.1)
        raise Refuse(1, "another session is writing this file; try again")

    def __exit__(self, *_):
        try:
            os.remove(self.path)
        except OSError:
            pass


def add(project, mode, text, code=None):
    name = {"idea": "ideas.md", "witness": "witness.md"}[mode]
    other = {"idea": "witness.md", "witness": "ideas.md"}[mode]
    path, beside = brief.store(project, name), brief.store(project, other)
    if os.path.dirname(path or beside or "") == project and not (
            beside or path.endswith("witness.md")) and not re.search(
            r"(?m)^(?:ID:\s+|- \*\*|#{2,4} )[A-Z][A-Z0-9_-]*-I\d+", raw(path)):
        path = None  # a root ideas.md with no Soul ids may be the owner's own file
    if not path and not beside:
        raise Refuse(3, "this project has no Soul record here; see skills/soul-capture/details.md, "
                        "Where it writes")
    if not path:
        path = os.path.join(os.path.dirname(beside), name)
    with Lock(path):
        mine = raw(path) if os.path.exists(path) else ""
        code = code_of(project, [mine, raw(beside) if beside else ""]) or code
        if not code:
            raise Refuse(3, "no short code yet: ask the owner for one, suggesting one from the "
                            "folder name (never SOUL), and pass --code")
        mark = "-I" if mode == "idea" else "-"
        # any mention counts, so a struck or moved id is never reused; the header's examples do not
        said = re.sub(r"(?m)^#.*\bIDs:? .*$", "", mine)
        used = [int(n) for n in re.findall(r"\b{}{}(\d+)\b".format(re.escape(code), mark), said)]
        eid = "{}{}{:03d}".format(code, mark, max(used, default=0) + 1)
        entry = witness_entry(eid, text) if mode == "witness" else idea_entry(eid, text, mine)
        if not mine:
            mine = "# {} \u2014 {} \u00b7 IDs {}{}001, {}{}002, \u2026\n".format(
                "Ideas" if mode == "idea" else "Witness log",
                os.path.basename(os.path.realpath(project)), code, mark, code, mark)
            new = mine + "\n" + entry
        else:
            eol = "\r\n" if "\r\n" in mine else "\n"
            gap = "" if mine.endswith(("\n\n", "\r\n\r\n")) else eol if mine.endswith("\n") else eol * 2
            new = mine + (gap + entry.replace("\n", eol) if eol == "\r\n" else gap + entry)
        with open(path + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.write(new)
        os.replace(path + ".tmp", path)
        if not raw(path).startswith(mine) or eid not in raw(path)[len(mine):]:
            raise Refuse(1, "{} did not read back; look at {}".format(eid, path))
    return eid, os.path.relpath(path, project).replace(os.sep, "/"), entry


def main(argv):
    code = None
    if "--code" in argv:
        i = argv.index("--code")
        code = (argv[i + 1:i + 2] or [""])[0]
        argv = argv[:i] + argv[i + 2:]
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]*", code) or code == "SOUL":
            print("note.py: a code is capitals and digits, and not SOUL", file=sys.stderr)
            return 2
    if not argv or argv[-1] not in ("idea", "witness") or len(argv) > 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    project = os.path.abspath(argv[0] if len(argv) == 2 else ".")
    try:
        eid, where, entry = add(project, argv[-1], sys.stdin.read(), code)
    except Refuse as e:
        print("note.py: nothing written. {}".format(e.args[1]), file=sys.stderr)
        return e.args[0]
    except (OSError, UnicodeDecodeError) as e:
        print("note.py: nothing written. {}".format(e), file=sys.stderr)
        return 1
    print("Added {} to {}\n\n{}".format(eid, where, entry), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
