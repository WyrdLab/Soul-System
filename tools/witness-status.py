#!/usr/bin/env python3
"""The witness entries still Open, oldest first, one line each (SOUL-I100).

The record does not grow too big to read (SOUL-247: record reads are about 2% of a
session's input); it grows because entries are opened and never closed. This script
lists the entries whose STATUS is still Open, so a session sees them without reading
the whole log, counts the rest by their status word, and flags an entry with no
STATUS or with two. It is a report, not a gate: it never changes the log and never
fails a session.

    python3 tools/witness-status.py <witness.md | project dir> [--json] [--today YYYY-MM-DD]
                                    [--format-since YYYY-MM-DD]

For a directory it reads <dir>/.soul/witness.md if that exists, else <dir>/witness.md.
Exit 0 always: no file prints "no witness.md"; a file it cannot read prints one line
saying so. `--today` fixes the date the 30-day count is measured from;
`--format-since` moves the cut-over of the entry checks below (default FORMAT_SINCE).

What counts:
  - An entry is the field block of operations/witness-log-format.md: it starts at a
    line `ID:  <id>` (the id CODE-123, the code one or more dash-joined capitals or
    digits; capitals may come before the number, CODE-W123, the id style of a log
    that moved from headings to blocks, v3.20.0), inside a ``` fence or not. It runs to the next ID: line, the end of the
    fence it started in, or the next markdown heading outside a fence.
  - An older log may hold entries as headings (v3.20.0, SENSOR-BED's 391 entries): a
    heading outside a fence whose text starts with an id (`## HL-W123 — title`; here
    the id's last part may carry letters before its number) starts an entry, with the
    title as its WHAT, and its fields are `- **FIELD:** value` bullets, wrapped lines
    read as above. It runs to the next heading or ID: line. A heading with no such
    bullet field is not an entry. In a log that also holds ID: blocks (a heading log
    whose new entries are written as blocks), a heading is an entry only when its
    `- **WHEN:**` bullet holds a YYYY-MM-DD date anywhere (`Session 1 / 2026-10-01`): a heading such as `## UTF-8 notes`
    or `## HEAT-001 follow-up` with bold bullets is prose there, and became an entry
    (reviews of v3.20.0). New entries are still written as field blocks (v3.18.0);
    this only reads old logs. A log in another layout reads "no entries read", and the skills read
    the file as before.
  - The STATUS value's first word decides, case ignored: `open` is Open ("Open.",
    "open: follow-up" and "Open — building" all are; "Opened" is not). Every other
    word is counted under that word ("Resolved." counts as Resolved). No STATUS
    line, or an empty one: flagged. Two or more: flagged, and the LAST one counts — a
    STATUS line is updated by editing or appending, so the latest is current (an entry
    read "Open: PR #13 …" then "Closed 2026-10-22 …" and was listed Open).
  - A first word that is neither an open word (OPEN_WORDS) nor a closed one
    (CLOSED_WORDS) is still counted under itself, and also listed as `unclassified`
    (v3.19.0, PL16): free-text statuses ("Raw", "Pending", "Filed" in Soul-System's own
    log) never reached the open list, and none is guessed into a class here.
  - The date is the first YYYY-MM-DD in WHEN. Open entries are sorted by it, oldest
    first; an undated entry keeps its place after the entry before it in the file.
    "Over 30 days" counts dated Open entries more than 30 days before today.
  - A STATUS that says "superseded" is in one of two forms, `Superseded by <id>` or
    `<word>; superseded in part: <part> by <id>`; any other spelling is flagged. Every
    id named in its `by` clauses (each up to the next ";": a token shaped like an id, a
    shortened id like "-049", or a file name; other words and numbers skipped) must be an entry in
    this log, or it is flagged: a file path or a shortened id ("by -049") points at
    nothing a later session can find (v3.16.1). Wrapped STATUS lines are read too.
  - What is shown: the WHEN date (else the WHEN text, cut at 20) and the first line
    of WHAT, whitespace collapsed, `**` dropped, cut at 60 characters.
  - Entries from the cut-over on (v3.18.0, SOUL-I103) are checked for the shape a
    reporting pipeline reads (operations/witness-log-format.md, "Entries worth
    reporting"). An entry's date is the first YYYY-MM-DD in its WHEN, else the date of
    the entry before it; entries dated before FORMAT_SINCE are never checked, since old
    entries are never rewritten. Flagged: WHEN that does not start with a date
    (`when_not_iso`); TYPE whose first word is not one of the eight, a trailing `?`
    allowed (`type_word`); WHAT's first sentence over 150 characters, wrapped lines
    joined (`headline_long`); a Result, Milestone or Outside entry with no MATTERS, or
    an empty one (`matters_missing`); a MATTERS that is neither `unknown` nor ends in a
    source in parentheses (`matters_unsourced`). A heading-shaped entry from the
    cut-over on is checked the same way and also flagged as not the one shape
    (`heading_shape`).
"""

import datetime
import json
import os
import re
import sys

ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[A-Z]*\d+"   # SOUL-123; HL-W123 (v3.20.0)
ID_RE = re.compile(r"^ID:\s+(" + ID + r")\b")
FIELD_RE = re.compile(r"^(WHEN|WHAT|TYPE|MATTERS):\s*(.*)$")
STATUS_RE = re.compile(r"^\s*(?:\*\*STATUS:\*\*|STATUS:)\s*(.*)$")
# v3.20.0 (SENSOR-BED): the older heading shape, `## HL-W123 — title` with bullet fields.
HEAD_ENTRY_RE = re.compile(r"^#{1,6}\s+(" + ID + r")(?![\w-])\s*[\u2014\u2013:-]?\s*"
                           r"(.*)$")
BULLET_RE = re.compile(r"^[-*]\s+\*\*(WHEN|WHAT|TYPE|MATTERS|STATUS):\*\*\s*(.*)$")
HEADING_RE = re.compile(r"^#{1,6}(\s|$)")
FENCE_RE = re.compile(r"^\s*```")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
WORD_RE = re.compile(r"[A-Za-z]+")
# The words a STATUS is known to start with (v3.19.0, PL16). Only "Open" puts an entry
# on the open list; the sets decide only what is listed as not recognised.
OPEN_WORDS = ("Open", "Escalated")
CLOSED_WORDS = ("Resolved", "Closed", "Superseded", "Declined", "Fixed", "Done",
                "Dropped", "Built")
OLD_DAYS = 30
WHAT_MAX = 60
WHEN_MAX = 20
# v3.18.0 (SOUL-I103): entries dated on or after this day are checked for the new shape.
FORMAT_SINCE = "2026-12-09"
TYPE_WORDS = ("Result", "Milestone", "Outside", "Decision", "Finding", "Problem",
              "Concern", "Work")
HIGHLIGHT = ("Result", "Milestone", "Outside")
HEADLINE_MAX = 150
ISO_START_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?!\d)")
TYPE_WORD_RE = re.compile(r"^([A-Za-z]+)\??(?=\s|$)")
SENTENCE_END_RE = re.compile(r"[.!?](?=\s|$)")


def _cut(text, n):
    text = " ".join(text.replace("**", "").split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def entries(text):
    """[{id, when, what, status, statuses, ...}] in file order; status is the last
    STATUS value, statuses how many STATUS lines the entry has. when, what, type and
    matters are each field's first line; what_full and matters_full add its wrapped
    lines. line and status_line are 0-based positions in text.splitlines(). heading is True for an entry in the older heading shape; in a log that also
    holds ID: blocks, only a heading whose WHEN holds a YYYY-MM-DD date counts."""
    out = _parse(text, True)
    if any(not e["heading"] for e in out):
        out = [e for e in out if not e["heading"] or DATE_RE.search(e["when"] or "")]
    return out


def _parse(text, headings):
    out, cur, fenced = [], None, False

    def start(eid, in_fence, heading):
        return {"line": n, "status_line": None, "id": eid, "when": None, "what": None, "type": None, "matters": None,
                "status": None, "statuses": 0, "fenced": in_fence, "heading": heading,
                "status_full": "", "what_full": "", "matters_full": "", "_in": None,
                "_fields": 0}

    for n, ln in enumerate(text.splitlines()):
        if FENCE_RE.match(ln):
            fenced = not fenced
            if not fenced and cur is not None and cur["fenced"]:
                cur = None
            continue
        m = ID_RE.match(ln)
        if m:
            cur = start(m.group(1), fenced, False)
            out.append(cur)
            continue
        if not fenced and HEADING_RE.match(ln):
            h = headings and HEAD_ENTRY_RE.match(ln)
            cur = None
            if h:
                cur = start(h.group(1), False, True)
                title = h.group(2).strip()
                if title:
                    cur["what"] = cur["what_full"] = title
                out.append(cur)
            continue
        if cur is None:
            continue
        if cur["heading"]:
            b = BULLET_RE.match(ln)
            if b:
                cur["_fields"] += 1
                ln = b.group(1) + ": " + b.group(2)   # then read as a block field
            elif cur["_in"] and ln[:1].isspace() and ln.strip():
                cur[cur["_in"]] += " " + ln.strip()   # a wrapped bullet
                continue
            else:
                cur["_in"] = None   # prose or another bullet: no field here
                continue
        s = STATUS_RE.match(ln)
        if s:
            cur["status"], cur["status_line"] = s.group(1).strip(), n
            cur["status_full"] = cur["status"]
            cur["statuses"] += 1
            cur["_in"] = "status_full"
            continue
        f = FIELD_RE.match(ln)
        if cur["_in"] and not f and ln[:1].isspace() and ln.strip():
            cur[cur["_in"]] += " " + ln.strip()   # a wrapped STATUS, WHAT or MATTERS line
            continue
        cur["_in"] = None
        if f and cur[f.group(1).lower()] is None:
            cur[f.group(1).lower()] = f.group(2)
            if f.group(1) in ("WHAT", "MATTERS"):
                cur[f.group(1).lower() + "_full"] = f.group(2)
                cur["_in"] = f.group(1).lower() + "_full"
    out = [e for e in out if not e["heading"] or e["_fields"]]
    for e in out:
        e.pop("fenced")
        e.pop("_in")
        e.pop("_fields")
    return out


# v3.16.1 (SIM-LAB's move to the 3.15 plan shape): a "superseded" STATUS names the
# replacing entry by its full id, never a file path or a shortened id ("by -049").
SUPERSEDED_RE = re.compile(r"superseded", re.I)
# The two forms (operations/witness-log-format.md): the whole entry, or some of its parts.
FORM_RE = re.compile(r"^\s*superseded by\b|;\s*superseded in part:", re.I)
BY_CLAUSE_RE = re.compile(r"\bby\s+([^;]*)", re.I)
ID_SHAPE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(-[A-Za-z0-9_]+)*-\d+$")   # SOUL-123
SHORT_RE = re.compile(r"^-\d+$")                                           # -049
PATH_RE = re.compile(r"/.*\.[A-Za-z]{1,5}$|^[\w.-]+\.(md|py|txt|json|ya?ml|csv|svg|html)$")


def _named(clause):
    """The ids and file names in one `by ...` clause (up to the next ';'): a token
    shaped like an id (SOUL-123), a shortened id (-049) or a file. Other words and
    numbers in the clause (dates, units, commits, part numbers) are not checked."""
    out = []
    for tok in re.split(r"[\s,]+", clause):
        tok = tok.strip("`*'\"()[]").rstrip(".:")
        if tok.endswith("'s"):
            tok = tok[:-2]
        tok = re.split(r"[\u2014\u2013]", tok)[0]   # "X-2—see": the id before the dash
        if ID_SHAPE_RE.match(tok) or SHORT_RE.match(tok) or PATH_RE.search(tok):
            out.append(tok)
    return out


def bad_superseded(found):
    """([(entry id, the named id)], [entry ids]): each id named in a superseded STATUS's
    `by` clauses that is not an entry in this log, and each superseded STATUS that is
    in neither form."""
    ids = {e["id"] for e in found}
    bad, form = [], []
    for e in found:
        st = e.get("status_full") or ""
        # what the line said before note.py changed it: up to the next part mark, which is checked
        st = re.sub(r";\s*before:.*?(?=;\s*superseded in part:|$)", "", st, flags=re.I)
        if not SUPERSEDED_RE.search(st):
            continue
        if not FORM_RE.search(st):
            form.append(e["id"])
        for clause in BY_CLAUSE_RE.findall(st):
            for named in _named(clause):
                if named not in ids:
                    bad.append((e["id"], named))
    return bad, form


def _headline(what):
    """WHAT's first sentence: up to the first . ! or ? before a space, wrapped lines
    joined, whitespace collapsed."""
    what = " ".join(what.replace("**", "").split())
    end = SENTENCE_END_RE.search(what)
    return what[:end.end()] if end else what


def _sourced(matters):
    """True when MATTERS is `unknown`, or ends in a source in parentheses (a trailing
    full stop allowed; brackets inside the source are fine)."""
    value = " ".join(matters.split()).rstrip(".").rstrip()
    if value.lower() == "unknown":
        return True
    if not value.endswith(")"):
        return False
    depth = 0
    for i in range(len(value) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(value[i], 0)
        if depth == 0:
            return bool(value[i + 1:-1].strip())
    return False


def shape_flags(found, since):
    """{flag: [entry ids]} for the entries dated on or after `since` (v3.18.0)."""
    flags = {k: [] for k in ("heading_shape", "when_not_iso", "type_word",
                             "headline_long", "matters_missing", "matters_unsourced")}
    last = ""
    for e in found:
        when = (e["when"] or "").strip()
        d = DATE_RE.search(when)
        if d:
            last = d.group(0)
        if not last or last < since:
            continue
        if e["heading"]:
            flags["heading_shape"].append(e["id"])
        iso = ISO_START_RE.match(when)
        try:
            ok = bool(iso and datetime.date.fromisoformat(iso.group(1)))
        except ValueError:   # 2026-13-40: shaped like a date, not one
            ok = False
        if not ok:
            flags["when_not_iso"].append(e["id"])
        word = TYPE_WORD_RE.match((e["type"] or "").strip())
        word = word.group(1) if word else ""
        if word not in TYPE_WORDS:
            flags["type_word"].append(e["id"])
        if len(_headline(e["what_full"])) > HEADLINE_MAX:
            flags["headline_long"].append(e["id"])
        if not (e["matters_full"] or "").strip():
            if word in HIGHLIGHT:
                flags["matters_missing"].append(e["id"])
        elif not _sourced(e["matters_full"]):
            flags["matters_unsourced"].append(e["id"])
    return flags


def report(path, text, today, since=FORMAT_SINCE):
    """The report as one dict (the --json shape)."""
    rep = {"path": path, "found": 0, "today": today.isoformat(), "days": OLD_DAYS,
           "open": [], "old_open": 0, "counts": {}, "no_status": [], "duplicate": [],
           "bad_superseded": [], "superseded_form": [], "unclassified": [],
           "format_since": since}
    last = ""
    opened = []
    found = entries(text)
    bad, form = bad_superseded(found)
    rep["bad_superseded"] = ["{} -> {}".format(a, b) for a, b in bad]
    rep["superseded_form"] = form
    rep.update(shape_flags(found, since))
    for e in found:
        rep["found"] += 1
        when = e["when"] or ""
        d = DATE_RE.search(when)
        if d:
            last = d.group(0)
        if e["statuses"] > 1:
            rep["duplicate"].append(e["id"])
        word = WORD_RE.search(e["status"] or "")
        if not word:
            rep["no_status"].append(e["id"])
            continue
        word = word.group(0).capitalize()
        if word not in OPEN_WORDS + CLOSED_WORDS:
            rep["unclassified"].append({"id": e["id"], "word": word})
        if word != "Open":
            rep["counts"][word] = rep["counts"].get(word, 0) + 1
            continue
        opened.append((last, {"id": e["id"],
                              "when": d.group(0) if d else _cut(when, WHEN_MAX),
                              "what": _cut(e["what"] or "", WHAT_MAX)}))
        if d:
            try:
                age = (today - datetime.date.fromisoformat(d.group(0))).days
            except ValueError:
                age = 0
            if age > OLD_DAYS:
                rep["old_open"] += 1
    rep["open"] = [o for _, o in sorted(opened, key=lambda kv: kv[0])]
    rep["counts"] = dict(sorted(rep["counts"].items(), key=lambda kv: (-kv[1], kv[0])))
    return rep


def text_report(rep):
    path = rep["path"]
    if not rep["found"]:
        return ["{}: no entries read (expected ID: field blocks, "
                "operations/witness-log-format.md)".format(path)]
    head = "{}: {} entries · {} open ({} over {} days)".format(
        path, rep["found"], len(rep["open"]), rep["old_open"], rep["days"])
    if rep["counts"]:
        head += " · " + ", ".join("{} {}".format(w, n) for w, n in rep["counts"].items())
    lines = [head]
    if rep["open"]:
        width = max(len(e["id"]) for e in rep["open"])
        wwidth = max(len(e["when"]) for e in rep["open"])
        for e in rep["open"]:
            lines.append("  {}  {}  {}".format(e["id"].ljust(width), e["when"].ljust(wwidth),
                                               e["what"]).rstrip())
    if rep["no_status"]:
        lines.append("No STATUS ({}): {}".format(len(rep["no_status"]),
                                                 ", ".join(rep["no_status"])))
    if rep["duplicate"]:
        lines.append("Two STATUS lines ({}): {}".format(len(rep["duplicate"]),
                                                        ", ".join(rep["duplicate"])))
    if rep["unclassified"]:
        lines.append("Status not recognised ({}; {}): read and close or mark Open".format(
            len(rep["unclassified"]), ", ".join(
                "{} {}".format(u["id"], u["word"]) for u in rep["unclassified"])))
    if rep["bad_superseded"]:
        lines.append("Superseded by an id not in this log ({}; use a full entry id, "
                     "never a file path): {}".format(len(rep["bad_superseded"]),
                                                     ", ".join(rep["bad_superseded"])))
    if rep["superseded_form"]:
        lines.append("Superseded in neither form ({}; `Superseded by <id>` or "
                     "`<word>; superseded in part: <part> by <id>`): {}".format(
                         len(rep["superseded_form"]), ", ".join(rep["superseded_form"])))
    since = rep["format_since"]
    for key, what, hint in (
            ("heading_shape", "Entry written as a heading", "write new entries as ID: "
             "field blocks, operations/witness-log-format.md"),
            ("when_not_iso", "WHEN: does not start with a date", "YYYY-MM-DD first"),
            ("type_word", "TYPE: not one of the eight words", ", ".join(TYPE_WORDS)),
            ("headline_long", "Headline over {} characters".format(HEADLINE_MAX),
             "WHAT's first sentence"),
            ("matters_missing", "Highlight with no MATTERS:",
             "one plain sentence with its source, or unknown"),
            ("matters_unsourced", "MATTERS: with no source",
             "end it with the source in parentheses, or write unknown")):
        if rep[key]:
            lines.append("{} ({} since {}; {}): {}".format(what, len(rep[key]), since,
                                                            hint, ", ".join(rep[key])))
    return lines


def _resolve(arg):
    if os.path.isdir(arg):
        soul = os.path.join(arg, ".soul", "witness.md")
        return soul if os.path.isfile(soul) else os.path.join(arg, "witness.md")
    return arg


def main(argv):
    as_json, today, since, args = False, datetime.date.today(), FORMAT_SINCE, []
    it = iter(argv)
    for a in it:
        if a == "--json":
            as_json = True
        elif a == "--today":
            value = next(it, "")
            try:
                today = datetime.date.fromisoformat(value)
            except ValueError:
                print("witness-status: --today wants YYYY-MM-DD, got {!r}".format(value))
                return 0
        elif a == "--format-since":
            value = next(it, "")
            try:
                since = datetime.date.fromisoformat(value).isoformat()
            except ValueError:
                print("witness-status: --format-since wants YYYY-MM-DD, got {!r}".format(
                    value))
                return 0
        else:
            args.append(a)
    if len(args) != 1:
        print("usage: witness-status.py <witness.md | project dir> [--json] "
              "[--today YYYY-MM-DD] [--format-since YYYY-MM-DD]")
        return 0
    path = _resolve(args[0])
    if not os.path.isfile(path):
        print("no witness.md")
        return 0
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as exc:
        print("witness-status: cannot read {}: {}".format(path, exc))
        return 0
    rep = report(path, text, today, since)
    if as_json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print("\n".join(text_report(rep)))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        import winutf8
        winutf8.ensure()
    sys.exit(main(sys.argv[1:]))
