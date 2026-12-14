"""Behaviour test for tools/rules-copy.py (Soul's rules as a copy in each project,
docs/adr/0002-rules-copy.md).

FENCE: the copy is refreshed only when it is Soul's own, unedited and not newer; a file
someone changed, a file Soul did not write, a link, and a project that never chose Soul
are never written to. `migrate` takes the old CLAUDE.md line out only after the copy
reads back as current. A hand-commit hook keeps every byte but the one path. Each run
uses a made-up plugin install (this repo's scripts, its own version and rules text)
under a temp folder, with HOME there too, and git is only ever run inside that folder.

Run: python3 tools/test_rules_copy.py  (exit 0 = PASS)
"""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.realpath(tempfile.mkdtemp(prefix="soul-rules-copy-test-"))
HOME = os.path.join(TMP, "home")
# A session's GIT_CONFIG_* entries point git at the guard's hook folder; dropped, so the
# fixtures' own .git/hooks are what is found.
ENV = dict({k: v for k, v in os.environ.items()
            if not re.match(r"GIT_|CLAUDE_|SOUL_", k)},
           HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_CEILING_DIRECTORIES=TMP)
CACHE = os.path.join(HOME, ".claude", "plugins", "cache", "market", "soul-system")
COPY = ".claude/rules/soul.md"
OLD, NEW = b"# Rules\nold rule\n", b"# Rules\nnew rule\n"
OLD_LINE = "@~/.claude/plugins/cache/market/soul-system/3.9.1/operations/CLAUDE.md"
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — " + str(detail)))
    if not ok:
        FAILS.append(name)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def read(path):
    with open(path, "rb") as f:
        return f.read()


def git(cwd, *args):
    if not os.path.realpath(cwd).startswith(TMP + os.sep) or not os.path.isdir(cwd):
        raise SystemExit("refusing to run git outside the test folder: " + cwd)
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, env=ENV)
    return r.stdout.strip() if r.returncode == 0 else None


def plugin(version, rules, base=None):
    """A plugin install holding this repo's scripts, with its own version and rules."""
    root = base or os.path.join(CACHE, version)
    for rel in ("tools/rules-copy.py", "tools/vault.py", "hooks/secret-guard.py",
                "hooks/pre-completion-verify.py"):
        write(os.path.join(root, rel), read(os.path.join(_ROOT, rel)))
    write(os.path.join(root, "operations", "CLAUDE.md"), rules)
    write(os.path.join(root, ".claude-plugin", "plugin.json"),
          json.dumps({"name": "soul-system", "version": version}))
    return root


def tool(root, *args, stdin=None, env=ENV):
    return subprocess.run([sys.executable, os.path.join(root, "tools", "rules-copy.py"), *args],
                          capture_output=True, text=True, env=env, input=stdin)


def start(root, cwd, env=ENV):
    """The session-start output: (parsed JSON or {}, exit code)."""
    r = tool(root, "session-start", stdin=json.dumps({"cwd": cwd}), env=env)
    return (json.loads(r.stdout) if r.stdout.strip() else {}), r.returncode


def state(root, project):
    return json.loads(tool(root, "status", project, "--json").stdout)["state"]


def copy(version, body):
    """A copy as the tool writes it, built here from the documented format."""
    return ("<!-- Soul System rules, version {}, sha256 {}. Soul keeps this file current; a "
            "copy changed by hand is no longer updated. Put your own rules in CLAUDE.md. "
            "-->\n".format(version, hashlib.sha256(body).hexdigest()).encode() + body)


def project(name, files=None, repo=True):
    p = os.path.join(TMP, "projects", name)
    os.makedirs(p)
    if repo:
        git(p, "init", "-q")
    for rel, data in (files or {}).items():
        write(os.path.join(p, rel), data)
    return p


def tree(p):
    """Every path under p (links not followed), with its bytes or its link target."""
    out = {}
    for d, dirs, files in os.walk(p):
        for n in dirs + files:
            f = os.path.join(d, n)
            out[os.path.relpath(f, p)] = (os.readlink(f) if os.path.islink(f)
                                          else read(f) if os.path.isfile(f) else None)
    return out


def unchanged(name, root, p, says=None):
    """Session start leaves every byte of the project (its .git too) as it was, and says
    nothing, or one line holding `says` to the user and the session both."""
    before = tree(p)
    out, code = start(root, p)
    msg = out.get("systemMessage", "")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    ok = tree(p) == before and code == 0 and (
        not out if says is None else says in msg and msg == ctx and "\n" not in msg)
    check(name, ok, (code, out, sorted(set(tree(p)) ^ set(before))))


def states_and_session_start(old, new):
    rec = {".soul/witness.md": "# W\n"}

    p = project("missing", rec)
    check("missing: named", state(new, p) == "missing", state(new, p))
    out, code = start(new, p)
    check("missing, with a Soul record: written, silently", read(os.path.join(p, COPY))
          == copy("3.10.0", NEW) and out == {} and code == 0, (out, code))
    check("... reads back as current", state(new, p) == "current", state(new, p))
    check("... and git does not list it", git(p, "status", "--porcelain", "-uall")
          == "?? .soul/witness.md", git(p, "status", "--porcelain", "-uall"))
    check("... no temp file is left beside it",
          os.listdir(os.path.join(p, ".claude", "rules")) == ["soul.md"])
    check("... readable by others, as the umask allows", stat.S_IMODE(os.stat(
        os.path.join(p, COPY)).st_mode) & 0o044 == 0o044 & ~_umask())
    unchanged("current: silent, nothing written", new, p)
    for n in ("ideas.md", "init.md"):
        p = project("rec-" + n, {".soul/" + n: "# x\n"})
        start(new, p)
        check("missing, record is .soul/{}: written".format(n),
              os.path.isfile(os.path.join(p, COPY)))

    # A version is compared as numbers: 3.10.0 is newer than 3.9.1.
    p = project("stale", dict(rec, **{COPY: copy("3.9.1", OLD)}))
    check("stale: named", state(new, p) == "stale", state(new, p))
    out, _ = start(new, p)
    check("stale: refreshed, silently", read(os.path.join(p, COPY)) == copy("3.10.0", NEW)
          and out == {}, out)
    p = project("stale-norecord", {COPY: copy("3.9.1", OLD)})
    os.symlink(os.path.join(TMP, "no-vault"), os.path.join(p, ".soul"))
    start(new, p)
    check("stale, the .soul vault link broken: still refreshed",
          read(os.path.join(p, COPY)) == copy("3.10.0", NEW))
    p = project("samever", dict(rec, **{COPY: copy("3.10.0", OLD)}))
    check("same version, other rules: stale", state(new, p) == "stale", state(new, p))
    start(new, p)
    check("... and refreshed", read(os.path.join(p, COPY)) == copy("3.10.0", NEW))

    p = project("newer", dict(rec, **{COPY: copy("3.10.0", NEW)}))
    check("newer: named", state(old, p) == "newer", state(old, p))
    unchanged("newer: never downgraded, silent", old, p)

    edited = copy("3.9.1", OLD) + b"my own rule\n"
    p = project("edited", dict(rec, **{COPY: edited}))
    check("edited: named", state(new, p) == "edited", state(new, p))
    unchanged("edited: never overwritten; says deleting it brings the rules back", new, p,
              "Delete it and the next session brings the current rules back")
    p = project("edited-header", dict(rec, **{COPY: copy("3.9.1", OLD).replace(
        b" -->\n", b" --> my own note\n", 1)}))
    unchanged("a note on the header line is an edit too", new, p, "changed by hand")
    p = project("crlf", dict(rec, **{COPY: copy("3.10.0", NEW).replace(b"\n", b"\r\n")}))
    check("Windows line endings alone are not an edit", state(new, p) == "current", state(new, p))
    p = project("crlf-old", dict(rec, **{COPY: copy("3.9.1", OLD).replace(b"\n", b"\r\n")}))
    start(new, p)
    check("... and an old copy with them is refreshed",
          read(os.path.join(p, COPY)) == copy("3.10.0", NEW))

    p = project("foreign", dict(rec, **{COPY: "# Soul\nour own music rules\n"}))
    check("foreign: named", state(new, p) == "foreign", state(new, p))
    unchanged("foreign: never touched; says to rename it", new, p, "Rename it")
    p = project("foreign-nosoul", {COPY: "# Soul\nour own music rules\n"})
    unchanged("foreign, no Soul record: not Soul's business, silent", new, p)
    p = project("foreign-folder", dict(rec, **{COPY + "/x.md": "x\n"}))
    unchanged("a folder named soul.md: not touched", new, p, "Rename it")

    # A project that did not choose Soul.
    p = project("plain", {"README.md": "x\n"})
    unchanged("no Soul record: nothing written, silent", new, p)
    p = project("rootwitness", {"witness.md": "# Our witness\n", "ideas.md": "# Ideas\n"})
    unchanged("a root witness.md alone is an ordinary file: nothing written", new, p)
    p = project("emptysoul", {".soul/events.jsonl": "{}\n"})
    unchanged("a .soul/ holding only the event log is no record", new, p)
    p = project("home-like", rec, repo=False)
    before = tree(p)
    out, _ = start(new, p, env=dict(ENV, HOME=p))
    check("the home folder: nothing written (its rules load in every project)",
          tree(p) == before and "home folder" in out.get("systemMessage", ""), out)

    # The old line still loads the rules: a copy would load them twice.
    for n, (rel, line) in enumerate((
            ("CLAUDE.md", OLD_LINE), (".claude/CLAUDE.md", "- " + OLD_LINE),
            ("AGENTS.md", OLD_LINE), ("CLAUDE.local.md", "Soul's rules: " + OLD_LINE))):
        p = project("oldimport{}".format(n), dict(rec, **{rel: "# P\n" + line + "\nmore\n"}))
        check("old line in {}: named".format(rel), state(new, p) == "old-import", state(new, p))
        unchanged("old line in {}: nothing written, silent".format(rel), new, p)
    p = project("notimport", dict(rec, **{"CLAUDE.md": "See `" + OLD_LINE + "`.\n"}))
    check("the path named in backticks loads nothing: missing", state(new, p) == "missing")

    p = project("left", {".soul/init.md": "import:        leave        2026-12-01\n"})
    check("import: leave: named", state(new, p) == "left", state(new, p))
    unchanged("import: leave: nothing written, silent", new, p)
    p = project("added", {".soul/init.md": "import:        add          2026-12-01\n"})
    start(new, p)
    check("import: add is satisfied by the copy", state(new, p) == "current")

    p = project("source", dict(rec, **{
        "operations/CLAUDE.md": NEW, "SYSTEM-VERSION.md": "x\n",
        ".claude-plugin/plugin.json": '{"name": "soul-system"}'}))
    check("the Soul System's own repo: named", state(new, p) == "source-repo", state(new, p))
    unchanged("the Soul System's own repo: no copy", new, p)

    # Links: a cloned repo can carry one that aims the write anywhere.
    out_dir = os.path.join(TMP, "outside")
    for n, (link, target, make) in enumerate((
            (".claude", out_dir + "0", "rules"), (".claude/rules", out_dir + "1", "."),
            (COPY, out_dir + "2/soul.md", None), (COPY, out_dir + "3/gone.md", None),
            (".claude/rules", out_dir + "4", None), (".claude", "real", "rules"))):
        p = project("link{}".format(n), rec)
        real = os.path.join(p, target)
        if make:
            os.makedirs(os.path.join(real, make))
        elif n == 2:
            write(real, copy("3.9.1", OLD))  # a stale copy: only the link forbids it
        elif n == 3:
            os.makedirs(os.path.dirname(real))
        os.makedirs(os.path.dirname(os.path.join(p, link)), exist_ok=True)
        os.symlink(target, os.path.join(p, link))
        kind = "{}{}".format(link, "" if os.path.exists(real) else " (dangling)")
        check("link at {}: unsafe".format(kind), state(new, p) == "unsafe", state(new, p))
        there = tree(os.path.dirname(real) if n in (2, 3) else real)
        unchanged("link at {}: not followed, said".format(kind), new, p, "through a link")
        check("... and nothing written where it points",
              tree(os.path.dirname(real) if n in (2, 3) else real) == there
              and (n not in (3, 4) or not os.path.lexists(real)))
    p = project("link-nosoul")
    os.symlink(out_dir + "0", os.path.join(p, ".claude"))
    unchanged("a linked .claude in a project without Soul: silent", new, p)

    # Failures and odd input never hold up a session.
    p = project("blocked", dict(rec, **{".claude/rules": "a file\n"}))
    unchanged("a write that fails: one line, nothing left behind", new, p,
              "could not be written")
    p = project("noexclude", dict(rec, **{COPY: copy("3.9.1", OLD)}))
    os.unlink(os.path.join(p, ".git", "info", "exclude"))
    os.makedirs(os.path.join(p, ".git", "info", "exclude"))
    unchanged("git cannot be told to ignore it: one line, no temp file left", new, p,
              "could not be written")
    if os.geteuid():  # root writes anywhere
        p = project("readonly", dict(rec, **{COPY: copy("3.9.1", OLD)}))
        rules = os.path.join(p, ".claude", "rules")
        os.chmod(rules, 0o555)
        unchanged("a read-only folder: one line, the old copy whole, nothing left behind",
                  new, p, "could not be written")
        os.chmod(rules, 0o755)
    for raw in ("", "not json", "[]", '{"cwd": 3}', '{"cwd": "/no/such/folder"}'):
        r = subprocess.run([sys.executable, os.path.join(new, "tools", "rules-copy.py"),
                            "session-start"], input=raw, capture_output=True, text=True,
                           env=ENV, cwd=project("odd" + hashlib.md5(raw.encode()).hexdigest()))
        check("odd hook input {!r}: exit 0, silent".format(raw),
              r.returncode == 0 and r.stdout == "" and r.stderr == "", (r.stdout, r.stderr))


def _umask():
    m = os.umask(0)
    os.umask(m)
    return m


def git_layouts(old, new):
    rec = {".soul/witness.md": "# W\n"}
    p = project("subfolder-start", dict(rec, **{"src/deep/a.txt": "x\n"}))
    start(new, os.path.join(p, "src", "deep"))
    check("a session in a subfolder: the project's top gets the copy",
          os.path.isfile(os.path.join(p, COPY))
          and not os.path.exists(os.path.join(p, "src", "deep", ".claude")))

    p = project("wt-main", rec)
    git(p, "add", "-A")
    git(p, "commit", "-qm", "x")
    w = os.path.join(TMP, "projects", "wt-linked")
    git(p, "worktree", "add", "-q", w)
    start(new, w)
    check("a git worktree: its own copy, ignored through the shared exclude file",
          state(new, w) == "current" and git(w, "status", "--porcelain", "-uall") == ""
          and not os.path.exists(os.path.join(p, COPY)),
          (state(new, w), git(w, "status", "--porcelain", "-uall")))

    lib = project("sub-lib", {"a.txt": "x\n"})
    git(lib, "add", "-A")
    git(lib, "commit", "-qm", "x")
    top = project("sub-top")
    git(top, "-c", "protocol.file.allow=always", "submodule", "add", "-q", lib, "lib")
    sub = os.path.join(top, "lib")
    write(os.path.join(sub, ".soul", "init.md"), "stage: not-now 2026-12-01\n")
    start(new, sub)
    check("a submodule: written and ignored in the submodule's own repo",
          state(new, sub) == "current"
          and COPY not in git(sub, "status", "--porcelain", "-uall"),
          (state(new, sub), git(sub, "status", "--porcelain", "-uall")))

    top = project("mono", {"a.txt": "x\n"})
    inner = os.path.join(top, "apps", "web [x]")
    write(os.path.join(inner, ".soul", "witness.md"), "# W\n")
    start(new, inner)
    exclude = read(os.path.join(top, ".git", "info", "exclude")).decode()
    check("a project in a subfolder of its repo: ignored by its path from the top",
          state(new, inner) == "current" and "/apps/web \\[x]/" + COPY in exclude.splitlines()
          and COPY not in git(top, "status", "--porcelain", "-uall"), exclude)

    p = project("nogit", rec, repo=False)
    out, _ = start(new, p)
    check("not a git repo: written all the same", state(new, p) == "current" and out == {}, out)
    p = project("nogitprog", rec)
    bare = os.path.join(TMP, "empty-path")
    os.makedirs(bare)
    out, code = start(new, p, env=dict(ENV, PATH=bare))
    check("no git program: written, exit 0", state(new, p) == "current" and code == 0, out)

    p = project("ignored", dict(rec, **{".gitignore": ".claude/\n"}))
    before = read(os.path.join(p, ".git", "info", "exclude"))
    start(new, p)
    check("already ignored by the repo: the exclude file is left alone",
          read(os.path.join(p, ".git", "info", "exclude")) == before
          and state(new, p) == "current")
    p = project("tracked", dict(rec, **{COPY: copy("3.9.1", OLD)}))
    git(p, "add", "-A")
    git(p, "commit", "-qm", "x")
    before = read(os.path.join(p, ".git", "info", "exclude"))
    start(new, p)
    check("a committed copy: refreshed, still tracked, git's files left alone",
          state(new, p) == "current" and git(p, "diff", "--name-only") == COPY
          and read(os.path.join(p, ".git", "info", "exclude")) == before)


def write_and_migrate(old, new):
    p = project("write", {"README.md": "x\n"})
    r = tool(new, "write", p)
    check("write: needs no record (/soul-init calls it first)", r.returncode == 0
          and r.stdout == "wrote .claude/rules/soul.md\n" and state(new, p) == "current", r.stdout)
    r = tool(old, "write", p)
    check("write: a newer copy is kept, exit 0", r.returncode == 0
          and read(os.path.join(p, COPY)) == copy("3.10.0", NEW), r.stdout)
    for name, files in (("edited", {COPY: copy("3.9.1", OLD) + b"mine\n"}),
                        ("foreign", {COPY: "mine\n"}),
                        ("old-import", {"CLAUDE.md": OLD_LINE + "\n"}),
                        ("left", {".soul/init.md": "import: leave 2026-12-01\n"})):
        p = project("write-" + name, files)
        before = tree(p)
        r = tool(new, "write", p)
        check("write: {} is refused, exit 1, and said".format(name), r.returncode == 1
              and name in r.stdout and tree(p) == before, (r.returncode, r.stdout))

    # migrate: exactly the rules line goes, every other byte stays.
    body = b"# App\r\n\r\n" + OLD_LINE.encode() + b"\r\n@.soul/mind.md\r\nno newline at end"
    want = b"# App\r\n\r\n@.soul/mind.md\r\nno newline at end"
    p = project("mig", {"CLAUDE.md": body, "AGENTS.md": "- " + OLD_LINE + "\nkeep\n"})
    git(p, "add", "CLAUDE.md")
    git(p, "commit", "-qm", "x")
    os.chmod(os.path.join(p, "CLAUDE.md"), 0o640)
    before = tree(p)
    r = tool(new, "migrate", p, "--dry-run")
    check("migrate --dry-run: says what it would do, writes nothing", r.returncode == 0
          and tree(p) == before and r.stdout.splitlines() == [
              "would write .claude/rules/soul.md",
              "would change CLAUDE.md: rules line taken out (line 3); tracked by git, so it "
              "shows as a change to commit",
              "would change AGENTS.md: rules line taken out (line 1); not tracked by git"],
          r.stdout)
    r = tool(new, "migrate", p)
    check("migrate: the copy is current and only the rules line is gone",
          r.returncode == 0 and state(new, p) == "current"
          and read(os.path.join(p, "CLAUDE.md")) == want
          and read(os.path.join(p, "AGENTS.md")) == b"keep\n"
          and stat.S_IMODE(os.stat(os.path.join(p, "CLAUDE.md")).st_mode) == 0o640,
          (r.stdout, r.stderr, read(os.path.join(p, "CLAUDE.md"))))
    check("migrate: each file named, with whether git tracks it", r.stdout.splitlines() == [
        "wrote .claude/rules/soul.md",
        "CLAUDE.md: rules line taken out (line 3); tracked by git, so it shows as a change "
        "to commit", "AGENTS.md: rules line taken out (line 1); not tracked by git"], r.stdout)
    r = tool(new, "migrate", p)
    check("migrate again: nothing to do, exit 0", r.returncode == 0
          and "no file here loads" in r.stdout, r.stdout)

    for name, track in (("untracked", False), ("tracked", True)):
        p = project("mig-empty-" + name, {"CLAUDE.md": OLD_LINE + "\n"})
        if track:
            git(p, "add", "-A")
            git(p, "commit", "-qm", "x")
        r = tool(new, "migrate", p)
        f = os.path.join(p, "CLAUDE.md")
        check("migrate, a file holding only the line, {}: {}".format(
            name, "left empty and said" if track else "deleted and said"),
            (read(f) == b"" and "now empty" in r.stdout) if track
            else (not os.path.exists(f) and "file deleted" in r.stdout), r.stdout)

    p = project("mig-link", {"AGENTS.md": OLD_LINE + "\nkeep\n"})
    os.symlink("AGENTS.md", os.path.join(p, "CLAUDE.md"))
    r = tool(new, "migrate", p)
    check("migrate, CLAUDE.md a link to AGENTS.md: the file is edited once, the link kept",
          r.returncode == 0 and os.readlink(os.path.join(p, "CLAUDE.md")) == "AGENTS.md"
          and read(os.path.join(p, "AGENTS.md")) == b"keep\n", (r.stdout, r.stderr))

    shared = os.path.join(TMP, "shared.md")
    write(shared, OLD_LINE + "\n")
    cases = {
        "an edited copy": {COPY: copy("3.9.1", OLD) + b"mine\n", "CLAUDE.md": OLD_LINE + "\n"},
        "a foreign soul.md": {COPY: "mine\n", "CLAUDE.md": OLD_LINE + "\n"},
        "other words on the line": {"CLAUDE.md": "Rules: " + OLD_LINE + "\n"},
        "import: leave": {"CLAUDE.md": OLD_LINE + "\n",
                          ".soul/init.md": "import: leave 2026-12-01\n"},
        "a failed write": {".claude/rules": "a file\n", "CLAUDE.md": OLD_LINE + "\n"},
        "a linked .claude/rules": {"CLAUDE.md": OLD_LINE + "\n", ".claude/x": "x\n"},
        "an instruction file outside the project": {"README.md": "x\n"},
    }
    for n, (name, files) in enumerate(cases.items()):
        p = project("mig-no{}".format(n), files)
        if "linked" in name:
            os.makedirs(os.path.join(TMP, "elsewhere"))
            os.symlink(os.path.join(TMP, "elsewhere"), os.path.join(p, ".claude", "rules"))
        if "outside" in name:
            os.symlink(shared, os.path.join(p, "CLAUDE.md"))
        before = tree(p)
        r = tool(new, "migrate", p)
        check("migrate, {}: nothing changed, exit non-zero, said".format(name),
              r.returncode != 0 and tree(p) == before and r.stderr.startswith("rules-copy: ")
              and read(shared) == (OLD_LINE + "\n").encode(), (r.returncode, r.stdout, r.stderr))


HOOK = ('#!/bin/sh\n# Soul System secret check ({0}), installed by /soul-init '
        '(operations/secret-guard.md).\nguard="{1}"\nin=\nprintf x | python3 "$guard" '
        '--hand-hook {0} "$@"\ngit lfs {0} "$@"\r\nexit 0')


def hand_hooks(old, new):
    def hooked(name, guard, hook="pre-push", text=HOOK, mode=0o751):
        p = project("hook-" + name, {".soul/ideas.md": "# I\n", ".soul/witness.md": "# W\n"})
        path = os.path.join(p, ".git", "hooks", hook)
        write(path, text.format(hook, guard))
        os.chmod(path, mode)
        return p, path

    live = new + "/hooks/secret-guard.py"
    gone = CACHE + "/3.1.0/hooks/secret-guard.py"
    for hook in ("pre-commit", "commit-msg", "pre-push"):
        p, path = hooked("gone-" + hook, gone, hook)
        out, _ = start(new, p)
        check("{}, its guard gone: that path repointed, every other byte and the mode kept"
              .format(hook), read(path) == HOOK.format(hook, live).encode()
              and stat.S_IMODE(os.stat(path).st_mode) == 0o751 and out == {},
              (read(path), out))
    p, path = hooked("oldversion", old + "/hooks/secret-guard.py")
    write(os.path.join(p, COPY), "someone's own file\n")
    start(new, p)
    check("another version's install folder: repointed, whatever state the rules copy is in",
          read(path) == HOOK.format("pre-push", live).encode(), read(path))
    p, path = hooked("subfolder", gone)
    os.makedirs(os.path.join(p, "src"))
    start(new, os.path.join(p, "src"))
    check("... from a subfolder too", live.encode() in read(path))

    mine = plugin("3.9.1", OLD, os.path.join(TMP, "my-clone"))
    other = plugin("3.9.1", OLD, os.path.join(
        HOME, ".claude", "plugins", "cache", "other-market", "soul-system", "3.9.1"))
    ours = ('#!/bin/sh\n# the team\'s own hook\nguard="{1}"\nexit 0\n')
    for name, guard, text in (
            ("a working path elsewhere", mine + "/hooks/secret-guard.py", HOOK),
            ("a working path in another marketplace's cache",
             other + "/hooks/secret-guard.py", HOOK),
            ("this version's own folder", live, HOOK),
            ("a path the shell expands", "$HOME/soul/hooks/secret-guard.py", HOOK),
            ("no Soul marker", gone, ours),
            ("the marker, but another tool's guard", "/no/such/linter", HOOK)):
        p, path = hooked(name.replace(" ", "-").replace("'", ""), guard, text=text)
        before = read(path)
        start(new, p)
        check("hook left alone: {}".format(name), read(path) == before, read(path))

    p, path = hooked("linked", gone)
    real = os.path.join(TMP, "shared-hook")
    os.replace(path, real)
    os.symlink(real, path)
    before = read(real)
    start(new, p)
    check("hook left alone: a linked hook file", os.path.islink(path) and read(real) == before)
    p, path = hooked("tracked-dir", gone)
    folder = os.path.join(p, "githooks")
    shutil.copytree(os.path.dirname(path), folder)
    git(p, "config", "core.hooksPath", "githooks")
    before = tree(p)
    write(os.path.join(p, COPY), copy("3.10.0", NEW))
    start(new, p)
    check("hook left alone: a hooks folder outside .git, and the one it replaces",
          read(os.path.join(folder, "pre-push")) == before["githooks/pre-push"]
          and read(path) == before[".git/hooks/pre-push"])
    p = project("hook-nosoul", {"README.md": "x\n"})
    path = os.path.join(p, ".git", "hooks", "pre-push")
    write(path, HOOK.format("pre-push", gone))
    unchanged("hook left alone: a project without Soul", new, p)

    p, path = hooked("wt", gone)
    git(p, "add", "-A")
    git(p, "commit", "-qm", "x", "--no-verify")
    w = os.path.join(TMP, "projects", "hook-wt-linked")
    git(p, "worktree", "add", "-q", w)
    start(new, w)
    check("a session in a git worktree repoints the shared hook", live.encode() in read(path))

    # A marketplace clone is updated in place, so it outlives the version folders.
    clone = os.path.join(HOME, ".claude", "plugins", "marketplaces", "market")
    write(os.path.join(clone, "operations", "CLAUDE.md"), NEW)
    p, path = hooked("clone-noguard", gone)
    start(new, p)
    check("a marketplace clone without the guard script is not chosen",
          live.encode() in read(path), read(path))
    plugin("3.10.0", NEW, clone)
    p, path = hooked("clone", gone)
    start(new, p)
    check("a marketplace clone holding Soul is preferred to the version folder",
          (clone + "/hooks/secret-guard.py").encode() in read(path), read(path))

    for n, ch in enumerate('"$`\\'):
        odd = plugin("3.10.0", NEW, os.path.join(TMP, "odd" + ch + "root"))
        p, path = hooked("odd{}".format(n), gone)
        before = read(path)
        start(odd, p)
        check("an install path holding {} is never put into a shell script".format(ch),
              read(path) == before, read(path))


def this_copy():
    """The real plugin: what it would write, and the one constant kept in two files."""
    r = tool(_ROOT, "write", project("real"))
    data = read(os.path.join(TMP, "projects", "real", COPY))
    first, _, body = data.partition(b"\n")
    with open(os.path.join(_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        version = json.load(f)["version"]
    check("this plugin writes its own rules, word for word, under one comment line",
          r.returncode == 0 and body == read(os.path.join(_ROOT, "operations", "CLAUDE.md"))
          and first.decode().startswith("<!-- Soul System rules, version {}, ".format(version))
          and first.endswith(b"-->") and b"CLAUDE.md" in first, first)
    p = os.path.join(TMP, "projects", "real")
    code = ("import importlib.util as u,sys;s=u.spec_from_file_location('g',sys.argv[1]);"
            "m=u.module_from_spec(s);s.loader.exec_module(m);print(m._is_soul_project(sys.argv[2]))")
    r = subprocess.run([sys.executable, "-c", code, os.path.join(
        _ROOT, "hooks", "pre-completion-verify.py"), p], capture_output=True, text=True, env=ENV)
    check("the completion check knows that header", r.stdout.strip() == "True", r.stderr)
    with open(os.path.join(_ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
        entries = json.load(f)["hooks"]["SessionStart"]
    wired = [(e.get("matcher"), h.get("timeout")) for e in entries for h in e["hooks"]
             if h["command"].endswith('tools/rules-copy.py" session-start')]
    check("the hook runs at every session start", wired == [(None, 10)], wired)


def main():
    old, new = plugin("3.9.1", OLD), plugin("3.10.0", NEW)
    states_and_session_start(old, new)
    git_layouts(old, new)
    write_and_migrate(old, new)
    hand_hooks(old, new)
    this_copy()
    print("{} failed".format(len(FAILS)) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(code)
