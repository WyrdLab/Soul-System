#!/usr/bin/env python3
"""Where a project's plan stands: Now, the head of Next, counts for the rest (SOUL-I098).

plan.md is the optional store that holds accepted work spanning sessions; its format
is operations/plan-format.md. This script prints the items in Now, the first five of
Next in order (then "…N more"), and counts for Later, Deferred and dropped, and Open
follow-ups, so a session sees where the plan stands without reading the whole file.
It flags what would mislead a reader. It is a report, not a gate: it never changes
the file and never fails a session.

    python3 tools/plan-status.py <plan.md | project dir> [--json]
    python3 tools/plan-status.py <plan.md | project dir> --summary [--since YYYY-MM-DD] [--json]

For a directory it reads Soul's plan: the plan.md beside the project's witness.md —
<dir>/.soul/plan.md when the record is in .soul/, <dir>/plan.md when it is at the root
(v3.19.0, PL25, Soul's owner's Q35: a project whose record is in .soul/ may keep its own,
non-Soul plan.md at the root, and the handoff edited it). A plan.md anywhere else is
never Soul's. No witness.md in either place (no record yet): .soul/plan.md if that
exists, else <dir>/plan.md, as before. Exit 0 always: no file prints "no plan.md"
(and, when a plan.md sits in the other place, one line saying it is not Soul's); a file
it cannot read prints one line saying so.

--json gives the items of every section (now, next, later, deferred, followups: id,
status, title, after, waiting_on) and the flags below; the text report shows Now and
the head of Next only.

--summary (SOUL-I098 round 3, Soul's owner's pick "B", 2026-12-08) prints one short block
for "where are we in the plan?": what was done since the window start, Now (the first
marked "◀ here"), every Next item with what it waits on, counts for Later and Deferred
and dropped, and the follow-ups with how many were added and closed (· growing when
more came than went). The wait is the item's status note (`Todo, waits on the owner`),
else its unmet `after:` ids. --since sets the window start (default: 7 days before
today, local date); without --summary it is checked but changes nothing.
  The history is git's, read-only (rev-parse, log, cat-file), run in the directory of
the plan's REAL path: a plan in .soul/ is often a symlink into a separate vault repo.
The baseline is the last committed version before the window, or the first committed
version for a plan younger than the window (the date shown is then that commit's).
Done = ids in the baseline or a window version that are gone now (the format removes
only Done items), plus ids Done now that were not Done in the baseline. No git, an
untracked file or a git error: the block without the done lines and the added/closed
part, and one line saying so.

What counts:
  - A section is a `##` heading whose text starts Now, Next, Later, Deferred or Open
    follow-ups (case ignored). Any other `##` section ("Done", "Replaced decisions"
    in plans written before the format) is named as an older shape with a count of
    its list lines; its items get no status flags, but their ids count as held.
  - An item is an unindented list line `- [PLnn] …`; an indented line under it
    continues it. Other list lines ("- (nothing in work)") are not items.
  - The item's fields are ` · `-separated. The head is the text before the first
    ` · after:`, ` · source:` or ` · detail:`. The status is the first of the five
    words — Todo, Doing, Deferred, Done, Dropped, matched exactly, case and all —
    that follows a ` — ` in the head. None of the five: the text after the head's
    last ` — ` is an unknown word (first 30 characters), never mapped to one of the
    five; no ` — ` at all: no status.
  - The title is the head before the status, cut at its first ` · ` (so a `kind:`
    written before the status is not part of it); `**` dropped, cut at 80.
  - `after:` lists the PLnn ids in that field. An item waits on each one that the
    plan holds with a status other than Done or Dropped. An id the plan does not
    hold is flagged (finished and taken out, or a typo) and is not waited on; so is
    a Dropped one (the work it waited for will not come). A duplicate id keeps the
    first item's status.

Flags: no status; an unknown status word; a duplicate id (any section); a list line
in one of the five sections that is not a [PLnn] item (v3.19.0, PL15: it was dropped
without a word; a placeholder wholly in brackets, "- (nothing in work)", is not
flagged); a Done item
still in Now, Next or Later (remove it once its witness entry exists); a Dropped or
Deferred item in any section but Deferred and dropped (move it there and keep the
reason: deleting it loses why); an `after:` naming an id not in the plan, or a Dropped
item; an `Updated:` date older than the cursor's header date (the plan may be
stale). The cursor is handoff.md beside a plan in .soul/, else .soul/handoff.md
beside a plan at the root; no cursor, no staleness check.
"""

import datetime
import json
import os
import re
import subprocess
import sys

ITEM_RE = re.compile(r"^[-*]\s+\[(PL\d+)\]\s*(.*)$")
LIST_RE = re.compile(r"^[-*]\s")
PLACEHOLDER_RE = re.compile(r"^[-*]\s+\(.*\)\s*$")
CONT_RE = re.compile(r"^\s+\S")
SECTION_RE = re.compile(r"^##\s+(.*?)\s*$")
HEAD_END_RE = re.compile(r"\s·\s(?:after|source|detail):")
STATUS_RE = re.compile(r"\s—\s(Todo|Doing|Deferred|Done|Dropped)\b")
AFTER_RE = re.compile(r"(?:^|\s·\s)after:([^·]*)")
ID_RE = re.compile(r"\bPL\d+\b")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
UPDATED_RE = re.compile(r"^Updated:\s*(.*)$")
PROJECT_RE = re.compile(r"^#\s+Plan\s+[—-]\s+(.+?)\s*$")

# (key, label, the heading's first words, lower case)
SECTIONS = (("now", "Now", "now"), ("next", "Next", "next"), ("later", "Later", "later"),
            ("deferred", "Deferred and dropped", "deferred"),
            ("follow_ups", "Open follow-ups", "open follow-ups"))
OPEN_SECTIONS = ("now", "next", "later")
# The --json item list of each section; "followups" is the list, the count stays under
# counts["follow_ups"] (v3.19.0, PL15).
LIST_KEYS = {"now": "now", "next": "next", "later": "later", "deferred": "deferred",
             "follow_ups": "followups"}
CLOSED = ("Done", "Dropped")
SET_ASIDE = ("Deferred", "Dropped")
SHOW_NEXT = 5
TITLE_MAX = 80
UNKNOWN_MAX = 30
MALFORMED_SHOW = 50
FLAG_KEYS = ("no_status", "unknown_status", "duplicate", "done_in_open", "to_deferred",
             "unknown_after", "after_dropped", "malformed")
# --summary: a line aims at SUMMARY_WIDTH characters; a title is cut to fit, never
# below SUMMARY_TITLE_MIN, and a wait note is cut at SUMMARY_WAIT_MAX.
SUMMARY_WIDTH = 60
SUMMARY_TITLE_MIN = 30
SUMMARY_WAIT_MAX = 28
SUMMARY_DAYS = 7
GIT_TIMEOUT = 30


def _clean(text):
    text = " ".join(text.replace("**", "").split())
    return text if len(text) <= TITLE_MAX else text[:TITLE_MAX - 1].rstrip() + "…"


def _section_key(heading):
    low = heading.lower()
    for key, _, start in SECTIONS:
        if re.match(re.escape(start) + r"\b", low):
            return key
    return None


def _parse_item(pid, text):
    end = HEAD_END_RE.search(text)
    head = text[:end.start()] if end else text
    status, unknown, note, cut = None, None, None, len(head)
    m = STATUS_RE.search(head)
    if m:
        status, cut = m.group(1), m.start()
        rest = head[m.end():]
        if rest.startswith(","):
            note = rest[1:].split(" · ", 1)[0].strip() or None
    elif " — " in head:
        at = head.rindex(" — ")
        unknown = head[at + 3:].strip()[:UNKNOWN_MAX].rstrip() or None
        if unknown is not None:
            cut = at
    title = _clean(head[:cut].split(" · ", 1)[0])
    am = AFTER_RE.search(text)
    after = ID_RE.findall(am.group(1)) if am else []
    return {"id": pid, "status": status, "unknown": unknown, "title": title,
            "after": after, "note": note}


def parse(text):
    """(updated date or None, [(section key or None, heading, [items], list lines)])."""
    updated, sections, cur, item = None, [], None, None

    def flush():
        if item is not None:
            cur[2].append(_parse_item(item[0], " ".join(item[1])))

    for ln in text.splitlines():
        if cur is None and updated is None:
            u = UPDATED_RE.match(ln)
            if u:
                d = DATE_RE.search(u.group(1))
                updated = d.group(0) if d else None
        s = SECTION_RE.match(ln)
        if s:
            if cur is not None:
                flush()
            item = None
            cur = (_section_key(s.group(1)), s.group(1), [], [0])
            sections.append(cur)
            continue
        if cur is None:
            continue
        if LIST_RE.match(ln):
            cur[3][0] += 1
        m = ITEM_RE.match(ln)
        if m:
            flush()
            item = (m.group(1), [m.group(2).strip()])
            continue
        if item is not None and CONT_RE.match(ln):
            item[1].append(ln.strip())
            continue
        flush()
        item = None
    if cur is not None:
        flush()
    return updated, sections


def _malformed(text):
    """[{section, line}]: each unindented list line in one of the five sections that
    is not a [PLnn] item (parse() skips it). A placeholder wholly in brackets is not."""
    labels = {k: label for k, label, _ in SECTIONS}
    out, key = [], None
    for ln in text.splitlines():
        s = SECTION_RE.match(ln)
        if s:
            key = _section_key(s.group(1))
            continue
        if (key is not None and LIST_RE.match(ln) and not ITEM_RE.match(ln)
                and not PLACEHOLDER_RE.match(ln)):
            out.append({"section": labels[key], "line": ln.strip()})
    return out


def _cursor(path):
    """The cursor beside the plan: .soul/handoff.md, wherever the plan sits."""
    here = os.path.dirname(os.path.abspath(path))
    for p in (os.path.join(here, "handoff.md"), os.path.join(here, ".soul", "handoff.md")):
        if os.path.basename(os.path.dirname(p)) == ".soul" and os.path.isfile(p):
            return p
    return None


def _cursor_date(path):
    """The date in the cursor's header line (`# Handoff cursor — <date>`), or None."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            for _, ln in zip(range(5), f):
                if ln.startswith("#"):
                    d = DATE_RE.search(ln)
                    return d.group(0) if d else None
    except (OSError, UnicodeDecodeError):
        return None
    return None


def report(path, text):
    """The report as one dict (the --json shape)."""
    updated, sections = parse(text)
    rep = {"path": path, "updated": updated, "now": [], "next": [],
           "later": [], "deferred": [], "followups": [],
           "counts": {k: 0 for k, _, _ in SECTIONS}, "other_sections": [],
           "no_status": [], "unknown_status": [], "duplicate": [], "done_in_open": [],
           "to_deferred": [], "unknown_after": [], "after_dropped": [],
           "malformed": _malformed(text), "stale": None}
    labels = {k: label for k, label, _ in SECTIONS}
    status_of, seen = {}, set()
    for key, _, items, _ in sections:
        for it in items:
            if it["id"] in seen:
                if it["id"] not in rep["duplicate"]:
                    rep["duplicate"].append(it["id"])
                continue
            seen.add(it["id"])
            if key is not None:
                status_of[it["id"]] = it["status"]
    for key, heading, items, listed in sections:
        if key is None:
            rep["other_sections"].append({"name": heading, "items": listed[0]})
            continue
        rep["counts"][key] += len(items)
        for it in items:
            if it["unknown"] is not None:
                rep["unknown_status"].append({"id": it["id"], "value": it["unknown"]})
            elif it["status"] is None:
                rep["no_status"].append(it["id"])
            if key in OPEN_SECTIONS and it["status"] == "Done":
                rep["done_in_open"].append({"id": it["id"], "section": labels[key]})
            if key != "deferred" and it["status"] in SET_ASIDE:
                rep["to_deferred"].append({"id": it["id"], "status": it["status"],
                                           "section": labels[key]})
            for a in it["after"]:
                if a not in seen:
                    rep["unknown_after"].append({"id": it["id"], "after": a})
                elif status_of.get(a) == "Dropped":
                    rep["after_dropped"].append({"id": it["id"], "after": a})
            rep[LIST_KEYS[key]].append({
                "id": it["id"], "status": it["status"], "title": it["title"],
                "after": it["after"],
                "waiting_on": [a for a in it["after"]
                               if a in status_of and status_of[a] not in CLOSED]})
    cursor = _cursor(path)
    cdate = _cursor_date(cursor) if cursor else None
    if cdate and (updated is None or updated < cdate):
        rep["stale"] = {"updated": updated, "cursor": cdate}
    return rep


def _item_line(it, width):
    line = "  {}  {:<8}  {}".format(it["id"].ljust(width), it["status"] or "?",
                                    it["title"]).rstrip()
    if it["waiting_on"]:
        line += "  (waits on {})".format(", ".join(it["waiting_on"]))
    return line


def text_report(rep):
    c = rep["counts"]
    lines = ["{}: ".format(rep["path"]) + " · ".join(
        "{} {}".format(label, c[key]) for key, label, _ in SECTIONS)]
    width = max([len(i["id"]) for i in rep["now"] + rep["next"]] or [0])
    if rep["now"]:
        lines.append("Now:")
        lines.extend(_item_line(i, width) for i in rep["now"])
    else:
        lines.append("Now: nothing in work")
    if rep["next"]:
        lines.append("Next (in order):")
        lines.extend(_item_line(i, width) for i in rep["next"][:SHOW_NEXT])
        if len(rep["next"]) > SHOW_NEXT:
            lines.append("  …{} more".format(len(rep["next"]) - SHOW_NEXT))
    else:
        lines.append("Next: empty")
    if rep["other_sections"]:
        lines.append("Older shape: {} — sections not in operations/plan-format.md".format(
            ", ".join("{} ({})".format(s["name"], s["items"])
                      for s in rep["other_sections"])))
    if rep["no_status"]:
        lines.append("No status ({}): {}".format(len(rep["no_status"]),
                                                 ", ".join(rep["no_status"])))
    if rep["unknown_status"]:
        lines.append("Unknown status word ({}): {}".format(
            len(rep["unknown_status"]),
            ", ".join('{} "{}"'.format(u["id"], u["value"]) for u in rep["unknown_status"])))
    if rep["duplicate"]:
        lines.append("Duplicate id ({}): {}".format(len(rep["duplicate"]),
                                                    ", ".join(rep["duplicate"])))
    if rep["done_in_open"]:
        lines.append("Done, remove once its witness entry exists ({}): {}".format(
            len(rep["done_in_open"]), ", ".join(
                "{} ({})".format(i["id"], i["section"]) for i in rep["done_in_open"])))
    if rep["to_deferred"]:
        lines.append("Move to Deferred and dropped, keep the reason ({}): {}".format(
            len(rep["to_deferred"]), ", ".join(
                "{} {} ({})".format(i["id"], i["status"], i["section"])
                for i in rep["to_deferred"])))
    if rep["unknown_after"]:
        lines.append("after: names an id not in the plan ({}): {}".format(
            len(rep["unknown_after"]), ", ".join(
                "{} → {}".format(i["id"], i["after"]) for i in rep["unknown_after"])))
    if rep["after_dropped"]:
        lines.append("after: depends on a dropped item ({}): {}".format(
            len(rep["after_dropped"]), ", ".join(
                "{} → {}".format(i["id"], i["after"]) for i in rep["after_dropped"])))
    if rep["malformed"]:
        lines.append("Not a [PLnn] item, so not read ({}): {}".format(
            len(rep["malformed"]), ", ".join(
                '{} "{}"'.format(i["section"], _cut(i["line"], MALFORMED_SHOW))
                for i in rep["malformed"])))
    st = rep["stale"]
    if st:
        if st["updated"]:
            lines.append("Updated {} is older than the handoff file ({}): the plan may be "
                         "stale".format(st["updated"], st["cursor"]))
        else:
            lines.append("No Updated: date; the handoff file is {}: the plan may be "
                         "stale".format(st["cursor"]))
    return lines


def _project(path, text):
    """The name in the `# Plan — <project>` head line, else the project's folder name."""
    for ln in text.splitlines():
        if SECTION_RE.match(ln):
            break
        m = PROJECT_RE.match(ln)
        if m:
            return m.group(1)
    here = os.path.dirname(os.path.abspath(path))
    if os.path.basename(here) == ".soul":
        here = os.path.dirname(here)
    return os.path.basename(here)


def _items(text):
    """{id: item with its section key}, file order, the first of a duplicate."""
    out = {}
    for key, _, items, _ in parse(text)[1]:
        for it in items:
            if it["id"] not in out:
                out[it["id"]] = dict(it, section=key)
    return out


def _git(cwd, args, data=None):
    """Run one read-only git command; its stdout bytes. Raises OSError on a failure."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    r = subprocess.run(["git", "-C", cwd] + args, input=data, capture_output=True,
                       timeout=GIT_TIMEOUT, env=env)
    if r.returncode != 0:
        raise OSError(r.stderr.decode("utf-8", "replace").strip())
    return r.stdout


def _history(path):
    """[(local commit date, text)] for each committed version of the plan, in git's
    walk order oldest first; None with no git, an untracked file or any git error.

    git runs where the file REALLY is: .soul/ is often a symlink into a vault repo."""
    real = os.path.realpath(path)
    here = os.path.dirname(real)
    try:
        top = _git(here, ["rev-parse", "--show-toplevel"]).decode("utf-8").strip()
        prefix = _git(here, ["rev-parse", "--show-prefix"]).decode("utf-8").strip()
        rel = prefix + os.path.basename(real)
        log = _git(top, ["log", "--reverse", "--format=%H %ct", "--", rel]).decode("utf-8")
        commits = [ln.split() for ln in log.splitlines() if ln.strip()]
        if not commits:
            return None
        names = "".join("{}:{}\n".format(sha, rel) for sha, _ in commits).encode("utf-8")
        out = _git(top, ["cat-file", "--batch"], names)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError, ValueError):
        return None
    versions, pos = [], 0
    for _, ct in commits:
        nl = out.find(b"\n", pos)
        if nl < 0:
            return None
        header = out[pos:nl].split()
        pos = nl + 1
        if not header or header[-1] == b"missing":
            continue  # the commit that deleted the file: no version
        try:
            size = int(header[2])
            body = out[pos:pos + size].decode("utf-8-sig")
            day = datetime.date.fromtimestamp(int(ct))
        except (IndexError, ValueError, UnicodeDecodeError, OverflowError, OSError):
            return None
        pos += size + 1
        versions.append((day, body))
    return versions or None


def summary(path, text, since):
    """The --summary report as one dict (the --summary --json shape)."""
    rep = report(path, text)
    now = _items(text)
    notes = [it["note"] for key, _, items, _ in parse(text)[1] if key == "next"
             for it in items]
    nxt = []
    for it, wait in zip(rep["next"], notes):
        if wait is None and it["waiting_on"]:
            wait = "after " + ", ".join(it["waiting_on"])
        nxt.append({"id": it["id"], "title": it["title"], "wait": wait})
    open_fu = [i for i, it in now.items()
               if it["section"] == "follow_ups" and it["status"] not in CLOSED]
    s = {"path": path, "project": _project(path, text), "updated": rep["updated"],
         "since": since.isoformat(), "since_is_plan_start": False, "history": False,
         "done": None,
         "now": [{"id": i["id"], "title": i["title"]} for i in rep["now"]],
         "next": nxt, "counts": rep["counts"],
         "followups": {"open": len(open_fu), "added": None, "closed": None},
         "flags": sum(len(rep[k]) for k in FLAG_KEYS) + (1 if rep["stale"] else 0)}
    hist = _history(path)
    if hist is None:
        return s
    before = [v for v in hist if v[0] < since]
    window = [v for v in hist if v[0] >= since]
    if before:
        base = before[-1]
    else:
        base = hist[0]
        s["since"], s["since_is_plan_start"] = base[0].isoformat(), True
    seq = [_items(base[1])] + [_items(v[1]) for v in window] + [now]
    rank, title = {}, {}
    for v in seq:
        for i, it in v.items():
            rank.setdefault(i, len(rank))
            title[i] = it["title"]
    # Done in the window only: an item already Done in the baseline was finished
    # before it, even if a later handoff takes it out (a migrated `## Done` section).
    was_done = {i for i, it in seq[0].items() if it["status"] == "Done"}
    done = [i for i in rank if i not in now and i not in was_done]
    done += [i for i, it in now.items() if it["status"] == "Done" and i not in was_done]

    def when(i):
        # The version after the last one that held it open: when it left or turned Done.
        held = [n for n, v in enumerate(seq) if i in v and v[i]["status"] != "Done"]
        return (held[-1] + 1 if held else 0, rank[i])

    s["done"] = [{"id": i, "title": title[i]} for i in sorted(done, key=when)]

    def fu(v):
        return {i for i, it in v.items() if it["section"] == "follow_ups"}

    seen_fu = set().union(*(fu(v) for v in seq[1:]))
    s["followups"]["added"] = len(seen_fu - fu(seq[0]))
    s["followups"]["closed"] = len((fu(seq[0]) | seen_fu) - fu(now))
    s["history"] = True
    return s


def _cut(text, room):
    return text if len(text) <= room else text[:max(room - 1, 1)].rstrip() + "…"


def _summary_item(label, it, suffix=""):
    lead = "{}{} ".format(label, it["id"])
    room = max(SUMMARY_WIDTH - len(lead) - len(suffix), SUMMARY_TITLE_MIN)
    return lead + _cut(it["title"], room) + suffix


def _mmdd(iso):
    return iso[5:10]


SUMMARY_DONE_MAX = 5  # done items shown in --summary; the newest


def summary_lines(s):
    head = "Plan · {}".format(s["project"])
    if s["updated"]:
        head += " · updated {}".format(_mmdd(s["updated"]))
    lines = [head, ""]
    if not s["history"]:
        lines.append("(no git history: done and side-work trend not shown)")
    elif s["done"]:
        # The newest few only, so the block stays one screen (Soul's owner, 2026-12-08, Q37:
        # a week-old plan listed 14). --json keeps the full list.
        lines.append("Done since {} ({})".format(_mmdd(s["since"]), len(s["done"])))
        shown = s["done"][-SUMMARY_DONE_MAX:]
        lines.extend(_summary_item("  ", d) for d in shown)
        if len(s["done"]) > len(shown):
            lines.append("  … and {} more".format(len(s["done"]) - len(shown)))
    else:
        lines.append("Done since {}: none".format(_mmdd(s["since"])))
    lines.append("")
    if s["now"]:
        for n, it in enumerate(s["now"]):
            lines.append(_summary_item("Now   " if n == 0 else " " * 6, it,
                                       "  ◀ here" if n == 0 else ""))
    else:
        lines.append("Now   nothing in work")
    if s["next"]:
        for n, it in enumerate(s["next"]):
            wait = "  ({})".format(_cut(it["wait"], SUMMARY_WAIT_MAX)) if it["wait"] else ""
            lines.append(_summary_item("Next  " if n == 0 else " " * 6, it, wait))
    else:
        lines.append("Next  empty")
    c, fu = s["counts"], s["followups"]
    lines.append("Later {} · Deferred and dropped {}".format(c["later"], c["deferred"]))
    lines.append("")
    side = "Side work: {} follow-up{}".format(fu["open"], "" if fu["open"] == 1 else "s")
    if s["history"]:
        side += " · {} added, {} closed since {}".format(fu["added"], fu["closed"],
                                                         _mmdd(s["since"]))
        if fu["added"] > fu["closed"]:
            side += " · growing"
    lines.append(side)
    if s["flags"]:
        lines.append("Flags: {} — run plan-status.py without --summary".format(s["flags"]))
    return lines


def _record_dir(project):
    """The folder holding the project's witness.md (.soul/ first, as witness-status.py
    reads it), or None with no record."""
    for d in (os.path.join(project, ".soul"), project):
        if os.path.isfile(os.path.join(d, "witness.md")):
            return d
    return None


def _resolve(arg):
    """Soul's plan.md for a project dir: the one beside witness.md (v3.19.0, PL25)."""
    if os.path.isdir(arg):
        home = _record_dir(arg)
        if home is not None:
            return os.path.join(home, "plan.md")
        soul = os.path.join(arg, ".soul", "plan.md")
        return soul if os.path.isfile(soul) else os.path.join(arg, "plan.md")
    return arg


def _not_soul_plan(arg):
    """The other place's plan.md (project-relative) when the record decides and a
    plan.md sits there: the project's own file, never read as Soul's."""
    home = _record_dir(arg) if os.path.isdir(arg) else None
    if home is None:
        return None
    other = arg if home != arg else os.path.join(arg, ".soul")
    if os.path.isfile(os.path.join(other, "plan.md")):
        return os.path.relpath(os.path.join(other, "plan.md"), arg)
    return None


def main(argv):
    as_json, as_summary, since, args = False, False, None, []
    rest = list(argv)
    while rest:
        a = rest.pop(0)
        if a == "--json":
            as_json = True
        elif a == "--summary":
            as_summary = True
        elif a == "--since" or a.startswith("--since="):
            since = a.split("=", 1)[1] if "=" in a else (rest.pop(0) if rest else "")
        else:
            args.append(a)
    if since is not None:
        try:
            since = datetime.date.fromisoformat(since) if DATE_RE.fullmatch(since) else None
        except ValueError:
            since = None
        if since is None:
            args = []
    if len(args) != 1:
        print("usage: plan-status.py <plan.md | project dir> [--json] "
              "[--summary [--since YYYY-MM-DD]]")
        return 0
    path = _resolve(args[0])
    if not os.path.isfile(path):
        print("no plan.md")
        other = _not_soul_plan(args[0])
        if other:
            print("({} is not Soul's plan: Soul's sits beside {})".format(
                other, os.path.relpath(os.path.join(os.path.dirname(path), "witness.md"),
                                       args[0])))
        return 0
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as exc:
        print("plan-status: cannot read {}: {}".format(path, exc))
        return 0
    if as_summary:
        if since is None:
            since = datetime.date.today() - datetime.timedelta(days=SUMMARY_DAYS)
        s = summary(path, text, since)
        if as_json:
            print(json.dumps(s, ensure_ascii=False, indent=2))
        else:
            print("\n".join(summary_lines(s)))
        return 0
    rep = report(path, text)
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
