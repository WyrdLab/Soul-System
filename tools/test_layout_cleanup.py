"""Behaviour test for tools/layout-cleanup.py (the `.ai/` working-file offer).

FENCE: the scan must never flag code, tests, user docs, ADRs, README or the record
stores, and apply must never change a class-1 file except to repoint a link — and
must REPORT every such link, since project content linking into `.ai/` is the
owner's call to resolve. A fixture repo with misplaced files exercises the lot.

Run: python3 tools/test_layout_cleanup.py  (exit 0 = PASS)
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

_TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout-cleanup.py")
# Inherited GIT_DIR / GIT_INDEX_FILE / GIT_WORK_TREE (a hook's environment) would point
# the fixture's git at another repo: drop every GIT_* first.
_GIT_ENV = dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

FILES = {
    "PLAN.md": "# Plan\nSee [feature](docs/plans/feature-x.md).\n",
    "docs/plans/feature-x.md": "# Feature X\nBuilt on the [guide](../guide.md).\n",
    "docs/review-2026-10-01.md": "# Review\n",
    ".soul/witness.md": "# Witness\n",
    ".soul/old-notes-review.md": "# old notes\n",
    ".soul/experiments/run1.md": "# run 1\n",
    "docs/guide.md": "# Guide\n",
    "docs/adr/0001-plan-format.md": "# ADR 1: plan format\n",
    "docs/specs/handoff-design.md": "# Spec: the handoff skill\n",
    "src/plan.py": "PLAN = 1\n",
    "tests/test_review.py": "def test_review():\n    pass\n",
    "README.md": "# Project\nThe [feature plan](docs/plans/feature-x.md) is current.\n",
}
UNTRACKED = {"scratch/notes.txt": "scratch\n"}
NON_CANDIDATES = ("docs/guide.md", "docs/specs/handoff-design.md", "docs/adr/0001-plan-format.md", "src/plan.py",
                  "tests/test_review.py", ".soul/witness.md")
EXPECTED = {
    "PLAN.md": ("plans", "name rule"),
    "docs/plans/feature-x.md": ("plans", "folder rule"),
    "docs/review-2026-10-01.md": ("reviews", "name rule"),
    "scratch/notes.txt": ("scratch", "folder rule"),
    ".soul/old-notes-review.md": ("old-soul-files", ".soul/"),
    ".soul/experiments": ("old-soul-files", ".soul/"),
}
PLAN = {
    "PLAN.md": "move",
    "docs/plans/feature-x.md": "move",
    "scratch/notes.txt": "move",
    ".soul/experiments": "move",
    "docs/review-2026-10-01.md": "content",
    ".soul/old-notes-review.md": "leave",
}


def run(*args):
    return subprocess.run([sys.executable, _TOOL] + list(args),
                          capture_output=True, text=True, env=_GIT_ENV)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True,
                          text=True, env=_GIT_ENV)


def fixture(tmp, name):
    repo = os.path.join(tmp, name)
    for path, text in list(FILES.items()) + list(UNTRACKED.items()):
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    git(repo, "init", "-q")
    git(repo, "add", *FILES)
    git(repo, "commit", "-q", "-m", "fixture")
    return repo


EDGE_README = (b"# Project\r\n[p](<docs/plans/feature x.md#x>) and `[c](docs/plans/feature-y.md)`\r\n"
               b"\r\n[q]: docs/plans/feature-y.md#sec\r\n")
EDGE_README_AFTER = (b"# Project\r\n[p](<.ai/plans/feature x.md#x>) and `[c](docs/plans/feature-y.md)`\r\n"
                     b"\r\n[q]: .ai/plans/feature-y.md#sec\r\n")
OUTSIDE_LINKED = b"[f](plans/feature-y.md)\n"
EDGE_PLAN = {"PLAN.md": "move", "docs/plans/feature x.md": "move",
             "docs/plans/feature-y.md": "move"}


def edge_fixture(tmp):
    """Symlinks pointing out of the project, odd link syntax, a CRLF file."""
    repo = os.path.join(tmp, "edge")
    files = {
        "README.md": EDGE_README,
        "PLAN.md": b"[outside](../outside.md) [gone](../missing.md)\n",
        "docs/plans/feature x.md": b"# x\n",
        "docs/plans/feature-y.md": b"# y\n",
    }
    outside = {"outside.md": b"# outside\n", "outside-review.md": b"# not ours\n",
               "outside-linked.md": OUTSIDE_LINKED}
    for path, data in list(files.items()):
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "wb").write(data)
    for path, data in outside.items():
        open(os.path.join(tmp, path), "wb").write(data)
    os.makedirs(os.path.join(tmp, "outdir"))
    os.makedirs(os.path.join(repo, ".soul"))
    os.symlink(os.path.join(tmp, "outside-review.md"), os.path.join(repo, "review-ext.md"))
    os.symlink(os.path.join(tmp, "outside-linked.md"), os.path.join(repo, "docs", "linked.md"))
    os.symlink(os.path.join(tmp, "outdir"), os.path.join(repo, ".soul", "extdir"))
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "edge fixture")
    return repo


def tree_hash(repo, skip=()):
    h = hashlib.sha256()
    for dirpath, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for f in sorted(files):
            p = os.path.relpath(os.path.join(dirpath, f), repo)
            if p in skip:
                continue
            h.update(p.encode() + b"\0" + open(os.path.join(dirpath, f), "rb").read())
    status = git(repo, "status", "--porcelain", "-uall").stdout.splitlines()
    h.update("\n".join(l for l in status if not any(s in l for s in skip)).encode())
    return h.hexdigest()


def read(repo, path):
    return open(os.path.join(repo, path), encoding="utf-8").read()


def main():
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print("{}  {}{}".format("ok  " if ok else "FAIL", name, "" if ok else " — " + detail))

    with tempfile.TemporaryDirectory() as tmp:
        repo = fixture(tmp, "main")
        before = {p: read(repo, p) for p in NON_CANDIDATES}

        # 1. scan finds exactly the expected candidates, each with its reason.
        cands = json.loads(run("scan", repo, "--json").stdout)["candidates"]
        got = {c["path"]: c for c in cands}
        check("scan finds exactly the expected candidates", set(got) == set(EXPECTED),
              "got {}".format(sorted(got)))
        check("each candidate carries its group and reason", all(
            p in got and got[p]["group"] == g and r in got[p]["reason"]
            for p, (g, r) in EXPECTED.items()), json.dumps(cands))
        check("targets are .ai/<group>/<name>", all(
            c["target"] == ".ai/{}/{}".format(c["group"], os.path.basename(c["path"]))
            for c in cands))
        check("no non-candidate flagged (code, tests, ADR, guide, README, store)",
              not set(got) & set(NON_CANDIDATES + ("README.md",)))
        check("text scan groups and prints reasons",
              "plans (2)" in run("scan", repo).stdout and "why:" in run("scan", repo).stdout)

        plan_file = os.path.join(tmp, "plan.json")
        with open(plan_file, "w") as fh:
            json.dump(PLAN, fh)

        # 2. apply.
        out = run("apply", repo, "--plan", plan_file)
        check("apply exits 0", out.returncode == 0, out.stderr)
        status = git(repo, "status", "--porcelain").stdout.splitlines()
        # v3.20.0 (SITE-WATCH): a tracked file moved into the ignored .ai/ is untracked,
        # kept on disk; its old path is a staged deletion.
        check("tracked moves leave the index: old path deleted, nothing tracked in .ai/",
              {"D  PLAN.md", "D  docs/plans/feature-x.md", "D  .soul/experiments/run1.md"}
              <= set(status) and git(repo, "ls-files", "--", ".ai").stdout == ""
              and os.path.isfile(os.path.join(repo, ".ai/plans/PLAN.md"))
              and os.path.isfile(os.path.join(repo, ".ai/old-soul-files/experiments/run1.md")),
              "\n".join(status))
        check("the untrack is said for each tracked move",
              "untrack PLAN.md (git rm --cached: the deletion is staged for your next "
              "commit), then move it -> .ai/plans/PLAN.md" in out.stdout
              and out.stdout.count("then move it") == 3
              and "move scratch/notes.txt -> .ai/scratch/notes.txt" in out.stdout, out.stdout)
        check("untracked file moved plainly",
              os.path.exists(os.path.join(repo, ".ai/scratch/notes.txt"))
              and not os.path.exists(os.path.join(repo, "scratch/notes.txt")))
        check(".ai/README.md created", os.path.exists(os.path.join(repo, ".ai/README.md")))
        check(".ai/ added to .git/info/exclude, said once",
              ".ai/" in read(repo, ".git/info/exclude").splitlines()
              and out.stdout.count("add .ai/ to .git/info/exclude") == 1
              and git(repo, "check-ignore", "-q", ".ai/scratch/notes.txt").returncode == 0,
              out.stdout)
        check("moved untracked files are not left for `git add -A`",
              not [l for l in git(repo, "status", "--porcelain").stdout.splitlines()
                   if l.startswith("??") and ".ai/" in l],
              git(repo, "status", "--porcelain").stdout)
        check("README link repointed into .ai/",
              "(.ai/plans/feature-x.md)" in read(repo, "README.md"), read(repo, "README.md"))
        check("README link fix reported",
              "project content now links into .ai/: README.md -> .ai/plans/feature-x.md"
              in out.stdout, out.stdout)
        check("moved file's own outbound link repointed",
              "(../../docs/guide.md)" in read(repo, ".ai/plans/feature-x.md"))
        check("moved-to-moved link repointed",
              "(feature-x.md)" in read(repo, ".ai/plans/PLAN.md"))
        check("non-candidates byte-identical",
              all(read(repo, p) == t for p, t in before.items()))
        check("content/leave files stay put",
              os.path.exists(os.path.join(repo, "docs/review-2026-10-01.md"))
              and os.path.exists(os.path.join(repo, ".soul/old-notes-review.md")))
        layout = json.loads(read(repo, ".soul/layout.json"))["decisions"]
        check("leave and content remembered with dates",
              layout.get("docs/review-2026-10-01.md", {}).get("decision") == "content"
              and layout.get(".soul/old-notes-review.md", {}).get("decision") == "leave"
              and all("date" in v for v in layout.values()), json.dumps(layout))

        # 3. second scan: nothing new. Second apply: idempotent.
        check("second scan reports nothing",
              run("scan", repo).stdout.startswith("no layout candidates"))
        h = tree_hash(repo)
        out2 = run("apply", repo, "--plan", plan_file)
        check("second apply changes nothing", out2.returncode == 0 and tree_hash(repo) == h,
              out2.stdout + out2.stderr)

        # 4. decline, then scan: nothing; only layout.json changed.
        repo2 = fixture(tmp, "declined")
        h = tree_hash(repo2)
        run("decline", repo2)
        check("decline then scan reports nothing",
              run("scan", repo2).stdout.startswith("no layout candidates"))
        check("decline changes nothing but .soul/layout.json",
              tree_hash(repo2, skip={os.path.join(".soul", "layout.json")}) == h)
        check("decline recorded every candidate as leave",
              set(json.loads(read(repo2, ".soul/layout.json"))["decisions"]) == set(EXPECTED))

        # 5. apply --dry-run changes nothing.
        repo3 = fixture(tmp, "dry")
        h = tree_hash(repo3)
        out3 = run("apply", repo3, "--plan", plan_file, "--dry-run")
        check("dry run changes nothing", tree_hash(repo3) == h and out3.returncode == 0)
        check("dry run reports the link it would repoint",
              "project content now links into .ai/: README.md" in out3.stdout, out3.stdout)
        check("dry run says it would add .ai/ to the exclude, and does not",
              "add .ai/ to .git/info/exclude" in out3.stdout
              and ".ai/" not in read(repo3, ".git/info/exclude").splitlines(), out3.stdout)
        repo4 = fixture(tmp, "ignored")
        with open(os.path.join(repo4, ".gitignore"), "w") as fh:
            fh.write(".ai/\n")
        out4 = run("apply", repo4, "--plan", plan_file)
        check("already ignored: no exclude line added",
              out4.returncode == 0 and "exclude" not in out4.stdout
              and ".ai/" not in read(repo4, ".git/info/exclude").splitlines(), out4.stdout)

        # 6. Edge cases from fresh-context review (each failed before its fix).
        edge = edge_fixture(tmp)
        cands = {c["path"] for c in json.loads(run("scan", edge, "--json").stdout)["candidates"]}
        check("symlinks are never flagged (file or folder)",
              cands == set(EDGE_PLAN), "got {}".format(sorted(cands)))
        with open(os.path.join(tmp, "edge-plan.json"), "w") as fh:
            json.dump(EDGE_PLAN, fh)
        out = run("apply", edge, "--plan", os.path.join(tmp, "edge-plan.json"))
        check("edge apply exits 0", out.returncode == 0, out.stderr)
        check("link fixing never writes through a symlink to outside the project",
              open(os.path.join(tmp, "outside-linked.md"), "rb").read() == OUTSIDE_LINKED
              and os.path.islink(os.path.join(edge, "docs", "linked.md")))
        readme = open(os.path.join(edge, "README.md"), "rb").read()
        check("<...> destination with a space repointed, anchor kept",
              b"[p](<.ai/plans/feature x.md#x>)" in readme, readme.decode())
        check("reference-style definition repointed, anchor kept",
              b"[q]: .ai/plans/feature-y.md#sec" in readme, readme.decode())
        check("inline code span left alone",
              b"`[c](docs/plans/feature-y.md)`" in readme, readme.decode())
        check("CRLF file changed only at the repointed links", readme == EDGE_README_AFTER,
              repr(readme))
        plan_md = open(os.path.join(edge, ".ai", "plans", "PLAN.md"), "rb").read()
        check("moved file's link outside the project repointed from its new home",
              b"[outside](../../../outside.md)" in plan_md, plan_md.decode())
        check("moved file's unresolvable link reported, left as written",
              b"[gone](../missing.md)" in plan_md
              and "../missing.md" in out.stdout and "PLAN.md" in out.stdout, out.stdout)

        # 7. Plain-text mentions of a moved path — a backticked path and a code comment —
        # are REPORTED with file:line and never rewritten; a relinked Markdown link is not
        # reported again, and witness.md is marked as expected (GAME-WEB, upstream mining
        # 2026-11-12). Also reported: `./PLAN.md`, `@PLAN.md`, `**PLAN.md**`, `--plan=PLAN.md`.
        # No hit (fresh-context reviews): `sub/PLAN.md` (another path) and the new target
        # `.ai/plans/PLAN.md`; a longer name on either side (`mydocs/…`, `….mdx`,
        # `….md.bak`); a tracked file under .ai/; a moved file's own lines. `../PLAN.md` is
        # a real stale mention, but relative paths are not resolved, so it is not reported
        # (a known limit).
        men = os.path.join(tmp, "mentions")
        mfiles = {
            "docs/plans/feature-x.md": "# Feature X\nThis is docs/plans/feature-x.md.\n",
            "PLAN.md": "# Plan\nSee PLAN.md and docs/plans/feature-x.md\n",
            "CLAUDE.md": "@PLAN.md\nRead **PLAN.md**\nor ./PLAN.md\nrun x --plan=PLAN.md\n",
            "README.md": "# P\nThe plan was `docs/plans/feature-x.md`.\n"
                         "[link](docs/plans/feature-x.md)\n[the plan](PLAN.md)\n"
                         "Not mydocs/plans/feature-x.md, docs/plans/feature-x.mdx or "
                         "docs/plans/feature-x.md.bak.\nSee PLAN.md.\n",
            "docs/guide.md": "# Guide\n[p](../PLAN.md) and ../PLAN.md\n",
            "notes.txt": "kept in sub/PLAN.md\n",
            "src/build.py": "import os\n# design: docs/plans/feature-x.md\n",
            ".soul/witness.md": "# W\nWrote docs/plans/feature-x.md.\n",
            ".ai/old/log.md": "moved docs/plans/feature-x.md and PLAN.md\n",
        }
        for path, text in mfiles.items():
            full = os.path.join(men, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(text)
        git(men, "init", "-q")
        git(men, "add", "-A")
        git(men, "commit", "-q", "-m", "mentions")
        with open(os.path.join(tmp, "men-plan.json"), "w") as fh:
            json.dump({"docs/plans/feature-x.md": "move", "PLAN.md": "move"}, fh)
        dry = run("apply", men, "--plan", os.path.join(tmp, "men-plan.json"), "--dry-run")
        out = run("apply", men, "--plan", os.path.join(tmp, "men-plan.json"))
        hits = sorted(l.strip() for l in out.stdout.splitlines() if "still names" in l)
        check("plain-text mentions reported by file:line, the witness hit marked expected; "
              "other paths, longer names, the new target and .ai/ are no hits",
              hits == ["still names the old path: .soul/witness.md:2 (docs/plans/feature-x.md)"
                       " — a history store: expected, leave it",
                       "still names the old path: CLAUDE.md:1 (PLAN.md)",
                       "still names the old path: CLAUDE.md:2 (PLAN.md)",
                       "still names the old path: CLAUDE.md:3 (PLAN.md)",
                       "still names the old path: CLAUDE.md:4 (PLAN.md)",
                       "still names the old path: README.md:2 (docs/plans/feature-x.md)",
                       "still names the old path: README.md:6 (PLAN.md)",
                       "still names the old path: src/build.py:2 (docs/plans/feature-x.md)"]
              and "reported only, never rewritten" in out.stdout
              and sorted(l.strip() for l in dry.stdout.splitlines() if "still names" in l)
              == hits, out.stdout)
        check("the mentions are never rewritten; only the Markdown links are repointed",
              read(men, "src/build.py") == mfiles["src/build.py"]
              and read(men, ".soul/witness.md") == mfiles[".soul/witness.md"]
              and read(men, "notes.txt") == mfiles["notes.txt"]
              and read(men, "README.md") == mfiles["README.md"].replace(
                  "(docs/plans/feature-x.md)", "(.ai/plans/feature-x.md)").replace(
                  "(PLAN.md)", "(.ai/plans/PLAN.md)"),
              read(men, "README.md"))

        # plan.md is a record store (operations/plan-format.md, v3.15.0). With no
        # witness.md anywhere (no record yet), a plan.md at the root or in .soul/ is
        # never offered for .ai/plans/ or .ai/old-soul-files/.
        for rel in ("plan.md", ".soul/plan.md"):
            proj = os.path.join(tmp, "planstore-" + rel.replace("/", "-"))
            full = os.path.join(proj, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write("# Plan — HEATLAB\n## Now\n- [PL01] Wire it — Doing\n")
            git(proj, "init", "-q")
            cands = json.loads(run("scan", proj, "--json").stdout)["candidates"]
            check("a {} store is not offered for a move".format(rel),
                  [c["path"] for c in cands] == [], json.dumps(cands))

        # Soul's settings file (init.md before 4.0.0) is the one in .soul/ only: a
        # settings.md anywhere else is the project's own, read by the folder rules.
        proj = os.path.join(tmp, "settingsfile")
        for rel in (".soul/witness.md", ".soul/settings.md", ".soul/init.md",
                    "docs/plans/settings.md"):
            os.makedirs(os.path.dirname(os.path.join(proj, rel)), exist_ok=True)
            with open(os.path.join(proj, rel), "w", encoding="utf-8") as fh:
                fh.write("upkeep: on\n")
        git(proj, "init", "-q")
        cands = json.loads(run("scan", proj, "--json").stdout)["candidates"]
        check(".soul/settings.md and the older .soul/init.md are not offered for a move; "
              "a settings.md elsewhere is like any file",
              [c["path"] for c in cands] == ["docs/plans/settings.md"], json.dumps(cands))

        # v3.19.0 (PL13, Soul's owner's Q35): Soul's plan.md is the one beside witness.md.
        # A plan.md anywhere else is the project's own file, read by the name rules.
        for layout, record, stray, group in ((".soul", ".soul/witness.md", "plan.md",
                                              "plans"),
                                             ("root", "witness.md", ".soul/plan.md",
                                              "old-soul-files")):
            proj = os.path.join(tmp, "planhome-" + layout)
            home = os.path.dirname(record)
            for rel in (record, os.path.join(home, "plan.md"), stray):
                full = os.path.join(proj, rel)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as fh:
                    fh.write("# x\n")
            git(proj, "init", "-q")
            cands = json.loads(run("scan", proj, "--json").stdout)["candidates"]
            check("{} layout: the plan.md beside witness.md stays; {} is offered ({})"
                  .format(layout, stray, group),
                  [(c["path"], c["group"]) for c in cands] == [(stray, group)],
                  json.dumps(cands))

        # 9. Unsaved edits (review of v3.20.0: `git mv` then `git rm --cached` refused a
        # moved file with unsaved edits and left apply half done). A tracked file and a
        # file inside a tracked folder, each edited, move with their edits and leave the
        # index. A file with a staged change edited again cannot be untracked: it is
        # named before anything is written, and stays where it is.
        ed = fixture(tmp, "edited")
        with open(os.path.join(ed, "PLAN.md"), "a", encoding="utf-8") as fh:
            fh.write("an unsaved line\n")
        with open(os.path.join(ed, ".soul/experiments/run1.md"), "w", encoding="utf-8") as fh:
            fh.write("# run 1, edited\n")
        with open(os.path.join(ed, "docs/plans/feature-x.md"), "a", encoding="utf-8") as fh:
            fh.write("staged line\n")
        git(ed, "add", "docs/plans/feature-x.md")
        with open(os.path.join(ed, "docs/plans/feature-x.md"), "a", encoding="utf-8") as fh:
            fh.write("then edited again\n")
        feature = read(ed, "docs/plans/feature-x.md")
        dry = run("apply", ed, "--plan", plan_file, "--dry-run")
        check("dry run names the file git cannot untrack",
              "NOT MOVED — git cannot untrack it" in dry.stdout
              and "docs/plans/feature-x.md" in dry.stdout.split("NOT MOVED — git cannot")[1],
              dry.stdout)
        out = run("apply", ed, "--plan", plan_file)
        status = git(ed, "status", "--porcelain").stdout.splitlines()
        check("edited files: apply exits 0, moved with their edits, untracked",
              out.returncode == 0
              and read(ed, ".ai/plans/PLAN.md").endswith("an unsaved line\n")
              and read(ed, ".ai/old-soul-files/experiments/run1.md") == "# run 1, edited\n"
              and {"D  PLAN.md", "D  .soul/experiments/run1.md"} <= set(status)
              and git(ed, "ls-files", "--", ".ai").stdout == "",
              out.stdout + out.stderr + "\n".join(status))
        check("a staged-then-edited file: not moved, its bytes and staged change kept",
              read(ed, "docs/plans/feature-x.md") == feature
              and not os.path.exists(os.path.join(ed, ".ai/plans/feature-x.md"))
              and "MM docs/plans/feature-x.md" in status, "\n".join(status))

        # 10. Second review of v3.20.0. (a) A name git would read as a pattern: moving
        # `[ab].md` must not untrack a sibling `a.md` the owner chose to leave. (b) A move
        # that fails after the untrack (a target folder not writable): no traceback, the
        # file tracked again as before with its edit, and the move before it undone.
        br = os.path.join(tmp, "brackets")
        for path, text in (("docs/plans/[ab].md", "# ab\n"), ("docs/plans/a.md", "# a\n"),
                           (".soul/witness.md", "# W\n")):
            os.makedirs(os.path.dirname(os.path.join(br, path)), exist_ok=True)
            with open(os.path.join(br, path), "w", encoding="utf-8") as fh:
                fh.write(text)
        git(br, "init", "-q")
        git(br, "add", "-A")
        git(br, "commit", "-q", "-m", "brackets")
        bplan = os.path.join(tmp, "brackets-plan.json")
        with open(bplan, "w") as fh:
            json.dump({"docs/plans/[ab].md": "move", "docs/plans/a.md": "leave"}, fh)
        out = run("apply", br, "--plan", bplan)
        check("a pattern-like name: only it is untracked and moved; its sibling stays tracked",
              out.returncode == 0
              and git(br, "ls-files", "--", "docs/plans/a.md").stdout.strip() == "docs/plans/a.md"
              and os.path.isfile(os.path.join(br, ".ai/plans/[ab].md"))
              and [l for l in git(br, "status", "--porcelain").stdout.splitlines()
                   if not l.startswith("??")] == ["D  docs/plans/[ab].md"],
              out.stdout + out.stderr + git(br, "status", "--porcelain").stdout)
        if os.geteuid() != 0:
            fl = fixture(tmp, "move-fails")
            with open(os.path.join(fl, "PLAN.md"), "a", encoding="utf-8") as fh:
                fh.write("an unsaved line\n")
            plan_md = read(fl, "PLAN.md")
            os.makedirs(os.path.join(fl, ".ai", "plans"))
            os.chmod(os.path.join(fl, ".ai", "plans"), 0o555)
            fplan = os.path.join(tmp, "fails-plan.json")
            with open(fplan, "w") as fh:
                json.dump({".soul/experiments": "move", "PLAN.md": "move"}, fh)
            out = run("apply", fl, "--plan", fplan)
            os.chmod(os.path.join(fl, ".ai", "plans"), 0o755)
            status = git(fl, "status", "--porcelain").stdout.splitlines()
            check("a move that fails: exit 1, NOT MOVED with the reason, no traceback",
                  out.returncode == 1 and "NOT MOVED — PLAN.md -> .ai/plans/PLAN.md" in out.stdout
                  and "Permission denied" in out.stdout and "Traceback" not in out.stderr,
                  out.stdout + out.stderr)
            check("a move that fails: the file tracked again with its edit; the move before "
                  "it undone; no link changed",
                  " M PLAN.md" in status and read(fl, "PLAN.md") == plan_md
                  and read(fl, ".soul/experiments/run1.md") == FILES[".soul/experiments/run1.md"]
                  and git(fl, "ls-files", "--", ".soul/experiments").stdout.strip()
                  == ".soul/experiments/run1.md"
                  and not os.path.exists(os.path.join(fl, ".ai/old-soul-files/experiments"))
                  and read(fl, "README.md") == FILES["README.md"]
                  and not [l for l in status if l[:1] in "DR"], "\n".join(status))

            # 11. Third review. (a) A folder whose rename is refused: shutil.move copied
            # it into .ai/ and then deleted the source partway. A refused rename now
            # changes nothing: the source whole, its edit kept, no copy in .ai/.
            fd = fixture(tmp, "rename-refused")
            with open(os.path.join(fd, ".soul/experiments/run1.md"), "w",
                      encoding="utf-8") as fh:
                fh.write("# run 1, unsaved\n")
            os.chmod(os.path.join(fd, ".soul", "experiments"), 0o555)
            dplan = os.path.join(tmp, "rename-plan.json")
            with open(dplan, "w") as fh:
                json.dump({".soul/experiments": "move"}, fh)
            out = run("apply", fd, "--plan", dplan)
            os.chmod(os.path.join(fd, ".soul", "experiments"), 0o755)
            check("a refused folder rename: NOT MOVED, the source whole with its edit, "
                  "no copy in .ai/",
                  out.returncode == 1 and "NOT MOVED — .soul/experiments" in out.stdout
                  and read(fd, ".soul/experiments/run1.md") == "# run 1, unsaved\n"
                  and not os.path.exists(os.path.join(fd, ".ai/old-soul-files/experiments"))
                  and "copy" not in out.stdout
                  and git(fd, "ls-files", "--", ".soul/experiments").stdout.strip()
                  == ".soul/experiments/run1.md", out.stdout + out.stderr)

            # (b) The index cannot be written back (a git that refuses update-index, as
            # with a held index.lock): the line must not say "tracked again"; it names the
            # undo for the staged deletion.
            wrap = os.path.join(tmp, "git-wrap")
            os.makedirs(wrap)
            real_git = shutil.which("git")
            with open(os.path.join(wrap, "git"), "w") as fh:
                fh.write('#!/bin/sh\nfor a in "$@"; do [ "$a" = update-index ] && '
                         '{ echo "fatal: index.lock: File exists" >&2; exit 128; }; done\n'
                         'exec "%s" "$@"\n' % real_git)
            os.chmod(os.path.join(wrap, "git"), 0o755)
            fw = fixture(tmp, "restore-refused")
            os.makedirs(os.path.join(fw, ".ai", "plans"))
            os.chmod(os.path.join(fw, ".ai", "plans"), 0o555)
            wplan = os.path.join(tmp, "restore-plan.json")
            with open(wplan, "w") as fh:
                json.dump({"PLAN.md": "move"}, fh)
            out = subprocess.run([sys.executable, _TOOL, "apply", fw, "--plan", wplan],
                                 capture_output=True, text=True,
                                 env=dict(_GIT_ENV, PATH=wrap + os.pathsep
                                          + _GIT_ENV.get("PATH", "")))
            os.chmod(os.path.join(fw, ".ai", "plans"), 0o755)
            check("index not written back: no 'tracked again'; the restore command named",
                  out.returncode == 1 and "NOT MOVED — PLAN.md" in out.stdout
                  and "tracked again as before" not in out.stdout
                  and "git restore --staged -- PLAN.md" in out.stdout,
                  out.stdout + out.stderr)

    n = len(results)
    if all(results):
        print("PASS  {}/{} — scan is conservative, apply moves and reports, re-runs are no-ops"
              .format(n, n))
        return 0
    print("FAIL  {}/{} passed".format(sum(results), n))
    return 1


if __name__ == "__main__":
    sys.exit(main())
