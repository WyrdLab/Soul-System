"""Behaviour test for the junction-aware link helpers (`is_link`, `link_target`) in
tools/vault.py and their copies in tools/layout-cleanup.py and tools/migrate.py.

FENCE: on native Windows the vault link is a directory junction, which Windows
Python does not call a link (os.path.islink is False) and which os.walk goes into:
a walk that deleted files deleted the vault's files through one (measured on
Windows 11, Python 3.8 and 3.13, 2026-12-14). Every Soul tool must read a junction
as a link. These cases run on Linux: a junction is simulated by making os.lstat
report the mount-point reparse tag for a real folder, which os.walk still enters,
as it would enter a junction on Windows. The live junction check stays a run on
Windows.

Run: python3 tools/test_junction.py  (exit 0 = PASS)
"""

import contextlib
import importlib.util
import inspect
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import vault  # noqa: E402


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


layout = _load("layout_cleanup", "layout-cleanup.py")
migrate = _load("migrate", "migrate.py")

MOUNT_POINT = 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT: a directory junction
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — " + detail))
    if not ok:
        FAILS.append(name)


@contextlib.contextmanager
def junctions(tags, targets=None):
    """os.lstat reports `tags[path]` as st_reparse_tag for those paths (st_mode and the
    rest from the real file), and os.readlink returns `targets[path]`, as Windows does
    for a junction."""
    real_lstat, real_readlink = os.lstat, os.readlink
    targets = targets or {}

    def lstat(path, *a, **k):
        st = real_lstat(path, *a, **k)
        key = os.fspath(path)
        if key not in tags:
            return st
        fake = types.SimpleNamespace(**{n: getattr(st, n) for n in dir(st)
                                        if n.startswith("st_")})
        fake.st_reparse_tag = tags[key]
        return fake

    def readlink(path, *a, **k):
        key = os.fspath(path)
        return targets[key] if key in targets else real_readlink(path, *a, **k)

    os.lstat, os.readlink = lstat, readlink
    try:
        yield
    finally:
        os.lstat, os.readlink = real_lstat, real_readlink


@contextlib.contextmanager
def os_name(name):
    real = os.name
    os.name = name
    try:
        yield
    finally:
        os.name = real


def write(path, text="x\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def cases(tmp):
    folder = os.path.join(tmp, "folder")
    os.makedirs(folder)

    # -- is_link
    with junctions({folder: MOUNT_POINT}):
        check("is_link: a folder carrying the mount-point reparse tag is a link",
              vault.is_link(folder) is True)
    with junctions({folder: 0x8000001B}):  # an app-exec link: not a folder link
        check("is_link: another reparse tag is not a junction",
              vault.is_link(folder) is False)
    check("is_link: a plain folder is not a link", vault.is_link(folder) is False)
    sym = os.path.join(tmp, "sym")
    os.symlink(folder, sym)
    check("is_link: a symlink is a link", vault.is_link(sym) is True)
    check("is_link: a missing path is not a link",
          vault.is_link(os.path.join(tmp, "nothing")) is False)

    # -- link_target
    j = os.path.join(tmp, "j")
    with junctions({}, {j: "\\\\?\\C:\\vault\\projects\\k\\soul"}):
        got = vault.link_target(j)
    check("link_target: the \\\\?\\ prefix is stripped",
          got == "C:\\vault\\projects\\k\\soul", got)
    with junctions({}, {j: "\\\\?\\UNC\\server\\share\\soul"}):
        got = vault.link_target(j)
    check("link_target: \\\\?\\UNC\\ becomes \\\\", got == "\\\\server\\share\\soul", got)
    got = vault.link_target(sym)
    check("link_target: a plain target is unchanged", got == folder, got)

    # -- link_kind
    keep = os.environ.get("SOUL_VAULT_FORCE_WSL")
    os.environ["SOUL_VAULT_FORCE_WSL"] = "0"
    try:
        with os_name("nt"):
            got = vault.link_kind(os.path.join(tmp, "p"), os.path.join(tmp, "v"))
        check("link_kind: native Windows takes a junction", got == "junction", got)
        got = vault.link_kind(os.path.join(tmp, "p"), os.path.join(tmp, "v"))
        check("link_kind: Linux keeps a symlink", got == "symlink", got)
    finally:
        if keep is None:
            os.environ.pop("SOUL_VAULT_FORCE_WSL", None)
        else:
            os.environ["SOUL_VAULT_FORCE_WSL"] = keep

    # -- _make_link on native Windows: cmd.exe is faked (a boundary)
    link, target = os.path.join(tmp, "mk", ".soul"), os.path.join(tmp, "vault-soul")
    os.makedirs(os.path.dirname(link))
    os.makedirs(target)
    seen = []
    real_run = subprocess.run

    def made(argv, **k):
        seen.append(argv)
        os.symlink(target, link)  # stands in for the junction mklink makes
        return subprocess.CompletedProcess(argv, 0, "Junction created\n", "")

    def refused(argv, **k):
        return subprocess.CompletedProcess(argv, 1, "", "Local NTFS volumes are required "
                                                        "to complete the operation.\n")
    try:
        subprocess.run = made
        with os_name("nt"):
            vault._make_link("junction", link, target)
        check("_make_link: native Windows runs mklink /J with both paths in quotes",
              seen == ['cmd.exe /c mklink /J "{}" "{}"'.format(link, target)], repr(seen))
        os.unlink(link)
        # A path with `&` reached cmd bare as one argv element (Python quotes only for a
        # space or tab), and cmd split the line there: D:\R&D\vault made a junction to D:\R.
        amp = os.path.join(tmp, "R&D", "vault-soul")
        os.makedirs(amp)
        seen.clear()
        with os_name("nt"):
            vault._make_link("junction", link, amp)
        check("_make_link: a target path with & reaches cmd inside quotes",
              seen == ['cmd.exe /c mklink /J "{}" "{}"'.format(link, amp)], repr(seen))
        os.unlink(link)
        subprocess.run = refused
        try:
            with os_name("nt"):
                vault._make_link("junction", link, target)
            check("_make_link: a refused mklink raises", False, "no error")
        except vault.VaultError as exc:
            msg = str(exc)
            check("_make_link: a refused mklink raises with its output and the reason",
                  "Local NTFS volumes are required" in msg and "local drive" in msg, msg)
            check("_make_link: the network drive is named as a possible cause, not as fact",
                  "If the vault is on a network drive" in msg, msg)
    finally:
        subprocess.run = real_run

    history_cases(tmp)

    # -- vault.check reads a junction as the link it is (it said "not linked")
    proj = os.path.join(tmp, "proj")
    home = os.path.join(tmp, "v", "projects", "k")
    write(os.path.join(home, "soul", "witness.md"))
    write(os.path.join(proj, ".soul", "witness.md"))  # what reads through the junction
    soul = os.path.join(os.path.realpath(proj), ".soul")
    with junctions({soul: MOUNT_POINT}, {soul: "\\\\?\\" + os.path.join(home, "soul")}):
        got = vault.check(proj)
    check("vault.check: a junction-linked .soul reads as linked, target without \\\\?\\",
          got["state"] == "linked" and got["target"] == os.path.join(home, "soul"),
          repr(got))

    # -- walks: a junction inside the tree is recorded or skipped, never walked into
    tree = os.path.join(tmp, "tree")
    write(os.path.join(tree, "a.md"))
    write(os.path.join(tree, "jn", "inside.md"))
    jn = os.path.join(tree, "jn")
    with junctions({jn: MOUNT_POINT}, {jn: "\\\\?\\D:\\elsewhere"}):
        got = vault._tree_hashes(tree)
    check("vault._tree_hashes: a junction is hashed as a link, not walked into",
          got.get("jn") == "link:D:\\elsewhere"
          and os.path.join("jn", "inside.md") not in got, repr(got))

    docs = os.path.join(tmp, "lp")
    write(os.path.join(docs, "docs", "plan-x.md"))
    write(os.path.join(docs, "docs", "vaultlink", "plan-y.md"))
    vl = os.path.join(docs, "docs", "vaultlink")
    with junctions({vl: MOUNT_POINT}):
        got = list(layout.walk_files(docs, "docs"))
    check("layout-cleanup walk_files: a junction folder is not walked into",
          got == ["docs/plan-x.md"], repr(got))

    with junctions({jn: MOUNT_POINT}):
        got = sorted(migrate.walk_files(tree))
    check("migrate walk_files: a junction is listed as one entry, not walked into",
          got == ["a.md", "jn"], repr(got))

    # -- the standalone copies match vault.py's
    src = inspect.getsource
    check("layout-cleanup.py's is_link is vault.py's, byte for byte",
          src(layout.is_link) == src(vault.is_link))
    check("migrate.py's is_link is vault.py's, byte for byte",
          src(migrate.is_link) == src(vault.is_link))
    check("migrate.py's link_target is vault.py's, byte for byte",
          src(migrate.link_target) == src(vault.link_target))


# A session's env config (GIT_CONFIG_*) can point git's hooks elsewhere; the fixtures
# commit with a plain identity and no global or system config.
_GIT_ENV = dict({k: v for k, v in os.environ.items()
                 if not re.match(r"GIT_CONFIG_(COUNT|KEY_|VALUE_|PARAMETERS)", k)},
                GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *args):
    subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                   env=_GIT_ENV, check=True)


def history_project(tmp, name, held_soul):
    """A git project with .soul/a.md on disk. held_soul: .soul/a.md was committed, then
    untracked with `git rm -r --cached` (excluded and untracked at HEAD, as a project
    that once committed its record is after cleanup)."""
    p = os.path.join(tmp, name)
    write(os.path.join(p, ".soul", "a.md"))
    write(os.path.join(p, "README.md"))
    git(p, "init", "-q")
    git(p, "add", "README.md", *((".soul",) if held_soul else ()))
    git(p, "commit", "-qm", "init")
    if held_soul:
        git(p, "rm", "-r", "-q", "--cached", ".soul")
        git(p, "commit", "-qm", "untrack .soul")
    return p


def link_output(proj, key, v, nt):
    """vault.link's printed output. nt: run it as native Windows, where the link is a
    junction; cmd.exe is faked (a boundary) and makes a symlink in the junction's place,
    and every other command (git) runs for real."""
    real_run = subprocess.run

    def run(cmd, *a, **k):
        if isinstance(cmd, str) and cmd.startswith("cmd.exe /c mklink /J "):
            link, target = re.findall(r'"([^"]*)"', cmd)
            os.symlink(target, link)
            return subprocess.CompletedProcess(cmd, 0, "Junction created\n", "")
        if "cmd.exe" in (cmd if isinstance(cmd, str) else cmd[0]):  # never the real one
            return subprocess.CompletedProcess(cmd, 1, "", "unexpected: {!r}\n".format(cmd))
        return real_run(cmd, *a, **k)

    out = io.StringIO()
    subprocess.run = run
    try:
        with contextlib.redirect_stdout(out), (os_name("nt") if nt
                                               else contextlib.nullcontext()):
            vault.link(proj, key, vault=v)
    except vault.VaultError as exc:
        out.write("ERROR: {}\n".format(exc))
    finally:
        subprocess.run = real_run
    return out.getvalue()


def history_cases(tmp):
    """FENCE: Git for Windows treats a junction as a plain folder. In a project whose
    history once tracked .soul/ (excluded and untracked at HEAD), `git checkout -- .soul`
    wrote the old committed copy into the vault through the junction, and a checkout of
    an old commit and back, or a stash, deleted the file from the vault (Git for
    Windows 2.56.1, measured 2026-12-15). The owner's call: link anyway, and warn at
    link time."""
    v = os.path.join(tmp, "hv")
    with contextlib.redirect_stdout(io.StringIO()):
        vault.init(v)
    keep = os.environ.get("SOUL_VAULT_FORCE_WSL")
    os.environ["SOUL_VAULT_FORCE_WSL"] = "0"
    try:
        held = history_project(tmp, "held", True)
        out = link_output(held, "held", v, nt=True)
        check("link warns: a junction, and git history once held .soul",
              vault.JUNCTION_HISTORY_WARNING in out and "STILL TRACKED" not in out, out)

        clean = history_project(tmp, "clean", False)
        out = link_output(clean, "clean", v, nt=True)
        check("link stays quiet: a junction, and git history never held .soul",
              out.count("done: .soul") == 1
              and vault.JUNCTION_HISTORY_WARNING not in out, out)

        sym = history_project(tmp, "sym", True)
        out = link_output(sym, "sym", v, nt=False)
        check("link stays quiet: a symlink, though git history once held .soul",
              out.count("done: .soul") == 1 and os.path.islink(os.path.join(sym, ".soul"))
              and vault.JUNCTION_HISTORY_WARNING not in out, out)
    finally:
        if keep is None:
            os.environ.pop("SOUL_VAULT_FORCE_WSL", None)
        else:
            os.environ["SOUL_VAULT_FORCE_WSL"] = keep


def main():
    tmp = tempfile.mkdtemp(prefix="soul-junction-")
    try:
        cases(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n{} FAIL(s)".format(len(FAILS)) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
