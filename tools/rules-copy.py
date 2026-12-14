#!/usr/bin/env python3
"""Keep a project's copy of Soul's rules, `.claude/rules/soul.md`, current.

Claude Code loads that file by itself. Until 4.0.0 a line in CLAUDE.md pointed at
`operations/CLAUDE.md` in the plugin's install folder; a plugin update orphans that
folder and it is removed later, so the rules went stale and then stopped loading with
no warning (docs/adr/0002-rules-copy.md). The copy is one header line (the version, a
hash of the rest, where to put your own rules) and the exact text of
`operations/CLAUDE.md`. The hash is how a hand-edited copy is told from an old one:
an old one is replaced, an edited one never is.

  status <project> [--json]       one line: the state and what it means; never writes
  write <project>                 write the copy when it is missing or stale
                                  (/soul-init); exit 1 when the rules are not in place
                                  afterwards, saying why
  migrate <project> [--dry-run]   write the copy, check it, and only then take the old
                                  rules line out of CLAUDE.md (or wherever it is);
                                  exit 1 with nothing changed when the copy cannot be
                                  made current
  session-start                   SessionStart hook (reads the event on stdin): refresh
                                  the copy, and repoint the optional hand-commit git
                                  hooks when a plugin update moved the guard they name

States: source-repo · old-import · left · unsafe · missing · foreign · edited · stale ·
current · newer (see `inspect`). Exit 2: an error.
"""

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import vault as vaultlib  # noqa: E402  (tools/vault.py — session project, git, exclude)

COPY = ".claude/rules/soul.md"
# Files that may hold the old rules line; tools/init-status.py reads the same list.
# CLAUDE.local.md: the gitignored local file; a project going public keeps its wiring
# there (mining pass 3, SOUL-234; tools/dispatch.py already read it).
IMPORTERS = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "AGENTS.md", "CLAUDE.local.md")
RECORD = ("witness.md", "ideas.md", "init.md")  # under .soul/ only; see has_record
# hooks/pre-completion-verify.py scopes on a first line starting with HEADER_MARK; a
# change here must change it there (fence: tools/test_rules_copy.py).
HEADER_MARK = "<!-- Soul System rules, version "
HEADER = (HEADER_MARK + "{}, sha256 {}. Soul keeps this file current; a copy changed by "
          "hand is no longer updated. Put your own rules in CLAUDE.md. -->\n")
HEADER_RE = re.compile(re.escape(HEADER_MARK) + r"(\S+), sha256 ([0-9a-f]{64})\. .*-->\s*$")
# An `@` import as Claude Code reads one: at a line's start or after a space, up to the
# next space. A line holding nothing else is the one /soul-init wrote; only such a line
# is ever taken out.
IMPORT_RE = re.compile(r"(?:^|(?<=[\s﻿]))@((?:\\ |\S)+)")
ALONE_RE = re.compile(r"^﻿?\s*(?:[-*]\s+)?@(?:\\ |\S)+\s*$")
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


def copy_state(project):
    """(state, version, detail) of the copy alone, whatever else loads the rules."""
    why = _unsafe(project)
    if why:
        return "unsafe", None, why
    path = copy_path(project)
    version, rules = installed()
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
            "{} was changed by hand, so it no longer updates. Delete it and the next session "
            "brings the current rules back; your own rules go in CLAUDE.md.".format(COPY))
    have = m.group(1)
    if _version_key(have) > _version_key(version):
        return "newer", have, "{} is version {}, newer than the installed Soul ({}); kept.".format(
            COPY, have, version)
    if _version_key(have) == _version_key(version) and _digest(body) == _digest(rules):
        return "current", have, "{} holds the rules of version {}.".format(COPY, have)
    return "stale", have, "{} is version {}; the installed Soul is {}.".format(
        COPY, have, version)


def import_lines(data):
    """[(line index, the line holds nothing else)] for each line of an instruction file
    (bytes) that loads `operations/CLAUDE.md`."""
    out = []
    for n, raw in enumerate(data.splitlines()):
        line = raw.decode("utf-8", "replace")
        if any(("/" + t).endswith("/operations/CLAUDE.md") for t in IMPORT_RE.findall(line)):
            out.append((n, bool(ALONE_RE.match(line))))
    return out


def old_imports(project):
    """The instruction files that still load the rules by the old line, in order."""
    out = []
    for rel in IMPORTERS:
        with contextlib.suppress(OSError):
            if import_lines(_bytes(os.path.join(project, rel))):
                out.append(rel)
    return out


def _left(project):
    """True when the owner chose to keep Soul's rules out of this project."""
    try:
        text = _bytes(os.path.join(project, vaultlib.ANSWERS)).decode("utf-8", "replace")
    except OSError:
        return False
    for ln in text.splitlines():
        m = vaultlib.ANSWER_RE.match(ln)
        if m and m.group(1) == "import" and m.group(2):
            return m.group(2).strip() == "leave"
    return False


def is_source_repo(project):
    # The cheap look first: the full test loads the secret guard's module.
    return (os.path.isfile(os.path.join(project, "SYSTEM-VERSION.md"))
            and _load("hooks/secret-guard.py").is_source_repo(project))


def inspect(project):
    """{"state", "version", "detail", "files"}. The first that holds:

    source-repo  the Soul System itself: loads operations/CLAUDE.md directly, no copy
    old-import   an instruction file still loads operations/CLAUDE.md (`files`): a copy
                 beside it would load the rules twice, so nothing is written until
                 /soul-init runs `migrate`
    left         `.soul/init.md` records `import: leave`
    unsafe       a link in the way, or the home folder
    missing      no copy
    foreign      a soul.md Soul did not write
    edited       Soul's header, but the text no longer matches its hash
    newer        unedited, from a newer Soul than this one
    current      unedited, this version, these rules
    stale        unedited, anything else
    """
    if is_source_repo(project):
        return {"state": "source-repo", "version": None, "files": [], "detail":
                "the Soul System's own repo loads operations/CLAUDE.md directly; no copy."}
    files = old_imports(project)
    if files:
        return {"state": "old-import", "version": None, "files": files, "detail":
                "{} still load{} Soul's rules by the old line; {} replaces it.".format(
                    " and ".join(files), "s" if len(files) == 1 else "", COPY)}
    if _left(project):
        return {"state": "left", "version": None, "files": [], "detail":
                "you chose to leave Soul's rules out of this project (`/soul-init revisit "
                "import` puts them back)."}
    st, version, detail = copy_state(project)
    return {"state": st, "version": version, "files": [], "detail": detail}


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


def _put(project):
    """Write the installed rules over a missing or stale copy; callers check which."""
    version, rules = installed()
    path = copy_path(project)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Ignored before it appears, so git never lists it; and not before the write is known
    # to work, so a failed one leaves the exclude file alone too.
    _replace(path, HEADER.format(version, _digest(rules)).encode("utf-8") + rules,
             first=lambda: _ignore(project))


def write(project):
    """Write the copy when it is missing or stale; the state afterwards."""
    st = state(project)
    if st in ("missing", "stale"):
        _put(project)
        st = state(project)
    return st


# ---------------------------------------------------------------- the old line

def _tracked(project, path):
    try:
        return vaultlib._git(project, "ls-files", "--error-unmatch", "--",
                             os.path.relpath(path, project)) is not None
    except OSError:
        return False


def migrate(project, dry_run=False):
    """Replace the old rules line with the copy. The copy comes first and is read back,
    so there is no moment, and no failure, that leaves the project without rules."""
    def refuse(why):
        print("rules-copy: {} Nothing changed.".format(why), file=sys.stderr)
        return 1

    project = os.path.realpath(project)
    if is_source_repo(project):
        return refuse("this is the Soul System's own repo; it keeps its line.")
    files = old_imports(project)
    if not files:
        print("no file here loads Soul's rules by the old line")
        return 0
    if _left(project):
        return refuse("you chose to leave Soul's rules out of this project (`import: leave` "
                      "in .soul/init.md).")
    edits = {}  # real path -> (name, linked, new bytes, line numbers)
    for rel in files:
        real = os.path.realpath(os.path.join(project, rel))
        if not real.startswith(project + os.sep):
            return refuse("{} is a link to a file outside this project ({}); take the rules "
                          "line out of it by hand.".format(rel, real))
        if real in edits:  # CLAUDE.md is often a link to AGENTS.md: one file, one edit
            continue
        data = _bytes(real)
        found = import_lines(data)
        mixed = [n + 1 for n, alone in found if not alone]
        if mixed:
            return refuse("{} line {} loads the rules and holds other words too; take the "
                          "`@...operations/CLAUDE.md` part out by hand.".format(rel, mixed[0]))
        drop = {n for n, _ in found}
        kept = [ln for n, ln in enumerate(data.splitlines(keepends=True)) if n not in drop]
        bom = b"\xef\xbb\xbf" if 0 in drop and data.startswith(b"\xef\xbb\xbf") else b""
        linked = os.path.islink(os.path.join(project, rel))
        edits[real] = (rel, linked, bom + b"".join(kept), sorted(n + 1 for n in drop))
    st, _, detail = copy_state(project)
    if st not in ("missing", "stale", "current", "newer"):
        return refuse(detail)
    if st in ("missing", "stale"):
        if dry_run:
            print("would write {}".format(COPY))
        else:
            _put(project)
            st, _, detail = copy_state(project)
            if st != "current":
                return refuse("{} did not read back as written ({}).".format(COPY, detail))
            print("wrote {}".format(COPY))
    for real, (rel, linked, data, lines) in edits.items():
        tracked = _tracked(project, real)
        empty = not data.strip(b"\xef\xbb\xbf \t\r\n")
        delete = empty and not tracked and not linked
        if not dry_run:
            if delete:
                os.unlink(real)
            else:
                _replace(real, data)
        print("{}{}: {}; {}".format(
            "would change " if dry_run else "", rel,
            "held only the rules line, file deleted" if delete else
            "rules line taken out (line {}){}".format(
                ", ".join(str(n) for n in lines), "; the file is now empty" if empty else ""),
            "tracked by git, so it shows as a change to commit" if tracked
            else "not tracked by git"))
    return 0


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
    """True when the guard a hand hook names is gone, or is in another version's folder
    of the plugin cache this copy runs from. Anything the shell would expand, and a
    relative path, is left alone: whether it works cannot be told from here. `~` is not
    expanded inside the hook's quotes, so a `~/` path never worked."""
    if re.search(r"[$`\\]", guard) or not guard.startswith(("/", "~/")):
        return False
    if not os.path.isfile(guard):
        return True
    theirs = guard[:-len(GUARD_PATH)]
    return (bool(CACHE_RE.match(theirs) and CACHE_RE.match(ROOT))
            and os.path.realpath(os.path.dirname(theirs)) == os.path.realpath(
                os.path.dirname(ROOT))
            and os.path.basename(theirs) != os.path.basename(ROOT))


def repair_hand_hooks(project):
    """Repoint the `guard=` line of the hand-commit hooks /soul-init installed, when a
    plugin update took its target away (ADR 0002, decision 7). Only that path changes: a
    hook merged by hand with other lines keeps them. Returns the hooks it changed."""
    if not _load("hooks/pre-completion-verify.py")._is_soul_project(project):
        return []
    guard = _load("hooks/secret-guard.py")
    folder = guard.own_hooks_dir(project)
    common = vaultlib._git(project, "rev-parse", "--path-format=absolute", "--git-common-dir")
    # A hooks folder outside the git dir is shared between repos, or tracked by one.
    if not folder or not common or not guard._inside(folder, common):
        return []
    root = _hook_root()
    if re.search(r'["$`\\\r\n]', root):  # the path goes inside double quotes in a sh script
        return []
    changed = []
    for name in HOOKS:
        path = os.path.join(folder, name)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        data = _bytes(path)
        found = list(GUARD_RE.finditer(data))
        if HOOK_MARK not in data or len(found) != 1:
            continue
        if _needs_repoint(os.fsdecode(found[0].group(1))):
            a, b = found[0].span(1)
            _replace(path, data[:a] + os.fsencode(root + GUARD_PATH) + data[b:])
            changed.append(name)
    return changed


# ---------------------------------------------------------------- session start

def has_record(project):
    """A Soul record under `.soul/`. Never a `witness.md` at the root: that is an ordinary
    file name in other people's projects, and Soul writes nothing into a project that did
    not choose it."""
    return any(os.path.isfile(os.path.join(project, ".soul", n)) for n in RECORD)


def _refresh(project):
    """Bring the copy up to date; a line for the user when it cannot be, else None."""
    soul = has_record(project)
    if not soul and not os.path.lexists(copy_path(project)):
        return None
    st = None
    try:
        info = inspect(project)
        st = info["state"]
        if st == "stale" or (st == "missing" and soul):
            _put(project)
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
    lines = [_refresh(project)]
    try:
        repair_hand_hooks(project)
    except Exception as exc:  # apart from the copy: one failing must not stop the other
        lines.append("Soul could not repoint this repo's hand-commit hooks ({}); they say "
                     "themselves when they are not checking.".format(exc))
    text = "\n".join(ln for ln in lines if ln)
    if not text:
        return None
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
        print(json.dumps(info) if args.json else "{}: {}".format(info["state"], info["detail"]))
        return 0
    if info["state"] == "current" and before != "current":
        print("wrote {}".format(COPY))
    else:
        print("nothing written — {}: {}".format(info["state"], info["detail"]))
    return 0 if info["state"] in ("current", "newer", "source-repo") else 1


if __name__ == "__main__":
    sys.exit(main())
