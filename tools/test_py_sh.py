"""tools/py.sh: the launcher every Soul hook starts through.

Native Windows is stood in for by OS=Windows_NT and a `python3` that behaves like the
Microsoft Store placeholder (prints an advert, exits 49); the real one was run by hand on
Windows 11, 2026-12-14 (docs/release-decision.md, blocker 3).

Run: python3 tools/test_py_sh.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL = os.path.realpath(sys.executable)
SH = shutil.which("sh")
STORE = '#!/bin/sh\necho "Python was not found; run without arguments to install" >&2\nexit 49\n'


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "a plugin")  # a space, as in "Program Files"
        self.bin = os.path.join(tmp.name, "bin")
        self.project = os.path.join(tmp.name, "project")
        for d in (self.bin, self.project, os.path.join(self.root, "tools"),
                  os.path.join(self.root, "hooks")):
            os.makedirs(d)
        shutil.copy(os.path.join(ROOT, "tools", "py.sh"), os.path.join(self.root, "tools"))
        for rel in ("tools/echo.py", "hooks/secret-guard.py"):
            with open(os.path.join(self.root, rel), "w") as f:
                f.write("import os, sys\nprint(sys.argv[1:], sys.stdin.read(), "
                        "os.environ.get('WHO'), os.environ.get('PYTHONUTF8'))\nsys.exit(7)\n")
        os.symlink(shutil.which("grep"), os.path.join(self.bin, "grep"))

    def program(self, name, text):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def python(self, name, first=""):
        self.program(name, '#!/bin/sh\n{}WHO={} exec "{}" "$@"\n'.format(first, name, REAL))

    def run_it(self, *args, windows=True):
        env = {"PATH": self.bin, "CLAUDE_PROJECT_DIR": self.project}
        if windows:
            env["OS"] = "Windows_NT"
        return subprocess.run([SH, os.path.join(self.root, "tools", "py.sh"), *args], env=env,
                              input="in", capture_output=True, text=True)

    def test_arguments_input_and_exit_code_pass_through(self):
        self.python("python3")
        r = self.run_it("tools/echo.py", "a b", "", windows=False)
        self.assertEqual((r.returncode, r.stdout), (7, "['a b', ''] in python3 None\n"), r.stderr)
        r = self.run_it(os.path.join(self.root, "tools", "echo.py"), windows=False)
        self.assertEqual((r.returncode, r.stdout), (7, "[] in python3 None\n"), r.stderr)

    def test_windows_passes_over_the_store_placeholder_and_an_old_python(self):
        self.program("python3", STORE)
        self.program("python", "#!/bin/sh\nexit 1\n")  # what the version check gives on 2.7
        self.python("py", '[ "$1" = -3 ] || exit 9\nshift\n')
        r = self.run_it("tools/echo.py", "x")
        self.assertEqual((r.returncode, r.stdout), (7, "['x'] in py 1\n"), r.stderr)
        self.python("python")
        self.assertIn(" python 1", self.run_it("tools/echo.py").stdout)

    def test_no_python_is_said_once_and_only_where_soul_is_used(self):
        start = ("--hook", "hooks/secret-guard.py", "--session-start")
        for windows in (True, False):
            if windows:
                self.program("python3", STORE)
            else:
                os.unlink(os.path.join(self.bin, "python3"))
            r = self.run_it(*start, windows=windows)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
            os.makedirs(os.path.join(self.project, ".soul"))
            r = self.run_it(*start, windows=windows)
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            out = json.loads(r.stdout)
            self.assertIn("needs Python 3.8 or newer", out["systemMessage"])
            self.assertEqual(out["hookSpecificOutput"]["additionalContext"], out["systemMessage"])
            for other in (("hooks/secret-guard.py",), ("tools/echo.py", "session-start")):
                r = self.run_it("--hook", *other, windows=windows)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
            with open(os.path.join(self.project, ".soul", "settings.md"), "w") as f:
                f.write("# Settings\nmode: notes\n")
            self.assertEqual(self.run_it(*start, windows=windows).stdout, "")
            shutil.rmtree(os.path.join(self.project, ".soul"))

    def test_no_python_a_root_witness_file_counts_only_with_the_rules_line(self):
        start = ("--hook", "hooks/secret-guard.py", "--session-start")  # no python3 in self.bin
        for name, text in (("witness.md", "# Court notes\n"), ("CLAUDE.md", "See witness.md.\n")):
            with open(os.path.join(self.project, name), "w") as f:
                f.write(text)
        self.assertEqual(self.run_it(*start, windows=False).stdout, "")
        with open(os.path.join(self.project, "CLAUDE.md"), "a") as f:
            f.write("@~/soul-system/operations/CLAUDE.md\n")
        self.assertIn("needs Python 3.8", self.run_it(*start, windows=False).stdout)

    def test_a_tool_run_by_hand_without_python_fails_and_says_why(self):
        r = self.run_it("tools/echo.py", windows=False)
        self.assertEqual((r.returncode, r.stdout), (127, ""))
        self.assertIn("Soul cannot run tools/echo.py", r.stderr)

    def test_every_claude_hook_starts_through_it(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            commands = [h["command"] for groups in json.load(f)["hooks"].values()
                        for g in groups for h in g["hooks"]]
        self.assertTrue(commands)
        for c in commands:
            m = re.fullmatch(r'sh "\$\{CLAUDE_PLUGIN_ROOT\}/tools/py\.sh" --hook (\S+\.py)'
                             r'(?: [a-z-]+)?', c)
            self.assertTrue(m and os.path.isfile(os.path.join(ROOT, m.group(1))), c)

    def test_every_skill_that_runs_a_tool_says_how_on_windows(self):
        for name in sorted(os.listdir(os.path.join(ROOT, "skills"))):
            if name == "soul-workflow":  # its tools say themselves that they need Linux or macOS
                continue
            path = os.path.join(ROOT, "skills", name, "SKILL.md")
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                if re.search(r"python3\s+<(?:plugin-)?root>", text):
                    self.assertIn("tools/py.sh", text, name)

    def test_every_tool_a_skill_runs_switches_windows_python_to_utf8(self):
        named = set()
        for name in os.listdir(os.path.join(ROOT, "skills")):
            path = os.path.join(ROOT, "skills", name, "SKILL.md")
            if name != "soul-workflow" and os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    named.update(re.findall(r"(?:root>/|py\.sh )tools/([a-z-]+\.py)", f.read()))
        named.discard("x.py")  # the Windows note's stand-in
        self.assertGreater(len(named), 7)
        for tool in sorted(named):
            with open(os.path.join(ROOT, "tools", tool), encoding="utf-8") as f:
                self.assertIn("    winutf8.ensure()\n", f.read(), tool)


if __name__ == "__main__":
    unittest.main()
