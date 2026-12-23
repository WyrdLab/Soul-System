#!/usr/bin/env python3
"""/soul-init's checklist: what is set, what needs repair here, and what to ask.

/soul-init is run by a model, and each run used to re-ask every question, worded
its own way, because nothing kept the answers. This tool gives every run the same
list (its words are in setup_list.py), and keeps the owner's answers in
`.soul/settings.md`, one dated line per key:

    record:        git          2026-10-23

A recorded answer wins over what the files suggest, EXCEPT that a repair is always
worked out from the real state of this machine: `hand-hooks: yes` recorded on one
machine still reads `repair` on a new one where the hooks are missing, and
`record: local` reads `repair` while the record is tracked.

  list <project> [--markdown|--json] every setting, what is picked now, the other choices
                                     (`settings` is the same command); never writes
  reply <project> <words...>         the owner's short answer to the list ("6a 9b", "ok",
                                     "? 9", "no"): saves what is only an answer, and prints
                                     what is left for the AI
  save <project> [KEY=VALUE ...]     the same for the panel's Save; prints JSON
  status <project> [--json] [--ask SETTING ...]
                                     for the AI: what to repair and what to ask; never
                                     writes. --ask puts that setting's question back this
                                     run (/soul-init revisit)
  explain <project> [setting ...]    one short paragraph per setting
  doc [--check]                      print docs/setup-choices.md (the same texts);
                                     --check exits 1 when the committed page differs
  record <project> <key> <value...>  write or replace that key's line, dated today;
                                     refused (exit 2) while the vault holds this
                                     project's record and nothing links to it
  revisit <project> [key ...]        forget those answers (all but `plan` when none
                                     named: `revisit <project> plan` forgets it)
  rename-settings <project>          rename an older project's .soul/init.md (the answers
                                     file's name before 4.0.0) to .soul/settings.md:
                                     the same bytes, kept ignored where git ignored the
                                     old name, no commit. Until then every Soul tool
                                     reads and writes the old file
  keep-notes <project>               the project only keeps notes: write `mode: notes` as
                                     its one saved answer, before any record file, so no
                                     hook of Soul's ever turns on (/soul-capture). Git is
                                     told to ignore .soul/. Refused where Soul is in use
  end-notes <project> git|local|vault
                                     take `mode: notes` out again, for the full setup
                                     (/soul-init, after the owner's go). `git`: the ignore
                                     line keep-notes wrote goes too. Entries are not touched

Exit 0 ok, 1 doc --check found a difference, 2 usage or error. Set SOUL_INIT_NO_GH=1
to skip the `gh` visibility lookup (the tests do, so they never reach the network).

Values recorded, per key:
  import add|leave (never asked since 4.0.0: `leave` keeps Soul's rules out of the
  project, `add` is an older run's answer and changes nothing) · vault-link link (recorded after linking; "Not now" is not
  recorded) · sidecar move|keep (move recorded after linking) · record git|local|vault ·
  public yes|no (still read, never asked) · names none|listed · hand-hooks yes|no ·
  history-scan `clean <sha12>`|`findings <sha12>`|`triaged <sha12>`|declined ·
  stage prototype|pre-release|released|not-now · line-endings yes|no ·
  existing-store use|no · upkeep on|off · upkeep-step <tokens, 50000 or more> · guard on|off · plan off|<path or link> ·
  lead off|<path to the lead repo>.  `layout` keeps its own list (.soul/layout.json); `mind` and
  `settings` have no answer, only a repair. `plan` is on the
  list, and /soul-handoff records it too; `plan ask` takes the line out. Status shows it once
  set, as the "plan.md setting", with `missing` true when the
  value is a path (no `://`) that is not there. Bare `revisit` keeps it (v3.19.0, PL22):
  forgetting it would re-arm the handoff's plan offer unseen. `lead` (v3.21.0,
  SOUL-I107) is asked once, in a repo inside another Soul project, and has `missing` true
  when the path is not there. A bare `revisit` forgets it, like any /soul-init answer, but
  keeps `guard`: a check the owner turned off would be on again unseen.
  `mode notes` is written by keep-notes alone, and only end-notes or `revisit mode` takes it
  out: while it stands every hook is silent (tools/vault.py notes_only).
"""

import argparse
import contextlib
import datetime
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import eol  # noqa: E402  (tools/eol.py — line-endings facts)
import setup_list as listing  # noqa: E402  (every setting: names, choices, words)
import vault as vaultlib  # noqa: E402  (tools/vault.py — where / check)
_spec = importlib.util.spec_from_file_location(
    "rules_copy", os.path.join(_HERE, "rules-copy.py"))
rulescopy = importlib.util.module_from_spec(_spec)  # tools/rules-copy.py — the `import` item
_spec.loader.exec_module(rulescopy)

LAYOUT = os.path.join(_HERE, "layout-cleanup.py")
GUARD = os.path.join(ROOT, "hooks", "secret-guard.py")

HEADER = ("# /soul-init's remembered answers (tools/init-status.py).\n"
          "# Delete a line, or run `init-status.py revisit`, to be asked again.\n")
KEYS = ("mode", "settings", "import", "vault-link", "sidecar", "record", "public", "names",
        "hand-hooks", "history-scan", "stage", "layout", "line-endings", "mind",
        "existing-store", "upkeep", "upkeep-step", "guard", "plan", "lead")
RECORDABLE = tuple(k for k in KEYS if k not in ("mode", "settings", "layout", "mind"))
CLAUDE_INIT_ITEMS = ("import", "mind")
# Answers the setup never asks, so a bare `revisit` keeps them; naming one forgets it.
# `plan` is /soul-handoff's (v3.19.0, PL22); `guard` is asked by `revisit guard` alone.
NOT_ASKED = {"plan": "the plan.md setting is /soul-handoff's, not a /soul-init answer",
             "guard": "an answer nobody asks again would switch the check of the AI's commits back on",
             "mode": "this project only keeps notes; /soul-init sets up the rest"}
# The status screen's name for a key, where the key alone misleads: `plan` sat on the
# same screen as the setup plan of the time (v3.19.0, PL23). JSON keys never change.
# `import` is Soul's rules copy since 4.0.0 (docs/adr/0002-rules-copy.md); the key keeps
# the name recorded answers use.
LABELS = {"mode": "notes", "settings": "settings file", "import": "rules",
          "plan": "plan.md setting",
          "lead": "lead repo", "guard": "secret guard"}
IMPORTERS = rulescopy.IMPORTERS  # the instruction files, in order
STORES = ("witness.md", "ideas.md")
HOOKS = ("pre-commit", "commit-msg", "pre-push")
HOOK_MARK = "Soul System secret check"
# Soul's own files, never working material. layout-cleanup.py's STORE_FILES lists them
# too (v3.6.0); kept here so an older plugin copy's scan cannot flag them.
LAYOUT_SKIP = (".soul/settings.md", ".soul/init.md", ".soul/private-names.txt")
# The questions that are not settings: asked one at a time, only where the files call for them.
SINGLE = ("vault-link", "lead", "existing-store", "layout", "sidecar")
SIDECAR_FILES = ("handoff.md", "private-names.txt")  # what makes .soul/ worth a sidecar

LINE_RE = vaultlib.ANSWER_RE
STAGE_RE = re.compile(r"^\*\*Stage:\s*([A-Za-z][\w-]*)")
# The test rule each stage block had before 4.0.0. A block /soul-stage wrote (it ends with
# STAGE_END) that still holds its stage's old line has the old text; one whose owner took the
# line out does not, and is left alone.
STAGE_END = "The contract's rules and the completion gate apply unchanged."
OLD_TEST_RULE = {
    "prototype": "no tests beyond what makes it run, no error handling beyond that",
    "pre-release": "- Build fast, with tests. -",
    "released": "- Every change ships with tests and a changelog line; a change to",
}
PHASE_RE = re.compile(r"^\*\*Phase:")
GUARD_RE = re.compile(r'^\s*guard="([^"]*)"', re.M)
# Every line /soul-init's hand-hook template has held (v2.10.0, then v3.11.0's, which
# reads git's input once and runs `git lfs pre-push`, then the Windows-git line, mining
# 2026-11-12), stripped; <root> and <hook> match
# anything. A Soul hook holding any other line was merged by hand: its repair rewrites
# only the `guard=` line and keeps the rest (mining pass 3, SOUL-234). test_init_status.py
# checks the skill's current template against this list.
HAND_TEMPLATE_LINES = (
    '#!/bin/sh',
    '# Soul System secret check (<hook>), installed by /soul-init (operations/secret-guard.md).',
    'guard="<root>/hooks/secret-guard.py"',
    'in=',
    '[ "<hook>" = pre-push ] && in=$(cat; echo .) && in=${in%.}',
    'if [ ! -f "$guard" ] || ! command -v python3 >/dev/null 2>&1; then',
    'echo "Soul secret check NOT running — plugin path missing; re-run /soul-init to repair '
    'the hook" >&2',
    'case $(uname -s 2>/dev/null) in',
    'MINGW*|MSYS*|CYGWIN*) echo "Windows git cannot run the WSL guard — this git <hook> is NOT '
    'checked" >&2 ;;',
    '*) echo "Soul secret check NOT running — plugin path missing; re-run /soul-init to repair '
    'the hook" >&2 ;;',
    'exit 0', 'fi', 'else',
    'python3 "$guard" --hand-hook <hook> "$@"',
    'printf \'%s\' "$in" | python3 "$guard" --hand-hook <hook> "$@"',
    'rc=$?',
    '[ "$rc" -eq 3 ] && exit 1',
    '[ "$rc" -ne 0 ] && echo "Soul secret guard failed (exit $rc) — this git <hook> was NOT '
    'checked" >&2',
    'if [ "<hook>" = pre-push ] && command -v git-lfs >/dev/null 2>&1; then',
    'case $(cat .gitattributes 2>/dev/null) in',
    '*filter=lfs*) printf \'%s\' "$in" | git lfs pre-push "$@" || exit $? ;;',
    'esac',
)
_HAND_RES = tuple(re.compile("^" + re.escape(t).replace(re.escape("<root>"), ".+")
                             .replace(re.escape("<hook>"), "[a-z-]+") + "$")
                  for t in HAND_TEMPLATE_LINES)


def hand_hook_extras(text):
    """The lines of a Soul hand hook that no template version holds (a hand merge)."""
    return [ln.strip() for ln in text.splitlines()
            if ln.strip() and not any(r.match(ln.strip()) for r in _HAND_RES)]
# Folders the existing-store walk never enters (any folder starting "." is skipped too).
WALK_SKIP = ("node_modules", "venv")
WALK_DEPTH = 4

# The wording of the questions that are no setting (a setting's words are in setup_list.py).
# Placeholders: {path} (existing-store, lead), {n} (layout).
QUESTIONS = {
    "vault-link": {
        "text": "Your vault already holds this project's record. Link it here?",
        "options": [
            {"value": "link", "label": "Link it",
             "description": "makes .soul here a link to the vault's copy; nothing is "
                            "committed"},
            {"value": "not-now", "label": "Not now",
             "description": "nothing changes, and nothing else can be set up here until "
                            "it is linked"},
        ],
    },
    "lead": {
        "text": "This repo sits inside the Soul project {path}. Are its plan and handoff kept there?",
        "options": [
            {"value": "{path}", "label": "Yes, kept there",
             "description": "a session here reads the plan and handoff of that project; notes about "
                            "this repo stay here"},
            {"value": "off", "label": "No, kept here",
             "description": "this repo has its own plan and handoff; not asked again"},
        ],
    },
    "sidecar": {
        "text": "This project's record is committed here, but its .soul/ folder (handoff, "
                "private-names list) is only on this disk. Move .soul/ into your vault?",
        "options": [
            {"value": "move", "label": "Move it to the vault",
             "description": "copies .soul/ into your private vault, checks every file, and "
                            "leaves a link here; the record files at the root stay committed"},
            {"value": "keep", "label": "Keep it here",
             "description": "nothing changes and this is not asked again (`/soul-init "
                            "revisit sidecar` asks again)"},
        ],
    },
    "existing-store": {
        "text": "{path} looks like this project's record. Use it?",
        "options": [
            {"value": "use", "label": "Use it",
             "description": "writes a one-line pointer in .soul/; the Soul adds to that "
                            "file, no second copy"},
            {"value": "no", "label": "No",
             "description": "starts a new, empty record in .soul/"},
        ],
    },
    "layout": {
        "text": "{n} working files could move into .ai/ (safe to delete). Review them?",
        "options": [
            {"value": "review", "label": "Review",
             "description": "shows them group by group; nothing moves without your yes"},
            {"value": "leave", "label": "Leave them",
             "description": "remembered; only newly flagged files are asked about"},
        ],
    },
}


class InitError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def _run(cmd, cwd=None, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _git(project, *args):
    """stdout of a git command, stripped, or None when it failed."""
    r = _run(["git", "-C", project, *args])
    return r.stdout.strip() if r is not None and r.returncode == 0 else None


def _git_ok(project, *args):
    r = _run(["git", "-C", project, *args])
    return r is not None and r.returncode == 0


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _item(key, action="none", value=None, date=None, source="none", detail=""):
    return {"key": key, "value": value, "date": date, "source": source, "action": action,
            "detail": detail, "question": None}


def _recorded(key, rec, action="none", detail=""):
    return _item(key, action, rec[0], rec[1], "recorded", detail)


# ---------------------------------------------------------------- answers file

def answers_path(project):
    return os.path.join(project, vaultlib.settings_file(project))


def _shown(path):
    return path.replace(os.sep, "/")


def read_answers(project):
    """(lines without newlines, {key: (value, date)}); the first line of a key wins."""
    text = _read(answers_path(project))
    lines = text.splitlines() if text else []
    out = {}
    for ln in lines:
        m = LINE_RE.match(ln)
        if m and m.group(1) not in out and m.group(2):
            out[m.group(1)] = (m.group(2), m.group(3))
    return lines, out


def _write_answers(project, lines):
    soul = os.path.join(project, ".soul")
    if vaultlib.is_link(soul) and not os.path.exists(soul):
        raise InitError(".soul is a broken link ({}) — fix it first (`vault.py check`); "
                        "nothing written".format(vaultlib.link_target(soul)))
    os.makedirs(soul, exist_ok=True)  # a link to a folder passes: written through it
    path = answers_path(project)
    if not os.path.lexists(path):
        # A clone whose .gitignore still names the old file. Not knowing is no reason to
        # lose the answer: it is written either way.
        with contextlib.suppress(vaultlib.VaultError, OSError):
            vaultlib.ignore_settings(project)
    old = _read(path) or ""
    nl = "\r\n" if "\r\n" in old else "\n"
    rulescopy._replace(os.path.realpath(path), (nl.join(lines) + nl).encode("utf-8"))


def _line(key, value, date):
    return "{} {} {}".format((key + ":").ljust(14), value.ljust(12), date)


# The values each key accepts (the option `value`s the skill records). A value outside
# these would be stored, then read back as "not understood" and asked again forever.
VALUES = {
    "import": ("add", "leave"), "vault-link": ("link",), "sidecar": ("move", "keep"),
    "record": ("git", "local", "vault"),
    "public": ("yes", "no"), "names": ("none", "listed"), "hand-hooks": ("yes", "no"),
    "stage": ("prototype", "pre-release", "released", "not-now"),
    "line-endings": ("yes", "no"), "existing-store": ("use", "no"), "upkeep": ("on", "off"),
    "guard": ("on", "off"),
}
# `triaged <sha>`: every hit was read and none is a real secret. Without it a scan whose
# only hit was a false match stayed "findings", and a later session told the owner the
# history held possible leaked secrets (mining pass 3, SOUL-234).
SCAN_RE = re.compile(r"^(clean|findings|triaged) [0-9a-f]{7,40}$|^declined$")


STEP_FLOOR = 50000  # hooks/upkeep.py reads a smaller number as this one


def validate(key, value):
    """The value `record` stores for `key`, or InitError."""
    if key not in RECORDABLE:
        raise InitError("unknown key {!r} — one of: {}".format(key, ", ".join(RECORDABLE)))
    value = value.strip()
    if not value or "\n" in value or "\r" in value:
        raise InitError("the value must be one non-empty line")
    if key in ("plan", "lead") and value.lower() == "off":  # else: where it is
        value = "off"
    if key == "history-scan" and value == "no":  # the one-member Yes/No question's "No"
        value = "declined"
    if key == "history-scan" and not SCAN_RE.match(value):
        raise InitError("history-scan takes `clean <sha>`, `findings <sha>`, `triaged <sha>` "
                        "or `declined`")
    if key == "upkeep-step" and not (value.isdecimal() and int(value) >= STEP_FLOOR):
        raise InitError("upkeep-step takes a number of tokens from {} up".format(STEP_FLOOR))
    if key in VALUES and value not in VALUES[key]:
        raise InitError("{} takes one of: {} (a vault-link \"Not now\" is not recorded — "
                        "it stays a pending question)".format(key, ", ".join(VALUES[key]))
                        if key == "vault-link" else
                        "{} takes one of: {}".format(key, ", ".join(VALUES[key])))
    return value


def record(project, key, value):
    if key == "plan" and value.strip() == "ask":  # no line is what makes /soul-handoff offer one
        return revisit(project, ["plan"], quiet=True)
    value = validate(key, value)
    lines, _ = read_answers(project)
    if not lines:
        lines = HEADER.splitlines()
    new = _line(key, value, datetime.date.today().isoformat())
    out, done = [], False
    for ln in lines:
        m = LINE_RE.match(ln)
        if m and m.group(1) == key:
            if not done:
                out.append(new)
                done = True
            continue
        out.append(ln)
    if not done:
        out.append(new)
    # A real .soul/ made here beside the vault's copy would be TWO COPIES; the skill
    # links first (vault-link), and "Not now" stays a pending question, not an answer.
    st = vaultlib.check(project)
    if st["state"] == "not-linked" and st["vault_has"]:
        raise InitError("the vault holds this project's record ({}) and nothing links to it "
                        "— link the vault record first; nothing recorded"
                        .format(st["vault_has"]))
    _write_answers(project, out)
    print("recorded in {}: {}".format(_shown(vaultlib.settings_file(project)), new))
    return 0


def rename_settings(project):
    """The `settings` repair, /soul-init's alone: hooks and other tools keep to the name
    that is there, so no file moves under a session that did not ask for it."""
    old, new = (os.path.join(project, p) for p in (vaultlib.OLD_SETTINGS, vaultlib.SETTINGS))
    names = _shown(vaultlib.OLD_SETTINGS), _shown(vaultlib.SETTINGS)
    if not os.path.lexists(old):
        print("nothing to rename: there is no {}".format(names[0]))
        return 0
    if os.path.lexists(new):
        raise InitError(BOTH_SETTINGS)
    try:
        added = vaultlib.ignore_settings(project)
    except vaultlib.VaultError as exc:
        raise InitError("{}. Nothing was renamed.".format(exc))
    known = rulescopy.tracked(project, old)
    os.rename(old, new)
    print("renamed {} to {}; nothing in the file changed".format(*names))
    if added:
        print("git ignored the old name, so it is told to ignore the new one too "
              "(.git/info/exclude)")
    if known:
        print("git tracked the old name: the rename shows as one file deleted and one new, "
              "for the next commit")
        if _git_ok(project, "check-ignore", "-q", "--", vaultlib.SETTINGS):
            print("git ignores the new name, so the answers would leave the repo: add "
                  "`!{}` to .gitignore to keep sharing them".format(names[1]))
    return 0


def _soul_witness(path):
    """Whether a root witness.md is Soul's: the name is an ordinary one elsewhere."""
    text = _read(path) or ""
    return bool(re.search(r"^#.*witness log", text, re.I | re.M) or (
        re.search(r"^\W*ID\W*:", text, re.M) and re.search(r"^\W*WHAT\W*:", text, re.M)))


def soul_signs(project):
    """What says this project already uses Soul: the files, as shown to the owner. The same
    list as the check in skills/soul-capture ("Where it writes")."""
    gate = rulescopy._load("hooks/pre-completion-verify.py")
    out = [".soul/" + n for n in rulescopy.RECORD
           if os.path.isfile(os.path.join(project, ".soul", n))]
    if _soul_witness(os.path.join(project, "witness.md")):
        out.append("witness.md")
    if rulescopy._has_soul_copy(project):
        out.append(rulescopy.COPY)
    for rel in (*IMPORTERS, "AGENTS.override.md"):
        if os.path.dirname(rel) and os.path.realpath(project) == os.path.realpath(
                os.path.expanduser("~")):
            continue  # ~/.claude/CLAUDE.md is the user's own file, for every project
        text = (_read(os.path.join(project, rel)) or "").lower()
        if any(m in text for m in gate._SOUL_MARKERS):
            out.append(_shown(rel))
    return out


def keep_notes(project):
    """/soul-capture's "Just keep notes" (the owner's ruling, 2026-12-14). The answer is
    written before any record file: a lone .soul/witness.md turns the hooks on."""
    soul, settings = os.path.join(project, ".soul"), _shown(vaultlib.SETTINGS)
    top = vaultlib._git_entry(project)[0]
    main = vaultlib.main_project(project)
    places = list(dict.fromkeys(x for x in (
        os.path.realpath(project), top, main, top and vaultlib.main_project(top)) if x))
    if any(rulescopy.is_source_repo(x) for x in places):
        raise InitError("this is the Soul System's own repo; it keeps its own record. "
                        "Nothing written.")
    if vaultlib.is_link(soul):
        raise InitError("{} ({}). Nothing written; /soul-init says what to do.".format(
            ".soul is a link" if os.path.exists(soul) else ".soul is a broken link",
            vaultlib.link_target(soul)))
    if read_answers(project)[1].get("mode", ("",))[0] == "notes":
        print("this project already keeps notes ({}); nothing written".format(settings))
        return 0
    for place in places[1:]:
        if vaultlib.notes_only(place):
            raise InitError("{} already keeps notes: add the entry there. Nothing written "
                            "here.".format(place))
    for place in places:
        signs = soul_signs(place)
        if signs or vaultlib.is_link(os.path.join(place, ".soul")):
            raise InitError("{} already uses Soul ({}). Nothing written.".format(
                "this project" if place == places[0] else place, ", ".join(signs) or ".soul"))
    held = vaultlib.check(project)
    if held["vault_has"]:
        raise InitError("your vault already holds this project's record ({}), and nothing here "
                        "links to it. Nothing written; /soul-init links it.".format(
                            held["vault_has"]))
    def is_ignored():  # every file the notes may be in, not the settings file alone
        got = [vaultlib.ignored(project, os.path.join(".soul", n), ".soul/" + n)
               for n in ("settings.md", *STORES)]
        return None if None in got else all(got)
    ignored = is_ignored()
    if ignored is None and top:
        raise InitError("git cannot be asked whether it ignores .soul/, so the notes might not "
                        "stay private. Nothing written.")
    known = _git(project, "ls-files", "--", ".soul") if top else None
    if known:
        raise InitError("git already tracks {} here. Nothing written: untrack it first, or run "
                        "/soul-init.".format(", ".join(known.splitlines()[:3])))
    if ignored is False:
        vaultlib._add_exclude(project, vaultlib.exclude_line(project, ".soul/"))
        if not is_ignored():
            raise InitError("git does not ignore .soul/ here, even with a line for it in "
                            ".git/info/exclude: one of the project's own ignore rules lists it "
                            "again. No notes file was written.")
    _write_answers(project, HEADER.splitlines() + [
        _line("mode", "notes", datetime.date.today().isoformat())])
    print("this project now keeps notes in .soul/, and the rest of Soul stays off "
          "(`mode: notes` in {})".format(settings))
    print("git ignores .soul/ here, so the notes are only on this computer" if top else
          "this folder is not a git repo, so the notes are only on this computer; if you make "
          "it one, have git ignore .soul/")
    if main:
        print("this is a git worktree: its notes go when the worktree is removed")
    return 0


def end_notes(project, where):
    lines, have = read_answers(project)
    if have.get("mode", ("",))[0] != "notes":
        raise InitError("this project does not only keep notes (no `mode: notes` in {}); "
                        "nothing changed".format(_shown(vaultlib.settings_file(project))))
    _write_answers(project, [ln for ln in lines if not (
        LINE_RE.match(ln) and LINE_RE.match(ln).group(1) == "mode")])
    print("`mode: notes` is out of {}: the completion check is on here now, the secret guard "
          "from the next session; every entry is as it was".format(
              _shown(vaultlib.settings_file(project))))
    if where == "git" and _git_ok(project, "rev-parse", "--is-inside-work-tree"):
        if vaultlib._drop_exclude(project, vaultlib.exclude_line(project, ".soul/")):
            print("took the line for .soul/ out of .git/info/exclude, so git can keep the record")
        if _git_ok(project, "check-ignore", "-q", "--", os.path.join(".soul", "witness.md")):
            print("another ignore rule still covers .soul/: narrow it before the commit")
    return 0


def revisit(project, keys, *, codex=False, quiet=False):
    if codex and set(keys) & set(CLAUDE_INIT_ITEMS):
        raise InitError("Claude import preferences are managed in Claude Code.")
    lines, have = read_answers(project)
    if not have:
        print("nothing recorded in {}".format(_shown(vaultlib.settings_file(project))))
        return 0
    out, removed, kept = [], [], []
    for ln in lines:
        m = LINE_RE.match(ln)
        if m and m.group(2) and not keys and m.group(1) in NOT_ASKED:
            kept.append(ln)
        elif (m and m.group(2) and (not keys or m.group(1) in keys)
                and not (codex and m.group(1) in CLAUDE_INIT_ITEMS)):
            removed.append(ln)
            continue
        out.append(ln)
    for k in keys:
        if k not in have:
            print("not recorded: {}".format(k))
    if removed:
        _write_answers(project, out)
    for ln in removed:
        print("removed: {}".format(ln))
    for ln in kept:
        key = LINE_RE.match(ln).group(1)
        print("kept: {} ({}; `revisit {}` forgets it)".format(ln, NOT_ASKED[key], key))
    if not removed:
        print("nothing removed")
    if any(ln.startswith("lead:") for ln in removed):  # v3.21.0: no --ask for lead
        print("the lead question is asked again at the next /soul-init")
    if not quiet and (not keys or set(keys) - {"lead"}):
        print("inferred answers stay; run status --ask <key> to be asked anyway")
    return 0


# ---------------------------------------------------------------- context

def gather(project):
    c = {"project": project}
    c["answers"] = read_answers(project)[1]
    c["git"] = _git(project, "rev-parse", "--is-inside-work-tree") == "true"
    c["top"] = _git(project, "rev-parse", "--show-toplevel") if c["git"] else None
    c["rules"] = rulescopy.inspect(project)
    old = c["rules"]["files"]  # the files still holding the old rules line
    c["stores"] = [p for p in STORES + tuple(os.path.join(".soul", s) for s in STORES)
                   if os.path.isfile(os.path.join(project, p))]
    copied = c["rules"]["state"] in ("current", "stale", "newer", "edited")
    c["notes"] = c["answers"].get("mode", ("",))[0] == "notes"
    # A project that only keeps notes gets a first setup that already has a record.
    c["fresh"] = c["notes"] or (not old and not copied and not c["stores"])
    # A sidecar link (vault.py link --sidecar): only .soul/ is in the vault; the record
    # stays at the project root, so its state is read there as if nothing were linked.
    c["sidecar"] = (vaultlib.is_link(os.path.join(project, ".soul"))
                    and vaultlib.check(project)["sidecar"])
    v = vaultlib.registered_vault()
    c["where"] = 1 if not v else (0 if vaultlib.is_vault(v) else 3)
    c["vault"] = v if c["where"] == 0 else None
    c["vault_named"] = v
    return c


# ---------------------------------------------------------------- the decisions

BOTH_SETTINGS = (".soul/settings.md and .soul/init.md (its old name) are both here. Soul reads "
                 ".soul/settings.md and ignores the other. Copy over any line you still want, "
                 "then delete .soul/init.md.")


def check_mode(c):
    """`mode: notes`: the project only keeps notes (keep_notes; vault.py notes_only)."""
    p, rec = c["project"], c["answers"].get("mode")
    if not rec:
        if vaultlib.notes_only(p):
            return _item("mode", "stop", detail="This is a git worktree of a project that only "
                         "keeps notes. Run /soul-init in its main checkout: {}.".format(
                             vaultlib.main_project(p)))
        return None
    it = _item("mode", "none", rec[0], rec[1], "recorded")
    it["notice"] = True
    if not c["notes"]:
        it["value"] = None
        it["detail"] = ("The recorded value {!r} is not understood, so all of Soul is on here. "
                        "Only `mode: notes` means notes only; any other `mode:` line can be "
                        "deleted.".format(rec[0]))
        return it
    it["detail"] = ("This project only keeps notes: entries go into .soul/, and Soul's rules, "
                    "checks, secret guard and reminders are off. The setup below would turn "
                    "them on and keep every entry. \"Not now\" leaves it as it is.")
    old = [s for s in soul_signs(p) if not s.startswith(".soul/") and s != "witness.md"]
    if old:
        it["detail"] += (" One thing does not fit: {} still name{} Soul. Soul's hooks stay off, "
                         "but Claude Code reads {} itself. Set up the rest, or take Soul out of "
                         "{}.".format(", ".join(old), "s" if len(old) == 1 else "",
                                      *["that file" if len(old) == 1 else "those files"] * 2))
    return it


def check_settings(c):
    """The answers file's name: settings.md since 4.0.0 (`rename_settings`)."""
    p = c["project"]
    old, new = (os.path.lexists(os.path.join(p, f))
                for f in (vaultlib.OLD_SETTINGS, vaultlib.SETTINGS))
    if not old:
        return None
    if new:  # merging them would be a guess about which answer is the owner's latest
        it = _item("settings", "none", detail=BOTH_SETTINGS)
        it["notice"] = True
        return it
    path = os.path.join(p, vaultlib.OLD_SETTINGS)
    where = ("it is in your vault" if vaultlib.is_link(os.path.join(p, ".soul"))
             else rulescopy.TRACKED[rulescopy.tracked(p, path)])
    return _item("settings", "repair", "init.md", None, "inferred",
                 "Your saved answers are in .soul/init.md, a name Soul no longer uses for new "
                 "projects ({}). Rename it to .soul/settings.md (`init-status.py "
                 "rename-settings`; skill: settings).".format(where))


def check_import(c):
    """Soul's rules in this project: the copy at .claude/rules/soul.md (tools/rules-copy.py
    works out its state; docs/adr/0002-rules-copy.md)."""
    rec = c["answers"].get("import")
    st, files = c["rules"]["state"], c["rules"]["files"]
    detail = " ".join(x for x in (c["rules"]["dead"], c["rules"]["detail"]) if x)
    detail = detail[0].upper() + detail[1:]
    if rec and rec[0] == "leave" and st in ("old-import", "left"):
        # The owner's no holds over an old line too: it is theirs to take out.
        return _recorded("import", rec, detail=detail)
    # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
    if files and st in ("old-import", "missing", "stale", "current", "newer"):
        return _item("import", "repair", ", ".join(files), None, "inferred",
                     "{} Write the copy, then take the old line out (`rules-copy.py migrate`; "
                     "skill: import).".format(detail))
    if st in ("missing", "stale"):
        return _item("import", "repair", detail=detail + " Write the rules copy "
                     "(`rules-copy.py write`; skill: import).")
    if st in ("edited", "foreign", "unsafe"):
        # Nothing to repair or ask: only the owner can settle it, so the line is marked
        # for them rather than left among the settled ones.
        it = _item("import", detail=detail)
        it["notice"] = True
        return it
    return _item("import", "none", rulescopy.COPY if st != "source-repo" else st, None,
                 "inferred", detail)


def _vault_holds(c, target):
    """True when this machine's vault is present and holds this project's record — by
    the broken link's own key (<vault>/projects/<key>/soul) or by vault_match."""
    v = c["vault"]
    if not v:
        return False
    t = os.path.normpath(target or "")
    keys = {os.path.basename(os.path.dirname(t))} if os.path.basename(t) == "soul" else set()
    keys.add(vaultlib.vault_match(c["project"], v))
    return any(os.path.isdir(os.path.join(v, "projects", k, "soul")) for k in keys if k)


def check_vault_link(c):
    soul = os.path.join(c["project"], ".soul")
    if not vaultlib.is_link(soul) and c["where"] == 1:
        return None
    if c["where"] == 3 and not vaultlib.is_link(soul):
        return _item("vault-link", "stop", detail="This machine names a vault at {} but it is "
                     "not there — clone the vault to that path first; do not scaffold a "
                     "record (skill: vault-link).".format(c["vault_named"]))
    st = vaultlib.check(c["project"])
    rec = c["answers"].get("vault-link")
    line = vaultlib.check_line(st)
    if st["state"] == "linked":
        return _item("vault-link", "none", "linked", None, "inferred", line)
    if st["state"] == "broken":
        # Re-linking needs the vault here AND holding this record; anything else has
        # nothing to link to, so the run stops rather than offer a repair that fails.
        if not _vault_holds(c, st["target"]):
            d = ("the .soul link points at {}, which is missing — clone the vault there (or "
                 "to the path in ~/.config/soul/vault) and re-run.".format(st["target"]))
            if c["vault"]:
                d += " The vault at {} holds no record for this project.".format(c["vault"])
            return _item("vault-link", "stop", "broken", None, "inferred", d)
        return _item("vault-link", "repair", "broken", None, "inferred", line + " Never "
                     "scaffold over it or remove the link (skill: vault-link).")
    if st["state"] == "two-copies":
        return _item("vault-link", "stop", "two-copies", None, "inferred", line)
    if st["vault_has"]:
        if rec and rec[0] == "not-now":
            return _recorded("vault-link", rec, detail="You chose not to link the vault's "
                             "record ({}) here.".format(st["vault_has"]))
        return _item("vault-link", "ask", detail=line)
    return _item("vault-link", "none", "not linked", None, "inferred",
                 "A vault is named ({}); this project's record is not in it.".format(c["vault"]))


def check_sidecar(c):
    """Offer `vault.py link --sidecar` only where it fits (the owner's call, v3.6.3): the
    record is committed at the root, a real .soul/ beside it holds only private files
    (handoff, private-names list) kept on this disk alone, and this machine's vault is
    here with no record for the project. Anything else is a different move, or none."""
    p = c["project"]
    soul = os.path.join(p, ".soul")
    if vaultlib.is_link(soul) or not os.path.isdir(soul) or c["where"] != 0 or not c["git"]:
        return None
    if vaultlib.check(p)["vault_has"] or vaultlib._holds_record(soul):
        return None
    # Narrow (the owner's call): only a .soul/ holding a private file worth keeping. One
    # holding just the gate's log and settings.md has nothing the vault would add.
    if not any(os.path.isfile(os.path.join(soul, n)) for n in SIDECAR_FILES):
        return None
    root = [s for s in c["stores"] if os.sep not in s]
    tracked = set((_git(p, "ls-files", "--", *root) or "").splitlines()) if root else set()
    if not root or not tracked.issuperset(root) or _git(p, "ls-files", "--", ".soul"):
        return None
    rec = c["answers"].get("sidecar")
    if rec and rec[0] == "keep":
        return _recorded("sidecar", rec, detail="You chose to keep .soul/ on this disk.")
    return _item("sidecar", "ask", detail="The record stores ({}) are tracked; .soul/ is not, "
                 "and the vault at {} holds no record for this project."
                 .format(", ".join(root), c["vault"]))


NEITHER = ("The record stores are neither tracked nor ignored — one `git add -A` would "
           "commit them.")


def _record_state(c):
    """Where the record actually is: linked · empty · nogit · tracked · ignored · neither."""
    p = c["project"]
    stores = c["stores"]
    if c["sidecar"]:  # git refuses paths through the link, so only the root stores count
        stores = [s for s in stores if not s.startswith(".soul" + os.sep)]
    elif vaultlib.is_link(os.path.join(p, ".soul")):
        return "linked"
    if not stores:
        return "empty"
    if not c["git"]:
        return "nogit"
    if _git(p, "ls-files", "--", *stores):
        return "tracked"
    if all(_git_ok(p, "check-ignore", "-q", "--", s) for s in stores):
        return "ignored"
    return "neither"


def _infer_record(c, state):
    if state == "linked":
        return "vault", "`.soul` links into the vault."
    if state == "empty":
        return None, "No record stores (witness.md, ideas.md) yet."
    if state == "nogit":
        return "local", "Not a git repo: the record exists only on this machine."
    if state == "tracked":
        if c["sidecar"] and _git_ok(c["project"], "check-ignore", "-q", "--", ".soul"):
            return "git", ("The record stores are tracked at the project root; .soul/ is an "
                           "ignored link into the vault (a sidecar).")
        if _git_ok(c["project"], "check-ignore", "-q", "--", ".soul/handoff.md"):
            return "git", "The record stores are tracked and .soul/handoff.md is ignored."
        return None, "The record stores are tracked, but .soul/handoff.md is not ignored."
    if state == "ignored":
        return "local", "git ignores the record stores: they stay on this machine."
    return None, NEITHER


def check_record(c, vault_item, public):
    state = _record_state(c)
    val, why = _infer_record(c, state)
    rec = c["answers"].get("record")
    if rec:
        # A recorded answer never hides the real state: the files are read every run and
        # a disagreement is a repair (the skill asks before changing tracked files).
        v = rec[0]
        linked = state == "linked"
        if v == "vault" and not linked:
            extra = (" " + NEITHER) if state == "neither" else ""
            if vault_item and vault_item["action"] != "none":
                return _recorded("record", rec, detail="Recorded vault; settle vault-link "
                                 "first." + extra)
            if not c["vault"]:
                return _item("record", "ask", v, rec[1], "recorded", "Recorded vault, but "
                             "this machine names no vault." + extra)
            return _recorded("record", rec, "repair", (
                "Recorded vault, but the record is not in it yet — " +
                ("scaffold it (skill: the scaffold), then " if not c["stores"] else "") +
                "move it into the vault (skill: the vault move)." + extra))
        if state == "empty":
            return _recorded("record", rec, "repair", "Recorded {}, but no record stores "
                             "exist yet — scaffold them (skill: the scaffold).".format(v))
        if v == "local" and state == "tracked":
            return _recorded("record", rec, "repair", "recorded local, but the record is "
                             "tracked — untrack it (`git rm --cached`) and ignore `.soul/`.")
        if v == "git" and state == "neither":
            return _recorded("record", rec, "repair", "recorded git, but the record is not "
                             "committed — commit it.")
        if v == "git" and state == "ignored":
            return _recorded("record", rec, "repair", "recorded git, but git ignores the "
                             "record — narrow the ignore rule and commit it (skill: record).")
        if state == "neither":
            return _recorded("record", rec, "repair", "recorded {}, but {}".format(
                v, NEITHER[0].lower() + NEITHER[1:]))
        note = "" if val in (None, v) else " (the files now look like {})".format(val)
        return _recorded("record", rec, detail="Recorded {}.{}".format(v, note))
    if c["notes"] and state in ("ignored", "nogit", "neither"):
        return _item("record", "ask", detail="The notes are only on this computer so far. "
                     "Every entry is kept, wherever you choose.")
    if val:
        return _item("record", "none", val, None, "inferred", why)
    if public is None:
        why += " Whether the repo is public is unknown."
    return _item("record", "ask", detail=why)


def _infer_public(c):
    p = c["project"]
    if not c["git"]:
        return None, "Not a git repo."
    if not _git(p, "remote"):
        return None, "No git remote, so visibility is unknown."
    if os.environ.get("SOUL_INIT_NO_GH") or not shutil.which("gh"):
        return None, "gh is not available, so visibility is unknown."
    r = _run(["gh", "repo", "view", "--json", "visibility", "-q", ".visibility"], cwd=p,
             timeout=10)
    out = r.stdout.strip().upper() if r is not None and r.returncode == 0 else ""
    if out == "PUBLIC":
        return "yes", "GitHub says the repo is public."
    if out in ("PRIVATE", "INTERNAL"):
        return "no", "GitHub says the repo is {}.".format(out.lower())
    return None, "gh could not tell whether the repo is public."


def check_public(c):
    # A fact, never a question (v3.13.0, SOUL-I092). "Is this repo public, or will it
    # be?" wrote nothing, and the owner asked twice what it did. SOUL-202's concern (a
    # public repo publishes a committed log) is kept by the git option's own text, which
    # says so for every visibility. Still read: a recorded `public: no` (or GitHub saying
    # private) makes git the suggested record answer.
    rec = c["answers"].get("public")
    if rec:
        return _recorded("public", rec, detail="Recorded.")
    v, why = _infer_public(c)
    return _item("public", "none", v, None, "inferred" if v else "none", why)


def check_names(c):
    rec = c["answers"].get("names")
    if os.path.isfile(os.path.join(c["project"], ".soul", "private-names.txt")):
        return _item("names", "none", "listed", None, "inferred",
                     "This project's private names are in .soul/private-names.txt.")
    if rec and rec[0] == "listed":
        return _item("names", "ask", rec[0], rec[1], "recorded", "Recorded listed, but "
                     ".soul/private-names.txt is missing on this machine.")
    if rec:
        return _recorded("names", rec, detail="No names beyond the global list "
                         "(~/.claude/soul-private-names.txt).")
    return _item("names", "ask", detail="No private-name list for this project.")


def check_hand_hooks(c):
    if not c["git"]:
        return None
    r = _run([sys.executable, GUARD, "--own-hooks-dir", c["project"]])
    d = r.stdout.strip() if r is not None and r.returncode == 0 else ""
    if not d:
        return _item("hand-hooks", detail="Could not find this repo's own hooks folder.")
    soul, foreign, free, dead, merged, no_lfs = [], [], [], [], [], []
    attrs = _read(os.path.join(c["top"] or c["project"], ".gitattributes")) or ""
    uses_lfs = "filter=lfs" in attrs and shutil.which("git-lfs")
    for h in HOOKS:
        text = _read(os.path.join(d, h))
        if text is None:
            free.append(h)
        elif HOOK_MARK in text:
            soul.append(h)
            extra = hand_hook_extras(text)
            g = GUARD_RE.search(text)  # a pinned plugin path dies at the next update
            if g and not os.path.isfile(os.path.expanduser(g.group(1))):
                (merged if extra else dead).append(h)
            elif h == "pre-push" and uses_lfs and not extra and "git lfs pre-push" not in text:
                no_lfs.append(h)  # LFS was installed after this hook took its slot
        else:
            who = "git-lfs" if re.search(r"git[ -]lfs", text) else "another tool"
            foreign.append("{} is held by {}, so hand {} are not checked at that step.".format(
                h, who, "pushes" if h == "pre-push" else "commits"))
    held = (" " + " ".join(foreign)) if foreign else ""
    c["soul_hooks"] = soul  # for the list: what is installed, whatever the answer
    if os.name == "nt" and not soul:
        # The hook runs `python3`, the Store placeholder there; checked before a recorded yes,
        # which a record cloned from Linux can carry (review, 2026-12-14).
        return _item("hand-hooks", detail="Checking commits you make yourself is not available "
                     "on Windows without WSL." + held)
    rec = c["answers"].get("hand-hooks")
    if rec and rec[0] == "no":
        return _recorded("hand-hooks", rec, detail="You chose not to check hand commits." + held)
    if soul or (rec and rec[0] == "yes"):
        src = ("recorded", rec[1]) if rec else ("inferred", None)
        fix = []
        if free:
            fix.append("Install the missing Soul hook(s) {} in {} (skill: hand-hooks).".format(
                ", ".join(free), d))
        if dead:
            fix.append("Soul hook(s) {} point at a missing plugin path — rewrite them with the "
                       "current root (skill: hand-hooks).".format(", ".join(dead)))
        if merged:
            fix.append("Soul hook(s) {} point at a missing plugin path and also hold lines "
                       "merged by hand — rewrite only the guard= line and keep the rest "
                       "(skill: hand-hooks).".format(", ".join(merged)))
        if no_lfs:
            fix.append("The Soul pre-push does not run `git lfs pre-push` and this repo uses "
                       "Git LFS, so hand pushes skip the LFS upload — rewrite it with the "
                       "current template (skill: hand-hooks).")
        if fix:
            return _item("hand-hooks", "repair", "yes", src[1], src[0], " ".join(fix) + held)
        return _item("hand-hooks", "none", "yes", src[1], src[0],
                     "Soul hooks in {}: {}.".format(d, ", ".join(soul) or "none") + held)
    if not free:
        return _item("hand-hooks", detail="Every hook slot is taken by another tool." + held)
    return _item("hand-hooks", "ask", detail="No Soul hooks in {}; commits made by hand are "
                 "not checked.".format(d) + held)


# Files /soul-init itself writes. A later commit touching only these is not new work
# to scan: recording the scan, then committing init's own edits (an old line taken out,
# a stage block, an ignore line), must not make the next run ask again.
INIT_FILES = (".soul/settings.md", ".soul/init.md", "CLAUDE.md", ".claude/CLAUDE.md",
              "AGENTS.md", ".gitignore")


def _commits_since(project, sha):
    """Commits after `sha` that change anything but INIT_FILES; None when `sha` is not
    in this history."""
    full = _git(project, "rev-parse", "--verify", "--quiet", sha + "^{commit}")
    if not full or not _git_ok(project, "merge-base", "--is-ancestor", full, "HEAD"):
        return None
    n = _git(project, "rev-list", "--count", full + "..HEAD", "--", ".",
             *(":(exclude){}".format(f) for f in INIT_FILES))
    return int(n) if n and n.isdigit() else None


def check_history_scan(c):
    if not c["git"]:
        return None
    p = c["project"]
    if not _git(p, "rev-parse", "--verify", "--quiet", "HEAD"):
        return _item("history-scan", detail="No commits yet — nothing to scan.")
    rec = c["answers"].get("history-scan")
    stale = "History never scanned for leaked secrets."
    if rec:
        word, _, sha = rec[0].partition(" ")
        sha = sha.strip()
        if word == "declined":
            return _recorded("history-scan", rec, detail="You declined the history scan.")
        if word in ("clean", "findings", "triaged") and sha:
            # Offered once (the owner, 2026-10-26, v3.6.1): re-offering after every new
            # commit asked on almost every run of an active repo, and the secret guard
            # already checks each new commit as it is made. `--ask history-scan` (or
            # /soul-init revisit history-scan) scans again.
            n = _commits_since(p, sha)
            since = ("; {} commit(s) since — `/soul-init revisit history-scan` scans "
                     "again".format(n) if n else "")
            how = ": hits checked, none real" if word == "triaged" else " ({})".format(word)
            return _recorded("history-scan", rec, detail="Scanned at {}{}{}.".format(
                sha, how, since))
        else:
            stale = "The recorded value {!r} is not understood.".format(rec[0])
    value, date, src = (rec[0], rec[1], "recorded") if rec else (None, None, "none")
    if not shutil.which("gitleaks"):
        return _item("history-scan", "none", value, date, src, stale + " The scan cannot run "
                     "until gitleaks is installed.")
    return _item("history-scan", "ask", value, date, src, stale)


def _old_stage_text(lines, stage):
    """True when the Stage block that starts at lines[0] still has its stage's old test rule."""
    ends = [n for n, ln in enumerate(lines) if ln.strip() == STAGE_END]
    old = OLD_TEST_RULE.get(stage)
    return bool(ends and old) and old in " ".join(" ".join(lines[:ends[0]]).split())


def check_stage(c, *, codex=False):
    # Every instruction file: /soul-stage writes root CLAUDE.md (AGENTS.md in a Codex-only
    # project; CLAUDE.local.md when the wiring is there), which need not be the file
    # an old Mind import is in.
    # Codex reads the same files in the same order, so a Stage kept in CLAUDE.local.md
    # is found and never asked again into a tracked CLAUDE.md (review of the Codex
    # branch); a non-empty AGENTS.override.md takes AGENTS.md's place, because Codex
    # loads it instead of AGENTS.md (read last, AGENTS.md's line won: scoped check,
    # 2026-12-07). Fence: tools/test_init_status.py (Codex stage cases).
    p = c["project"]
    files = IMPORTERS
    if codex and (_read(os.path.join(p, "AGENTS.override.md")) or "").strip():
        files = tuple("AGENTS.override.md" if f == "AGENTS.md" else f for f in IMPORTERS)
    phase = None
    for f in files:
        lines = (_read(os.path.join(p, f)) or "").splitlines()
        for n, ln in enumerate(lines):
            m = STAGE_RE.match(ln)
            if m:
                item = _item("stage", "none", m.group(1), None, "inferred",
                             "{} declares the stage.".format(f))
                if _old_stage_text(lines[n:], m.group(1)):
                    item["notice"] = True
                    item["detail"] = ("{0} has the {1} rules from before 4.0.0; the new ones say "
                                      "which tests to keep and when to delete them. "
                                      "`/soul-stage {1}` updates the block and keeps your "
                                      "answers.".format(f.replace(os.sep, "/"), m.group(1)))
                return item
            if phase is None and PHASE_RE.match(ln):
                phase = f
    note = (" {}: a hand-written **Phase:** block exists — show it before asking."
            .format(phase) if phase else "")
    rec = c["answers"].get("stage")
    if rec and rec[0] == "not-now":
        return _recorded("stage", rec, detail="No stage chosen — treated as released until "
                         "you choose (/soul-stage)." + note)
    if rec:
        names = [f.replace(os.sep, "/") for f in files]
        locations = ", ".join(names[:-1]) + " or " + names[-1]
        return _item("stage", "ask", rec[0], rec[1], "recorded",
                     "Recorded {}, but no **Stage:** line is in {}.".format(rec[0], locations) + note)
    return _item("stage", "ask", detail="No **Stage:** line; treated as released." + note)


def check_layout(c):
    if c["fresh"]:
        return None
    r = _run([sys.executable, LAYOUT, "scan", c["project"], "--json"], timeout=120)
    try:
        cands = json.loads(r.stdout)["candidates"]
    except (AttributeError, ValueError, KeyError, TypeError):
        return _item("layout", detail="The layout scan did not run{}.".format(
            ": " + r.stderr.strip().splitlines()[-1] if r is not None and r.stderr.strip()
            else ""))
    n = len([x for x in cands if x.get("path") not in LAYOUT_SKIP])
    if not n:
        return _item("layout", "none", "clean", None, "inferred", "No working files flagged.")
    it = _item("layout", "ask", detail="{} files flagged — run the layout-cleanup flow (skill "
               "`layout`).".format(n))
    it["count"] = n
    return it


def _eol_need(f):
    """(none|repair|ask, sentence) for one repo's line endings, from its eol.facts."""
    if f["rule"] and not f["committed"] and not f["working"]:
        return "none", "The rule is in place and every file is LF."
    n = len(f["working"])
    if f["rule"] and not f["committed"]:
        return "repair", ("The rule is in place; {} working cop{} CRLF — rewrite to LF with "
                          "`eol.py fix` (no commit needed).".format(
                              n, "y is" if n == 1 else "ies are"))
    return "ask", "Rule {}; {} file(s) committed with CRLF; {} working cop{} CRLF.".format(
        "present" if f["rule"] else "missing", len(f["committed"]), n,
        "y" if n == 1 else "ies")


def _vault_top(c):
    """The git top of the vault `.soul` links into, when it is a repo other than this one."""
    soul = os.path.join(c["project"], ".soul")
    if not vaultlib.is_link(soul) or not os.path.isdir(soul):
        return None
    top = _git(os.path.realpath(soul), "rev-parse", "--show-toplevel")
    if not top or (c["top"] and os.path.realpath(top) == os.path.realpath(c["top"])):
        return None
    return top


def check_line_endings(c):
    # The vault is a second repo the record is written into, so it is checked too
    # (SOUL-219: about 114 vault files rewritten by hand).
    repos = []
    if c["git"] and c["top"]:
        repos.append(("project", c["top"]))
    vtop = _vault_top(c)
    if vtop:
        repos.append(("vault", vtop))
    if not repos:
        return None
    needs, facts = [], {}
    for name, top in repos:
        try:
            facts[name] = eol.facts(top)
            needs.append((name,) + _eol_need(facts[name]))
        except eol.EolError as exc:
            return _item("line-endings", detail="The line-ending check failed ({}): {}"
                         .format(name, exc))
    fixing = [n for n, a, _ in needs if a != "none"]
    c["eol"] = {"files": sum(len(facts[n]["committed"]) for n in fixing)}
    vault = len(repos) > 1

    def say(rows):
        return " ".join(("{}: {}".format(n.capitalize(), d) if vault else d)
                        for n, _, d in rows)

    acting = [r for r in needs if r[1] != "none"]
    if not acting:
        return _item("line-endings", "none", "ok", None, "inferred", say(needs))
    which = (" Needs it: {}.".format("both" if len(acting) == 2 else acting[0][0])
             if vault else "")
    rec = c["answers"].get("line-endings")
    declined = bool(rec and rec[0] == "no")
    if any(r[1] == "ask" for r in acting) and not declined:
        return _item("line-endings", "ask", detail=say(needs) + which)
    if any(r[1] == "repair" for r in acting) and not declined:
        return _item("line-endings", "repair", detail=say(needs) + which)
    return _recorded("line-endings", rec, detail="You chose not to add the rule. "
                     + say(needs) + which)


def check_mind(c):
    """The Mind loads through Soul's rules copy, which imports it (rules-copy.py; ADR 0002,
    2026-12-15). Soul adds no line for it to the user's instruction files: where the copy
    is not in use and no line loads the Mind, a notice gives the line to add by hand."""
    p, rules = c["project"], c["rules"]
    have = rulescopy.mind(p)
    if not have:
        return None
    st = rules["state"]
    left = st != "source-repo" and rulescopy._left(p)
    # The copy's own state, as `migrate` reads it: an old rules line hides it.
    own = rulescopy.copy_state(p)[0] if st == "old-import" else st

    def notice(detail):
        it = _item("mind", detail=detail)
        it["notice"] = True
        return it

    # Old-line support: remove in 5.0 (ADR 0002, 2026-12-15).
    # `migrate` is offered only where it can run: the states check_import offers it in,
    # never beside `import: leave`, and a newer copy only when it imports the Mind itself.
    files = rules["mind_files"]
    if files and not left and (own in ("missing", "stale", "current") or (
            own == "newer" and rulescopy._loads_mind(p, have))):
        return _item("mind", "repair", ", ".join(files), None, "inferred",
                     "{} load{} {} by an old line; Soul's rules copy, {}, loads it instead. "
                     "Write the copy, then take the old line out (`rules-copy.py migrate`; "
                     "skill: import).".format(" and ".join(files), "s" if len(files) == 1
                                              else "", have, rulescopy.COPY))
    mine = list(dict.fromkeys(files + rules["mind_kept"]))
    if mine:
        return notice("The project's Mind, {}, is loaded by your own line in {}; Soul leaves "
                      "that line alone.".format(have, " and ".join(mine)))
    if (left or own == "edited") and not rulescopy._loads_mind(p, have):
        return notice("Soul's rules file is not in use here ({}), so nothing loads the "
                      "project's Mind, {}. To load it, add the line `@{}` to CLAUDE.md "
                      "yourself.".format("you chose to leave it out" if left else
                                         "it was changed by hand", have, have))
    if st in ("missing", "stale"):
        return _item("mind", "repair", have, None, "inferred", "{} is not loaded yet: Soul's "
                     "rules copy, {}, loads it (`rules-copy.py write`; skill: import)."
                     .format(have, rulescopy.COPY))
    return None


def _walk_stores(project):
    """`*ideas*.md` / `*witness*.md` below the root, found on disk (untracked, or no git)."""
    out = []
    for dirpath, dirs, files in os.walk(project):
        rel = os.path.relpath(dirpath, project)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in WALK_SKIP
                         and depth < WALK_DEPTH)
        if depth == 0:
            continue  # root stores are c["stores"]
        for f in sorted(files):
            if f.lower().endswith(".md") and re.search(r"ideas|witness", f, re.I):
                out.append(os.path.join(rel, f).replace(os.sep, "/"))
    return out


def check_existing_store(c):
    if c["stores"]:
        return None
    out = (_git(c["project"], "ls-files", "--", "*ideas*.md", "*witness*.md") or ""
           if c["git"] else "")
    found = [x for x in out.splitlines() if "/" in x and not x.startswith(".soul/")
             and re.search(r"ideas|witness", os.path.basename(x), re.I)]
    if not found:
        found = _walk_stores(c["project"])
    if os.path.realpath(c["project"]) == os.path.realpath(ROOT):
        # The Soul System's own doctrine (operations/witness-log-format.md) is no record.
        found = [x for x in found if not x.startswith("operations/")]
    if not found:
        return None
    rec = c["answers"].get("existing-store")
    if rec and rec[0] == "no":
        return _recorded("existing-store", rec, detail="You said {} is not the record."
                         .format(found[0]))
    if rec and rec[0] == "use":  # answered; the pointer is written in step 4
        return _recorded("existing-store", rec, "repair", "Recorded use; write the .soul/ "
                         "pointer to {} (skill: existing-store).".format(found[0]))
    it = _item("existing-store", "ask", detail="Found outside the root and .soul/: {}."
               .format(", ".join(found)))
    it["path"] = found[0]
    return it


def check_upkeep(c):
    # Read as hooks/upkeep.py reads it: stripped, lower-cased, on/off only. Anything
    # else is not understood: asked again here, and the hook stays on.
    rec = c["answers"].get("upkeep")
    value = rec[0].strip().lower() if rec else None
    if value in VALUES["upkeep"]:
        return _item("upkeep", "none", value, rec[1], "recorded",
                     "Upkeep runs on its own." if value == "on"
                     else "Upkeep is off: /soul-next reminds; nothing is saved or refreshed by itself.")
    if rec:
        return _item("upkeep", "ask", detail="The recorded value {!r} is not understood; "
                     "until it is answered, upkeep stays on.".format(rec[0]))
    return _item("upkeep", "ask", detail="Not asked yet; until then it is on.")


def check_guard(c):
    """The secret guard: on unless the project says `guard: off`. hooks/secret-guard.py says
    what it goes by, so this never shows an answer the guard does not follow."""
    if c["notes"]:  # off with the rest of Soul
        return None
    rec = c["answers"].get("guard")
    value = rec[0].strip() if rec else None

    def notice(detail):
        it = _item("guard", "none", detail=detail)
        it["notice"] = True
        return it
    if rec and value not in VALUES["guard"]:
        return notice("The recorded value {!r} is not understood, so the secret guard stays "
                      "on. `/soul-init revisit guard` asks again.".format(rec[0]))
    spec = importlib.util.spec_from_file_location("soul_secret_guard", GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    folder, off = guard.session_folder_off(c["project"], guard._gate())
    if value == "off" and folder and not off:
        return notice("`guard: off` here has no effect: the secret guard goes by the top "
                      "folder of this repo ({}), and it is on there.".format(
                          guard.repo_root(c["project"])))
    if off and value != "off":
        return _item("guard", "none", "off", None, "recorded",
                     "The secret guard is off here: `guard: off` in {}.".format(off))
    if value:
        return _item("guard", "none", value, rec[1], "recorded",
                     "The secret guard checks commits and pushes here." if value == "on"
                     else "The secret guard is off here: commits and pushes are not checked.")
    if c.get("codex"):  # an opt-in there (operations/secret-guard.md), not on by default
        return None
    return _item("guard", "none", "on", None, "default",
                 "The secret guard checks the commits and pushes Claude makes here; "
                 "`/soul-init revisit guard` turns it off.")


def check_step(c):
    """`upkeep-step:`, read as hooks/upkeep.py reads it: a number, else the usual 200,000."""
    rec = c["answers"].get("upkeep-step")
    if not rec:
        return None
    if not rec[0].strip().isdecimal():
        it = _item("upkeep-step", detail="The recorded value {!r} for Save after is not a number, so "
                   "Soul goes by 200,000 tokens.".format(rec[0]))
        it["notice"] = True
        return it
    return _item("upkeep-step", "none", str(max(int(rec[0]), STEP_FLOOR)), rec[1], "recorded",
                 "Soul saves after this many tokens of new conversation.")


def check_plan(c):
    # v3.16.0 (SOUL-I101): never a question here. No line means /soul-handoff offers a
    # plan.md once; it records the answer: `off`, or where the plan lives outside Soul.
    rec = c["answers"].get("plan")
    if not rec:
        return None
    value = rec[0].strip()
    if value.lower() == "off":
        it = _item("plan", "none", "off", rec[1], "recorded",
                   "No plan.md here; /soul-handoff does not offer one.")
        it["missing"] = False
        return it
    # v3.19.0 (Q36): a path (anything without `://`) is checked from the project root;
    # a link is never fetched or checked. Missing: the plan was moved or renamed, and
    # /soul-handoff asks the owner where it went.
    missing = "://" not in value and not os.path.exists(
        os.path.join(c["project"], os.path.expanduser(value)))
    detail = ("The plan is kept outside Soul ({}); the handoff file points there and Soul "
              "never edits it.".format(value))
    if missing:
        detail += (" {} is not there: /soul-handoff asks where the plan went (record "
                   "the new place, or off).".format(value))
    it = _item("plan", "none", value, rec[1], "recorded", detail)
    it["missing"] = missing
    return it


def _outer_project(project):
    """The nearest folder above whose .soul holds a record, or None. A session started inside an
    inner repo loaded its own months-old handoff and Mind while the lead's record held the work
    (SENSOR-BED's report, 2026-12-08)."""
    d = os.path.dirname(os.path.realpath(project))
    while True:
        if os.path.lexists(os.path.join(d, ".soul")) and any(
                os.path.isfile(os.path.join(d, *p)) for p in (
                    (".soul", "witness.md"), (".soul", "ideas.md"), ("witness.md",), ("ideas.md",))):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def check_lead(c):
    # v3.21.0 (SOUL-I107): asked once, in a repo inside another Soul project: `off`, or the path of
    # the lead repo that keeps this repo's plan and handoff cursor (a relative path is read from the
    # project; a leading `~` is the home folder, as for `plan:`).
    rec = c["answers"].get("lead")
    if not rec:
        outer = c["git"] and c["top"] and os.path.realpath(c["top"]) == os.path.realpath(
            c["project"]) and _outer_project(c["project"])
        if not outer:
            return None
        it = _item("lead", "ask", detail="{} is a Soul project and this repo is inside it.".format(outer))
        it["path"] = os.path.relpath(outer, os.path.realpath(c["project"])).replace(os.sep, "/")
        return it
    value = rec[0].strip()
    if value.lower() == "off":
        it = _item("lead", "none", "off", rec[1], "recorded",
                   "This repo keeps its own plan and handoff file.")
        it["missing"] = False
        return it
    missing = not os.path.isdir(os.path.join(c["project"], os.path.expanduser(value)))
    detail = ("This repo's plan and handoff file are kept by the lead repo {}; its own "
              "record keeps the entries about this repo.".format(value))
    if missing:
        detail += " {} is not there: record where the lead repo is, or off.".format(value)
    it = _item("lead", "none", value, rec[1], "recorded", detail)
    it["missing"] = missing
    return it


# ---------------------------------------------------------------- questions and rounds

def render_question(key, public=None, path=None, n=None):
    """One question for AskUserQuestion: a setting asked again by name, or one of QUESTIONS."""
    s = listing.get(key)
    if s:
        text = "{}. {}".format(s["name"], s["what"])
        opts = [{"value": v, "label": label, "description": what} for v, label, what in s["choices"]]
        rec = next((i for i, o in enumerate(opts) if o["value"] == s["default"]), None)
        if key == "record":  # git is suggested only in a repo known to be private
            rec = 0 if public == "no" else None
        elif key in ("stage", "hand-hooks", "history-scan"):  # an offer, or known to the owner alone
            rec = None
        elif key == "names" and public == "yes":  # in public, no default
            text += " This repo is public, and so is a name committed here."
            rec = None
    else:
        q = QUESTIONS[key]
        text, opts = q["text"], [dict(o) for o in q["options"]]
        # whether .soul/ goes to the vault, and where a plan is kept, is the owner's
        rec = None if key in ("sidecar", "lead") else 0
    fill = lambda x: x.replace("{path}", str(path)).replace("{n}", str(n))
    opts = [dict(o, value=fill(o["value"])) for o in opts]
    return {"text": fill(text), "options": opts, "multi": False, "recommended": rec}


# Keys --ask may force: a choice the owner can sensibly make again. The rest (vault-link,
# existing-store, layout) are asked only when the files call for it: forcing them asks about
# something that is not there.
FORCEABLE = tuple(s["key"] for s in listing.SETTINGS if s["key"] != "plan")

# Each repair in everyday words, then its explanation.
REPAIRS = (
    ("settings", "the settings file's name",
     "Your saved answers move from .soul/init.md to .soul/settings.md. Nothing in the file "
     "changes."),
    ("import", "Soul's rules file",
     "Soul's rules are written to .claude/rules/soul.md, a file Claude Code loads by itself, "
     "git ignores and Soul keeps up to date. A line an older Soul put in CLAUDE.md to load "
     "them is taken out."),
    ("hand-hooks", "the scripts that check your own commits",
     "Scripts you chose before are put back, or pointed at where Soul is now."),
    ("mind", "the project-notes import",
     "Claude reads the project notes (mind.md) through Soul's rules file. A line an older "
     "Soul put in CLAUDE.md to load them is taken out."),
    ("record", "where the notes live",
     "The notes are committed, or kept out of git, as your answer says."),
    ("line-endings", "line endings",
     "Files whose copy here has Windows line endings are rewritten; no commit."),
    ("existing-store", "the pointer to notes you already keep",
     "A one-line note tells Soul to add to the file you already have."),
)
VAULT_WHICH = "Which vault should hold this project's log?"
VAULT_HAVE = "Your default vault."
VAULT_NEW = "Made now: a new private git repo in that folder."
VAULT_BECOMES = " It becomes this machine's default vault."
VAULT_THERE = "A vault is already in that folder."
VAULT_PASSED = (" Your default vault, {}, is passed over: a project on a Windows drive "
                "needs a vault on one.")
VAULT_OTHER = ("other", "Somewhere else", "Type the folder; a vault is made there if there "
                                          "is none.")
VAULT_CONFIRM = "Move this project's log into the vault at {path}?"
VAULT_CONFIRM_OPTIONS = (
    ("move", "Move it", "Copies it, checks every file, then leaves a link here."),
    ("tags", "Add tags, then move", "Tags for your vault's index and for Obsidian; spaces "
                                    "become hyphens."),
    ("also", "Also move other private folders", "Plans, reviews or research folders move "
                                                "with it."),
    ("cancel", "Cancel", "Nothing moves; the log stays where it is."),
)
PAGE = os.path.join("docs", "setup-choices.md")


def _display(path):
    home = os.path.expanduser("~").rstrip("/")
    if home and (path == home or path.startswith(home + "/")):
        return "~" + path[len(home):]
    return path


def vault_plan(project):
    """{"vault_default", "followups"}: the vault offered when the record goes to a vault.
    The registered vault when `vault.py link` would accept it for this project (on WSL a
    project on a Windows drive needs a vault on a Windows drive); else `soul-vault` on
    the project's Windows drive under WSL; else ~/soul-vault (the owner, 2026-11-13)."""
    reg = vaultlib.registered_vault()
    drive = None
    if vaultlib._is_wsl() and vaultlib._on_windows_drive(project):
        drive = re.match(r"^/mnt/([a-z])/", os.path.realpath(project) + "/").group(1)
    usable = bool(reg) and (drive is None or vaultlib._on_windows_drive(reg))
    if usable:
        path = reg
    elif drive:
        path = "/mnt/{}/soul-vault".format(drive)
    else:
        path = os.path.join(os.path.expanduser("~"), "soul-vault")
    exists = vaultlib.is_vault(path)
    if usable:
        desc = VAULT_HAVE
    else:
        desc = VAULT_THERE if exists else VAULT_NEW
        if reg:
            desc += VAULT_PASSED.format(_display(reg))
        elif not exists:
            desc += VAULT_BECOMES
    which = {"key": "vault-which", "text": VAULT_WHICH,
             "options": [{"value": "default", "label": "Use " + _display(path),
                          "description": desc},
                         dict(zip(("value", "label", "description"), VAULT_OTHER))],
             "multi": False, "recommended": 0}
    # `template`: the same sentence with {path} left in, for a folder the owner types
    # ("Somewhere else"); `text` is rendered for the default (the review of v3.13.0).
    confirm = {"key": "vault-confirm", "text": VAULT_CONFIRM.format(path=_display(path)),
               "template": VAULT_CONFIRM,
               "options": [dict(zip(("value", "label", "description"), o))
                           for o in VAULT_CONFIRM_OPTIONS],
               "multi": False, "recommended": None}
    return {"vault_default": {"path": path, "exists": exists, "registered": usable},
            "followups": {"vault-which": which, "vault-confirm": confirm}}


# ---------------------------------------------------------------- the list: what is set now

# One list on every run, in every project. The owner, 2026-12-15: "when someone runs soul-init in an
# existing project they should still be able to see the current. the soul-system needs to clean that
# up and standardize." 2026-12-16: "it never showed me all the options ... not knowing what the
# default options were ... I need this consistent." So code words the list, never the session, and
# code shows it: until 4.5 the setup plan sat in a question's side box, which Claude Code 2.1.339
# took away, and one session's owner was asked about "the plan printed above" that nobody had
# printed (2026-12-23).
SCANNED = {"clean": "nothing found", "findings": "\u26a0\ufe0f possible secrets found",
           "triaged": "hits checked, none real"}
NO_GIT = "This folder is not a git repo."


def _codex_guard():
    """True when Codex's own config sends git through Soul's hook folder (operations/secret-guard.md)."""
    home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    return "soul-guard-hooks-" in (_read(os.path.join(home, "config.toml")) or "")


PLAIN = ("upkeep", "upkeep-step", "guard", "plan")  # only answers: code writes them
NO_WORK = {"hand-hooks": "no", "names": "none", "stage": "not-now", "line-endings": "no", "history-scan": "declined"}


def cut(text):
    return text if len(text) <= 40 else text[:40] + "..."


def _where(c):
    return {"linked": "vault", "tracked": "git", "ignored": "local", "nogit": "local"}.get(_record_state(c))


def _state(c, key, item):
    """(the choice's value now or None, a note, why it cannot be set here or ""). The value is what
    is really so in the files; a saved answer the files do not match is said in the note."""
    v = item["value"] if item else None
    asked = bool(item) and item["action"] == "ask"
    repair = bool(item) and item["action"] == "repair"
    if key == "record":
        real, note = _where(c), ""
        if repair:
            note = "Your saved answer is not carried out yet; Soul does that when you save."
        elif not real and c["stores"]:
            note = "The notes are in this folder, neither committed nor ignored: pick where they go."
        if c["sidecar"]:
            note = "The .soul folder is in your vault."
        want = v if v in ("git", "vault", "local") else None
        if want and real and want != real and not repair:
            note = "Your saved answer is {}.".format(next(x for w, x, _ in listing.get(key)["choices"] if w == want))
        if real == "vault" and not repair and not note:
            return real, "", "In your private vault. Soul has no step for moving them out again; ask the AI if you want that."
        return (want if repair else real or want), note, ""
    if key == "upkeep":
        return "off" if v == "off" else "on", "", ""
    if key == "upkeep-step":
        if not v:
            return "200000", "", ""
        known = [x for x, _, _ in listing.get(key)["choices"]]
        return (v, "", "") if v in known else (None, "Now {:,} tokens, from your settings file.".format(int(v)), "")
    if key == "plan":
        if not v:
            return "ask", "", ""
        if v == "off":
            return "off", "", ""
        return None, "Now kept at {}{}.".format(v, " (not found)" if item.get("missing") else ""), ""
    if key == "guard":
        if c["codex"]:
            return ("on", "Turned on in Codex's own settings file.", "") if _codex_guard() and v != "off" else (
                "off", "", listing.get(key)["codex"])
        note = "" if shutil.which("gitleaks") or v == "off" else (
            "Passwords are not checked until gitleaks is installed; private names are.")
        return "off" if v == "off" else "on", note, ""
    if key == "hand-hooks":
        if item is None:
            return None, "", NO_GIT
        soul = c.get("soul_hooks", [])
        if v is None and not asked:  # no free slot, or Windows without WSL
            return None, "", item["detail"]
        if repair:
            return "yes", "Needs a repair; Soul does that when you save.", ""
        note = "Off for now, because the check of the AI's commits is off." if soul and (
            c["guard"] or {}).get("value") == "off" else ""
        if soul and v == "no":
            note = "The scripts are still there; your saved answer is Off."
        elif soul and len(soul) < len(HOOKS):
            note = "Only {} is set up; another tool holds the other steps.".format(" and ".join(soul))
        elif v == "yes" and not soul:
            note = "Your saved answer is On, but another tool holds every step."
        return "yes" if soul else "no", note, ""
    if key == "history-scan":
        if item is None:
            return None, "", NO_GIT
        word, _, sha = (v or "").partition(" ")
        if word in SCANNED and sha and not asked:
            return "declined", "Done {}: {}.".format(item["date"] or "before", SCANNED[word]), ""
        if not shutil.which("gitleaks"):
            return None, "", "Needs gitleaks, which is not installed."
        return ("declined", "", "") if asked or word == "declined" else (None, "", item["detail"])
    if key == "names":
        if v == "listed":
            return "listed", ("The list is not on this computer; you type it again after the save." if asked
                              else "Kept in .soul/private-names.txt."), ""
        return "none", "This repo is public, and so is a name committed here." if c["public"] == "yes" else "", ""
    if key == "stage":
        known = [x for x, _, _ in listing.get(key)["choices"]]
        if v and v.lower() in known:
            return v.lower(), "The rules block is missing; it is written when you save." if asked else "", ""
        return (None, "Now {}, from your own Stage line.".format(v), "") if v and item["source"] != "recorded" else (
            "not-now", "", "")
    # line-endings
    if item is None:
        return None, "", NO_GIT
    if v == "ok":
        return "yes", "", "On. The rule is in .gitattributes; take its line out to turn it off."
    if v == "no":
        return "no", "", ""
    if not asked and not repair:
        return None, "", item["detail"]
    n = (c.get("eol") or {}).get("files")
    if repair:
        return "yes", "Some files here still have Windows line endings; Soul rewrites them when you save.", ""
    if c["fresh"] and not n:
        return "yes", "", ""
    return "yes", "Set up when you save{}.".format(
        "" if n is None else ", as one commit ({} file{} change{})".format(
            n, "" if n == 1 else "s", "s" if n == 1 else "") if asked else ""), ""


def build_view(c, found, blocked):
    """What setup_list.render() and the panel draw. `ask`: rows whose shown choice was never
    saved."""
    name = os.path.basename(c["project"].rstrip("/\\")) or c["project"]
    view = {"title": name, "project": c["project"], "fresh": c["fresh"], "blocked": blocked, "top": [],
            "rows": [], "always": [], "also": [], "look": [], "repairs": False}
    if blocked:
        return view
    if c["notes"]:
        view["top"].append("This project only keeps notes. Saving turns on the rest of Soul and keeps "
                           "every entry.")
    elif c["fresh"]:
        view["top"].append("Soul is not set up here yet. This is the setup it would make.")
    codex, c["guard"], c["public"] = c["codex"], found["guard"], found["public"]["value"]
    for s in listing.SETTINGS:
        key, item = s["key"], found.get(s["key"])
        now, note, fixed = _state(c, key, item)
        raw, bad = c["answers"].get(key), False
        if raw and not fixed and not (key == "upkeep-step" and raw[0].isdecimal()):
            try:
                validate(key, raw[0].lower() if key in ("upkeep", "guard") else raw[0])
            except InitError:
                bad = True
                note = " ".join(x for x in (note, "Your earlier answer \"{}\" was not understood; saving "
                                            "replaces it.".format(cut(raw[0]))) if x)
        if key == "record" and now is None and c["public"] == "no":
            now = "git"
        if key == "upkeep-step" and codex:
            fixed = s["codex"]
        choices = [{"value": v, "letter": "abcd"[i], "label": label, "help": what}
                   for i, (v, label, what) in enumerate(s["choices"])]
        if key == "record" and c["public"] in ("yes", "no"):
            choices[0]["help"] = "Saved with the code. " + (
                "This repo is public, so anyone can read them." if c["public"] == "yes" else
                "This repo is private: only people with access to it can read them.")
        if key == "history-scan" and note.startswith("Done "):
            choices[1]["help"], note = note, ""
        shown = next((i for i, x in enumerate(choices) if x["value"] == now), None)
        if s["default"] and not fixed and now != s["default"] and key != "names" and not (
                key == "history-scan" and choices[1]["help"].startswith("Done ")):  # the owner: "not knowing what the default options were"
            note = " ".join(x for x in (note, "The default is {}.".format(
                next(x["label"] for x in choices if x["value"] == s["default"]))) if x)
        if codex and s.get("codex") and not fixed and key != "guard":
            note = " ".join(x for x in (note, "" if key == "stage" else s["codex"]) if x)
        view["rows"].append({"n": listing.number(key), "key": key, "group": s["group"], "name": s["name"],
                             "choices": choices, "shown": shown, "note": note, "fixed": fixed,
                             "work": not fixed and shown is not None and key not in PLAIN and (
                                 bool(item) and item["action"] in ("ask", "repair")) and (
                                     choices[shown]["value"] != NO_WORK.get(key)),
                             "ask": bad or bool(item) and item["action"] == "ask",
                             "repair": bool(item) and item["action"] == "repair"})
    left = c["answers"].get("import", ("",))[0] == "leave" and not codex
    for a in listing.ALWAYS:
        what = a["codex"] if codex and a["codex"] else a["what"]
        if a["key"] == "rules" and left:  # an old line or a copy on disk still loads them
            gone = c["rules"]["state"] == "left" and not rulescopy._has_soul_copy(c["project"])
            what = "left out of this project, as you chose" if gone else (
                "still loaded; your saved answer is to leave them out")
        view["always"].append((a["name"], what))
    fixes = [words for k, words, _ in REPAIRS if k in ("settings", "import", "mind", "existing-store")
             and found.get(k) and found[k]["action"] == "repair"]
    if codex and _codex_block(c["project"]):
        view["also"].append("Saving also adds a short Soul block to AGENTS.md, which tells Codex where the rules are.")
    if fixes:
        view["also"].append("{} {}.".format("Saving also sets up" if c["fresh"] else "Saving also repairs",
                                            ", ".join(fixes)))
    asks = {"lead": "This repo sits inside another Soul project: Soul asks where its plan and handoff are kept.",
            "existing-store": "You may already keep notes like these: Soul asks whether to use them.",
            "sidecar": "The handoff is only on this computer: Soul asks whether it should go into your vault.",
            "layout": "Some working files could move into .ai/: Soul asks first."}
    for k in SINGLE:
        if k in asks and found.get(k) and found[k]["action"] == "ask":
            view["also"].append("After you save: " + asks[k][0].lower() + asks[k][1:] if k == "layout"
                                else "After you save. " + asks[k])
    view["repairs"] = bool(view["also"])
    lead = found.get("lead")
    if lead and lead["action"] == "none" and lead["value"] != "off":
        view["also"].append("The plan and handoff are kept in the lead repo {}{}.".format(
            lead["value"], " (not found)" if lead.get("missing") else ""))
    view["look"] = [i["detail"] for i in found.values() if i and i.get("notice") and i["key"] != "mode"]
    if found.get("mode") and not c["notes"]:
        view["look"].append(found["mode"]["detail"])
    view["always"] = [list(x) for x in view["always"]]
    return view


def _codex_block(project):
    """True when Soul's block in AGENTS.md is missing or from before it was portable."""
    try:
        wiring = rulescopy._load("tools/codex-project.py")
        p = wiring.Path(project)
        return not wiring.is_source_repo(p) and wiring.status(p)["wiring"] != "portable"
    except (OSError, ValueError):
        return False


# ---------------------------------------------------------------- the save

def save_picks(project, picks, *, codex=False):
    """Save the list as shown, with `picks` in place of what is picked now: {"said": [lines],
    "go": None, or what is left for the AI as `go key=value ...`}.

    Code writes the answers that are only answers. What needs work or a look at the project (the
    record, a move into a vault, a stage's rules, the scripts, a scan, a commit) goes on to the AI
    with exactly these picks; it saves each answer when the work is done. A project that is not set
    up yet hands on everything: its first answer is written after its record exists."""
    st = status(project, codex=codex, fast=True)
    view = st["view"]
    if view["blocked"]:
        raise InitError(view["blocked"])
    rows = {r["key"]: r for r in view["rows"]}
    for k, v in picks.items():
        r = rows.get(k)
        if not r or v not in [x["value"] for x in r["choices"]]:
            raise InitError("{}={} is not one of the choices; nothing saved".format(k, v))
        if r["fixed"] and (r["shown"] is None or v != r["choices"][r["shown"]]["value"]):
            raise InitError("{} cannot be changed here: {} Nothing saved.".format(r["name"], r["fixed"]))
    was = {k: r["choices"][r["shown"]]["value"] if r["shown"] is not None else None for k, r in rows.items()}
    want = {k: picks.get(k, was[k]) for k in rows}
    if want["record"] is None:
        raise InitError("one line needs your choice first: 1 {}, {}. Nothing saved.".format(
            rows["record"]["name"], " or ".join("1{} {}".format(x["letter"], x["label"])
                                                for x in rows["record"]["choices"])))
    go, write = [], []
    if view["fresh"]:
        go = [(k, v) for k, v in want.items() if v and not rows[k]["fixed"] and not (
            k in ("upkeep-step", "plan", "guard") and v == listing.get(k)["default"])]
        return {"said": [], "go": " ".join(["go"] + ["{}={}".format(k, v) for k, v in go])}
    for k, v in want.items():
        r = rows[k]
        if v is None or r["fixed"]:
            continue
        changed = v != was[k]
        if k in PLAIN:
            if changed or r["ask"]:
                write.append((k, v))
        elif k == "record":
            if changed or r["repair"] or r["ask"]:
                go.append((k, v))
        elif k == "history-scan":
            if v == "yes":
                go.append((k, v))
            elif r["ask"]:
                write.append((k, v))
        elif NO_WORK[k] == v and (
                was[k] == v or k == "line-endings"):  # nothing is there, and nothing is to be made
            if changed or r["ask"]:
                write.append((k, v))
        elif changed or r["ask"] or r["repair"]:
            go.append((k, v))
    with contextlib.redirect_stdout(sys.stderr):  # record() talks to a terminal, not to the panel
        for k, v in write:
            record(project, k, v)
    said = ["{}: {}".format(rows[k]["name"], next(x["label"] for x in rows[k]["choices"] if x["value"] == v))
            for k, v in write]
    if said and _where({"project": project, "sidecar": False, "git": True, "stores": [
            os.path.join(".soul", "settings.md")]}) == "git":
        said.append(".soul/settings.md changed: commit it with your work")
    return {"said": said, "go": " ".join(["go"] + ["{}={}".format(k, v) for k, v in go])
            if go or view["repairs"] else None}


def reply(project, text, *, codex=False):
    """The owner's answer to the text list, carried as far as code can. Prints what to tell them."""
    view = status(project, codex=codex, fast=True)["view"]
    if view["blocked"]:
        print(view["blocked"])
        return 1
    try:
        what, got = listing.parse(text, view)
    except listing.Refuse as e:
        print("Nothing saved. Tell the owner: {}".format(e))
        return 1
    if what == "no":
        print("Nothing saved, nothing changed. Tell the owner so in one line.")
        return 0
    if what == "explain":
        print("Show the owner this, as it is (Markdown), and that the list still waits for their answer:\n\n"
              + "\n\n".join(listing.explain(k, codex=codex) for k in got))
        return 0
    try:
        out = save_picks(project, got, codex=codex)
    except InitError as e:
        print("Nothing saved. Tell the owner: {}".format(e))
        return 1
    if out["said"]:
        print("Saved. " + " \u00b7 ".join(out["said"]))
    if out["go"]:
        print("Left for you: /soul-init's *Carry out* step with exactly this: {}".format(out["go"]))
    elif not out["said"]:
        print("Nothing to change: the settings are as shown. Tell the owner so in one line.")
    return 0


# ---------------------------------------------------------------- the prompt hook

# UserPromptSubmit: the list on screen before the AI answers, when the owner types /soul-init
# (where the panel does not take it) or asks about Soul's settings in plain words. Written because a
# session given the table skipped it and went straight to the setup question (a website project,
# 2026-12-17, Opus 5.5); the owner: "no scenarios in which the settings ... are not shown"
# (2026-12-18, Q87). Both apps show `systemMessage` to the owner as plain text and give the AI none
# of it (Claude Code tried 2026-12-18), so the list also goes in as context.
INIT_RE = re.compile(r"\s*[/$](?:soul-system:)?soul-init(?:\s+(?P<args>\S[^<]*))?\s*(?:<|$)")
TAG_RE = re.compile(r"\s*<[^<>]{0,200}>")
PAIR_RE = re.compile(r"\s*<[^<>]{0,200}>[^<]*</[^<>]{0,200}>")
ASK_RE = re.compile(r"\bsoul\b.{0,40}\bsettings?\b|\bsettings?\b.{0,40}\bsoul\b",
                    re.IGNORECASE | re.DOTALL)
QUESTION_RE = re.compile(r"\?|^\s*(?:what|which|show|list|how|tell)\b", re.IGNORECASE)
SHOWN = "Soul's prompt hook has already shown the owner, for this prompt, "


def typed_init(prompt):
    """The match when the prompt is the command, bare or behind the tags an app puts round it. One
    pattern for tags and command took twice as long for each empty tag of pasted HTML (review, 2026-12-23)."""
    at = 0
    for _ in range(20):
        tag = TAG_RE.match(prompt, at)
        found = INIT_RE.match(prompt, at) or tag and INIT_RE.match(prompt, tag.end())
        if found or not tag:
            return found
        at = (PAIR_RE.match(prompt, at) or tag).end()
    return None


def prompt_hook(data, *, codex=False):
    """The hook's JSON output for one prompt, or None to stay silent. Fails open."""
    prompt = data.get("prompt") or ""
    project = (None if codex else os.environ.get("CLAUDE_PROJECT_DIR")) or data.get("cwd") or os.getcwd()
    if not os.path.isdir(project):
        return None
    typed = typed_init(prompt)
    args = (typed.group("args") or "").strip() if typed else ""
    if args not in ("", "show"):  # `go ...` carries a save out, `revisit ...` asks one thing
        return None
    if not typed:
        if (prompt.lstrip().startswith(("/", "$")) or len(prompt) > 600 or "settings.md" in prompt
                or not ASK_RE.search(prompt) or not QUESTION_RE.search(prompt)):
            return None
        gate = rulescopy._load("hooks/pre-completion-verify.py")
        if not gate._is_soul_project(project):  # a plain question: Soul projects only
            return None
    project = os.path.realpath(project)
    view = status(project, codex=codex, fast=True)["view"]
    text = listing.render(view)
    if view["blocked"]:
        context = SHOWN + "why this project's settings cannot be read yet (below).\n\n" + text
    else:
        context = (SHOWN + "this project's settings as the list below: do not print it again. Their answer to it "
                   "(\"ok\", \"6a 9b\", \"? 9\", \"no\", or the same in other words, which you turn into "
                   "this form) goes, as it is, to `sh {} tools/init-status.py reply {}{} '<their answer>'`; then do "
                   "what it prints.\n\n{}".format(
                       shlex.quote(os.path.join(ROOT, "tools", "py.sh")), "--codex " if codex else "",
                       shlex.quote(project), text))
    if args == "show" or not codex and os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        # The phone, and `claude -p`, which prints the reply alone: the list the hook "showed" was
        # nowhere to be seen (2026-12-23). There the AI's reply is what surely arrives.
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
                context.replace(SHOWN + "this project's settings as the list below: do not print it again.",
                                "The owner has not seen this project's Soul settings yet: print the list below as it "
                                "is, not in a code block, as your whole reply.").replace(
                                    SHOWN + "why", "The owner has not seen this yet, so tell them: why").replace(
                                    text, listing.render(view, md=True))}}
    return {"systemMessage": text,
            "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                   "additionalContext": context}}


# ---------------------------------------------------------------- explanations

def explain_text(keys, *, codex=False):
    return "\n\n".join(listing.explain(k, codex=codex) for k in keys or [
        s["key"] for s in listing.SETTINGS]) + "\n"


def doc_text():
    """docs/setup-choices.md: every setting, for a reader new to Soul. Never the version number,
    nothing about one machine."""
    out = [
        "# Setup choices", "",
        "<!-- Generated by `python3 tools/init-status.py doc` from tools/setup_list.py and that tool. "
        "Change the wording there, then regenerate this page; `doc --check` fails while the two "
        "differ. -->", "",
        "Type `/soul-init` in a project to see every Soul setting on one screen: what is picked now, "
        "the other choices, and what the picked one does. Change what you like, then save once. "
        "Nothing is written before that.", "",
        "- **Claude Code** in a terminal, the desktop app or VS Code (2.1.337 or newer) shows a panel: "
        "move with Tab or the mouse, press Enter to pick, then **Save**. Escape leaves everything as it is.",
        "- **Codex, the phone app and older versions** show the same settings as a numbered list. Answer "
        "in one short reply: `ok` saves it as shown, `6a 9b` changes lines 6 and 9 and saves, `? 9` "
        "explains line 9, `no` leaves everything as it is.", "",
        "Your answers are kept in `.soul/settings.md` inside the project. (In older versions the file "
        "was `.soul/init.md`; Soul still reads that name and renames the file the next time you save.)", "",
    ]
    for group, title in listing.GROUPS:
        out += ["## " + title.capitalize(), ""]
        for s in (s for s in listing.SETTINGS if s["group"] == group):
            out += ["### " + s["name"], "", s["what"], ""]
            out += ["- **{}**{}: {}".format(label, " (the default)" if v == s["default"] else "", what)
                    for v, label, what in s["choices"]]
            out += ["", s["more"]] if s["more"] else []
            out += ["", "In Codex: " + s["codex"]] if s.get("codex") else []
            old = [o for o in s["old"] if o != s["key"]]
            out += ["", "Its line in `.soul/settings.md` starts with `{}:`{}.".format(
                s["key"], "; up to version 4.4 it was called {}".format(old[0]) if old else ""), ""]
    out += [
        "## Always on", "",
        "These have no switch.", "",
        "| What | In Claude Code | In Codex |", "|---|---|---|"]
    out += ["| **{}** | {} | {} |".format(a["name"], a["what"], a["codex"] or "the same") for a in listing.ALWAYS]
    out += [
        "", "## Only keeping notes", "",
        "A project can keep notes without the rest of Soul. Typing `/soul-capture` in a "
        "project that does not use Soul offers *Just keep notes*: the entry is saved in "
        "`.soul/`, git ignores that folder, and Soul's rules, checks and reminders stay off "
        "(`mode: notes` in `.soul/settings.md`). `/soul-init` there shows the settings on this page; "
        "saving turns the rest on and keeps every entry.", "",
        "## What saving also does", "",
        "Some things need no question: they follow from answers already given, or from what Soul finds "
        "in the project. The list names them under the settings.", ""]
    out += ["- **{}**: {}".format(words[0].upper() + words[1:], why) for _, words, why in REPAIRS]
    out += [
        "", "A broken link to this project's notes in your vault is made again before anything else, "
        "because your saved answers are behind it.", "",
        "After the save, Soul asks a question only where your files call for one: whether notes you "
        "already keep should be used, whether working files should move into `.ai/`, whether the "
        "handoff should go into your vault, and, in a repo inside another Soul project, where its plan "
        "is kept.", "",
        "## A private vault", "",
        "A vault is a separate private git repo of yours that can hold the notes of all "
        "your projects. A project whose notes are in the vault keeps only a link to it. "
        "Picking **Private vault** adds two questions.", "",
        "> " + VAULT_WHICH, "",
        "- **Use ~/soul-vault** (or the vault this machine already uses): \"{}\" when it "
        "is there; \"{}\" when it is not.".format(VAULT_HAVE, VAULT_NEW + VAULT_BECOMES),
        "- **{}**: {}".format(VAULT_OTHER[1], VAULT_OTHER[2]), "",
        "The vault suggested is the one this machine already uses. With none, it is "
        "`soul-vault` in your home folder. On Windows with WSL, when the project is on a "
        "Windows drive (a path under `/mnt/<drive>/`), it is `soul-vault` on that drive "
        "instead, because a link from a Windows drive cannot reach a folder inside Linux; "
        "a vault elsewhere is then passed over, and the option says so.", "",
        "Soul then shows what would move, moving nothing yet, and asks (with the folder "
        "you chose):", "",
        "> " + VAULT_CONFIRM.format(path="~/soul-vault"), "",
    ]
    out += ["- **{}**: {}".format(label, desc) for _, label, desc in VAULT_CONFIRM_OPTIONS]
    out += [
        "", "## Changing an answer later", "",
        "Type `/soul-init` again: it always shows everything. `/soul-init revisit <setting>` (for "
        "example `/soul-init revisit stage`) asks about one setting; the names on this page work, and so "
        "do the older ones. With no setting named it forgets every saved answer but `guard:`, `mode:` "
        "and `plan:`; answers Soul reads from the project's files stay.",
    ]
    return "\n".join(out) + "\n"


def doc(check):
    text = doc_text()
    if not check:
        sys.stdout.write(text)
        return 0
    if _read(os.path.join(ROOT, PAGE)) != text:
        print("init-status: {} differs from `doc` — regenerate it: python3 "
              "tools/init-status.py doc > {}".format(PAGE, PAGE), file=sys.stderr)
        return 1
    print("{} matches `doc`".format(PAGE))
    return 0


# ---------------------------------------------------------------- status

EOL_WAIT = 1  # second: the panel and the list wait for it


def _quick_line_endings(c):
    """The line endings for a list somebody waits for: the full check where it answers in time, else
    the rule file alone. The full one reads every file: 19.5 s of a 21 s status on a large repo on
    /mnt/d (2026-12-18)."""
    got = []

    def full():
        with contextlib.suppress(Exception):
            got.append((check_line_endings(c),))
    t = threading.Thread(target=full, daemon=True)
    t.start()
    t.join(EOL_WAIT)
    if got:
        return got[0][0]
    c["eol"] = None
    tops = [x for x in (c["top"] if c["git"] else None, _vault_top(c)) if x]
    if not tops:
        return None
    rec = c["answers"].get("line-endings")
    if rec and rec[0] == "no":
        return _recorded("line-endings", rec, detail="You chose not to add the rule.")
    if all(eol.rule_in_effect(x) for x in tops):
        return _item("line-endings", "none", "ok", None, "inferred", "The rule is in place.")
    return _item("line-endings", "ask", detail="The rule is missing.")


def status(project, force=(), *, codex=False, fast=False):
    """`fast`: for a list somebody waits for (see _quick_line_endings)."""
    c = gather(project)
    c["codex"] = codex
    vault_item = check_vault_link(c)
    public = check_public(c)
    found = {
        "mode": check_mode(c), "settings": check_settings(c),
        "import": None if codex else check_import(c), "vault-link": vault_item,
        "sidecar": check_sidecar(c),
        "record": check_record(c, vault_item, public["value"]), "public": public,
        "names": check_names(c), "hand-hooks": check_hand_hooks(c),
        "history-scan": check_history_scan(c), "stage": check_stage(c, codex=codex),
        "layout": check_layout(c),
        "line-endings": _quick_line_endings(c) if fast else check_line_endings(c),
        "mind": None if codex else check_mind(c), "existing-store": check_existing_store(c),
        "upkeep": check_upkeep(c), "upkeep-step": check_step(c), "guard": check_guard(c),
        "plan": check_plan(c), "lead": check_lead(c),
    }
    # Never offer the sidecar while the record's own place is still open: the owner
    # could answer `record vault` and `sidecar move`, opposite layouts. Found by the
    # v3.7.0 replay's reviewer (2026-10-27) in released v3.6.3.
    rec_item, sc_item = found["record"], found["sidecar"]
    if sc_item and sc_item["action"] == "ask" and rec_item and \
            ("record" in force or rec_item["action"] in ("ask", "repair")):
        found["sidecar"] = None
    # While the vault holds this record and nothing links to it, nothing else can be recorded here
    # (record() refuses; a local .soul/ would be TWO COPIES): link first. A broken link hides the
    # record and every saved answer: until 4.1.0 the defaults were offered there, and carrying them
    # out after the re-link wrote them over the answers in the vault.
    unlinked = bool(vault_item) and vault_item["action"] == "ask"
    relink = bool(vault_item) and vault_item["value"] == "broken"
    why = [i["detail"] for i in found.values() if i and i["action"] == "stop"
           or i is vault_item and (unlinked or relink)]
    blocked = "Soul's settings cannot be read here yet. {}".format(" ".join(why)) if why else ""
    view = build_view(c, found, blocked)
    # --ask: the owner's way back to one question, whatever the files say. A repair or a stop stays
    # what it is; a scan that cannot run is not offered.
    forced = []
    for k in force:
        i = found.get(k)
        if k not in FORCEABLE or blocked or (i is None and k != "upkeep-step") or (
                i and i["action"] in ("repair", "stop")) or (
                k == "history-scan" and not shutil.which("gitleaks")) or (k == "guard" and codex):
            continue
        if i is None:
            i = found[k] = _item(k)
        i["action"] = "ask"
        i.pop("notice", None)  # a guard line not understood: the question settles it
        forced.append(k)
    items = [found[k] for k in KEYS if found[k] is not None]
    for i in items:
        if i["action"] == "ask":
            i["question"] = render_question(i["key"], public=public["value"], path=i.pop("path", None),
                                            n=i.pop("count", None))
    asked = [i["key"] for i in items if i["action"] == "ask"]
    # What /soul-init asks: a setting named with --ask, and the questions that are no setting. The
    # settings never answered are lines of the list.
    rounds = [[k] for k in SINGLE if k in asked] + [forced[i:i + 4] for i in range(0, len(forced), 4)]
    if unlinked:
        rounds = [["vault-link"]]
    elif relink:
        rounds = []
    return dict({"project": project, "fresh": c["fresh"], "items": items, "rounds": rounds, "view": view},
                **vault_plan(project))


def print_text(st):
    items = st["items"]
    by = {i["key"]: i for i in items}
    said = lambda i: LABELS.get(i["key"], i["key"])
    print("/soul-init status: {}{}".format(st["project"], " (fresh)" if st["fresh"] else ""))
    notices = [i for i in items if i.get("notice")]
    for title, some in (("Stop", [i for i in items if i["action"] == "stop"]),
                        ("For you to settle", notices),
                        ("All set", [i for i in items if i["action"] == "none" and i not in notices]),
                        ("Repairs", [i for i in items if i["action"] == "repair"]),
                        ("Never answered", [i for i in items if i["action"] == "ask"
                                            and i["key"] not in sum(st["rounds"], [])])):
        if some:
            print("\n" + title)
        for i in some:
            if title == "All set" and i["value"] is not None:
                print("  {}: {}  {}{}".format(said(i), i["value"], i["date"] or (
                    "(the default)" if i["source"] == "default" else "(found)"),
                                              "  (not found)" if i.get("missing") else ""))
            else:
                print("  {}: {}".format(said(i), i["detail"]))
    if st["rounds"]:
        print("\nTo ask")
    for k in sum(st["rounds"], []):
        q = by[k]["question"]
        print("  [{}] {}".format(k, q["text"]))
        for j, o in enumerate(q["options"]):
            print("    - {} — {}{}".format(o["label"], o["description"],
                                          "  (recommended)" if j == q["recommended"] else ""))
        if by[k]["detail"]:
            print("    why: {}".format(by[k]["detail"]))
    if not notices and all(i["action"] == "none" for i in items):
        print("\nAll set \u2014 nothing to do.")


# ---------------------------------------------------------------- entry

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="what is set, what to repair, what to ask (no writes)")
    s.add_argument("project")
    s.add_argument("--json", action="store_true")
    s.add_argument("--ask", action="append", default=[], metavar="SETTING",
                   help="ask about this setting this run, even when it is answered")
    t = sub.add_parser("list", aliases=["settings"], help="every setting on one list (no writes)")
    t.add_argument("project")
    t.add_argument("--markdown", action="store_true", help="for the AI to print")
    t.add_argument("--json", action="store_true", help="for the panel")
    y = sub.add_parser("reply", help="take the owner's short answer to the list")
    y.add_argument("project")
    y.add_argument("words", nargs="+")
    a = sub.add_parser("save", help="save the list with these picks (the panel's Save); prints JSON")
    a.add_argument("project")
    a.add_argument("picks", nargs="*", metavar="KEY=VALUE")
    sub.add_parser("prompt-hook", help="the UserPromptSubmit hook (reads its JSON on stdin)")
    e = sub.add_parser("explain", help="a short paragraph on each setting")
    e.add_argument("project")
    e.add_argument("settings", nargs="*")
    d = sub.add_parser("doc", help="print docs/setup-choices.md from the same texts")
    d.add_argument("--check", action="store_true",
                   help="exit 1 when the committed page differs")
    r = sub.add_parser("record", help="remember one answer, dated today")
    r.add_argument("project")
    r.add_argument("key")
    r.add_argument("value", nargs="+")
    v = sub.add_parser("revisit", help="forget answers (all when no setting is named)")
    v.add_argument("project")
    v.add_argument("keys", nargs="*")
    n = sub.add_parser("rename-settings", help="rename .soul/init.md to .soul/settings.md")
    n.add_argument("project")
    k = sub.add_parser("keep-notes", help="this project only keeps notes (mode: notes)")
    k.add_argument("project")
    x = sub.add_parser("end-notes", help="take mode: notes out, for the full setup")
    x.add_argument("project")
    x.add_argument("where", choices=("git", "local", "vault"))
    for command in (s, e, v, t, y, a):
        command.add_argument("--codex", action="store_true",
                             help="as Codex has it: Claude's rules copy (it imports the Mind) is left to "
                                  "Claude Code")
    try:
        args = ap.parse_args()
    except SystemExit as exc:
        return 2 if exc.code else 0
    if args.cmd == "doc":
        return doc(args.check)
    if args.cmd == "prompt-hook":
        try:
            out = prompt_hook(json.load(sys.stdin))
        except Exception:  # fail open: a prompt is never held up by this list
            return 0
        if out:
            print(json.dumps(out))
        return 0
    project = os.path.realpath(args.project)
    if not os.path.isdir(project):
        print("init-status: no project directory at {}".format(args.project), file=sys.stderr)
        return 2
    try:
        if args.cmd == "record":
            return record(project, listing.resolve([args.key])[0], " ".join(args.value))
        if args.cmd == "revisit":
            return revisit(project, listing.resolve(args.keys), codex=args.codex)
        if args.cmd == "rename-settings":
            return rename_settings(project)
        if args.cmd == "keep-notes":
            return keep_notes(project)
        if args.cmd == "end-notes":
            return end_notes(project, args.where)
        if args.cmd in ("list", "settings"):
            view = status(project, codex=args.codex, fast=True)["view"]
            print(json.dumps(view) if args.json else listing.render(view, md=args.markdown))
            return 1 if view["blocked"] else 0
        if args.cmd == "reply":
            return reply(project, " ".join(args.words), codex=args.codex)
        if args.cmd == "save":
            picks = dict(p.partition("=")[::2] for p in args.picks)
            print(json.dumps(save_picks(project, picks, codex=args.codex)))
            return 0
        if args.cmd == "explain":
            keys = listing.resolve(args.settings)
            unknown = [w for w in keys if not listing.get(w)]
            if unknown:
                raise InitError("no setting is called {}".format(", ".join(unknown)))
            sys.stdout.write(explain_text(keys, codex=args.codex))
            return 0
        ask = listing.resolve(args.ask)
        skip = [w for w in ask if w not in FORCEABLE]
        if skip:  # warn, never fail: /soul-init revisit passes the names the owner used
            print("init-status: --ask ignores {} (asked only when the files call for it, or by "
                  "another command: /soul-handoff offers a plan.md). It can ask: {}".format(
                      ", ".join(skip), ", ".join(FORCEABLE)), file=sys.stderr)
        st = status(project, force=ask, codex=args.codex)
        if args.json:
            print(json.dumps(st, indent=2))
        else:
            print_text(st)
        return 0
    except (InitError, vaultlib.VaultError, OSError) as exc:
        print("init-status: {}".format(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    if sys.platform == "win32":
        import winutf8
        winutf8.ensure()
    sys.exit(main())
