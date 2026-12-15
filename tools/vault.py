#!/usr/bin/env python3
"""Keep a project's Soul record in the machine's vault, reached by a `.soul` link.

A vault is one private git repo of Obsidian folders, one folder per project:
`projects/<key>/project.md` (tags, remote) and `projects/<key>/soul/` (the record).
The project's `.soul` becomes a link to that `soul/` folder, so the completion gate,
the Mind import and every skill keep finding `.soul/` where they always did
(SOUL-I079; decision: docs/adr/0001-soul-vault.md). /soul-init drives this helper;
the helper does the mechanical parts.

  init <dir> [--name N] [--register]     scaffold a vault (never overwrites) and, when
                                         the folder is in no git repo, make it one with
                                         the scaffold as its first commit; --register
                                         names it in this machine's vault file
  where                                  the vault this machine's file names (exit 1:
                                         none named; 3: named but not there yet)
  link <project> --key K [--tags a,b]    move the record into the vault and link it,
       [--vault DIR] [--label L]          or re-link a record the vault already holds
       [--dry-run] [--sidecar]            (a new machine after cloning the vault);
       [--also PATH ...]                  --also moves named private paths with it, into
                                         soul/<same path>, copy-compare-delete (exit 5:
                                         linked, but a named path was not moved)
  index [<vault>]                        rewrite the vault's index.md from projects/*/project.md
  check <project> [--json]               linked / broken / two copies / not linked;
                                         exit 1 if broken or two copies
  sync <project> [-m MSG]                commit only projects/<key>/ (the key from the
                                         .soul link), merge the server's commits when git
                                         can do it cleanly, and push, under a lock in the
                                         vault's .git/ (exit 2: committed, NOT PUSHED — a
                                         conflict or a file in use; 4: the lock is held)
  session-start                          SessionStart hook: one short line, or nothing
                                         (judged at the git top level when the cwd
                                         has no .soul of its own); one more line when
                                         .soul/settings.md names a lead repo (`lead:`)

--sidecar moves only the private .soul/ folder (handoff, private-names list, runs); the
record (witness.md, ideas.md, mind.md, upstream.md) stays at the project root, tracked —
for a project whose record is itself public, as Soul-System's is (SOUL-223). The move
records `sidecar: true` in the vault's projects/<key>/project.md, so a fresh clone of a
sidecar project re-links without the flag, and `check` reads the layout from there.
A sidecar's stores are compared one by one: a store kept only in the vault folder (an
upstream.md the root ignores) is one copy; the same store in both places is TWO COPIES.

A real .soul/ holding only the completion gate's events.jsonl (or nothing) is not a
second record: the gate writes that log by itself in a fresh clone before anyone
re-links it. `check` reads it as not linked, and `link` merges the log into the
vault's (copy, or append the missing lines), checks every line arrived, and only then
removes the local folder and links. Anything else in .soul/ is still TWO COPIES.

`sync` is how a skill commits the vault: only the project's own folder, under a lock
file in the vault's .git/, so sessions sharing the one vault working tree neither commit
each other's edits nor run git over each other. When the server has moved it merges
the server's commits only when that is clean and touches no file in use here; otherwise
it stops and says so (see `sync`).
KNOWN LIMIT: git run by hand in the vault does not take the lock.

One default vault per machine: the machine file ($XDG_CONFIG_HOME or ~/.config, then
soul/vault) holds one line, the vault `link` uses when no --vault is given. A project
may link to any vault; its `.soul` link is the record of which, and check, sync and
session-start follow the link. No label is needed or refused (the owner, 2026-11-13,
SOUL-I092: "we ask if they want a vault and which. they specify or take the default.
that's it"); a given `--label` is still written, for older callers. Tags are written
in Obsidian's own form, a `tags:` list ("i don't want our own style if we can help
it"); an old `contributes:` line is still read.

What the link test (2026-10-22, I079 LINK TEST) made non-negotiable, each kept below:
- On WSL with the project on a Windows drive the link is a junction (`mklink /J`):
  Windows tools cannot follow a WSL-made symlink. WSL sees a junction as a symlink
  whose target reads back as the /mnt path, and unlink removes only the link.
  So the vault must be on a Windows drive too. On native Windows the link is a
  junction as well: it needs no privilege, where a symlink needs Developer Mode
  (measured 2026-12-14). Windows Python does not call a junction a link
  (os.path.islink is False, and os.walk goes into it), so every link test here goes
  through `is_link` and every read of a target through `link_target`.
- Claude Code refuses writes through the link until the vault is listed in
  `.claude/settings.local.json` `permissions.additionalDirectories`.
- A broken link turns the gate off and git stays quiet, so `check` and the
  session-start line say it out loud.
- Copy, compare every file's hash, link, compare again through the link; only then
  is the old folder removed. Nothing is deleted before a compare passes.
"""

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import time
import unicodedata

_HERE = os.path.dirname(os.path.abspath(__file__))

LABELS = ("public", "private", "confidential", "restricted")
ROOT_STORES = ("witness.md", "ideas.md", "mind.md", "upstream.md")
# Files that may import the Mind; a root-layout move rewrites `@mind.md` in them.
IMPORTERS = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "AGENTS.md",
             "AGENTS.override.md", "CLAUDE.local.md")
CASELESS_HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class VaultError(Exception):
    pass


# Copied verbatim into tools/layout-cleanup.py and tools/migrate.py, which must run as
# a lone copy and cannot import this file; tools/test_junction.py fails if they differ.
def is_link(path):
    """True for a symlink or a Windows directory junction. On native Windows
    os.path.islink is False for a junction and os.walk goes into one: a walk that
    deleted files deleted the vault's files through it (measured 2026-12-14)."""
    if os.path.islink(path):
        return True
    try:
        tag = getattr(os.lstat(path), "st_reparse_tag", 0)
    except (OSError, ValueError):
        return False
    return tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)


def link_target(path):
    r"""os.readlink without the \\?\ prefix Windows puts on a junction's target."""
    target = os.readlink(path)
    if target.startswith("\\\\?\\UNC\\"):
        return "\\\\" + target[8:]
    if target.startswith("\\\\?\\"):
        return target[4:]
    return target


class VaultLocked(VaultError):
    """Another sync holds the vault's lock (exit 4)."""


# ---------------------------------------------------------------- machine file

def machine_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "soul", "vault")


def registered_vault():
    """The vault folder this machine's file names, or None when there is no file."""
    try:
        with open(machine_file(), encoding="utf-8") as f:
            line = f.readline().strip()
    except OSError:
        return None
    return os.path.expanduser(line) if line else None


def is_vault(path):
    return os.path.isfile(os.path.join(path, "vault.md"))


# ---------------------------------------------------------------- init

VAULT_MD = """# Soul vault — {name}

One private git repo; one folder per project: `projects/<key>/project.md` (tags,
remote) and `projects/<key>/soul/` (that project's Soul record, which the project
reaches through its `.soul` link). Tags are Obsidian's `tags:` list.

The vault counts as kept only once it is pushed.
"""

GITIGNORE = """# Obsidian per-machine state
.obsidian/workspace*
.obsidian/cache
# Never pushed with the vault: the runtime event log. Each project's
# private-names.txt IS kept (the owner's call, 2026-10-22): it is what arms the
# secret guard on the next machine. A list can hold names no record mentions
# (a work email) — those enter the vault's history.
projects/*/soul/events.jsonl
"""

INDEX_MD = """# Projects

(Generated — not written by hand.) No projects yet.
"""


def init(path, name=None, register=False):
    # Imported here, not at the top: the SessionStart hook runs `vault.py session-start`, which
    # must never depend on eol.py loading. eol.py sits beside this file; a caller that
    # loads this module from elsewhere does not have tools/ on the path.
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    from eol import RULES as EOL_RULES  # the vault's .gitattributes
    path = os.path.abspath(os.path.expanduser(path))
    # Refused before anything is written: it once scaffolded the folder first.
    current = registered_vault() if register else None
    if current and os.path.realpath(current) != os.path.realpath(path):
        raise VaultError("this machine already names a default vault ({}) — one default "
                         "vault per machine; a project can still link to this one with "
                         "`link --vault`. Edit {} by hand to change the default; nothing "
                         "written".format(current, machine_file()))
    os.makedirs(os.path.join(path, "projects"), exist_ok=True)
    made = []
    for rel, text in (("vault.md", VAULT_MD.format(name=name or os.path.basename(path))),
                      (".gitignore", GITIGNORE), ("index.md", INDEX_MD),
                      (".gitattributes", EOL_RULES),
                      (os.path.join("projects", ".gitkeep"), "")):
        p = os.path.join(path, rel)
        if not os.path.exists(p):
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            made.append(rel)
    print("vault at {}: {}".format(path, "created " + ", ".join(made) if made
                                   else "already scaffolded, nothing written"))
    _init_git(path, made)
    if register:
        if not current:
            os.makedirs(os.path.dirname(machine_file()), exist_ok=True)
            with open(machine_file(), "w", encoding="utf-8") as f:
                f.write(path + "\n")
        print("registered in {}".format(machine_file()))
    return 0


SCAFFOLD = ("vault.md", ".gitignore", "index.md", ".gitattributes", "projects/.gitkeep")


def _init_git(path, made=()):
    """Make a new vault a git repo, the scaffold its first commit: `sync` needs a repo of
    its own, and a vault made by init alone could not be synced until someone ran git by
    hand (v3.13.0, SOUL-I092). Only the scaffold is committed, never other files already
    in the folder. A folder that is already its own repo is never re-initialised or
    committed in (when scaffold files were added there, one line says they are not
    committed); one inside another repo's work tree is left as it is (sync refuses it,
    so it is said here). Each outcome is one line; none is an error."""
    try:
        top = subprocess.run(["git", "-C", path, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
    except OSError:
        print("git was not found — the vault is not a git repo yet, so it cannot be synced")
        return
    if top.returncode == 0:
        if os.path.realpath(top.stdout.strip()) != os.path.realpath(path):
            print("note: {} is inside another git repo ({}) — a vault inside another repo "
                  "cannot be synced; make it a folder outside any repo".format(
                      path, top.stdout.strip()))
        elif made:
            print("note: {} is already a git repo — the scaffold files added ({}) were not "
                  "committed; commit them there when you are ready".format(
                      path, ", ".join(made)))
        return
    r = _vault_git(path, "init", "-q", "-b", "main")
    if r.returncode != 0:
        print("git init failed ({}) — the vault is not a git repo yet, so it cannot be "
              "synced".format((r.stdout + r.stderr).strip()))
        return
    r = _vault_git(path, "add", "--", *SCAFFOLD)
    if r.returncode != 0:  # e.g. a .gitignore already here ignores a scaffold file
        print("made it a git repo on branch main, but there is no first commit yet: git "
              "add failed ({}) — commit the scaffold by hand".format(
                  " ".join((r.stdout + r.stderr).split())[:200]))
        return
    r = _vault_git(path, "commit", "-q", "-m", "vault: scaffold (vault.py init)")
    if r.returncode != 0:
        print("made it a git repo on branch main, but there is no first commit yet: git "
              "commit failed ({}) — set git's user.name and user.email, then commit the "
              "scaffold by hand".format(" ".join((r.stdout + r.stderr).split())[:200]))
        return
    print("made it a git repo on branch main, the scaffold its first commit (no remote "
          "yet: sync says NOT PUSHED until one is set)")


# ---------------------------------------------------------------- helpers

def _git(project, *args):
    r = subprocess.run(["git", "-C", project, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _remote(project):
    return _git(project, "remote", "get-url", "origin")


def _norm_remote(url):
    """host/path, so an SSH clone and an HTTPS clone of one repo match."""
    url = (url or "").strip().rstrip("/")
    url = url[:-4] if url.endswith(".git") else url
    m = re.match(r"^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)[:/](.+)$", url)
    if not m:
        return url
    host, path = m.group(1).lower(), m.group(2)
    if host in CASELESS_HOSTS:  # Me/Alpha and me/alpha are one repo there
        path = path.lower()
    return host + "/" + path


LIST_KEYS = ("tags", "contributes")


def _frontmatter(path):
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeError):
        return {}
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out, last = {}, None
    for line in (m.group(1).splitlines() if m else []):
        # A YAML list under an empty `tags:` (Obsidian's form) or `contributes:` reads as
        # a Python list; every other value stays the string after the colon. A list
        # under any other key (a hand-edited `remote:`) is not read: callers expect a
        # string there, and one once crashed check, index and status (review, v3.13.0).
        item = re.match(r"^\s*-\s+(.*)$", line)
        if item and last is not None and (out[last] == "" or isinstance(out[last], list)):
            if last in LIST_KEYS:
                out[last] = (out[last] or []) + [item.group(1).strip().strip("\"'")]
            continue
        k, sep, v = line.partition(":")
        if sep:
            last = k.strip()
            out[last] = v.strip()
    return out


def vault_match(project, vault):
    """The key of the vault project that is this project: the same remote, or — only
    when NEITHER side has a remote — the same folder name. A remote on one side only
    never matches, so a same-named project never reads as another's record."""
    projects = os.path.join(vault, "projects")
    if not os.path.isdir(projects):
        return None
    remote = _norm_remote(_remote(project))
    by_name = None
    for key in sorted(os.listdir(projects)):
        theirs = _norm_remote(_frontmatter(os.path.join(projects, key, "project.md")).get("remote"))
        if remote or theirs:
            if theirs == remote:
                return key
        elif key == os.path.basename(project):
            by_name = key
    return by_name


def _remote_clash(project, home):
    """The vault project's remote when it is a different repo from this one, else None."""
    mine = _norm_remote(_remote(project))
    theirs = _norm_remote(_frontmatter(os.path.join(home, "project.md")).get("remote"))
    return theirs if mine and theirs and mine != theirs else None


def _has_local(project):
    """A record held in the project itself: a real .soul/ folder or a root store."""
    return _real_soul(project) or _holds_record(project)


def _real_soul(project):
    soul = os.path.join(project, ".soul")
    return os.path.isdir(soul) and not is_link(soul)


EVENT_LOG = "events.jsonl"


def _only_event_log(project):
    """True when the project's real .soul/ holds nothing but the completion gate's
    events.jsonl, or nothing at all. The gate writes that log on its own, so a fresh
    clone not yet re-linked grows one before /soul-init runs; it is no second record,
    and reading it as one made check say TWO COPIES and link refuse (v3.6.3)."""
    soul = os.path.join(project, ".soul")
    if not _real_soul(project):
        return False
    try:
        names = os.listdir(soul)
    except OSError:
        return False
    log = os.path.join(soul, EVENT_LOG)
    return all(n == EVENT_LOG for n in names) and (
        not names or (os.path.isfile(log) and not os.path.islink(log)))


def _second_record(project):
    """A real .soul/ that is a record of its own, not just the gate's event log."""
    return _real_soul(project) and not _only_event_log(project)


def _lines(path):
    """The non-blank lines of a file as bytes, in order, without their newline."""
    with open(path, "rb") as f:
        return [ln for ln in f.read().split(b"\n") if ln.strip()]


def _merge_event_log(local, theirs):
    """Fold the local gate log into the vault's: copy it whole when the vault has none,
    else append the local lines it lacks, in order. Raises unless every local line is
    in the vault's file afterwards — the local log is removed only after this passes."""
    if not os.path.exists(theirs):
        shutil.copyfile(local, theirs)
        if _file_hash(local) != _file_hash(theirs):
            raise VaultError("the event log copied into the vault did not match — "
                             ".soul/ untouched")
        return
    have = set(_lines(theirs))
    new = [ln for ln in _lines(local) if ln not in have]
    if new:
        with open(theirs, "rb") as f:
            text = f.read()
        with open(theirs, "ab") as f:
            f.write((b"" if not text or text.endswith(b"\n") else b"\n")
                    + b"".join(ln + b"\n" for ln in new))
    missing = set(_lines(local)) - set(_lines(theirs))
    if missing:
        raise VaultError("{} event-log line(s) did not reach {} — .soul/ untouched"
                         .format(len(missing), theirs))


def _held_records(path):
    """The record stores (witness.md, ideas.md, ...) that sit directly in `path`."""
    return [n for n in ROOT_STORES if os.path.isfile(os.path.join(path, n))]


def _holds_record(path):
    return bool(_held_records(path))


def _sidecar_clash(project, target):
    """The stores held both at a sidecar project's root and in its vault folder, compared
    store by store. A store kept only in the vault is one copy, not two: SITE-WATCH keeps
    upstream.md there (gitignored at the root) and check said TWO COPIES at every session
    start (v3.20.0)."""
    return sorted(set(_held_records(project)) & set(_held_records(target)))


def _is_sidecar(home):
    """True when the vault project at `home` was linked with --sidecar (its project.md
    says `sidecar: true`): the record stays at the project root, only .soul/ is here.
    Recorded, never inferred from what soul/ holds — a vault copy that lost its stores
    must still read as a second record beside a root one."""
    return _frontmatter(os.path.join(home, "project.md")).get("sidecar", "").lower() == "true"


def _mark_sidecar(pm):
    """Add `sidecar: true` inside an existing project.md's frontmatter; True if it is
    there afterwards."""
    if _frontmatter(pm).get("sidecar", "").lower() == "true":
        return True
    try:
        text = open(pm, encoding="utf-8").read()
    except (OSError, UnicodeError):
        return False
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return False
    with open(pm, "w", encoding="utf-8") as f:
        f.write(text[:m.end(1)] + "\nsidecar: true" + text[m.end(1):])
    return True


def _tree_hashes(root):
    """{relative path: sha256 or 'link:<target>'} for everything under root."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            p = os.path.join(dirpath, name)
            rel = os.path.relpath(p, root)
            if is_link(p):
                out[rel] = "link:" + link_target(p)
            elif os.path.isfile(p):
                out[rel] = _file_hash(p)
        # A junction is hashed as a link, never walked into (os.walk would on Windows).
        dirnames[:] = [d for d in dirnames if not is_link(os.path.join(dirpath, d))]
    return out


def _file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_wsl():
    if os.environ.get("SOUL_VAULT_FORCE_WSL") is not None:  # tests only
        return os.environ["SOUL_VAULT_FORCE_WSL"] == "1"
    try:
        return "microsoft" in open("/proc/version").read().lower()
    except OSError:
        return False


def _on_windows_drive(path):
    return re.match(r"^/mnt/[a-z]/", os.path.realpath(path) + "/") is not None


def link_kind(project, vault):
    """'junction' or 'symlink'; raises when Windows tools could not reach the vault.
    Native Windows takes a junction: a symlink there needs Developer Mode (WinError
    1314), a junction no privilege at all (measured 2026-12-14)."""
    if os.name == "nt":
        return "junction"
    if _is_wsl() and _on_windows_drive(project):
        if not _on_windows_drive(vault):
            raise VaultError("the project is on a Windows drive but the vault ({}) is not — "
                             "Windows tools could not follow the link; put the vault on a "
                             "Windows drive (e.g. under /mnt/d)".format(vault))
        return "junction"
    return "symlink"


def _make_link(kind, link, target):
    if kind == "symlink":  # never on native Windows: link_kind gives it a junction
        os.symlink(target, link)
        return
    if os.name == "nt":  # native paths already
        # One command string, both paths quoted: Python quotes an argv element only for a
        # space or tab, so `D:\R&D\vault` reached cmd bare and cmd split the line at `&`
        # (a junction to `D:\R`). A `"` cannot occur in a Windows path, and the line
        # after /c starts with mklink, so cmd's outer-quote stripping does not apply.
        r = subprocess.run('cmd.exe /c mklink /J "{}" "{}"'.format(link, target),
                           capture_output=True, text=True, errors="replace",
                           cwd=os.path.dirname(link))
        if r.returncode != 0 or not is_link(link):
            raise VaultError("Windows could not make the link to the vault (mklink /J: {}). "
                             "If the vault is on a network drive, move it to a local drive: "
                             "a junction cannot point there".format((r.stdout + r.stderr).strip()))
        return
    win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True,
                                   text=True, check=True).stdout.strip()
    r = subprocess.run(["cmd.exe", "/c", "mklink", "/J", win(link), win(target)],
                       capture_output=True, text=True, cwd=os.path.dirname(link))
    if r.returncode != 0 or not is_link(link):
        raise VaultError("mklink /J failed: " + (r.stdout + r.stderr).strip())


def _add_exclude(project, line):
    """Append `line` to .git/info/exclude unless present. False when not a git repo."""
    path = _git(project, "rev-parse", "--git-path", "info/exclude")
    if not path:
        return False
    path = os.path.join(project, path) if not os.path.isabs(path) else path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # As bytes: git takes any bytes here, so a pattern in another encoding is no reason to
    # fail (a Latin-1 one stopped Soul's rules copy: review, 2026-12-14).
    text, new = b"", os.fsencode(line)
    if os.path.exists(path):
        with open(path, "rb") as f:
            text = f.read()
    if new not in text.splitlines():
        with open(path, "ab") as f:
            f.write((b"" if not text or text.endswith(b"\n") else b"\n") + new + b"\n")
    return True


def _drop_exclude(project, line):
    """Take `line` out of .git/info/exclude; True when it was there."""
    path = _git(project, "rev-parse", "--git-path", "info/exclude")
    path = path and os.path.join(project, path)
    if not path or not os.path.isfile(path):
        return False
    with open(path, "rb") as f:
        lines = f.read().splitlines(keepends=True)
    kept = [ln for ln in lines if ln.rstrip(b"\r\n") != os.fsencode(line)]
    if len(kept) == len(lines):
        return False
    with open(path, "wb") as f:
        f.write(b"".join(kept))
    return True


def _read_settings(project):
    """The project's .claude/settings.local.json, or {}; raises on invalid JSON."""
    path = os.path.join(project, ".claude", "settings.local.json")
    if not os.path.exists(path):
        return {}
    try:
        data = json.load(open(path, encoding="utf-8"))
    except ValueError as exc:
        raise VaultError("{} is not valid JSON ({}) — fix it by hand first; nothing "
                         "changed".format(path, exc))
    perms = data.get("permissions", {}) if isinstance(data, dict) else None
    if not isinstance(perms, dict) or not isinstance(
            perms.get("additionalDirectories", []), list):
        raise VaultError("{} is not shaped as Claude Code settings (an object, with "
                         "permissions an object and additionalDirectories a list) — fix it "
                         "by hand first; nothing changed".format(path))
    return data


def _allow_dir(project, vault, data):
    """Merge the vault into .claude/settings.local.json additionalDirectories."""
    dirs = data.setdefault("permissions", {}).setdefault("additionalDirectories", [])
    if vault in dirs:
        return False
    dirs.append(vault)
    path = os.path.join(project, ".claude", "settings.local.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return True


# Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
# `@mind.md`, `@./mind.md`, `@../mind.md`, `- @mind.md`, with or without a trailing note.
# Since 4.0.0 Soul's rules copy imports the Mind and Soul writes no such line; an older
# project keeps its line until /soul-init moves it, so a move still repoints it. The copy
# (`@../../mind.md`) is not rewritten here: once mind.md has moved, the unedited copy is
# stale and the next session start rewrites it to `@../../.soul/mind.md`
# (tools/rules-copy.py; tools/test_rules_copy.py "the Mind moved into .soul/").
MIND_IMPORT = re.compile(r"(?m)^([ \t]*(?:-[ \t]+)?)@((?:\.{1,2}/)*)mind\.md(?=\s|$)")


def _move_root_stores(project, soul, dry_run):
    """Root layout → .soul/: move the stores and repoint `@mind.md` imports.
    Returns (moved, rewritten files, files that still name mind.md — check by hand)."""
    moved = [n for n in ROOT_STORES if os.path.isfile(os.path.join(project, n))]
    clash = [n for n in moved if os.path.lexists(os.path.join(soul, n))]
    if clash:
        raise VaultError("both {0} and .soul/{0} exist — which is the record is the "
                         "owner's call; nothing moved".format(clash[0]))
    rewrites, unsure = [], []
    for rel in (IMPORTERS if "mind.md" in moved else ()):
        p = os.path.join(project, rel)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", newline="") as f:  # keep CRLF files CRLF
            text = f.read()
        new = MIND_IMPORT.sub(r"\1@\2.soul/mind.md", text)
        if new != text:
            rewrites.append((p, new))
        if re.search(r"(?<!\.soul/)\bmind\.md", new):
            unsure.append(p)
    if not dry_run:
        os.makedirs(soul, exist_ok=True)
        for n in moved:
            os.rename(os.path.join(project, n), os.path.join(soul, n))
        for p, new in rewrites:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new)
    return moved, [p for p, _ in rewrites], unsure


PARK = ".vault-moving"
# Instruction files stay with the project: moving one out would unwire it.
ALSO_REFUSED = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", ".claude")


def _also_paths(project, paths, keeps_root=False):
    """Validate `--also` paths before anything changes: inside the project, not in or
    holding a .git, not an instruction file, not part of the record, present, no link on
    the way or inside, every file readable (hashed here), none inside another. Returns
    them relative. An unreadable file once failed the move after the record had moved,
    leaving a link with no project.md and no exclude (review case G)."""
    out = []
    for raw in paths:
        full = os.path.normpath(raw if os.path.isabs(raw) else os.path.join(project, raw))
        rel = os.path.relpath(full, project)
        parts = rel.split(os.sep)
        no = lambda why: VaultError("--also {}: {} — nothing changed".format(raw, why))
        if rel == "." or parts[0] == "..":
            raise no("outside the project")
        if ".git" in parts:
            raise no("inside .git")
        if parts[0] in ALSO_REFUSED:
            raise no("an instruction file, which stays with the project")
        if parts[0] == ".soul":
            raise no("part of the record, which moves anyway")
        if rel in ROOT_STORES:
            raise no("a record store, which a sidecar keeps at the project root" if keeps_root
                     else "part of the record, which moves anyway")
        parent = os.path.dirname(full)
        if os.path.realpath(parent) != parent:
            raise no("reached through a link")
        if not os.path.lexists(full):
            raise no("no such file or folder")
        if is_link(full):
            raise no("a link")
        if os.path.lexists(full + PARK):
            raise no("{} is left from an interrupted move — compare and remove it by hand"
                     .format(rel + PARK))
        for dirpath, dirnames, filenames in os.walk(full):
            for n in dirnames + filenames:
                if n == ".git":
                    raise no("holds a nested .git ({})".format(
                        os.path.relpath(os.path.join(dirpath, n), project)))
                if is_link(os.path.join(dirpath, n)):
                    raise no("holds a link ({})".format(
                        os.path.relpath(os.path.join(dirpath, n), project)))
        try:
            _path_hashes(full)
        except OSError as exc:
            raise no("cannot be read ({})".format(exc))
        out.append(rel)
    for a in out:
        for b in out:
            if a != b and (b + os.sep).startswith(a + os.sep):
                raise VaultError("--also {} is inside --also {} — name one — nothing changed"
                                 .format(b, a))
    return sorted(set(out))


def _path_hashes(path):
    """{relative path: hash} for a file, a link or a folder (a file's key is '')."""
    if is_link(path):
        return {"": "link:" + link_target(path)}
    if os.path.isfile(path):
        return {"": _file_hash(path)}
    return _tree_hashes(path)


def _remove(path):
    if os.path.isdir(path) and not is_link(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.remove(path)


def _move_also(project, target, extras):
    """Each extra path, as the record moves: set the original aside (renamed to
    <path>.vault-moving), copy it to the vault's soul/<same path>, compare every hash
    there and again through the .soul link, and only then remove the set-aside copy. A
    failure removes the copy and renames the original back. Something written at the
    original path meanwhile is never overwritten or removed: the set-aside original is
    kept beside it and the path is reported as not moved (fresh-context review, cases
    Wok/Wfail). Returns the paths NOT moved, each with its reason."""
    _add_exclude(project, "*" + PARK)  # a set-aside copy must never be committable
    failed = []
    for rel in extras:
        src, dst = os.path.join(project, rel), os.path.join(target, rel)
        parked = src + PARK
        kept = ("a new {0} was written at the original path while it moved — kept; the "
                "original is set aside at {1} — compare them and remove one by hand"
                .format(rel, rel + PARK))
        try:
            os.rename(src, parked)
        except OSError as exc:
            failed.append((rel, "could not set it aside ({})".format(exc)))
            continue
        try:
            before = _path_hashes(parked)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isdir(parked):
                shutil.copytree(parked, dst, symlinks=True)
            else:
                shutil.copy2(parked, dst)
            if (_path_hashes(dst) != before
                    or _path_hashes(os.path.join(project, ".soul", rel)) != before):
                raise VaultError("the copy in the vault did not match")
        except (OSError, VaultError) as exc:
            try:
                _remove(dst)
            except OSError:
                pass
            if os.path.lexists(src):
                failed.append((rel, "{}; the copy removed; {}".format(exc, kept)))
            else:
                os.rename(parked, src)
                failed.append((rel, "{} — the copy removed, the original back in place"
                               .format(exc)))
            continue
        if os.path.lexists(src):
            failed.append((rel, "copied to the vault, but {}".format(kept)))
            continue
        try:
            _remove(parked)
        except OSError as exc:
            print("{} moved and compared, but the set-aside copy {} could not be removed "
                  "({}) — delete it by hand; git ignores it".format(rel, rel + PARK, exc))
            continue
        print("moved {} → {} ({} file(s); both compares passed)".format(rel, dst, len(before)))
    return failed


ALSO_PARTIAL_EXIT = 5


# ---------------------------------------------------------------- link

# YAML reads these bare words as booleans or null, not text: a tag spelled so is
# written in double quotes (any case; `~` cannot pass tag_list, listed for completeness).
YAML_WORDS = ("true", "false", "null", "yes", "no", "on", "off", "~")


def _tag_char(ch):
    """Letters of any script (with their combining marks), digits, `_`, `-`, `/`."""
    return ch.isalnum() or ch in "_-/" or unicodedata.category(ch).startswith("M")


def tag_list(tags):
    """Typed tags in Obsidian's form: a leading `#` dropped, inner spaces made hyphens.
    Raises on a tag Obsidian would not take (obsidian.md/help/tags, checked 2026-11-13):
    empty, digits only, or any character but letters, digits, `_`, `-` and `/` — such a
    character (`*star`, `[open`) once wrote front matter a YAML reader rejects whole
    (review of v3.13.0). Blank items (a trailing comma) are skipped."""
    out = []
    for raw in tags:
        if not raw.strip():
            continue
        t = re.sub(r"\s+", "-", raw.strip().lstrip("#").strip())
        if not t or t.isdigit() or not all(_tag_char(ch) for ch in t):
            raise VaultError("tag {!r}: Obsidian takes only letters, digits, '_', '-' and "
                             "'/' (a slash nests; spaces become hyphens), with at least one "
                             "character that is not a number — nothing changed"
                             .format(raw.strip()))
        out.append(t)
    return out


def _tag_yaml(tag):
    return '"{}"'.format(tag) if tag.lower() in YAML_WORDS else tag


JUNCTION_HISTORY_WARNING = (
    "WARNING: this project's git history holds old copies of the record. On Windows, Git "
    "for Windows can write those old copies into the vault, or delete files there, when it "
    "goes back to an old version or undoes changes (checkout, stash, reset, restore). Here, "
    "use git from WSL, or sync the vault first (`/soul-handoff`) — anything synced can be "
    "restored from the vault.")


def link(project, key, label=None, tags=(), vault=None, dry_run=False, sidecar=False,
         also=()):
    project = os.path.realpath(project)
    # No label is needed and none is refused: the vault a project links to is the
    # project's choice, and its .soul link records which (SOUL-I092). A given label is
    # still written, for older callers.
    if label is not None and label not in LABELS:
        raise VaultError("unknown label {!r} — one of {}".format(label, ", ".join(LABELS)))
    tags = tag_list(tags)
    if not KEY_RE.match(key or ""):
        raise VaultError("key {!r}: letters, digits, '.', '_', '-' only".format(key))
    vault = vault or registered_vault()
    if not vault:
        raise VaultError("no vault named on this machine ({}) — run `init <dir> --register`"
                         .format(machine_file()))
    vault = os.path.realpath(os.path.expanduser(vault))
    if not is_vault(vault):
        raise VaultError("{} is not a vault (no vault.md) — clone it or run init".format(vault))

    soul = os.path.join(project, ".soul")
    parked = soul + ".vault-moving"
    home = os.path.join(vault, "projects", key)
    target = os.path.join(home, "soul")
    kind = link_kind(project, vault)
    say = (lambda *a: print("would " + a[0].format(*a[1:]))) if dry_run else \
          (lambda *a: print(a[0].format(*a[1:])))

    # Every check runs before anything changes, dry run included.
    settings = _read_settings(project)
    if os.path.lexists(parked):
        raise VaultError("{} is left from an interrupted run and holds a copy of the record "
                         "— compare it with {} and remove one by hand; nothing "
                         "changed".format(parked, target))
    clash = _remote_clash(project, home) if os.path.isdir(home) else None
    if clash:
        raise VaultError("vault project {!r} belongs to another repo ({}) — choose another "
                         "key; nothing changed".format(key, clash))
    if is_link(soul):
        current = link_target(soul)
        if os.path.realpath(soul) == os.path.realpath(target) and os.path.isdir(target):
            print("already linked: .soul → {}".format(target))
            mode = "linked"
        elif os.path.exists(soul):
            raise VaultError(".soul already links elsewhere ({}) — not changed".format(current))
        elif os.path.basename(os.path.dirname(current.rstrip("/"))) != key:
            raise VaultError(".soul is a broken link to {} — that names a different key than "
                             "{!r}; nothing changed".format(current, key))
        elif os.path.isdir(target):
            mode = "relink-broken"
        else:
            raise VaultError(".soul is a broken link to {} and the vault has no record for "
                             "{!r} — clone the vault there, or name the right key".format(current, key))
    elif os.path.isdir(target):
        # A clash is a second record, not a root record beside a sidecar's vault folder
        # (a fresh clone of a sidecar project re-links with no flag), and not a .soul/
        # holding only the gate's event log (merged into the vault's below).
        if _second_record(project) or (_holds_record(project) and (
                not _is_sidecar(home) or _sidecar_clash(project, target))):
            raise VaultError("the vault already holds a record for {!r} and this project has "
                             "its own — merging two records is the owner's call; nothing "
                             "changed".format(key))
        mode = "relink"
    else:
        if os.path.lexists(home) and os.listdir(home) and not os.path.isfile(
                os.path.join(home, "project.md")):
            raise VaultError("{} exists and is not a vault project folder".format(home))
        if not _has_local(project):
            raise VaultError("no record to move (no .soul/ and no root witness.md or "
                             "ideas.md) — scaffold it first")
        if sidecar and not _real_soul(project):
            raise VaultError("--sidecar moves only .soul/ and there is none — nothing changed")
        if sidecar and _holds_record(soul):
            raise VaultError("--sidecar keeps the record at the project root, but .soul/ holds "
                             "{} — which is the record is the owner's call; nothing changed"
                             .format(", ".join(_held_records(soul))))
        mode = "move"
    # --also (SOUL-I081, narrow case; mining pass 3, SOUL-234): private paths a project
    # going public moves out with its record — plans, reviews, research folders.
    extras = _also_paths(project, also, sidecar or _is_sidecar(home))
    for rel in extras:
        held = os.path.join(soul if mode == "move" else target, rel)
        if os.path.lexists(held):
            raise VaultError("--also {}: {} already exists — nothing changed".format(rel, held))

    moved = []  # root stores moved into .soul/ (read by the plan note at the end)
    if mode == "move":
        # Sidecar: the root record stays where it is (tracked, public); only .soul/ moves.
        moved, rewrites, unsure = ([], [], []) if sidecar else \
            _move_root_stores(project, soul, dry_run)
        for n in moved:
            say("move {} → .soul/{}", n, n)
        for p in rewrites:
            say("repoint the Mind import in {} to .soul/mind.md", os.path.relpath(p, project))
        for p in unsure:
            print("CHECK BY HAND: {} still names mind.md in a form not repointed — the Mind "
                  "will not load until it reads .soul/mind.md".format(os.path.relpath(p, project)))
        say("copy .soul/ → {} and compare every file", target)
        say("replace .soul/ with a {} to it, and compare again through the link", kind)
        if not dry_run:
            # Before the swap: the parked copy must never be committable.
            _add_exclude(project, os.path.basename(parked))
            before = _tree_hashes(soul)
            made_home = not os.path.exists(home)
            try:
                os.makedirs(home, exist_ok=True)
                shutil.copytree(soul, target, symlinks=True)
                if _tree_hashes(target) != before:
                    raise VaultError("the copy in the vault did not match — removed it; "
                                     ".soul/ untouched")
                os.rename(soul, parked)
            except BaseException:
                shutil.rmtree(target, ignore_errors=True)
                if made_home:
                    shutil.rmtree(home, ignore_errors=True)
                raise
            try:
                _make_link(kind, soul, target)
                if _tree_hashes(soul) != before:
                    raise VaultError("the record read through the link did not match — "
                                     "rolled back; .soul/ untouched")
            except BaseException:
                if is_link(soul):
                    os.unlink(soul)
                os.rename(parked, soul)
                shutil.rmtree(target, ignore_errors=True)
                if made_home:
                    shutil.rmtree(home, ignore_errors=True)
                raise
            try:
                shutil.rmtree(parked)
            except OSError as exc:
                print("record MOVED and linked, but the old copy at {} could not be removed "
                      "({}) — delete it by hand; git ignores it meanwhile".format(parked, exc))
            print("moved {} files; both compares passed".format(len(before)))
    elif mode in ("relink", "relink-broken"):
        if mode == "relink-broken":
            say("remove the broken .soul link")
            if not dry_run:
                os.unlink(soul)
        if mode == "relink" and _real_soul(project):  # only the gate's log (or empty)
            log = os.path.join(soul, EVENT_LOG)
            if os.path.isfile(log):
                say("merge .soul/{} ({} line(s)) into {} — {}", EVENT_LOG, len(_lines(log)),
                    os.path.join(target, EVENT_LOG), "appending the lines it lacks"
                    if os.path.exists(os.path.join(target, EVENT_LOG)) else "a copy")
            say("remove the local .soul/ ({})", "it held only the gate's event log"
                if os.path.isfile(log) else "it was empty")
            if not dry_run:
                # Merge, check every line arrived, and only then remove the local copy.
                if os.path.isfile(log):
                    _merge_event_log(log, os.path.join(target, EVENT_LOG))
                    os.remove(log)
                try:
                    os.rmdir(soul)
                except OSError:  # something new appeared in .soul/ meanwhile
                    raise VaultError("the event log is merged into the vault, but .soul/ "
                                     "now holds {} — not linked; run check and compare"
                                     .format(", ".join(sorted(os.listdir(soul)))))
        say("link .soul → {} ({}) — the vault already holds this record", target, kind)
        if not dry_run:
            _make_link(kind, soul, target)

    pm = os.path.join(home, "project.md")
    if not os.path.exists(pm):
        say("write {}{}", pm, " with tags: " + ", ".join(tags) if tags else "")
        if not dry_run:
            remote = re.sub(r"^([a-z+]+://)[^@/]+@", r"\1", _remote(project) or "")
            with open(pm, "w", encoding="utf-8") as f:
                f.write("---\nkey: {}\n{}{}remote: {}\nsoul: true\n{}---\n\n# {}\n".format(
                    key, "label: {}\n".format(label) if label else "",
                    "tags:\n" + "".join("  - {}\n".format(_tag_yaml(t)) for t in tags)
                    if tags else "",
                    remote, "sidecar: true\n" if sidecar else "", key))
    else:
        if tags:
            print("note: {} already exists — tags not written; edit its tags: list there "
                  "to change them".format(pm))
        if label and _frontmatter(pm).get("label") not in (None, label):
            print("note: {} says label {} — kept; edit it there to change it"
                  .format(pm, _frontmatter(pm).get("label")))
        if sidecar and not _is_sidecar(home):
            say("add `sidecar: true` to {}", pm)
            if not dry_run and not _mark_sidecar(pm):
                print("CHECK BY HAND: {} has no frontmatter to record `sidecar: true` in — "
                      "until it does, check reads a root record beside this link as TWO "
                      "COPIES".format(pm))

    if dry_run:
        say("add .soul to .git/info/exclude; add the vault to "
            ".claude/settings.local.json additionalDirectories")
    else:
        if _add_exclude(project, ".soul"):
            if _git(project, "check-ignore", "-q", ".claude/settings.local.json") is None:
                _add_exclude(project, ".claude/settings.local.json")
        if _allow_dir(project, vault, settings):
            print("allowed the vault in .claude/settings.local.json (writes through the "
                  "link are refused without it)")

    # A sidecar keeps its record tracked at the root on purpose (a fresh clone re-linking
    # one reads that from project.md, with no flag); a tracked .soul still warns.
    keeps_root = sidecar or _is_sidecar(home)
    tracked = _git(project, "ls-files", "--", ".soul", *(() if keeps_root else ROOT_STORES),
                   *extras)
    if tracked:
        print("STILL TRACKED in git — until a `git rm --cached` of these is committed, a git "
              "reset, stash, restore or checkout can put the old committed copy back in place "
              "of the link, and writes then go to that stale copy (check reports TWO COPIES); "
              "through a junction, Git for Windows writes the old copy into the vault instead. "
              "History keeps the old copies either way:")
        for t in tracked.splitlines():
            print("  " + t)
    # Git for Windows treats a junction as a plain folder: in a project whose history
    # once tracked .soul/ (even excluded and untracked at HEAD), `git checkout -- .soul`
    # wrote the old committed copy into the vault, and a checkout of an old commit and
    # back, or a stash, deleted the file from the vault (Git for Windows 2.56.1,
    # measured 2026-12-15). Git from WSL sees a link and does not. The owner's call:
    # link anyway, and say so here, at link time.
    if kind == "junction" and _git(project, "log", "--all", "-1", "--format=%h", "--", ".soul"):
        print(JUNCTION_HISTORY_WARNING)
    if not dry_run:
        index(vault)
    # Last, once the link is whole (exclude, settings, project.md, index): a failure here
    # leaves a working link and the path where it was, never a half-made link.
    for rel in extras:
        say("move {} → {} (set aside, copy, compare, then remove)", rel,
            os.path.join(target, rel))
    failed = _move_also(project, target, extras) if extras and not dry_run else []
    print("{}: .soul → {}".format("dry run" if dry_run else "done", target))
    # A root-layout plan.md stays where it is (a project's own plan.md must never be taken
    # into the vault), but Soul's plan is the one beside witness.md (v3.19.0): once the
    # record moved, a root plan.md that WAS Soul's is no longer read. Say how to bring it.
    if moved and "plan.md" not in extras and os.path.isfile(os.path.join(project, "plan.md")):
        print("note: plan.md stays at the project root and is no longer Soul's plan (Soul "
              "reads the one beside .soul/witness.md); if it is Soul's plan, "
              + ("add --also plan.md to this link" if dry_run else "move it into .soul/"))
    if failed:
        print("the record is linked, but {} --also path(s) were NOT moved:".format(len(failed)))
        for rel, why in failed:
            print("  {}: {}".format(rel, why))
        return ALSO_PARTIAL_EXIT
    return 0


# ---------------------------------------------------------------- index

def _latest_witness(path):
    """(ID, date) of the last entry in a witness log, or (None, None). Two entry forms:
    an `ID:` line (its date from the `WHEN:` line after it), or a heading
    `## YYYY-MM-DD — title`, which has no ID: (None, date). The last in the file wins."""
    last_id = last_when = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"^##\s+(\d{4}-\d{2}-\d{2})\s*[\u2014\u2013-]", line)
                if m:
                    last_id, last_when = None, m.group(1)
                m = re.match(r"^ID:\s+(\S+)", line)
                if m:
                    last_id, last_when = m.group(1), None
                m = re.match(r"^WHEN:\s+(\d{4}-\d{2}-\d{2})", line)
                if m and last_id and not last_when:
                    last_when = m.group(1)
    except OSError:
        pass
    return last_id, last_when


def index(vault):
    """Rewrite <vault>/index.md: one row per projects/<key>/project.md, whatever its
    label says, or none (labels are no longer a rule: SOUL-I092). A hand-added project
    with no soul/ folder is listed too; a soul/ folder with no project.md is not. Tags
    come from `tags:` (Obsidian's list, or `[a, b]`), else an old `contributes:`."""
    vault = os.path.realpath(os.path.expanduser(vault))
    if not is_vault(vault):
        raise VaultError("{} is not a vault (no vault.md)".format(vault))
    cell = lambda v: (v or "").replace("|", "\\|")
    rows = []
    projects = os.path.join(vault, "projects")
    for key in sorted(os.listdir(projects)) if os.path.isdir(projects) else []:
        pm = os.path.join(projects, key, "project.md")
        if not os.path.isfile(pm):
            continue
        fm = _frontmatter(pm)
        tags = fm.get("tags") if "tags" in fm else fm.get("contributes", "")
        tags = ", ".join(tags) if isinstance(tags, list) else tags.strip("[]")
        soul = os.path.join(projects, key, "soul")
        wid, when = _latest_witness(os.path.join(soul, "witness.md"))
        rows.append("| [{0}](projects/{0}/project.md) | {1} | {2} | {3} |".format(
            key, cell(tags), "yes" if os.path.isdir(soul) else "no",
            # A sidecar's witness is tracked at the project root, out of the vault's sight.
            "in the project" if _is_sidecar(os.path.join(projects, key)) else
            "{} ({})".format(wid, when) if wid and when else (wid or when or "—")))
    text = ("# Projects\n\nGenerated by `tools/vault.py index` — not written by hand.\n\n"
            + ("| Project | Tags | Soul | Latest witness |\n"
               "|---|---|---|---|\n" + "\n".join(rows) + "\n" if rows
               else "No projects yet.\n"))
    path = os.path.join(vault, "index.md")
    # Match the STORED copy's line ending, not the working copy's: on a CRLF checkout
    # (Windows git, autocrlf) of an LF commit in a vault without the rule, writing CRLF
    # would leave index.md showing modified. Not a git repo, or untracked: LF.
    try:
        stored = subprocess.run(["git", "-C", vault, "ls-files", "--eol", "--", "index.md"],
                                capture_output=True, text=True)
        crlf = stored.returncode == 0 and stored.stdout.startswith("i/crlf")
    except OSError:  # no git on this machine
        crlf = False
    with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
        f.write(text)
    print("index.md: {} project(s)".format(len(rows)))
    return 0


# ---------------------------------------------------------------- sync

LOCK_NAME = "soul-sync.lock"
SERVER_REF = "refs/soul-sync/server"  # the server's branch as sync last fetched it
LOCKED_EXIT = 4


def _vault_git(vault, *args):
    return subprocess.run(["git", "-C", vault, *args], capture_output=True, text=True)


def _sync_target(project):
    """(vault, key) from a working `.soul` link: <vault>/projects/<key>/soul."""
    soul = os.path.join(os.path.realpath(project), ".soul")
    if not (is_link(soul) and os.path.isdir(soul)):
        raise VaultError(".soul is not a working link into a vault — nothing to sync "
                         "(`check` says why)")
    home = os.path.dirname(os.path.realpath(soul))
    vault = os.path.dirname(os.path.dirname(home))
    if os.path.basename(os.path.dirname(home)) != "projects" or not is_vault(vault):
        raise VaultError(".soul links to {}, which is not <vault>/projects/<key>/soul"
                         .format(os.path.realpath(soul)))
    return vault, os.path.basename(home)


def linked_vault(project):
    """The vault a project's `.soul` link points into (<vault>/projects/<key>/soul, a
    vault.md at <vault>), or None. It need not be the machine's default vault, so
    confine.py and dispatch.py hide this one from workers as well (SOUL-I092)."""
    soul = os.path.join(project, ".soul")
    if not is_link(soul):
        return None
    target = os.path.realpath(soul)
    vault = os.path.dirname(os.path.dirname(os.path.dirname(target)))
    if (os.path.basename(target) != "soul"
            or os.path.basename(os.path.dirname(os.path.dirname(target))) != "projects"
            or not is_vault(vault)):
        return None
    return vault


def _lock_holder(path):
    """(text, stale): who holds the lock and for how long, and whether its process is
    known to be gone (same host, no such pid)."""
    try:
        age = max(0, int(time.time() - os.path.getmtime(path)))
        text = open(path, encoding="utf-8", errors="replace").read().strip()
    except OSError:
        return "could not be read", False
    info = dict(kv.partition("=")[::2] for kv in text.split())
    who = "pid {} on {} (project {}, since {}), {} s ago".format(
        info.get("pid", "?"), info.get("host", "?"), info.get("key", "?"),
        info.get("started", "?"), age)
    stale = False
    if info.get("host") == socket.gethostname() and info.get("pid", "").isdigit():
        try:
            os.kill(int(info["pid"]), 0)
        except ProcessLookupError:
            stale = True
        except OSError:
            pass
    return who, stale


def sync(project, message=None):
    """Commit this project's vault folder and push it, under one lock.

    Several sessions share the one vault working tree and leave their own edits in it
    uncommitted, so sync commits only projects/<key>/ (`commit --only`, so what others
    staged stays staged). When the server has newer commits it merges them itself only
    when git can do it cleanly and no file the merge would change is in use here
    (SOUL-243, `_merge_server`); a conflict or a file in use stops it — committed here,
    NOT PUSHED, exit 2, nothing else changed — and that merge stays a deliberate step.
    Every earlier automatic merge lost data in review: `pull --rebase --autostash`
    committed and pushed conflict markers, stranded edits in a stash and lost a mid-run
    write; a temporary-worktree replay then overwrote an ignored local file and pushed
    another session's unsaved index data (fresh-context reviews of 3.11.0, reproduced;
    SOUL-234). So no stash, autostash, rebase, reset or abort, ever. index.md is never
    committed here: each machine regenerates it (`index`), uncommitted, as `link` does.
    The lock is a file created exclusively in the vault's .git/; a held lock is never
    broken (exit 4) and its message says whether it looks stale. A killed sync leaves
    only that file — git's own children finish and clean up their own locks.
    Two sessions once ran git in the vault in the same second (mining pass 3, SOUL-234).
    KNOWN LIMIT: git run by hand in the vault does not take the lock, and a `git fetch`
    by hand after the server's history was rewritten clears sync's rewrite check."""
    vault, key = _sync_target(project)
    gd = _vault_git(vault, "rev-parse", "--absolute-git-dir")
    top = _vault_git(vault, "rev-parse", "--show-toplevel").stdout.strip()
    if gd.returncode != 0 or os.path.realpath(top or "/") != os.path.realpath(vault):
        raise VaultError("the vault at {} is not a git repo of its own — `git init` it and "
                         "add its remote first".format(vault))
    gitdir = gd.stdout.strip()
    lock = os.path.join(gitdir, LOCK_NAME)
    mine = None
    try:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            who, stale = _lock_holder(lock)
            raise VaultLocked(
                "vault sync lock {} looks stale: held by {}, and that process is gone. "
                "Nothing done. Check that no git runs in the vault, then remove {} and run "
                "sync again".format(lock, who, lock) if stale else
                "vault sync lock {} is held by a running sync: {}. Nothing done; run sync "
                "again when it finishes".format(lock, who))
        mine = os.fstat(fd).st_ino
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("pid={} host={} key={} started={}\n".format(
                os.getpid(), socket.gethostname(), key, time.strftime("%Y-%m-%dT%H:%M:%S")))
        return _sync_locked(vault, gitdir, key, message)
    finally:
        try:  # only our own lock: one removed by hand may have been replaced by another
            if mine is not None and os.stat(lock).st_ino == mine:
                os.remove(lock)
        except OSError:
            pass


def _not_pushed(why):
    return VaultError("committed here, NOT PUSHED: " + why)


def _sync_locked(vault, gitdir, key, message):
    for busy in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD"):
        if os.path.exists(os.path.join(gitdir, busy)):
            raise VaultError("the vault is in the middle of a rebase or merge ({}) — "
                             "finish it by hand first; nothing done".format(busy))
    spec = "projects/{}/".format(key)
    r = _vault_git(vault, "add", "-A", "--", spec)
    if r.returncode != 0:
        raise VaultError("git add {} failed: {}".format(spec, r.stderr.strip()))
    if _vault_git(vault, "diff", "--cached", "--quiet", "--", spec).returncode == 0:
        print("nothing to commit in {}".format(spec))
    else:
        r = _vault_git(vault, "commit", "-q", "-m", message or "soul: sync {} ({})".format(
            key, time.strftime("%Y-%m-%d")), "--only", "--", spec)
        if r.returncode != 0:
            raise VaultError("git commit of {} failed: {}".format(
                spec, (r.stdout + r.stderr).strip()))
        print("committed {} ({})".format(spec, _vault_git(
            vault, "rev-parse", "--short", "HEAD").stdout.strip()))
    branch = _vault_git(vault, "symbolic-ref", "-q", "--short", "HEAD").stdout.strip()
    remote = _vault_git(vault, "config", "branch.{}.remote".format(branch)).stdout.strip()
    merge = _vault_git(vault, "config", "branch.{}.merge".format(branch)).stdout.strip()
    if not (branch and remote and merge):
        raise _not_pushed("the vault's branch has no upstream — the vault counts as kept "
                          "only once it is pushed (set one with `git -C {} push -u <remote> "
                          "{}`)".format(vault, branch or "<branch>"))
    # The server's branch is fetched into a ref of sync's own, and the remote-tracking
    # ref (@{u}) moves to it only once the server's history still holds what this vault
    # fetched last. A rewritten history (a redaction force-pushed: mind item 6(d)) would
    # otherwise be merged and pushed straight back, and a plain fetch would move @{u}
    # past the evidence, so the next sync would do it anyway (review of v3.13.3).
    tracking = _vault_git(vault, "for-each-ref", "--format=%(upstream)",
                          "refs/heads/" + branch).stdout.strip()
    old = (_vault_git(vault, "rev-parse", "--verify", "-q", tracking + "^{commit}")
           .stdout.strip() if tracking else "")
    r = _vault_git(vault, "fetch", "-q", "--no-write-fetch-head", "--refmap=", remote,
                   "+{}:{}".format(merge, SERVER_REF))
    if r.returncode != 0 and "couldn't find remote ref" in r.stderr:
        raise _not_pushed("the server has no branch {} on {} — push it by hand once you "
                          "have checked the remote (`git -C {} push {} {}`)".format(
                              merge, remote, vault, remote, branch))
    if r.returncode != 0:
        raise _not_pushed("git fetch from {} failed: {}".format(remote, r.stderr.strip()))
    up = _vault_git(vault, "rev-parse", "--verify", "-q", SERVER_REF).stdout.strip()
    if not up:
        raise _not_pushed("the fetched server branch {} could not be read".format(merge))
    if old and old != up and _vault_git(
            vault, "merge-base", "--is-ancestor", old, up).returncode != 0:
        raise _not_pushed(
            "the server's history was rewritten: its {} no longer holds commit {}, which "
            "this vault fetched before (a redaction?). Nothing merged or pushed — that "
            "would bring the removed commits back. This vault still holds them; decide by "
            "hand, when no other session is writing, what to keep (`git -C {} log {}..{}` "
            "lists them), then `git -C {} fetch {}` and sync again".format(
                merge, old[:7], vault, up[:7], old[:7], vault, remote))
    if tracking and old != up:
        _vault_git(vault, "update-ref", "-m", "soul sync: fetched", tracking, up,
                   *([old] if old else []))
    head = _vault_git(vault, "rev-parse", "HEAD").stdout.strip()
    if up == head:
        print("up to date with the server")
        return 0
    if _vault_git(vault, "merge-base", "--is-ancestor", up, head).returncode != 0:
        # The server has commits this vault lacks (behind, or diverged).
        return _merge_server(vault, remote, merge, head, up)
    r = _vault_git(vault, "push", "-q", remote, "HEAD:" + merge)
    if r.returncode != 0:
        raise _not_pushed("git push was refused: {}".format(r.stderr.strip()))
    print("pushed")
    return 0


def _status_paths(vault):
    """Every path `git status` reports here — modified, staged, untracked or ignored
    (an ignored folder as itself) — without a trailing slash."""
    out = _vault_git(vault, "status", "--porcelain=v1", "-z", "--ignored=matching",
                     "--untracked-files=all").stdout.split("\0")
    paths, i = set(), 0
    while i < len(out):
        rec = out[i]
        i += 1
        if len(rec) > 3:
            paths.add(rec[3:].rstrip("/"))
            if rec[0] in "RC":
                i += 1  # a rename's or copy's source path follows
    return paths


def _in_use(vault, tree):
    """Why the merge to `tree` would touch someone's work here, or None. git refuses
    over a modified or untracked file, but a non-fast-forward merge overwrites an
    IGNORED one even with --no-overwrite-ignore (git 2.53, checked 2026-11-18) — the
    events.jsonl case review 2 of 3.11.0 reproduced — so every path the merge changes
    is checked here first, a folder in use above it included. git's own refusal stays
    the second net."""
    staged = [c for c in _vault_git(vault, "diff", "--cached", "--name-only", "-z")
              .stdout.split("\0") if c]
    if staged:
        return ("something is staged in the vault ({}) — git merges only with nothing "
                "staged; sync again once it is committed".format(", ".join(staged[:5])))
    changed = [c for c in _vault_git(vault, "diff", "--name-only", "--no-renames", "-z",
                                     "HEAD", tree)
               .stdout.split("\0") if c]
    status = _status_paths(vault)
    busy = []
    for c in changed:
        parts = c.split("/")
        if any("/".join(parts[:k]) in status for k in range(1, len(parts) + 1)):
            busy.append(c)
    if not busy:
        return None
    why = ("the merge would overwrite {} here, which has local changes (uncommitted, "
           "untracked or ignored) — another session's work in progress?".format(
               ", ".join(busy[:5]) + (" and {} more".format(len(busy) - 5)
                                      if len(busy) > 5 else "")))
    if "index.md" in busy:
        why += (" index.md is regenerated, so its local copy can go: `git -C {} checkout "
                "-- index.md`".format(vault))
    return why + "; sync again when that work is committed"


def _commits(n):
    return "1 commit" if n == "1" else "{} commits".format(n)


def _merge_server(vault, remote, merge, head, up):
    """Merge the server's commits when git can do it cleanly, then push (SOUL-243: Soul's
    owner, "yes on both. go" — sync merges the server's commits itself when git can do
    it cleanly and reports only a real conflict). The merge is checked first in memory
    (`merge-tree --write-tree`: a conflict exits 1 and touches no file), then against
    the files in use here. The merge commit is built from that tree with `commit-tree`
    — no hooks, no signing, no MERGE_HEAD, so a failing vault hook or gpg can never
    leave a half-done merge in the shared tree (review of v3.13.3) — and the tree moves
    to it only by `merge --ff-only --no-overwrite-ignore`, which refuses over any file
    in use, an ignored one written since the check included, and changes nothing when
    it refuses. Autostash, stash, rebase, reset and `merge --abort` stay banned: they
    are what lost data in the 3.11.0 reviews (SOUL-234; mind item 12)."""
    n = _vault_git(vault, "rev-list", "--count", "HEAD.." + up).stdout.strip() or "?"
    behind = _vault_git(vault, "merge-base", "--is-ancestor", head, up).returncode == 0
    by_hand = "`git -C {} pull --no-rebase --no-autostash`".format(vault)
    if _vault_git(vault, "diff", "--quiet", "HEAD..." + up, "--", "index.md").returncode:
        # The by-hand pull refuses over a dirty index.md the server changed too (third
        # review of 3.11.0); it is regenerated, so its local copy can go.
        by_hand += ("; if git refuses because of index.md, run `git -C {} checkout -- "
                    "index.md` and pull again".format(vault))

    def stop(why):
        if behind:
            # Everything here is already on the server; only this copy is behind. Not a
            # NOT PUSHED: that told the owner a pushed cursor was unsafe (third review).
            print("already on the server; this vault's copy is {} behind it and was not "
                  "caught up: {}".format(_commits(n), why))
            return 0
        raise _not_pushed(why)

    mt = _vault_git(vault, "merge-tree", "--write-tree", "--name-only", "--no-messages",
                    "HEAD", up)
    if mt.returncode == 1:
        files = [f for f in mt.stdout.splitlines()[1:] if f]
        return stop("the vault's server has {} that conflict with this vault's (both "
                    "changed {}). Merge them by hand when no other session is writing in "
                    "the vault ({}), then run `vault.py index {}` and sync again".format(
                        _commits(n), ", ".join(files[:5]) or "the same files", by_hand, vault))
    if mt.returncode != 0 or not mt.stdout.strip():
        return stop("git merge-tree failed: {}".format((mt.stderr or mt.stdout).strip()))
    tree = mt.stdout.split()[0]
    why = _in_use(vault, tree)
    if why:
        return stop(why)
    target = up
    if not behind:
        c = _vault_git(vault, "commit-tree", "--no-gpg-sign", tree, "-p", "HEAD", "-p", up,
                       "-m", "soul: sync merges the server's {}".format(_commits(n)))
        if c.returncode != 0 or not c.stdout.strip():
            return stop("git could not build the merge commit, nothing changed: {}".format(
                (c.stderr or c.stdout).strip()))
        target = c.stdout.strip()
    r = _vault_git(vault, "merge", "-q", "--ff-only", "--no-autostash",
                   "--no-overwrite-ignore", target)
    if r.returncode != 0:
        return stop("git refused to move the vault to the merge, nothing changed: {}".format(
            (r.stderr or r.stdout).strip()))
    try:  # regenerated, never committed — as `link` leaves it
        with contextlib.redirect_stdout(io.StringIO()):
            index(vault)
    except (OSError, VaultError) as exc:
        print("index.md not regenerated ({}): run `vault.py index {}`".format(exc, vault))
    if behind:
        print("caught up with the server's {}; nothing here to push".format(_commits(n)))
        return 0
    r = _vault_git(vault, "push", "-q", remote, "HEAD:" + merge)
    if r.returncode != 0:
        raise _not_pushed("merged the server's {} here, but git push was refused: "
                          "{}".format(_commits(n), r.stderr.strip()))
    print("merged the server's {} and pushed".format(_commits(n)))
    return 0

# ---------------------------------------------------------------- check / hook

def check(project):
    """{'state': 'linked'|'broken'|'two-copies'|'not-linked', 'target', 'vault_has',
    'sidecar'} — sidecar: the vault's project.md records `sidecar: true` (only .soul/ is
    in the vault; the record stays at the project root)."""
    project = os.path.realpath(project)
    soul = os.path.join(project, ".soul")
    if is_link(soul):
        target = link_target(soul)
        if not os.path.isabs(target):
            target = os.path.normpath(os.path.join(project, target))
        state = "linked" if os.path.isdir(soul) else "broken"
        # Broken and the vault gone: project.md is unreadable, so sidecar reads False.
        sidecar = _is_sidecar(os.path.dirname(target.rstrip("/")))
        if state == "linked" and _holds_record(project) and (
                not sidecar or _sidecar_clash(project, target)):
            state = "two-copies"  # a reset brought a tracked root-layout record back
        return {"state": state, "target": target, "vault_has": None, "sidecar": sidecar}
    out = {"state": "not-linked", "target": None, "vault_has": None, "sidecar": False}
    vault = registered_vault()
    if vault and is_vault(vault):
        key = vault_match(project, vault)
        if key and os.path.isdir(os.path.join(vault, "projects", key, "soul")):
            out["vault_has"] = key
            out["target"] = os.path.join(vault, "projects", key, "soul")
            # A .soul/ holding only the gate's event log is not a second record.
            if _second_record(project) or (_holds_record(project) and (
                    not _is_sidecar(os.path.join(vault, "projects", key))
                    or _sidecar_clash(project, out["target"]))):
                out["state"] = "two-copies"
    return out


def check_line(state):
    if state["state"] == "broken" and state.get("sidecar"):
        return ("Soul vault link BROKEN: .soul → {} is missing, so this project's .soul/ "
                "files (handoff, private-names list) cannot be read or written; the record "
                "at the project root is unaffected. Fix: clone the vault there, or re-run "
                "/soul-init.".format(state["target"]))
    if state["state"] == "broken":
        return ("Soul vault link BROKEN: .soul → {} is missing, so this project's record "
                "(witness, ideas, Mind, handoff) cannot be read or written. Fix: clone the "
                "vault there, or re-run /soul-init.".format(state["target"]))
    if state["state"] == "two-copies":
        return ("Soul record has TWO COPIES: this project holds its own (a .soul/ folder or "
                "root witness.md/ideas.md) and the vault holds one for it ({}). A git reset, stash or checkout of a still-tracked record "
                "can replace the link this way. Compare them before writing; which is current "
                "is the owner's call.".format(state["target"]))
    if state["state"] == "linked" and state.get("sidecar"):
        return ("This project's .soul/ lives in the vault: .soul → {} (the record itself "
                "stays in the project).".format(state["target"]))
    if state["state"] == "linked":
        return "Soul record lives in the vault: .soul → {}.".format(state["target"])
    if state["vault_has"]:
        return ("The vault holds a Soul record for this project ({}) but nothing links "
                "to it — /soul-init re-links it.".format(state["vault_has"]))
    return None


def _session_project(cwd):
    """The folder session-start judges: the cwd when its .soul is a link or a record of
    its own, else the git top level of the cwd (the innermost repo, as git finds it),
    else the cwd. A session in a linked project's subdirectory read "nothing links to
    it" (SENSOR-BED, v3.20.0). A .soul/ holding only the completion gate's events.jsonl
    does not stop the walk up: the gate writes it in whatever folder a session runs in
    (review of v3.20.0). git runs only when the cwd is not a top level itself, and a
    missing git means the cwd: the hook stays silent where it was."""
    if is_link(os.path.join(cwd, ".soul")) or _second_record(cwd):
        return cwd
    if os.path.lexists(os.path.join(cwd, ".git")):
        return cwd
    try:
        return _git(cwd, "rev-parse", "--show-toplevel") or cwd
    except OSError:
        return cwd


# The project's saved answers, one line each: `key:  value  YYYY-MM-DD`; the first line of
# a key wins. tools/init-status.py writes them. The file was `init.md` until 4.0.0, and
# only /soul-init renames it (`init-status.py rename-settings`), so a project that has not
# run it since still has the old name. Every module asks `settings_file` which one to read
# or write: that is what keeps a hook from starting a second file beside an old one.
# Fence: tools/test_init_status.py 47.
SETTINGS = os.path.join(".soul", "settings.md")
OLD_SETTINGS = os.path.join(".soul", "init.md")
ANSWER_RE = re.compile(r"^([A-Za-z][\w-]*):[ \t]+(.*?)(?:[ \t]+(\d{4}-\d{2}-\d{2}))?[ \t]*$")


def settings_file(project):
    """The path, from the project, of the file that holds its answers: settings.md, or
    init.md where only that is there."""
    if (os.path.lexists(os.path.join(project, OLD_SETTINGS))
            and not os.path.lexists(os.path.join(project, SETTINGS))):
        return OLD_SETTINGS
    return SETTINGS


def answer(project, key):
    """The saved value of `key`, or None when there is none. OSError when the file is there
    and cannot be read."""
    try:
        with open(os.path.join(project, settings_file(project)), encoding="utf-8",
                  errors="replace") as f:
            lines = f.read().splitlines()
    except (FileNotFoundError, NotADirectoryError):
        return None
    for ln in lines:
        m = ANSWER_RE.match(ln)
        if m and m.group(1) == key and m.group(2):
            return m.group(2).strip()
    return None


def ignored(folder, path, shown=None):
    """Whether git ignores `path` (from `folder`): True, False, or None where there is no git
    repo, or no git. VaultError, with git's words, when git cannot say."""
    try:
        r = subprocess.run(["git", "-C", folder, "check-ignore", "-q", "--", path],
                           capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))
    except OSError:
        return None
    if r.returncode in (0, 1):
        return r.returncode == 0
    if "not a git repository" in r.stderr:
        return None
    raise VaultError("git cannot say whether it ignores {}: {}".format(
        shown or path, " ".join(r.stderr.split())))


def exclude_line(folder, name):
    """The .git/info/exclude line for `name` in `folder`, from the top of its repo."""
    prefix = _git(folder, "rev-parse", "--show-prefix") or ""
    return "/" + re.sub(r"([\\*?\[])", r"\\\1", prefix) + name


def ignore_settings(project):
    """Where git ignores the old name, have it ignore settings.md too, whichever file the
    rule is in: a private file must not turn up as a new one under its new name. The rule
    goes in .git/info/exclude, never in the project's own .gitignore. True when one was
    added; VaultError when git cannot say, or would list the new name all the same. Asked
    from the folder `.soul` really is, so a vault link gives the vault's answer."""
    soul = os.path.realpath(os.path.join(project, ".soul"))

    def is_ignored(path):
        return ignored(soul, os.path.basename(path), path)

    if not is_ignored(OLD_SETTINGS) or is_ignored(SETTINGS):
        return False
    _add_exclude(soul, exclude_line(soul, os.path.basename(SETTINGS)))
    if not is_ignored(SETTINGS):
        raise VaultError("git ignores {} but does not ignore {}, even with a line for it in "
                         ".git/info/exclude: one of the project's own ignore rules lists it "
                         "again".format(OLD_SETTINGS, SETTINGS))
    return True


def _git_entry(path):
    """(top folder, its `.git`) of the repo around `path`, read from disk; (None, None)
    outside one."""
    d = os.path.realpath(path)
    while True:
        if os.path.lexists(os.path.join(d, ".git")):
            return d, os.path.join(d, ".git")
        if os.path.dirname(d) == d:
            return None, None
        d = os.path.dirname(d)


def main_project(project):
    """The same project in the main checkout, when `project` is in a linked git worktree,
    else None. Read from the files git keeps, with no git process. A submodule's `.git`
    is a file too, but its folder in the parent's git dir has no `commondir`: it is a
    repo of its own and borrows nothing from its parent."""
    top, entry = _git_entry(project)
    if not entry or not os.path.isfile(entry):
        return None
    try:
        with open(entry, encoding="utf-8", errors="surrogateescape") as f:
            text = f.read()
        if not text.startswith("gitdir:"):
            return None
        gitdir = os.path.join(top, text[len("gitdir:"):].strip())
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8",
                  errors="surrogateescape") as f:
            common = os.path.realpath(os.path.join(gitdir, f.read().strip()))
    except (OSError, ValueError):
        return None
    if os.path.basename(common) != ".git":  # a bare repo: no main checkout
        return None
    here = os.path.realpath(project)
    main = os.path.normpath(os.path.join(os.path.dirname(common), os.path.relpath(here, top)))
    return main if main != here and os.path.isdir(main) else None


def notes_only(project):
    """True when the project only keeps notes: exactly `mode: notes` among its saved answers
    (`init-status.py keep-notes`; the owner's ruling, 2026-12-14). Its record is in Soul's
    format, and everything else of Soul's stays off there, whatever else in the project
    names Soul. Every hook asks this one function. A linked worktree with no `mode:` line of
    its own goes by its main checkout's: an ignored `.soul/` is not in the worktree. No
    line, another value or a file that cannot be read: not notes-only.
    Fence: tools/test_init_status.py 49."""
    try:
        value = answer(project, "mode")
        if value is None:
            main = main_project(project)
            value = answer(main, "mode") if main else None
    except OSError:
        return False
    return value == "notes"


def lead_of(project):
    """The lead repo named by a `lead:` line in the project's saved answers, as an absolute
    path (`~` expanded, a relative path read from the project), or None: no line, or
    `off` (SOUL-I107: an inner repo's plan and cursor are kept by the lead repo)."""
    try:
        value = answer(project, "lead")
    except OSError:
        return None
    if value is None or value.lower() == "off":
        return None
    return os.path.normpath(os.path.join(os.path.abspath(project), os.path.expanduser(value)))


def lead_line(project):
    """v3.21.0 (SOUL-I107): the session-start line for a repo whose `.soul/settings.md` names
    a lead repo, or None. A session started inside an inner repo loaded its own stale
    cursor and Mind while the lead's record held the work (SENSOR-BED, 2026-12-08)."""
    lead = lead_of(project)
    if not lead:
        return None
    if not os.path.isdir(lead):
        state = "lead repo not found"
    elif os.path.isfile(os.path.join(lead, ".soul", "handoff.md")):
        state = "its `.soul/handoff.md`"
    else:
        state = "its `.soul/handoff.md`, missing"
    return ("This repo's plan and handoff file are kept by the lead repo {} ({})."
            .format(lead, state))


def session_start(data):
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else os.getcwd()
    project = _session_project(cwd)
    if notes_only(project):
        return None
    st = check(project)
    line = check_line(st)
    lead = lead_line(project)
    if not line and not lead:
        return None
    ctx = "\n".join(x for x in (line, lead) if x)
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}
    if line and st["state"] != "linked":
        out["systemMessage"] = line
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="scaffold a vault (never overwrites) and make it a "
                                    "git repo")
    i.add_argument("dir")
    i.add_argument("--name")
    i.add_argument("--register", action="store_true", help="name it in this machine's file")
    sub.add_parser("where", help="the vault this machine names")
    ln = sub.add_parser("link", help="move the record into the vault and link it")
    ln.add_argument("project")
    ln.add_argument("--key", required=True)
    ln.add_argument("--label", choices=LABELS,
                    help="optional; written to project.md as given (no rule rests on it)")
    ln.add_argument("--tags", dest="tags", default="",
                    help="comma-separated tags, written as Obsidian's `tags:` list; a "
                         "leading # is dropped and spaces become hyphens")
    ln.add_argument("--vault", help="default: the machine file's vault")
    ln.add_argument("--dry-run", action="store_true")
    ln.add_argument("--also", nargs="+", default=[], metavar="PATH",
                    help="also move these files or folders (relative to the project) into "
                         "the vault's soul/ folder, keeping their paths")
    ln.add_argument("--sidecar", action="store_true",
                    help="move only .soul/; the root record stays in the project, tracked")
    c = sub.add_parser("check", help="linked / broken / not linked")
    c.add_argument("project")
    c.add_argument("--json", action="store_true")
    x = sub.add_parser("index", help="rewrite the vault's index.md")
    x.add_argument("vault", nargs="?", help="default: the machine file's vault")
    sy = sub.add_parser("sync", help="commit this project's vault folder and push it")
    sy.add_argument("project")
    sy.add_argument("-m", "--message")
    sub.add_parser("session-start", help="SessionStart hook (reads the event on stdin)")
    args = ap.parse_args()

    if args.cmd == "session-start":
        try:
            raw = sys.stdin.read()
            out = session_start(json.loads(raw) if raw.strip() else {})
        except Exception as exc:  # a silent crash would hide a broken link
            out = {"systemMessage": "Soul vault check skipped ({}) — a broken .soul link "
                                    "would not be reported.".format(type(exc).__name__)}
        if out:
            print(json.dumps(out))
        return 0
    try:
        if args.cmd == "init":
            return init(args.dir, args.name, args.register)
        if args.cmd == "where":
            v = registered_vault()
            if not v:
                print("no vault named ({})".format(machine_file()), file=sys.stderr)
                return 1
            if not is_vault(v):  # exit 3, not 1: "clone it first", never "no vault"
                print("{} is named in {} but holds no vault.md — clone the vault there "
                      "first".format(v, machine_file()), file=sys.stderr)
                return 3
            print(v)
            return 0
        if args.cmd == "index":
            v = args.vault or registered_vault()
            if not v:
                raise VaultError("no vault named on this machine ({})".format(machine_file()))
            return index(v)
        if args.cmd == "sync":
            return sync(args.project, args.message)
        if args.cmd == "link":
            return link(args.project, args.key, args.label, args.tags.split(","), args.vault,
                        args.dry_run, args.sidecar, args.also)
        st = check(args.project)
        print(json.dumps(st) if args.json else (check_line(st) or "not linked"))
        return 1 if st["state"] in ("broken", "two-copies") else 0
    except VaultError as exc:
        print("vault: " + str(exc), file=sys.stderr)
        return LOCKED_EXIT if isinstance(exc, VaultLocked) else 2


if __name__ == "__main__":
    if sys.platform == "win32":
        import winutf8
        winutf8.ensure()
    sys.exit(main())
