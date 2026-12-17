"""Behaviour test for tools/eol.py (line endings: the repo decides).

FENCE: `fix` never sweeps the owner's work into the line-ending commit. With
anything staged, a tracked file changed by more than line endings, a file marked
assume-unchanged or skip-worktree, or a .gitattributes that is untracked or edited, it
refuses and changes nothing (no .gitattributes, index untouched). A `-text` (Git LFS)
file is outside both the fence's diff and the renormalize (v3.20.0, SITE-WATCH), by one
`attr:-text` pathspec: neither call runs its filter, even on an index whose stat data
another git wrote, and its edit is never staged; a `-text` .gitattributes is still
fenced. Where `git add` refuses the attr pathspec (git 2.43), it gets the same files by
name (a stand-in git that refuses it, in German unless LC_ALL=C, cases 17-20). A `-crlf`
file is text once the block is written. With nothing committed CRLF the renormalize is skipped. It never touches an untracked, binary or `-text` file, stores a
`text eol=crlf` file LF but leaves its CRLF working copy, keeps an existing rule AFTER
its block so that rule still wins, and a second run is a no-op. The rule counts only
from the index. A failure partway exits 2 with what changed and how to undo it; a
re-check that still finds something exits 1. CRLF working copies are built by writing
bytes, never through core.autocrlf.

Run: python3 tools/test_eol.py  (exit 0 = PASS)
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOL = os.path.join(_HERE, "eol.py")
# The caller's GIT_* (a hook's GIT_DIR, GIT_INDEX_FILE) would point git at another repo.
_GIT_ENV = dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
FAILS = []

sys.path.insert(0, _HERE)
import eol  # noqa: E402


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — " + detail))
    if not ok:
        FAILS.append(name)


def run(*args):
    return subprocess.run([sys.executable, _TOOL, *args], capture_output=True, text=True,
                          env=_GIT_ENV)


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          env=_GIT_ENV)


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def get(path):
    with open(path, "rb") as f:
        return f.read()


def repo(root, name, files, commit=True):
    p = os.path.join(root, name)
    for rel, data in files.items():
        put(os.path.join(p, rel), data)
    git(p, "init", "-q")
    if commit:
        git(p, "add", "-A")
        git(p, "commit", "-qm", "init")
    return p


def settle(p):
    """Back-date the work tree and re-stat the index, so no entry is racily clean: git
    re-reads a racy file through its filter on any index write, which a fresh fixture
    would show as a filter run that the tool did not cause."""
    old = time.time() - 3600
    for rel in git(p, "ls-files", "-z").stdout.split("\0"):
        if rel:
            os.utime(os.path.join(p, rel), (old, old))
    git(p, "update-index", "-q", "--really-refresh")


def eol_of(p, rel):
    """(index eol, worktree eol, attr) from git ls-files --eol for one path."""
    out = git(p, "ls-files", "--eol", "--", rel).stdout
    info = out.partition("\t")[0].split()
    return (info[0], info[1], " ".join(info[2:])) if info else (None, None, None)


def main():
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        del os.environ[k]
    os.environ.update(_GIT_ENV)  # eol._real_changes runs git in this process
    tmp = tempfile.mkdtemp(prefix="soul-eol-test-")
    keep = os.environ.get("SOUL_EOL_KEEP")  # set to keep the fixtures for a look

    # 1 — a clean LF repo with the rule: ok
    a = repo(tmp, "clean", {".gitattributes": eol.RULES.encode(), "a.txt": b"a\nb\n"})
    r = run("check", a)
    check("clean LF repo with the rule: exit 0", r.returncode == 0
          and r.stdout.startswith("line endings: ok (rule present, all LF)"), r.stdout + r.stderr)

    # 1b — the diff flags: --numstat honours --ignore-cr-at-eol
    d = repo(tmp, "diffprobe", {"eolonly.txt": b"a\nb\n", "content.txt": b"a\nb\n",
                                "crlfidx.txt": b"a\r\nb\r\n"})
    put(os.path.join(d, "eolonly.txt"), b"a\r\nb\r\n")
    put(os.path.join(d, "content.txt"), b"a\nc\n")
    put(os.path.join(d, "crlfidx.txt"), b"a\nb\n")
    check("an EOL-only change is not a real change; a content change is",
          eol._real_changes(d) == ["content.txt"], repr(eol._real_changes(d)))
    # Why numstat: `--name-only` listed EOL-only changes even with the flag on the git
    # this was written against; git 2.53 omits them. A fact about git, not eol.py (which
    # never uses --name-only here), so it is printed, not checked.
    names = git(d, "-c", "core.autocrlf=false", "diff", "--ignore-cr-at-eol",
                "--name-only").stdout.split()
    print("NOTE (why numstat) this git's --name-only {} EOL-only changes with the flag".format(
        "lists" if "eolonly.txt" in names else "omits"))

    # 2 — no rule: committed CRLF and mixed counted, a CRLF working copy over LF counted
    lfs = b"*.pdf filter=lfs diff=lfs merge=lfs -text\n"
    binary = b"\x00\x01bin\r\nary\r\n\x00"
    files = {".gitattributes": lfs, "crlf.txt": b"one\r\ntwo\r\n", "mixed.txt": b"a\r\nb\n",
             "lf.txt": b"keep\n", "w.txt": b"w1\nw2\n", "run.bat": b"@echo off\r\nexit\r\n",
             "bin.dat": binary, "doc.pdf": b"%PDF\r\nnot really\r\n",
             "sub/deep.md": b"# deep\r\n"}
    b = repo(tmp, "mixed-up", files)
    put(os.path.join(b, "w.txt"), b"w1\r\nw2\r\n")  # what a Windows autocrlf checkout leaves
    put(os.path.join(b, "u.txt"), b"untracked\r\n")
    r = run("check", b)
    first = r.stdout.splitlines()[0] if r.stdout else ""
    check("no rule + CRLF: exit 1 with the summary line first", r.returncode == 1
          and first == "line endings: rule missing; 4 committed CRLF/mixed, 1 working copies CRLF",
          r.stdout + r.stderr)
    check("committed CRLF/mixed listed, binary and -text left out",
          all(n in r.stdout for n in ("crlf.txt", "mixed.txt", "run.bat", "sub/deep.md"))
          and "bin.dat" not in r.stdout and "doc.pdf" not in r.stdout, r.stdout)
    check("the CRLF working copy over an LF commit listed", "  w.txt" in r.stdout, r.stdout)
    check("untracked file not listed", "u.txt" not in r.stdout, r.stdout)
    check("autocrlf reported, Windows config named as not visible",
          "core.autocrlf in this git: not set" in r.stdout and "not visible" in r.stdout, r.stdout)

    head = git(b, "rev-parse", "HEAD").stdout
    index0 = git(b, "ls-files", "-s").stdout
    snap = {rel: get(os.path.join(b, rel)) for rel in list(files) + ["w.txt", "u.txt"]}

    # 3 — refusals change nothing
    put(os.path.join(b, "lf.txt"), b"keep\nstaged edit\n")
    git(b, "add", "lf.txt")
    index_staged = git(b, "ls-files", "-s").stdout
    r = run("fix", b)
    check("staged change: refused, exit 2", r.returncode == 2 and "staged" in r.stderr,
          r.stdout + r.stderr)
    check("staged refusal: .gitattributes unchanged, index unchanged",
          get(os.path.join(b, ".gitattributes")) == lfs
          and git(b, "ls-files", "-s").stdout == index_staged)
    git(b, "reset", "-q")
    put(os.path.join(b, "lf.txt"), b"keep\nan owner's edit\n")
    r = run("fix", b)
    check("real content edit: refused, exit 2, the file named", r.returncode == 2
          and "lf.txt" in r.stderr and "w.txt" not in r.stderr, r.stdout + r.stderr)
    check("content refusal: .gitattributes unchanged, index unchanged",
          get(os.path.join(b, ".gitattributes")) == lfs
          and git(b, "ls-files", "-s").stdout == index0)
    put(os.path.join(b, "lf.txt"), b"keep\n")
    check("refusals left every working file as it was",
          all(get(os.path.join(b, rel)) == data for rel, data in snap.items()))

    nogit = os.path.join(tmp, "not-a-repo")
    os.makedirs(nogit)
    check("not a git repo: check and fix exit 2",
          run("check", nogit).returncode == 2 and run("fix", nogit).returncode == 2)
    no_ga = repo(tmp, "no-ga", {"x.txt": b"x\r\n"})
    put(os.path.join(no_ga, "x.txt"), b"y\r\n")
    r = run("fix", no_ga)
    check("refusal with no .gitattributes leaves none behind", r.returncode == 2
          and not os.path.exists(os.path.join(no_ga, ".gitattributes")), r.stdout + r.stderr)

    # 4 — fix: rule first, existing LFS rule kept after; renormalize; rewrite working copies
    r = run("fix", b)
    check("fix succeeds", r.returncode == 0, r.stdout + r.stderr)
    ga = get(os.path.join(b, ".gitattributes"))
    check("the block is written first, the LFS line kept after it",
          ga.startswith(eol.RULES.encode()) and ga.endswith(lfs) and b"* text=auto eol=lf" in ga,
          repr(ga))
    check("the LFS rule still wins for *.pdf", "-text" in eol_of(b, "doc.pdf")[2],
          repr(eol_of(b, "doc.pdf")))
    check("committed CRLF file renormalized in the index",
          eol_of(b, "crlf.txt")[0] == "i/lf" and eol_of(b, "mixed.txt")[0] == "i/lf"
          and eol_of(b, "sub/deep.md")[0] == "i/lf", repr(eol_of(b, "crlf.txt")))
    check("CRLF working copies rewritten to LF",
          get(os.path.join(b, "crlf.txt")) == b"one\ntwo\n"
          and get(os.path.join(b, "mixed.txt")) == b"a\nb\n"
          and get(os.path.join(b, "w.txt")) == b"w1\nw2\n"
          and get(os.path.join(b, "sub/deep.md")) == b"# deep\n")
    check(".bat working copy stays CRLF", get(os.path.join(b, "run.bat")) == snap["run.bat"])
    check("binary file untouched byte for byte", get(os.path.join(b, "bin.dat")) == binary)
    check("-text (LFS) file untouched byte for byte, index too",
          get(os.path.join(b, "doc.pdf")) == snap["doc.pdf"] and eol_of(b, "doc.pdf")[0] == "i/crlf")
    check("untracked file untouched and still untracked",
          get(os.path.join(b, "u.txt")) == snap["u.txt"]
          and "?? u.txt" in git(b, "status", "--porcelain").stdout)
    check("nothing committed; the next step is suggested",
          git(b, "rev-parse", "HEAD").stdout == head and eol.COMMIT in r.stdout, r.stdout)
    staged = git(b, "diff", "--cached", "--name-only").stdout.split()
    check("renormalized files are reported", "crlf.txt" in r.stdout and "w.txt" in r.stdout
          and "crlf.txt" in staged and "w.txt" not in staged, r.stdout + repr(staged))
    status = git(b, "status", "--porcelain").stdout
    check("no unstaged change left behind", all(line[1] == " " or line.startswith("??")
                                                for line in status.splitlines()), status)
    r = run("check", b)
    check("check after fix: ok", r.returncode == 0, r.stdout)

    # 5 — a second run is a no-op, before and after the commit
    index1 = git(b, "ls-files", "-s").stdout
    snap1 = {rel: get(os.path.join(b, rel)) for rel in snap}
    r = run("fix", b)
    check("second fix before commit: no-op", r.returncode == 0 and "nothing to do" in r.stdout
          and git(b, "ls-files", "-s").stdout == index1
          and all(get(os.path.join(b, rel)) == data for rel, data in snap1.items()),
          r.stdout + r.stderr)
    git(b, "commit", "-qm", "eol")
    r = run("fix", b)
    check("fix after commit: no-op", r.returncode == 0 and "nothing to do" in r.stdout
          and git(b, "status", "--porcelain").stdout.strip() == "?? u.txt", r.stdout + r.stderr)

    # 6 — rule already present, only a CRLF working copy: no .gitattributes change
    c = repo(tmp, "has-rule", {".gitattributes": eol.RULES.encode(), "t.txt": b"t\n"})
    put(os.path.join(c, "t.txt"), b"t\r\n")
    r = run("check", c)
    check("rule present + CRLF working copy: exit 1", r.returncode == 1 and r.stdout.startswith(
          "line endings: rule present; 0 committed CRLF/mixed, 1 working copies CRLF"), r.stdout)
    r = run("fix", c)
    check("fix with the rule present: .gitattributes untouched, copy rewritten",
          r.returncode == 0 and "already in effect" in r.stdout
          and get(os.path.join(c, ".gitattributes")) == eol.RULES.encode()
          and get(os.path.join(c, "t.txt")) == b"t\n", r.stdout + r.stderr)

    # 7 — a bare `* text=auto` is not the rule: working copies stay each machine's call
    d = repo(tmp, "bare-auto", {".gitattributes": b"* text=auto\n", "t.txt": b"t\n"})
    put(os.path.join(d, "t.txt"), b"t\r\n")
    r = run("check", d)
    check("bare text=auto: rule missing, exit 1", r.returncode == 1
          and r.stdout.startswith("line endings: rule missing"), r.stdout)
    r = run("fix", d)
    r2 = run("check", d)
    check("fix over bare text=auto: block first, old line kept, copy LF, check ok",
          r.returncode == 0 and r2.returncode == 0
          and get(os.path.join(d, ".gitattributes")).startswith(eol.RULES.encode())
          and get(os.path.join(d, ".gitattributes")).endswith(b"* text=auto\n")
          and get(os.path.join(d, "t.txt")) == b"t\n", r.stdout + r.stderr + r2.stdout)

    # 8 — assume-unchanged / skip-worktree: `git diff` skips them, so an edit hides from
    #     the fence and renormalize would stage it. Refused, the files named, nothing changed.
    e = repo(tmp, "assume", {"a.txt": b"a\n", "c.txt": b"c\r\n"})
    git(e, "update-index", "--assume-unchanged", "a.txt")
    put(os.path.join(e, "a.txt"), b"a\npassword=hunter2\n")
    idx = git(e, "ls-files", "-s").stdout
    r = run("fix", e)
    check("assume-unchanged file: refused, exit 2, the file named", r.returncode == 2
          and "a.txt" in r.stderr and "assume-unchanged" in r.stderr, r.stdout + r.stderr)
    check("assume-unchanged refusal: no .gitattributes, index unchanged",
          not os.path.exists(os.path.join(e, ".gitattributes"))
          and git(e, "ls-files", "-s").stdout == idx)
    e = repo(tmp, "skip", {"s.txt": b"s\n", "c.txt": b"c\r\n"})
    git(e, "update-index", "--skip-worktree", "s.txt")
    put(os.path.join(e, "s.txt"), b"s\r\n")
    r = run("fix", e)
    check("skip-worktree file: refused, exit 2, named, its bytes untouched", r.returncode == 2
          and "s.txt" in r.stderr and get(os.path.join(e, "s.txt")) == b"s\r\n"
          and not os.path.exists(os.path.join(e, ".gitattributes")), r.stdout + r.stderr)

    # 9 — a leading BOM in .gitattributes is stripped, or it lands mid-file and git
    #     ignores the old first rule (an LFS rule: the full binary would be staged)
    bom = b"\xef\xbb\xbf*.dat -text\n"
    e = repo(tmp, "bom", {".gitattributes": bom, "d.dat": b"x\r\ny\r\n", "c.txt": b"c\r\n"})
    r = run("fix", e)
    ga = get(os.path.join(e, ".gitattributes"))
    check("BOM stripped: no BOM in .gitattributes, the old first rule kept after the block",
          r.returncode == 0 and b"\xef\xbb\xbf" not in ga and ga.endswith(b"\n*.dat -text\n"),
          repr(ga) + r.stderr)
    check("BOM: the old first rule still in effect (-text file not renormalized)",
          "-text" in eol_of(e, "d.dat")[2] and eol_of(e, "d.dat")[0] == "i/crlf",
          repr(eol_of(e, "d.dat")))

    # 10 — .gitattributes is the owner's work when untracked or changed: refused
    e = repo(tmp, "ga-untracked", {"c.txt": b"c\r\n"})
    put(os.path.join(e, ".gitattributes"), b"*.dat -text\n")
    r = run("fix", e)
    check("untracked .gitattributes: refused, exit 2, said so, file and index untouched",
          r.returncode == 2 and ".gitattributes" in r.stderr and "untracked" in r.stderr
          and get(os.path.join(e, ".gitattributes")) == b"*.dat -text\n"
          and git(e, "ls-files", "--", ".gitattributes").stdout == "", r.stdout + r.stderr)
    e = repo(tmp, "ga-modified", {".gitattributes": b"*.dat -text\n", "c.txt": b"c\r\n"})
    put(os.path.join(e, ".gitattributes"), b"*.dat -text\n*.bin -text\n")
    r = run("fix", e)
    check("tracked .gitattributes with an uncommitted edit: refused, file untouched",
          r.returncode == 2 and ".gitattributes" in r.stderr
          and get(os.path.join(e, ".gitattributes")) == b"*.dat -text\n*.bin -text\n",
          r.stdout + r.stderr)

    # 11 — the rule counts only when the commit will carry it: read from the index, with
    #      no global or system attributes file
    e = repo(tmp, "rule-untracked", {"c.txt": b"c\n"})
    put(os.path.join(e, ".gitattributes"), eol.RULES.encode())
    r = run("check", e)
    check("a rule only in an untracked .gitattributes: rule missing, exit 1",
          r.returncode == 1 and r.stdout.startswith("line endings: rule missing"), r.stdout)
    e = repo(tmp, "rule-global", {"c.txt": b"c\n"})
    xdg = os.path.join(tmp, "xdg")
    put(os.path.join(xdg, "git", "attributes"), b"* text eol=lf\n")
    r = subprocess.run([sys.executable, _TOOL, "check", e], capture_output=True, text=True,
                       env=dict(_GIT_ENV, XDG_CONFIG_HOME=xdg))
    check("a rule only in this machine's global attributes file: rule missing, exit 1",
          r.returncode == 1 and r.stdout.startswith("line endings: rule missing"), r.stdout)

    # 12 — a failure partway (index.lock held; a file that cannot be rewritten) ends in
    #      a report of what changed and how to undo it, exit 2, no traceback
    e = repo(tmp, "locked", {"c.txt": b"c\r\n"})
    put(os.path.join(e, ".git", "index.lock"), b"")
    r = run("fix", e)
    out = r.stdout + r.stderr
    check("index.lock held: exit 2, .gitattributes reported written, undo named",
          r.returncode == 2 and "Traceback" not in out and "already changed" in out
          and ".gitattributes written" in out and "delete .gitattributes" in out, out)
    os.remove(os.path.join(e, ".git", "index.lock"))
    e = repo(tmp, "readonly", {"c.txt": b"c\r\n", "w.txt": b"w\n"})
    put(os.path.join(e, "w.txt"), b"w\r\n")
    os.chmod(os.path.join(e, "w.txt"), 0o444)
    r = run("fix", e)
    out = r.stdout + r.stderr
    os.chmod(os.path.join(e, "w.txt"), 0o644)
    check("a copy that cannot be rewritten: exit 2, no traceback, what changed and the undo",
          r.returncode == 2 and "Traceback" not in out and "already changed" in out
          and "c.txt" in out and "git restore --staged ." in out, out)
    check("the new .gitattributes is readable by others (atomic write keeps a normal mode)",
          os.stat(os.path.join(e, ".gitattributes")).st_mode & 0o044 == 0o044,
          oct(os.stat(os.path.join(e, ".gitattributes")).st_mode))

    # 13 — a `-text` file is outside the fence and the renormalize (v3.20.0): a CR-only
    #      change to one is content, and stays the owner's, unstaged and byte for byte
    e = repo(tmp, "minus-text", {".gitattributes": eol.RULES.encode() + b"*.dat -text\n",
                                 "d.dat": b"a\nb\n", "w.txt": b"w\n"})
    put(os.path.join(e, "d.dat"), b"a\r\nb\r\n")
    put(os.path.join(e, "w.txt"), b"w\r\n")
    r = run("fix", e)
    check("CR-only change to a -text file: left as it is, unstaged; the copy rewritten",
          r.returncode == 0 and get(os.path.join(e, "d.dat")) == b"a\r\nb\r\n"
          and get(os.path.join(e, "w.txt")) == b"w\n"
          and git(e, "diff", "--cached", "--name-only").stdout == ""
          and git(e, "status", "--porcelain").stdout == " M d.dat\n", r.stdout + r.stderr)

    # 13b — SITE-WATCH (1,839 LFS files): neither the fence's diff nor the renormalize
    #       runs a `-text` file's filter. A probe filter writes a mark each time it runs.
    mark = os.path.join(tmp, "filter-ran")
    probe = "sh -c 'echo ran >> \"{}\"; cat'".format(mark)
    e = repo(tmp, "lfs-diff", {".gitattributes": eol.RULES.encode()
                               + b"*.dat filter=probe -text\n",
                               "d.dat": b"\x00blob one\x00", "w.txt": b"w\n"})
    settle(e)
    git(e, "config", "filter.probe.clean", probe)
    put(os.path.join(e, "d.dat"), b"\x00blob two, longer\x00")   # a real binary edit
    put(os.path.join(e, "w.txt"), b"w\r\n")
    r = run("fix", e)
    check("LFS edit: fix goes ahead, the filter never ran, the edit not staged",
          r.returncode == 0 and not os.path.exists(mark)
          and get(os.path.join(e, "d.dat")) == b"\x00blob two, longer\x00"
          and git(e, "diff", "--cached", "--name-only").stdout == ""
          and get(os.path.join(e, "w.txt")) == b"w\n", r.stdout + r.stderr)
    check("nothing committed CRLF: the renormalize skipped, said so",
          "renormalized in the index: skipped" in r.stdout, r.stdout)
    e = repo(tmp, "lfs-renorm", {".gitattributes": b"*.dat filter=probe -text\n",
                                 "d.dat": b"\x00blob\x00", "c.txt": b"c\r\n"})
    settle(e)
    git(e, "config", "filter.probe.clean", probe)
    r = run("fix", e)
    check("committed CRLF: renormalized, the LFS file's filter never ran",
          r.returncode == 0 and not os.path.exists(mark)
          and eol_of(e, "c.txt")[0] == "i/lf"
          and git(e, "diff", "--cached", "--name-only").stdout.split()
          == [".gitattributes", "c.txt"], r.stdout + r.stderr)

    # 13c — an index another git wrote (stat data stale, content the same, as Windows git
    #       leaves it for WSL): git's automatic refresh would re-read every LFS file
    #       through its filter. The fence's diff does not refresh (review of v3.20.0).
    if os.path.exists(mark):
        os.remove(mark)
    #       A binary that is not `-text` (a PNG under text=auto) is compared by content:
    #       unchanged it is not an edit (second review: with no refresh at all it read
    #       `- -` and fix refused); really edited, it is refused.
    png = b"\x89PNG\r\n\x1a\n\x00logo"
    for edit in (False, True):
        e = repo(tmp, "lfs-stat-dirty" + ("-png-edit" if edit else ""),
                 {".gitattributes": b"*.dat filter=probe -text\n", "b1.dat": b"\x00one",
                  "b2.dat": b"\x00two", "t.txt": b"t\n", "c.txt": b"c\r\n",
                  "logo.png": png})
        settle(e)
        git(e, "config", "filter.probe.clean", probe)
        if edit:
            put(os.path.join(e, "logo.png"), png + b" edited")
        later = time.time() - 1800
        for rel in ("b1.dat", "b2.dat", "t.txt", "c.txt", ".gitattributes", "logo.png"):
            os.utime(os.path.join(e, rel), (later, later))
        r = run("fix", e)
        if not edit:
            check("stat-dirty index: fix succeeds, the LFS filter never ran, the LFS files "
                  "and the unchanged PNG unstaged",
                  r.returncode == 0 and not os.path.exists(mark)
                  and git(e, "diff", "--cached", "--name-only").stdout.split()
                  == [".gitattributes", "c.txt"], r.stdout + r.stderr)
        else:
            check("stat-dirty index, a PNG really edited: refused, named, the filter never ran",
                  r.returncode == 2 and "logo.png" in r.stderr and not os.path.exists(mark)
                  and git(e, "diff", "--cached", "--name-only").stdout == "",
                  r.stdout + r.stderr)

    # 13d — a `-text` .gitattributes is outside the scope, and still the owner's work:
    #       an uncommitted edit to it is refused, never overwritten (review of v3.20.0)
    for ga in (b"* -text\n", b"* binary\n"):
        e = repo(tmp, "ga-minus-text-" + ga.split()[1].decode().strip("-"),
                 {".gitattributes": ga, "c.txt": b"c\r\n"})
        edited = ga + b"*.psd filter=lfs diff=lfs merge=lfs -text\n"
        put(os.path.join(e, ".gitattributes"), edited)
        r = run("fix", e)
        check("{!r} .gitattributes with an uncommitted edit: refused, untouched".format(ga),
              r.returncode == 2 and ".gitattributes has uncommitted edits" in r.stderr
              and get(os.path.join(e, ".gitattributes")) == edited
              and git(e, "diff", "--cached", "--name-only").stdout == "", r.stdout + r.stderr)

    # 13e — the scope is one pathspec, not one per `-text` file: 800 of them with
    #       3,000-character paths (2.4 MB of names) passed the old per-file list over the
    #       command-line limit (review of v3.20.0: ~24,000 LFS files)
    e = os.path.join(tmp, "many-lfs")
    deep = os.path.join(*["d{:02d}".format(i) + "x" * 246 for i in range(11)])
    os.makedirs(os.path.join(e, deep))
    put(os.path.join(e, ".gitattributes"), b"*.dat -text\n")
    put(os.path.join(e, "c.txt"), b"c\r\n")
    for i in range(800):
        put(os.path.join(e, deep, "f{:04d}".format(i) + "y" * 240 + ".dat"), b"\x00")
    git(e, "init", "-q")
    git(e, "add", "-A")
    git(e, "commit", "-qm", "init")
    r = run("fix", e)
    check("800 -text files with long paths: fix runs, c.txt renormalized",
          r.returncode == 0 and eol_of(e, "c.txt")[0] == "i/lf", r.stdout + r.stderr[-300:])

    # 14 — `text eol=crlf` stored with CRLF is reported and renormalized to LF in the
    #      index; its CRLF working copy is correct and left alone
    e = repo(tmp, "crlf-stored", {"run.bat": b"@echo off\r\n"})
    put(os.path.join(e, ".gitattributes"), eol.RULES.encode())
    git(e, "add", ".gitattributes")
    git(e, "commit", "-qm", "rule")
    r = run("check", e)
    check("eol=crlf file stored CRLF: reported, exit 1", r.returncode == 1
          and "  run.bat" in r.stdout and eol_of(e, "run.bat")[0] == "i/crlf",
          r.stdout + repr(eol_of(e, "run.bat")))
    r = run("fix", e)
    r2 = run("check", e)
    check("fix stores it LF, the working copy stays CRLF, check ok",
          r.returncode == 0 and eol_of(e, "run.bat")[0] == "i/lf"
          and get(os.path.join(e, "run.bat")) == b"@echo off\r\n" and r2.returncode == 0,
          r.stdout + r.stderr + r2.stdout)

    # 15 — the probe has no extension (a `*.txt` rule is not a catch-all); fix re-checks
    #      at the end and exits 1 when something still remains
    e = repo(tmp, "txt-only", {".gitattributes": b"*.txt text eol=lf\n", "n.md": b"n\r\n"})
    r = run("check", e)
    check("a *.txt-only rule is not the catch-all: rule missing",
          r.stdout.startswith("line endings: rule missing"), r.stdout)
    e = repo(tmp, "unset-eol", {".gitattributes": b"* !eol\n", "t.txt": b"t\r\n"})
    r = run("fix", e)
    check("a later `* !eol` defeats the block: fix exits 1 and says the rule is still missing",
          r.returncode == 1 and "still" in r.stdout and "rule missing" in r.stdout,
          r.stdout + r.stderr)
    check("exit 1 does not tell the owner to commit, and gives the undo",
          "Next: git commit" not in r.stdout and "git restore --staged ." in r.stdout,
          r.stdout)

    # 16 — renormalize fails partway (an unreadable tracked file): the report names
    #      what git already staged and gives the undo, never "Nothing had changed yet."
    g = repo(tmp, "partial-renorm", {".gitattributes": eol.RULES.encode(),
                                     "a.txt": b"a\n", "z.txt": b"z\n"}, commit=False)
    os.utime(os.path.join(g, "z.txt"), (1577836800, 1577836800))  # not racily clean
    git(g, "add", "-A")
    git(g, "commit", "-qm", "init")
    git(g, "config", "core.trustctime", "false")  # chmod must not make git re-read it
    put(os.path.join(g, "a.txt"), b"a\r\n")      # stored CRLF, bypassing the rule
    put(os.path.join(g, "z.txt"), b"z\r\n")    # both stored CRLF: the renormalize reads
    for rel in ("a.txt", "z.txt"):               # only those (4.2.0), and stops at z.txt
        git(g, "-c", "core.autocrlf=false", "update-index", "--add", "--cacheinfo",
            "100644,{},{}".format(
                subprocess.run(["git", "-C", g, "hash-object", "-w", "--no-filters", rel],
                               capture_output=True, text=True, env=_GIT_ENV).stdout.strip(),
                rel))
    os.utime(os.path.join(g, "z.txt"), (1577836800, 1577836800))
    git(g, "update-index", "--refresh")
    git(g, "commit", "-qm", "crlf stored")
    os.chmod(os.path.join(g, "z.txt"), 0)
    r = run("fix", g)
    os.chmod(os.path.join(g, "z.txt"), 0o644)
    staged = git(g, "diff", "--cached", "--name-only").stdout.split()
    check("renormalize fails partway: exit 2, staged files named, undo given",
          r.returncode == 2 and "Nothing had changed yet" not in r.stderr
          and staged == ["a.txt"] and "a.txt" in r.stderr
          and "git restore --staged ." in r.stderr,
          "staged={} {}".format(staged, r.stdout + r.stderr))

    # 17 — git 2.43 (Ubuntu's) refuses the attr pathspec in `git add`: fix wrote
    #      .gitattributes, then stopped (an adopting project's note, 2026-12-15). A
    #      stand-in git that refuses it the same way; fix finishes, the LFS file untouched.
    fake = os.path.join(tmp, "git243")
    put(os.path.join(fake, "git"), (
        "#!/bin/sh\n"
        "sub=; skip=0\n"
        "for a in \"$@\"; do\n"
        "  if [ $skip = 1 ]; then skip=0; continue; fi\n"
        "  case \"$a\" in -C|-c) skip=1 ;; -*) ;; *) sub=$a; break ;; esac\n"
        "done\n"
        "if [ \"$sub\" = add ]; then for a in \"$@\"; do case \"$a\" in *attr:*)\n"
        "  if [ \"$LC_ALL\" = C ]; then\n"
        "    echo \"fatal: $a: pathspec magic not supported by this command: 'attr'\" >&2\n"
        "  else echo \"Fehler: $a: Pfadspezifikationsangabe wird von diesem Befehl nicht "
        "unterstützt: 'attr'\" >&2; fi\n"
        "  exit 128 ;; esac; done; fi\n"
        "exec {} \"$@\"\n").format(shutil.which("git")).encode())
    os.chmod(os.path.join(fake, "git"), 0o755)
    # The stand-in answers in German unless LC_ALL=C, as a translated git does.
    env243 = dict(_GIT_ENV, PATH=fake + os.pathsep + _GIT_ENV.get("PATH", ""),
                  LC_ALL="de_DE.UTF-8")
    probe243 = subprocess.run(["git", "-C", tmp, "add", "--", ".", ":(exclude,attr:-text)"],
                              capture_output=True, text=True, env=dict(env243, LC_ALL="C"))
    check("the stand-in refuses the attr pathspec in git add, as git 2.43 does",
          probe243.returncode == 128 and "magic not supported" in probe243.stderr,
          probe243.stderr)
    def fix_with(env, e):
        return subprocess.run([sys.executable, _TOOL, "fix", e], capture_output=True,
                              text=True, env=env)

    for tag, env in (("git 2.53", _GIT_ENV), ("git 2.43", env243)):
        e = repo(tmp, tag + "-basic", {".gitattributes": b"*.dat -text\n", "c.txt": b"c\r\n",
                                       "d.dat": b"\x00d\r\n", "w.txt": b"w\n"})
        put(os.path.join(e, "w.txt"), b"w\r\n")
        r = fix_with(env, e)
        check(tag + ": fix finishes, c.txt renormalized, the copy rewritten, the LFS file "
              "untouched", r.returncode == 0 and eol_of(e, "c.txt")[0] == "i/lf"
              and get(os.path.join(e, "w.txt")) == b"w\n"
              and get(os.path.join(e, "d.dat")) == b"\x00d\r\n"
              and git(e, "diff", "--cached", "--name-only").stdout.split()
              == [".gitattributes", "c.txt"], r.stdout + r.stderr)
        e = repo(tmp, tag + "-edit", {"c.txt": b"c\r\n", "e.txt": b"e\n"})
        put(os.path.join(e, "e.txt"), b"e edited\n")
        r = fix_with(env, e)
        check(tag + ": a real edit is still refused, nothing written",
              r.returncode == 2 and "e.txt" in r.stderr
              and not os.path.exists(os.path.join(e, ".gitattributes")), r.stdout + r.stderr)
        # 18 — the refresh: an unchanged PNG over stale stat data is not an edit (13c),
        #      also where `git add --refresh` takes names; a `-crlf` PNG is in the scope
        for ga in (b"", b"*.png -crlf\n"):
            e = repo(tmp, tag + "-stale" + ("-crlf" if ga else ""),
                     {".gitattributes": ga + b"*.dat filter=probe -text\n",
                      "c.txt": b"c\r\n", "logo.png": png, "b.dat": b"\x00b"})
            settle(e)
            git(e, "config", "filter.probe.clean", probe)
            if os.path.exists(mark):
                os.remove(mark)
            later = time.time() - 1800
            for rel in ("c.txt", ".gitattributes", "logo.png", "b.dat"):
                os.utime(os.path.join(e, rel), (later, later))
            r = fix_with(env, e)
            check(tag + ": stale stat data, unchanged PNG{}: fix goes ahead, the LFS filter "
                  "never ran".format(" marked -crlf" if ga else ""), r.returncode == 0
                  and not os.path.exists(mark)
                  and git(e, "diff", "--cached", "--name-only").stdout.split()
                  == [".gitattributes", "c.txt"], r.stdout + r.stderr)
        # 19 — a `-crlf` file stored with CRLF counts as text once the block is written
        #      (`text=auto` wins over `crlf`), with or without another CRLF file
        for extra in ({}, {"c.txt": b"c\r\n"}):
            e = repo(tmp, tag + "-minus-crlf" + ("-c" if extra else ""),
                     dict({".gitattributes": b"*.bat -crlf\n", "run.bat": b"@echo\r\n"},
                          **extra))
            r = fix_with(env, e)
            check(tag + ": a -crlf file stored CRLF{}: renormalized, exit 0".format(
                  " beside another" if extra else " alone"), r.returncode == 0
                  and eol_of(e, "run.bat")[0] == "i/lf", r.stdout + r.stderr)
        # 20 — names are literal: a tracked file named `*.txt` never stages untracked u.txt
        e = repo(tmp, tag + "-literal", {"*.txt": b"s\r\n", "a.txt": b"a\n"})
        put(os.path.join(e, "a.txt"), b"a\r\n")
        put(os.path.join(e, "u.txt"), b"u\n")
        r = fix_with(env, e)
        check(tag + ": a file named *.txt: renormalized, untracked u.txt left alone",
              r.returncode == 0 and eol_of(e, "*.txt")[0] == "i/lf"
              and "?? u.txt" in git(e, "status", "--porcelain").stdout, r.stdout + r.stderr)
        e = repo(tmp, tag + "-star", {".gitattributes": b"*.dat -text\n", "*": b"s\r\n",
                                      "d.dat": b"\x00d"})
        put(os.path.join(e, "d.dat"), b"\x00d edited")
        r = fix_with(env, e)
        check(tag + ": a file named * renormalized; the edited -text file not staged",
              r.returncode == 0 and eol_of(e, "*")[0] == "i/lf"
              and "d.dat" not in git(e, "diff", "--cached", "--name-only").stdout,
              r.stdout + r.stderr)

    if keep:
        print("fixtures kept at " + tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n{} failure(s)".format(len(FAILS)) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
