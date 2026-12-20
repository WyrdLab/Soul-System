"""Behaviour test for tools/init-status.py (/soul-init's checklist and remembered answers).

FENCE: a recorded answer is not asked again unless the files show it no longer holds —
names listed but .soul/private-names.txt gone, a stage recorded but no **Stage:** line,
or `status --ask KEY` forces it. A repair is never
hidden by one — `hand-hooks: yes` recorded on one machine reads `repair` where the
hooks are missing, and `record: local` reads `repair` while the record is tracked.
`status` never writes; `record` keeps every line it does not own. Each run controls
PATH (git only, plus a fake `gitleaks` when the scan should be offered), sets
SOUL_INIT_NO_GH=1 so `gh` is never called (no network), and points HOME and
XDG_CONFIG_HOME at temp folders so this machine's real vault file is never read and
no `~/soul-vault` is ever seen or made. The WSL drive rule is checked in-process with a
made-up drive letter, never against a real /mnt/<drive>/.

Run: python3 tools/test_init_status.py  (exit 0 = PASS)
"""

import datetime
import hashlib
import importlib.util
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOL = os.path.join(_HERE, "init-status.py")
_ROOT = os.path.dirname(_HERE)
_GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
TODAY = datetime.date.today().isoformat()
# The rules line /soul-init wrote before 4.0.0; since then the rules are a copy in the
# project (docs/adr/0002-rules-copy.md) and a file still holding the line is a repair.
IMPORT = "@{}/operations/CLAUDE.md\n".format(_ROOT)
RULES_COPY = ".claude/rules/soul.md"
RULES = "* text=auto eol=lf\n"
HOOK = ("#!/bin/sh\n# Soul System secret check ({0}), installed by /soul-init "
        "(operations/secret-guard.md).\nexit 0\n")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — " + str(detail)))
    if not ok:
        FAILS.append(name)


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          env=_GIT_ENV)


def write(path, text, mode="w"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        f.write(text)


def read(path):
    return open(path, encoding="utf-8").read()


def run(env, *args):
    return subprocess.run([sys.executable, _TOOL, *args], capture_output=True, text=True,
                          env=env)


def status(env, project):
    r = run(env, "status", project, "--json")
    try:
        st = json.loads(r.stdout)
    except ValueError:
        return {"items": [], "rounds": [], "fresh": None, "_err": r.stderr}, {}
    return st, {i["key"]: i for i in st["items"]}


def actions(by):
    return {k: i["action"] for k, i in by.items()}


def repo(root, name, files, commit=True):
    p = os.path.join(root, name)
    for rel, text in files.items():
        write(os.path.join(p, rel), text)
    git(p, "init", "-q")
    if commit:
        git(p, "add", "-A")
        git(p, "commit", "-qm", "init")
    return p


def install_hooks(p, hooks=("pre-commit", "commit-msg", "pre-push")):
    for h in hooks:
        path = os.path.join(p, ".git", "hooks", h)
        write(path, HOOK.format(h))
        os.chmod(path, 0o755)


def rules_copy(p, *args):
    return subprocess.run([sys.executable, os.path.join(_HERE, "rules-copy.py"), *(
        args or ("write",)), p], capture_output=True, text=True, env=_GIT_ENV)


def set_up(root, name):
    """A finished project: the rules copy, tracked .soul/ stores, ignored runtime state, a stage,
    a private-name list, Soul hooks, the line-ending rule, history scanned at HEAD."""
    p = repo(root, name, {
        "CLAUDE.md": "# Notes\n\n**Stage: prototype** (owner)\n",
        ".soul/witness.md": "# Witness\n", ".soul/ideas.md": "# Ideas\n",
        ".gitignore": ".soul/handoff.md\n.soul/events.jsonl\n.soul/private-names.txt\n",
        ".gitattributes": RULES, "README.md": "x\n"})
    write(os.path.join(p, ".soul", "private-names.txt"), "Acme\n")
    install_hooks(p)
    rules_copy(p)
    head = git(p, "rev-parse", "--short=12", "HEAD").stdout.strip()
    write(os.path.join(p, ".soul", "settings.md"),
          "# header\nhistory-scan:  clean {}   2026-10-23\n"
          "upkeep:        on           2026-11-12\n".format(head))
    return p


def main():
    tmp = tempfile.mkdtemp(prefix="soul-init-status-test-")
    bins = {}
    for kind in ("plain", "leaks"):
        b = os.path.join(tmp, "bin-" + kind)
        os.makedirs(b)
        os.symlink(shutil.which("git"), os.path.join(b, "git"))
        if kind == "leaks":
            write(os.path.join(b, "gitleaks"), "#!/bin/sh\nexit 0\n")
            os.chmod(os.path.join(b, "gitleaks"), 0o755)
        bins[kind] = b
    # HOME too: the plan's default vault is ~/soul-vault, and git runs see the same HOME.
    os.makedirs(os.path.join(tmp, "home-base"))
    _GIT_ENV.update(HOME=os.path.join(tmp, "home-base"),
                    XDG_CONFIG_HOME=os.path.join(tmp, "config"))
    base = dict(_GIT_ENV, XDG_CONFIG_HOME=os.path.join(tmp, "config"), SOUL_INIT_NO_GH="1")
    env = dict(base, PATH=bins["plain"])      # no gitleaks, no gh
    envl = dict(base, PATH=bins["leaks"])     # a gitleaks on PATH (never run by status)

    # 1 — fresh repo: one commit, no CLAUDE.md
    p1 = repo(tmp, "fresh", {"README.md": "x\n"})
    st, by = status(env, p1)
    check("fresh: fresh is true", st["fresh"] is True, st)
    check("fresh: import is a repair, not a question", by["import"]["action"] == "repair",
          by.get("import"))
    codex, codex_plan, reply = plan_of(env, p1, "--codex", "--ask", "import")
    check("Codex setup leaves Claude imports out of its questions and repairs",
          reply.returncode == 0 and not {"import", "mind"} & {i["key"] for i in codex["items"]}
          and all("import" not in round_keys for round_keys in codex["rounds"])
          and "import" not in str(codex_plan), codex)
    prompt = codex_plan.get("prompt", "")
    check("Codex setup prompt includes the storage question and final approval choices",
          prompt.startswith(codex_plan["text"])
          and "re-read an existing handoff after compaction" in " ".join(prompt.split())
          and "Only on this machine" in prompt
          and "Nothing is written until you say go" in prompt
          and "- Use default setup" in prompt and "- Not now" in prompt
          and "prompt" not in st["plan"], prompt)
    # The answer is the one `upkeep:` line Claude's upkeep hook, held-Mind notes and
    # soul-distill read too, so Codex asks Claude's question and only adds compaction.
    up = next(i for i in codex["items"] if i["key"] == "upkeep")["question"]
    up_line = next(ln for ln in codex_plan["lines"] if ln["key"] == "upkeep")["default"]
    check("Codex asks Claude's upkeep question, adding the compaction re-read",
          up["text"] == "Should the Soul keep its notes up to date on its own?"
          and "project notes" in up["options"][0]["description"]
          and "after compaction" in up["options"][0]["description"]
          and up_line["text"].startswith("On: refreshed on their own")
          and "after compaction" in up_line["text"], (up, up_line))
    pc = repo(tmp, "codex-revisit", {".soul/settings.md": "import: leave\nupkeep: off\n"})
    reply = run(env, "revisit", pc, "--codex")
    with open(os.path.join(pc, ".soul", "settings.md"), encoding="utf-8") as file:
        remembered = file.read()
    check("Codex revisit keeps Claude's saved import answer",
          reply.returncode == 0 and "import: leave" in remembered
          and "upkeep: off" not in remembered, remembered)
    po = repo(tmp, "codex-override", {"AGENTS.override.md": "**Stage: prototype**\n"})
    codex, _, _ = plan_of(env, po, "--codex")
    stage = next(i for i in codex["items"] if i["key"] == "stage")
    check("Codex setup keeps the stage in an active override",
          stage["action"] == "none" and stage["value"] == "prototype", stage)
    pl = repo(tmp, "codex-local-stage", {"CLAUDE.md": "# Project\n",
                                         "CLAUDE.local.md": "**Stage: prototype**\n"})
    codex, _, _ = plan_of(env, pl, "--codex")
    stage = next(i for i in codex["items"] if i["key"] == "stage")
    check("Codex setup reads the stage from CLAUDE.local.md, as Claude setup does",
          stage["action"] == "none" and stage["value"] == "prototype", stage)
    # Codex loads a non-empty override INSTEAD of AGENTS.md, so its Stage wins (scoped
    # check of the review fixes, 2026-12-07: read last, AGENTS.md's line won).
    pb = repo(tmp, "codex-override-wins", {"AGENTS.md": "**Stage: released**\n",
                                           "AGENTS.override.md": "**Stage: prototype**\n"})
    codex, _, _ = plan_of(env, pb, "--codex")
    stage = next(i for i in codex["items"] if i["key"] == "stage")
    check("Codex setup reads the override in place of AGENTS.md",
          stage["action"] == "none" and stage["value"] == "prototype", stage)
    # v3.13.0: the main set is plan lines, not a round; their pickers stay for Modify setup
    check("fresh: record, stage, names, upkeep are plan lines, not a round",
          st["rounds"] == []
          and [ln["key"] for ln in (st.get("plan") or {}).get("lines", [])][:4]
          == ["record", "stage", "names", "upkeep"]
          and all(by[k]["question"]["group"] == "main"
                  for k in ("record", "stage", "names", "upkeep")),
          (st["rounds"], st.get("plan")))
    check("fresh: no layout item", "layout" not in by)
    check("fresh, no gitleaks: extras = hand-hooks + line-endings",
          by["extras"]["members"] == ["hand-hooks", "line-endings"]
          and by["history-scan"]["action"] == "none"
          and "gitleaks" in by["history-scan"]["detail"], by.get("extras"))
    check("fresh: extras members carry no question of their own",
          all(by[k]["question"] is None and by[k]["group"] == "extras"
              for k in ("hand-hooks", "line-endings")))
    check("fresh: the extras picker is a change round of the plan, not a round",
          (st.get("plan") or {}).get("change_rounds", [[]])[-1] == ["extras"]
          and ["extras"] not in st["rounds"], (st["rounds"], st.get("plan")))
    q = by["extras"]["question"]
    check("extras: only the line-endings fix is recommended (hooks, scan are offers)",
          q["recommended"] is not None
          and q["options"][q["recommended"]]["key"] == "line-endings", q)
    q = by["record"]["question"]
    check("record question: fixed wording, three options with no vault, nothing recommended "
          "while visibility is unknown",
          q["text"] == "Where should Soul's log of this project's decisions and ideas live?"
          and [(o["value"], o["label"], o["description"]) for o in q["options"]] == [
              ("git", "In this repo's git",
               "Travels with the code and is backed up with it. Whoever can read the repo "
               "can read the log: if the repo is public, or becomes public, so is the log."),
              ("vault", "In a private vault",
               "A separate private repo of yours that can hold the logs of all your "
               "projects. This project keeps only a link; nothing of the log is committed "
               "here. Adds 2 steps: which vault, then a yes to the move."),
              ("local", "Only on this machine",
               "In this folder, ignored by git. Never published, but one copy and no "
               "backup.")]
          and q["recommended"] is None, q)
    check("record detail: visibility unknown", "public is unknown" in by["record"]["detail"],
          by["record"]["detail"])
    st, by = status(envl, p1)
    check("fresh, gitleaks present: history-scan joins extras",
          by["extras"]["members"] == ["hand-hooks", "history-scan", "line-endings"],
          by.get("extras"))
    check("status never writes", not os.path.exists(os.path.join(p1, ".soul")))

    # 2 — set-up project: everything none
    p2 = set_up(tmp, "setup")
    st, by = status(envl, p2)
    check("set-up: every item none", all(a == "none" for a in actions(by).values())
          and st["rounds"] == [], actions(by))
    check("set-up: values found", by["record"]["value"] == "git"
          and by["stage"]["value"] == "prototype" and by["names"]["value"] == "listed"
          and by["hand-hooks"]["value"] == "yes" and by["line-endings"]["value"] == "ok", by)
    r = run(envl, "status", p2)
    check("set-up: text ends 'All set — nothing to do.'",
          r.stdout.rstrip().endswith("All set — nothing to do."), r.stdout)

    # 3 — a new commit: only history-scan asks; a commit of settings.md alone does not
    git(p2, "add", ".soul/settings.md")
    git(p2, "commit", "-qm", "answers")
    st, by = status(envl, p2)
    check("committing only .soul/settings.md: no new scan asked",
          by["history-scan"]["action"] == "none", by["history-scan"])
    with open(os.path.join(p2, "CLAUDE.md"), "a") as f:  # init's own edits, committed later
        f.write("\n**Stage: prototype**\n")
    with open(os.path.join(p2, ".gitignore"), "a") as f:
        f.write(".soul/private-names.txt\n")
    git(p2, "add", "CLAUDE.md", ".gitignore")
    git(p2, "commit", "-qm", "init's edits")
    st, by = status(envl, p2)
    check("committing only init's own files (CLAUDE.md, .gitignore): no new scan asked",
          by["history-scan"]["action"] == "none", by["history-scan"])
    write(os.path.join(p2, "src.py"), "x = 1\n")
    git(p2, "add", "src.py")
    git(p2, "commit", "-qm", "work")
    st, by = status(envl, p2)
    asks = sorted(k for k, a in actions(by).items() if a != "none")
    check("after a new commit: nothing asks — the scan is offered once (v3.6.1)",
          asks == [] and st["rounds"] == [], (asks, st["rounds"]))
    check("history-scan detail names the new commit and how to rescan",
          "1 commit(s) since" in by["history-scan"]["detail"]
          and "revisit history-scan" in by["history-scan"]["detail"],
          by["history-scan"]["detail"])

    # 4 — recorded hand-hooks yes, hooks gone (a new machine): repair
    p4 = set_up(tmp, "newmachine")
    write(os.path.join(p4, ".soul", "settings.md"), "hand-hooks:    yes          2026-10-23\n",
          mode="a")
    for h in ("pre-commit", "commit-msg", "pre-push"):
        os.remove(os.path.join(p4, ".git", "hooks", h))
    st, by = status(env, p4)
    check("recorded yes, hooks missing: repair", by["hand-hooks"]["action"] == "repair"
          and by["hand-hooks"]["source"] == "recorded", by["hand-hooks"])
    write(os.path.join(p4, ".git", "hooks", "pre-push"), "#!/bin/sh\ngit lfs pre-push \"$@\"\n")
    st, by = status(env, p4)
    hh = by["hand-hooks"]
    check("a pre-push held by git-lfs is named, the free slots repaired",
          hh["action"] == "repair" and "git-lfs" in hh["detail"]
          and "pre-commit, commit-msg" in hh["detail"], hh)

    # 5 — recorded declines are not asked again
    p5 = repo(tmp, "declined", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n",
                                ".gitignore": ".soul/handoff.md\n", "a.txt": "x\n"})
    write(os.path.join(p5, ".soul", "settings.md"),
          "names:         none         2026-10-23\nstage:         not-now      2026-10-23\n"
          "line-endings:  no           2026-10-23\nhistory-scan:  declined     2026-10-23\n")
    st, by = status(envl, p5)
    check("recorded names/stage/line-endings/history-scan: none, from the record",
          all(by[k]["action"] == "none" and by[k]["source"] == "recorded"
              for k in ("names", "stage", "line-endings", "history-scan")),
          {k: by[k] for k in ("names", "stage", "line-endings", "history-scan")})
    check("recorded: extras holds only hand-hooks", by["extras"]["members"] == ["hand-hooks"],
          by.get("extras"))

    # 6 — record / revisit
    p6 = os.path.join(tmp, "answers")
    os.makedirs(p6)
    write(os.path.join(p6, ".soul", "settings.md"),
          "# kept comment\ncustom-key:    some value   2026-01-01\n")
    r1 = run(env, "record", p6, "record", "git")
    r2 = run(env, "record", p6, "record", "local")
    r3 = run(env, "record", p6, "history-scan", "clean", "abc123def456")
    run(env, "record", p6, "names", "none")
    text = read(os.path.join(p6, ".soul", "settings.md"))
    lines = text.splitlines()
    check("record writes a padded, dated line", r1.returncode == 0
          and "record:        local        " + TODAY in lines, text)
    check("record replaces, never duplicates", r2.returncode == 0
          and sum(ln.startswith("record:") for ln in lines) == 1, text)
    check("record keeps unknown keys and comments", "# kept comment" in lines
          and "custom-key:    some value   2026-01-01" in lines, text)
    check("a value with a space round-trips", r3.returncode == 0
          and "history-scan:  clean abc123def456 " + TODAY in lines, text)
    r = run(env, "record", p6, "bogus", "x")
    check("unknown key: exit 2, nothing written", r.returncode == 2
          and read(os.path.join(p6, ".soul", "settings.md")) == text, r.stderr)
    r = run(env, "revisit", p6, "names")
    after = read(os.path.join(p6, ".soul", "settings.md")).splitlines()
    check("revisit names removes that line only", r.returncode == 0 and "removed: names:" in r.stdout
          and not any(ln.startswith("names:") for ln in after)
          and any(ln.startswith("record:") for ln in after), after)
    r = run(env, "revisit", p6)
    after = read(os.path.join(p6, ".soul", "settings.md")).splitlines()
    check("revisit with no key removes every answer, keeps comments", r.returncode == 0
          and after == ["# kept comment"], after)
    p6b = os.path.join(tmp, "answers-new")
    os.makedirs(p6b)
    run(env, "record", p6b, "stage", "not-now")
    check("first record creates the file with its header",
          read(os.path.join(p6b, ".soul", "settings.md")).startswith("# /soul-init's remembered"))

    # 7 — an old project, no settings.md: values inferred
    p7 = repo(tmp, "old", {"CLAUDE.md": IMPORT + "**Stage: released**\n",
                           "witness.md": "# W\n", "ideas.md": "# I\n", ".gitignore": ".soul/\n",
                           ".gitattributes": RULES})
    write(os.path.join(p7, ".soul", "private-names.txt"), "Acme\n")
    install_hooks(p7)
    st, by = status(env, p7)
    check("old project: inferred, not recorded",
          all(by[k]["source"] == "inferred" and by[k]["action"] == "none"
              for k in ("record", "names", "hand-hooks", "stage", "line-endings"))
          and by["record"]["value"] == "git" and by["stage"]["value"] == "released",
          {k: (by[k]["source"], by[k]["value"]) for k in by})
    check("old project: the rules line in CLAUDE.md is a repair, not asked",
          by["import"]["action"] == "repair" and by["import"]["value"] == "CLAUDE.md"
          and "take the old line out" in by["import"]["detail"], by["import"])
    check("old project: not fresh, layout scanned", st["fresh"] is False
          and by["layout"]["action"] == "none", by.get("layout"))
    check("old project: status wrote no settings.md", not os.path.exists(
          os.path.join(p7, ".soul", "settings.md")))

    # 8 — .soul links into a vault-like folder: record is vault; record writes through
    vt = os.path.join(tmp, "vault", "projects", "linked", "soul")
    write(os.path.join(tmp, "vault", "vault.md"), "# vault\n")
    write(os.path.join(vt, "witness.md"), "# W\n")
    p8 = repo(tmp, "linked", {"CLAUDE.md": IMPORT})
    os.symlink(vt, os.path.join(p8, ".soul"))
    st, by = status(env, p8)
    check(".soul link: record inferred vault", by["record"]["value"] == "vault"
          and by["record"]["source"] == "inferred", by["record"])
    check(".soul link: vault-link in play and fine", by.get("vault-link", {}).get("action") == "none"
          and by["vault-link"]["value"] == "linked", by.get("vault-link"))
    r = run(env, "record", p8, "names", "none")
    check("record writes through the link", r.returncode == 0
          and os.path.islink(os.path.join(p8, ".soul"))
          and "names:" in read(os.path.join(vt, "settings.md")), r.stderr)
    # 8a — a sidecar link (vault.py link --sidecar): only .soul/ is in the vault, the record
    #      stays tracked at the root, so record is read from the root stores: git, not vault
    psc = repo(tmp, "sidecar", {"CLAUDE.md": IMPORT, "witness.md": "# W\n", "ideas.md": "# I\n"})
    write(os.path.join(psc, ".soul", "handoff.md"), "# H\n")
    r = subprocess.run([sys.executable, os.path.join(_HERE, "vault.py"), "link", psc, "--key",
                        "sidecar", "--label", "private", "--sidecar", "--vault",
                        os.path.join(tmp, "vault")], capture_output=True, text=True, env=env)
    st, by = status(env, psc)
    check("sidecar link: record inferred git from the tracked root stores",
          r.returncode == 0 and os.path.islink(os.path.join(psc, ".soul"))
          and by["record"]["value"] == "git" and by["record"]["source"] == "inferred",
          (r.stderr, by.get("record")))
    check("sidecar link: vault-link still linked", by.get("vault-link", {}).get("value")
          == "linked", by.get("vault-link"))

    p8b = repo(tmp, "brokenlink", {"README.md": "x\n"})
    os.symlink(os.path.join(tmp, "nowhere"), os.path.join(p8b, ".soul"))
    r = run(env, "record", p8b, "names", "none")
    check("a broken .soul link: record refuses, exit 2", r.returncode == 2
          and not os.path.exists(os.path.join(tmp, "nowhere")), r.stderr)
    st, by = status(env, p8b)
    check("a broken .soul link, no vault registered: vault-link stop",
          by.get("vault-link", {}).get("action") == "stop", by.get("vault-link"))

    # 9 — the rules copy: written with no question, nothing goes into CLAUDE.md; a recorded
    #     leave holds; what only the owner can settle is said, never repaired over
    p9 = repo(tmp, "nocopy", {"CLAUDE.md": "# My project\n"})
    st, by = status(env, p9)
    check("CLAUDE.md, no rules copy: a repair, no question",
          by["import"]["action"] == "repair" and st["rounds"] == []
          and "Write the rules copy" in by["import"]["detail"], (by["import"], st["rounds"]))
    rules_copy(p9)
    st, by = status(env, p9)
    check("the copy is there: none, and CLAUDE.md untouched", by["import"]["action"] == "none"
          and by["import"]["value"] == RULES_COPY
          and read(os.path.join(p9, "CLAUDE.md")) == "# My project\n", by["import"])
    check("a project holding only Soul's rules copy is not fresh", st["fresh"] is False)
    full = read(os.path.join(p9, RULES_COPY))
    write(os.path.join(p9, RULES_COPY), re.sub(r"version \S+,", "version 0.1.0,", full, count=1))
    _, by = status(env, p9)
    check("an older copy: a repair", by["import"]["action"] == "repair"
          and "version 0.1.0" in by["import"]["detail"], by["import"])
    write(os.path.join(p9, RULES_COPY), re.sub(r"version \S+,", "version 999.0.0,", full, count=1))
    _, by = status(env, p9)
    check("a newer copy: none", by["import"]["action"] == "none"
          and not by["import"].get("notice"), by["import"])
    write(os.path.join(p9, RULES_COPY), full + "mine\n")
    _, by = status(env, p9)
    text9 = run(env, "status", p9).stdout
    check("a copy changed by hand: not a repair; said under its own heading",
          by["import"]["action"] == "none" and by["import"].get("notice") is True
          and "For you to settle\n  rules: .claude/rules/soul.md was changed by hand" in text9,
          (by["import"], text9))
    p9b = repo(tmp, "foreigncopy", {RULES_COPY: "# Soul, our music app\n"})
    st, by = status(env, p9b)
    check("a fresh project with its own soul.md: still fresh, told to rename it",
          st["fresh"] is True and by["import"].get("notice") is True
          and by["import"]["action"] == "none"
          and "cannot put its rules there. Rename it" in by["import"]["detail"], by["import"])
    p9c = set_up(tmp, "linkedcopy")
    os.replace(os.path.join(p9c, RULES_COPY), os.path.join(tmp, "linked-soul.md"))
    os.symlink(os.path.join(tmp, "linked-soul.md"), os.path.join(p9c, RULES_COPY))
    _, by = status(env, p9c)
    text9 = run(env, "status", p9c).stdout
    check("a linked copy: said, and the screen does not end 'nothing to do'",
          by["import"].get("notice") is True and "through a link" in by["import"]["detail"]
          and "nothing to do" not in text9, (by["import"], text9))
    for name, text in (("leave-plain", "# My project\n"), ("leave-oldline", IMPORT)):
        p = repo(tmp, name, {"CLAUDE.md": text})
        run(env, "record", p, "import", "leave")
        _, by = status(env, p)
        check("recorded leave ({}): import none".format(name), by["import"]["action"] == "none"
              and by["import"]["source"] == "recorded", by["import"])
    p9d = repo(tmp, "sourcerepo", {
        "CLAUDE.md": "@operations/CLAUDE.md\n", "operations/CLAUDE.md": "# contract\n",
        "SYSTEM-VERSION.md": "x\n", ".claude-plugin/plugin.json": '{"name": "soul-system"}\n'})
    _, by = status(env, p9d)
    check("the Soul System's own repo: none, no copy", by["import"]["action"] == "none"
          and by["import"]["value"] == "source-repo", by["import"])

    # 10 — the Mind loads through Soul's rules copy, never a line Soul adds to the user's
    #      files (ADR 0002, 2026-12-15): no copy → `write`; an old Mind line → `migrate`
    p10 = repo(tmp, "mind", {".soul/witness.md": "# W\n", ".soul/mind.md": "# Mind\n"})
    st, by = status(env, p10)
    check("a Mind and no rules copy: repair by `rules-copy.py write`, no line to add",
          by.get("mind", {}).get("action") == "repair" and by["mind"]["value"] == ".soul/mind.md"
          and "`rules-copy.py write`; skill: import" in by["mind"]["detail"]
          and "@" not in by["mind"]["detail"], by.get("mind"))
    rules_copy(p10)
    st, by = status(env, p10)
    check("... the copy written: item omitted, and the copy imports the Mind", "mind" not in by
          and read(os.path.join(p10, RULES_COPY)).endswith("\n@../../.soul/mind.md\n"),
          by.get("mind"))
    write(os.path.join(p10, "CLAUDE.md"), "# P\n@.soul/mind.md\n")
    st, by = status(env, p10)
    check("an old Mind line: repair naming its file, by `rules-copy.py migrate`",
          by.get("mind", {}).get("action") == "repair" and by["mind"]["value"] == "CLAUDE.md"
          and "`rules-copy.py migrate`; skill: import" in by["mind"]["detail"]
          and "add `@" not in by["mind"]["detail"], by.get("mind"))
    r = rules_copy(p10, "migrate")
    st, by = status(env, p10)
    check("... migrate moves it: item omitted, the line out, the copy imports the Mind",
          r.returncode == 0 and "mind" not in by and read(os.path.join(p10, "CLAUDE.md"))
          == "# P\n" and read(os.path.join(p10, RULES_COPY)).endswith("@../../.soul/mind.md\n"),
          (r.stdout, r.stderr, by.get("mind")))
    p10b = repo(tmp, "mind2", {".claude/CLAUDE.md": IMPORT + "@../mind.md\n", "mind.md": "# M\n"})
    st, by = status(env, p10b)
    check("an old Mind line in .claude/, relative to it: found beside the old rules line",
          by.get("mind", {}).get("value") == ".claude/CLAUDE.md"
          and "rules-copy.py migrate" in by["mind"]["detail"], by.get("mind"))
    p10c = repo(tmp, "mind3", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n",
                               ".soul/mind.md": "# Mind\n"})
    st, by = status(env, p10c)
    check("a Mind beside the old rules line alone: the `import` repair's copy brings it, so "
          "no item of its own", "mind" not in by and by["import"]["action"] == "repair", by)
    # `migrate` is offered only where it runs; elsewhere the old Mind line is the user's
    # own, and a Mind nothing loads is said, with the line to add.
    leave = {".soul/settings.md": "import: leave 2026-12-01\n"}
    edited = {RULES_COPY: "<!-- Soul System rules, version 3.9.1, sha256 {}. x -->\nmine\n"
              .format("0" * 64)}
    for name, files, says in (
            ("import: leave", dict(leave, **{"CLAUDE.md": "@.soul/mind.md\n"}),
             "is loaded by your own line in CLAUDE.md; Soul leaves that line alone"),
            ("an edited copy", dict(edited, **{"CLAUDE.md": "@.soul/mind.md\n"}),
             "is loaded by your own line in CLAUDE.md; Soul leaves that line alone"),
            ("a line with other words on it", {"CLAUDE.md": "Notes: @.soul/mind.md\n"},
             "is loaded by your own line in CLAUDE.md; Soul leaves that line alone"),
            ("import: leave and no line", leave,
             "you chose to leave it out), so nothing loads the project's Mind, .soul/mind.md. To "
             "load it, add the line `@.soul/mind.md` to CLAUDE.md yourself."),
            ("an edited copy and no line", edited,
             "it was changed by hand), so nothing loads the project's Mind, .soul/mind.md. To "
             "load it, add the line `@.soul/mind.md` to CLAUDE.md yourself.")):
        p = repo(tmp, "mind-" + re.sub(r"\W+", "-", name), dict(files, **{
            ".soul/witness.md": "# W\n", ".soul/mind.md": "# Mind\n"}))
        st, by = status(env, p)
        it = by.get("mind", {})
        check("a Mind, {}: a notice, no repair".format(name), it.get("notice") is True
              and it.get("action") == "none" and says in it.get("detail", ""), it)
    p = repo(tmp, "mind-leave-root", dict(leave, **{".soul/witness.md": "# W\n",
                                                    "mind.md": "# Mind\n"}))
    st, by = status(env, p)
    check("... a root mind.md: the line to add is `@mind.md`",
          "add the line `@mind.md` to CLAUDE.md" in by.get("mind", {}).get("detail", ""),
          by.get("mind"))

    # 11 — line endings: rule committed, CRLF working copy only → repair
    p11 = repo(tmp, "eol", {".gitattributes": RULES, "a.txt": "one\ntwo\n"})
    write(os.path.join(p11, "a.txt"), b"one\r\ntwo\r\n", mode="wb")
    st, by = status(env, p11)
    check("rule present, CRLF working copy: repair with eol.py fix",
          by["line-endings"]["action"] == "repair" and "eol.py fix" in by["line-endings"]["detail"],
          by["line-endings"])

    # 12 — an existing store outside root/.soul: ask with the path in the question
    p12 = repo(tmp, "docsstore", {"CLAUDE.md": IMPORT, "docs/ideas.md": "# I\n"})
    st, by = status(env, p12)
    es = by.get("existing-store", {})
    check("docs/ideas.md: existing-store asks, path in the wording",
          es.get("action") == "ask"
          and es["question"]["text"] == "docs/ideas.md looks like this project's record. Use it?",
          es)

    # 13 — a vault holds this project's record and nothing links: re-link offered first
    envv = dict(env, XDG_CONFIG_HOME=os.path.join(tmp, "config-v"))
    vroot = os.path.join(tmp, "vault2")
    write(os.path.join(vroot, "vault.md"), "# vault\n")
    write(os.path.join(vroot, "projects", "clone", "soul", "witness.md"), "# W\n")
    write(os.path.join(tmp, "config-v", "soul", "vault"), vroot + "\n")
    p13 = repo(tmp, "clone", {"README.md": "x\n"})
    st, by = status(envv, p13)
    check("vault holds it, nothing links: vault-link asks in the first round",
          by.get("vault-link", {}).get("action") == "ask" and st["rounds"][0] == ["vault-link"],
          (by.get("vault-link"), st["rounds"]))
    check("a vault named: the record question offers it",
          "In a private vault" in [o["label"] for o in by["record"]["question"]["options"]],
          by["record"]["question"])

    # 14 — the public wording (rendered directly: status itself never calls gh here)
    spec = importlib.util.spec_from_file_location("init_status", _TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    q = mod.render_question("record", public="yes", vault=None)
    qn = mod.render_question("record", public="no", vault=None)
    check("public repo: the git option's one text warns, nothing recommended; a private "
          "repo recommends git",
          q["options"][0]["description"] == qn["options"][0]["description"]
          and "if the repo is public, or becomes public, so is the log"
          in q["options"][0]["description"]
          and q["recommended"] is None and qn["recommended"] == 0, (q, qn))
    q = mod.render_question("names", public="yes")
    check("public repo: names question says so",
          q["text"].endswith(" This repo is public — a name committed here is public."), q)
    check("public repo: names recommends nothing", q["recommended"] is None, q)

    # 15 — record never makes two copies: the vault holds it, nothing links → refuse
    r = run(envv, "record", p13, "names", "none")
    check("vault holds the record, nothing links: record refuses, exit 2, no .soul",
          r.returncode == 2 and "link the vault record first" in r.stderr
          and not os.path.lexists(os.path.join(p13, ".soul")), (r.returncode, r.stderr))

    # 16 — the old rules line is a repair whether or not its path still works, and the
    #      detail says which; somebody else's operations/CLAUDE.md is no business of ours
    p16 = repo(tmp, "deadimport", {
        "CLAUDE.md": "@/nonexistent/plugins/cache/m/soul-system/3.4.0/operations/CLAUDE.md\n"})
    st, by = status(env, p16)
    check("old line, dead path: repair naming the path", by["import"]["action"] == "repair"
          and "CLAUDE.md has an old line for Soul's rules that points at "
              "/nonexistent/plugins/cache/m/soul-system/3.4.0/operations/CLAUDE.md, which does not "
              "exist" in by["import"]["detail"] and "migrate" in by["import"]["detail"]
          and "still loads" not in by["import"]["detail"], by["import"])
    rules_copy(p16)
    st, by = status(env, p16)
    check("... still a repair once the copy is there: the line is to be taken out",
          by["import"]["action"] == "repair" and by["import"]["value"] == "CLAUDE.md",
          by["import"])
    p16c = repo(tmp, "ownops", {"CLAUDE.md": "@operations/CLAUDE.md\n",
                                "operations/CLAUDE.md": "# Ops rules\n"})
    rules_copy(p16c)
    st, by = status(env, p16c)
    check("the project's own operations/CLAUDE.md: not Soul's line", by["import"]["action"]
          == "none" and by["import"]["value"] == RULES_COPY, by["import"])
    home = os.path.join(tmp, "home")
    write(os.path.join(home, "soulroot", "operations", "CLAUDE.md"), "# contract\n")
    write(os.path.join(home, "soulroot", ".claude-plugin", "plugin.json"),
          '{"name": "soul-system"}\n')
    p16b = repo(tmp, "tildeimport", {"CLAUDE.md": "@~/soulroot/operations/CLAUDE.md\n"})
    st, by = status(dict(env, HOME=home), p16b)
    check("old line, live ~ path: a repair too", by["import"]["action"] == "repair",
          by["import"])

    # 17 — the stage is read from every instruction file; a **Phase:** block is named
    p17 = repo(tmp, "stagedot", {".claude/CLAUDE.md": IMPORT,
                                 "CLAUDE.md": "**Stage: prototype** (owner)\n"})
    st, by = status(env, p17)
    check("import in .claude/, stage in root CLAUDE.md: found",
          by["stage"]["action"] == "none" and by["stage"]["value"] == "prototype", by["stage"])
    p17b = repo(tmp, "stagecodex", {"AGENTS.md": "<!-- soul -->\n\n**Stage: pre-release**\n"})
    st, by = status(env, p17b)
    check("stage in AGENTS.md: found", by["stage"]["action"] == "none"
          and by["stage"]["value"] == "pre-release", by["stage"])
    p17c = repo(tmp, "phase", {"CLAUDE.md": IMPORT + "\n**Phase: beta — no compat**\n"})
    st, by = status(env, p17c)
    check("a hand-written **Phase:** line: stage asks and says so",
          by["stage"]["action"] == "ask" and "a hand-written **Phase:** block exists — show "
          "it before asking" in by["stage"]["detail"], by["stage"])

    # 17b — a block with the test rules from before 4.0.0 is pointed out, never repaired; one
    # whose owner took the line out, a hand-written one, and the current text are left alone
    old = {"prototype": "Make it easy to run and skip the polish: no tests beyond what makes it "
                        "run, no error handling beyond that, no abstractions.",
           "pre-release": "Build fast, with tests.",
           "released": "Every change ships with tests and a changelog line; a change to a public "
                       "surface also ships with upgrade instructions."}
    end = "The contract's rules and the completion gate apply unchanged.\n"
    skill = read(os.path.join(_ROOT, "skills", "soul-stage", "SKILL.md"))
    for stage, rule in old.items():
        head = "# App\n\n**Stage: {}** (owner, 2026-08-26)\n- Rules:\n".format(stage)
        preset = skill.split("\n### {}\n".format(stage), 1)[1].split("\n\n", 1)[0]
        for name, text, want in (
                ("old", head + "  - " + rule + "\n  - Other.\n" + end, True),
                ("wrapped", head + "  - " + rule.replace(" with ", " with\n    ") + "\n  - Other.\n"
                 + end, True),
                ("taken out", head + "  - Other.\n" + end + "\n- " + rule + "\n- Mine.\n", False),
                ("hand-written", head + "  - " + rule + "\n  - Other.\n", False),
                ("current", head + preset + "\n" + end, False),
                ("current, old rule quoted above and an old block below", "# App\n\n- " + rule
                 + "\n- Mine.\n\n" + head + preset + "\n" + end + "\n- " + rule + "\n- x\n" + end,
                 False)):
            pn = repo(tmp, "oldstage-{}-{}".format(stage, re.sub(r"\W", "", name)), {"CLAUDE.md": text})
            before = read(os.path.join(pn, "CLAUDE.md"))
            st, by = status(env, pn)
            check("stage text, {} {}: {}".format(stage, name, "pointed out" if want else "quiet"),
                  bool(by["stage"].get("notice")) == want and by["stage"]["action"] == "none"
                  and by["stage"]["value"] == stage
                  and ("/soul-stage " + stage in by["stage"]["detail"]) == want
                  and read(os.path.join(pn, "CLAUDE.md")) == before, by["stage"])

    # 18 — extras with one member is a yes/no question (the scan, asked back by --ask)
    r = run(envl, "status", p2, "--json", "--ask", "history-scan")
    st = json.loads(r.stdout)
    by = {i["key"]: i for i in st["items"]}
    q = by["extras"]["question"]
    check("one extras member: single-choice yes/no, members kept",
          q["text"].startswith("Set this up? Scan git history for leaked secrets now (")
          and [o["value"] for o in q["options"]] == ["yes", "no"]
          and q["options"][0]["description"]
          == mod.QUESTIONS["extras"]["members"]["history-scan"]["description"]
          and q["options"][1]["description"] == "not asked again; /soul-init revisit to change"
          and q["multi"] is False and q["recommended"] is None
          and by["extras"]["members"] == ["history-scan"], q)

    # 19 — visibility is a fact, never a question (v3.13.0, SOUL-I092): unknown stays
    #      unknown and is not asked; a recorded answer is still read; --ask public is
    #      ignored with the usual warning
    st, by = status(env, p1)
    pub = by["public"]
    check("unknown visibility: public is not asked, has no question, and is in no round",
          pub["action"] == "none" and pub["value"] is None and pub["question"] is None
          and "public" not in sum(st["rounds"], [])
          and "public" not in mod.QUESTIONS and "public" not in mod.FORCEABLE,
          (pub, st["rounds"]))
    p19 = repo(tmp, "pubrec", {"README.md": "x\n"})
    r19 = run(env, "record", p19, "public", "no")
    st, by = status(env, p19)
    check("recorded public: still accepted, none, from the record, not asked",
          r19.returncode == 0 and by["public"]["action"] == "none"
          and by["public"]["source"] == "recorded" and by["public"]["value"] == "no"
          and ["public"] not in st["rounds"], by["public"])
    r = run(env, "status", p19, "--ask", "public")
    check("--ask public: ignored with the warning", r.returncode == 0
          and "--ask ignores public" in r.stderr, r.stderr)
    r = run(env, "revisit", p19, "public")
    check("revisit public forgets it", r.returncode == 0 and "removed: public:" in r.stdout,
          r.stdout)

    # 20 — a recorded record answer never hides the real state
    p20 = repo(tmp, "reclocal", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n"})
    write(os.path.join(p20, ".soul", "settings.md"), "record:        local        2026-10-26\n")
    st, by = status(env, p20)
    check("recorded local, record tracked: repair (untrack)",
          by["record"]["action"] == "repair" and "git rm --cached" in by["record"]["detail"],
          by["record"])
    p20b = repo(tmp, "recgit", {"CLAUDE.md": IMPORT, "README.md": "x\n"})
    write(os.path.join(p20b, ".soul", "witness.md"), "# W\n")
    write(os.path.join(p20b, ".soul", "settings.md"), "record:        git          2026-10-26\n")
    st, by = status(env, p20b)
    check("recorded git, record untracked and not ignored: repair (commit it)",
          by["record"]["action"] == "repair"
          and "recorded git, but the record is not committed" in by["record"]["detail"],
          by["record"])
    write(os.path.join(p20b, ".soul", "settings.md"), "record:        local        2026-10-26\n")
    st, by = status(env, p20b)
    check("recorded local, record neither tracked nor ignored: repair naming it",
          by["record"]["action"] == "repair" and "one `git add -A`" in by["record"]["detail"],
          by["record"])
    write(os.path.join(p20b, ".gitignore"), ".soul/\n")
    st, by = status(env, p20b)
    check("recorded local, record ignored: agree, none", by["record"]["action"] == "none"
          and by["record"]["source"] == "recorded", by["record"])
    write(os.path.join(p20b, ".soul", "settings.md"), "record:        git          2026-10-26\n")
    st, by = status(env, p20b)
    check("recorded git, record ignored: repair", by["record"]["action"] == "repair",
          by["record"])

    # 21 — an existing store outside git's index, or outside git
    p21 = repo(tmp, "untracked-store", {"CLAUDE.md": IMPORT})
    write(os.path.join(p21, "docs", "ideas.md"), "# I\n")
    write(os.path.join(p21, "node_modules", "x", "witness.md"), "# no\n")
    st, by = status(env, p21)
    check("untracked docs/ideas.md: existing-store asks",
          by.get("existing-store", {}).get("action") == "ask"
          and by["existing-store"]["detail"].endswith(": docs/ideas.md."),
          by.get("existing-store"))
    p21b = os.path.join(tmp, "nogit-store")
    write(os.path.join(p21b, "CLAUDE.md"), IMPORT)
    write(os.path.join(p21b, "docs", "ideas.md"), "# I\n")
    st, by = status(env, p21b)
    check("not a git repo, docs/ideas.md: existing-store asks",
          by.get("existing-store", {}).get("action") == "ask", by.get("existing-store"))

    # 22 — a broken .soul link with no usable vault stops; with the vault holding it, repair
    envm = dict(env, XDG_CONFIG_HOME=os.path.join(tmp, "config-m"))
    write(os.path.join(tmp, "config-m", "soul", "vault"), os.path.join(tmp, "no-vault") + "\n")
    st, by = status(envm, p8b)
    check("broken link, registered vault missing: stop",
          by.get("vault-link", {}).get("action") == "stop"
          and "which is missing — clone the vault there" in by["vault-link"]["detail"],
          by.get("vault-link"))
    write(os.path.join(vroot, "projects", "blink", "soul", "witness.md"), "# W\n")
    p22 = repo(tmp, "blink", {"README.md": "x\n"})
    os.symlink(os.path.join(tmp, "old-vault", "projects", "blink", "soul"),
               os.path.join(p22, ".soul"))
    st, by = status(envv, p22)
    check("broken link, vault present and holding the key: repair",
          by.get("vault-link", {}).get("action") == "repair", by.get("vault-link"))

    # 23 — status --ask forces a question back; revisit says how
    r = run(envl, "status", p2, "--json", "--ask", "record", "--ask", "names")
    try:
        st = json.loads(r.stdout)
        by = {i["key"]: i for i in st["items"]}
    except ValueError:
        st, by = {"rounds": []}, {}
    check("status --ask record --ask names: both asked though inferred",
          by.get("record", {}).get("action") == "ask" and by["record"]["question"]
          and by.get("names", {}).get("action") == "ask"
          and any("record" in rnd and "names" in rnd for rnd in st["rounds"]),
          (r.stderr, st.get("rounds")))
    r = run(envl, "status", p2, "--ask", "mind")
    check("status --ask with a key that cannot be forced: warned, not fatal",
          r.returncode == 0 and "--ask ignores mind" in r.stderr, r.stderr)
    r = run(env, "revisit", p2)
    check("revisit names the --ask route",
          "inferred answers stay; run status --ask <key> to be asked anyway" in r.stdout,
          r.stdout)

    # 24 — a Soul hook whose guard path is gone: repair
    p24 = repo(tmp, "deadhook", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n"})
    for h in ("pre-commit", "commit-msg", "pre-push"):
        path = os.path.join(p24, ".git", "hooks", h)
        write(path, HOOK.format(h).replace("exit 0\n",
                                           'guard="/gone/hooks/secret-guard.py"\nexit 0\n'))
        os.chmod(path, 0o755)
    st, by = status(env, p24)
    check("Soul hooks with a dead guard path: repair",
          by["hand-hooks"]["action"] == "repair"
          and "point at a missing plugin path" in by["hand-hooks"]["detail"]
          and "pre-commit, commit-msg, pre-push" in by["hand-hooks"]["detail"], by["hand-hooks"])

    # 25 — the record in a vault: line endings check the vault repo too
    v3 = repo(tmp, "vault3", {"vault.md": "# v\n", "projects/lv/soul/witness.md": "# W\n"})
    p25 = repo(tmp, "lv", {"CLAUDE.md": IMPORT, ".gitattributes": RULES})
    os.symlink(os.path.join(v3, "projects", "lv", "soul"), os.path.join(p25, ".soul"))
    st, by = status(env, p25)
    le = by.get("line-endings", {})
    check("vault without the rule: line-endings asks, naming the vault",
          le.get("action") == "ask" and le.get("detail", "").endswith("Needs it: vault."), le)
    p25b = repo(tmp, "lv2", {"CLAUDE.md": IMPORT})
    os.symlink(os.path.join(v3, "projects", "lv", "soul"), os.path.join(p25b, ".soul"))
    st, by = status(env, p25b)
    check("neither has the rule: line-endings names both",
          by["line-endings"]["detail"].endswith("Needs it: both."), by["line-endings"])

    # 26 — details cite the skill's section names, never step numbers
    stale = [(k, i["detail"]) for p in (p1, p13, p8b) for k, i in status(envv, p)[1].items()
             if "skill step" in i["detail"]]
    check("no detail cites 'skill step N'", not stale, stale)

    # 27 — one wording, two files: the stage descriptions match skills/soul-stage
    stage_md = read(os.path.join(_ROOT, "skills", "soul-stage", "SKILL.md"))
    missing = [o["description"] for o in mod.QUESTIONS["stage"]["options"]
               if o["value"] != "not-now" and o["description"] not in stage_md]
    check("stage descriptions appear verbatim in skills/soul-stage/SKILL.md", not missing,
          missing)

    # 28 — scoped-check fixes: the vault link comes alone; record takes only known
    #      values; --ask forces only choices, and a forced record still asks visibility
    st, by = status(envv, p13)
    check("vault holds it, nothing links: the re-link is the only round",
          st["rounds"] == [["vault-link"]], st["rounds"])
    p28 = repo(tmp, "values", {"README.md": "x\n"})
    r = run(env, "record", p28, "history-scan", "no")
    check("record history-scan no: stored as declined",
          r.returncode == 0 and "declined" in read(os.path.join(p28, ".soul", "settings.md")),
          r.stdout + r.stderr)
    r = run(env, "record", p28, "stage", "beta")
    check("record an unknown value: exit 2, nothing stored", r.returncode == 2
          and "beta" not in read(os.path.join(p28, ".soul", "settings.md")), r.stderr)
    r = run(env, "record", p28, "vault-link", "not-now")
    check("record vault-link not-now: refused (it stays a pending question)",
          r.returncode == 2, r.stderr)
    r = run(envl, "status", p2, "--json", "--ask", "import", "--ask", "layout")
    st = json.loads(r.stdout) if r.returncode == 0 else {"items": []}
    by = {i["key"]: i for i in st["items"]}
    check("--ask import/layout: warned and ignored, never an import question",
          r.returncode == 0 and "--ask ignores import, layout" in r.stderr
          and by.get("import", {}).get("action") == "none", (r.stderr, by.get("import")))
    r = run(envl, "status", p2, "--json", "--ask", "record")
    st = json.loads(r.stdout) if r.returncode == 0 else {"items": [], "rounds": []}
    by = {i["key"]: i for i in st["items"]}
    check("--ask record with unknown visibility: record asked as a picker, public not asked",
          by.get("public", {}).get("action") == "none" and ["record"] in st["rounds"]
          and "public" not in sum(st["rounds"], []),
          (by.get("public"), st.get("rounds")))

    # 29 — found in the live trial: an answer recorded this run, not yet carried out,
    #      is a repair (step 4 does it), never the same question again
    p29 = repo(tmp, "addlater", {"CLAUDE.md": "# notes\n", "README.md": "x\n"})
    run(env, "record", p29, "import", "add")
    st, by = status(env, p29)
    check("recorded import add, no copy yet: repair, not asked again",
          by["import"]["action"] == "repair" and ["import"] not in st["rounds"],
          (by["import"], st["rounds"]))

    # 30 — a fresh clone the completion gate wrote .soul/events.jsonl into: the re-link is
    #      asked, not a TWO COPIES stop (v3.6.3); anything more in .soul/ still stops
    write(os.path.join(vroot, "projects", "clone2", "soul", "witness.md"), "# W\n")
    p30 = repo(tmp, "clone2", {"README.md": "x\n"})
    write(os.path.join(p30, ".soul", "events.jsonl"), '{"event": "x"}\n')
    st, by = status(envv, p30)
    check("gate log only in .soul/, vault holds the record: vault-link asks, alone",
          by.get("vault-link", {}).get("action") == "ask" and st["rounds"] == [["vault-link"]],
          (by.get("vault-link"), st["rounds"]))
    write(os.path.join(p30, ".soul", "handoff.md"), "# H\n")
    st, by = status(envv, p30)
    check("gate log plus handoff.md: vault-link stops on TWO COPIES",
          by.get("vault-link", {}).get("action") == "stop"
          and by["vault-link"]["value"] == "two-copies", by.get("vault-link"))

    # 31 — the sidecar offer (v3.6.3): the record is tracked at the root, the private .soul/
    #      is only on this disk, and this machine's vault holds no record for the project →
    #      asked alone; any one condition off → not asked; a recorded keep is final
    def sidecar_repo(name, commit=True):
        p = repo(tmp, name, {"CLAUDE.md": IMPORT, "witness.md": "# W\n", "ideas.md": "# I\n",
                             ".gitignore": ".soul/\n"}, commit=commit)
        write(os.path.join(p, ".soul", "handoff.md"), "# H\n")
        return p

    def sidecar_asked(env_, p):
        st_, by_ = status(env_, p)
        return by_.get("sidecar", {}).get("action") == "ask", st_, by_

    p31 = sidecar_repo("sc")
    asked, st, by = sidecar_asked(envv, p31)
    q = (by.get("sidecar") or {}).get("question") or {}
    check("sidecar fits: asked in a round of its own", asked and ["sidecar"] in st["rounds"]
          and q.get("group") == "single" and q.get("multi") is False, (by.get("sidecar"),
                                                                      st["rounds"]))
    check("sidecar question: no option recommended", "recommended" in q
          and q["recommended"] is None, q)
    check("sidecar question: fixed wording",
          q.get("text") == "This project's record is committed here, but its .soul/ folder "
          "(handoff, private-names list) is only on this disk. Move .soul/ into your vault?"
          and [(o["value"], o["label"], o["description"]) for o in q.get("options", [])] == [
              ("move", "Move it to the vault", "copies .soul/ into your private vault, checks "
               "every file, and leaves a link here; the record files at the root stay "
               "committed"),
              ("keep", "Keep it here", "nothing changes and this is not asked again "
               "(`/soul-init revisit sidecar` asks again)")], q)
    asked, _, _ = sidecar_asked(env, p31)
    check("sidecar: not asked when this machine names no vault", not asked)
    p31o = repo(tmp, "sc-open", {"CLAUDE.md": IMPORT, "witness.md": "# W\n", "ideas.md": "# I\n"})
    write(os.path.join(p31o, ".soul", "handoff.md"), "# H\n")  # tracked root, .soul/ not ignored
    asked, _, byo = sidecar_asked(envv, p31o)
    check("sidecar: not offered while the record question is open (no opposite answers)",
          not asked and byo.get("record", {}).get("action") in ("ask", "repair"),
          (byo.get("record"), byo.get("sidecar")))
    # the two further cases the replay's round-2 reviewers raised (2026-10-27)
    p31f = sidecar_repo("sc-force")
    r = run(envv, "status", p31f, "--json", "--ask", "record")
    byf = {i["key"]: i for i in json.loads(r.stdout)["items"]} if r.stdout.strip() else {}
    check("sidecar: not offered beside a forced record question (--ask record)",
          byf.get("record", {}).get("action") == "ask" and not byf.get("sidecar"),
          (byf.get("record"), byf.get("sidecar"), r.stderr[-300:]))
    p31l = sidecar_repo("sc-local")
    run(envv, "record", p31l, "record", "local")
    asked, _, byl = sidecar_asked(envv, p31l)
    check("sidecar: not offered while a recorded `record: local` needs its repair",
          not asked and byl.get("record", {}).get("action") == "repair",
          (byl.get("record"), byl.get("sidecar")))
    p31b = sidecar_repo("sc-link")
    shutil.rmtree(os.path.join(p31b, ".soul"))
    write(os.path.join(tmp, "sc-elsewhere", "handoff.md"), "# H\n")
    os.symlink(os.path.join(tmp, "sc-elsewhere"), os.path.join(p31b, ".soul"))
    asked, _, by = sidecar_asked(envv, p31b)
    check("sidecar: not asked when .soul is a link", not asked, by.get("sidecar"))
    p31c = sidecar_repo("sc-untracked", commit=False)
    asked, _, by = sidecar_asked(envv, p31c)
    check("sidecar: not asked when the root stores are untracked", not asked, by.get("sidecar"))
    p31d = sidecar_repo("sc-store")
    write(os.path.join(p31d, ".soul", "mind.md"), "# M\n")
    asked, _, by = sidecar_asked(envv, p31d)
    check("sidecar: not asked when .soul/ holds a record store", not asked, by.get("sidecar"))
    p31e = sidecar_repo("sc-tracked")
    write(os.path.join(p31e, ".soul", "notes.md"), "n\n")
    git(p31e, "add", "-f", ".soul/notes.md")
    git(p31e, "commit", "-qm", "notes")
    asked, _, by = sidecar_asked(envv, p31e)
    check("sidecar: not asked when .soul/ has a tracked file", not asked, by.get("sidecar"))
    p31f = sidecar_repo("sc-held")
    write(os.path.join(vroot, "projects", "sc-held", "soul", "handoff.md"), "# H\n")
    asked, _, by = sidecar_asked(envv, p31f)
    check("sidecar: not asked when the vault already holds a record for it", not asked,
          by.get("sidecar"))
    p31g = sidecar_repo("sc-nothing-private")
    os.remove(os.path.join(p31g, ".soul", "handoff.md"))
    write(os.path.join(p31g, ".soul", "events.jsonl"), '{"event": "x"}\n')
    write(os.path.join(p31g, ".soul", "settings.md"), "names:         none         2026-10-27\n")
    asked, _, by = sidecar_asked(envv, p31g)
    check("sidecar: not asked when .soul/ holds only events.jsonl and settings.md", not asked,
          by.get("sidecar"))
    write(os.path.join(p31g, ".soul", "private-names.txt"), "Acme\n")
    asked, _, by = sidecar_asked(envv, p31g)
    check("sidecar: asked when .soul/ holds private-names.txt (no handoff.md)", asked,
          by.get("sidecar"))
    r = run(envv, "record", p31, "sidecar", "move")
    asked, _, by = sidecar_asked(envv, p31)
    check("sidecar: a recorded move while .soul/ is still a real folder asks again",
          r.returncode == 0 and asked, (r.stderr, by.get("sidecar")))
    r = run(envv, "record", p31, "sidecar", "keep")
    asked, st, by = sidecar_asked(envv, p31)
    check("sidecar: a recorded keep is final — none, from the record", r.returncode == 0
          and not asked and by.get("sidecar", {}).get("action") == "none"
          and by["sidecar"]["source"] == "recorded" and ["sidecar"] not in st["rounds"],
          (r.stderr, by.get("sidecar")))
    r = run(envv, "record", p31, "sidecar", "maybe")
    check("sidecar: an unknown value is refused, naming move, keep", r.returncode == 2
          and "move, keep" in r.stderr, r.stderr)
    run(envv, "revisit", p31, "sidecar")
    asked, _, by = sidecar_asked(envv, p31)
    check("sidecar: revisit asks again", asked, by.get("sidecar"))

    # 32 — wiring kept in the gitignored CLAUDE.local.md is found: the import, the stage,
    #      and the Mind repair names that file (mining pass 3, SOUL-234)
    p32 = repo(tmp, "localmd", {"CLAUDE.local.md": IMPORT + "@.soul/mind.md\n\n"
                                "**Stage: pre-release** (owner)\n",
                                ".soul/witness.md": "# W\n", ".soul/mind.md": "# M\n",
                                ".gitignore": "CLAUDE.local.md\n"})
    st, by = status(env, p32)
    check("CLAUDE.local.md holds the old rules line: the repair names that file",
          by["import"]["action"] == "repair" and by["import"]["value"] == "CLAUDE.local.md",
          by["import"])
    check("CLAUDE.local.md holds the stage: found",
          by["stage"]["action"] == "none" and by["stage"]["value"] == "pre-release", by["stage"])
    check("the old Mind line there: the repair names that file",
          by.get("mind", {}).get("action") == "repair"
          and by["mind"]["value"] == "CLAUDE.local.md", by.get("mind"))
    write(os.path.join(p32, "CLAUDE.md"), "# Public notes\n")
    r = rules_copy(p32, "migrate")
    st, by = status(env, p32)
    check("... migrate takes both old lines out of it, the Stage line kept, CLAUDE.md "
          "untouched, and the copy imports the Mind",
          r.returncode == 0 and by["import"]["action"] == "none" and "mind" not in by
          and read(os.path.join(p32, "CLAUDE.local.md")) == "\n**Stage: pre-release** (owner)\n"
          and read(os.path.join(p32, "CLAUDE.md")) == "# Public notes\n"
          and read(os.path.join(p32, RULES_COPY)).endswith("@../../.soul/mind.md\n"),
          (r.stderr, by.get("mind")))
    p32b = repo(tmp, "localmind", {"CLAUDE.local.md": "@gone/mind.md\n", "CLAUDE.md": "# P\n",
                                   ".soul/witness.md": "# W\n", ".soul/mind.md": "# M\n"})
    _, by = status(env, p32b)
    r = rules_copy(p32b)
    _, after = status(env, p32b)
    check("a Mind import that is not Soul's (another path): no move, the copy written, "
          "the line left alone", by.get("mind", {}).get("value") == ".soul/mind.md"
          and "rules-copy.py write" in by["mind"]["detail"] and r.returncode == 0
          and "mind" not in after and read(os.path.join(p32b, "CLAUDE.local.md"))
          == "@gone/mind.md\n", (by.get("mind"), after.get("mind")))

    # 33 — `triaged <sha>`: every hit read, none real
    p33 = repo(tmp, "triaged", {"README.md": "x\n"})
    head33 = git(p33, "rev-parse", "--short=12", "HEAD").stdout.strip()
    r = run(env, "record", p33, "history-scan", "triaged", head33)
    st, by = status(envl, p33)
    check("record history-scan triaged <sha>: stored", r.returncode == 0
          and "history-scan:  triaged " + head33 in read(os.path.join(p33, ".soul", "settings.md")),
          r.stdout + r.stderr)
    check("triaged: not asked again, says hits checked, none real",
          by["history-scan"]["action"] == "none"
          and by["history-scan"]["detail"] == "Scanned at {}: hits checked, none real."
          .format(head33), by["history-scan"])
    r = run(env, "record", p33, "history-scan", "triaged")
    check("triaged with no sha: refused", r.returncode == 2 and "triaged <sha>" in r.stderr,
          r.stderr)

    # 34 — hand hooks: the skill's template is all Soul lines; a hook merged by hand keeps
    #      its other lines (only guard= is rewritten); an old pre-push in an LFS repo is
    #      rewritten so hand pushes upload LFS objects (mining pass 3, SOUL-234)
    skill = read(os.path.join(_ROOT, "skills", "soul-init", "SKILL.md"))
    tpl = skill.split("**`hand-hooks`**", 1)[1].split("```sh\n", 1)[1].split("\n```", 1)[0]
    old = ('#!/bin/sh\n# Soul System secret check (<hook>), installed by /soul-init '
           '(operations/secret-guard.md).\nguard="<root>/hooks/secret-guard.py"\n'
           'if [ ! -f "$guard" ] || ! command -v python3 >/dev/null 2>&1; then\n'
           '  echo "Soul secret check NOT running — plugin path missing; re-run /soul-init '
           'to repair the hook" >&2\n  exit 0\nfi\npython3 "$guard" --hand-hook <hook> "$@"\n'
           'rc=$?\n[ "$rc" -eq 3 ] && exit 1\n[ "$rc" -ne 0 ] && echo "Soul secret guard '
           'failed (exit $rc) — this git <hook> was NOT checked" >&2\nexit 0\n')
    left = {n: mod.hand_hook_extras(t.replace("<root>", _ROOT).replace("<hook>", "pre-push"))
            for n, t in (("current", tpl), ("v2.10.0", old))}
    check("every template version (the skill's current one too) is all Soul lines",
          left == {"current": [], "v2.10.0": []}, left)

    def hooks34(name, text_for, files=None):
        p = repo(tmp, name, dict({"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n"},
                                 **(files or {})))
        for h in ("pre-commit", "commit-msg", "pre-push"):
            path = os.path.join(p, ".git", "hooks", h)
            write(path, text_for(h))
            os.chmod(path, 0o755)
        return p
    p34 = hooks34("tplhooks", lambda h: tpl.replace("<root>", _ROOT).replace("<hook>", h))
    st, by = status(env, p34)
    check("the skill's template, live root: none", by["hand-hooks"]["action"] == "none",
          by["hand-hooks"])
    merged = lambda h: old.replace("<root>", "/gone").replace("<hook>", h).replace(
        "\nexit 0\n", '\ngit lfs pre-push "$@" < "$in"\nexit 0\n') if h == "pre-push" else \
        old.replace("<root>", "/gone").replace("<hook>", h)
    p34b = hooks34("mergedhooks", merged)
    st, by = status(env, p34b)
    d = by["hand-hooks"]["detail"]
    check("a hand-merged pre-push with a dead path: rewrite only its guard= line",
          by["hand-hooks"]["action"] == "repair"
          and "Soul hook(s) pre-push point at a missing plugin path and also hold lines merged "
              "by hand — rewrite only the guard= line" in d
          and "Soul hook(s) pre-commit, commit-msg point at a missing plugin path — rewrite "
              "them with the current root" in d, d)
    lfs_bin = os.path.join(tmp, "bin-lfs")
    os.makedirs(lfs_bin)
    os.symlink(shutil.which("git"), os.path.join(lfs_bin, "git"))
    write(os.path.join(lfs_bin, "git-lfs"), "#!/bin/sh\nexit 0\n")
    os.chmod(os.path.join(lfs_bin, "git-lfs"), 0o755)
    envlfs = dict(base, PATH=lfs_bin)
    attrs = {".gitattributes": "*.bin filter=lfs diff=lfs merge=lfs -text\n"}
    p34c = hooks34("oldlfs", lambda h: old.replace("<root>", _ROOT).replace("<hook>", h), attrs)
    st, by = status(envlfs, p34c)
    check("an old Soul pre-push in an LFS repo: repair, rewrite with the current template",
          by["hand-hooks"]["action"] == "repair"
          and "does not run `git lfs pre-push`" in by["hand-hooks"]["detail"], by["hand-hooks"])
    st, by = status(env, p34c)
    check("...but not where git-lfs is not installed", by["hand-hooks"]["action"] == "none",
          by["hand-hooks"])
    p34d = hooks34("newlfs", lambda h: tpl.replace("<root>", _ROOT).replace("<hook>", h), attrs)
    st, by = status(envlfs, p34d)
    check("the current template in an LFS repo: none", by["hand-hooks"]["action"] == "none",
          by["hand-hooks"])

    # 34b — the template under Windows git (Git for Windows' shell) cannot reach the WSL
    #       guard: it says the push is NOT checked and does not send the owner to
    #       /soul-init, which cannot repair it (MODEL-LIB, 2026-11-10). uname is a stub.
    def hand_run(uname):
        stub = os.path.join(tmp, "bin-uname-" + uname[:5])
        write(os.path.join(stub, "uname"), "#!/bin/sh\necho {}\n".format(uname))
        os.chmod(os.path.join(stub, "uname"), 0o755)
        hk = os.path.join(stub, "pre-push")
        write(hk, tpl.replace("<root>", "/gone").replace("<hook>", "pre-push"))
        return subprocess.run(["sh", hk, "origin", "x"], input="", capture_output=True,
                              text=True, env=dict(base, PATH=stub + os.pathsep + "/usr/bin:/bin"))
    rw, rl = hand_run("MINGW64_NT-10.0-19045"), hand_run("Linux")
    check("34b: under Windows git the hand pre-push says NOT checked, no /soul-init advice; "
          "under Linux the repair advice stays", rw.returncode == 0
          and "Windows git cannot run the WSL guard — this git pre-push is NOT checked"
          in rw.stderr and "/soul-init" not in rw.stderr and rl.returncode == 0
          and "re-run /soul-init" in rl.stderr and "Windows" not in rl.stderr,
          rw.stderr + rl.stderr)

    # 35 — upkeep (SOUL-A032): asked once, default on; the hook reads the same line.
    #      Unanswered, it is on — the question is how to turn it off, so no answer must
    #      never read as off (the owner's choice of default, A032 open question 3).
    p35 = repo(tmp, "upkeep", {"README.md": "x\n"})
    st, by = status(env, p35)
    q = by["upkeep"]["question"]
    check("upkeep: unanswered is asked, on recommended, fixed wording",
          by["upkeep"]["action"] == "ask" and q["recommended"] == 0
          and [o["value"] for o in q["options"]] == ["on", "off"]
          and q["text"] == "Should the Soul keep its notes up to date on its own?"
          and "until then it is on" in by["upkeep"]["detail"], by["upkeep"])
    r = run(env, "record", p35, "upkeep", "sometimes")
    check("upkeep: a value other than on/off is refused, nothing written",
          r.returncode == 2 and "upkeep takes one of: on, off" in r.stderr
          and not os.path.exists(os.path.join(p35, ".soul", "settings.md")), r.stderr)
    r = run(env, "record", p35, "upkeep", "off")
    st, by = status(env, p35)
    check("upkeep: recorded off is set, not asked again",
          r.returncode == 0 and by["upkeep"]["action"] == "none"
          and by["upkeep"]["value"] == "off" and "upkeep" not in sum(st["rounds"], []),
          (r.stderr, by["upkeep"]))
    spec = importlib.util.spec_from_file_location(
        "soul_upkeep_hook", os.path.join(_ROOT, "hooks", "upkeep.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    check("upkeep: the hook reads the line `record` wrote", hook.upkeep_answer(p35) == "off",
          read(os.path.join(p35, ".soul", "settings.md")))
    st = json.loads(run(env, "status", p35, "--json", "--ask", "upkeep").stdout)
    asked = {i["key"]: i["action"] for i in st["items"]}
    check("upkeep: --ask upkeep puts the question back (/soul-init revisit upkeep)",
          asked.get("upkeep") == "ask", asked)
    # The tool and the hook read a hand-written value the same way: `OFF` is off in both;
    # `no` is not understood — asked again here, and the hook stays on (it blocks).
    write(os.path.join(p35, ".soul", "settings.md"), "upkeep:        OFF          2026-11-12\n")
    st, by = status(env, p35)
    check("upkeep: a hand-written OFF reads as off in the tool and the hook",
          by["upkeep"]["action"] == "none" and by["upkeep"]["value"] == "off"
          and hook.upkeep_answer(p35) == "off", (by["upkeep"], hook.upkeep_answer(p35)))
    write(os.path.join(p35, ".soul", "settings.md"), "upkeep:        no           2026-11-12\n")
    st, by = status(env, p35)
    check("upkeep: a hand-written `no` is not understood — asked again, and not off",
          by["upkeep"]["action"] == "ask" and "not understood" in by["upkeep"]["detail"]
          and hook.upkeep_answer(p35) != "off", (by["upkeep"], hook.upkeep_answer(p35)))

    # 35b — plan (v3.16.0, SOUL-I101): recorded by /soul-handoff or by hand, never asked.
    #       No line: /soul-handoff offers a plan.md once. `off`: no plan, no offer. Any
    #       other text: where the plan lives outside Soul (a path or a link).
    p35b = repo(tmp, "plan-line", {"README.md": "x\n"})
    st, by = status(env, p35b)
    plan_lines = [ln["key"] for ln in (st.get("plan") or {}).get("lines", [])]
    check("plan: unset is no item, no question, no plan line (/soul-init never asks it)",
          "plan" not in by and "plan" not in sum(st["rounds"], [])
          and "plan" not in plan_lines, (by.get("plan"), st["rounds"], plan_lines))
    answers = os.path.join(p35b, ".soul", "settings.md")
    r = run(env, "record", p35b, "plan", "   ")
    check("plan: an empty value is refused, nothing written",
          r.returncode == 2 and "non-empty" in r.stderr and not os.path.exists(answers),
          (r.returncode, r.stderr))
    run(env, "record", p35b, "upkeep", "on")
    r = run(env, "record", p35b, "plan", "off")
    st, by = status(env, p35b)
    check("plan: recorded off is shown as set, dated today, and not asked",
          r.returncode == 0 and by.get("plan", {}).get("action") == "none"
          and by["plan"]["value"] == "off" and by["plan"]["date"] == TODAY
          and "plan" not in sum(st["rounds"], []), (r.stderr, by.get("plan")))
    text = run(env, "status", p35b).stdout
    # v3.19.0 (PL23): the setting is labelled so it cannot be read as the setup plan
    # ("The plan") on the same screen; the JSON key stays `plan`.
    check("plan: the text status lists it under All set as the plan.md setting",
          re.search(r"^  plan\.md setting: off  " + TODAY + "$", text, re.M) is not None
          and not re.search(r"^  plan: ", text, re.M), text)
    r = run(env, "record", p35b, "plan", " docs/ROADMAP.md ")
    st, by = status(env, p35b)
    saved = read(answers)
    check("plan: a path replaces off, stripped, one plan line, the upkeep line kept",
          r.returncode == 0 and by.get("plan", {}).get("value") == "docs/ROADMAP.md"
          and saved.count("\nplan:") == 1 and "upkeep:" in saved
          and "kept outside Soul" in by["plan"]["detail"], (saved, by.get("plan")))
    url = "https://tracker.example.org/board/7?view=roadmap"
    r = run(env, "record", p35b, "plan", url)
    st, by = status(env, p35b)
    check("plan: a link is recorded whole and read back whole",
          r.returncode == 0 and by.get("plan", {}).get("value") == url,
          (r.stderr, by.get("plan")))
    # v3.19.0 (Q36): a recorded path that is not there is reported (the plan was moved
    # or renamed); a link is never checked.
    check("plan: a link is never checked, so never missing",
          by.get("plan", {}).get("missing") is False, by.get("plan"))
    run(env, "record", p35b, "plan", "docs/ROADMAP.md")
    st, by = status(env, p35b)
    text = run(env, "status", p35b).stdout
    check("plan: a missing path is flagged in the JSON and on the status screen",
          by.get("plan", {}).get("missing") is True
          and "docs/ROADMAP.md is not there" in by["plan"]["detail"]
          and re.search(r"^  plan\.md setting: docs/ROADMAP\.md  " + TODAY
                        + r"  \(not found\)$", text, re.M) is not None,
          (by.get("plan"), text))
    write(os.path.join(p35b, "docs", "ROADMAP.md"), "# Roadmap\n")
    st, by = status(env, p35b)
    check("plan: the path once there is not missing",
          by.get("plan", {}).get("missing") is False
          and "is not there" not in by["plan"]["detail"], by.get("plan"))

    # v3.19.0 (PL23): `--ask plan` says who asks it, not "asked only when the files
    # call for it".
    r = run(env, "status", p35b, "--ask", "plan")
    check("plan: --ask plan says /soul-init never asks it and who does",
          r.returncode == 0 and r.stderr.strip() == (
              "init-status: --ask plan: /soul-init never asks the plan.md setting; "
              "/soul-handoff offers a plan.md when no `plan:` line is recorded "
              "(`revisit plan` forgets the line)")
          and "--ask ignores" not in r.stderr, r.stderr)
    r = run(env, "status", p35b, "--ask", "plan", "--ask", "mind")
    check("plan: --ask plan beside a key that cannot be forced: both said, one line each",
          r.stderr.count("\n") == 2 and "--ask ignores mind " in r.stderr
          and "--ask ignores plan" not in r.stderr, r.stderr)

    # v3.19.0 (PL22): bare revisit forgets /soul-init's answers, never the plan.md
    # setting (not an init question: forgetting it would silently re-arm the handoff's
    # offer); `revisit plan` forgets it on purpose.
    r = run(env, "revisit", p35b)
    saved = read(answers)
    check("plan: bare revisit keeps the plan line and says so",
          r.returncode == 0 and "\nplan:" in saved and "\nupkeep:" not in saved
          and "kept: plan:" in r.stdout and "revisit plan" in r.stdout
          and "removed: upkeep:" in r.stdout, (r.stdout, saved))
    r = run(env, "revisit", p35b)
    check("plan: bare revisit with only the plan line removes nothing",
          r.returncode == 0 and "nothing removed" in r.stdout and "\nplan:" in read(answers),
          r.stdout)
    r = run(env, "revisit", p35b, "plan")
    check("plan: revisit plan forgets it",
          r.returncode == 0 and "removed: plan:" in r.stdout
          and "plan:" not in read(answers), (r.stdout, read(answers)))
    write(answers, "plan:          OFF          2026-12-01\n")
    st, by = status(env, p35b)
    check("plan: a hand-written OFF reads as off, not as a place named OFF",
          by.get("plan", {}).get("value") == "off" and "kept outside" not in
          by["plan"]["detail"], by.get("plan"))

    # 35c — lead (v3.21.0, SOUL-I107): /soul-init's skill asks it once in a repo inside
    #       another Soul project; status never asks it, records and shows it like plan.
    st, by = status(env, p35b)
    check("lead: unset is no item and no question",
          "lead" not in by and "lead" not in sum(st["rounds"], [])
          and "lead" not in [ln["key"] for ln in (st.get("plan") or {}).get("lines", [])],
          (by.get("lead"), st["rounds"]))
    r = run(env, "record", p35b, "lead", "../umbrella")
    st, by = status(env, p35b)
    text = run(env, "status", p35b).stdout
    check("lead: a path not there is recorded, flagged missing, shown as the lead repo",
          r.returncode == 0 and re.search(r"(?m)^lead: +\.\./umbrella +" + TODAY + "$",
                                          read(answers))
          and by.get("lead", {}).get("action") == "none"
          and by["lead"]["value"] == "../umbrella" and by["lead"]["missing"] is True
          and "../umbrella is not there" in by["lead"]["detail"]
          and re.search(r"^  lead repo: \.\./umbrella  " + TODAY + r"  \(not found\)$",
                        text, re.M) is not None, (r.stderr, by.get("lead"), text))
    os.makedirs(os.path.join(os.path.dirname(p35b), "umbrella"))
    st, by = status(env, p35b)
    check("lead: the path once there is not missing, and the detail names the lead",
          by.get("lead", {}).get("missing") is False
          and "kept by the lead repo ../umbrella" in by["lead"]["detail"], by.get("lead"))
    os.makedirs(env["HOME"], exist_ok=True)
    r = run(env, "record", p35b, "lead", "~")
    st, by = status(env, p35b)
    check("lead: `~` is the home folder, as for plan:",
          r.returncode == 0 and by.get("lead", {}).get("value") == "~"
          and by["lead"]["missing"] is False, by.get("lead"))
    r = run(env, "record", p35b, "lead", "OFF")
    st, by = status(env, p35b)
    check("lead: off is recorded lower-case and read as no lead",
          r.returncode == 0 and re.search(r"(?m)^lead: +off +" + TODAY + "$", read(answers))
          and by.get("lead", {}).get("value") == "off"
          and by["lead"]["missing"] is False and "keeps its own" in by["lead"]["detail"],
          (read(answers), by.get("lead")))
    r = run(env, "status", p35b, "--ask", "lead")
    check("lead: --ask lead says /soul-init asks it itself, not 'when the files call'",
          r.returncode == 0 and "--ask lead: the lead question is asked by /soul-init "
          "itself" in r.stderr and "--ask ignores" not in r.stderr, r.stderr)
    r = run(env, "revisit", p35b, "lead")
    check("lead: revisit lead forgets it and names the next /soul-init, not --ask",
          "removed: lead:" in r.stdout and "lead:" not in read(answers)
          and "asked again at the next /soul-init" in r.stdout and "--ask" not in r.stdout,
          r.stdout)
    run(env, "record", p35b, "lead", "off")
    r = run(env, "revisit", p35b)
    check("lead: a bare revisit forgets it, like any /soul-init answer",
          "removed: lead:" in r.stdout and "lead:" not in read(answers), r.stdout)

    plan_checks(tmp, env, envl, envv, vroot, mod)
    settings_file(tmp, env)
    guard_answer(tmp, env)
    notes_only(tmp, env)
    shutil.rmtree(tmp, ignore_errors=True)
    print("\n{} failure(s)".format(len(FAILS)) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


def load(rel):
    spec = importlib.util.spec_from_file_location(
        "soul_" + re.sub(r"\W", "_", rel), os.path.join(_ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def names_in(project):
    """Which of the two settings file names are there."""
    return [n for n in ("settings.md", "init.md")
            if os.path.lexists(os.path.join(project, ".soul", n))]


def listed(project):
    return git(project, "status", "--porcelain", "-uall").stdout


def guard_answer(tmp, env):
    """48 — `guard: off` turns the secret guard off in one project (2026-12-14): never a
    question of the setup's own, asked only by `/soul-init revisit guard`. What the hook does
    with it: hooks/test_secret_guard.py."""
    tmp = os.path.join(tmp, "guard")
    os.makedirs(tmp)
    path = os.path.join(".soul", "settings.md")

    def shown(p):
        text = run(env, "status", p).stdout
        return [ln.strip() for ln in text.splitlines() if ln.startswith("  secret guard:")]
    p = repo(tmp, "fresh", {"README.md": "x\n"})
    st, by = status(env, p)
    check("48 guard: never asked by the setup; on, and said to be the default",
          "guard" not in sum(st["rounds"], []) and st["plan"]
          and "guard" not in [ln["key"] for ln in st["plan"]["lines"]]
          and by["guard"]["action"] == "none" and by["guard"]["value"] == "on"
          and shown(p) == ["secret guard: on  (the default)"], (by.get("guard"), shown(p)))
    st = json.loads(run(env, "status", p, "--json", "--ask", "guard").stdout)
    q = next(i for i in st["items"] if i["key"] == "guard")["question"]
    check("48 guard: --ask guard asks it alone, on recommended",
          ["guard"] in st["rounds"] and q and q["recommended"] == 0
          and [o["value"] for o in q["options"]] == ["on", "off"], (st["rounds"], q))
    for bad in ("offf", "OFF", "no"):
        r = run(env, "record", p, "guard", bad)
        check("48 guard: `record guard {}` is refused".format(bad), r.returncode == 2
              and "guard takes one of: on, off" in r.stderr and not names_in(p), r)
    r = run(env, "record", p, "guard", "off")
    _, by = status(env, p)
    check("48 guard: recorded off is shown with its date", r.returncode == 0
          and by["guard"]["value"] == "off" and by["guard"]["action"] == "none"
          and shown(p) == ["secret guard: off  " + by["guard"]["date"]], (r, shown(p)))
    run(env, "record", p, "upkeep", "off")
    r = run(env, "revisit", p)
    left = read(os.path.join(p, path))
    check("48 guard: a bare revisit keeps the line and says how to forget it",
          "guard:" in left and "upkeep:" not in left and "kept: guard:" in r.stdout
          and "`revisit guard` forgets it" in r.stdout, (r.stdout, left))
    r = run(env, "revisit", p, "guard")
    check("48 guard: revisit guard forgets it, and the guard is on again",
          "removed: guard:" in r.stdout and status(env, p)[1]["guard"]["value"] == "on", r)

    # What is written by hand and means nothing is said, and the guard stays on.
    write(os.path.join(p, path), "guard: offf\n")
    _, by = status(env, p)
    check("48 guard: a typo is for the owner to settle, and the guard is on",
          by["guard"].get("notice") is True and by["guard"]["value"] is None
          and "'offf' is not understood" in by["guard"]["detail"]
          and "stays on" in by["guard"]["detail"], by["guard"])
    st = json.loads(run(env, "status", p, "--json", "--ask", "guard").stdout)
    it = next(i for i in st["items"] if i["key"] == "guard")
    check("48 guard: --ask guard then asks it and drops the notice",
          it["action"] == "ask" and not it.get("notice"), it)

    # Where the guard goes by another folder's answer, status says what it goes by.
    top = repo(tmp, "top", {"CLAUDE.md": IMPORT, "witness.md": "# W\n", ".gitignore": ".soul/\n"})
    sub = os.path.join(top, "sub")
    write(os.path.join(sub, path), "guard: off 2026-12-01\n")
    write(os.path.join(sub, "witness.md"), "# W\n")
    _, by = status(env, sub)
    check("48 guard: off in a folder whose repo goes by its top folder: no effect, said",
          by["guard"].get("notice") is True and "has no effect" in by["guard"]["detail"],
          by["guard"])
    wt = os.path.join(tmp, "wt")
    git(top, "worktree", "add", "-q", wt)
    write(os.path.join(top, path), "guard: off 2026-12-01\n")
    _, by = status(env, wt)
    check("48 guard: a worktree shows its main checkout's answer",
          by["guard"]["value"] == "off" and "main checkout" in by["guard"]["detail"], by["guard"])
    run(env, "revisit", p, "guard")
    st = json.loads(run(env, "status", p, "--json", "--codex").stdout)
    check("48 guard: not shown as on under Codex, where it is an opt-in",
          not [i for i in st["items"] if i["key"] == "guard" and i["value"] == "on"], st["items"])


NOTE = "# Witness log \u2014 proj \u00b7 IDs PROJ-001\n\nID: PROJ-001\nWHEN: 2026-12-01\nWHAT: it broke.\n"


def a_session(tmp, p, cwd=None):
    """One whole session in `p`, run the way the host runs it: every command hooks.json
    holds, and the Codex adapter, with an event on stdin that each of them answers in a
    project using Soul. Returns the names of those that said something; "armed" when git's
    hooks path was set."""
    cwd = cwd or p
    base = tempfile.mkdtemp(dir=tmp)
    cursor = os.path.join(p, ".soul", "handoff.md")
    envfile, log = os.path.join(base, "env.sh"), os.path.join(base, "t.jsonl")
    write(envfile, "")

    def reply(tokens, path):
        return {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "The fix is done."},
            {"type": "tool_use", "name": "Write", "input": {"file_path": path, "content": "x"}}],
            "usage": {"input_tokens": 2, "cache_creation_input_tokens": 1000,
                      "cache_read_input_tokens": tokens, "output_tokens": 300}}}
    ask = {"type": "user", "message": {"role": "user", "content": "go on"}}
    write(log, "".join(json.dumps(r) + "\n" for r in (
        ask, reply(54000, cursor), ask, reply(300000, os.path.join(p, "calc.py")))))
    env = dict(_GIT_ENV, HOME=os.path.join(tmp, "home"), TMPDIR=base, XDG_CACHE_HOME=base,
               XDG_CONFIG_HOME=os.path.join(tmp, "config"), CLAUDE_PLUGIN_ROOT=_ROOT,
               CLAUDE_PLUGIN_DATA=os.path.join(base, "data"), PLUGIN_DATA=os.path.join(
                   base, "data"), CLAUDE_ENV_FILE=envfile, CLAUDE_PROJECT_DIR=cwd)
    event = {"cwd": cwd, "session_id": "s", "transcript_path": log, "turn_id": "t",
             "tool_use_id": "u", "tool_name": "Bash", "tool_input": {"command": "git push --tags"},
             "stop_hook_active": False, "last_assistant_message": "The fix is done."}
    commands = [(name, h["command"]) for name, groups in json.loads(read(os.path.join(
        _ROOT, "hooks", "hooks.json")))["hooks"].items() for g in groups for h in g["hooks"]]
    commands += [(name, 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/codex.py"')
                 for name in ("SessionStart", "PreToolUse")]
    spoke = set()
    for name, command in commands:
        r = subprocess.run(["sh", "-c", command], capture_output=True, text=True, env=env, cwd=cwd,
                           input=json.dumps(dict(event, hook_event_name=name, source="startup")))
        if r.stdout.strip() or r.stderr.strip() or r.returncode:
            spoke.add(name + " " + command.split("/")[-1].replace('"', ""))
    if read(envfile):
        spoke.add("armed")
    return spoke


def notes_only(tmp, env):
    """49 \u2014 `mode: notes`: a project that only keeps notes (the owner, 2026-12-14). The
    record is in Soul's format and everything else of Soul's stays off, until /soul-init."""
    tmp = os.path.join(tmp, "notes")
    write(os.path.join(tmp, "home", ".keep"), "")
    vault = os.path.join(tmp, "vault")  # holds a project of this name: a line to say, if on
    write(os.path.join(vault, "vault.md"), "# V\n")
    write(os.path.join(vault, "projects", "proj", "soul", "witness.md"), "# W\n")
    write(os.path.join(vault, "projects", "proj", "project.md"), "---\nname: proj\n---\n")
    write(os.path.join(tmp, "config", "soul", "vault"), vault + "\n")
    everything = {"SessionStart vault.py session-start", "SessionStart upkeep.py --start",
                  "SessionStart brief.py session-start",
                  "SessionStart upkeep.py --compact", "PreToolUse secret-guard.py",
                  "Stop pre-completion-verify.py", "Stop upkeep.py", "SessionStart codex.py",
                  "PreToolUse codex.py", "armed"}

    def keeper(kind, settings, extra=None):
        p = repo(os.path.join(tmp, kind), "proj", dict(
            {"README.md": "x\n", ".gitignore": ".soul/\n.ai/\n"}, **(extra or {})))
        for name, text in (("settings.md", settings), ("witness.md", NOTE),
                           ("ideas.md", "# Ideas\n"), ("handoff.md", "# Handoff cursor\n")):
            write(os.path.join(p, ".soul", name), text)
        write(os.path.join(p, ".ai", "distill", "mind-held-2026-12-01.md"), "## Changes\n- one\n")
        os.makedirs(os.path.join(p, "sub"), exist_ok=True)
        return p

    for kind, text in (("no-mode", "upkeep: on\n"), ("typo", "mode: note\n"),
                       ("other-word", "mode: Notes\n")):
        p = keeper(kind, text)
        spoke = a_session(tmp, p)
        check("49 control, {}: every hook is on and the rules are written".format(kind),
              spoke == everything and os.path.isfile(os.path.join(p, RULES_COPY)),
              (everything ^ spoke, os.path.isfile(os.path.join(p, RULES_COPY))))
    p = keeper("off", "mode:          notes        2026-12-14\n")
    quiet = {}
    for where in ("", "", "sub"):
        before = tree_hash(p)
        quiet[where] = (a_session(tmp, p, os.path.join(p, where).rstrip(os.sep)),
                        tree_hash(p) == before)
        check("49 notes only, {}: every hook is silent and no file changes".format(
            where or "the project"), quiet[where] == (set(), True), quiet[where])
    wt = os.path.join(tmp, "wt", "proj")
    git(p, "worktree", "add", "-q", wt)
    before = tree_hash(wt)
    check("49 notes only, a worktree: silent by its main checkout's answer",
          a_session(tmp, wt) == set() and tree_hash(wt) == before)
    write(os.path.join(wt, "witness.md"), NOTE)
    check("49 ... with an old sign of Soul in the worktree too", a_session(tmp, wt) == set())

    # A worktree of a project that uses Soul, its record ignored and so not in the worktree.
    p = keeper("full", "upkeep: on\n")
    wt = os.path.join(tmp, "wt-full", "proj")
    git(p, "worktree", "add", "-q", wt)
    spoke = a_session(tmp, wt)
    check("49 a worktree of a Soul project is guarded and checked from its first session",
          {"armed", "Stop pre-completion-verify.py"} <= spoke, spoke)

    # Old signs of a full setup do not turn the hooks on, and status says they are there.
    p = keeper("signs", "mode: notes\n", {"CLAUDE.md": IMPORT})
    write(os.path.join(p, RULES_COPY), "<!-- Soul System rules, version 4.0.0, sha256 x -->\n")
    check("49 a rules line and a rules copy beside `mode: notes`: the hooks stay off, and "
          "session start says so", a_session(tmp, p) == {"SessionStart rules-copy.py session-start"},
          a_session(tmp, p))
    _, by = status(env, p)
    detail = by.get("mode", {}).get("detail", "")
    check("49 ... and status names both", by.get("mode", {}).get("notice") is True
          and "CLAUDE.md" in detail and RULES_COPY in detail, by.get("mode"))
    _, by = status(env, keeper("typo-status", "mode: note\n"))
    check("49 a typo: status says Soul is fully on", by.get("mode", {}).get("notice") is True
          and "'note' is not understood" in by["mode"]["detail"], by.get("mode"))

    # keep-notes: the setting before any record, ignored by git, and only where nothing of
    # Soul's is.
    p = repo(tmp, "new", {"README.md": "x\n"})
    r = run(env, "keep-notes", p)
    check("49 keep-notes: one settings line, no record file, nothing for git to list",
          r.returncode == 0 and names_in(p) == ["settings.md"]
          and "mode:          notes        " + TODAY in read(os.path.join(p, ".soul", "settings.md"))
          and git(p, "status", "--porcelain", "-uall").stdout == ""
          and "only on this computer" in r.stdout
          and "/.soul/" in read(os.path.join(p, ".git", "info", "exclude")).splitlines(), r)
    before = tree_hash(p)
    r = run(env, "keep-notes", p)
    check("49 keep-notes again: says so, changes nothing", r.returncode == 0
          and "already" in r.stdout and tree_hash(p) == before, r)
    bare = os.path.join(tmp, "no-git")
    os.makedirs(bare)
    r = run(env, "keep-notes", bare)
    check("49 keep-notes outside git: written, and says it is not a git repo",
          r.returncode == 0 and names_in(bare) == ["settings.md"] and "not a git repo" in r.stdout, r)
    sub = os.path.join(repo(tmp, "mono", {"README.md": "x\n"}), "pkg [a]")
    os.makedirs(sub)
    r = run(env, "keep-notes", sub)
    check("49 keep-notes in a subfolder of a repo: that folder only", r.returncode == 0
          and names_in(sub) == ["settings.md"]
          and git(sub, "status", "--porcelain", "-uall").stdout == "", r)

    def refused(name, p, *says):
        before = tree_hash(p)
        r = run(env, "keep-notes", p)
        check("49 keep-notes refuses: " + name, r.returncode == 2 and tree_hash(p) == before
              and all(s in r.stderr for s in says), r)
    for name, files in (("a record", {".soul/witness.md": "# W\n"}), ("ideas", {".soul/ideas.md": "x\n"}),
                        ("settings", {".soul/settings.md": "upkeep: on\n"}),
                        ("older settings", {".soul/init.md": "upkeep: on\n"}),
                        ("a root record", {"witness.md": NOTE}),
                        ("a rules line", {"CLAUDE.md": IMPORT}),
                        ("a Codex block", {"AGENTS.md": "Use $soul-system:soul-resume.\n"}),
                        ("a rules copy", {RULES_COPY: "<!-- Soul System rules, version 4 -->\n"})):
        refused("{} is there".format(name), repo(tmp, "has " + name, files), "already uses Soul",
                list(files)[0])
    top = repo(tmp, "soul-top", {".soul/witness.md": "# W\n", "sub/x": "x\n"})
    refused("the repo's top folder uses Soul", os.path.join(top, "sub"), top)
    main = keeper("main", "upkeep: on\n")
    wt = os.path.join(tmp, "wt-main", "proj")
    git(main, "worktree", "add", "-q", wt)
    refused("the main checkout uses Soul", wt, main)
    main = keeper("main-notes", "mode: notes\n")
    wt = os.path.join(tmp, "wt-main-notes", "proj")
    git(main, "worktree", "add", "-q", wt)
    refused("the main checkout keeps notes: add it there", wt, main + " already keeps notes")
    p = repo(os.path.join(tmp, "in-vault"), "proj", {"README.md": "x\n"})
    r = run(dict(env, XDG_CONFIG_HOME=os.path.join(tmp, "config")), "keep-notes", p)
    check("49 keep-notes refuses: the vault holds this project's record", r.returncode == 2
          and "your vault already holds" in r.stderr
          and not os.path.exists(os.path.join(p, ".soul")), r)
    r = subprocess.run([sys.executable, os.path.join(_ROOT, "tools", "rules-copy.py"), "write",
                        main], capture_output=True, text=True, env=env)
    check("49 rules-copy write leaves a notes-only project alone", r.returncode == 1
          and "only keeps notes" in r.stdout + r.stderr
          and not os.path.exists(os.path.join(main, RULES_COPY)), r)
    p = repo(tmp, "dangling", {"README.md": "x\n"})
    os.symlink(os.path.join(tmp, "nowhere"), os.path.join(p, ".soul"))
    refused("a broken .soul link", p, "broken link")
    refused("Soul's own repo", repo(tmp, "source", {
        "operations/CLAUDE.md": "x\n", "SYSTEM-VERSION.md": "x\n",
        ".claude-plugin/plugin.json": '{"name": "soul-system"}'}), "Soul System")
    p = repo(tmp, "tracked", {".soul/old.txt": "x\n"})
    refused("git tracks a file under .soul/", p, ".soul/old.txt")
    p = repo(tmp, "listed", {".gitignore": "!.soul/\n!.soul/*\n"})
    r = run(env, "keep-notes", p)
    check("49 keep-notes refuses: git would list the notes", r.returncode == 2
          and not os.path.exists(os.path.join(p, ".soul")) and "does not ignore" in r.stderr, r)
    # The settings file was ignored and the notes were not, so they were called private.
    p = repo(tmp, "half-ignored", {".gitignore": ".soul/settings.md\n"})
    r = run(env, "keep-notes", p)
    write(os.path.join(p, ".soul", "ideas.md"), "x\n")
    write(os.path.join(p, ".soul", "witness.md"), "x\n")
    check("49 keep-notes: git ignores the notes too, not the settings file alone",
          r.returncode == 0 and git(p, "status", "--porcelain", "-uall").stdout == "",
          git(p, "status", "--porcelain", "-uall").stdout)
    # A write that fails leaves the old settings: an emptied file would turn Soul on.
    for name, argv in (("keep-notes", ["keep-notes"]), ("record", ["record"])):
        p = repo(tmp, "full-disk-" + name, {"README.md": "x\n"})
        write(os.path.join(p, ".git", "info", "exclude"), "/.soul/\n")
        kept = None
        if name == "record":
            run(env, "keep-notes", p)
            kept = read(os.path.join(p, ".soul", "settings.md"))
        tail = ["plan", "off"] if name == "record" else []
        r = subprocess.run([sys.executable, "-B", _TOOL, *argv, p, *tail], capture_output=True,
                           text=True, env=env, preexec_fn=lambda: resource.setrlimit(
                               resource.RLIMIT_FSIZE, (0, resource.RLIM_INFINITY)))
        at = os.path.join(p, ".soul", "settings.md")
        now = read(at) if os.path.exists(at) else None
        check("49 a full disk during {}: it fails and the settings are as before".format(
            name), r.returncode != 0 and now == kept, (now, r))
    p = os.path.join(tmp, "bad-worktree")  # a corrupt worktree file, in nobody's Soul project
    write(os.path.join(p, ".git"), "gitdir: " + os.path.join(tmp, "bad-gitdir") + "\n")
    write(os.path.join(tmp, "bad-gitdir", "commondir"), "..\0/..\n")
    r = subprocess.run([sys.executable, "-B", os.path.join(_ROOT, "hooks", "pre-completion-verify.py")],
                       input=json.dumps({"cwd": p}), capture_output=True, text=True, env=env)
    check("49 a corrupt worktree file: the Stop hook stays silent", (r.returncode, r.stderr) == (0, ""), r)
    other = dict(env, GIT_TEST_ASSUME_DIFFERENT_OWNER="1")
    p = repo(tmp, "owner", {"README.md": "x\n"})
    r = run(other, "keep-notes", p)
    check("49 keep-notes refuses: git cannot say", r.returncode == 2 and "dubious" in r.stderr
          and not os.path.exists(os.path.join(p, ".soul")), r)
    r = run(env, "record", p, "mode", "notes")
    check("49 `record mode notes` is not a way round the checks", r.returncode == 2
          and not os.path.exists(os.path.join(p, ".soul")), r)
    p = repo(tmp, "ordinary-witness", {"witness.md": "The witness of this proof is n = 3.\n"})
    check("49 somebody else's witness.md is no sign of Soul",
          run(env, "keep-notes", p).returncode == 0 and a_session(tmp, p) == set())

    # /soul-init there: a first setup that already has a record.
    p = os.path.join(tmp, "new")
    write(os.path.join(p, ".soul", "witness.md"), NOTE)
    st, by = status(env, p)
    text = run(env, "status", p).stdout
    plan = st.get("plan") or {"lines": [], "text": ""}
    check("49 status: says it only keeps notes, and plans a first setup",
          by.get("mode", {}).get("value") == "notes" and by["mode"].get("notice") is True
          and "only keeps notes" in text.split("For you to settle")[-1]
          and "guard" not in by and st["fresh"] is True
          and [ln["key"] for ln in plan["lines"]][:4] == ["record", "stage", "names", "upkeep"]
          and "**Also sets up**" in plan["text"], (by.get("mode"), text))
    r = run(env, "revisit", p)
    check("49 a bare revisit keeps the `mode:` line", "mode:" in read(os.path.join(
        p, ".soul", "settings.md")), r)
    for place in ("local", "vault", "git"):
        q = os.path.join(tmp, "set-up-" + place, "proj")
        shutil.copytree(p, q)
        r = run(env, "end-notes", q, place)
        run(env, "record", q, "record", place)
        listed = git(q, "status", "--porcelain", "-uall").stdout
        check("49 end-notes, record in {}: the line is gone, every entry is kept, and git "
              "{} them".format(place, "lists" if place == "git" else "ignores"),
              r.returncode == 0 and "mode:" not in read(os.path.join(q, ".soul", "settings.md"))
              and read(os.path.join(q, ".soul", "witness.md")) == NOTE
              and (".soul/witness.md" in listed) == (place == "git"), (r, listed))
        rules_copy(q)
        spoke = a_session(tmp, q)
        check("49 ... and the hooks are on", {"armed", "PreToolUse secret-guard.py",
                                              "Stop pre-completion-verify.py"} <= spoke, spoke)
    r = run(env, "end-notes", q, "git")
    check("49 end-notes where no `mode: notes` is: says so", r.returncode == 2
          and "does not only keep notes" in r.stderr, r)


def settings_file(tmp, env):
    """47 — the saved answers live in .soul/settings.md; until 4.0.0 the file was
    .soul/init.md. Every module reads the same one, none makes a second one, and only
    /soul-init renames it."""
    tmp = os.path.join(tmp, "settings")
    os.makedirs(tmp)
    readers = {"vault.py": load("tools/vault.py"), "upkeep.py": load("hooks/upkeep.py"),
               "rules-copy.py": load("tools/rules-copy.py"), "init-status.py": load(
                   "tools/init-status.py"), "secret-guard.py": load("hooks/secret-guard.py")}
    gate = load("hooks/pre-completion-verify.py")
    read_me = "upkeep: off\nlead: ../boss\nimport: leave\nguard: off\n"
    not_me = "upkeep: on\nlead: off\nimport: add\nguard: on\n"
    for layout in ("plain", "vault link"):
        for have, files in (("settings.md", {"settings.md": read_me}),
                            ("init.md", {"init.md": read_me}),
                            ("both", {"settings.md": read_me, "init.md": not_me}),
                            ("neither", {})):
            p = os.path.join(tmp, "agree-{}-{}".format(layout[:5], have))
            os.makedirs(p)
            soul = os.path.join(p, ".soul")
            if layout == "vault link":
                real = os.path.join(tmp, "v", "projects", have, "soul")
                os.makedirs(real)
                os.symlink(real, soul)
            for n, text in dict(files, **{"witness.md": "# W\n"}).items():
                write(os.path.join(soul, n), text)
            got = {"vault.py": readers["vault.py"].lead_of(p) is not None,
                   "upkeep.py": readers["upkeep.py"].upkeep_answer(p) == "off",
                   "rules-copy.py": readers["rules-copy.py"].state(p) == "left",
                   "secret-guard.py": readers["secret-guard.py"].session_folder_off(
                       p, gate)[1] is not None,
                   "init-status.py": readers["init-status.py"].read_answers(p)[1].get(
                       "upkeep", ("",))[0] == "off"}
            check("47 {}, {}: every module reads the same answers".format(layout, have),
                  set(got.values()) == {have != "neither"}, got)

    # Writers: the file that is there, else settings.md; never a second one.
    for have in ("settings.md", "init.md", None):
        p = repo(tmp, "write-{}".format(have), {"README.md": "x\n"})
        if have:
            write(os.path.join(p, ".soul", have), "stage: not-now 2026-11-01\n")
        r = run(env, "record", p, "upkeep", "off")
        name = have or "settings.md"
        text = read(os.path.join(p, ".soul", name)) if names_in(p) == [name] else ""
        check("47 record, {} there: written to .soul/{}, and said".format(have, name),
              "upkeep:" in text and bool(have) == ("stage: not-now" in text)
              and "recorded in .soul/{}:".format(name) in r.stdout, (names_in(p), r))
        r = run(env, "revisit", p, "upkeep")
        check("47 revisit, the same file", names_in(p) == [name]
              and "upkeep:" not in read(os.path.join(p, ".soul", name)), r)

    # The old name is a repair of /soul-init's; the new one is nothing to report.
    old = repo(tmp, "old-name", {"README.md": "x\n", ".soul/witness.md": "# W\n"})
    write(os.path.join(old, ".soul", "init.md"), "stage: not-now 2026-11-01\n")
    _, by = status(env, old)
    check("47 the old name alone: a repair that names both files",
          by.get("settings", {}).get("action") == "repair"
          and ".soul/init.md" in by["settings"]["detail"]
          and ".soul/settings.md" in by["settings"]["detail"], by.get("settings"))
    check("47 ... and status renames nothing itself", names_in(old) == ["init.md"])
    os.rename(os.path.join(old, ".soul", "init.md"), os.path.join(old, ".soul", "settings.md"))
    check("47 the new name alone: nothing to report", "settings" not in status(env, old)[1])
    write(os.path.join(old, ".soul", "init.md"), "stage: released 2026-11-01\n")
    st, by = status(env, old)
    text = run(env, "status", old).stdout
    check("47 both names: for the owner to settle, and which one is read is said",
          by.get("settings", {}).get("notice") is True and by["settings"]["action"] == "none"
          and "Soul reads .soul/settings.md" in text.split("For you to settle")[-1]
          and by["stage"]["value"] == "not-now", (by.get("settings"), text))
    before = tree_hash(old)
    r = run(env, "rename-settings", old)
    check("47 both names: the rename is refused, both files as they were",
          r.returncode == 2 and "both" in r.stderr and tree_hash(old) == before, r)

    # The rename: the same bytes, no commit, and a name git was told to ignore does not
    # come back as a new file under the new name.
    odd = b"# notes \xe9\r\nupkeep: off 2026-11-01\r\nlast line, no newline"
    for where, rule in (("gitignore", ".soul/init.md"), ("gitignore", "init.md"),
                        ("exclude", ".soul/init.md"), ("exclude", "/.soul/init.*"),
                        ("soul-gitignore", "init.md")):
        p = repo(tmp, "rename-{}-{}".format(where, re.sub(r"\W", "", rule)),
                 {"README.md": "x\n", ".soul/witness.md": "# W\n",
                  **({".gitignore": rule + "\n"} if where == "gitignore" else {}),
                  **({".soul/.gitignore": rule + "\n"} if where == "soul-gitignore" else {})})
        if where == "exclude":
            write(os.path.join(p, ".git", "info", "exclude"), "# mine\n" + rule)  # no newline
        write(os.path.join(p, ".soul", "init.md"), odd, "wb")
        head = git(p, "rev-parse", "HEAD").stdout
        check("47 fixture: git lists nothing before the rename", listed(p) == "", listed(p))
        r = run(env, "rename-settings", p)
        with open(os.path.join(p, ".soul", (names_in(p) or ["init.md"])[0]), "rb") as f:
            data = f.read()
        check("47 rename, {} says {}: every byte kept, git still lists nothing, no "
              "commit".format(where, rule), r.returncode == 0 and data == odd
              and names_in(p) == ["settings.md"] and listed(p) == ""
              and git(p, "rev-parse", "HEAD").stdout == head, (r, listed(p)))
        check("47 ... and the next status has nothing left to rename",
              "settings" not in status(env, p)[1] and run(env, "rename-settings", p).returncode
              == 0)

    # The answer is git's own, so a rule that puts the new name back is found out.
    p = repo(tmp, "rename-unignored", {
        ".gitignore": ".soul/init.md\n!.soul/settings.md\n", ".soul/witness.md": "# W\n"})
    write(os.path.join(p, ".soul", "init.md"), odd, "wb")
    r = run(env, "rename-settings", p)
    check("47 rename refused when git would list the new name: nothing renamed, and why",
          r.returncode == 2 and names_in(p) == ["init.md"]
          and "does not ignore .soul/settings.md" in r.stderr, r)
    refuse = os.path.join(tmp, "bin-refuse")
    write(os.path.join(refuse, "git"), '#!/bin/sh\ncase "$*" in *check-ignore*) echo "fatal: '
          'detected dubious ownership" >&2; exit 128;; esac\nexec "{}" "$@"\n'.format(
              shutil.which("git")))
    os.chmod(os.path.join(refuse, "git"), 0o755)
    p = repo(tmp, "rename-unsure", {".gitignore": ".soul/init.md\n", "README.md": "x\n"})
    write(os.path.join(p, ".soul", "init.md"), odd, "wb")
    r = run(dict(env, PATH=refuse), "rename-settings", p)
    check("47 rename refused when git cannot say what it ignores",
          r.returncode == 2 and names_in(p) == ["init.md"] and "dubious" in r.stderr, r)

    # Tracked by git: an ordinary change for the owner's commit, and status says so.
    p = repo(tmp, "rename-tracked", {".soul/init.md": "upkeep: on\n", ".soul/witness.md": "#\n"})
    detail = status(env, p)[1].get("settings", {}).get("detail", "")
    r = run(env, "rename-settings", p)
    check("47 rename, tracked: status says it is a change to commit; nothing is committed",
          "tracked by git" in detail and r.returncode == 0
          and listed(p).split() == ["D", ".soul/init.md", "??", ".soul/settings.md"],
          (detail, listed(p), r))
    p = repo(tmp, "rename-allow-list", {
        ".gitignore": ".soul/*\n!.soul/init.md\n", ".soul/init.md": "upkeep: on\n"})
    r = run(env, "rename-settings", p)
    check("47 rename, tracked by an allow-list that lacks the new name: said, with the line "
          "that keeps it shared", r.returncode == 0
          and "add `!.soul/settings.md` to .gitignore" in r.stdout, r)
    p = repo(tmp, "no-git", {".soul/init.md": "upkeep: on\n"}, commit=False)
    shutil.rmtree(os.path.join(p, ".git"))
    r = run(env, "rename-settings", p)
    check("47 rename outside git", r.returncode == 0 and names_in(p) == ["settings.md"], r)
    r = run(env, "rename-settings", repo(tmp, "nothing", {"README.md": "x\n"}))
    check("47 no settings file: nothing to rename, said", r.returncode == 0
          and "nothing to rename" in r.stdout, r)

    # Through a vault link the file is the vault's; the link and the project stay as they are.
    v = repo(tmp, "vault", {"vault.md": "# V\n", "projects/p/soul/init.md": "upkeep: off\n",
                            "projects/p/soul/witness.md": "# W\n"})
    p = repo(tmp, "linked", {"README.md": "x\n"})
    write(os.path.join(p, ".git", "info", "exclude"), ".soul\n")
    os.symlink(os.path.join(v, "projects", "p", "soul"), os.path.join(p, ".soul"))
    r = run(env, "rename-settings", p)
    check("47 rename through a vault link: the vault's file, the link kept, the project clean",
          r.returncode == 0 and os.path.islink(os.path.join(p, ".soul"))
          and listed(p) == "" and listed(v).split() == [
              "D", "projects/p/soul/init.md", "??", "projects/p/soul/settings.md"],
          (r, listed(p), listed(v)))

    # A worktree shares the exclude file with its main checkout; its own file is renamed.
    p = repo(tmp, "wt-main", {"README.md": "x\n", ".gitignore": ".soul/init.md\n",
                              ".soul/witness.md": "# W\n"})
    w = os.path.join(tmp, "wt")
    git(p, "worktree", "add", "-q", w)
    for d in (p, w):
        write(os.path.join(d, ".soul", "init.md"), "upkeep: off\n")
    r = run(env, "rename-settings", w)
    check("47 rename in a worktree: its own file, ignored there; the main checkout's is left",
          r.returncode == 0 and names_in(w) == ["settings.md"] and listed(w) == ""
          and names_in(p) == ["init.md"] and listed(p) == "", (r, listed(w)))

    # A clone whose .gitignore names the old file, set up for the first time.
    p = repo(tmp, "clone", {".gitignore": ".soul/init.md\n", ".soul/witness.md": "# W\n"})
    run(env, "record", p, "upkeep", "on")
    check("47 a new settings file where git ignores the old name: not listed either",
          names_in(p) == ["settings.md"] and listed(p) == "", listed(p))


def plan_of(env, project, *extra):
    """(status JSON, its plan or {}, the run) for `status --json` with extra args."""
    r = run(env, "status", project, "--json", *extra)
    try:
        st = json.loads(r.stdout)
    except ValueError:
        st = {"items": [], "rounds": [], "_err": r.stderr}
    return st, st.get("plan") or {}, r


def lines_of(plan):
    return {ln["key"]: ln for ln in plan.get("lines", [])}


def go_keys(plan):
    return [k for k, _ in plan.get("go", [])]


def also_fixes(plan):
    """The plan text's "Also fixes" line ("Also sets up" on a fresh project) with its
    wrapped continuation, flattened."""
    out, on = [], False
    for ln in plan.get("text", "").splitlines():
        if ln.startswith(("**Also fixes** \u2014", "**Also sets up** \u2014")):
            on = True
        elif on and not ln.startswith("  "):
            break
        if on:
            out.append(ln)
    return " ".join(" ".join(out).split())


def tree_hash(root):
    """Every file under root (the .git folder included), path and bytes."""
    h = hashlib.sha256()
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(dirpath, f)
            h.update(os.path.relpath(p, root).encode() + b"\0")
            if os.path.islink(p) and not os.path.exists(p):
                h.update(os.readlink(p).encode() + b"\0")
                continue
            with open(p, "rb") as fh:
                h.update(fh.read() + b"\0")
    return h.hexdigest()


def plan_checks(tmp, env, envl, envv, vroot, mod):
    """v3.13.0 (SOUL-I092): one plan with defaults and one dialog, instead of the rounds."""
    home = env["HOME"]
    meanings = {
        "record": "Soul's log of this project's decisions and ideas.",
        "stage": "How careful to be about breaking things.",
        "names": "Names that must never be committed (clients, employers, people).",
        "upkeep": "Soul's handoff note and project notes, kept current.",
        "line-endings": "Windows and Linux tools end lines differently, so files can show as "
                        "changed when they are not.",
        "hand-hooks": "Checks commits you make outside Claude for secrets.",
        "history-scan": "Looks through past commits for leaked secrets, once."}

    # 36 — a fresh project, no remote: a plan, no public question, the record waits
    pf = repo(tmp, "plan-fresh", {"README.md": "x\n"})
    st, plan, _ = plan_of(envl, pf)
    lines = lines_of(plan)
    screen = plan.get("screen", [])
    rq = next((q for q in screen if q.get("key") == "record"), {})
    nq = screen[-1] if screen else {}
    check("36 fresh: a plan; the dialog is the record question then the next step, and no "
          "public question anywhere",
          bool(plan) and [q.get("key") for q in screen] == ["record", "next"]
          and "public" not in sum(st["rounds"], []), (st["rounds"], screen))
    check("36 fresh: the record waits, recommends nothing, offers three options, is not in go",
          lines.get("record", {}).get("waits") is True and "recommended" in rq
          and rq["recommended"] is None
          and [o["value"] for o in rq.get("options", [])] == ["git", "vault", "local"]
          and "record" not in go_keys(plan), (lines.get("record"), rq, plan.get("go")))
    check("36 fresh: every line in order, each with its fixed meaning",
          [k for k in lines if k != "repairs"] == list(meanings)
          and all(lines[k]["meaning"] == m for k, m in meanings.items()),
          plan.get("lines"))
    # The plan box is small (init-status.py, WIDTH), so the text carries a short phrase for
    # each thing; the full meaning is on the line and in the explanation.
    shorts = {"Record": "Soul's log of decisions and ideas",
              "Stage": "how careful to be about breaking things",
              "Private names": "names that must never be committed",
              "Upkeep": "handoff note and project notes, kept current",
              "Line endings": "Windows and Linux end lines differently",
              "Not set up": "hand-commit hooks, history scan"}
    check("36 fresh: the text says what each line is, under a bold name",
          all("**{}** \u2014 {}".format(n, ph) in plan.get("text", "").splitlines()
              for n, ph in shorts.items()), plan.get("text"))
    check("36 fresh: the chosen setting is marked, on an arrow line under its name",
          "  \u2192 `you choose`, in the question with this plan" in plan.get("text", "")
          and "  \u2192 `Not now`: nothing written; treated as released"
          in plan.get("text", "").splitlines(), plan.get("text"))
    check("36 fresh: the next-step question, word for word, the plan in the first preview",
          nq.get("text") == "Here is the rest of the setup I'd make. Nothing is written until "
                            "you say go. What next?"
          and [(o["value"], o["label"], o["description"]) for o in nq.get("options", [])] == [
              ("use", "Use default setup", "Writes the setup shown in the plan."),
              ("modify", "Modify setup", "Opens stage, private names, upkeep and the safety "
                                         "checks, then shows the plan again."),
              ("explain", "Explain a line", "What every line means, with its choices; then this "
                                            "plan again."),
              ("not-now", "Not now", "Nothing is written. Run /soul-init again when you are "
                                     "ready.")]
          and nq["options"][0].get("preview") == plan.get("text")
          and nq.get("multi") is False and plan.get("modified") is False, nq)
    check("36 fresh: change rounds are today's pickers for stage, names, upkeep, extras",
          plan.get("change_rounds") == [["stage", "names", "upkeep"], ["extras"]],
          plan.get("change_rounds"))
    cur = re.search(r"Current: \*\*([^*]+)\*\*",
                    read(os.path.join(_ROOT, "SYSTEM-VERSION.md"))).group(1)
    check("36 fresh: more points at the page, at this release's tag, and at the local copy",
          plan.get("more") == {
              "url": "https://github.com/WyrdLab/Soul-System/blob/v{}/docs/"
                     "setup-choices.md".format(cur),
              "path": os.path.join(_ROOT, "docs", "setup-choices.md")}, plan.get("more"))

    # 37 — the vault: offered whether or not one is registered; the default differs
    pv = repo(tmp, "plan-vaulted", {"README.md": "x\n"})
    _, plan_n, _ = plan_of(env, pv)
    _, plan_v, _ = plan_of(envv, pv)
    opts = lambda pl: [o["value"] for q in pl.get("screen", []) if q.get("key") == "record"
                       for o in q["options"]]
    check("37 the vault option is offered with and without a registered vault",
          "vault" in opts(plan_n) and "vault" in opts(plan_v), (opts(plan_n), opts(plan_v)))
    check("37 vault_default: ~/soul-vault (new) with none registered; the registered one "
          "otherwise; nothing made",
          plan_n.get("vault_default") == {"path": os.path.join(home, "soul-vault"),
                                           "exists": False, "registered": False}
          and plan_v.get("vault_default") == {"path": vroot, "exists": True,
                                              "registered": True}
          and not os.path.exists(os.path.join(home, "soul-vault")),
          (plan_n.get("vault_default"), plan_v.get("vault_default")))
    which = lambda pl: [(o["value"], o["description"]) for o in
                        pl.get("followups", {}).get("vault-which", {}).get("options", [])]
    check("37 vault-which: a new vault is made and becomes the default; an existing one is "
          "named as yours",
          which(plan_n) == [("default", "Made now: a new private git repo in that folder. It "
                                        "becomes this machine's default vault."),
                            ("other", "Type the folder; a vault is made there if there is "
                                      "none.")]
          and which(plan_v)[:1] == [("default", "Your default vault.")]
          and plan_v["followups"]["vault-which"]["text"]
          == "Which vault should hold this project's log?"
          and plan_v["followups"]["vault-which"]["recommended"] == 0,
          (which(plan_n), which(plan_v)))
    conf = plan_v.get("followups", {}).get("vault-confirm", {})
    check("37 vault-confirm: fixed wording, four options",
          conf.get("text") == "Move this project's log into the vault at {}?".format(vroot)
          and [(o["value"], o["label"]) for o in conf.get("options", [])] == [
              ("move", "Move it"), ("tags", "Add tags, then move"),
              ("also", "Also move other private folders"), ("cancel", "Cancel")], conf)
    # The WSL drive rule, in-process with a made-up drive letter: the CLI refuses a
    # project folder that does not exist, and a real drive may hold a real vault.
    letter = next(x for x in "qzyxwvutsrponmlkjihgfeb" if not os.path.exists("/mnt/" + x))
    proj = "/mnt/{}/proj".format(letter)
    keep = {k: os.environ.get(k) for k in ("SOUL_VAULT_FORCE_WSL", "HOME", "XDG_CONFIG_HOME")}
    vp = getattr(mod, "vault_plan", lambda p: {})
    try:
        os.environ.update(SOUL_VAULT_FORCE_WSL="1", HOME=home,
                          XDG_CONFIG_HOME=os.path.join(tmp, "config"))
        none_reg = vp(proj)
        os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config-v")  # names vroot
        passed = vp(proj)
        os.environ["SOUL_VAULT_FORCE_WSL"] = "0"
        not_wsl = vp(proj)
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    drive_vault = "/mnt/{}/soul-vault".format(letter)
    pdesc = [o["description"] for o in passed.get("followups", {}).get("vault-which", {})
             .get("options", []) if o["value"] == "default"]
    check("37 WSL, project on a Windows drive: the default vault is on that drive; a "
          "registered vault off the drive is passed over, and the option says so",
          none_reg.get("vault_default") == {"path": drive_vault, "exists": False,
                                            "registered": False}
          and passed.get("vault_default") == {"path": drive_vault, "exists": False,
                                              "registered": False}
          and len(pdesc) == 1 and vroot in pdesc[0]
          and not_wsl.get("vault_default") == {"path": vroot, "exists": True,
                                               "registered": True},
          (none_reg, passed.get("vault_default"), pdesc, not_wsl.get("vault_default")))

    # 38 — a recorded visibility: private recommends git (and puts it in go); public does not
    pp = repo(tmp, "plan-private", {"README.md": "x\n"})
    run(env, "record", pp, "public", "no")
    _, plan, _ = plan_of(env, pp)
    rq = next((q for q in plan.get("screen", []) if q.get("key") == "record"), {})
    check("38 recorded public: no → git recommended and in go",
          rq.get("recommended") == 0 and ["record", "git"] in plan.get("go", []),
          (rq, plan.get("go")))
    pq = repo(tmp, "plan-public", {"README.md": "x\n"})
    run(env, "record", pq, "public", "yes")
    _, plan, _ = plan_of(env, pq)
    rq = next((q for q in plan.get("screen", []) if q.get("key") == "record"), {})
    check("38 recorded public: yes → nothing recommended, record not in go",
          bool(rq) and rq.get("recommended") is None and "record" not in go_keys(plan),
          (rq, plan.get("go")))

    # 39 — go holds exactly the defaults; recorded and carried out, nothing is left to ask
    pg = repo(tmp, "plan-go", {"README.md": "x\n"})
    _, plan, _ = plan_of(env, pg)
    _, plan_l, _ = plan_of(envl, pg)
    want = [["stage", "not-now"], ["names", "none"], ["upkeep", "on"],
            ["line-endings", "yes"], ["hand-hooks", "no"]]
    check("39 go holds exactly the default pairs (history-scan declined only where the scan "
          "can run)", plan.get("go") == want and plan.get("todo") == []
          and plan_l.get("go") == want + [["history-scan", "declined"]],
          (plan.get("go"), plan_l.get("go")))
    for k, v in want + [["record", "git"]]:
        run(env, "record", pg, k, v)
    st, plan, _ = plan_of(env, pg)
    check("39 recorded, line-endings fix not yet done: only that line remains, its default "
          "the recorded yes", [k for k in lines_of(plan) if k != "repairs"] == ["line-endings"]
          and plan["lines"][0]["default"]["value"] == "yes", plan.get("lines"))
    rf = subprocess.run([sys.executable, os.path.join(_HERE, "eol.py"), "fix", pg],
                        capture_output=True, text=True, env=env)
    rc = git(pg, "commit", "-qm", "line endings")
    st, plan, _ = plan_of(env, pg)
    check("39 after the line-endings fix and its commit: plan null, nothing to ask",
          rf.returncode == 0 and rc.returncode == 0 and "plan" in st and st["plan"] is None
          and st["rounds"] == [], (rf.stdout + rf.stderr, rc.stderr, st.get("rounds"),
                                   st.get("plan")))

    # 40 — --choose renders a change before anything is recorded
    _, plan, _ = plan_of(env, pf, "--choose", "stage=prototype")
    nq = (plan.get("screen") or [{}])[-1]
    check("40 --choose stage=prototype: the line, go and modified change; Use this setup",
          lines_of(plan).get("stage", {}).get("default", {}).get("value") == "prototype"
          and ["stage", "prototype"] in plan.get("go", [])
          and ["stage", "not-now"] not in plan.get("go", [])
          and plan.get("modified") is True
          and nq.get("options", [{}])[0].get("label") == "Use this setup",
          (plan.get("lines"), plan.get("go"), nq))
    _, plan, _ = plan_of(env, pf, "--choose", "record=local")
    check("40 --choose record=local: in go, the record no longer waits or asks",
          ["record", "local"] in plan.get("go", [])
          and lines_of(plan).get("record", {}).get("waits") is False
          and [q.get("key") for q in plan.get("screen", [])] == ["next"], plan.get("screen"))
    _, plan, _ = plan_of(envl, pf, "--choose", "history-scan=yes")
    check("40 --choose history-scan=yes: in todo, not in go",
          plan.get("todo") == ["history-scan"] and "history-scan" not in go_keys(plan),
          (plan.get("todo"), plan.get("go")))
    bad = [run(env, "status", pf, "--json", "--choose", a).returncode
           for a in ("import=add", "stage=beta", "stage", "names=")]
    check("40 --choose with a bad key or value: exit 2", bad == [2, 2, 2, 2], bad)

    # 41 — a forced key is a picker, never a plan line; a recorded answer is never replaced
    pu = repo(tmp, "plan-upkeep-off", {"README.md": "x\n"})
    run(env, "record", pu, "upkeep", "off")
    st, plan, _ = plan_of(env, pu, "--ask", "upkeep")
    check("41 --ask upkeep, upkeep off recorded: a picker in rounds, not a plan line, no "
          "default over it", bool(plan) and ["upkeep"] in st["rounds"]
          and "upkeep" not in lines_of(plan) and "upkeep" not in go_keys(plan),
          (st["rounds"], plan.get("go")))
    pn = repo(tmp, "plan-names", {"README.md": "x\n"})
    run(env, "record", pn, "names", "listed")
    run(env, "record", pn, "stage", "prototype")
    _, plan, _ = plan_of(env, pn)
    ln = lines_of(plan)
    check("41 names listed and a stage recorded, files missing: the defaults are the recorded "
          "answers, said so", ln.get("names", {}).get("default", {}).get("value") == "listed"
          and ln.get("stage", {}).get("default", {}).get("value") == "prototype"
          and ["names", "listed"] in plan.get("go", [])
          and ["stage", "prototype"] in plan.get("go", [])
          and "earlier answer" in ln["names"]["default"]["text"],
          (plan.get("lines"), plan.get("go")))

    # 42 — no plan while the vault's record waits for its link; none when all is set
    write(os.path.join(vroot, "projects", "clone3", "soul", "witness.md"), "# W\n")
    p42 = repo(tmp, "clone3", {"README.md": "x\n"})
    st, _, _ = plan_of(envv, p42)
    check("42 vault-link asked, not broken: plan null, the re-link alone",
          "plan" in st and st["plan"] is None and st["rounds"] == [["vault-link"]],
          (st.get("plan"), st["rounds"]))
    ps = set_up(tmp, "plan-setup")
    st, _, _ = plan_of(envl, ps)
    check("42 a project already set up: plan null", "plan" in st and st["plan"] is None,
          st.get("plan"))
    ph = repo(tmp, "plan-half", {"README.md": "x\n"})
    write(os.path.join(ph, ".soul", "settings.md"), "stage:         not-now      2026-11-13\n"
          "names:         none         2026-11-13\n")
    _, plan, _ = plan_of(env, ph)
    check("42 half answered: only the unanswered lines",
          [k for k in lines_of(plan) if k != "repairs"]
          == ["record", "upkeep", "line-endings", "hand-hooks"]
          and not {"stage", "names"} & set(go_keys(plan)), plan.get("lines"))

    # 42b — each of the seven repairs is named on the "Also fixes" line
    def fixture(name, files, answers=""):
        p = repo(tmp, name, files)
        if answers:
            write(os.path.join(p, ".soul", "settings.md"), answers)
        return p
    fx = [("Soul's rules file", env, fixture("fix-import", {"README.md": "x\n"})),
          ("hand-commit hooks", env,
           fixture("fix-hooks", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n"},
                   "hand-hooks:    yes          2026-10-23\n")),
          ("the project-notes import", env,
           fixture("fix-mind", {"CLAUDE.md": "@.soul/mind.md\n", ".soul/witness.md": "# W\n",
                                ".soul/mind.md": "# M\n"})),
          ("the record's git state", env,
           fixture("fix-record", {"CLAUDE.md": IMPORT, ".soul/witness.md": "# W\n"},
                   "record:        local        2026-10-26\n"))]
    pe = fixture("fix-eol", {"CLAUDE.md": IMPORT, ".gitattributes": RULES, "a.txt": "one\n"})
    write(os.path.join(pe, "a.txt"), b"one\r\n", mode="wb")
    fx.append(("line endings", env, pe))
    # A broken vault link has no line here: it is repaired before any plan (4.1.0).
    pst = fixture("fix-store", {"CLAUDE.md": IMPORT, "docs/ideas.md": "# I\n"})
    run(env, "record", pst, "existing-store", "use")
    fx.append(("the pointer to your existing record", env, pst))
    missing = []
    for words, env_, p in fx:
        line = also_fixes(plan_of(env_, p)[1])
        if words not in line:
            missing.append((words, line))
    check("42b each repair is named in everyday words on the 'Also fixes' line", not missing,
          missing)

    # 43 — the text fits the dialog's preview box; line endings carry a file count
    pc = repo(tmp, "plan-crlf", {"a.txt": "one\r\ntwo\r\n", "b.txt": "x\r\n", "c.txt": "lf\n"})
    texts = {}
    for name, env_, p, extra in (("fresh", envl, pf, ()), ("crlf", env, pc, ()),
                                 ("half", env, ph, ()), ("vault", envv, pv, ()),
                                 ("chosen", envl, pf, ("--choose", "hand-hooks=yes",
                                                       "--choose", "history-scan=yes",
                                                       "--choose", "names=listed"))):
        texts[name] = plan_of(env_, p, *extra)[1].get("text", "")
    wide = [(n, ln) for n, t in texts.items() for ln in t.splitlines()
            if len(ln.replace("**", "").replace("`", "")) > 58]
    check("43 every line of plan.text shows at most 58 columns", all(texts.values())
          and not wide, wide or texts)
    flat = {n: " ".join(t.split()) for n, t in texts.items()}
    check("43 the line-endings line carries the count of files that change",
          "(0 files change; adds rule file)" in flat["fresh"]
          and "(2 files change; adds rule file)" in flat["crlf"], flat)
    # The box cuts what does not fit: 27 lines showed "3 lines hidden" at the owner's
    # first trial (2026-11-13).
    def shown(t):  # the lines the box draws: a code block's fence lines are not drawn
        return [x for x in t.splitlines() if not x.startswith("```")]
    n_fresh = len(shown(texts["fresh"]))
    n_most = max(len(shown(t)) for t in texts.values())
    check("43 a fresh project's plan is 12 lines, and no plan here is over 18",
          n_fresh == 12 and n_most <= 18, (n_fresh, n_most))
    # A setting changed under Modify setup carries a green "changed from" line: a one-line
    # diff block right under it, naming what the plan showed before (the owner's pick).
    t_ch = plan_of(envl, pf, "--choose", "stage=prototype", "--choose", "upkeep=off",
                   "--choose", "names=none", "--choose", "record=vault")[1]
    ch = t_ch.get("text", "").splitlines()
    def after(prefix):
        i = next((n for n, x in enumerate(ch) if x.startswith(prefix)), None)
        return ch[i + 1:i + 4] if i is not None else None
    check("43 a changed setting is followed by its 'changed from' line, as a diff block",
          after("  \u2192 `Prototype`") == ["```diff", "+   changed from Not now", "```"]
          and after("  \u2192 `Off`") == ["```diff", "+   changed from On", "```"],
          t_ch.get("text"))
    check("43 no 'changed from' line for a setting chosen as it was, for a record that had "
          "no suggestion, or in a plan nothing was changed in",
          t_ch.get("text", "").count("changed from") == 2
          and lines_of(t_ch)["names"]["default"]["was"] is None
          and lines_of(t_ch)["record"]["default"]["was"] is None
          and "```" not in texts["fresh"] and "changed from" not in texts["fresh"],
          t_ch.get("text"))
    r_txt = run(envl, "status", pf, "--choose", "stage=prototype")
    check("43 the text output shows the 'changed from' line without its fences",
          "+   changed from Not now" in r_txt.stdout and "```" not in r_txt.stdout,
          r_txt.stdout)

    # 44 — the explanation page: generated, committed, never the version number
    r = run(env, "doc", "--check")
    check("44 doc --check passes on the committed page", r.returncode == 0,
          r.stdout + r.stderr)
    r = run(env, "doc")
    page = os.path.join(_ROOT, "docs", "setup-choices.md")
    check("44 doc prints the committed page, without the version number",
          r.returncode == 0 and os.path.isfile(page) and r.stdout == read(page)
          and cur not in r.stdout, r.stderr)
    cp = os.path.join(tmp, "doc-copy")
    for rel in ("tools/init-status.py", "tools/eol.py", "tools/vault.py", "tools/rules-copy.py",
                "docs/setup-choices.md"):
        if os.path.isfile(os.path.join(_ROOT, rel)):
            write(os.path.join(cp, rel), read(os.path.join(_ROOT, rel)))
    tool_cp = os.path.join(cp, "tools", "init-status.py")
    ctl = subprocess.run([sys.executable, tool_cp, "doc", "--check"], capture_output=True,
                         text=True, env=env)
    write(tool_cp, read(tool_cp).replace("How careful to be about breaking things.",
                                         "How careful to be when breaking things."))
    chg = subprocess.run([sys.executable, tool_cp, "doc", "--check"], capture_output=True,
                         text=True, env=env)
    check("44 doc --check fails after a wording change (passes on the unchanged copy)",
          ctl.returncode == 0 and chg.returncode == 1, (ctl.returncode, chg.returncode,
                                                         chg.stdout + chg.stderr))

    # 45 — explain, the text output, and status writing nothing (--choose included)
    r = run(env, "explain", pf)
    check("45 explain: Markdown, an icon and a bold name per item, a bullet per choice",
          "\U0001F6A6 **Stage** \u2014 " + meanings["stage"] in r.stdout.splitlines()
          and "- **Not now** (default): Writes nothing; treated as released until you choose."
          in r.stdout.splitlines()
          and "- Change it later: `/soul-init revisit stage`" in r.stdout.splitlines()
          and "\U0001F527 **Also sets up** \u2014 with no question:" in r.stdout.splitlines()
          and "\n\n\U0001F512 **Private names** \u2014 " in r.stdout, r.stdout)
    check("45 explain: a block per plan line, each naming its revisit",
          r.returncode == 0
          and all("/soul-init revisit {}".format(k) in r.stdout
                  for k in ("record", "stage", "names", "upkeep", "line-endings", "hand-hooks"))
          and "revisit history-scan" not in r.stdout, r.stdout + r.stderr)
    r = run(env, "status", pf)
    check("45 status text: the plan and the four choices, no 'To ask'",
          r.returncode == 0 and "Use default setup" in r.stdout and "Not now" in r.stdout
          and "**Stage** \u2014 how careful to be about breaking things" in r.stdout
          and "To ask" not in r.stdout, r.stdout)
    before = tree_hash(pf)
    rs = [plan_of(env, pf)[2], plan_of(env, pf, "--choose", "stage=prototype")[2],
          plan_of(envl, pf, "--choose", "history-scan=yes", "--choose", "record=vault")[2],
          run(env, "status", pf), run(env, "explain", pf)]
    check("45 status (with --choose too) and explain leave the project byte-identical",
          all(x.returncode == 0 for x in rs) and tree_hash(pf) == before
          and not os.path.exists(os.path.join(pf, ".soul")),
          [(x.returncode, x.stderr[-200:]) for x in rs])

    # 46 — the review of v3.13.0: the fixes asked for (R3, R7, R8, R9, R11)
    # R3: a typed folder gets the confirm question too: the sentence with {path} left in.
    conf = plan_of(envv, pv)[1].get("followups", {}).get("vault-confirm", {})
    check("46 R3 vault-confirm carries the template for a typed folder; text stays rendered",
          conf.get("template") == "Move this project's log into the vault at {path}?"
          and conf.get("text") == "Move this project's log into the vault at {}?".format(vroot),
          conf)
    # R7: only the record waits, so Modify setup has nothing to open: it is left out.
    po = repo(tmp, "plan-only-record", {"CLAUDE.md": IMPORT, ".gitattributes": RULES})
    write(os.path.join(po, ".soul", "settings.md"),
          "stage:         not-now      2026-11-01\nnames:         none         2026-11-01\n"
          "upkeep:        on           2026-11-01\nhand-hooks:    no           2026-11-01\n"
          "history-scan:  declined     2026-11-01\n")
    _, plan, _ = plan_of(envl, po)
    nq = (plan.get("screen") or [{}])[-1]
    check("46 R7 only the record waits: no change rounds, and no Modify setup option",
          [k for k in lines_of(plan) if k != "repairs"] == ["record"]
          and plan.get("change_rounds") == []
          and [o["value"] for o in nq.get("options", [])] == ["use", "explain", "not-now"],
          (plan.get("lines"), plan.get("change_rounds"), nq))
    # ... and "Not set up" says Modify setup can add them only when it can: with line
    # endings forced (--ask), the extras are asked as a picker, not under Modify setup.
    _, plan_f, _ = plan_of(envl, pf, "--ask", "line-endings")
    t_free, t_forced = texts["fresh"], plan_f.get("text", "")
    # Since the short plan (2026-11-13) the line names what is not set up and never
    # points at Modify setup, so it cannot point there wrongly.
    check("46 R7 'Not set up' never points at Modify setup",
          "**Not set up** \u2014 hand-commit hooks, history scan" in t_free
          and "Modify setup" not in t_free
          and plan_f.get("change_rounds") == [["stage", "names", "upkeep"]]
          and "**Not set up** \u2014 " in t_forced and "Modify setup" not in t_forced,
          (plan_f.get("change_rounds"), t_forced))
    # R8: a recorded value the tool does not understand: the line says so and shows the
    # default that replaces it.
    pw = repo(tmp, "plan-not-understood", {"README.md": "x\n"})
    write(os.path.join(pw, ".soul", "settings.md"), "stage:         Prototype    2026-11-01\n"
          "upkeep:        maybe        2026-11-01\n")
    _, plan, _ = plan_of(env, pw)
    ln = lines_of(plan)
    st_t = ln.get("stage", {}).get("default") or {}
    up_t = ln.get("upkeep", {}).get("default") or {}
    check("46 R8 an answer not understood: the line says so, with the default replacing it",
          st_t.get("value") == "not-now" and up_t.get("value") == "on"
          and st_t.get("text", "").startswith("Not now: nothing written")
          and 'Your earlier answer "Prototype" was not understood' in st_t.get("text", "")
          and 'Your earlier answer "maybe" was not understood' in up_t.get("text", "")
          and ["stage", "not-now"] in plan.get("go", []), (st_t, up_t, plan.get("go")))
    # R9: in a repo known to be public, the Private names line carries today's note.
    _, plan, _ = plan_of(env, pq)
    nm = lines_of(plan).get("names", {}).get("default") or {}
    _, plan_p, _ = plan_of(env, pp)
    check("46 R9 public repo: the names line carries the public note, default still none",
          nm.get("value") == "none" and nm.get("text", "").endswith(
              "This repo is public \u2014 a name committed here is public.")
          and "public" not in (lines_of(plan_p).get("names", {}).get("default") or {})
          .get("text", "x public"), (nm, lines_of(plan_p).get("names")))
    # R11: the wording.
    st, plan, _ = plan_of(envl, pf)
    by = {i["key"]: i for i in st.get("items", [])}
    ex_opts = by.get("extras", {}).get("question", {}).get("options", [])
    up_opts = by.get("upkeep", {}).get("question", {}).get("options", [])
    check("46 R11 the line-endings option and the upkeep option, reworded",
          "Make line endings the same on Windows and Linux" in [o["label"] for o in ex_opts]
          and up_opts and "makes small updates to the project notes"
          in up_opts[0]["description"] and "Mind" not in up_opts[0]["description"],
          (ex_opts, up_opts))
    fresh_lines = plan.get("text", "").splitlines()
    fix_lines = plan_of(env, fx[0][2])[1].get("text", "").splitlines()
    fix_lines2 = plan_of(env, fx[1][2])[1].get("text", "").splitlines()
    check("46 R11 a fresh project's plan says 'Also sets up', any other 'Also fixes'",
          any(x.startswith("**Also sets up** \u2014") for x in fresh_lines)
          and not any(x.startswith("**Also fixes** \u2014") for x in fresh_lines)
          and any(x.startswith("**Also fixes** \u2014") for x in fix_lines2)
          and not any(x.startswith("**Also sets up** \u2014") for x in fix_lines2),
          (fresh_lines, fix_lines, fix_lines2))
    page = " ".join(run(env, "doc").stdout.split())
    check("46 R11 the page names every step the setup can add, and what revisit forgets",
          "a private vault adds two steps" in page
          and "typing private names or choosing Released adds one" in page
          and "the one exception" not in page
          and "every remembered answer but the `guard:`, `mode:` and `plan:` lines is forgotten; "
              "answers Soul reads from the project's files stay" in page
          and "`/soul-init revisit plan` forgets it" in page
          and "every answer is asked again" not in page, page[-900:])


    # The settings table: a project already set up sees every setting, its value and its choices, on every
    # run. Until 4.1.0 only the unanswered ones were shown (the owner, 2026-12-15/16: "it
    # never showed me all the options").
    keys = ["record", "stage", "names", "upkeep", "guard", "line-endings", "hand-hooks",
            "history-scan"]

    def table(env_, p, *extra):
        """rows: key -> [key, the value now (star and warning sign taken off), other choices,
        the value now as shown]. 4.3.0's look (Q88): icon | setting | now | other choices."""
        st = json.loads(run(env_, "status", p, "--json", *extra).stdout)
        rows = {}
        for ln in (st["settings"] or "").splitlines():
            if ln.startswith("| ") and not ln.startswith("| | Setting"):
                cells = [x.strip() for x in ln.strip("| ").split(" | ")]
                m = re.search(r"`([^`]+)`", cells[1]) or re.search(r"\*\*(\w+)\*\*", cells[1])
                now = cells[2].replace(" \u2b50", "").replace("\u26a0\ufe0f ", "")
                rows[m.group(1)] = [m.group(1), now, cells[3], cells[2]]
        return st, rows
    ps = set_up(tmp, "table-done")
    st, rows = table(env, ps)
    now = {k: v[1] for k, v in rows.items()}
    check("settings table: nothing left to ask: every setting is in the table, with its value",
          st["plan"] is None and st["rounds"] == [] and [k for k in rows if k != "GitHub"] == keys
          and now["record"] == "In this repo's git" and now["stage"] == "Prototype"
          and now["names"] == "Listed in .soul/private-names.txt" and now["upkeep"] == "On"
          and now["guard"].startswith("On for private names; passwords are not checked")
          and table(envl, ps)[1]["guard"][1] == "On" and now["line-endings"] == "Fixed"
          and now["hand-hooks"] == "Set up" and now["GitHub"] == "Unknown"
          and now["history-scan"] == "Scanned 2026-10-23: nothing found", st["settings"])
    star = "\u2b50"
    check("settings table: every row has its other choices, and a star on the default "
          "wherever there is one", all(len(v) == 4 for v in rows.values())
          # record has no default; a scan that has run offers only to run it again
          and [k for k in keys if star not in rows[k][2] + rows[k][3]] == ["record", "history-scan"]
          and rows["stage"][2] == "Not now \u2b50 \u00b7 Pre-release \u00b7 Released"
          and rows["record"][2] == "In a private vault \u00b7 Only on this machine"
          and rows["upkeep"][3] == "On \u2b50" and rows["upkeep"][2] == "Off"
          and rows["history-scan"][2] == "Run it again" and rows["GitHub"][2] == "\u2014"
          and "\u2b50 the default" in st["settings"], rows)
    check("settings table: it says how to change one, and no plan is promised",
          "`/soul-init revisit <setting>`" in st["settings"]
          and "The plan below" not in st["settings"], st["settings"])
    # The owner's case: every answer given but upkeep.
    run(env, "revisit", ps, "upkeep")
    st, rows = table(env, ps)
    mod = [o for o in st["plan"]["screen"][-1]["options"] if o["value"] == "modify"][0]
    check("settings table: one setting unanswered: the same full table, that one marked, the plan after it",
          [k for k in rows if k != "GitHub"] == keys
          and [k for k in rows if "needs an answer" in rows[k][1]] == ["upkeep"]
          and [ln["key"] for ln in st["plan"]["lines"]] == ["upkeep"]
          and "The plan below" in st["settings"], st["settings"])
    check("settings table: Modify setup names only what it opens, and the way to the rest",
          mod["description"] == "Opens what needs an answer (upkeep), then shows the plan "
          "again. Any other setting: /soul-init revisit <setting>.", mod)
    pr = json.loads(run(env, "status", ps, "--json", "--codex").stdout)
    check("settings table: Codex: its one message carries the table, without Claude's guard row",
          pr["plan"]["prompt"].startswith("| | Setting |") and "`guard`" not in pr["settings"],
          pr["plan"]["prompt"])
    check("settings table: no table for a setting asked by name, or on a new project",
          table(env, ps, "--ask", "stage")[0]["settings"] is None
          and table(env, pf)[0]["settings"] is None)
    # 4.3.0 (Q87): the `settings` command and the prompt hook show it on any project.
    r = run(env, "settings", pf)
    check("settings command: a new project gets the table too, says it is not set up, and "
          "promises no plan", r.returncode == 0 and r.stdout.startswith("Soul is not set up here yet")
          and "The plan below" not in r.stdout
          and "| | Setting | Now | Other choices |" in r.stdout and "`stage`" in r.stdout, r.stdout)
    r = run(env, "settings", ps, "--plain", "--fast")
    check("settings --plain --fast: plain lines, no table syntax, line endings left to /soul-init",
          r.returncode == 0 and "|" not in r.stdout.split("To change one")[0]
          and "\U0001F6A6 Stage (stage): Prototype" in r.stdout
          and "Line endings (line-endings): Not read for this list" in r.stdout, r.stdout)
    # Values other than the ones above, and text that would break a table.
    sf = os.path.join(ps, ".soul", "settings.md")
    write(sf, "upkeep: off 2026-11-12\nguard: off 2026-11-12\nplan: docs/a|b.md 2026-11-12\n"
              "lead: off 2026-11-12\nhistory-scan: triaged abcdef123456 2026-11-12\n")
    st, rows = table(env, ps)
    check("settings table: off, a checked scan, and the settings the setup never asks",
          rows["upkeep"][1] == "Off" and rows["guard"][1] == "Off"
          and rows["history-scan"][1] == "Scanned 2026-11-12: hits checked, none real"
          and rows["plan"][1] == "docs/a\\|b.md (not found)"
          and rows["lead"][1] == "Kept in this repo", st["settings"])
    write(sf, "history-scan: declined 2026-11-12\nhand-hooks: no 2026-11-12\n")
    for h in ("pre-commit", "commit-msg", "pre-push"):
        os.remove(os.path.join(ps, ".git", "hooks", h))
    write(os.path.join(ps, "README.md"), b"x\r\n", "wb")
    _, rows = table(env, ps)
    _, rows_l = table(envl, ps)
    check("settings table: declined, and a file that needs a repair",
          rows["history-scan"][1] == "Not run (gitleaks is not installed)"
          and rows_l["history-scan"][1] == "Not run" and rows["hand-hooks"][1] == "Not set up"
          and rows["line-endings"][1].endswith("(needs a repair)"), rows)
    r = run(env, "explain", set_up(tmp, "table-explain"))
    check("settings table: explain with nothing left to ask explains every setting",
          all("**{}**".format(n) in r.stdout for n in (
              "Record", "Stage", "Private names", "Upkeep", "Secret guard", "Line endings", "Hand-commit hooks",
              "History scan")), r.stdout[:300])

    # The states where the saved answer and the project disagree: the table says what is
    # there (review of 4.1.0, 2026-12-16: it showed "Set up" with no Soul hook installed).
    def state(name, settings="", change=None, env_=env, *extra):
        p = set_up(tmp, "table-" + name)
        f = os.path.join(p, ".soul", "settings.md")
        write(f, settings or read(f))
        if change:
            change(p)
        return (p,) + table(env_, p, *extra)

    def foreign(p):
        for h in ("pre-commit", "commit-msg", "pre-push"):
            write(os.path.join(p, ".git", "hooks", h), "#!/bin/sh\nother\n")
    up = "upkeep: on 2026-11-12\n"
    _, _, r1 = state("hooks-foreign", up + "hand-hooks: yes 2026-11-01\n", foreign)
    _, _, r2 = state("hooks-no", up + "hand-hooks: no 2026-11-01\n")
    _, _, r3 = state("hooks-guard", up + "guard: off 2026-11-01\n")
    _, _, r4 = state("hooks-one", up, lambda p: [foreign(p), install_hooks(p, ("pre-push",))])
    check("settings table: hand hooks are what is installed, whatever was answered; the star "
          "on the value now, never on a saved answer",
          r1["hand-hooks"][1] == "Not set up here; your saved answer is Set them up"
          and r1["hand-hooks"][3].startswith("Not set up here \u2b50; your saved answer")
          and r2["hand-hooks"][1] == "Set up; your saved answer is Not set up"
          and r3["hand-hooks"][1] == "Set up; off while `guard` is off"
          and r4["hand-hooks"][1] == "Only pre-push set up", (r1, r2, r3, r4))
    _, st, r1 = state("stage-gone", up + "stage: prototype 2026-11-01\n",
                      lambda p: write(os.path.join(p, "CLAUDE.md"), "# Notes\n"))
    _, _, r2 = state("names-gone", up + "names: listed 2026-11-01\n",
                     lambda p: os.remove(os.path.join(p, ".soul", "private-names.txt")))
    check("settings table: an answer the files no longer fit needs an answer; never 'not "
          "answered yet'", r1["stage"][1] == "Not declared, so treated as released; your saved "
          "answer is Prototype (needs an answer)"
          and r2["names"][1] == "Listed, but the list is not on this computer (needs an answer)"
          and "not answered" not in json.dumps(st), (r1, r2))
    p, _, r1 = state("rec-git", up + "record: local 2026-11-01\n")
    shutil.rmtree(os.path.join(p, ".git"))
    write(os.path.join(p, ".soul", "settings.md"), up + "record: git 2026-11-01\n")
    _, r2 = table(env, p)
    _, _, r3 = state("rec-vault", up + "record: vault 2026-11-01\n")
    check("settings table: the record row is where the record is",
          r1["record"][1] == "In this repo's git; your saved answer is Only on this machine "
          "(needs a repair)"
          and r2["record"][1] == "Only on this machine; your saved answer is In this repo's git"
          and r3["record"][1].startswith("In this repo's git; your saved answer is In a private "
                                         "vault"), (r1, r2, r3))
    left = up + "import: leave 2026-11-01\n"
    _, _, r1 = state("rules-there", left)
    p, st, r2 = state("rules-left", left,
                      lambda p: os.remove(os.path.join(p, ".claude", "rules", "soul.md")))
    cx = json.loads(run(env, "status", p, "--json", "--codex").stdout)["settings"]
    write(os.path.join(p, ".claude", "rules", "soul.md"), "# My own notes on soul music\n")
    r3 = table(env, p)[1]
    check("settings table: rules left out only when nothing loads them; no such row for Codex",
          r1["import"][1].startswith("Still loaded") and "`import`" not in cx
          and r2["import"][1] == r3["import"][1] == "Left out of this project",
          (r1, r2, r3, cx))
    _, _, r1 = state("scan", up + "history-scan: findings abcdef123456 2026-11-01\n"
                     "public: yes 2026-11-01\n")
    _, _, r2 = state("private", up + "public: no 2026-11-01\n")
    check("settings table: possible secrets found, public and private",
          r1["history-scan"][1] == "Scanned 2026-11-01: possible secrets found"
          and r1["GitHub"][1] == "Public (your earlier answer)"
          and r2["GitHub"][1] == "Private (your earlier answer)", (r1, r2))
    # The vault holds the saved answers: none of them shows until the link is there.
    store = os.path.join(vroot, "projects", "tlink", "soul")
    write(os.path.join(store, "witness.md"), "# W\n")
    write(os.path.join(store, "settings.md"), "upkeep: off 2026-11-01\n")
    write(os.path.join(store, "private-names.txt"), "Acme\n")
    pl = repo(tmp, "tlink", {"CLAUDE.md": "**Stage: prototype**\n", "README.md": "x\n"})
    rules_copy(pl)
    unlinked, _ = table(envv, pl)
    os.symlink(os.path.join(tmp, "old-vault", "projects", "tlink", "soul"),
               os.path.join(pl, ".soul"))
    broken, _ = table(envv, pl)
    stopped, _ = table(env, pl)  # no vault on this machine: a stop
    os.remove(os.path.join(pl, ".soul"))
    os.symlink(store, os.path.join(pl, ".soul"))
    _, rows = table(envv, pl)
    acts = {i["key"]: i["action"] for i in broken["items"]}
    check("settings table: none while the vault's record is unlinked, its link broken, or a stop",
          unlinked["settings"] is None and unlinked["rounds"] == [["vault-link"]]
          and broken["settings"] is None and stopped["settings"] is None
          and rows["upkeep"][1] == "Off" and rows["names"][1].startswith("Listed in")
          and rows["record"][1] == "In a private vault", (unlinked, broken, stopped, rows))
    check("a broken link: the repair alone, no plan whose defaults could replace the answers "
          "in the vault", acts["vault-link"] == "repair" and broken["plan"] is None
          and broken["rounds"] == [], broken)
    os.remove(os.path.join(pl, ".soul"))
    os.symlink(os.path.join(tmp, "old-vault", "projects", "tlink", "soul"),
               os.path.join(pl, ".soul"))
    r = run(envv, "settings", pl)
    check("settings command over a broken link: exit 1, why, and no saved answer shown",
          r.returncode == 1 and r.stdout.startswith("Soul's settings cannot be read here yet")
          and "Off" not in r.stdout, r.stdout)

    # The prompt hook (4.3.0, Q87): /soul-init typed, or a plain question in a Soul project.
    def hook(env_, prompt, project):
        r = subprocess.run([sys.executable, _TOOL, "prompt-hook"], capture_output=True,
                           text=True, input=json.dumps({"prompt": prompt, "cwd": project}),
                           env=dict(env_, CLAUDE_PROJECT_DIR=project))
        return r.returncode, (json.loads(r.stdout) if r.stdout.strip() else None)
    ph = set_up(tmp, "prompt-hook")
    plain_p = repo(tmp, "prompt-hook-plain", {"README.md": "x\n"})
    rc1, o1 = hook(env, "/soul-system:soul-init", ph)
    rc2, o2 = hook(env, "  /soul-init revisit stage", ph)
    rc3, o3 = hook(env, "what are my Soul settings here?", ph)
    rc4, o4 = hook(env, "fix the settings page", ph)
    rc5, o5 = hook(env, "what are my soul settings?", plain_p)
    rc6, o6 = hook(env, "/soul-init", plain_p)
    rc7, o7 = hook(env, "/soul-initial-thing", ph)
    quiet = [hook(env, q, ph)[1] for q in (
        "I ran /soul-init on X and did not get the table",       # a mention, not a command
        "add upkeep: off to .soul/settings.md, soul settings",  # names the file
        "change the settings table look in soul-init",           # not a question
        "what are my soul settings? " + "x" * 600,               # too long to be a question
        "/soul-next what are my soul settings?")]                # another command
    _, o8 = hook(env, "<ide_opened_file>a.py</ide_opened_file> /soul-init", ph)
    ctx = (o1 or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
    check("prompt hook: /soul-init (both spellings) and a plain question show the list; the "
          "context says so; silent otherwise",
          {rc1, rc2, rc3, rc4, rc5, rc6, rc7} == {0}
          and o1 and o1["systemMessage"].startswith("Soul settings for prompt-hook")
          and "|" not in o1["systemMessage"].split("To change one")[0]
          and o2 and o3 and o4 is None and o5 is None and o6 and o7 is None and o8
          and quiet == [None] * 5
          and ctx.startswith("Soul's prompt hook has already shown the owner, for this prompt")
          and o1["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit",
          (o1, o3, o4, o5, o6, o7))
    rc, o = hook(env, "/soul-init", os.path.join(tmp, "no-such-dir"))
    r = subprocess.run([sys.executable, _TOOL, "prompt-hook"], capture_output=True, text=True,
                       input="not json", env=env)
    check("prompt hook fails open: a missing folder or bad input prints nothing, exit 0",
          rc == 0 and o is None and r.returncode == 0 and r.stdout == "", (o, r.stdout, r.stderr))


if __name__ == "__main__":
    sys.exit(main())
