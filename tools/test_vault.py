"""Behaviour test for tools/vault.py (the Soul vault, SOUL-I079).

FENCE: a record is never lost or silently unwired. The move must leave every file
readable through the link with the same bytes; a second record for a key the vault
already holds is refused with nothing changed; a broken link is reported, never silent
(it turns the completion gate off and git stays quiet). Labels are no longer a rule
(the owner, 2026-11-13, SOUL-I092): none is needed and none is refused.
Junctions are not exercised here (the fixtures live on the Linux filesystem); the
live junction check is a throwaway run under /mnt/d (recorded with the 3.4.0 release).

Run: python3 tools/test_vault.py  (exit 0 = PASS)
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

_TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vault.py")
# A session's env config (GIT_CONFIG_COUNT/KEY/VALUE) points git's hooks at the guard's
# folder; the sync cases need the vault's own .git/hooks to run, so it is dropped here.
_GIT_ENV = dict({k: v for k, v in os.environ.items()
                 if not re.match(r"GIT_CONFIG_(COUNT|KEY_|VALUE_|PARAMETERS)", k)},
                GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — " + detail))
    if not ok:
        FAILS.append(name)


def run(env, *args, stdin=None):
    return subprocess.run([sys.executable, _TOOL, *args], capture_output=True, text=True,
                          env=env, input=stdin)


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          env=_GIT_ENV)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    return open(path, encoding="utf-8").read()


def project(root, name, files, remote=None, commit=False):
    p = os.path.join(root, name)
    for rel, text in files.items():
        write(os.path.join(p, rel), text)
    git(p, "init", "-q")
    if remote:
        git(p, "remote", "add", "origin", remote)
    if commit:
        git(p, "add", "-A")
        git(p, "commit", "-qm", "init")
    return p


def sync_fixture(tmp, env, name):
    """A vault with a bare remote, another project's committed record, project P linked
    as key `syncer`, and a second clone of the remote (another machine)."""
    b = os.path.join(tmp, "sync-" + name)
    bare, v, clone = (os.path.join(b, n) for n in ("remote.git", "vault", "clone"))
    os.makedirs(b)
    git(b, "init", "-q", "--bare", "-b", "main", bare)
    run(env, "init", v)
    write(os.path.join(v, "projects", "other", "soul", "witness.md"), "# other\nline1\n")
    git(v, "init", "-q", "-b", "main")
    git(v, "add", "-A")
    git(v, "commit", "-qm", "vault")
    git(v, "remote", "add", "origin", bare)
    git(v, "push", "-q", "-u", "origin", "main")
    p = project(b, "proj", {".soul/witness.md": "# W\n"})
    r = run(env, "link", p, "--key", "syncer", "--label", "private", "--vault", v)
    if r.returncode != 0:
        check("sync fixture {} links".format(name), False, r.stderr + r.stdout)
    git(b, "clone", "-q", bare, clone)
    return p, v, bare, clone


def remote_commit(clone, rel, text, msg="m2"):
    git(clone, "pull", "-q")
    write(os.path.join(clone, rel), text)
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", msg)
    git(clone, "push", "-q")


def hook(v, name, body):
    path = os.path.join(v, ".git", "hooks", name)
    write(path, "#!/bin/sh\n" + body)
    os.chmod(path, 0o755)


def worktrees(v):
    return git(v, "worktree", "list", "--porcelain").stdout.count("worktree ")


def tree_bytes(d):
    """{path: bytes} for every file under d except .git — ignored files included."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = [n for n in dirnames if n != ".git"]
        for n in filenames:
            p = os.path.join(dirpath, n)
            out[os.path.relpath(p, d)] = open(p, "rb").read()
    return out


def sync_cases(tmp, env):
    """Sync never touches another session's work in the shared vault tree, and merges
    the server's commits itself only when that is clean and no file it would change is
    in use here (SOUL-243); otherwise NOT PUSHED with nothing changed (fresh-context
    reviews of 3.11.0: cases A, B, F, K from the first, E1, the ignored-file overwrite
    and index.md from the second)."""
    rev = lambda d, ref="HEAD": git(d, "rev-parse", ref).stdout.strip()
    ow = os.path.join("projects", "other", "soul", "witness.md")
    mine = os.path.join("soul", "witness.md")
    lockf = lambda v: os.path.join(v, ".git", "soul-sync.lock")

    def untouched(name, v, before, r, server, bare):
        check(name + ": exit 2, NOT PUSHED, the server unchanged", r.returncode == 2
              and "NOT PUSHED" in r.stderr and rev(bare, "main") == server, r.stdout + r.stderr)
        check(name + ": every file in the vault byte-identical, nothing stashed, no lock",
              tree_bytes(v) == before and git(v, "stash", "list").stdout == ""
              and not os.path.exists(lockf(v)) and worktrees(v) == 1,
              str(sorted(k for k in set(tree_bytes(v)) | set(before)
                         if tree_bytes(v).get(k) != before.get(k))))

    # A — the server changed another project's file that a session here has edited
    p, v, bare, clone = sync_fixture(tmp, env, "A")
    remote_commit(clone, ow, "# other\nline1\nfrom machine 2\n")
    write(os.path.join(v, ow), "# other\nline1\nlocal work of session X\n")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nA1\n")
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("A", v, before, r, server, bare)
    check("A: refused because that file is in use here, named; no merge left in progress",
          "would overwrite " + ow.replace(os.sep, "/") in r.stderr
          and not os.path.exists(os.path.join(v, ".git", "MERGE_HEAD")), r.stderr)
    check("A: our commit is kept here", "A1" in git(v, "show", "HEAD:projects/syncer/" + mine).stdout)
    px = project(os.path.join(tmp, "sync-A"), "projX", {"README.md": "x\n"})
    os.symlink(os.path.join(v, "projects", "other", "soul"), os.path.join(px, ".soul"))
    r = run(env, "sync", px)
    check("A: that session's sync stops too: no conflict markers anywhere",
          r.returncode == 2 and "<<<<<<<" not in read(os.path.join(v, ow))
          and "<<<<<<<" not in git(bare, "show", "main:" + ow).stdout, r.stdout + r.stderr)

    # B — the server moved with a file nobody here touched, a session's uncommitted edit
    #     elsewhere: sync merges and pushes both commits (SOUL-243); the edit is kept
    #     byte-for-byte and never stashed or rebased (the post-rewrite hook never fires)
    p, v, bare, clone = sync_fixture(tmp, env, "B")
    far = os.path.join("projects", "far", "soul", "witness.md")
    remote_commit(clone, far, "# far\n")
    write(os.path.join(v, ow), "# other\nline1\nsession X: D1\n")
    hook(v, "post-rewrite", 'printf "session X: D2\\n" >> "{}"\n'.format(os.path.join(v, ow)))
    write(os.path.join(p, ".soul", "witness.md"), "# W\nB1\n")
    git(v, "config", "merge.autoStash", "true")  # a user's config must not bring it back
    stamp = os.stat(os.path.join(v, ow)).st_mtime_ns  # an autostash rewrites the file
    server = rev(bare, "main")
    r = run(env, "sync", p)
    parents = git(bare, "rev-list", "--parents", "-n", "1", "main").stdout.split()
    check("B: merged the server's commit and pushed: exit 0, both commits on the server",
          r.returncode == 0 and "merged the server's 1 commit and pushed" in r.stdout
          and rev(bare, "main") == rev(v) and server in parents[1:] and len(parents) == 3
          and "B1" in git(bare, "show", "main:projects/syncer/" + mine).stdout
          and git(bare, "show", "main:" + far).stdout == "# far\n", r.stdout + r.stderr)
    check("B: the uncommitted edit kept byte-for-byte, nothing stashed, no lock",
          read(os.path.join(v, ow)) == "# other\nline1\nsession X: D1\n"
          and os.stat(os.path.join(v, ow)).st_mtime_ns == stamp
          and git(v, "stash", "list").stdout == "" and not os.path.exists(lockf(v))
          and " M " + ow.replace(os.sep, "/") in "\n" + git(v, "status", "--porcelain").stdout,
          git(v, "status", "--porcelain").stdout)

    # C — both sides changed the same file in this project's folder: a conflict, found
    #     in memory; NOT PUSHED, only sync's own commit made, every file as it was
    p, v, bare, clone = sync_fixture(tmp, env, "C")
    remote_commit(clone, os.path.join("projects", "syncer", mine), "# W\nfrom machine 2\n")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nC1 here\n")
    head0 = rev(v)
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("C", v, before, r, server, bare)
    check("C: says conflict and names the file; HEAD is sync's one commit, no merge",
          "conflict" in r.stderr and "projects/syncer/soul/witness.md" in r.stderr
          and rev(v, "HEAD^") == head0 and git(v, "rev-list", "--parents", "-n", "1", "HEAD")
          .stdout.count(" ") == 1 and not os.path.exists(os.path.join(v, ".git", "MERGE_HEAD"))
          and "C1 here" in git(v, "show", "HEAD:projects/syncer/" + mine).stdout, r.stderr)

    # F — a session writes while sync runs (the hook fires when sync's fetch updates the
    #     remote-tracking ref): the write survives; the test fails if the hook never fired
    p, v, bare, clone = sync_fixture(tmp, env, "F")
    remote_commit(clone, os.path.join("projects", "syncer", mine), "# W\nfrom machine 2\n")
    write(os.path.join(v, ow), "# other\nline1\nsession X: D1\n")
    fired = os.path.join(tmp, "sync-F", "fired")
    hook(v, "reference-transaction",
         '[ "$1" = committed ] || exit 0\nrefs=$(cat)\n[ -e "{0}" ] && exit 0\n'
         'case "$refs" in *refs/remotes/*) ;; *) exit 0 ;; esac\n'
         'touch "{0}"\nprintf "session X: D2 mid-sync\\n" >> "{1}"\n'
         .format(fired, os.path.join(v, ow)))
    write(os.path.join(p, ".soul", "witness.md"), "# W\nF1 here\n")
    server = rev(bare, "main")
    r = run(env, "sync", p)
    text = read(os.path.join(v, ow))
    check("F: the mid-run write fired and survives, with D1; NOT PUSHED; commit kept here",
          os.path.exists(fired) and "session X: D1" in text and "D2 mid-sync" in text
          and r.returncode == 2 and "NOT PUSHED" in r.stderr and rev(bare, "main") == server
          and "F1 here" in git(v, "show", "HEAD:projects/syncer/" + mine).stdout,
          r.stdout + r.stderr + text)

    # K — a path someone staged stays staged when the server moved
    p, v, bare, clone = sync_fixture(tmp, env, "K")
    remote_commit(clone, os.path.join("projects", "far", "soul", "witness.md"), "# far\n")
    write(os.path.join(v, ow), "# other\nline1\nstaged edit\n")
    git(v, "add", ow)
    write(os.path.join(p, ".soul", "handoff.md"), "# H\n")
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("K", v, before, r, server, bare)
    check("K: says something is staged", "something is staged" in r.stderr, r.stderr)
    check("K: the staged path stays staged and uncommitted",
          ow.replace(os.sep, "/") in git(v, "diff", "--cached", "--name-only").stdout
          and "staged edit" not in git(v, "show", "HEAD:" + ow).stdout,
          git(v, "status", "--porcelain").stdout)

    # The server moved with another machine's tracked copy of a file that is ignored and
    # different here (an events.jsonl): never overwritten (review 2: read-tree did)
    p, v, bare, clone = sync_fixture(tmp, env, "ignored")
    ev = os.path.join("projects", "other", "soul", "events.jsonl")
    git(clone, "pull", "-q")
    write(os.path.join(clone, ev), '{"theirs": 1}\n')
    git(clone, "add", "-f", ev)
    git(clone, "commit", "-qm", "theirs")
    git(clone, "push", "-q")
    write(os.path.join(v, ev), '{"mine": 1}\n')
    write(os.path.join(p, ".soul", "witness.md"), "# W\nI1\n")
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("ignored file", v, before, r, server, bare)
    check("ignored file: git would overwrite it silently, so sync names it",
          "would overwrite " + ev.replace(os.sep, "/") in r.stderr, r.stderr)

    # E1 — the upstream names a server branch that does not exist: nothing claimed pushed
    p, v, bare, clone = sync_fixture(tmp, env, "E1")
    empty = os.path.join(tmp, "sync-E1", "empty.git")
    git(tmp, "init", "-q", "--bare", "-b", "main", empty)
    git(v, "remote", "add", "empty", empty)
    git(v, "config", "branch.main.remote", "empty")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nE1\n")
    r = run(env, "sync", p)
    check("E1: the server branch is missing: exit 2, NOT PUSHED, never 'pushed'",
          r.returncode == 2 and "NOT PUSHED" in r.stderr and "pushed\n" not in r.stdout
          and git(empty, "branch", "--list").stdout == "", r.stdout + r.stderr)

    # BH — everything here is already on the server, which has moved on: this copy
    #      catches up (a fast-forward), exit 0, never NOT PUSHED
    p, v, bare, clone = sync_fixture(tmp, env, "BH")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nBH\n")
    run(env, "sync", p)
    remote_commit(clone, "projects/far/soul/witness.md", "# far\n")
    r = run(env, "sync", p)
    check("BH: already on the server, copy behind: caught up, exit 0, not NOT PUSHED",
          r.returncode == 0 and "caught up with the server's 1 commit" in r.stdout
          and rev(v) == rev(bare, "main") and "NOT PUSHED" not in r.stderr,
          r.stdout + r.stderr)
    remote_commit(clone, "projects/far/soul/witness.md", "# far\nagain\n")
    write(os.path.join(v, "projects/far/soul/witness.md"), "# far\nmine\n")
    r = run(env, "sync", p)
    check("BH: behind with that file in use here: exit 0, not caught up, file kept",
          r.returncode == 0 and "already on the server" in r.stdout
          and "NOT PUSHED" not in r.stderr
          and read(os.path.join(v, "projects/far/soul/witness.md")) == "# far\nmine\n",
          r.stdout + r.stderr)

    # REWRITE — the server's history was rewritten (a redaction force-pushed, mind item
    #     6(d)): the removed commit is never merged or pushed back; NOT PUSHED, nothing
    #     changed. Both shapes: diverged, and this copy simply ahead of the rewound server.
    for shape in ("diverged", "rewound"):
        p, v, bare, clone = sync_fixture(tmp, env, "REWRITE-" + shape)
        leak = "projects/other/soul/leak.md"
        remote_commit(clone, leak, "removed later\n", msg="leak")
        git(v, "pull", "-q", "--no-rebase")  # this machine has the commit
        git(clone, "reset", "-q", "--hard", "HEAD~1")
        if shape == "diverged":
            write(os.path.join(clone, "projects/other/soul/clean.md"), "clean\n")
            git(clone, "add", "-A")
            git(clone, "commit", "-qm", "redacted")
        git(clone, "push", "-q", "-f")
        write(os.path.join(p, ".soul", "witness.md"), "# W\nRW\n")
        server, before = rev(bare, "main"), tree_bytes(v)
        r = run(env, "sync", p)
        untouched("REWRITE-" + shape, v, before, r, server, bare)
        check("REWRITE-{}: says the history was rewritten; the removed commit stays off "
              "the server".format(shape), "rewritten" in r.stderr
              and git(bare, "show", "main:" + leak).returncode != 0, r.stdout + r.stderr)
        r = run(env, "sync", p)
        check("REWRITE-{}: the next sync stops too (the fetch did not move @{{u}} past "
              "the evidence)".format(shape), r.returncode == 2 and "rewritten" in r.stderr
              and git(bare, "show", "main:" + leak).returncode != 0, r.stdout + r.stderr)

    # HOOK / GPG — a vault hook that fails a merge commit, or signing that cannot work:
    #     the merge commit is built without hooks or signing, so no merge is left half
    #     done (no MERGE_HEAD, nothing staged) and the merge goes through
    for name in ("HOOK", "GPG"):
        p, v, bare, clone = sync_fixture(tmp, env, name)
        remote_commit(clone, os.path.join("projects", "far", "soul", "witness.md"), "# far\n")
        write(os.path.join(v, "projects", "syncer", mine), "# W\n{}\n".format(name))
        git(v, "add", "-A", "projects/syncer")
        git(v, "commit", "-qm", "this machine's commit, before the hooks or signing")
        if name == "HOOK":
            for h in ("pre-merge-commit", "prepare-commit-msg", "commit-msg"):
                hook(v, h, "exit 1\n")
        else:
            git(v, "config", "commit.gpgSign", "true")
            git(v, "config", "gpg.program", "false")
        write(os.path.join(v, ow), "# other\nline1\nsession X\n")
        server = rev(bare, "main")
        r = run(env, "sync", p)
        check(name + ": no merge left half done; merged and pushed, or NOT PUSHED with "
              "nothing changed", not os.path.exists(os.path.join(v, ".git", "MERGE_HEAD"))
              and git(v, "diff", "--cached", "--name-only").stdout == ""
              and read(os.path.join(v, ow)) == "# other\nline1\nsession X\n"
              and ((r.returncode == 0 and rev(bare, "main") == rev(v)
                    and server in git(v, "rev-list", "--parents", "-n", "1", "HEAD").stdout)
                   or (r.returncode == 2 and rev(bare, "main") == server
                       and not os.path.exists(os.path.join(v, "projects", "far")))),
              r.stdout + r.stderr)

    # RACE — a session writes an ignored file the merge brings in, after sync's checks
    #     and before git moves the tree (a wrapper git writes it as `merge` starts): the
    #     session's bytes survive; NOT PUSHED, the server unchanged, no merge half done
    wrap = os.path.join(tmp, "race-bin")
    write(os.path.join(wrap, "git"),
          '#!/bin/sh\nfor a in "$@"; do\n  if [ "$a" = merge ]; then\n'
          '    mkdir -p "$(dirname "$RACE_FILE")"; printf "%s" "$RACE_TEXT" > "$RACE_FILE"; '
          'break\n  fi\ndone\nexec "{}" "$@"\n'.format(shutil.which("git")))
    os.chmod(os.path.join(wrap, "git"), 0o755)
    for shape in ("diverged", "behind"):
        p, v, bare, clone = sync_fixture(tmp, env, "RACE-" + shape)
        ev = os.path.join("projects", "other", "soul", "events.jsonl")
        if shape == "behind":
            run(env, "sync", p)
        git(clone, "pull", "-q")
        write(os.path.join(clone, ev), "theirs\n")
        git(clone, "add", "-f", ev)
        git(clone, "commit", "-qm", "theirs")
        git(clone, "push", "-q")
        if shape == "diverged":
            write(os.path.join(p, ".soul", "witness.md"), "# W\nRACE\n")
        server = rev(bare, "main")
        renv = dict(env, PATH=wrap + os.pathsep + env.get("PATH", ""),
                    RACE_FILE=os.path.join(v, ev), RACE_TEXT="session X in the window\n")
        r = run(renv, "sync", p)
        check("RACE-{}: the file written in the window survives; nothing merged, no merge "
              "half done".format(shape), read(os.path.join(v, ev)) == "session X in the window\n"
              and rev(bare, "main") == server and rev(v) != server
              and not os.path.exists(os.path.join(v, ".git", "MERGE_HEAD"))
              and r.returncode == (0 if shape == "behind" else 2), r.stdout + r.stderr)

    # RENAME — the server renamed a file that has an uncommitted edit here: the old path
    #     counts as changed by the merge, so the edit is never dropped
    p, v, bare, clone = sync_fixture(tmp, env, "RENAME")
    git(clone, "pull", "-q")
    git(clone, "mv", ow, "projects/other/soul/w2.md")
    git(clone, "commit", "-qm", "ren")
    git(clone, "push", "-q")
    write(os.path.join(v, ow), "# other\nline1\nsession X dirty\n")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nREN\n")
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("RENAME", v, before, r, server, bare)
    check("RENAME: names the renamed-away path in use", "would overwrite " + ow.replace(
        os.sep, "/") in r.stderr, r.stderr)


    # INDEX — index.md dirty here (link leaves it so) and the server changed it too:
    #         refused, the local copy kept, and the line names the discard (index.md is
    #         regenerated); after it, sync merges, pushes and regenerates index.md
    p, v, bare, clone = sync_fixture(tmp, env, "INDEX")
    remote_commit(clone, "index.md", "# index from the other machine\n")
    write(os.path.join(v, "index.md"), "# regenerated here\n")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nIX\n")
    server, before = rev(bare, "main"), tree_bytes(v)
    r = run(env, "sync", p)
    untouched("INDEX", v, before, r, server, bare)
    named = "`git -C {} checkout -- index.md`".format(v)
    m1 = git(v, "checkout", "--", "index.md") if named in r.stderr else None
    r2 = run(env, "sync", p)
    idx = read(os.path.join(v, "index.md"))
    check("INDEX: the named discard lets the next sync merge and push; index.md "
          "regenerated, not committed", m1 is not None and m1.returncode == 0
          and r2.returncode == 0 and "merged the server's 1 commit and pushed" in r2.stdout
          and "Generated by `tools/vault.py index`" in idx and "syncer" in idx
          and git(bare, "show", "main:index.md").stdout == "# index from the other machine\n"
          and git(v, "stash", "list").stdout == "", r.stderr + r2.stdout + r2.stderr)

    # INDEX-ELSEWHERE — the server changed another file, index.md is dirty here: the
    #        merge goes through, and index.md is regenerated in place, uncommitted
    p, v, bare, clone = sync_fixture(tmp, env, "INDEX-ELSEWHERE")
    write(os.path.join(clone, "projects", "far", "project.md"), "---\ntags: [far]\n---\n")
    remote_commit(clone, os.path.join("projects", "far", "soul", "witness.md"), "# far\n")
    write(os.path.join(v, "index.md"), "# regenerated here\n")
    write(os.path.join(p, ".soul", "witness.md"), "# W\nPE\n")
    r = run(env, "sync", p)
    idx = read(os.path.join(v, "index.md"))
    check("INDEX-ELSEWHERE: a dirty index.md does not block; merged and pushed; index.md "
          "regenerated with the server's project, left uncommitted",
          r.returncode == 0 and "merged the server's 1 commit and pushed" in r.stdout
          and "[far](projects/far/project.md)" in idx and "syncer" in idx
          and git(bare, "show", "main:projects/syncer/" + mine).stdout == "# W\nPE\n"
          and "index.md" in git(v, "status", "--porcelain", "--", "index.md").stdout
          and "far" not in git(bare, "show", "main:index.md").stdout
          and git(v, "stash", "list").stdout == "", r.stdout + r.stderr + idx)

    # A refused push (the server's hook says no): exit 2
    p, v, bare, clone = sync_fixture(tmp, env, "refused")
    write(os.path.join(bare, "hooks", "pre-receive"), "#!/bin/sh\nexit 1\n")
    os.chmod(os.path.join(bare, "hooks", "pre-receive"), 0o755)
    write(os.path.join(p, ".soul", "witness.md"), "# W\nR1\n")
    server = rev(bare, "main")
    r = run(env, "sync", p)
    check("a refused push: exit 2, NOT PUSHED, the server unchanged",
          r.returncode == 2 and "NOT PUSHED" in r.stderr and "refused" in r.stderr
          and rev(bare, "main") == server, r.stdout + r.stderr)

    # I — no upstream: committed here, NOT PUSHED, and not a success
    p, v, bare, clone = sync_fixture(tmp, env, "I")
    git(v, "branch", "--unset-upstream")
    write(os.path.join(p, ".soul", "new.md"), "n\n")
    r = run(env, "sync", p)
    check("I: no upstream: NOT PUSHED, exit 2", r.returncode == 2 and "NOT PUSHED" in r.stderr,
          r.stdout + r.stderr)

    # A failed run (the server is unreachable) leaves no lock behind
    p, v, bare, clone = sync_fixture(tmp, env, "fail")
    git(v, "remote", "set-url", "origin", os.path.join(tmp, "no-such-remote.git"))
    write(os.path.join(p, ".soul", "x.md"), "x\n")
    r = run(env, "sync", p)
    check("a failed run: exit 2, the lock removed", r.returncode == 2
          and not os.path.exists(lockf(v)), r.stdout + r.stderr)

    # J — a killed sync leaves only its lock (git finishes on its own and leaves no lock of
    #     its own); the next sync reports it as stale with the removal step
    p, v, bare, clone = sync_fixture(tmp, env, "J")
    mark = os.path.join(tmp, "sync-J", "in-push")
    hook(v, "pre-push", 'touch "{}"\nsleep 2\n'.format(mark))
    write(os.path.join(p, ".soul", "handoff.md"), "# H\n")
    proc = subprocess.Popen([sys.executable, _TOOL, "sync", p], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(200):
        if os.path.exists(mark):
            break
        time.sleep(0.05)
    proc.send_signal(signal.SIGTERM)
    proc.communicate(timeout=30)
    time.sleep(3)  # the orphaned git push finishes its hook and exits
    r = run(env, "sync", p)
    check("J: killed: only soul-sync.lock is left; the next sync says it looks stale, "
          "with the removal step", os.path.exists(mark) and r.returncode == 4
          and "looks stale" in r.stderr and "remove " + lockf(v) in r.stderr
          and not os.path.exists(os.path.join(v, ".git", "index.lock"))
          and not os.path.exists(os.path.join(v, ".git", "HEAD.lock")), r.stderr)
    if os.path.exists(lockf(v)):
        os.remove(lockf(v))
    r = run(env, "sync", p)
    check("J: after the lock is removed by hand, sync runs", r.returncode == 0, r.stdout + r.stderr)

    # The lock: a live holder is "held", a dead one "looks stale" with the removal step
    p, v, bare, clone = sync_fixture(tmp, env, "lock")
    lock = lockf(v)
    host = __import__("socket").gethostname()
    write(lock, "pid={} host={} key=x started=now\n".format(os.getpid(), host))
    r = run(env, "sync", p)
    check("a live holder: exit 4, held by a running sync, no removal step",
          r.returncode == 4 and "held by a running sync" in r.stderr and "remove" not in r.stderr,
          r.stderr)
    write(lock, "pid=999999 host={} key=x started=now\n".format(host))
    r = run(env, "sync", p)
    check("a dead holder: exit 4, looks stale, says remove <path> after checking",
          r.returncode == 4 and "looks stale" in r.stderr and "remove " + lock in r.stderr
          and os.path.exists(lock), r.stderr)

def second_vault_cases(tmp, env, registered):
    """A project may link to any vault, not only the machine's default (the owner,
    2026-11-13, SOUL-I092): check, session-start and sync follow its .soul link into a
    second vault, and link allows that vault in the project's local settings. Regression
    checks — true before the change that dropped labels."""
    p, v, bare, clone = sync_fixture(tmp, env, "second")
    reg_head = git(registered, "rev-parse", "HEAD").stdout.strip()
    rv = os.path.realpath(v)
    st = json.loads(run(env, "check", p, "--json").stdout or "{}")
    check("second vault: check follows the link there", st.get("state") == "linked"
          and os.path.realpath(st.get("target") or "/").startswith(rv + os.sep), json.dumps(st))
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": p})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("second vault: session-start names it", "lives in the vault" in ctx
          and os.path.join(v, "projects", "syncer", "soul") in ctx
          and "systemMessage" not in out, json.dumps(out))
    sl = json.load(open(os.path.join(p, ".claude", "settings.local.json")))
    check("second vault: link allowed it in .claude/settings.local.json",
          rv in sl["permissions"]["additionalDirectories"], json.dumps(sl))
    write(os.path.join(p, ".soul", "witness.md"), "# W\nSECOND\n")
    r = run(env, "sync", p)
    check("second vault: sync commits and pushes there, the default vault untouched",
          r.returncode == 0 and "pushed" in r.stdout
          and "SECOND" in git(bare, "show", "main:projects/syncer/soul/witness.md").stdout
          and git(registered, "rev-parse", "HEAD").stdout.strip() == reg_head
          and not os.path.exists(os.path.join(registered, "projects", "syncer")),
          r.stdout + r.stderr)


def main():
    tmp = tempfile.mkdtemp(prefix="soul-vault-test-")
    env = dict(_GIT_ENV, XDG_CONFIG_HOME=os.path.join(tmp, "config"), SOUL_VAULT_FORCE_WSL="0")
    vault = os.path.join(tmp, "vault")

    # 1 — init scaffolds, never overwrites, registers one default vault per machine
    r = run(env, "init", vault, "--register")
    check("init scaffolds", r.returncode == 0 and all(os.path.exists(os.path.join(vault, f))
          for f in ("vault.md", ".gitignore", "index.md", "projects")), r.stderr)
    ga = os.path.join(vault, ".gitattributes")
    check("init writes the line-ending rule", os.path.isfile(ga)
          and "* text=auto eol=lf" in read(ga))
    check("init makes a new vault a git repo on main, the scaffold as its one commit",
          git(vault, "symbolic-ref", "--short", "HEAD").stdout.strip() == "main"
          and git(vault, "rev-list", "--count", "HEAD").stdout.strip() == "1"
          and git(vault, "status", "--porcelain").stdout == ""
          and os.path.realpath(git(vault, "rev-parse", "--show-toplevel").stdout.strip())
          == os.path.realpath(vault), r.stdout + git(vault, "status", "--porcelain").stdout)
    write(os.path.join(vault, "vault.md"), "# mine\n")
    r = run(env, "init", vault, "--register")
    check("init never overwrites", r.returncode == 0 and read(os.path.join(vault, "vault.md")) == "# mine\n")
    check("init again on its own repo: no new commit",
          git(vault, "rev-list", "--count", "HEAD").stdout.strip() == "1", r.stdout)
    check("where names the vault", run(env, "where").stdout.strip() == vault)
    other = os.path.join(tmp, "other-vault")
    r = run(env, "init", other, "--register")
    check("a second default vault on one machine is refused, before anything is written",
          r.returncode == 2 and "one default vault per machine" in r.stderr
          and not os.path.exists(other)
          and read(os.path.join(tmp, "config", "soul", "vault")).strip() == vault, r.stderr)

    # 1b — init and git: a folder inside another repo is left alone and said so; an
    #      existing repo is never re-initialised or committed in; no git identity leaves
    #      the repo made with no commit, and says so
    outer = os.path.join(tmp, "outer")
    os.makedirs(outer)
    git(outer, "init", "-q", "-b", "main")
    write(os.path.join(outer, "f.txt"), "x\n")
    git(outer, "add", "f.txt")
    git(outer, "commit", "-qm", "outer")
    inner = os.path.join(outer, "soul-vault")
    r = run(env, "init", inner)
    check("init inside another repo: scaffolded, no repo of its own, one line says it "
          "cannot be synced, the outer repo uncommitted", r.returncode == 0
          and os.path.isfile(os.path.join(inner, "vault.md"))
          and not os.path.exists(os.path.join(inner, ".git"))
          and "cannot be synced" in r.stdout
          and git(outer, "rev-list", "--count", "HEAD").stdout.strip() == "1", r.stdout + r.stderr)
    own = os.path.join(tmp, "own-repo")
    os.makedirs(own)
    git(own, "init", "-q", "-b", "trunk")
    write(os.path.join(own, "README.md"), "mine\n")
    git(own, "add", "README.md")
    git(own, "commit", "-qm", "theirs")
    head0 = git(own, "rev-parse", "HEAD").stdout.strip()
    r = run(env, "init", own)
    check("init on an existing repo: scaffold added, never re-initialised or committed",
          r.returncode == 0 and os.path.isfile(os.path.join(own, "vault.md"))
          and git(own, "rev-parse", "HEAD").stdout.strip() == head0
          and git(own, "symbolic-ref", "--short", "HEAD").stdout.strip() == "trunk"
          and git(own, "rev-list", "--count", "HEAD").stdout.strip() == "1"
          and "?? vault.md" in git(own, "status", "--porcelain").stdout,
          r.stdout + git(own, "status", "--porcelain").stdout)
    # R4 (review of v3.13.0): on a folder that is already its own repo the scaffold is
    # left uncommitted, and one line says so; a second init that writes nothing is quiet.
    check("init on an existing repo: one line says the scaffold was not committed",
          "own-repo is already a git repo" in r.stdout and "not committed" in r.stdout
          and "not committed" not in run(env, "init", own).stdout, r.stdout)
    noid_env = {k: v for k, v in env.items()
                if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_")) and k != "EMAIL"}
    noid_env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="user.useConfigOnly",
                    GIT_CONFIG_VALUE_0="true")
    noid = os.path.join(tmp, "noid-vault")
    r = run(noid_env, "init", noid)
    check("init with no git identity: a repo with no commit, one line says so, exit 0",
          r.returncode == 0 and os.path.isdir(os.path.join(noid, ".git"))
          and git(noid, "rev-parse", "--verify", "-q", "HEAD").returncode != 0
          and "no first commit" in r.stdout, r.stdout + r.stderr)
    # R5: a `git add` that fails for a reason other than the identity is named as such
    # (here a .gitignore already in the folder ignores index.md), never as "set user.name".
    ign = os.path.join(tmp, "ignoring-vault")
    write(os.path.join(ign, ".gitignore"), "index.md\n")
    r = run(env, "init", ign)
    check("init where git add fails: the line names git add and its reason, not the "
          "identity, exit 0", r.returncode == 0 and "git add failed" in r.stdout
          and "ignored" in r.stdout and "user.name" not in r.stdout, r.stdout + r.stderr)
    # R12: only the scaffold is committed, never other files already in the folder.
    full = os.path.join(tmp, "full-vault")
    write(os.path.join(full, "notes", "private.txt"), "mine\n")
    write(os.path.join(full, "loose.md"), "x\n")
    r = run(env, "init", full)
    check("init on a folder with other files: the first commit holds only the scaffold",
          sorted(git(full, "ls-files").stdout.split()) == sorted(
              [".gitattributes", ".gitignore", "index.md", "projects/.gitkeep", "vault.md"])
          and "?? loose.md" in git(full, "status", "--porcelain").stdout,
          r.stdout + git(full, "ls-files").stdout)

    # 2 — .soul layout, untracked record: moved, same bytes through the link, wired
    files = {".soul/witness.md": "# W\nSOUL-1\n", ".soul/ideas.md": "# I\n",
             ".soul/mind.md": "# Mind\n", ".soul/sub/deep.md": "deep\n",
             ".claude/settings.local.json": json.dumps({"permissions": {"allow": ["Bash(ls)"]}}),
             "CLAUDE.md": "@~/soul/operations/CLAUDE.md\n@.soul/mind.md\n", "README.md": "x\n"}
    a = project(tmp, "alpha", files, remote="git@example.com:me/alpha.git")
    git(a, "add", "README.md", "CLAUDE.md")
    git(a, "commit", "-qm", "init")
    r = run(env, "link", a, "--key", "alpha", "--label", "private", "--tags", "soul,tools")
    soul = os.path.join(a, ".soul")
    target = os.path.join(vault, "projects", "alpha", "soul")
    check("link succeeds", r.returncode == 0, r.stderr + r.stdout)
    check(".soul is now a link into the vault", os.path.islink(soul)
          and os.path.realpath(soul) == os.path.realpath(target))
    check("every file reads the same through the link",
          all(read(os.path.join(a, rel)) == text for rel, text in files.items()
              if rel.startswith(".soul/")))
    check("no parked copy left behind", not os.path.exists(soul + ".vault-moving"))
    pm = read(os.path.join(vault, "projects", "alpha", "project.md"))
    check("project.md carries label, tags (in Obsidian's list form), remote",
          "label: private" in pm and "\ntags:\n  - soul\n  - tools\n" in pm
          and "contributes" not in pm and "remote: git@example.com:me/alpha.git" in pm, pm)
    st = json.load(open(os.path.join(a, ".claude", "settings.local.json")))
    check("vault allowed, other settings kept",
          os.path.realpath(vault) in st["permissions"]["additionalDirectories"]
          and st["permissions"]["allow"] == ["Bash(ls)"], json.dumps(st))
    status = git(a, "status", "--porcelain").stdout
    check("git status is clean of .soul and the local settings", status.strip() == "", status)
    write(os.path.join(soul, "witness.md"), "# W\nSOUL-1\nSOUL-2\n")
    check("a write through the link lands in the vault",
          "SOUL-2" in read(os.path.join(target, "witness.md")))
    r = run(env, "link", a, "--key", "alpha", "--label", "private")
    exclude = read(os.path.join(a, ".git", "info", "exclude"))
    check("re-running link is a no-op", r.returncode == 0 and "already linked" in r.stdout
          and exclude.splitlines().count(".soul") == 1, r.stdout + r.stderr)

    # 3 — root layout, tracked: stores moved into .soul/, Mind import repointed, tracked named
    b = project(tmp, "beta", {"witness.md": "# W\n", "ideas.md": "# I\n", "mind.md": "# M\n",
                              "CLAUDE.md": "@~/soul/operations/CLAUDE.md\n@mind.md\n"}, commit=True)
    r = run(env, "link", b, "--key", "beta", "--label", "public")
    check("root layout links", r.returncode == 0, r.stderr)
    check("root stores now read through .soul", all(os.path.isfile(os.path.join(b, ".soul", n))
          for n in ("witness.md", "ideas.md", "mind.md"))
          and not os.path.exists(os.path.join(b, "witness.md")))
    check("Mind import repointed", "@.soul/mind.md" in read(os.path.join(b, "CLAUDE.md"))
          and "\n@mind.md" not in read(os.path.join(b, "CLAUDE.md")))
    check("still-tracked record named for the owner", "STILL TRACKED" in r.stdout
          and "witness.md" in r.stdout, r.stdout)
    check("no plan.md, no plan note", "note: plan.md" not in r.stdout, r.stdout)

    # 3a — root layout with a root plan.md: the plan stays (it may be the project's own),
    #      and link says Soul no longer reads it there (v3.19.0: the plan beside witness.md).
    bp = project(tmp, "beta-plan", {"witness.md": "# W\n", "plan.md": "# Plan\n"}, commit=True)
    r = run(env, "link", bp, "--key", "beta-plan", "--label", "public")
    check("root plan.md stays at the root", r.returncode == 0
          and os.path.isfile(os.path.join(bp, "plan.md"))
          and not os.path.exists(os.path.join(bp, ".soul", "plan.md")), r.stdout + r.stderr)
    check("link names the plan it no longer reads", "note: plan.md stays at the project root"
          in r.stdout and "move it into .soul/" in r.stdout, r.stdout)

    # 3b — labels are no longer a rule (the owner, 2026-11-13, SOUL-I092): none needed,
    #      none refused; a given one is still written. Tags in Obsidian's own form.
    nl = project(tmp, "unlabelled", {".soul/witness.md": "# W\n"})
    r = run(env, "link", nl, "--key", "unlabelled")
    upm = os.path.join(vault, "projects", "unlabelled", "project.md")
    check("a link with no label succeeds and writes no label: line", r.returncode == 0
          and os.path.islink(os.path.join(nl, ".soul")) and os.path.isfile(upm)
          and "label:" not in read(upm) and "tags:" not in read(upm),
          r.stdout + r.stderr + (read(upm) if os.path.isfile(upm) else ""))
    rs = project(tmp, "restricted-ok", {".soul/witness.md": "# W\n"})
    r = run(env, "link", rs, "--key", "restricted-ok", "--label", "restricted")
    rpm = os.path.join(vault, "projects", "restricted-ok", "project.md")
    check("--label restricted is no longer refused; the label is written as given",
          r.returncode == 0 and os.path.islink(os.path.join(rs, ".soul"))
          and os.path.isfile(rpm) and "\nlabel: restricted\n" in read(rpm), r.stdout + r.stderr)
    tg = project(tmp, "tagged", {".soul/witness.md": "# W\n"})
    r = run(env, "link", tg, "--key", "tagged", "--tags", "#First Tag, second/nested,")
    tpm = os.path.join(vault, "projects", "tagged", "project.md")
    check("--tags: a list in Obsidian's form, '#' dropped, spaces made hyphens",
          r.returncode == 0 and os.path.isfile(tpm)
          and "\ntags:\n  - First-Tag\n  - second/nested\nremote:" in read(tpm),
          r.stdout + r.stderr + (read(tpm) if os.path.isfile(tpm) else ""))
    bt = project(tmp, "badtag", {".soul/witness.md": "# W\n"})
    for bad in ("2026", "ok,#"):
        r = run(env, "link", bt, "--key", "badtag", "--tags", bad)
        check("a tag that is all digits or empty ({!r}) is refused, naming Obsidian's rule, "
              "nothing changed".format(bad), r.returncode == 2 and "Obsidian" in r.stderr
              and not os.path.islink(os.path.join(bt, ".soul"))
              and not os.path.exists(os.path.join(vault, "projects", "badtag")), r.stderr)
    # R1 (review of v3.13.0): only letters (any script), digits, _ - / — anything else
    # once wrote front matter a YAML reader rejects whole (`*star`, `[open`).
    for bad in ("*star", "[open", "x:", "a: b", "a|b", "1.5", 'q"x', "~"):
        r = run(env, "link", bt, "--key", "badtag", "--tags", "ok," + bad)
        check("a tag with a character Obsidian does not take ({!r}) is refused, naming its "
              "rule, nothing changed".format(bad), r.returncode == 2
              and "Obsidian" in r.stderr and "nothing changed" in r.stderr
              and not os.path.islink(os.path.join(bt, ".soul"))
              and not os.path.exists(os.path.join(vault, "projects", "badtag")), r.stderr)
    yw = project(tmp, "yamlword", {".soul/witness.md": "# W\n"})
    r = run(env, "link", yw, "--key", "yamlword", "--tags", "True,null,ok,v\u00e4der,n/2")
    ypm = os.path.join(vault, "projects", "yamlword", "project.md")
    check("a tag that is a bare YAML word is written in double quotes; letters of any "
          "script and a nesting slash are kept",
          r.returncode == 0 and os.path.isfile(ypm) and '\ntags:\n  - "True"\n  - "null"\n'
          '  - ok\n  - v\u00e4der\n  - n/2\nremote:' in read(ypm),
          r.stdout + r.stderr + (read(ypm) if os.path.isfile(ypm) else ""))
    # R10: the dry run shows the tags it would write; tags given for a project.md the
    # vault already holds are not written, and one line says so.
    dr = project(tmp, "dryrun", {".soul/witness.md": "# W\n"})
    r = run(env, "link", dr, "--key", "dryrun", "--tags", "one,two words", "--dry-run")
    check("dry run: the tags that would be written are shown",
          r.returncode == 0 and "tags: one, two-words" in r.stdout
          and not os.path.exists(os.path.join(vault, "projects", "dryrun")), r.stdout + r.stderr)
    before = read(tpm)
    r = run(env, "link", tg, "--key", "tagged", "--tags", "later")
    check("tags for a project.md the vault already holds: not written, one line says so",
          r.returncode == 0 and read(tpm) == before and "tags not written" in r.stdout,
          r.stdout + r.stderr)

    # 4 — refusals change nothing
    c = project(tmp, "gamma", {".soul/witness.md": "# W\n"})
    r = run(env, "link", c, "--key", "alpha", "--label", "private")
    check("a second record for a held key refused", r.returncode == 2
          and os.path.isdir(os.path.join(c, ".soul")) and not os.path.islink(os.path.join(c, ".soul")),
          r.stderr)
    write(os.path.join(c, ".claude", "settings.local.json"), "{ not json")
    r = run(env, "link", c, "--key", "gamma", "--label", "private")
    check("invalid local settings: refused before anything moves", r.returncode == 2
          and read(os.path.join(c, ".claude", "settings.local.json")) == "{ not json"
          and not os.path.islink(os.path.join(c, ".soul"))
          and not os.path.exists(os.path.join(vault, "projects", "gamma")), r.stderr)
    write(os.path.join(c, ".claude", "settings.local.json"), '{"permissions": []}')
    r = run(env, "link", c, "--key", "gamma", "--label", "private")
    check("misshaped local settings: refused before anything moves", r.returncode == 2
          and not os.path.islink(os.path.join(c, ".soul")), r.stderr)
    os.remove(os.path.join(c, ".claude", "settings.local.json"))
    os.makedirs(os.path.join(c, ".soul.vault-moving"))
    r = run(env, "link", c, "--key", "gamma", "--label", "private")
    check("a leftover parked copy refuses the run", r.returncode == 2
          and not os.path.islink(os.path.join(c, ".soul")), r.stderr)
    os.rmdir(os.path.join(c, ".soul.vault-moving"))
    r = run(env, "link", c, "--key", "../x", "--label", "private")
    check("a key with a path in it refused", r.returncode == 2, r.stderr)

    # 4b — a same-named project from another repo is never matched or linked
    d = project(os.path.join(tmp, "elsewhere"), "alpha", {"README.md": "x\n"},
                remote="git@example.com:someone/else.git")
    r = run(env, "check", d, "--json")
    check("different remote, same name: no match", json.loads(r.stdout)["vault_has"] is None,
          r.stdout)
    r = run(env, "link", d, "--key", "alpha", "--label", "private")
    check("different remote: link refused", r.returncode == 2
          and not os.path.lexists(os.path.join(d, ".soul")), r.stderr)

    h = project(os.path.join(tmp, "nr1"), "site", {".soul/witness.md": "# A\n"})
    run(env, "link", h, "--key", "site", "--label", "private")
    h2 = project(os.path.join(tmp, "nr2"), "site", {".soul/witness.md": "# B\n"},
                 remote="git@github.com:me/site.git")
    r = run(env, "check", h2)
    check("no remote in the vault, a remote here: no TWO COPIES alarm", r.returncode == 0
          and "TWO COPIES" not in r.stdout, r.stdout)
    h3 = project(tmp, "alpha-case", {"README.md": "x\n"}, remote="git@github.com:Me/Alpha.git")
    write(os.path.join(vault, "projects", "casey", "project.md"),
          "---\nkey: casey\nremote: https://github.com/me/alpha\n---\n")
    os.makedirs(os.path.join(vault, "projects", "casey", "soul"))
    r = run(env, "check", h3, "--json")
    check("github remotes match regardless of letter case",
          json.loads(r.stdout)["vault_has"] == "casey", r.stdout)

    # 4c — root-layout edge cases: CRLF kept, list-form import repointed, odd forms flagged,
    #      a credential in the remote never reaches the vault
    e = project(tmp, "delta", {"witness.md": "# W\n", "mind.md": "# M\n",
                               "AGENTS.md": "x\r\n- @mind.md\r\n",
                               "CLAUDE.md": "see mind.md for notes\n"},
                remote="https://me:ghp_SECRET@example.com/me/delta.git")
    r = run(env, "link", e, "--key", "delta", "--label", "private")
    agents = open(os.path.join(e, "AGENTS.md"), "rb").read()
    check("CRLF kept and the list-form import repointed",
          agents == b"x\r\n- @.soul/mind.md\r\n", repr(agents))
    check("a mind.md mention not repointed is flagged", "CHECK BY HAND: CLAUDE.md" in r.stdout,
          r.stdout)
    check("no credential in project.md",
          "ghp_SECRET" not in read(os.path.join(vault, "projects", "delta", "project.md")))
    lm = project(tmp, "local-md", {"witness.md": "# W\n", "mind.md": "# M\n",
                                   "CLAUDE.local.md": "@~/soul/operations/CLAUDE.md\n@mind.md\n"})
    r = run(env, "link", lm, "--key", "local-md", "--label", "private")
    check("the Mind import in CLAUDE.local.md is repointed too (mining pass 3)",
          r.returncode == 0 and "@.soul/mind.md" in read(os.path.join(lm, "CLAUDE.local.md")),
          r.stdout + r.stderr)

    # 5 — a new machine: the clone has no record, the vault holds it → found and re-linked
    a2 = project(tmp, "alpha-clone", {"README.md": "x\n"}, remote="https://example.com/me/alpha")
    r = run(env, "check", a2, "--json")
    check("check finds the vault's record by remote", json.loads(r.stdout)["vault_has"] == "alpha",
          r.stdout)
    r = run(env, "link", a2, "--key", "alpha", "--label", "private")
    check("relink on a new machine", r.returncode == 0 and "SOUL-2" in read(
          os.path.join(a2, ".soul", "witness.md")), r.stderr + r.stdout)

    # 5b — a git reset of a still-tracked record splits it: check says TWO COPIES
    git(b, "reset", "-q", "--hard")
    r = run(env, "check", b)
    check("reset of a tracked record: TWO COPIES reported", r.returncode == 1
          and "TWO COPIES" in r.stdout, r.stdout + r.stderr)
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": b})).stdout or "{}")
    check("two copies is loud at session start", "TWO COPIES" in out.get("systemMessage", ""))

    g = project(tmp, "epsilon", {".soul/witness.md": "# W\n", "README.md": "x\n"}, commit=True)
    run(env, "link", g, "--key", "epsilon", "--label", "private")
    git(g, "reset", "-q", "--hard")
    r = run(env, "check", g)
    check("reset of a tracked .soul/: link replaced, TWO COPIES reported", r.returncode == 1
          and "TWO COPIES" in r.stdout and not os.path.islink(os.path.join(g, ".soul")),
          r.stdout + r.stderr)

    # 5c — a broken link only re-links to the key its target named
    f = project(tmp, "one", {"README.md": "x\n"})
    os.symlink(os.path.join(vault, "projects", "one", "soul"), os.path.join(f, ".soul"))
    r = run(env, "link", f, "--key", "alpha", "--label", "private")
    check("broken link re-linked only to its own key", r.returncode == 2
          and not os.path.exists(os.path.join(f, ".soul")), r.stderr)

    # 5d — a vault named but not cloned is not "no vault"
    env2 = dict(env, XDG_CONFIG_HOME=os.path.join(tmp, "config2"))
    write(os.path.join(tmp, "config2", "soul", "vault"), os.path.join(tmp, "not-cloned") + "\n")
    check("where: named but missing exits 3", run(env2, "where").returncode == 3)
    check("where: none named exits 1",
          run(dict(env, XDG_CONFIG_HOME=os.path.join(tmp, "config3")), "where").returncode == 1)

    # 5e — the index: one row per project.md, latest witness, hand-added non-Soul projects
    #      listed; whatever the label says, or none (labels are no longer a rule); tags
    #      from `tags:`, else an old `contributes:`
    write(os.path.join(vault, "projects", "notes", "project.md"),
          "---\nkey: notes\nlabel: private\ncontributes: [research]\n---\n")
    write(os.path.join(vault, "projects", "secret", "project.md"),
          "---\nkey: secret\nlabel: restricted\n---\n")
    write(os.path.join(vault, "projects", "secret2", "project.md"),
          "---\nkey: secret2\nlabel: \"Restricted\"\n---\n")
    write(os.path.join(vault, "projects", "nolabel", "project.md"), "---\nkey: nolabel\n---\n")
    write(os.path.join(vault, "projects", "both", "project.md"),
          "---\nkey: both\ntags:\n  - new-tag\n  - \"quoted\"\ncontributes: [old]\n---\n")
    write(os.path.join(vault, "projects", "bare", "soul", "witness.md"), "# no project.md\n")
    # R12: a project.md with no front matter is still a project.
    write(os.path.join(vault, "projects", "nofm", "project.md"), "# just a note\n")
    # R6: a hand-written list under remote: or sidecar: is not a list to the tools (only
    # tags: and contributes: are); it once crashed check, index and status.
    write(os.path.join(vault, "projects", "listremote", "project.md"),
          "---\nkey: listremote\nremote:\n  - https://example.invalid/a/b.git\nsoul: true\n---\n")
    os.makedirs(os.path.join(vault, "projects", "listremote", "soul"))
    write(os.path.join(vault, "projects", "listside", "project.md"),
          "---\nkey: listside\nsidecar:\n  - true\nremote: \n---\n")
    # (c, gamma, is not linked: check compares it with every project.md in the vault.)
    r = run(env, "check", c)
    check("a list under remote: in another project.md: check still runs",
          r.returncode == 0 and "Traceback" not in r.stderr, r.stdout + r.stderr)
    out = run(env, "session-start", stdin=json.dumps({"cwd": c})).stdout
    check("... and so does session-start (no 'check skipped' line)", "skipped" not in out, out)
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(_TOOL), "init-status.py"),
                        "status", c, "--json"], capture_output=True, text=True,
                       env=dict(env, HOME=os.path.join(tmp, "home"), SOUL_INIT_NO_GH="1"))
    check("... and init-status status still runs", r.returncode == 0
          and "Traceback" not in r.stderr, r.stderr[-400:])
    write(os.path.join(target, "witness.md"), "# W\nID:           SOUL-7\nWHEN:         2026-10-22 / x\n")
    r = run(env, "index")
    idx = read(os.path.join(vault, "index.md"))
    check("index: columns Project, Tags, Soul, Latest witness — no Label column",
          "| Project | Tags | Soul | Latest witness |\n|---|---|---|---|\n" in idx
          and "Label" not in idx, idx)
    check("index lists vaulted projects with their latest witness",
          "| [alpha](projects/alpha/project.md) | soul, tools | yes | SOUL-7 (2026-10-22) |" in idx
          and "[beta]" in idx and "[delta]" in idx, idx)
    check("index lists a hand-added project with no record (an old contributes: line)",
          "| [notes](projects/notes/project.md) | research | no | — |" in idx, idx)
    check("index reads back an Obsidian tags list; tags: wins over contributes:",
          "| [tagged](projects/tagged/project.md) | First-Tag, second/nested | yes | — |" in idx
          and "| [both](projects/both/project.md) | new-tag, quoted | no | — |" in idx, idx)
    check("index lists every project.md whatever its label, or none; nothing left out",
          all("[{0}](projects/{0}/project.md)".format(k) in idx
              for k in ("secret", "secret2", "nolabel", "casey", "unlabelled", "restricted-ok"))
          and "left out" not in r.stdout, r.stdout + idx)
    check("index skips a soul/ folder with no project.md", "[bare]" not in idx, idx)
    check("index lists a project.md with no front matter",
          "| [nofm](projects/nofm/project.md) |  | no | — |" in idx, idx)
    check("index runs with a list under remote: or sidecar:; neither reads as a sidecar",
          r.returncode == 0 and "| [listremote](projects/listremote/project.md) |  | yes | — |"
          in idx and "| [listside](projects/listside/project.md) |  | no | — |" in idx, idx)

    # 5f — witness logs written as dated headings: the cell shows the date, never the
    #      title; whichever entry form comes last wins
    for key, text in (
            ("heady", "# W\n## 2026-10-23 — Vault | second machine\nbody\n"),
            ("heady-hyphen", "# W\n## 2026-10-24 - a hyphen\n"),
            ("id-then-heading", "ID:  SOUL-8\nWHEN:  2026-10-20 / x\n\n## 2026-10-25 — later\n"
                                "WHEN:  2026-10-01 / not an entry of its own\n"),
            ("heading-then-id", "## 2026-10-19 — earlier\n\nID:  SOUL-9\nWHEN:  2026-10-26\n"),
            ("id-only", "ID:  SOUL-10\n")):
        write(os.path.join(vault, "projects", key, "project.md"),
              "---\nkey: {}\nlabel: private\n---\n".format(key))
        write(os.path.join(vault, "projects", key, "soul", "witness.md"), text)
    r = run(env, "index")
    idx = read(os.path.join(vault, "index.md"))
    check("a dated heading shows just the date",
          "| [heady](projects/heady/project.md) |  | yes | 2026-10-23 |" in idx
          and "second machine" not in idx, idx)
    check("a hyphen after the date counts too", "| yes | 2026-10-24 |" in idx, idx)
    check("a heading after an ID entry wins", "id-then-heading/project.md) |  | yes "
          "| 2026-10-25 |" in idx and "SOUL-8" not in idx, idx)
    check("an ID entry after a heading wins", "| yes | SOUL-9 (2026-10-26) |" in idx, idx)
    check("an ID with no date shows the ID", "| yes | SOUL-10 |" in idx, idx)
    probe = subprocess.run([sys.executable, "-I", "-c",
                            "import importlib.util, sys\n"
                            "s = importlib.util.spec_from_file_location('v', sys.argv[1])\n"
                            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                            "print(m._latest_witness(sys.argv[2]))",
                            _TOOL, os.path.join(vault, "projects", "heady", "soul", "witness.md")],
                           capture_output=True, text=True, cwd=tmp)
    check("a dated heading → (None, date)",
          probe.stdout.strip() == "(None, '2026-10-23')", probe.stdout + probe.stderr)

    # 5g — eol.py is imported only by init: the SessionStart hook (`session-start`, same load path as `check`), which
    #      must work even where eol.py does not load; init finds eol.py from elsewhere
    lone = os.path.join(tmp, "lone")
    os.makedirs(lone)
    shutil.copy(_TOOL, lone)
    r = subprocess.run([sys.executable, "-I", os.path.join(lone, "vault.py"), "check", tmp],
                       capture_output=True, text=True, env=env, cwd=tmp)
    check("vault.py check runs with no eol.py beside it", r.returncode == 0
          and "Error" not in r.stderr, r.stdout + r.stderr)
    elsewhere = os.path.join(tmp, "vault-elsewhere")
    probe = subprocess.run([sys.executable, "-I", "-c",
                            "import importlib.util, sys\n"
                            "s = importlib.util.spec_from_file_location('v', sys.argv[1])\n"
                            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                            "m.init(sys.argv[2])",
                            _TOOL, elsewhere], capture_output=True, text=True, cwd=tmp, env=env)
    check("init loaded from elsewhere finds eol.py and writes the rule",
          probe.returncode == 0 and os.path.isfile(os.path.join(elsewhere, ".gitattributes")),
          probe.stdout + probe.stderr)

    # 5h — index.md is written with the STORED copy's line ending, so a CRLF checkout
    #      of an LF commit does not stay modified; not a git repo, or untracked → LF
    nogit = os.path.join(tmp, "vault-nogit")
    run(env, "init", nogit)
    shutil.rmtree(os.path.join(nogit, ".git"), ignore_errors=True)  # not a git repo
    run(env, "index", nogit)
    path = os.path.join(nogit, "index.md")
    crlf = open(path, "rb").read().replace(b"\n", b"\r\n")
    with open(path, "wb") as fh:
        fh.write(crlf)
    run(env, "index", nogit)
    after = open(path, "rb").read()
    check("not a git repo: a CRLF index.md is rewritten LF",
          b"\r" in crlf and b"\r" not in after and after == crlf.replace(b"\r\n", b"\n"),
          repr(after[:80]))
    v2 = os.path.join(tmp, "vault-git")
    run(env, "init", v2)
    git(v2, "rm", "-q", ".gitattributes")  # a vault made before the rule
    p2 = os.path.join(v2, "index.md")
    run(env, "index", v2)
    git(v2, "-c", "core.autocrlf=false", "add", "index.md")
    git(v2, "commit", "-qm", "lf")
    lf = open(p2, "rb").read()
    with open(p2, "wb") as fh:
        fh.write(lf.replace(b"\n", b"\r\n"))  # what a Windows autocrlf checkout leaves
    run(env, "index", v2)
    check("LF committed, CRLF working copy: written LF, git sees no change",
          open(p2, "rb").read() == lf and git(v2, "status", "--porcelain", "--",
                                              "index.md").stdout == "",
          repr(open(p2, "rb").read()[:80]))
    with open(p2, "wb") as fh:
        fh.write(lf.replace(b"\n", b"\r\n"))
    git(v2, "-c", "core.autocrlf=false", "add", "index.md")
    git(v2, "commit", "-qm", "crlf")
    with open(p2, "wb") as fh:
        fh.write(lf)
    run(env, "index", v2)
    check("CRLF committed: written CRLF, git sees no change",
          open(p2, "rb").read() == lf.replace(b"\n", b"\r\n")
          and git(v2, "status", "--porcelain", "--", "index.md").stdout == "",
          repr(open(p2, "rb").read()[:80]))

    # 6 — broken link: loud in check and at session start; silent where nothing is linked
    os.rename(target, target + ".gone")
    r = run(env, "check", a)
    check("check reports a broken link", r.returncode == 1 and "BROKEN" in r.stdout, r.stdout)
    r = run(env, "session-start", stdin=json.dumps({"cwd": a}))
    out = json.loads(r.stdout or "{}")
    check("session start says it out loud", "BROKEN" in out.get("systemMessage", "")
          and "BROKEN" in out["hookSpecificOutput"]["additionalContext"], r.stdout)
    check("session-start line is short", len(r.stdout) < 2000)
    r = run(env, "link", a, "--key", "alpha", "--label", "private")
    check("broken link with no vault record refused", r.returncode == 2, r.stderr)
    os.rename(target + ".gone", target)
    r = run(env, "session-start", stdin=json.dumps({"cwd": a}))
    out = json.loads(r.stdout or "{}")
    check("linked: context line only, no banner", "systemMessage" not in out
          and "lives in the vault" in out["hookSpecificOutput"]["additionalContext"], r.stdout)
    plain = project(tmp, "plain", {"README.md": "x\n"})
    r = run(env, "session-start", stdin=json.dumps({"cwd": plain}))
    check("session start silent for a project with no link", r.stdout.strip() == "", r.stdout)

    # 7 — sidecar: the record stays tracked at the project root (a public product, SOUL-223);
    #     only the private .soul/ moves to the vault
    roots = {"witness.md": "# W\nSOUL-1\n", "ideas.md": "# I\n", "mind.md": "# M\n"}
    z = project(tmp, "zeta", roots, remote="git@example.com:me/zeta.git", commit=True)
    write(os.path.join(z, ".soul", "handoff.md"), "# Handoff\n")
    r = run(env, "link", z, "--key", "zeta", "--label", "private", "--sidecar")
    zt = os.path.join(vault, "projects", "zeta", "soul")
    check("sidecar link succeeds", r.returncode == 0, r.stderr + r.stdout)
    check("sidecar: root stores stay put, unchanged",
          all(read(os.path.join(z, n)) == t for n, t in roots.items()))
    check("sidecar: .soul is a link into the vault", os.path.islink(os.path.join(z, ".soul"))
          and os.path.realpath(os.path.join(z, ".soul")) == os.path.realpath(zt))
    check("sidecar: the vault holds handoff.md, not the record",
          os.path.isfile(os.path.join(zt, "handoff.md"))
          and read(os.path.join(zt, "handoff.md")) == "# Handoff\n"
          and not os.path.exists(os.path.join(zt, "witness.md")),
          str(os.listdir(zt) if os.path.isdir(zt) else "no " + zt))
    check("sidecar: no STILL TRACKED warning for the root record", "STILL TRACKED" not in r.stdout,
          r.stdout)
    zpm = read(os.path.join(vault, "projects", "zeta", "project.md"))
    check("sidecar: project.md records `sidecar: true` in its frontmatter",
          "\nsidecar: true\n" in zpm.split("\n---", 1)[0] + "\n", zpm)
    r = run(env, "check", z, "--json")
    st = json.loads(r.stdout or "{}")
    check("sidecar: check says linked, sidecar", r.returncode == 0 and st.get("state") == "linked"
          and st.get("sidecar") is True, r.stdout)
    r = run(env, "check", z)
    check("sidecar: no TWO COPIES, says the record stays", r.returncode == 0
          and "TWO COPIES" not in r.stdout and "stays in the project" in r.stdout, r.stdout)

    # v3.20.0 (SITE-WATCH): a sidecar keeping only upstream.md in the vault, the root
    # holding none, is one copy of each store, not TWO COPIES; the same store in both is.
    write(os.path.join(zt, "upstream.md"), "# Upstream\n")
    r = run(env, "check", z, "--json")
    st = json.loads(r.stdout or "{}")
    check("sidecar, upstream.md only in the vault: linked, not TWO COPIES",
          r.returncode == 0 and st.get("state") == "linked" and st.get("sidecar") is True,
          r.stdout)
    write(os.path.join(z, "upstream.md"), "# Upstream, root copy\n")
    r = run(env, "check", z, "--json")
    st = json.loads(r.stdout or "{}")
    check("sidecar, upstream.md in the vault and at the root: TWO COPIES",
          r.returncode == 1 and st.get("state") == "two-copies", r.stdout)
    os.remove(os.path.join(z, "upstream.md"))

    y = project(tmp, "eta", dict(roots))
    r = run(env, "link", y, "--key", "eta", "--label", "private", "--sidecar")
    check("sidecar with no .soul/: refused, nothing changed", r.returncode == 2
          and "there is none" in r.stderr and not os.path.lexists(os.path.join(y, ".soul"))
          and not os.path.exists(os.path.join(vault, "projects", "eta"))
          and all(read(os.path.join(y, n)) == t for n, t in roots.items()), r.stderr + r.stdout)

    th = project(tmp, "theta", {".soul/witness.md": "# W\n"})
    run(env, "link", th, "--key", "theta", "--label", "private")
    write(os.path.join(th, "witness.md"), "# W back\n")
    st = json.loads(run(env, "check", th, "--json").stdout or "{}")
    check("not sidecar: a root witness.md beside the link is still TWO COPIES",
          st.get("state") == "two-copies" and st.get("sidecar") is False, json.dumps(st))

    # F3 — --sidecar keeps the record at the root; a .soul/ that holds a record store is
    #      refused before anything changes (which copy is the record is the owner's call)
    io = project(tmp, "iota", {".soul/witness.md": "# W in soul\n", ".soul/handoff.md": "# H\n",
                               "ideas.md": "# I root\n"})
    r = run(env, "link", io, "--key", "iota", "--label", "private", "--sidecar")
    check("sidecar, .soul/ holds witness.md: refused, nothing changed", r.returncode == 2
          and "owner's call" in r.stderr and "witness.md" in r.stderr
          and os.path.isdir(os.path.join(io, ".soul"))
          and not os.path.islink(os.path.join(io, ".soul"))
          and read(os.path.join(io, ".soul", "witness.md")) == "# W in soul\n"
          and read(os.path.join(io, "ideas.md")) == "# I root\n"
          and not os.path.exists(os.path.join(vault, "projects", "iota")), r.stderr + r.stdout)

    # Not a sidecar: a root-layout record linked normally, then its vault copy's stores
    # go missing and a reset brings a root witness.md back — still TWO COPIES (sidecar is
    # recorded in project.md, never inferred from what the vault folder holds)
    ka = project(tmp, "kappa", {"witness.md": "# W\n", "ideas.md": "# I\n"})
    r = run(env, "link", ka, "--key", "kappa", "--label", "private")
    kt = os.path.join(vault, "projects", "kappa", "soul")
    for n in ("witness.md", "ideas.md"):
        os.remove(os.path.join(kt, n))
    write(os.path.join(ka, "witness.md"), "# W back\n")
    r = run(env, "check", ka, "--json")
    st = json.loads(r.stdout or "{}")
    check("not sidecar, vault stores gone, root witness.md back: still TWO COPIES",
          r.returncode == 1 and st.get("state") == "two-copies" and st.get("sidecar") is False,
          r.stdout + r.stderr)

    # A hand-added vault project (project.md, no soul/ yet): --sidecar adds the line
    # inside its frontmatter and keeps the rest
    lam = project(tmp, "lambda", {"witness.md": "# W\n", ".soul/handoff.md": "# H\n"})
    lpm = os.path.join(vault, "projects", "lambda", "project.md")
    write(lpm, "---\nkey: lambda\nlabel: private\nremote: \n---\n\n# lambda notes\n")
    r = run(env, "link", lam, "--key", "lambda", "--label", "private", "--sidecar")
    lt = read(lpm)
    check("sidecar into an existing project.md: `sidecar: true` added inside the frontmatter",
          r.returncode == 0 and lt.startswith("---\nkey: lambda\n")
          and "\nsidecar: true\n---\n" in lt and lt.endswith("\n# lambda notes\n"),
          r.stderr + r.stdout + lt)

    # The vault's zeta folder still holds upstream.md, which the clone's root does not.
    z2 = project(tmp, "zeta-clone", dict(roots), remote="https://example.com/me/zeta", commit=True)
    st = json.loads(run(env, "check", z2, "--json").stdout or "{}")
    check("sidecar clone: check is not-linked with the vault's record named",
          st.get("state") == "not-linked" and st.get("vault_has") == "zeta", json.dumps(st))
    r = run(env, "link", z2, "--key", "zeta", "--label", "private")
    check("sidecar clone: re-links without --sidecar", r.returncode == 0
          and os.path.islink(os.path.join(z2, ".soul"))
          and os.path.isfile(os.path.join(z2, ".soul", "handoff.md"))
          and os.path.isfile(os.path.join(z2, "witness.md"))
          and read(os.path.join(z2, ".soul", "handoff.md")) == "# Handoff\n"
          and read(os.path.join(z2, "witness.md")) == roots["witness.md"], r.stderr + r.stdout)
    check("sidecar clone: no STILL TRACKED warning for the root record",
          "STILL TRACKED" not in r.stdout, r.stdout)
    st = json.loads(run(env, "check", z2, "--json").stdout or "{}")
    check("sidecar clone: re-linked with no flag, check says linked, sidecar",
          st.get("state") == "linked" and st.get("sidecar") is True, json.dumps(st))

    a3 = project(tmp, "alpha-clone2", {"witness.md": "# W other\n"},
                 remote="https://example.com/me/alpha")
    r = run(env, "check", a3, "--json")
    st = json.loads(r.stdout or "{}")
    check("clone with a root witness.md, vault holds the record: TWO COPIES",
          r.returncode == 1 and st.get("state") == "two-copies", r.stdout)
    r = run(env, "link", a3, "--key", "alpha", "--label", "private")
    check("clone with a root witness.md, vault holds the record: link refused",
          r.returncode == 2 and not os.path.lexists(os.path.join(a3, ".soul")), r.stderr)

    # 8 — a fresh clone the completion gate has already written .soul/events.jsonl into:
    #     that log alone is no second record. check is not-linked; link merges the log into
    #     the vault's, checks every line arrived, and only then swaps in the link (v3.6.3).
    #     The vault itself gitignores events.jsonl, so a fresh vault clone has none.
    peek = lambda p: read(p) if os.path.isfile(p) else None
    ev = os.path.join(target, "events.jsonl")
    check("fixture: the vault's alpha record has no events.jsonl", not os.path.exists(ev))
    e1 = '{"event": "one"}\n{"event": "two"}\n'
    a4 = project(tmp, "alpha-clone4", {".soul/events.jsonl": e1, "README.md": "x\n"},
                 remote="https://example.com/me/alpha", commit=True)
    r = run(env, "check", a4, "--json")
    st = json.loads(r.stdout or "{}")
    check("gate log only in .soul/: check is not-linked with the vault's record named, exit 0",
          r.returncode == 0 and st.get("state") == "not-linked" and st.get("vault_has") == "alpha",
          r.stdout + r.stderr)
    r = run(env, "link", a4, "--key", "alpha", "--label", "private", "--dry-run")
    check("gate log only: dry run says it would merge, and changes nothing",
          r.returncode == 0 and "would merge" in r.stdout and "events.jsonl" in r.stdout
          and os.path.isdir(os.path.join(a4, ".soul"))
          and not os.path.islink(os.path.join(a4, ".soul"))
          and peek(os.path.join(a4, ".soul", "events.jsonl")) == e1 and not os.path.exists(ev),
          r.stdout + r.stderr)
    r = log4 = run(env, "link", a4, "--key", "alpha", "--label", "private")
    check("gate log only: link succeeds, .soul is now the link", r.returncode == 0
          and os.path.islink(os.path.join(a4, ".soul"))
          and os.path.realpath(os.path.join(a4, ".soul")) == os.path.realpath(target),
          r.stdout + r.stderr)
    check("gate log only, vault had none: the log is copied whole into the vault",
          os.path.isfile(ev) and peek(ev) == e1
          and peek(os.path.join(a4, ".soul", "events.jsonl")) == e1
          and "SOUL-7" in (peek(os.path.join(a4, ".soul", "witness.md")) or ""))
    a5 = project(tmp, "alpha-clone5", {".soul/events.jsonl": '{"event": "two"}\n'
                                       '{"event": "three"}\n', "README.md": "x\n"},
                 remote="https://example.com/me/alpha")
    r = run(env, "link", a5, "--key", "alpha", "--label", "private")
    check("gate log only, vault has one: only the new lines are appended, in order",
          r.returncode == 0 and os.path.islink(os.path.join(a5, ".soul"))
          and peek(ev) == e1 + '{"event": "three"}\n', r.stdout + r.stderr + repr(peek(ev)))
    a6 = project(tmp, "alpha-clone6", {"README.md": "x\n"}, remote="https://example.com/me/alpha")
    os.makedirs(os.path.join(a6, ".soul"))
    st = json.loads(run(env, "check", a6, "--json").stdout or "{}")
    r = run(env, "link", a6, "--key", "alpha", "--label", "private")
    check("an empty .soul/: not TWO COPIES, and link replaces it with the link",
          st.get("state") == "not-linked" and r.returncode == 0
          and os.path.islink(os.path.join(a6, ".soul")), json.dumps(st) + r.stdout + r.stderr)
    check("an empty .soul/: link says it was empty, not that it held the event log",
          "it was empty" in r.stdout and "event log" not in r.stdout, r.stdout)
    check("gate log only: link says the removed .soul/ held only the event log",
          "it held only the gate's event log" in log4.stdout, log4.stdout)

    # The fence stays: a .soul/ holding anything beside the log is a second record
    a7 = project(tmp, "alpha-clone7", {".soul/events.jsonl": e1, ".soul/handoff.md": "# H\n",
                                       "README.md": "x\n"}, remote="https://example.com/me/alpha")
    r = run(env, "check", a7, "--json")
    st = json.loads(r.stdout or "{}")
    check("gate log plus handoff.md: still TWO COPIES", r.returncode == 1
          and st.get("state") == "two-copies", r.stdout)
    before = peek(ev)
    r = run(env, "link", a7, "--key", "alpha", "--label", "private")
    check("gate log plus handoff.md: link refused, nothing changed or merged", r.returncode == 2
          and os.path.isdir(os.path.join(a7, ".soul"))
          and not os.path.islink(os.path.join(a7, ".soul"))
          and read(os.path.join(a7, ".soul", "handoff.md")) == "# H\n" and peek(ev) == before,
          r.stdout + r.stderr)

    # Sidecar layout: the same, with the record tracked at the root
    zev = '{"event": "z"}\n'
    z3 = project(tmp, "zeta-clone3", dict(roots, **{".soul/events.jsonl": zev}),
                 remote="https://example.com/me/zeta")
    git(z3, "add", *roots)
    git(z3, "commit", "-qm", "init")
    r = run(env, "check", z3, "--json")
    st = json.loads(r.stdout or "{}")
    check("sidecar clone with the gate log: not-linked, not TWO COPIES", r.returncode == 0
          and st.get("state") == "not-linked" and st.get("vault_has") == "zeta", r.stdout)
    r = run(env, "link", z3, "--key", "zeta", "--label", "private")
    check("sidecar clone with the gate log: re-links without --sidecar, log merged",
          r.returncode == 0 and os.path.islink(os.path.join(z3, ".soul"))
          and peek(os.path.join(zt, "events.jsonl")) == zev
          and peek(os.path.join(z3, ".soul", "handoff.md")) == "# Handoff\n"
          and read(os.path.join(z3, "witness.md")) == roots["witness.md"], r.stdout + r.stderr)
    z4 = project(tmp, "zeta-clone4", dict(roots, **{".soul/events.jsonl": zev,
                                                     ".soul/settings.md": "record: git\n"}),
                 remote="https://example.com/me/zeta")
    r = run(env, "check", z4, "--json")
    st = json.loads(r.stdout or "{}")
    r2 = run(env, "link", z4, "--key", "zeta", "--label", "private")
    check("sidecar clone, .soul/ holds settings.md too: TWO COPIES, link refused",
          st.get("state") == "two-copies" and r2.returncode == 2
          and not os.path.islink(os.path.join(z4, ".soul")), r.stdout + r2.stderr)

    # 9 — the index: a sidecar's witness is at the project root, not in the vault
    r = run(env, "index")
    idx = read(os.path.join(vault, "index.md"))
    check("index: a sidecar row says its witness is in the project",
          "| [zeta](projects/zeta/project.md) |  | yes | in the project |" in idx, idx)
    check("index: a non-sidecar row with no witness still shows —",
          "| [notes](projects/notes/project.md) | research | no | — |" in idx, idx)

    # 10 — sync: commits only projects/<key>/, leaves other sessions' dirty files alone,
    #      refuses while the lock is held (never breaks it), pushes when the server has
    #      not moved and otherwise stops
    #      (mining pass 3, SOUL-234: two sessions ran git in the one vault at once)
    head = lambda d, ref="HEAD": git(d, "rev-parse", ref).stdout.strip()
    bare = os.path.join(tmp, "vault-remote.git")
    git(tmp, "init", "-q", "--bare", "-b", "main", bare)
    vs = os.path.join(tmp, "vault-sync")
    run(env, "init", vs)
    write(os.path.join(vs, "projects", "other", "soul", "witness.md"), "# other\n")
    git(vs, "init", "-q", "-b", "main")
    git(vs, "add", "-A")
    git(vs, "commit", "-qm", "vault")
    git(vs, "remote", "add", "origin", bare)
    git(vs, "push", "-q", "-u", "origin", "main")
    sp = project(tmp, "syncer", {".soul/witness.md": "# W\n"})
    r = run(env, "link", sp, "--key", "syncer", "--label", "private", "--vault", vs)
    check("sync fixture: linked into a git vault", r.returncode == 0, r.stderr + r.stdout)
    other_w = os.path.join(vs, "projects", "other", "soul", "witness.md")
    write(other_w, "# other\nuncommitted, another session's\n")
    write(os.path.join(vs, "scratch.md"), "untracked, not ours\n")
    git(vs, "add", "scratch.md")  # staged by someone else: must stay staged, uncommitted
    r = run(env, "sync", sp)
    files = git(vs, "show", "--name-only", "--format=", "HEAD").stdout.split()
    check("sync commits only the project's folder (index.md is not committed)",
          r.returncode == 0 and files and all(f.startswith("projects/syncer/") for f in files)
          and git(vs, "status", "--porcelain", "--", "index.md").stdout.startswith(" M"),
          r.stdout + r.stderr + str(files) + git(vs, "status", "--porcelain").stdout)
    check("sync leaves another session's dirty and staged files alone",
          read(other_w) == "# other\nuncommitted, another session's\n"
          and git(vs, "status", "--porcelain", "--", "scratch.md").stdout.startswith("A ")
          and git(vs, "status", "--porcelain", "--", other_w).stdout.startswith(" M"),
          git(vs, "status", "--porcelain").stdout)
    check("sync pushes", head(vs) == head(bare, "main") and "pushed" in r.stdout, r.stdout)
    lock = os.path.join(vs, ".git", "soul-sync.lock")
    check("sync removes its lock when done", not os.path.exists(lock))
    r = run(env, "sync", sp)
    check("sync with nothing new: nothing to commit, exit 0", r.returncode == 0
          and "nothing to commit" in r.stdout and "up to date" in r.stdout, r.stdout + r.stderr)

    write(lock, "pid=999999 host={} key=someone started=2026-11-06T10:00:00\n".format(
        __import__("socket").gethostname()))
    write(os.path.join(sp, ".soul", "witness.md"), "# W\nSOUL-L\n")
    before = head(vs)
    r = run(env, "sync", sp)
    check("sync refuses while the lock is held: exit 4, holder and age named, stale said",
          r.returncode == 4 and "pid 999999" in r.stderr and "someone" in r.stderr
          and " s ago" in r.stderr and "looks stale" in r.stderr, r.stderr)
    check("a held lock is never broken and nothing is committed", os.path.exists(lock)
          and head(vs) == before, r.stdout + r.stderr)
    os.remove(lock)

    other_clone = os.path.join(tmp, "vault-sync-2")
    git(tmp, "clone", "-q", bare, other_clone)
    write(os.path.join(other_clone, "projects", "far", "soul", "witness.md"), "# far\n")
    git(other_clone, "add", "-A")
    git(other_clone, "commit", "-qm", "another machine")
    git(other_clone, "push", "-q")
    server = head(bare, "main")
    r = run(env, "sync", sp)
    check("the server moved, a file staged here: committed here, NOT PUSHED, exit 2 "
          "(git merges only with nothing staged); dirty and staged files kept",
          r.returncode == 2 and "NOT PUSHED" in r.stderr and "something is staged" in r.stderr
          and head(bare, "main") == server and "SOUL-L" in git(vs, "show",
                                                              "HEAD:projects/syncer/soul/witness.md").stdout
          and not os.path.exists(os.path.join(vs, "projects", "far"))
          and read(other_w) == "# other\nuncommitted, another session's\n"
          and git(vs, "status", "--porcelain", "--", "scratch.md").stdout.startswith("A "),
          r.stdout + r.stderr + git(vs, "status", "--porcelain").stdout)
    # A vault inside another repo's work tree (1b) is not a git repo of its own
    ip = project(tmp, "in-outer", {".soul/witness.md": "# W\n"})
    run(env, "link", ip, "--key", "in-outer", "--vault", inner)
    r = run(env, "sync", ip)
    check("sync on a vault that is not a git repo of its own: refused", r.returncode == 2
          and "not a git repo" in r.stderr
          and git(outer, "rev-list", "--count", "HEAD").stdout.strip() == "1", r.stderr)
    # A vault made a moment ago by init (no git by hand): sync commits there, and says
    # NOT PUSHED because it has no upstream yet
    fresh = os.path.join(tmp, "vault-fresh")
    run(env, "init", fresh)
    fp = project(tmp, "fresh-proj", {".soul/witness.md": "# W\nFRESH\n"})
    run(env, "link", fp, "--key", "fresh-proj", "--vault", fresh)
    r = run(env, "sync", fp)
    check("sync in a vault init made a moment ago: committed, exit 2, NOT PUSHED (no "
          "upstream)", r.returncode == 2 and "NOT PUSHED" in r.stderr and "no upstream" in r.stderr
          and "FRESH" in git(fresh, "show", "HEAD:projects/fresh-proj/soul/witness.md").stdout
          and git(fresh, "rev-list", "--count", "HEAD").stdout.strip() == "2",
          r.stdout + r.stderr)
    r = run(env, "sync", plain)
    check("sync with no .soul link: refused", r.returncode == 2 and "nothing to sync" in r.stderr,
          r.stderr)

    # 11 — link --also: named private paths move with the record, same relative paths,
    #      copy → compare → delete; refusals change nothing (SOUL-I081 narrow case)
    extra = {".soul/witness.md": "# W\n", "docs/plans/p1.md": "# plan\n",
             "research/a/notes.md": "notes\n", "research/b.txt": "b\n",
             "docs/private.md": "tracked, private\n", "README.md": "public\n"}
    ap = project(tmp, "public-soon", extra)
    git(ap, "add", "docs/private.md", "README.md")
    git(ap, "commit", "-qm", "init")
    for bad, why in (("../alpha", "outside the project"), (".git/config", "inside .git"),
                     ("missing.md", "no such file"), (".soul/witness.md", "part of the record")):
        r = run(env, "link", ap, "--key", "public-soon", "--label", "private", "--also", bad)
        check("--also {}: refused, nothing changed".format(bad), r.returncode == 2
              and why in r.stderr and not os.path.islink(os.path.join(ap, ".soul"))
              and not os.path.exists(os.path.join(vault, "projects", "public-soon")), r.stderr)
    r = run(env, "link", ap, "--key", "public-soon", "--label", "private", "--dry-run",
            "--also", "docs/plans", "research", "docs/private.md")
    check("--also dry run lists each path and changes nothing", r.returncode == 0
          and all("would move {} →".format(x) in r.stdout
                  for x in ("docs/plans", "research", "docs/private.md"))
          and os.path.isfile(os.path.join(ap, "docs", "plans", "p1.md"))
          and not os.path.exists(os.path.join(vault, "projects", "public-soon")), r.stdout)
    r = run(env, "link", ap, "--key", "public-soon", "--label", "private",
            "--also", "docs/plans", "research", "docs/private.md")
    pt = os.path.join(vault, "projects", "public-soon", "soul")
    check("--also moves each path into soul/ at the same relative path", r.returncode == 0
          and all(read(os.path.join(pt, rel)) == text for rel, text in extra.items()
                  if rel.startswith(("docs/", "research/"))), r.stdout + r.stderr)
    check("--also: readable through the link, originals removed, the rest untouched",
          read(os.path.join(ap, ".soul", "research", "a", "notes.md")) == "notes\n"
          and not os.path.exists(os.path.join(ap, "research"))
          and not os.path.exists(os.path.join(ap, "docs", "plans"))
          and not os.path.exists(os.path.join(ap, "docs", "private.md"))
          and read(os.path.join(ap, "README.md")) == "public\n", r.stdout)
    check("--also: a tracked path moved is named as still tracked", "STILL TRACKED" in r.stdout
          and "docs/private.md" in r.stdout, r.stdout)
    write(os.path.join(ap, "later.md"), "later\n")
    r = run(env, "link", ap, "--key", "public-soon", "--label", "private", "--also", "later.md")
    check("--also on a project already linked: moved", r.returncode == 0
          and read(os.path.join(pt, "later.md")) == "later\n"
          and not os.path.exists(os.path.join(ap, "later.md")), r.stdout + r.stderr)
    write(os.path.join(ap, "later.md"), "a second one\n")
    r = run(env, "link", ap, "--key", "public-soon", "--label", "private", "--also", "later.md")
    check("--also onto a path the vault already holds: refused, original kept",
          r.returncode == 2 and "already exists" in r.stderr
          and read(os.path.join(ap, "later.md")) == "a second one\n"
          and read(os.path.join(pt, "later.md")) == "later\n", r.stderr)

    # --also refusals added by the fresh-context review: a link on the way or inside, a
    # nested .git, an instruction file; a sidecar's root store is named as staying put
    rp = project(tmp, "also-refusals", {".soul/witness.md": "# W\n", "real/x.md": "x\n",
                                        "withlink/a.md": "a\n", "nested/.git/HEAD": "ref\n",
                                        "CLAUDE.md": "@x\n", ".claude/settings.json": "{}\n"})
    os.symlink(os.path.join(rp, "real"), os.path.join(rp, "via"))
    os.symlink(os.path.join(rp, "real", "x.md"), os.path.join(rp, "withlink", "l.md"))
    for bad, why in (("via/x.md", "reached through a link"), ("withlink", "holds a link"),
                     ("nested", "nested .git"), ("CLAUDE.md", "instruction file"),
                     (".claude", "instruction file")):
        r = run(env, "link", rp, "--key", "also-refusals", "--label", "private", "--also", bad)
        check("--also {}: refused ({}), nothing changed".format(bad, why), r.returncode == 2
              and why in r.stderr and not os.path.islink(os.path.join(rp, ".soul")), r.stderr)
    sc = project(tmp, "also-sidecar", {"witness.md": "# W\n", ".soul/handoff.md": "# H\n"})
    r = run(env, "link", sc, "--key", "also-sidecar", "--label", "private", "--sidecar",
            "--also", "witness.md")
    check("--also a root store with --sidecar: refused, says a sidecar keeps it at the root",
          r.returncode == 2 and "sidecar keeps at the project root" in r.stderr
          and "moves anyway" not in r.stderr, r.stderr)

    # An --also failure midway (a copy that fails): the record is linked and whole, the
    # other path moved, the failed one back in place; exit 5, not "nothing changed"
    mp = project(tmp, "also-midway", {".soul/witness.md": "# W\n", "a.md": "a\n", "b.md": "b\n"})
    probe = subprocess.run([sys.executable, "-I", "-c",
                            "import importlib.util, shutil, sys\n"
                            "s = importlib.util.spec_from_file_location('v', sys.argv[1])\n"
                            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                            "real = shutil.copy2\n"
                            "def boom(a, b, **k):\n"
                            "    if a.endswith('b.md' + m.PARK): raise OSError('disk full')\n"
                            "    return real(a, b, **k)\n"
                            "shutil.copy2 = boom\n"
                            "sys.argv = ['vault.py'] + sys.argv[2:]\n"
                            "sys.exit(m.main())",
                            _TOOL, "link", mp, "--key", "also-midway", "--label", "private",
                            "--also", "a.md", "b.md"], capture_output=True, text=True, env=env, cwd=tmp)
    mt = os.path.join(vault, "projects", "also-midway")
    check("--also failing midway: exit 5, named; the record linked with project.md",
          probe.returncode == 5 and "NOT moved" in probe.stdout and "b.md" in probe.stdout
          and "disk full" in probe.stdout and os.path.islink(os.path.join(mp, ".soul"))
          and os.path.isfile(os.path.join(mt, "project.md"))
          and ".soul" in read(os.path.join(mp, ".git", "info", "exclude")).splitlines(),
          probe.stdout + probe.stderr)
    check("--also failing midway: a.md moved, b.md back in place, no copy or set-aside left",
          peek(os.path.join(mt, "soul", "a.md")) == "a\n" and not os.path.exists(os.path.join(mp, "a.md"))
          and peek(os.path.join(mp, "b.md")) == "b\n"
          and not os.path.exists(os.path.join(mt, "soul", "b.md"))
          and not os.path.exists(os.path.join(mp, "b.md.vault-moving")), probe.stdout)

    # Wok / Wfail — a file written at the original path while it moves is never
    # overwritten or removed: the set-aside original is kept beside it, exit 5, and it
    # is never reported as moved (fresh-context review 2)
    for case, fail in (("Wok", False), ("Wfail", True)):
        wp = project(tmp, "also-" + case.lower(), {".soul/witness.md": "# W\n", "plan.md": "old plan\n"})
        probe = subprocess.run([sys.executable, "-I", "-c",
                                "import importlib.util, shutil, sys\n"
                                "s = importlib.util.spec_from_file_location('v', sys.argv[1])\n"
                                "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                                "real = shutil.copy2\n"
                                "fail = sys.argv[2] == '1'\n"
                                "def write_meanwhile(a, b, **k):\n"
                                "    out = real(a, b, **k)\n"
                                "    if a.endswith('plan.md.vault-moving'):\n"
                                "        open(a[:-len('.vault-moving')], 'w').write('new plan\\n')\n"
                                "        if fail: raise OSError('disk full')\n"
                                "    return out\n"
                                "shutil.copy2 = write_meanwhile\n"
                                "sys.argv = ['vault.py'] + sys.argv[3:]\n"
                                "sys.exit(m.main())",
                                _TOOL, "1" if fail else "0", "link", wp, "--key", "also-" + case.lower(),
                                "--label", "private", "--also", "plan.md"],
                               capture_output=True, text=True, env=env, cwd=tmp)
        check("{}: exit 5, plan.md reported NOT moved, never 'moved plan.md'".format(case),
              probe.returncode == 5 and "NOT moved" in probe.stdout
              and "moved plan.md" not in probe.stdout, probe.stdout + probe.stderr)
        check("{}: the new plan.md kept; the original set aside, not lost".format(case),
              peek(os.path.join(wp, "plan.md")) == "new plan\n"
              and peek(os.path.join(wp, "plan.md.vault-moving")) == "old plan\n",
              probe.stdout + str(os.listdir(wp)))

    # G — an --also path that cannot be read is refused before anything changes (it
    #     once failed after the record had moved, with no project.md and no exclude)
    if os.geteuid() != 0:
        gp = project(tmp, "unreadable", {".soul/witness.md": "# W\n", "research/ok.md": "k\n",
                                         "research/locked.md": "locked\n"})
        os.chmod(os.path.join(gp, "research", "locked.md"), 0)
        r = run(env, "link", gp, "--key", "unreadable", "--label", "private", "--also", "research")
        os.chmod(os.path.join(gp, "research", "locked.md"), 0o644)
        check("G: an unreadable --also file: refused, nothing changed", r.returncode == 2
              and not os.path.islink(os.path.join(gp, ".soul"))
              and not os.path.exists(os.path.join(vault, "projects", "unreadable"))
              and read(os.path.join(gp, "research", "locked.md")) == "locked\n", r.stdout + r.stderr)

    # H — session-start from a subdirectory judges the repo's top level, not the cwd
    #     alone (SENSOR-BED, v3.20.0: "nothing links to it" two levels below a linked
    #     root). Nested repos: the innermost top level wins.
    outer = project(tmp, "outer-ss", {".soul/witness.md": "# W\n"},
                    remote="git@example.com:me/outer-ss.git")
    r = run(env, "link", outer, "--key", "outer-ss", "--label", "private")
    deep = os.path.join(outer, "src", "lib")
    os.makedirs(deep)
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": deep})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("H: from a subdirectory of a linked project: linked, no banner",
          r.returncode == 0 and "lives in the vault" in ctx
          and os.path.join("projects", "outer-ss", "soul") in ctx
          and "nothing links" not in ctx and "systemMessage" not in out,
          r.stderr + json.dumps(out))
    inner = project(outer, "plugin", {".soul/witness.md": "# W\n"},
                    remote="git@example.com:me/plugin-ss.git")
    r = run(env, "link", inner, "--key", "plugin-ss", "--label", "private")
    os.makedirs(os.path.join(inner, "Source", "Core"))
    out = json.loads(run(env, "session-start", stdin=json.dumps(
        {"cwd": os.path.join(inner, "Source", "Core")})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("H: nested repos: the innermost top level is judged",
          r.returncode == 0 and os.path.join("projects", "plugin-ss", "soul") in ctx
          and "outer-ss" not in ctx, r.stderr + json.dumps(out))
    # Review of v3.20.0: a .soul/ holding only the gate's events.jsonl (the completion
    # gate writes it wherever a session runs) does not stop the walk up; a .soul/ that
    # is a record of its own does, and that folder is judged as itself.
    write(os.path.join(deep, ".soul", "events.jsonl"), '{"type": "x"}\n')
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": deep})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("H: a subfolder whose .soul/ holds only the gate log: judged at the top level",
          os.path.join("projects", "outer-ss", "soul") in ctx and "systemMessage" not in out,
          json.dumps(out))
    write(os.path.join(deep, ".soul", "handoff.md"), "# H\n")
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": deep})).stdout or "{}")
    check("H: a subfolder with a .soul/ record of its own: judged as itself (TWO COPIES)",
          "TWO COPIES" in out.get("systemMessage", ""), json.dumps(out))
    shutil.rmtree(os.path.join(deep, ".soul"))
    # No git on PATH and no vault named: silent, as before (not "check skipped").
    nogit = dict(env, PATH=os.path.join(tmp, "no-bin"),
                 XDG_CONFIG_HOME=os.path.join(tmp, "no-cfg"))
    r = run(nogit, "session-start", stdin=json.dumps({"cwd": deep}))
    check("H: no git on PATH, no vault named: silent", r.returncode == 0
          and r.stdout.strip() == "", r.stdout + r.stderr)
    loose = os.path.join(tmp, "not-a-repo-ss", "sub")
    os.makedirs(loose)
    r = run(env, "session-start", stdin=json.dumps({"cwd": loose}))
    check("H: outside any repo, no .soul: silent", r.returncode == 0 and r.stdout.strip() == "",
          r.stdout + r.stderr)

    # I — v3.21.0 (SOUL-I107): an inner repo whose .soul/settings.md names a lead repo
    #     (`lead:`) gets one more line: the plan and the cursor are the lead's. A session
    #     started there loaded its own stale cursor (SENSOR-BED, 2026-12-08).
    init_md = os.path.join(inner, ".soul", "settings.md")   # through the vault link
    write(init_md, "upkeep:        on           2026-12-01\n"
                   "lead:          ..           2026-12-08\n")
    write(os.path.join(outer, ".soul", "handoff.md"), "# Handoff cursor\n")
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": inner})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("I: a linked inner repo with a lead line: the vault line, then the lead line",
          ctx.splitlines() == [
              "Soul record lives in the vault: .soul → {}.".format(
                  os.path.join(vault, "projects", "plugin-ss", "soul")),
              "This repo's plan and handoff cursor are kept by the lead repo {} (its "
              "`.soul/handoff.md`).".format(outer)]
          and "systemMessage" not in out, json.dumps(out))
    os.remove(os.path.join(outer, ".soul", "handoff.md"))
    out = json.loads(run(env, "session-start", stdin=json.dumps({"cwd": inner})).stdout or "{}")
    ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("I: the lead has no cursor: the line says missing",
          ctx.endswith("lead repo {} (its `.soul/handoff.md`, missing).".format(outer)), ctx)
    alone = os.path.join(tmp, "alone-ss")
    write(os.path.join(alone, ".soul", "settings.md"), "lead:          ~/umbrella   2026-12-08\n")
    out = json.loads(run(dict(env, HOME=os.path.join(tmp, "home-ss")), "session-start",
                         stdin=json.dumps({"cwd": alone})).stdout or "{}")
    check("I: not linked, nothing else to say: the lead line alone, `~` the home folder, "
          "no banner; the lead folder gone: not found",
          out == {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext":
                  "This repo's plan and handoff cursor are kept by the lead repo {} (lead "
                  "repo not found).".format(os.path.join(tmp, "home-ss", "umbrella"))}},
          json.dumps(out))
    write(os.path.join(alone, ".soul", "settings.md"), "lead:          off          2026-12-08\n")
    r = run(env, "session-start", stdin=json.dumps({"cwd": alone}))
    check("I: `lead: off` says nothing", r.returncode == 0 and r.stdout.strip() == "",
          r.stdout + r.stderr)
    os.remove(init_md)

    sync_cases(tmp, env)
    second_vault_cases(tmp, env, vault)

    shutil.rmtree(tmp, ignore_errors=True)
    print("\n{} failure(s)".format(len(FAILS)) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
