"""Check instruction wiring preserves existing projects and detects stale paths.

Run: python3 -B -m unittest discover -s tools -p 'test_codex_project.py' -v
"""

from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("codex_project", Path(__file__).with_name("codex-project.py"))
wiring = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wiring)


class ProjectWiring(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name)

    def test_existing_instructions_and_claude_file_survive_idempotent_wiring(self):
        original = "# Project\n\nKeep the public API stable.\n"
        (self.project / "AGENTS.md").write_text(original)
        claude = self.project / "CLAUDE.md"
        claude.write_text("@existing/contract.md\n**Stage:** released\n")
        before = claude.read_bytes()
        target = wiring.wire(self.project)
        once = target.read_bytes()
        wiring.wire(self.project)
        self.assertEqual(once, target.read_bytes())
        self.assertTrue(target.read_text().startswith(original))
        self.assertEqual(claude.read_bytes(), before)
        self.assertTrue(wiring.status(self.project)["contract_matches_installed"])
        self.assertFalse((self.project / ".soul").exists())

    def test_override_is_active_and_base_instructions_are_untouched(self):
        base = self.project / "AGENTS.md"
        base.write_text("Base instructions\n")
        override = self.project / "AGENTS.override.md"
        override.write_text("Active instructions\n")
        self.assertEqual(wiring.wire(self.project), override)
        self.assertEqual(base.read_text(), "Base instructions\n")
        self.assertTrue(wiring.status(self.project)["contract_readable"])

    def test_crlf_content_outside_block_survives(self):
        target = self.project / "AGENTS.md"
        prefix = b"# Windows project\r\nKeep this spacing.  \r\n"
        target.write_bytes(prefix)
        wiring.wire(self.project)
        target.write_bytes(target.read_bytes() + b"\r\nTrailing rules.\r\n")
        wiring.wire(self.project)
        self.assertTrue(target.read_bytes().startswith(prefix))
        self.assertTrue(target.read_bytes().endswith(b"\r\nTrailing rules.\r\n"))

    def test_empty_override_does_not_hide_existing_base_rules(self):
        base = self.project / "AGENTS.md"
        base.write_text("Keep project rules active.\n")
        override = self.project / "AGENTS.override.md"
        override.write_text("\n\n")
        self.assertEqual(wiring.wire(self.project), base)
        self.assertTrue(base.read_text().startswith("Keep project rules active.\n"))
        self.assertEqual(override.read_text(), "\n\n")

    def test_malformed_markers_refuse_without_writing(self):
        target = self.project / "AGENTS.md"
        for text in (wiring.START, wiring.END, wiring.START * 2 + wiring.END * 2, wiring.END + wiring.START):
            target.write_text(text)
            with self.assertRaises(ValueError):
                wiring.wire(self.project)
            self.assertEqual(target.read_text(), text)

    def legacy_block(self, reference):
        target = self.project / "AGENTS.md"
        target.write_text(f"# Project\n{wiring.START}\nSoul contract: `{reference}`.\n"
                          f"{wiring.END}\nKeep this rule.\n")
        return target

    def test_legacy_missing_reference_is_migrated(self):
        self.assertEqual(wiring.status(self.project)["wiring"], "missing")
        missing = self.project / "missing.md"
        target = self.legacy_block(missing)
        self.assertEqual(wiring.status(self.project)["wiring"], "legacy")
        self.assertFalse(wiring.status(self.project)["contract_readable"])
        wiring.wire(self.project)
        self.assertEqual(wiring.status(self.project)["wiring"], "portable")
        self.assertNotIn(str(missing), target.read_text())
        self.assertTrue(target.read_text().startswith("# Project\n"))
        self.assertTrue(target.read_text().endswith("\nKeep this rule.\n"))

    def test_different_legacy_contract_is_stale(self):
        other = self.project / "old-contract.md"
        other.write_text("Old instructions\n")
        self.legacy_block(other)
        status = wiring.status(self.project)
        self.assertTrue(status["contract_readable"])
        self.assertFalse(status["contract_matches_installed"])
        self.assertIn("unknown", status["gate"])

    def test_symlink_is_not_followed_for_writes(self):
        other = self.project / "outside.md"
        other.write_text("Keep\n")
        (self.project / "AGENTS.md").symlink_to(other)
        with self.assertRaises(ValueError):
            wiring.wire(self.project)
        self.assertEqual(other.read_text(), "Keep\n")

    def test_source_repo_cannot_be_initialized(self):
        # Holds in the public tree too, where the record (witness.md, findings/,
        # ...) is absent: the check reads only tracked, public files.
        # On a copy of those files: a wiring bug must not write into this repo.
        copy = self.project / "source"
        for name in ("AGENTS.md", "SYSTEM-VERSION.md", "operations/CLAUDE.md",
                     ".claude-plugin/plugin.json"):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(wiring.ROOT / name, copy / name)
        before = (copy / "AGENTS.md").read_bytes()
        with self.assertRaises(ValueError):
            wiring.wire(copy)
        self.assertEqual((copy / "AGENTS.md").read_bytes(), before)

    def source_layout(self, name, plugin="soul-system"):
        """operations/CLAUDE.md, SYSTEM-VERSION.md and (unless plugin is None) a
        .claude-plugin/plugin.json with that name; no record of any kind."""
        repo = self.project / name
        (repo / "operations").mkdir(parents=True)
        (repo / "operations" / "CLAUDE.md").write_text("contract\n")
        (repo / "SYSTEM-VERSION.md").write_text("2\n")
        if plugin is not None:
            (repo / ".claude-plugin").mkdir()
            (repo / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": plugin}))
        return repo

    def test_source_repo_is_recognised_by_content_not_path(self):
        # The helper usually runs from the installed cache, where ROOT is never
        # the source checkout; a ROOT comparison guarded nothing there. No
        # findings/ and no .soul/: the record is private and may be absent.
        clone = self.source_layout("clone")
        self.assertTrue(wiring.is_source_repo(clone))
        with self.assertRaises(ValueError):
            wiring.wire(clone)
        self.assertFalse((clone / "AGENTS.md").exists())

    def test_broken_dot_soul_link_does_not_unrecognise_source_repo(self):
        repo = self.source_layout("broken")
        (repo / ".soul").symlink_to(self.project / "no-such-vault", target_is_directory=True)
        self.assertTrue(wiring.is_source_repo(repo))
        with self.assertRaises(ValueError):
            wiring.wire(repo)
        self.assertFalse((repo / "AGENTS.md").exists())

    def test_linked_worktree_of_source_repo_is_recognised(self):
        def git(cwd, *args):
            subprocess.run(["git", "-C", str(cwd), "-c", "user.name=Dev", "-c", "user.email=dev@example.com",
                            *args], check=True, capture_output=True)
        main = self.source_layout("main")
        git(main, "init", "-q", "-b", "main")
        git(main, "add", ".")
        git(main, "commit", "-qm", "layout")
        worktree = self.project / "wt"
        git(main, "worktree", "add", "-q", str(worktree))
        self.assertTrue(wiring.is_source_repo(worktree))
        with self.assertRaises(ValueError):
            wiring.wire(worktree)
        self.assertFalse((worktree / "AGENTS.md").exists())

    def test_adopting_project_with_findings_and_layout_is_not_source_repo(self):
        # Adopting projects carry empty findings/open/ folders, and one could
        # hold an operations/CLAUDE.md and a SYSTEM-VERSION.md of its own.
        for name, plugin in (("other", "my-project"), ("none", None), ("bad", None), ("list", None)):
            repo = self.source_layout(name, plugin)
            (repo / "findings" / "open").mkdir(parents=True)
            (repo / ".soul" / "findings" / "open").mkdir(parents=True)
            if name in ("bad", "list"):
                (repo / ".claude-plugin").mkdir()
                (repo / ".claude-plugin" / "plugin.json").write_text("{not json" if name == "bad" else "[]")
            self.assertFalse(wiring.is_source_repo(repo), name)
            self.assertEqual(wiring.wire(repo), repo / "AGENTS.md")

    def test_show_prints_the_exact_block_and_writes_nothing(self):
        out = io.StringIO()
        with redirect_stdout(out):
            target = wiring.wire(self.project, dry_run=True)
        self.assertFalse(target.exists())
        wiring.wire(self.project)
        written = target.read_text()
        block = written[written.index(wiring.START):written.index(wiring.END) + len(wiring.END)]
        self.assertIn(block, out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            wiring.wire(self.project, dry_run=True)
        self.assertIn("wiring is current", out.getvalue())

    def test_portable_block_survives_plugin_upgrade_and_removed_cache(self):
        cache = self.project / "cache"
        old = cache / "1.0"
        new = cache / "2.0"
        for root in (old, new):
            contract = root / wiring.CONTRACT
            contract.parent.mkdir(parents=True)
            contract.write_text(root.name)
        with patch.object(wiring, "ROOT", old):
            target = wiring.wire(self.project)
            before = target.read_bytes()
            self.assertNotIn(str(old).encode(), before)
        shutil.rmtree(old)
        with patch.object(wiring, "ROOT", new):
            status = wiring.status(self.project)
            self.assertEqual(status["contract"], str(new / wiring.CONTRACT))
            self.assertTrue(status["contract_matches_installed"])
            wiring.wire(self.project)
        self.assertEqual(target.read_bytes(), before)

    def test_missing_installed_contract_prevents_wiring(self):
        with patch.object(wiring, "ROOT", self.project / "missing-plugin"):
            with self.assertRaises(OSError):
                wiring.wire(self.project)
        self.assertFalse((self.project / "AGENTS.md").exists())


if __name__ == "__main__":
    unittest.main()
