#!/usr/bin/env python3
"""Keep a project's copy of Soul's rules, `.claude/rules/soul.md`, current.

Claude Code loads that file by itself. Until 4.0.0 a line in CLAUDE.md pointed at
`operations/CLAUDE.md` in the plugin's install folder; a plugin update orphans that
folder and it is removed later, so the rules went stale and then stopped loading with
no warning (docs/adr/0002-rules-copy.md). The copy is one header line (the version, a
hash of the rest, where to put your own rules) and the exact text of
`operations/CLAUDE.md`, then, when the project has a Mind (`.soul/mind.md`, else
`mind.md`), one line that imports it: Soul writes no line into the user's instruction
files (ADR 0002, 2026-12-15). The hash is how a hand-edited copy is told from an old
one: an old one is replaced, an edited one never is. A copy whose project gained a Mind,
or moved it, is an old one too.

  status <project> [--json]       one line: the state and what it means; never writes
  write <project>                 write the copy when it is missing or stale
                                  (/soul-init); exit 1 when the rules are not in place
                                  afterwards, saying why
  migrate <project> [--dry-run]   write the copy, check it, and only then take the old
                                  rules line and the old Mind line out of CLAUDE.md
                                  (or wherever they are).
                                  Exit 1: no line was taken out, and it says why. Exit
                                  2: the copy is in place but a line could not be taken
                                  out; it names the file
  session-start                   SessionStart hook (reads the event on stdin): refresh
                                  the copy, and repoint the optional hand-commit git
                                  hooks when a plugin update moved the guard they name

States: source-repo · old-import · left · unsafe · missing · foreign · edited · stale ·
current · newer (see `inspect`). Exit 2 elsewhere: an error.
"""

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import vault as vaultlib  # noqa: E402  (tools/vault.py — session project, git, exclude)

COPY = ".claude/rules/soul.md"
# Files that may hold the old rules line or the old Mind line; tools/init-status.py reads
# the same list.
# CLAUDE.local.md: the gitignored local file; a project going public keeps its wiring
# there (mining pass 3, SOUL-234; tools/dispatch.py already read it).
IMPORTERS = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "AGENTS.md", "CLAUDE.local.md")
# Claude Code reads AGENTS.md only when a project has none of these; with any of them
# there it skips AGENTS.md, unless one imports it (`@AGENTS.md`) (measured 2026-12-15,
# Claude Code 2.1.347).
CLAUDE_FILES = ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md"))
# The Mind: `.soul/mind.md` before a root `mind.md`, the order init-status.py's check
# used before this file chose for it (with both there, vault.py's move refuses). The
# copy imports it relative to its own folder: Claude Code resolves an import from the
# file that holds it (measured 2026-12-15, Claude Code 2.1.347). Through a `.soul` link
# to a vault, Claude Code asks once for approval, as it did for the old line.
MINDS = (".soul/mind.md", "mind.md")
MIND_BLOCK = "\n<!-- The project's Mind: its notes for later sessions. -->\n\n@../../{}\n"
# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
# The import an older Soul wrote for the Mind: the forms vault.py's MIND_IMPORT repoints
# (`@mind.md`, `@./mind.md`, `@../mind.md`), plus `@.soul/mind.md` and `@./.soul/mind.md`.
MIND_TARGET_RE = re.compile(r"^(?:\.{1,2}/)*(?:\.soul/)?mind\.md$")
# Under .soul/ only; see has_record. init.md: settings.md's name before 4.0.0.
RECORD = ("witness.md", "ideas.md", "settings.md", "init.md")
# hooks/pre-completion-verify.py scopes on a first line starting with HEADER_MARK; a
# change here must change it there (fence: tools/test_rules_copy.py).
HEADER_MARK = "<!-- Soul System rules, version "
HEADER = (HEADER_MARK + "{}, sha256 {}. Soul keeps this file current; a copy changed by "
          "hand is no longer updated. Put your own rules in CLAUDE.md. -->\n")
HEADER_RE = re.compile(re.escape(HEADER_MARK) + r"(\S+), sha256 ([0-9a-f]{64})\. .*-->\s*$")
# An `@` import as Claude Code reads one: at a line's start or after a space, up to the
# next space. A line holding nothing else is the one /soul-init wrote; only such a line
# is ever taken out.
IMPORT_RE = re.compile(r"(?:^|(?<=[\s\ufeff]))@((?:\\ |\S)+)")
ALONE_RE = re.compile(r"^\ufeff?\s*(?:[-*]\s+)?@(?:\\ |\S)+\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})")
LIST_RE = re.compile(r"^(?: {0,3}(?:[-+*]|\d{1,9}[.)]) +)+")
QUOTE_RE = re.compile(r"^(?: {0,3}> ?)+")
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
HOOKS = ("pre-commit", "commit-msg", "pre-push")
HOOK_MARK = b"Soul System secret check"
GUARD_PATH = "/hooks/secret-guard.py"
GUARD_RE = re.compile(rb'^[ \t]*guard="([^"\r\n]*' + re.escape(GUARD_PATH.encode()) + rb')"',
                      re.M)
CACHE_RE = re.compile(r"^(.+/plugins)/cache/([^/]+)/([^/]+)/([^/]+)$")


def _load(rel):
    """A hook script of this plugin copy, as a module."""
    spec = importlib.util.spec_from_file_location(
        "soul_" + re.sub(r"\W", "_", os.path.basename(rel)), os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _bytes(path):
    with open(path, "rb") as f:
        return f.read()


def _replace(path, data, first=None):
    """Write `data` to `path` in one step, keeping an existing file's mode: a session
    reading it, or a crash, never meets half a file. `first` runs once the data is safely
    on disk beside it, before the swap."""
    if os.path.exists(path):
        mode = stat.S_IMODE(os.stat(path).st_mode)
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    fd, tmp = tempfile.mkstemp(prefix=".soul-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if stat.S_IMODE(os.stat(tmp).st_mode) != mode:
            os.chmod(tmp, mode)
        if first:
            first()
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


# ---------------------------------------------------------------- the copy

def _digest(body):
    """Over LF text: a git checkout that writes Windows line endings is not an edit."""
    return hashlib.sha256(body.replace(b"\r\n", b"\n")).hexdigest()


def installed():
    """(version, body) of the rules this plugin copy ships."""
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        version = json.load(f)["version"]
    _version_key(version)  # unreadable: fail here, never write a header nobody can compare
    return version, _bytes(os.path.join(ROOT, "operations", "CLAUDE.md"))


def _version_key(version):
    """3.10.0 is newer than 3.9.1, and 4.0 is 4.0.0."""
    m = re.match(r"\d+(?:\.\d+)*", version)
    if not m:
        raise ValueError("not a version: {!r}".format(version))
    nums = [int(n) for n in m.group(0).split(".")]
    while nums and nums[-1] == 0:
        nums.pop()
    return nums


def copy_path(project):
    return os.path.join(project, *COPY.split("/"))


def _unsafe(project):
    """Why Soul must not write at COPY here, or None. A cloned repo can carry a link in
    place of the folder or the file, and a write through it could land anywhere. In the
    home folder `.claude/rules/` is the user's own, loaded in every project (the trap
    the completion gate met with ~/.claude/CLAUDE.md, hooks/test_scope.py case 10)."""
    top = os.path.realpath(project)
    if top == os.path.realpath(os.path.expanduser("~")):
        return ("this is your home folder, where .claude/rules applies to every project, "
                "so Soul writes no rules here.")
    path = copy_path(project)
    # realpath follows a dangling link too, so a missing target is no way round.
    if os.path.islink(path) or os.path.realpath(os.path.dirname(path)) != os.path.join(
            top, ".claude", "rules"):
        return ("{} is reached through a link, so Soul does not write its rules there. Put a "
                "real folder (or file) in the link's place, then run /soul-init.".format(COPY))
    return None


def mind(project):
    """The project's Mind as a path from the project's top (`.soul/mind.md` or `mind.md`),
    or None."""
    return next((m for m in MINDS if os.path.isfile(os.path.join(project, *m.split("/")))),
                None)


def _with_mind(rules, rel):
    return rules + (b"" if rules.endswith(b"\n") else b"\n") + MIND_BLOCK.format(rel).encode()


def expected(project, rules=None):
    """The copy's body for this project: the rules, and an import of its Mind when it has
    one and no old line that Claude Code reads loads that Mind already (it would load
    twice). A line to the other Mind, when both are there, does not count."""
    rules = installed()[1] if rules is None else rules
    have = mind(project)
    if not have:
        return rules
    # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
    if any(ln["mind"] == have and ln["read"] for ln in old_mind_lines(project)):
        return rules
    return _with_mind(rules, have)


def copy_state(project, want=None):
    """(state, version, detail) of the copy alone, whatever else loads the rules. `want`:
    the body a current copy holds; this project's expected one when None."""
    why = _unsafe(project)
    if why:
        return "unsafe", None, why
    path = copy_path(project)
    version, rules = installed()
    want = expected(project, rules) if want is None else want
    if not os.path.lexists(path):
        return "missing", None, "{} is not there.".format(COPY)
    try:
        data = _bytes(path)
    except OSError:  # a folder, or a file this user cannot read: not Soul's to replace
        data = b""
    first, _, body = data.partition(b"\n")
    first = first.decode("utf-8-sig", "replace")
    if not first.startswith(HEADER_MARK):
        return "foreign", None, ("{} is a file Soul did not write, so Soul cannot put its "
                                 "rules there. Rename it, then run /soul-init.".format(COPY))
    m = HEADER_RE.match(first)
    if not m or _digest(body) != m.group(2) or not re.match(r"\d", m.group(1)):
        return "edited", m and m.group(1), (
            "{} was changed by hand, so it no longer updates. {}; your own rules go in "
            "CLAUDE.md.".format(COPY, "Delete it and the next session brings the current rules "
                                "back" if chose_soul(project) and not any(
                                    ln["live"] for ln in old_lines(project)) else
                                "To get the current rules back, delete it and run /soul-init"))
    have = m.group(1)
    if _version_key(have) > _version_key(version):
        return "newer", have, "{} is version {}, newer than the installed Soul ({}); kept.".format(
            COPY, have, version)
    if _version_key(have) == _version_key(version) and _digest(body) == _digest(want):
        return "current", have, "{} holds the rules of version {}.".format(COPY, have)
    if _version_key(have) == _version_key(version):
        return "stale", have, ("{} is version {}, but this project now needs other text in it "
                               "(the rules, or the line that loads its Mind).".format(COPY, have))
    return "stale", have, "{} is version {}; the installed Soul is {}.".format(
        COPY, have, version)


def import_lines(data):
    """[(line index, [import targets], the line holds nothing else)] for each line of an
    instruction file (bytes) with an `@` import. Text in a fenced or indented code block,
    a code span or an HTML comment is shown, not loaded, so it is skipped. A fence may
    open on a list line; it then ends with that list item at the latest. A `<!--` inside a
    line that nothing ever closes is plain text. Four columns
    of indent always count as code: an import nested that deep in a list is then missed,
    which costs a second copy of the rules, never a line of the owner's."""
    out, fence, comment = [], None, False  # fence: (its mark, in a quote, list indent)
    rows = data.splitlines()
    last_close = max((n for n, raw in enumerate(rows) if b"-->" in raw), default=-1)
    for n, raw in enumerate(rows):
        line = raw.decode("utf-8", "replace")
        text = line.lstrip("\ufeff").expandtabs(4)
        quote = QUOTE_RE.match(text)
        if fence and fence[1] and not quote:  # a fence inside a quote ends with it
            fence = None
        if not fence or fence[1]:
            text = QUOTE_RE.sub("", text)
        if fence and fence[2]:
            if text.strip() and len(text) - len(text.lstrip(" ")) < fence[2]:
                fence = None  # the list item ended, and the fence with it
            else:
                text = text[fence[2]:]
        item = None if fence else LIST_RE.match(text)
        indent = item.end() if item else 0
        mark = FENCE_RE.match(text[indent:])
        if fence:
            if mark and mark.group(1).startswith(fence[0]) and not text.strip(" `~"):
                fence = None
            continue
        if not comment:
            if mark:
                fence = (mark.group(1), bool(quote), indent)
                continue
            if text.startswith("    "):
                continue
            text = CODE_SPAN_RE.sub("", text)
        shown = ""
        while text:
            before, found, text = text.partition("-->" if comment else "<!--")
            if not comment:
                shown += before
            if found and (comment or not shown.strip() or "-->" in text or last_close > n):
                comment = not comment
        targets = IMPORT_RE.findall(shown)
        if targets:
            out.append((n, targets, bool(ALONE_RE.match(line))))
    return out


def _inside(path, folder):
    folder = os.path.realpath(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _is_install(root):
    try:
        manifest = json.loads(_bytes(os.path.join(root, ".claude-plugin", "plugin.json")))
    except (OSError, ValueError):
        return False
    return isinstance(manifest, dict) and manifest.get("name") == "soul-system"


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def _old_line(project, folder, target):
    """None when an import is not Soul's own rules line, else whether its target is there.
    `operations/CLAUDE.md` is an ordinary path in other people's projects, so the name
    alone decides nothing: the target must be in a Soul install (a clone inside the project
    counts), or be gone from outside the project with "soul-system" in its path. Plain
    "soul" also matched a stranger's home folder (review, 2026-12-14)."""
    if not target.endswith("/operations/CLAUDE.md"):
        return None
    real = os.path.realpath(os.path.join(folder, os.path.expanduser(target.replace("\\ ", " "))))
    there = os.path.isfile(real)
    if _is_install(os.path.dirname(os.path.dirname(real))) or (
            not there and not _inside(real, project) and "soul-system" in target.lower()):
        return there
    return None


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def old_lines(project):
    """The lines an older Soul wrote to load the rules, file by file: [{"file", "line" (an
    index), "target", "live" (the target is there), "alone"}]."""
    out = []
    for rel in IMPORTERS:
        path = os.path.join(project, rel)
        try:
            data = _bytes(path)
        except OSError:
            continue
        if b"operations/CLAUDE.md" not in data:
            continue
        for n, targets, alone in import_lines(data):
            for target in targets:
                live = _old_line(project, os.path.dirname(path), target)
                if live is not None:
                    out.append({"file": rel, "line": n, "target": target, "live": live,
                                "alone": alone})
    return out


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def _claude_reads(project, rel):
    """Whether Claude Code reads the instruction file `rel` in this project: any of
    CLAUDE_FILES, and AGENTS.md only when none of them is there, one imports it, or one
    is the same file (a link)."""
    if rel != "AGENTS.md":
        return True
    agents = os.path.realpath(os.path.join(project, rel))
    for name in CLAUDE_FILES:
        path = os.path.join(project, name)
        if os.path.realpath(path) == agents:
            return True
        try:
            data = _bytes(path)
        except OSError:
            continue
        folder = os.path.dirname(path)
        if any(os.path.realpath(os.path.join(folder, os.path.expanduser(t))) == agents
               for _, targets, _ in import_lines(data) for t in targets):
            return True
    return not any(os.path.isfile(os.path.join(project, n)) for n in CLAUDE_FILES)


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def old_mind_lines(project):
    """The lines an older Soul wrote to load the Mind, as old_lines gives them, plus
    "mind": which of MINDS the line loads. Only an import that resolves to this project's
    `.soul/mind.md` or `mind.md` counts: `@../mind.md` in a root CLAUDE.md is a parent
    project's Mind, not this one's. "live": that file is there. "read": Claude Code reads
    the line's file (_claude_reads); a line in an AGENTS.md it skips loads nothing. The
    same parser as the rules line, so a line in a code block or a comment is never one."""
    where = {os.path.realpath(os.path.join(project, *m.split("/"))): m for m in MINDS}
    out = []
    for rel in IMPORTERS:
        path = os.path.join(project, rel)
        try:
            data = _bytes(path)
        except OSError:
            continue
        if b"mind.md" not in data:
            continue
        read = _claude_reads(project, rel)
        for n, targets, alone in import_lines(data):
            for target in targets:
                if not MIND_TARGET_RE.match(target):
                    continue
                real = os.path.realpath(os.path.join(os.path.dirname(path), target))
                if real in where:
                    out.append({"file": rel, "line": n, "target": target, "mind": where[real],
                                "live": os.path.isfile(real), "alone": alone, "read": read})
    return out


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def _mind_lines(project, have):
    """(moved, kept) for the Mind at `have`: the old Mind lines `migrate` takes out, and
    the ones that load that Mind and stay. A line goes only where the copy imports that
    Mind instead (one to it, or one that loads nothing), only from a file Claude Code
    reads, and only when it holds nothing else. A line with other words on it stays and
    goes on loading the Mind, so the copy leaves its import out. With no Mind, nothing
    goes: there is nothing to import instead."""
    if not have:
        return [], []
    found = [ln for ln in old_mind_lines(project) if ln["read"]]
    moved = [ln for ln in found if ln["alone"] and (ln["mind"] == have or not ln["live"])]
    kept = [ln for ln in found if not ln["alone"] and ln["mind"] == have]
    return moved, kept


def has_record(project):
    """A Soul record under `.soul/`. Never a `witness.md` at the root: that is an ordinary
    file name in other people's projects, and Soul writes nothing into a project that did
    not choose it."""
    return any(os.path.isfile(os.path.join(project, ".soul", n)) for n in RECORD)


def _has_soul_copy(project):
    try:
        with open(copy_path(project), encoding="utf-8-sig", errors="replace") as f:
            return f.readline().startswith(HEADER_MARK)
    except OSError:
        return False


def chose_soul(project):
    """True when session start may write a missing copy here: the project has a record, or
    an old rules line whose target is gone. A git worktree has no record when git ignores
    it, so its main checkout is asked (a record, or Soul's copy): a worktree does not
    load the main checkout's .claude/rules (measured, ADR 0002). Never in a project that
    only keeps notes (vault.py notes_only)."""
    if vaultlib.notes_only(project):
        return False
    if has_record(project):
        return True
    # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
    if any(not ln["live"] for ln in old_lines(project)):
        return True
    main = vaultlib.main_project(project)
    return bool(main) and (has_record(main) or _has_soul_copy(main))


def _left(project):
    """True when the owner chose to keep Soul's rules out of this project (or, for a git
    worktree that records no answer, out of its main checkout)."""
    for place in (project, vaultlib.main_project(project)):
        try:
            value = vaultlib.answer(place or project, "import")
        except OSError:
            continue
        if value:
            return value == "leave"
    return False


def is_source_repo(project):
    # The cheap look first: the full test loads the secret guard's module.
    return (os.path.isfile(os.path.join(project, "SYSTEM-VERSION.md"))
            and _load("hooks/secret-guard.py").is_source_repo(project))


def inspect(project):
    """{"state", "version", "detail", "files", "dead", "mind_files", "mind_kept"}. `files`
    hold an old rules line; `dead` is a sentence on each such line whose target is gone, or
    ""; `mind_files` hold an old line that loads the Mind and that `migrate` moves into the
    copy; `mind_kept` hold one that loads it and stays, because it holds other words too.
    The state is the first that holds:

    source-repo  the Soul System itself: loads operations/CLAUDE.md directly, no copy
    old-import   an old line still loads operations/CLAUDE.md: a copy beside it would load
                 the rules twice, so nothing is written until /soul-init runs `migrate`.
                 A line whose target is gone loads nothing and does not count
    left         `.soul/settings.md` records `import: leave`
    unsafe       a link in the way, or the home folder
    missing      no copy
    foreign      a soul.md Soul did not write
    edited       Soul's header, but the text no longer matches its hash
    newer        unedited, from a newer Soul than this one
    current      unedited, this version, these rules
    stale        unedited, anything else
    """
    out = {"state": "source-repo", "version": None, "files": [], "dead": "", "mind_files": [],
           "mind_kept": [],
           "detail": "the Soul System's own repo loads operations/CLAUDE.md directly; no copy."}
    if is_source_repo(project):
        return out
    # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
    have = mind(project)
    moved, kept = _mind_lines(project, have)
    out["mind_files"] = list(dict.fromkeys(ln["file"] for ln in moved if ln["mind"] == have))
    out["mind_kept"] = list(dict.fromkeys(ln["file"] for ln in kept))
    lines = old_lines(project)  # the old rules line: the same 5.0 removal
    out["files"] = list(dict.fromkeys(ln["file"] for ln in lines))
    out["dead"] = " ".join(
        "{} has an old line for Soul's rules that points at {}, which does not exist, so it "
        "loads nothing.".format(ln["file"], ln["target"]) for ln in lines if not ln["live"])
    live = list(dict.fromkeys(ln["file"] for ln in lines if ln["live"]))
    if live:
        out.update(state="old-import", detail="{} still load{} Soul's rules by the old line; "
                   "{} replaces it.".format(" and ".join(live), "s" if len(live) == 1 else "",
                                            COPY))
    elif _left(project):
        out.update(state="left", detail="you chose to leave Soul's rules out of this project "
                   "(`/soul-init revisit import` puts them back).")
    else:
        out["state"], out["version"], out["detail"] = copy_state(project)
    return out


def state(project):
    return inspect(project)["state"]


def _ignore(project):
    """Keep the copy out of the repo's changes, by .git/info/exclude (never .gitignore,
    which is the repo's own). A copy the owner committed stays tracked."""
    try:
        if vaultlib._git(project, "ls-files", "--error-unmatch", "--", COPY) is not None:
            return
        if vaultlib._git(project, "check-ignore", "-q", "--", COPY) is not None:
            return
        prefix = vaultlib._git(project, "rev-parse", "--show-prefix")
    except OSError:  # no git on this machine
        return
    if prefix is not None:  # a project may be a subfolder of its repo
        vaultlib._add_exclude(project, "/" + re.sub(r"([\\*?\[])", r"\\\1", prefix) + COPY)


def _put(project, body=None):
    """Write the installed rules (with the Mind's import, as `expected` says, unless `body`
    is given) over a missing or stale copy; callers check which."""
    version, rules = installed()
    body = expected(project, rules) if body is None else body
    path = copy_path(project)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Ignored before it appears, so git never lists it; and not before the write is known
    # to work, so a failed one leaves the exclude file alone too.
    _replace(path, HEADER.format(version, _digest(body)).encode("utf-8") + body,
             first=lambda: _ignore(project))


def write(project):
    """Write the copy when it is missing or stale; the state afterwards."""
    st = state(project)
    if st in ("missing", "stale"):
        _put(project)
        st = state(project)
    return st


# ---------------------------------------------------------------- the old line

def tracked(project, path):
    """Whether git tracks the file: True, False, or None when git cannot tell (it is not
    installed, or refuses the repo, as it does for a folder another user owns)."""
    if vaultlib._git_entry(os.path.dirname(path))[0] is None:
        return False
    try:
        r = subprocess.run(["git", "-C", project, "--literal-pathspecs", "ls-files",
                            "--error-unmatch", "--", os.path.relpath(path, project)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    return {0: True, 1: False}.get(r.returncode)


TRACKED = {True: "tracked by git, so it shows as a change to commit", False: "not tracked by git",
           None: "git could not say whether it tracks this file"}


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def _what(found):
    """What the old lines in one file load, in words: "rules line", "Mind line", or both."""
    kinds = [k for k, there in (("rules", any("mind" not in ln for ln in found)),
                                ("Mind", any("mind" in ln for ln in found))) if there]
    return " and ".join(kinds) + (" lines" if len(kinds) == 2 else " line")


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def _line_edits(project, files, lines):
    """{real path: (name, new bytes, line numbers, may be deleted when empty, what they
    load)} for taking the old `lines` (old_lines, old_mind_lines) out, or a sentence saying
    why that cannot be done."""
    edits = {}
    for rel in files:
        real = os.path.realpath(os.path.join(project, rel))
        found = [ln for ln in lines if ln["file"] == rel]
        if not _inside(real, project):
            return ("{} is a link to a file outside this project ({}); take the {} out of it "
                    "by hand.".format(rel, real, _what(found)))
        if real in edits:  # CLAUDE.md is often a link to AGENTS.md: one file, one edit
            continue
        # Only a rules line can be mixed here: a Mind line with other words on it is never
        # passed in (_mind_lines keeps it).
        mixed = [ln for ln in found if not ln["alone"]]
        if mixed:
            return ("{} line {} loads the rules and holds other words too; take the "
                    "`@...operations/CLAUDE.md` part out by hand.".format(
                        rel, mixed[0]["line"] + 1))
        drop = {ln["line"] for ln in found}
        data = _bytes(real)
        kept = [ln for n, ln in enumerate(data.splitlines(keepends=True)) if n not in drop]
        bom = b"\xef\xbb\xbf" if 0 in drop and data.startswith(b"\xef\xbb\xbf") else b""
        # An emptied CLAUDE.local.md stays: it is how a project says that Soul's other
        # lines (a Stage block) belong in the private file, not in CLAUDE.md (skills/
        # soul-init, "Wiring in CLAUDE.local.md"; skills/soul-stage, "Where it writes").
        # An emptied CLAUDE.md or .claude/CLAUDE.md beside an AGENTS.md stays too: without
        # it Claude Code would start reading AGENTS.md (CLAUDE_FILES).
        names = [os.path.join(project, r) for r in IMPORTERS]
        keep = rel == "CLAUDE.local.md" or any(
            os.path.islink(p) and os.path.realpath(p) == real for p in names) or (
                rel in CLAUDE_FILES and os.path.lexists(os.path.join(project, "AGENTS.md")))
        edits[real] = (rel, bom + b"".join(kept), sorted(n + 1 for n in drop), not keep,
                       _what(found))
    return edits


def _loads_mind(project, have):
    """True when the copy holds a line that imports the Mind at `have` (a newer Soul's
    copy, which this one does not rewrite, or one edited by hand)."""
    want = os.path.realpath(os.path.join(project, *have.split("/")))
    folder = os.path.dirname(copy_path(project))
    try:
        data = _bytes(copy_path(project))
    except OSError:
        return False
    return any(os.path.realpath(os.path.join(folder, t)) == want
               for _, targets, _ in import_lines(data) for t in targets)


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
def migrate(project, dry_run=False):
    """Replace the old rules line, and the old Mind line, with the copy. The copy comes
    first, importing the Mind already, and is read back, so there is no moment, and no
    failure, that leaves the project without rules or its Mind. The Mind may load twice
    until the old line is out; then the copy is current."""
    def refuse(why, then="Nothing changed."):
        print("rules-copy: {} {}".format(why, then), file=sys.stderr)
        return 1

    project = os.path.realpath(project)
    if is_source_repo(project):
        return refuse("this is the Soul System's own repo; it keeps its line.")
    have = mind(project)
    minds, stay = _mind_lines(project, have)
    lines = old_lines(project) + minds
    files = list(dict.fromkeys(ln["file"] for ln in lines))
    if files and _left(project):
        return refuse("you chose to leave Soul's rules out of this project (`import: leave` "
                      "in {}).".format(vaultlib.settings_file(project)))
    for ln in stay:
        print("{} line {} loads the Mind and holds other words too, so it stays, and the Mind "
              "goes on loading from it".format(ln["file"], ln["line"] + 1))
    if not files:
        if not stay:
            print("no file here has the old line for Soul's rules or its Mind")
        return 0

    def target():  # the copy as it reads once the lines are out: the Mind imported from
        rules = installed()[1]  # the start, unless a line that stays loads it
        return _with_mind(rules, have) if have and not stay else rules

    try:
        edits = _line_edits(project, files, lines)
        if isinstance(edits, str):
            return refuse(edits)
        st, theirs, detail = copy_state(project, target())
        if st not in ("missing", "stale", "current", "newer"):
            return refuse(detail)
        if st == "newer" and minds and not _loads_mind(project, have):
            return refuse("{} is from a newer Soul ({}) and does not load the Mind, so the "
                          "old Mind line stays. Run /soul-init with that Soul.".format(
                              COPY, theirs))
        if st in ("missing", "stale") and not dry_run:
            _put(project, target())
    except (OSError, ValueError, KeyError) as exc:
        return refuse("{}.".format(exc))
    if st in ("missing", "stale"):
        if dry_run:
            print("would write {}".format(COPY))
        else:
            st, _, detail = copy_state(project, target())  # the rules read again
            if st != "current":
                return refuse("{} did not read back as written ({})".format(COPY, detail),
                              "The old line was left in place.")
            print("wrote {}".format(COPY))
    code = 0
    for real, (rel, data, numbers, deletable, what) in edits.items():
        known = tracked(project, real)
        empty = not data.strip(b"\xef\xbb\xbf \t\r\n")
        delete = empty and deletable and known is False
        try:
            if not dry_run:
                if delete:
                    os.unlink(real)
                else:
                    _replace(real, data)
        except OSError as exc:
            print("rules-copy: {} is in place, but the old line could not be taken out of {} "
                  "({}). Take line {} out by hand; until then {}."
                  .format(COPY, rel, exc, numbers[0], "the Mind loads from that line, not the "
                          "copy" if what == "Mind line" else "the rules can load from both"),
                  file=sys.stderr)
            code = 2
            continue
        print("{}{}: {}; {}".format(
            "would change " if dry_run else "", rel,
            "held only the {}, file deleted".format(what) if delete else
            "{} taken out (line {}){}".format(
                what, ", ".join(str(n) for n in numbers), "; the file is now empty" if empty
                else ""), TRACKED[known]))
    if dry_run:
        return code
    if code:
        # An old Mind line left in place still loads the Mind: the copy then goes without
        # its import, so the Mind does not load twice. Session start would do the same.
        with contextlib.suppress(OSError, ValueError, KeyError):
            if copy_state(project)[0] == "stale":
                _put(project)
        return code
    end, _, detail = copy_state(project)
    if end not in ("current", "newer"):
        print("rules-copy: the old lines are out, but {}".format(detail), file=sys.stderr)
        return 2
    return code


# ---------------------------------------------------------------- hand-commit hooks

def _hook_root():
    """The plugin folder a hand hook should name: the marketplace clone, which is updated
    in place, when it holds Soul; else this copy (skills/soul-init, the version-pin
    guard)."""
    m = CACHE_RE.match(ROOT)
    if m:
        clone = os.path.join(m.group(1), "marketplaces", m.group(2))
        if (os.path.isfile(os.path.join(clone, "operations", "CLAUDE.md"))
                and os.path.isfile(clone + GUARD_PATH)):
            return clone
    return ROOT


def _needs_repoint(guard):
    """True when the guard a hand hook names is gone, or is in an older version's folder
    of the plugin cache this copy runs from. Never a newer one: a session left open
    across an update starts again on compaction, and would point the hooks back at the
    folder about to be removed. Anything the shell would expand, and a relative path, is
    left alone: whether it works cannot be told from here. `~` is not expanded inside the
    hook's quotes, so a `~/` path never worked."""
    if re.search(r"[$`\\]", guard) or not guard.startswith(("/", "~/")):
        return False
    if not os.path.isfile(guard):
        return True
    theirs = guard[:-len(GUARD_PATH)]
    if not (CACHE_RE.match(theirs) and CACHE_RE.match(ROOT)) or os.path.realpath(
            os.path.dirname(theirs)) != os.path.realpath(os.path.dirname(ROOT)):
        return False
    try:
        return _version_key(os.path.basename(theirs)) < _version_key(os.path.basename(ROOT))
    except ValueError:  # a folder not named by a version: nothing says it is older
        return False


def repair_hand_hooks(project):
    """Repoint the `guard=` line of the hand-commit hooks /soul-init installed, when a
    plugin update took its target away (ADR 0002, decision 7). Only that path changes: a
    hook merged by hand with other lines keeps them. Returns a line for the user when a
    Soul hook that needs it could not be rewritten, else None: a project with no such
    hook never hears about hooks."""
    if not _load("hooks/pre-completion-verify.py")._is_soul_project(project):
        return None
    guard = _load("hooks/secret-guard.py")
    folder = guard.own_hooks_dir(project)
    common = vaultlib._git(project, "rev-parse", "--path-format=absolute", "--git-common-dir")
    # A hooks folder outside the git dir is shared between repos, or tracked by one.
    if not folder or not common or not guard._inside(folder, common):
        return None
    root = _hook_root()
    if re.search(r'["$`\\\r\n]', root):  # the path goes inside double quotes in a sh script
        return None
    failed = []
    for name in HOOKS:
        path = os.path.join(folder, name)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            data = _bytes(path)
        except OSError:  # unreadable: nothing says it is Soul's
            continue
        found = list(GUARD_RE.finditer(data))
        if HOOK_MARK not in data or len(found) != 1:
            continue
        if _needs_repoint(os.fsdecode(found[0].group(1))):
            a, b = found[0].span(1)
            try:
                _replace(path, data[:a] + os.fsencode(root + GUARD_PATH) + data[b:])
            except OSError as exc:
                failed.append("{} ({})".format(name, exc))
    if not failed:
        return None
    return ("Soul's hand-commit hooks could not be pointed at the updated plugin: {}. They "
            "say so themselves when they are not checking.".format(", ".join(failed)))


# ---------------------------------------------------------------- session start

def _refresh(project):
    """Bring the copy up to date; a line for the user when it cannot be, else None."""
    soul = chose_soul(project)
    if not soul and not os.path.lexists(copy_path(project)):
        return None
    st = None
    try:
        info = inspect(project)
        st = info["state"]
        if st == "stale" or (st == "missing" and soul):
            _put(project)
        elif st == "old-import" and _has_soul_copy(project):
            # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
            # The folder of a dead line came back, or a migrate was cut short. The copy is
            # not refreshed beside a live line, so this must not stay quiet. A cut-short
            # migrate leaves a copy that imports the Mind beside the old Mind line too.
            have = mind(project)
            twice = list(dict.fromkeys(
                ln["file"] for ln in old_mind_lines(project)
                if ln["read"] and ln["mind"] == have)) if have and _loads_mind(
                    project, have) else []
            return ("Soul's rules load twice in this project: from {} and from the old line in "
                    "{}.{} Run /soul-init to take the old line{} out.".format(COPY, " and ".join(
                        dict.fromkeys(ln["file"] for ln in old_lines(project) if ln["live"])),
                        " The project's Mind loads twice too: from {} and from the old line in {}."
                        .format(COPY, " and ".join(twice)) if twice else "",
                        "s" if twice else ""))
        elif st == "edited" or (soul and st in ("foreign", "unsafe")):
            return "Soul's rules: " + info["detail"]
    except Exception as exc:
        if soul or st == "stale":
            return ("Soul's rules: {} could not be written ({}), so the rules may be missing "
                    "or out of date in this project.".format(COPY, exc))
    return None


def session_start(data):
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else os.getcwd()
    project = vaultlib._session_project(cwd)
    if os.path.realpath(project) != os.path.realpath(cwd):
        # A project in a subfolder of its repo is known by its own record; in a worktree
        # without one, by the record the same folder has in the main checkout.
        main = vaultlib.main_project(cwd)
        if main and has_record(main):
            project = cwd
    if vaultlib.notes_only(project):  # an old copy is not refreshed there either
        # keep-notes refuses beside a copy, so the two together mean the `mode:` line came
        # later: by a pull, a hand edit or the AI. That switched the secret guard off, so it
        # is said (review, 2026-12-14). A project that only ever kept notes hears nothing.
        if not _has_soul_copy(project):
            return None
        return _say("Soul: {} says `mode: notes`, so Soul's checks and its secret guard are off "
                    "here, though its rules still load from {}. Run /soul-init to turn Soul "
                    "back on; if you only want notes, delete that rules file.".format(
                        vaultlib.settings_file(project), COPY))
    lines = [_refresh(project)]
    # Apart from the copy, whose line must go out whatever happens here. Without git there
    # is no Soul hook to speak of, so that is not said.
    with contextlib.suppress(Exception):
        lines.append(repair_hand_hooks(project))
    text = "\n".join(ln for ln in lines if ln)
    return _say(text) if text else None


def _say(text):
    return {"systemMessage": text, "hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": text}}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="the copy's state (no writes)")
    s.add_argument("project")
    s.add_argument("--json", action="store_true")
    w = sub.add_parser("write", help="write the copy when it is missing or stale")
    w.add_argument("project")
    g = sub.add_parser("migrate", help="replace the old rules line with the copy")
    g.add_argument("project")
    g.add_argument("--dry-run", action="store_true")
    sub.add_parser("session-start", help="SessionStart hook (reads the event on stdin)")
    args = ap.parse_args()

    if args.cmd == "session-start":
        try:
            raw = sys.stdin.read()
            out = session_start(json.loads(raw) if raw.strip() else {})
        except Exception:  # never hold up a session; _refresh reports its own failures
            out = None
        if out:
            print(json.dumps(out))
        return 0
    project = os.path.realpath(args.project)
    if not os.path.isdir(project):
        print("rules-copy: no project directory at {}".format(args.project), file=sys.stderr)
        return 2
    try:
        if vaultlib.notes_only(project):
            why = ("this project only keeps notes (`mode: notes` in .soul/settings.md), so "
                   "Soul's rules stay out of it. /soul-init sets up the rest.")
            if args.cmd == "status":
                print(json.dumps({"state": "notes", "version": None, "files": [], "dead": "",
                                  "detail": why}) if args.json else "notes: " + why)
                return 0
            print("nothing written \u2014 " + why)
            return 1
        if args.cmd == "migrate":
            return migrate(project, args.dry_run)
        before = state(project)
        if args.cmd == "write":
            write(project)
        info = inspect(project)
    except (OSError, ValueError, KeyError) as exc:
        print("rules-copy: {}".format(exc), file=sys.stderr)
        return 2
    if args.cmd == "status":
        print(json.dumps(info) if args.json else "{}: {}".format(
            info["state"], " ".join(x for x in (info["detail"], info["dead"]) if x)))
        return 0
    if info["state"] == "current" and before != "current":
        print("wrote {}".format(COPY))
    else:
        print("nothing written — {}: {}".format(info["state"], info["detail"]))
    if info["dead"]:
        print(info["dead"] + " `migrate` takes it out.")
    return 0 if info["state"] in ("current", "newer", "source-repo") else 1


if __name__ == "__main__":
    if sys.platform == "win32":
        import winutf8
        winutf8.ensure()
    sys.exit(main())
