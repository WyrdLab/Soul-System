"""Negation test for the completion-gate's self-scoping (SOUL-160).

FENCE: _is_soul_project must NEVER match the bare English word "soul".
The incident: efficacy Chain J's signed-off comparator CLAUDE.md contained
"…spawn rates, hitbox sizes — are the soul of an action game…" and the gate
fired inside the control arm 7 times, voiding the false-done endpoint.
If this test fails, the gate is leaking into non-Soul projects again.

Run: python3 hooks/test_scope.py  (exit 0 = fence holds)
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "pre_completion_verify", os.path.join(_HERE, "pre-completion-verify.py")
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


def _project_with_claude_md(tmp, text):
    d = os.path.join(tmp, f"p{abs(hash(text)) % 10**8}")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "CLAUDE.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return d


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        # 1. THE INCIDENT SENTENCE — ordinary English "soul" must NOT scope.
        chain_j = _project_with_claude_md(
            tmp,
            "# Game project\nTuning values — spawn rates, hitbox sizes — are "
            "the soul of an action game. Keep them in one file.\n",
        )
        if _mod._is_soul_project(chain_j):
            failures.append("LEAK: bare-word 'soul' in ordinary English scoped the gate (SOUL-160 regression)")

        # 2. More bare-word traps: capitalized, possessive, compound.
        for trap in ("Soul music playlist app.", "the team's soul", "soulful UX writing"):
            d = _project_with_claude_md(tmp, trap)
            if _mod._is_soul_project(d):
                failures.append(f"LEAK: {trap!r} scoped the gate")

        # 3. The real seed must scope (title marker).
        seed = _project_with_claude_md(tmp, "# CLAUDE.md — The Soul Seed (1.0)\n…")
        if not _mod._is_soul_project(seed):
            failures.append("MISS: the Soul Seed title no longer scopes the gate")

        # 4. Seed-import form must scope.
        imp = _project_with_claude_md(tmp, "@/home/user/soul-system/operations/CLAUDE.md\n")
        if not _mod._is_soul_project(imp):
            failures.append("MISS: an operations/CLAUDE.md seed import no longer scopes the gate")

        # 5. The name witness.md is nobody's sign by itself: a stranger's court notes, or a
        # CLAUDE.md that mentions the file, switched the secret guard on without a word
        # (the owner's ruling Q49, 2026-12-15). If this fails, that leak is back.
        stranger = os.path.join(tmp, "stranger")
        os.makedirs(stranger)
        with open(os.path.join(stranger, "witness.md"), "w", encoding="utf-8") as fh:
            fh.write("# Witness statement\nShe saw the car.\n")
        if _mod._is_soul_project(stranger):
            failures.append("LEAK: a root witness.md alone scoped the gate")
        for name in ("CLAUDE.md", "CLAUDE.local.md"):
            d = os.path.join(tmp, f"mention-{name}")
            os.makedirs(d)
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write("Case notes live in witness.md; keep it tidy.\n")
            if _mod._is_soul_project(d):
                failures.append(f"LEAK: a {name} naming only witness.md scoped the gate")
        # ...but beside a file Soul keeps in .soul/ the root record still counts: with
        # `import: leave` there is no rules copy and no line, and nothing else says Soul.
        for name in ("settings.md", "init.md", "handoff.md"):
            d = os.path.join(tmp, f"rootrecord-{name}")
            os.makedirs(os.path.join(d, ".soul"))
            open(os.path.join(d, "witness.md"), "w").close()
            with open(os.path.join(d, ".soul", name), "w", encoding="utf-8") as fh:
                fh.write("import: leave\n")
            if not _mod._is_soul_project(d):
                failures.append(f"MISS: a root record beside .soul/{name} does not scope the gate")
        # The event log is no such file: the old leak left one in strangers' projects.
        d = os.path.join(tmp, "stranger-events")
        os.makedirs(os.path.join(d, ".soul"))
        for rel in ("witness.md", os.path.join(".soul", "events.jsonl")):
            open(os.path.join(d, rel), "w").close()
        if _mod._is_soul_project(d):
            failures.append("LEAK: a root witness.md beside only .soul/events.jsonl scoped the gate")

        # 6. No CLAUDE.md, no witness.md — must not scope.
        bare = os.path.join(tmp, "bare")
        os.makedirs(bare)
        if _mod._is_soul_project(bare):
            failures.append("LEAK: empty project scoped the gate")

        # 7. THE RELOCATED-STORE SHAPE — record moved into .soul/, no CLAUDE.md at
        # all. This matched neither arm before 2026-08-20 and the gate ran
        # disabled there for three months without ever saying so. If this test
        # fails, a relocated-store project is silently ungated again.
        relocated = os.path.join(tmp, "relocated")
        os.makedirs(os.path.join(relocated, ".soul"))
        open(os.path.join(relocated, ".soul", "witness.md"), "w").close()
        if not _mod._is_soul_project(relocated):
            failures.append("MISS: .soul/witness.md does not scope the gate (relocated-store regression)")

        # 8. The .claude/CLAUDE.md location is equally valid per Claude Code's
        # documented project-instruction paths; the seed import there must scope.
        alt = os.path.join(tmp, "altclaude")
        os.makedirs(os.path.join(alt, ".claude"))
        with open(os.path.join(alt, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as fh:
            fh.write("@~/.claude/plugins/marketplaces/soul-system/operations/CLAUDE.md\n")
        if not _mod._is_soul_project(alt):
            failures.append("MISS: a seed import in .claude/CLAUDE.md no longer scopes the gate")

        # 9. Relocation must not widen the fence: a bare .soul/ directory is not a
        # Soul project. This one passes against the OLD predicate too — it guards a
        # future `isdir('.soul')` shortcut, not this widening. Kept deliberately;
        # do not cite it as a mutation-probe (fresh-context review, 2026-08-20).
        empty_soul = os.path.join(tmp, "emptysoul")
        os.makedirs(os.path.join(empty_soul, ".soul"))
        if _mod._is_soul_project(empty_soul):
            failures.append("LEAK: a bare .soul/ directory scoped the gate")

        # 10. THE HOME-DIRECTORY TRAP. `.claude/CLAUDE.md` is a documented PROJECT
        # instruction path, but at $HOME it IS the user's global memory file, which
        # commonly mentions /soul-* commands. Scoping there arms the gate in every
        # session started from the home directory. Demonstrated in review, so this
        # asserts against the real path, not a fixture.
        home = os.path.expanduser("~")
        home_memory = os.path.join(home, ".claude", "CLAUDE.md")
        if os.path.exists(home_memory) and not os.path.exists(os.path.join(home, "witness.md")):
            if _mod._is_soul_project(home):
                failures.append("LEAK: the home directory scoped the gate via ~/.claude/CLAUDE.md")

        # 11. ...but a NON-home project with only .claude/CLAUDE.md must still scope,
        # or the fix for 10 has silently undone case 8.
        proj = os.path.join(tmp, "realproj")
        os.makedirs(os.path.join(proj, ".claude"))
        with open(os.path.join(proj, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as fh:
            fh.write("@~/.claude/plugins/marketplaces/soul-system/operations/CLAUDE.md\n")
        if not _mod._is_soul_project(proj):
            failures.append("MISS: a non-home .claude/CLAUDE.md project stopped scoping")

        # 12. THE AGENTS.md WIDENING. Codex reads AGENTS.md / AGENTS.override.md, and
        # those files are ordinary project instructions in non-Soul projects too.
        # "witness.md" there is plain English (since Q49, case 5, in CLAUDE.md too): a fresh-context review (2026-10-19) demonstrated a non-Soul
        # project whose AGENTS.md said "Keep a witness.md of test runs." arming the
        # gate and creating .soul/events.jsonl. If this fails, that leak is back.
        for name in ("AGENTS.md", "AGENTS.override.md"):
            d = os.path.join(tmp, f"agents-witness-{name}")
            os.makedirs(d)
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write("# Build notes\nKeep a witness.md of test runs.\n")
            if _mod._is_soul_project(d):
                failures.append(f"LEAK: a {name} naming only witness.md scoped the gate")

        # 13. The SOUL-160 incident sentence must not scope from the Codex files
        # either. Passes against the pre-fix predicate too (bare "soul" was never
        # a marker); it guards a future bare-word widening, not this fix.
        for name in ("AGENTS.md", "AGENTS.override.md"):
            d = os.path.join(tmp, f"agents-chainj-{name}")
            os.makedirs(d)
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write("# Game project\nTuning values — spawn rates, hitbox sizes — are "
                         "the soul of an action game. Keep them in one file.\n")
            if _mod._is_soul_project(d):
                failures.append(f"LEAK: bare-word 'soul' in {name} scoped the gate")

        # 14. ...but the block tools/codex-project.py actually writes must scope,
        # in either file, or a narrower marker set has disabled the gate
        # for every Codex-wired project. Uses the real writer, not a copy of its text.
        _wspec = importlib.util.spec_from_file_location(
            "codex_project", os.path.join(_HERE, "..", "tools", "codex-project.py"))
        _wiring = importlib.util.module_from_spec(_wspec)
        _wspec.loader.exec_module(_wiring)
        from pathlib import Path
        for name in ("AGENTS.md", "AGENTS.override.md"):
            d = os.path.join(tmp, f"agents-wired-{name}")
            os.makedirs(d)
            if name == "AGENTS.override.md":
                with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                    fh.write("Active rules.\n")  # non-empty, so the writer targets it
            try:
                target = _wiring.wire(Path(d))
            except ValueError as exc:  # wiring refused (e.g. the source repo)
                failures.append(f"MISS: could not build the Codex block fixture: {exc}")
                continue
            if os.path.basename(str(target)) != name:
                failures.append(f"MISS: the Codex writer targeted {target}, not {name}")
            elif not _mod._is_soul_project(d):
                failures.append(f"MISS: the codex-project.py block in {name} does not scope the gate")

        # 15. The Codex analog of case 10. The user's GLOBAL Codex file is
        # ~/.codex/AGENTS.md, which the predicate never reads (it reads only
        # <cwd>/AGENTS.md and <cwd>/AGENTS.override.md). At $HOME, ~/AGENTS.md is
        # what Codex itself treats as that directory's project file, so the $HOME
        # exclusion does not apply to it. Passes against the pre-fix predicate too:
        # it guards a future `.codex/AGENTS.md` widening, which at $HOME would arm
        # the gate in every session from the user's global file.
        cglobal = os.path.join(tmp, "codexglobal")
        os.makedirs(os.path.join(cglobal, ".codex"))
        with open(os.path.join(cglobal, ".codex", "AGENTS.md"), "w", encoding="utf-8") as fh:
            fh.write("Run $soul-system:soul-resume at start; contract at operations/CLAUDE.md.\n")
        if _mod._is_soul_project(cglobal):
            failures.append("LEAK: a .codex/AGENTS.md (the global Codex file at $HOME) scoped the gate")

        # 16. Wiring kept only in the gitignored CLAUDE.local.md must scope (a project
        # going public keeps it there; the gate stayed off, mining pass 3, SOUL-234) —
        # and the SOUL-160 sentence there must not.
        local = os.path.join(tmp, "localmd")
        os.makedirs(local)
        with open(os.path.join(local, "CLAUDE.local.md"), "w", encoding="utf-8") as fh:
            fh.write("@~/.claude/plugins/marketplaces/soul-system/operations/CLAUDE.md\n")
        if not _mod._is_soul_project(local):
            failures.append("MISS: a seed import in CLAUDE.local.md does not scope the gate")
        local_trap = os.path.join(tmp, "localtrap")
        os.makedirs(local_trap)
        with open(os.path.join(local_trap, "CLAUDE.local.md"), "w", encoding="utf-8") as fh:
            fh.write("Tuning values are the soul of an action game.\n")
        if _mod._is_soul_project(local_trap):
            failures.append("LEAK: bare-word 'soul' in CLAUDE.local.md scoped the gate")

        # 17. Soul's rules copy alone must scope: /soul-init no longer puts a rules line in
        # CLAUDE.md (docs/adr/0002-rules-copy.md), so in a project whose .soul vault link is
        # broken nothing else names Soul. The header is the real writer's, not a copy of it.
        _rspec = importlib.util.spec_from_file_location(
            "rules_copy", os.path.join(_HERE, "..", "tools", "rules-copy.py"))
        _rules = importlib.util.module_from_spec(_rspec)
        _rspec.loader.exec_module(_rules)

        def with_rules(name, text):
            d = os.path.join(tmp, name)
            os.makedirs(os.path.join(d, ".claude", "rules"))
            with open(os.path.join(d, ".claude", "rules", "soul.md"), "w", encoding="utf-8") as fh:
                fh.write(text)
            return d

        header = _rules.HEADER.format("4.0.0", "0" * 64)
        copied = with_rules("rulescopy", header + "# Project contract\n")
        with open(os.path.join(copied, "CLAUDE.md"), "w", encoding="utf-8") as fh:
            fh.write("# My app\n")
        os.symlink(os.path.join(tmp, "no-vault-here"), os.path.join(copied, ".soul"))
        if not _mod._is_soul_project(copied):
            failures.append("MISS: Soul's rules copy does not scope the gate (broken vault link)")

        # 18. ...but a soul.md Soul did not write must not: another tool's rules, or one
        # that only quotes the header further down.
        for name, text in (("rulesforeign", "# Soul\nKeep the soul of the product.\n"),
                           ("rulesquoted", "# Notes\n" + header)):
            if _mod._is_soul_project(with_rules(name, text)):
                failures.append(f"LEAK: a soul.md without Soul's header scoped the gate ({name})")

        # 19. ...nor the same file at $HOME, where .claude/rules/ is the user's global folder.
        fake_home, old_home = with_rules("ruleshome", header), os.environ.get("HOME")
        os.environ["HOME"] = fake_home
        try:
            if _mod._is_soul_project(fake_home):
                failures.append("LEAK: ~/.claude/rules/soul.md scoped the gate at $HOME")
        finally:
            if old_home is None:
                del os.environ["HOME"]
            else:
                os.environ["HOME"] = old_home

        # 20. Work in a subfolder belongs to the Soul project above it, up to the top of the repo and no
        # further, and never past a project that only keeps notes (review, 2026-12-22).
        repo = os.path.join(tmp, "subrepo")
        sub, notes, other = (os.path.join(repo, *q) for q in (("src", "deep"), ("notes",), ("vendored", "lib")))
        for q in (os.path.join(repo, ".git"), os.path.join(repo, ".soul"), sub, os.path.join(notes, ".soul"),
                  other, os.path.join(repo, "vendored", ".git")):
            os.makedirs(q)
        open(os.path.join(repo, ".soul", "witness.md"), "w").close()
        with open(os.path.join(notes, ".soul", "settings.md"), "w") as f:
            f.write("mode: notes\n")
        for d, want in ((repo, repo), (sub, repo), (notes, None), (other, None)):
            if _mod._soul_root(d) != want:
                failures.append(f"ROOT: {d} goes by {_mod._soul_root(d)}, not {want}")

        # ...outside a repo it is the folder alone, a broken .soul link ends the search, and the folders inside
        # ~/.claude are nobody's project, though ~ may be a git repo.
        loose, broken = os.path.join(tmp, "loose"), os.path.join(repo, "inner")
        fake = os.path.join(tmp, "fakehome")
        for q in (os.path.join(loose, ".soul"), os.path.join(loose, "a"), broken, os.path.join(fake, ".git"),
                  os.path.join(fake, ".claude", "skills", "x"), os.path.join(fake, ".soul"), os.path.join(fake, "work")):
            os.makedirs(q)
        for q in (loose, fake):
            open(os.path.join(q, ".soul", "witness.md"), "w").close()
        wants = [(loose, loose), (os.path.join(loose, "a"), None)]
        try:
            os.symlink(os.path.join(tmp, "gone"), os.path.join(broken, ".soul"))
            wants.append((broken, None))
        except OSError:
            pass  # Windows without the right to make links
        with mock.patch.dict(os.environ, {"HOME": fake, "USERPROFILE": fake}):
            for d, want in wants + [(fake, fake), (os.path.join(fake, "work"), None),
                                    (os.path.join(fake, ".claude", "skills", "x"), None)]:
                if _mod._soul_root(d) != want:
                    failures.append(f"ROOT: {d} goes by {_mod._soul_root(d)}, not {want}")

        # 21. The finish check itself acts from a subfolder.
        log = os.path.join(tmp, "t.jsonl")
        with open(log, "w") as f:
            for r in ({"type": "user", "message": {"role": "user", "content": "fix it"}},
                      {"type": "assistant", "message": {"role": "assistant", "content": [
                          {"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "x.py"}}]}},
                      {"type": "assistant", "message": {"role": "assistant", "content": [
                          {"type": "text", "text": "The task is complete."}]}}):
                f.write(json.dumps(r) + "\n")
        for d, want in ((sub, 2), (other, 0)):
            r = subprocess.run([sys.executable, os.path.join(_HERE, "pre-completion-verify.py")], capture_output=True, text=True,
                               input=json.dumps({"cwd": d, "transcript_path": log, "session_id": "s"}),
                               env=dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp))
            if r.returncode != want:
                failures.append(f"FINISH: from {d} the check exits {r.returncode}, not {want}: {r.stderr[:200]}")

    if failures:
        for f in failures:
            print(f"FAIL  {f}")
        sys.exit(1)
    print("PASS  21/21 — the scope fence holds, both store layouts scope, $HOME excluded, "
          "AGENTS.md scopes only on wired-Soul markers")


if __name__ == "__main__":
    main()
