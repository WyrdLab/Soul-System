#!/usr/bin/env python3
"""Where a project's record is, and how Soul's tools read and write it without losing a line.

Used by promises.py, brief.py, save.py, note.py, options.py and home.py; it has no command of
its own. Each function answers a defect a fresh review reproduced on 2026-12-20, before any of
this was released: a save from a subfolder made a second record there, two sessions writing at
once lost one of them, private notes in .ai/ were staged by `git add -A`, and older handoff
files were read as holding nothing.
"""
import contextlib
import datetime
import glob
import importlib.util
import os
import re
import tempfile
import textwrap
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_loaded = {}


class Refuse(Exception):
    """Refuse(exit code, what to say): nothing was written."""


def load(rel):
    if rel not in _loaded:
        spec = importlib.util.spec_from_file_location(re.sub(r"\W", "_", rel), os.path.join(ROOT, rel))
        _loaded[rel] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_loaded[rel])
    return _loaded[rel]


def vault():
    return load("tools/vault.py")


def git(folder, *args):
    """git's answer, or None: also on a machine with no git, where the error came after the write
    and the command said nothing was written (review, 2026-12-22)."""
    try:
        return vault()._git(folder, *args)
    except OSError:
        return None


# ---------------------------------------------------------------- finding the record

def has_record(folder):
    if any(os.path.isfile(os.path.join(folder, ".soul", n)) for n in
           ("witness.md", "ideas.md", "settings.md", "init.md", "handoff.md", "promises.md")):
        return True
    # a root witness.md is an ordinary file name: only one in Soul's format counts
    text = text_of(os.path.join(folder, "witness.md"))
    return bool(re.search(r"(?mi)^#.*\bwitness log\b", text)
                or (re.search(r"(?m)^ID:\s", text) and re.search(r"(?m)^WHAT:\s", text)))


def _up(folder):
    """The folder and those above it, to the top of its repo; outside a repo, itself alone."""
    out = [folder]
    while not os.path.lexists(os.path.join(out[-1], ".git")):
        above = os.path.dirname(out[-1])
        if above == out[-1]:
            return [folder]
        out.append(above)
    return out


def home(folder):
    """The project folder that holds the record for work done in `folder`: the nearest one up
    to the top of its repo, else the same in the main checkout of a linked worktree whose
    record git ignores. None when there is no Soul here."""
    folder = os.path.abspath(folder)
    main = vault().main_project(folder) if os.path.isdir(folder) else None
    for d in _up(folder) + (_up(main) if main else []):
        if broken_link(d) and not has_record(d) and not entry_ids("ideas", text_of(os.path.join(d, "ideas.md"))):
            raise Refuse(1, "the .soul link in {} is broken: its folder is missing. /soul-init says how "
                            "to repair it".format(d))
        if has_record(d) or broken_link(d):
            return d
    gate = load("hooks/pre-completion-verify.py")
    if main and gate._is_soul_project(main):  # a record begun in a linked worktree goes when the worktree is removed
        return main
    return gate._soul_root(folder)


def broken_link(project):
    """True when .soul points at a folder that is gone. A record at the project root still
    counts: a capture goes there, with a word about the link."""
    soul = os.path.join(project, ".soul")
    return vault().is_link(soul) and not os.path.isdir(soul)


def need_home(folder):
    found = home(folder)
    if not found:
        raise Refuse(3, "this project has no Soul record here")
    return found


def store(project, name):
    for p in (os.path.join(project, ".soul", name), os.path.join(project, name)):
        if os.path.isfile(p):
            return p
    return None


def plan_of(project):
    """Soul's own plan.md, beside witness.md; any other plan.md is the project's."""
    w = store(project, "witness.md")
    folder = os.path.dirname(w) if w else os.path.join(project, ".soul")
    p = os.path.join(folder, "plan.md")
    return p if os.path.isfile(p) else None


def handoff_of(project):
    """(path, the name to show, the project that keeps it): the lead repo's when one is named."""
    path, shown = load("hooks/upkeep.py").cursor_of(project)
    keeper = os.path.dirname(os.path.dirname(path))
    if not os.path.isdir(keeper):
        raise Refuse(1, "the lead repo named in .soul/settings.md is not there: {}".format(keeper))
    return path, shown, keeper


# ---------------------------------------------------------------- reading

def text_of(path):
    """A file's text for showing; '' when it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def steps_out(path):
    """True when the file itself is a link. The .soul folder may be one (the vault); a file in
    it that points elsewhere could bring any file on the computer into a session."""
    return os.path.islink(path)


def exact(path):
    """A file's text for changing: its own line endings, and never a guess at its bytes."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return ""
    except UnicodeDecodeError:
        raise Refuse(1, "{} is not UTF-8 text; save it as UTF-8 first".format(path))
    except OSError as e:
        raise Refuse(1, "{} cannot be read ({})".format(path, e.strerror))


def eol_of(text):
    return "\r\n" if "\r\n" in text else "\n"


def entry_ids(name, text):
    """The ids of a store's entries, in file order, as Soul's own status tools read them: a
    heading like "## ISO-9001 notes" is not an entry."""
    if name == "witness":
        return [e["id"] for e in load("tools/witness-status.py").entries(text)]
    return [e["id"] for e in load("tools/ideas-status.py").ideas(text)]


def prefix_of(name, text, other):
    """What this store's ids begin with ("T-", "T-I", "HL-W"), from its own entries, else from
    the other store's, else from a header's example; None when the project has no code yet."""
    ids = entry_ids(name, text)
    if ids:
        kinds = [re.sub(r"\d+$", "", i) for i in ids]
        return max(reversed(kinds), key=kinds.count)
    mark = "-I" if name == "ideas" else "-"
    beside = entry_ids("witness" if name == "ideas" else "ideas", other)
    if beside:
        return re.sub(r"-[A-Z]?\d+$", "", beside[-1]) + mark
    for t in (text, other):
        m = re.search(r"\bIDs:? ([A-Z][A-Z0-9_-]*?)-[A-Z]?\d{3,}", t)
        if m:
            return m[1] + mark
    return None


def ids_of(project):
    """{'witness': [ids in file order], 'ideas': [...]}."""
    return {n: entry_ids(n, text_of(store(project, n + ".md") or "")) for n in ("witness", "ideas")}


def session():
    """This session's short name, or '' where the app gives none."""
    return re.sub(r"\W", "", os.environ.get("CLAUDE_CODE_SESSION_ID", ""))[:8]


def began():
    """When this session's conversation began, 'YYYY-MM-DD HH:MM' in local time, from Claude Code's own
    file of it; '' where that is not known (Codex)."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not re.fullmatch(r"[\w-]+", sid):
        return ""
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    for p in glob.glob(os.path.join(glob.escape(home), "projects", "*", sid + ".jsonl")):
        with contextlib.suppress(OSError), open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.search(r'"timestamp":\s*"([^"]+)"', line)
                if m:
                    with contextlib.suppress(ValueError):
                        at = datetime.datetime.fromisoformat(m[1].replace("Z", "+00:00"))
                        return at.astimezone().strftime("%Y-%m-%d %H:%M")
    return ""


def written(text):
    """The handoff's own date, 'YYYY-MM-DD HH:MM', or the day alone, or None."""
    m = re.search(r"^#.*?(\d{4}-\d\d-\d\d)(?:[ T](\d\d:\d\d))?", text, re.M)
    return m and (m[1] + (" " + m[2] if m[2] else ""))


def saved_by(text):
    """The session that wrote the handoff file, as session() names it; '' when not said."""
    m = re.search(r"(?m)^RECORD UP TO.*, session (\w+)$", text)
    return m[1] if m else ""


def same_session(hand):
    """True when this session wrote the handoff file already; by the day where no id is known."""
    if session():
        return session() == saved_by(hand)
    return not saved_by(hand) and (written(hand) or "")[:10] == time.strftime("%Y-%m-%d")


def standing(entry):
    """"" for an entry that stands and is settled, else what its STATUS says, short: a struck or
    replaced entry shown bare reads as if it still held (review, 2026-12-22)."""
    said = re.split(r";\s*before:", entry["status_full"] or "")[0].strip()
    m = re.search(r"(?i)superseded in part:.*", said)
    said = m[0] if m else said
    if not said or re.match(r"(?i)(?:resolved|closed)\b", said):
        return ""
    return said if len(said) <= 90 else said[:87].rsplit(" ", 1)[0] + " ..."


def struck(project):
    """Ids the owner struck (STATUS Declined): never announced as new again."""
    out = set()
    for name, tool in (("witness", "witness-status"), ("ideas", "ideas-status")):
        text = text_of(store(project, name + ".md") or "")
        if name == "witness":
            out |= {e["id"] for e in load("tools/" + tool + ".py").entries(text) if (e["status"] or "").startswith("Declined")}
        else:
            out |= {i["id"] for i in load("tools/" + tool + ".py").ideas(text) if any(s.startswith("Declined") for s in i["states"])}
    return out


def later_entries(project, hand, repo=""):
    """Entries added since the handoff was written. The file holds the last ids it knew, per
    repo; an older file holds only a date, so there only witness entries surely later count."""
    got = ids_of(project)
    for name, tag, body in parts(hand):
        if name == "RECORD UP TO" and tag.strip("[]") == repo:
            marks = dict(re.findall(r"(witness|ideas) (\S+?)(?:,|$)", body))

            def after(n):
                if n not in marks:
                    return got[n]
                if marks[n] in got[n]:
                    return got[n][len(got[n]) - got[n][::-1].index(marks[n]):]
                # the last one known left for an archive: those numbered higher are new
                m = re.fullmatch(r"(.*?)(\d+)", marks[n])
                return [i for i in got[n] if m and re.fullmatch(re.escape(m[1]) + r"\d+", i) and int(i[len(m[1]):]) > int(m[2])]
            return [i for n in ("witness", "ideas") for i in after(n)]
    if not hand.strip():
        # A first save, also the first in a fresh clone (git ignores the handoff file): only today's
        # entries can be this session's. A whole log was announced as new (review, 2026-12-22). An
        # idea has no date: it counts when nothing in the record is older than today.
        path, today = store(project, "witness.md"), time.strftime("%Y-%m-%d")
        found = load("tools/witness-status.py").entries(text_of(path)) if path else []
        new = [e["id"] for e in found if (e["when"] or "").startswith(today)]
        return new + (got["ideas"] if len(new) == len(found) and len(got["ideas"]) <= 12 else [])
    if repo:
        return []  # the lead's file, and this repo's first save into it: nothing to compare with
    when = written(hand) or "9999"
    path = store(project, "witness.md")
    found = load("tools/witness-status.py").entries(text_of(path)) if path else []
    out = []
    for e in found:
        day = re.match(r"\d{4}-\d\d-\d\d", e["when"] or "")
        # An entry has a day and no hour: on the handoff's own day it counts only when that
        # file gives no hour either, and never when the file already names it.
        later = day and (day[0] > when[:10] or (day[0] == when))
        if later and not re.search(re.escape(e["id"]) + r"\b", hand):
            out.append(e["id"])
    return out


# ---------------------------------------------------------------- the handoff file's parts

FIELDS = ("NOW", "NEXT", "ASK", "OWED", "RUNNING", "WATCH OUT", "DETAILS")
_MINE = FIELDS + ("NEW ENTRIES", "RECORD UP TO")
_OLD = ("NEXT-SESSION FOCUS", "WHERE WE ARE", "LIVE AL", "OPEN GATES", "NEXT STEPS", "NEXT STEP",
        "NEW ENTRIES", "SUGGESTED ROLES / SKILLS", "UNCONFIRMED", "POINTERS", "RUNNING", "PLAN",
        "WATCH OUT", "DETAILS", "OWED", "ASK", "NEXT", "NOW")
ALIAS = {"NOW": ("WHERE WE ARE",), "NEXT": ("NEXT STEP", "NEXT STEPS"), "OWED": ("OPEN GATES",)}
_TAG = r"(?P<tag>(?:[ \t]*(?:\[[^\]\n]*\]|\([^)\n]*\)))*)"
# In the new layout only code writes brackets after a name: "NEXT (after the merge): ..." inside
# OWED is the AI's own line.
_NEW_HEAD = re.compile(r"(?P<name>{}|RECORD UP TO(?= \[)){}:[ \t]*(?P<rest>.*)$".format(
    "|".join(_MINE), r"(?P<tag>(?:(?<=UP TO) \[[^\]\n]*\])?)"))
_PROVENANCE = re.compile(r"\[(?:read|inherited)[^\]]*\]")
_OLD_HEAD = re.compile(r"(?P<sign>#{{1,4}}[ \t]+|\*\*)?(?P<name>{}){}[ \t]*(?P<end>:\*\*|\*\*:?|:)?[ \t]*(?P<rest>.*)$"
                       .format("|".join(map(re.escape, _OLD)), _TAG), re.I)
# Headings the old layout let a session add ("HELD BY THE OWNER:"). Two words or more: one word
# in capitals and a colon ("API:", "TODO:") is far more often a line of the part it is in.
_LOOSE = re.compile(r"(?P<name>[A-Z][A-Z/-]+(?: [A-Z/&-]+)+){}:[ \t]*(?P<rest>.*)$".format(_TAG))
_ANY_HASH = re.compile(r"#{2,4}[ \t]+(?P<name>[^\n]+?)[ \t:]*$")


def _head(line, mine, first):
    """(name, tag, rest) when the line opens a part."""
    if mine:
        m = _NEW_HEAD.match(line)
        return (m["name"], m["tag"].strip(), m["rest"]) if m else None
    m = _OLD_HEAD.match(line)
    if m:
        name, styled = m["name"], bool(m["sign"])
        if (m["end"] or (styled and not m["rest"].strip())) and (
                styled or name.isupper() or (" " in name and m["end"])):
            return name.upper(), m["tag"].strip(), m["rest"]
    m = _LOOSE.match(line)
    if m:
        return m["name"], m["tag"].strip(), m["rest"]
    m = None if first else _ANY_HASH.match(line)
    return (m["name"].strip("* "), "", "") if m else None


def ours(text):
    """True for a file tools/save.py wrote."""
    return bool(re.search(r"(?m)^RECORD UP TO", text))


def parts(text):
    """[(name, tag, body)] of a handoff file, in order. Text above the first heading, the title
    aside, and text a hand added under the last line code writes come as the part ''. Nothing in
    the file is left out of some part."""
    mine = ours(text)
    out, name, tag, body, level, at = [], "", "", [], 0, 0
    for i, line in enumerate(text.replace("\r\n", "\n").split("\n")):
        if not out and not name and not body and line.startswith("# "):
            continue
        h = _head(line, mine, i == 0)
        deep = len(line) - len(line.lstrip("#"))
        if h and level and deep > level and h[0] not in _OLD:
            h = None  # a subheading stays in its part
        if not h:
            body.append(line)
            continue
        out.append((name, tag, block(body, at)))
        name, tag, body, level, at = h[0], h[1], [h[2]], deep, len(line) - len(h[2])
        if mine and name in ("NEW ENTRIES", "RECORD UP TO"):  # one line each
            out.append((name, tag, h[2].strip()))
            name, tag, body = "", "", []
        elif re.search(r"[^\W\d]", _PROVENANCE.sub("", tag)):  # words in brackets are content
            body = [_PROVENANCE.sub("", tag).strip() + " " + h[2]]
    out.append((name, tag, block(body, at)))
    return [p for p in out if p[0] or p[2]]


_BULLET = r"(?:[-*]|\d+[.)]|\(\d+\))\s"


def block(lines, at):
    """A part's text, moved left as one block, so a list indented under its heading (or begun on
    the heading's line, at column `at`) keeps every item an item. Stripping the first line alone
    made the others look nested under it: three open gates read as one (review, 2026-12-22)."""
    lines = list(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
        at = 0
    if not lines:
        return ""
    if at:  # text on the heading's own line: only a list goes on below it at the same place
        rest = [len(ln) - len(ln.lstrip()) for ln in lines[1:] if re.match(r"\s*" + _BULLET, ln)]
        if re.match(_BULLET, lines[0]) and rest and min(rest) <= at:
            n = min(rest)
            lines[1:] = [ln[n:] if not ln[:n].strip() else ln.lstrip() for ln in lines[1:]]
        return "\n".join(lines).strip()
    return textwrap.dedent("\n".join(lines)).strip()


def is_empty(body):
    return re.fullmatch(r"(?i)(?:[-*]\s+)?(?:none(?: (?:open|given|right now|now|yet|at the moment))?|nothing(?: owed)?|n/a|-)?"
                        r"[.]?(?:\s*\[\w+\])?", body.strip()) is not None


def part(text, name):
    """What the file says for one of FIELDS, in either layout; '' when it says nothing."""
    names = (name,) + ALIAS.get(name, ())
    return "\n".join(b for n, _, b in parts(text) if n in names and not is_empty(b))


def items(body):
    """A part as a list: its top-level bullets, else its lines marked [read], else the whole."""
    if re.search(r"(?m)^\s*(?:[-*]|\d+[.)]|\(\d+\))\s", body):
        depth = min(len(m) for m in re.findall(r"(?m)^([ \t]*)(?:[-*]|\d+[.)]|\(\d+\))\s", body))
        got = re.split(r"(?m)^[ \t]{%d}(?:[-*]|\d+[.)]|\(\d+\))\s+" % depth, body)
    else:
        got = re.split(r"(?<=\])\s*\n", body)
    return [re.sub(r"\s+", " ", g).strip() for g in got if g.strip()]


# ---------------------------------------------------------------- writing

TMP = ".soul-{}.tmp"  # every file written beside the record for a moment has this name


def _hidden(folder):
    """Have git ignore those files: one left by a killed save holds private words."""
    v = vault()
    with contextlib.suppress(OSError):  # Codex's sandbox makes .git read-only: the write itself still goes on
        if git(folder, "rev-parse", "--git-dir") and not git(folder, "check-ignore", TMP.format("x")):
            v._add_exclude(folder, v.exclude_line(folder, TMP.format("*")))


@contextlib.contextmanager
def lock(path):
    """One writer at a time. A lock older than a minute is a crashed writer's. It is cleared under a
    lock of its own, its age read again there: two writers that both saw it old removed each
    other's new lock, and one entry was lost (review, 2026-12-22)."""
    folder = os.path.dirname(path)
    name = os.path.join(folder, TMP.format(os.path.basename(path) + ".lock"))
    os.makedirs(folder, exist_ok=True)
    _hidden(folder)
    mine = uuid.uuid4().hex.encode()
    for _ in range(100):
        try:
            fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, mine)
            os.close(fd)
            break
        except (FileExistsError, PermissionError) as e:
            if isinstance(e, PermissionError) and os.name != "nt":  # Windows answers it while one closes
                raise Refuse(1, "{} cannot be written ({})".format(folder, e.strerror))
            if _old(name) and _clear(name):
                continue
            time.sleep(0.1)
    else:
        raise Refuse(1, "another session is writing {}; try again in a minute".format(os.path.basename(path)))
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            with open(name, "rb") as f:
                still = f.read() == mine  # another writer's, when this one took over a minute
            if still:
                os.remove(name)


def _old(name):
    try:
        return time.time() - os.path.getmtime(name) > 60
    except OSError:
        return False


def _clear(name):
    """Remove a crashed writer's lock; False when another writer is doing so. A clearing lock left
    by a crash of its own goes with the other old files, at the next write()."""
    guard = name[:-len(".tmp")] + "-old.tmp"
    try:
        os.close(os.open(guard, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except OSError:
        if _old(guard):
            with contextlib.suppress(OSError):
                os.remove(guard)
        return False
    try:
        if _old(name):
            os.remove(name)
        return True
    except OSError:
        return False
    finally:
        with contextlib.suppress(OSError):
            os.remove(guard)


def write(path, text):
    """Replace a file whole, through a name no other writer uses. What a killed writer left is
    cleared on the next write."""
    path = os.path.realpath(path)  # the file a link points to, never the link
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        if old.startswith(TMP.split("{")[0]) and old.endswith(".tmp") and not old.endswith(".lock.tmp"):
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(os.path.join(folder, old)) > 60:
                    os.remove(os.path.join(folder, old))
    fd, tmp = tempfile.mkstemp(prefix=TMP.split("{")[0], suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        else:
            mask = os.umask(0)
            os.umask(mask)
            os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise


def private(project, name):
    """True when git will not pick up .ai/<name>: no repo, ignored already, or ignored now
    through .git/info/exclude (never the project's own .gitignore)."""
    v = vault()
    if not git(project, "rev-parse", "--git-dir"):
        return True
    rel = ".ai/" + name
    ignored = lambda: git(project, "check-ignore", rel)
    if not ignored():
        with contextlib.suppress(OSError):  # a read-only .git (Codex's sandbox): then it is not private
            os.makedirs(os.path.join(project, ".ai"), exist_ok=True)
            v._add_exclude(project, v.exclude_line(project, ".ai/"))
    return bool(ignored())
