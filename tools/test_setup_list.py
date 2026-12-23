"""The settings screen: one table (setup_list.py), the list, the short reply, and the save.

FENCE: every hook that runs and every saved answer has a line in the table, so a new feature cannot
be on without being seen. A reply that is half understood saves nothing. A project that is not set
up yet is not written to before the AI carries the save out. Where the notes live is never picked
for the owner. The panel's module says the same groups and command as the table and the skill.

Run: python3 tools/test_setup_list.py
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import setup_list as L  # noqa: E402

_spec = importlib.util.spec_from_file_location("init_status", os.path.join(HERE, "init-status.py"))
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
TOOL = os.path.join(HERE, "init-status.py")
GIT = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def text_of(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class Table(unittest.TestCase):
    def test_every_hook_and_saved_answer_is_named(self):
        ran = {"./" + m[2:] for m in json.loads(text_of("hooks", "hooks.json"))["modules"]}
        for groups in json.loads(text_of("hooks", "hooks.json"))["hooks"].values():
            ran |= {h["command"].split("--hook ")[1] for g in groups for h in g["hooks"]}
        self.assertEqual(ran, set(L.COVERS), "a hook with no line in setup_list.COVERS, or a line with no hook")
        known = {s["key"] for s in L.SETTINGS} | {a["key"] for a in L.ALWAYS} | {"settings"}
        self.assertLessEqual(set(L.COVERS.values()), known)
        self.assertEqual(set(T.KEYS), {s["key"] for s in L.SETTINGS} | set(L.NOT_LISTED))

    def test_entries_are_whole(self):
        for s in L.SETTINGS:
            with self.subTest(s["key"]):
                self.assertIn(s["group"], [g for g, _ in L.GROUPS])
                self.assertTrue(2 <= len(s["choices"]) <= 4)
                self.assertTrue(all(all(c) for c in s["choices"]))
                self.assertIn(s["default"], [None] + [v for v, _, _ in s["choices"]])
                for v, _, _ in s["choices"]:  # what the list offers can be saved
                    if (s["key"], v) not in (("history-scan", "yes"), ("plan", "ask")):
                        self.assertEqual(T.validate(s["key"], v), v)
        self.assertIsNone(L.get("record")["default"])

    def test_old_and_new_names(self):
        self.assertEqual(L.resolve(["secret", "guard", "stage", "How", "settled", "it", "is"]), ["guard", "stage", "stage"])
        self.assertEqual(L.resolve(["hand-commit", "hooks", "upkeep", "lead"]), ["hand-hooks", "upkeep", "lead"])
        self.assertEqual(L.resolve(["Check", "the", "AI's", "commits"]), ["guard"])

    def test_the_panel_and_the_skill_agree(self):
        panel, skill = text_of("hooks", "panel.tsx"), text_of("skills", "soul-init", "SKILL.md")
        for g, title in L.GROUPS:
            self.assertIn("['{}', '{}']".format(g, title), panel)
        self.assertIn("command: 'soul-system:soul-init'", panel)
        self.assertIn("`go`, with or without `key=value` pairs", skill)
        self.assertNotRegex(skill, r"\bpreview\b(?!`)")  # Claude Code 2.1.339 took option previews away
        for s in L.SETTINGS:  # each one's carrying out is described
            if s["key"] != "plan":
                self.assertIn("**`{}`**".format(s["key"]), text_of("skills", "soul-init", "details.md"))


def fake(**over):
    rows = [{"n": L.number(s["key"]), "key": s["key"], "group": s["group"], "name": s["name"], "shown": 0,
             "note": "", "fixed": "", "ask": False, "repair": False,
             "choices": [{"value": v, "letter": "abcd"[i], "label": label, "help": what}
                         for i, (v, label, what) in enumerate(s["choices"])]} for s in L.SETTINGS]
    for r in rows:
        r.update(over.get(r["key"].replace("-", "_"), {}))
    return {"title": "p", "fresh": False, "blocked": "", "top": [], "rows": rows, "always": [["Start page", "x"]],
            "also": [], "look": [], "repairs": False}


class Reply(unittest.TestCase):
    def test_understood(self):
        for said, want in (("ok", {}), ("OK.", {}), ("yes, save", {}), ("6a 9b", {"hand-hooks": "yes", "stage": "prototype"}),
                           ("6a, 9b.", {"hand-hooks": "yes", "stage": "prototype"}), ("9 b", {"stage": "prototype"}),
                           ("ok 9b", {"stage": "prototype"}), ("6A and 9=B", {"hand-hooks": "yes", "stage": "prototype"}),
                           ("10b", {"line-endings": "no"})):
            with self.subTest(said):
                self.assertEqual(L.parse(said, fake()), ("save", want))
        for said in ("no", "Cancel", "not now"):
            self.assertEqual(L.parse(said, fake()), ("no", None))
        for said, want in (("? 9", ["stage"]), ("?9 6", ["stage", "hand-hooks"]), ("explain 9", ["stage"]), ("9?", ["stage"])):
            self.assertEqual(L.parse(said, fake()), ("explain", want))
        self.assertEqual(len(L.parse("?", fake())[1]), len(L.SETTINGS))

    def test_refused_whole(self):
        for said in ("6a and the weather", "make it a prototype", "6", "6e", "12a", "6a 6b", "", "ok but not the last",
                     "nope 6a", "6ab", "6a9b", "? 40"):
            with self.subTest(said), self.assertRaises(L.Refuse):
                L.parse(said, fake())
        with self.assertRaisesRegex(L.Refuse, "cannot be changed here"):
            L.parse("5a", fake(guard={"fixed": "Off in Codex."}))

    def test_the_list(self):
        text = L.render(fake(record={"shown": None}))
        for s in L.SETTINGS:
            self.assertRegex(text, r"(?m)^{} {}: ".format(L.number(s["key"]), re.escape(s["name"])))
        self.assertIn("your choice", text)
        self.assertIn("Private vault: A private repo of yours", text)  # nothing picked: every choice explained
        self.assertNotIn("\u26a0", text)
        self.assertIn("**1 Where the notes live:**", L.render(fake(), md=True))
        self.assertNotIn("Reply", L.render(dict(fake(), blocked="Broken link.")))


class Save(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="soul-setup-list-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        self.env = dict(GIT, HOME=home, XDG_CONFIG_HOME=home, SOUL_INIT_NO_GH="1", CLAUDE_PLUGIN_DATA=home)
        self.env.pop("CLAUDE_PROJECT_DIR", None)
        self.env.pop("CODEX_HOME", None)
        self.env.pop("CLAUDE_CODE_ENTRYPOINT", None)

    def project(self, name, set_up=False):
        p = os.path.join(self.tmp, name)
        os.makedirs(p)
        self.git(p, "init", "-q")
        self.put(p, "README.md", "x\n")
        if set_up:
            self.put(p, ".soul/witness.md", "# Witness log\n")
            self.put(p, ".soul/ideas.md", "# Ideas\n")
            self.put(p, ".gitignore", ".soul/handoff.md\n.soul/events.jsonl\n")
            self.put(p, ".gitattributes", "* text=auto eol=lf\n")
            self.put(p, ".soul/settings.md", "names:         none         2026-12-01\nupkeep:        on           2026-12-01\n"
                     "hand-hooks:    no           2026-12-01\nhistory-scan:  declined     2026-12-01\n")
            subprocess.run([sys.executable, os.path.join(HERE, "rules-copy.py"), "write", p], env=self.env, capture_output=True)
        self.git(p, "add", "-A")
        self.git(p, "commit", "-qm", "x")
        return p

    def git(self, p, *a):
        return subprocess.run(["git", "-C", p, *a], env=self.env, capture_output=True, text=True)

    def put(self, p, rel, text):
        os.makedirs(os.path.dirname(os.path.join(p, rel)), exist_ok=True)
        with open(os.path.join(p, rel), "w", encoding="utf-8") as f:
            f.write(text)

    def run_tool(self, *a, stdin=None):
        return subprocess.run([sys.executable, TOOL, *a], env=self.env, capture_output=True, text=True, input=stdin)

    def answers(self, p):
        try:
            with open(os.path.join(p, ".soul", "settings.md"), encoding="utf-8") as f:
                return dict(re.findall(r"(?m)^([a-z-]+):\s+(\S+)", f.read()))
        except OSError:
            return {}

    def test_a_new_project(self):
        p = self.project("new")
        r = self.run_tool("reply", p, "ok")
        self.assertIn("1a In git or 1b Private vault or 1c This computer", r.stdout)
        out = json.loads(self.run_tool("save", p, "record=git", "stage=prototype").stdout)
        self.assertTrue(out["go"].startswith("go record=git "))
        self.assertIn(" stage=prototype", out["go"])
        self.assertIn(" upkeep=on", out["go"])
        self.assertNotIn("guard", out["go"])  # the default, and nothing to carry out
        self.assertFalse(os.path.exists(os.path.join(p, ".soul")), "written before the AI carries it out")

    def test_plain_answers_are_written_by_code(self):
        p = self.project("set", set_up=True)
        r = self.run_tool("reply", p, "2b", "5b", "3c", "4b")
        self.assertIn("Saved. Save by itself: Off", r.stdout)
        self.assertIn("commit it with your work", r.stdout)
        self.assertNotIn("Left for you", r.stdout)
        have = self.answers(p)
        self.assertEqual([have[k] for k in ("upkeep", "guard", "upkeep-step", "plan", "stage")],
                         ["off", "off", "400000", "off", "not-now"])
        text = self.run_tool("list", p).stdout
        self.assertIn("2 Save by itself: a On \u00b7 \u2705 b Off", text)
        self.assertIn("The default is On.", text)
        self.run_tool("reply", p, "4a")  # offer again: no line is what makes /soul-handoff offer one
        self.assertNotIn("plan", self.answers(p))
        before = self.answers(p)
        self.assertIn("Nothing to change", self.run_tool("reply", p, "ok").stdout)
        self.assertEqual(self.answers(p), before)

    def test_work_goes_on_to_the_ai(self):
        p = self.project("work", set_up=True)
        r = self.run_tool("reply", p, "9b 2b")
        self.assertIn("exactly this: go stage=prototype", r.stdout)
        self.assertNotIn("upkeep=", r.stdout)  # written already
        self.assertNotIn("stage", self.answers(p))  # saved when the work is done
        out = json.loads(self.run_tool("save", p, "record=local").stdout)
        self.assertEqual(out["go"], "go record=local")
        r = self.run_tool("save", p, "record=moon")
        self.assertEqual((r.returncode, "nothing saved" in r.stderr), (2, True))

    def test_windows_line_endings_are_noticed(self):
        p = self.project("eol", set_up=True)
        with open(os.path.join(p, "README.md"), "wb") as f:
            f.write(b"x\r\n")
        self.assertIn("still have Windows line endings", self.run_tool("list", p).stdout)
        self.assertEqual(json.loads(self.run_tool("save", p).stdout)["go"], "go line-endings=yes")

    def test_nothing_on_no_or_nonsense(self):
        p = self.project("no", set_up=True)
        before = self.answers(p)
        for said in ("no", "9b perhaps", "? 9"):
            self.run_tool("reply", p, said)
        self.assertEqual(self.answers(p), before)
        self.assertIn("**b Prototype**", self.run_tool("reply", p, "? 9").stdout)

    def test_codex_says_what_differs(self):
        p = self.project("codex", set_up=True)
        text = self.run_tool("list", p, "--codex").stdout
        self.assertRegex(text, r"5 Check the AI's commits: Off in Codex until you add two lines")
        self.assertIn("adds a short Soul block to AGENTS.md", text)
        self.assertIn("cannot be changed here", self.run_tool("reply", "--codex", p, "5a").stdout)
        self.put(self.env["HOME"], ".codex/config.toml", 'x = "/data/soul-guard-hooks-1"\n')
        self.assertIn("5 Check the AI's commits: \u2705 a On", self.run_tool("list", p, "--codex").stdout)

    def test_the_prompt_hook(self):
        p = self.project("hook")
        self.put(p, "sub/x", "")
        ask = lambda prompt: self.run_tool("prompt-hook", stdin=json.dumps({"prompt": prompt, "cwd": p})).stdout
        for typed in ("/soul-init", "/soul-system:soul-init", "$soul-system:soul-init"):
            out = json.loads(ask(typed))
            self.assertTrue(out["systemMessage"].startswith("Soul settings \u00b7 hook"))
            self.assertIn("init-status.py reply", out["hookSpecificOutput"]["additionalContext"])
        self.env["CLAUDE_CODE_ENTRYPOINT"] = "sdk-cli"  # claude -p shows no hook message
        out = json.loads(ask("/soul-init"))
        self.assertNotIn("systemMessage", out)
        self.assertIn("print the list below", out["hookSpecificOutput"]["additionalContext"])
        del self.env["CLAUDE_CODE_ENTRYPOINT"]
        self.assertNotIn("systemMessage", json.loads(ask("/soul-init show")))
        for quiet in ("/soul-init go record=git", "/soul-init revisit stage", "paint the wall", "see /soul-init"):
            self.assertEqual(ask(quiet), "")

    def view(self, p):
        return json.loads(self.run_tool("list", "--json", p).stdout)

    def row(self, p, key):
        return next(r for r in self.view(p)["rows"] if r["key"] == key)

    def test_an_off_is_carried_out_or_kept(self):  # review, 2026-12-23
        p = self.project("off", set_up=True)
        self.put(p, ".gitattributes", "* text=auto eol=lf\n")
        self.git(p, "add", "-A")
        self.git(p, "commit", "-qm", "rule")
        self.put(p, "README.md", "# x\r\n")
        self.run_tool("save", p, "line-endings=no")
        self.assertIn("line-endings", self.answers(p))
        self.assertEqual(self.row(p, "line-endings")["shown"], 1)
        self.assertFalse(self.row(p, "line-endings")["repair"])
        for name in ("pre-commit", "commit-msg", "pre-push"):
            self.put(p, ".git/hooks/" + name, "#!/bin/sh\n# {}\n".format(T.HOOK_MARK))
        self.assertIn("hand-hooks=no", json.loads(self.run_tool("save", p, "hand-hooks=no").stdout)["go"])

    def test_the_save_says_each_answer_it_wrote(self):
        p = self.project("said", set_up=True)
        self.put(p, ".soul/settings.md", "record:  git  2026-12-23\n")
        out = json.loads(self.run_tool("save", p).stdout)
        kept = [k for k in self.answers(p) if k != "record"]
        self.assertTrue(kept)
        self.assertEqual(len([x for x in out["said"] if ": commit it" not in x]), len(kept), out)

    def test_an_answer_not_understood_is_replaced(self):
        p = self.project("odd", set_up=True)
        odd = {"guard": "no", "upkeep-step": "200k", "names": "maybe", "stage": "beta" + "x" * 300}
        self.put(p, ".soul/settings.md", "record:  git  2026-12-23\n" + "".join(
            "{}:  {}  2026-12-23\n".format(k, v) for k, v in odd.items()))
        self.assertIn("not understood", self.row(p, "stage")["note"])
        self.assertLess(len(self.row(p, "stage")["note"]), 200)
        self.assertNotIn("your own Stage line", self.row(p, "stage")["note"])
        self.run_tool("save", p)
        for r in self.view(p)["rows"]:
            self.assertNotIn("not understood", r["note"], r["key"])
        self.put(p, ".soul/settings.md", "record:  git  2026-12-23\nupkeep:  OFF  2026-12-23\nupkeep-step:  30000  2026-12-23\n")
        self.assertNotIn("not understood", self.row(p, "upkeep")["note"] + self.row(p, "upkeep-step")["note"])
        self.put(p, ".soul/settings.md", "record:  git  2026-12-23\nupkeep-step:  \u00b2  2026-12-23\n")
        self.assertEqual(self.run_tool("list", p).returncode, 0)

    def test_pasted_html_does_not_hold_a_prompt_up(self):
        at = time.monotonic()
        for text in ("<tr>" + "<td></td>" * 5000 + "</tr> why does /soul-init", "<" * 50000, "<a>" * 20000):
            self.assertIsNone(T.typed_init(text))
        self.assertLess(time.monotonic() - at, 1)
        for text in ("/soul-init", "$soul-init show", "<command-name>/soul-system:soul-init</command-name>",
                     "<command-message>soul-init</command-message>\n<command-name>/soul-init</command-name>"):
            self.assertTrue(T.typed_init(text), text)
        self.assertEqual(T.typed_init("/soul-init revisit stage")["args"], "revisit stage")

    def test_a_reason_nobody_saw_is_told(self):
        p = self.project("broken")
        os.symlink("/nowhere/at/all", os.path.join(p, ".soul"))
        r = subprocess.run([sys.executable, TOOL, "prompt-hook"], input=json.dumps({"prompt": "/soul-init show", "cwd": p}),
                           capture_output=True, text=True, env=GIT)
        out = json.loads(r.stdout)
        self.assertNotIn("systemMessage", out)
        self.assertNotIn("already shown", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("tell them", out["hookSpecificOutput"]["additionalContext"])

    def test_codex_shows_the_list_before_the_model(self):
        p = self.project("cx")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "codex.py")], env=self.env, text=True, capture_output=True,
                           input=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "$soul-system:soul-init", "cwd": p,
                                             "session_id": "s", "turn_id": "t"}))
        self.assertIn("Off in Codex", json.loads(r.stdout)["systemMessage"])
        self.assertIn("reply --codex", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])
        self.assertIn("UserPromptSubmit", json.loads(text_of("hooks", "codex.json"))["hooks"])

    def test_windows_without_python(self):
        bins = os.path.join(self.tmp, "bin")
        os.makedirs(bins)
        os.symlink(shutil.which("cat"), os.path.join(bins, "cat"))
        env = {"PATH": bins, "OS": "Windows_NT"}
        ask = lambda prompt: subprocess.run([shutil.which("sh"), os.path.join(HERE, "py.sh"), "--hook", "tools/init-status.py", "prompt-hook"],
                                            env=env, input=json.dumps({"prompt": prompt}), capture_output=True, text=True).stdout
        self.assertIn("needs Python 3.8", json.loads(ask("/soul-init"))["systemMessage"])
        self.assertEqual(ask("paint the wall"), "")


if __name__ == "__main__":
    unittest.main()
