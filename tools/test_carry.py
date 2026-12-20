#!/usr/bin/env python3
"""Behaviour tests for what carries from one session to the next: tools/promises.py,
tools/brief.py and tools/save.py, each run the way a session or a hook runs it.

FENCES: the promises are put beside a request, with the order compare, ask, change
(SOUL-303: Soul built on a promised spot and said so afterwards); a hand-edited list still
works; a promise let go leaves the list but not the file; nothing is printed outside a Soul
project, in a notes-only project, or for a slash command; the brief never passes the
harness's limit and never fails a session start; a save keeps what the owner is still owed,
refuses rather than writes a bad file, and lists exactly the entries added since the last one.

Run: python3 tools/test_carry.py  (exit 0 = PASS)
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = "Keep the middle clear, a big tree goes there later."


def run(tool, *args, stdin="", env=None, cwd=None):
    e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    e.update(env or {})
    return subprocess.run([sys.executable, os.path.join(TOOLS, tool), *args], input=stdin, env=e,
                          cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def entry(n, what="x", status="Open"):
    return "\nID:          T-{:03d}\nWHEN:        2026-12-20\nWHAT:        {}\nSTATUS:      {}\n".format(n, what, status)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name
        self.put(".soul/witness.md", "# Witness log\n" + entry(1, "The park has a path."))

    def put(self, rel, text):
        p = os.path.join(self.d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def get(self, rel):
        with open(os.path.join(self.d, rel), encoding="utf-8") as f:
            return f.read()

    def hook(self, tool, mode, **data):
        r = run(tool, mode, stdin=json.dumps(dict({"cwd": self.d}, **data)))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout) if r.stdout.strip() else None

    def beside(self, prompt="Put a fountain in the middle."):
        out = self.hook("promises.py", "prompt-hook", prompt=prompt)
        return out and out["hookSpecificOutput"]["additionalContext"]


class Promises(Case):
    def test_shown_beside_a_request_with_the_order(self):
        run("promises.py", "add", self.d, TREE)
        text = self.beside()
        self.assertIn(TREE, text)
        self.assertLess(text.index("Before you change anything"), text.index("change nothing yet"))
        self.assertLess(text.index("change nothing yet"), text.index("ask one question"))

    def test_empty_list_asks_only_to_record(self):
        text = self.beside()
        self.assertIn("record their exact words", text)
        self.assertNotIn("Before you change anything", text)

    def test_silent_where_it_must_be(self):
        run("promises.py", "add", self.d, TREE)
        self.assertIsNone(self.beside("/soul-next"))
        self.assertIsNone(self.beside("<task-notification>done</task-notification>"))
        self.assertIsNone(self.beside("  "))
        self.put(".soul/settings.md", "mode: notes\n")
        self.assertIsNone(self.beside())
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(self.hook("promises.py", "prompt-hook", prompt="hi", cwd=other))

    def test_bad_input_never_fails_a_request(self):
        r = run("promises.py", "prompt-hook", stdin="not json")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_hand_edited_list(self):
        self.put(".soul/promises.md", "my own heading\n\n* never blue\n  in the beds\n- fenced\n\n## Let go\n- old one\n")
        self.assertEqual(run("promises.py", "list", self.d).stdout, "1. never blue in the beds\n2. fenced\n")

    def test_let_go_leaves_the_list_and_stays_in_the_file(self):
        run("promises.py", "add", self.d, TREE)
        run("promises.py", "add", self.d, "No blue flowers.")
        self.assertEqual(run("promises.py", "drop", self.d, "1", "forget the tree").returncode, 0)
        self.assertEqual(run("promises.py", "list", self.d).stdout.count("\n"), 1)
        run("promises.py", "add", self.d, "Lamps beside paths.")  # a later write keeps it
        self.assertIn("forget the tree", self.get(".soul/promises.md"))
        self.assertNotIn(TREE, self.beside())

    def test_refusals_change_nothing(self):
        run("promises.py", "add", self.d, TREE)
        before = self.get(".soul/promises.md")
        for args in (("drop", self.d, "2", "x"), ("drop", self.d, "1", " "), ("add", self.d, '""'), ("drop", self.d, "one", "x")):
            self.assertEqual(run("promises.py", *args).returncode, 1, args)
        self.assertEqual(run("promises.py", "add", self.d, TREE.upper()).stdout, "already on the list\n")
        self.assertEqual(self.get(".soul/promises.md"), before)

    def test_a_very_long_list_says_what_it_left_out(self):
        self.put(".soul/promises.md", "".join("- promise {} {}\n".format(i, "x" * 200) for i in range(60)))
        text = self.beside()
        self.assertLess(len(text), 6000)
        self.assertIn("more in .soul/promises.md", text)


class Brief(Case):
    def start(self, source="startup"):
        return self.hook("brief.py", "session-start", source=source)

    def text(self):
        return self.start()["hookSpecificOutput"]["additionalContext"]

    def test_says_where_it_stands(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20 10:00\n\nNOW: The stream is in.\n\nNEXT: build the bridge\n")
        out = self.start()
        self.assertIn("build the bridge", out["systemMessage"])
        for want in ("The stream is in.", "T-001 The park has a path.", "1 still open"):
            self.assertIn(want, out["hookSpecificOutput"]["additionalContext"])

    def test_old_layout_next_step(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-20\nNEXT-SESSION FOCUS: none given\n"
                 "NEXT STEP:          plant the tree [read]\nNEW ENTRIES:        none\n")
        self.assertIn("next: plant the tree", self.start()["systemMessage"])
        self.assertNotIn("FOCUS", self.start()["systemMessage"])

    def test_silent_on_resume_summary_and_elsewhere(self):
        self.assertIsNone(self.start("resume"))
        self.assertIsNone(self.start("compact"))
        self.assertIsNotNone(self.start("clear"))
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(self.hook("brief.py", "session-start", source="startup", cwd=other))

    def test_missing_files_and_later_commits(self):
        git = lambda *a: subprocess.run(["git", "-C", self.d, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                         "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
        self.put(".soul/handoff.md", "# Handoff \u2014 2020-01-01 10:00\nNOW: see `gone.py`, `.soul/witness.md` and `*.md`\n")
        git("init", "-q"); git("add", "-A"); git("commit", "-qm", "later work")
        self.put("new.txt", "x")
        text = self.text()
        self.assertIn("not found: gone.py\n", text)
        self.assertIn("later work", text)
        self.assertIn("Uncommitted: 1 file ", text)

    def test_stays_under_the_limit(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\n" + "NOW: " + ("word " * 20 + "\n") * 400)
        self.put(".soul/witness.md", "".join(entry(i, "long " * 400) for i in range(1, 60)))
        text = self.text()
        self.assertLess(len(text), 10000)
        self.assertIn("cut here", text)


class Save(Case):
    def save(self, notes):
        return run("save.py", self.d, stdin=notes)

    def test_writes_and_lists_only_what_is_new(self):
        self.assertEqual(self.save("NOW: one.\nNEXT: two\n").returncode, 0)
        self.assertIn("NEW ENTRIES: T-001\n", self.get(".soul/handoff.md"))
        with open(os.path.join(self.d, ".soul/witness.md"), "a", encoding="utf-8") as f:
            f.write(entry(2))
        r = self.save("NOW: later.\n")
        self.assertIn("Added T-002", r.stdout)
        self.assertNotIn("T-001", r.stdout)
        self.assertIn("NEW ENTRIES: T-002\n", self.get(".soul/handoff.md"))
        self.save("NOW: again.\n")
        self.assertIn("NEW ENTRIES: none\n", self.get(".soul/handoff.md"))
        self.assertIn("NOW: later.", self.get(".ai/handoff-before.md"))

    def test_keeps_what_is_owed_until_told(self):
        self.save("NOW: one.\nOWED: the owner picks a colour\nRUNNING:\n- a render, log x\n- a test\n")
        r = self.save("NOW: two.\n")
        self.assertIn("kept OWED", r.stdout)
        for want in ("the owner picks a colour", "- a render, log x\n- a test"):
            self.assertIn(want, self.get(".soul/handoff.md"))
        self.save("NOW: three.\nOWED: none\nRUNNING: none\n")
        self.assertNotIn("kept", self.save("NOW: four.\n").stdout)

    def test_carries_open_gates_from_the_old_layout(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\nOPEN GATES:  the flood height is unknown [read]\n"
                 "RUNNING:     none\nNEXT STEP:   x\nNEW ENTRIES: T-001\n")
        self.save("NOW: one.\n")
        text = self.get(".soul/handoff.md")
        self.assertIn("OWED: the flood height is unknown", text)
        self.assertNotIn("RUNNING", text)
        self.assertIn("NEW ENTRIES: none", text)

    def test_names_what_it_has_no_place_for(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\nNEXT STEP:   x\nLIVE AL: none open\n"
                 "HELD BY THE OWNER (do not act):\n  - the colour question\nRUNNING: none\nAFTER THAT: none\n")
        r = self.save("NOW: one.\n")
        self.assertIn("not carried over: HELD BY THE OWNER. ", r.stdout)
        self.assertNotIn("not carried", self.save("NOW: one.\nOWED: the colour question\n").stdout)
        self.assertIn("the colour question", self.get(".ai/handoff-before.md"))
        self.assertIn("HELD BY THE OWNER", self.get(".ai/handoff-before.md"))

    def test_refuses_and_leaves_the_old_file(self):
        self.save("NOW: good.\n")
        before = self.get(".soul/handoff.md")
        for bad in ("", "hello\nNOW: x", "NEXT: x", "NOW: a\nNOW: b", "NOW: a\n" + "line\n" * 200):
            r = self.save(bad)
            self.assertEqual((r.returncode, r.stdout), (1, ""), bad[:20])
            self.assertIn("nothing written", r.stderr)
        self.assertEqual(self.get(".soul/handoff.md"), before)

    def test_what_is_saved_is_what_the_next_session_gets(self):
        self.save("NOW: the bridge is half built.\nNEXT: finish the bridge\nOWED: which colour?\n")
        out = self.hook("brief.py", "session-start", source="startup")
        self.assertIn("next: finish the bridge", out["systemMessage"])
        self.assertIn("which colour?", out["hookSpecificOutput"]["additionalContext"])


class Home(Case):
    def page(self):
        r = run("home.py", self.d)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return self.get(".ai/soul-home.html")

    def test_shows_what_waits_and_what_is_kept(self):
        run("promises.py", "add", self.d, TREE)
        r = run("save.py", self.d, stdin="NOW: one.\nNEXT: plant it\nOWED:\n- which colour?\n- how tall?\n")
        self.assertIn("soul-home.html", r.stdout)
        page = self.get(".ai/soul-home.html")
        for want in ("Waiting for you", "<li>which colour?</li><li>how tall?</li>", TREE, "plant it", "The park has a path."):
            self.assertIn(want, page)
        run("save.py", self.d, stdin="NOW: one.\nOWED: none\n")
        self.assertIn("Nothing is waiting for you", self.page())

    def test_old_layout(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-20\nNEXT-SESSION FOCUS: none given\n"
                 "WHERE WE ARE (run `git status`): all well\nOPEN GATES:  one [read]\n             two [read]\n"
                 "NEXT STEP:   plant it [read]\nNEW ENTRIES: none\n")
        page = self.page()
        for want in ("<li>all well</li>", "<li>one</li><li>two</li>", "<li>plant it</li>"):
            self.assertIn(want, page)
        self.assertNotIn("FOCUS", page)

    def test_record_text_cannot_run_as_code(self):
        bad = "<script>alert(1)</script><img src=x onerror=alert(1)>"
        self.put(".soul/witness.md", "# W\n" + entry(1, bad))
        self.put(".soul/promises.md", "- " + bad + "\n")
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\nNOW: " + bad + "\nOWED: " + bad + "\n")
        page = self.page()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("&lt;script&gt;alert"), 4)


class Note(Case):
    def note(self, mode, text, *more):
        return run("note.py", self.d, mode, *more, stdin=text)

    def test_next_id_date_and_layout(self):
        r = self.note("witness", "WHAT: The bridge is in. The owner: \"good\".\nTYPE: Decision\nFILES: a.py\n")
        self.assertIn("Added T-002 to .soul/witness.md", r.stdout)
        text = self.get(".soul/witness.md")
        self.assertIn("ID:          T-002\nWHEN:        20", text)
        self.assertIn("The park has a path.", text)
        self.assertIn("Added T-I001 to .soul/ideas.md", self.note("idea", "A pump\nquiet\n").stdout)
        self.assertIn("Added T-I002", self.note("idea", "Another\n").stdout)
        ok = run("witness-status.py", self.d)
        self.assertIn("T-002", ok.stdout + self.get(".soul/witness.md"))
        self.assertIn("2 open", run("ideas-status.py", self.d).stdout)

    def test_keeps_each_layout_and_line_ending(self):
        for old, want in (("- **T-I004** \u2014 x\n  STATUS:    Raw\n", "- **T-I005** \u2014 new"),
                          ("```\nID:        T-I004\nSTATUS:    Raw\nIDEA:      x\n```\n", "ID:        T-I005"),
                          ("## T-I004 \u2014 x\nSTATUS:    Raw\n", "## T-I005 \u2014 new")):
            self.put(".soul/ideas.md", "# Ideas\n\n" + old)
            self.note("idea", "new\n")
            self.assertIn(want, self.get(".soul/ideas.md"))
            self.assertIn("2 open", run("ideas-status.py", self.d).stdout)
        p = os.path.join(self.d, ".soul", "ideas.md")
        with open(p, "wb") as f:
            f.write(b"# Ideas\r\n\r\n## T-I001 x\r\nSTATUS:    Raw")
        self.note("idea", "new\nmore\n")
        with open(p, "rb") as f:
            self.assertNotRegex(f.read(), rb"(?<!\r)\n")

    def test_refusals_write_nothing(self):
        before = self.get(".soul/witness.md")
        for bad in ("", "WHAT: x\n", "WHAT: x\nTYPE: Idea\n", "TYPE: Work\n", "WHAT: x\nTYPE: Result\n",
                    "WHAT: " + "long " * 40 + "\nTYPE: Work\n", "WHAT: a\nWHAT: b\nTYPE: Work\n"):
            self.assertEqual(self.note("witness", bad).returncode, 1, bad[:30])
        self.assertEqual(self.note("idea", "  \n").returncode, 1)
        self.assertEqual(self.get(".soul/witness.md"), before)
        self.assertFalse(os.path.exists(os.path.join(self.d, ".soul/ideas.md")))

    def test_never_starts_a_record_or_touches_the_owners_file(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertEqual(run("note.py", other, "idea", stdin="x\n").returncode, 3)
            with open(os.path.join(other, "ideas.md"), "w") as f:
                f.write("my own ideas\n")
            self.assertEqual(run("note.py", other, "idea", stdin="x\n").returncode, 3)
            self.assertEqual(run("note.py", other, "idea", "--code", "PARK", stdin="x\n").returncode, 3)
            with open(os.path.join(other, "ideas.md")) as f:
                self.assertEqual(f.read(), "my own ideas\n")
            self.assertEqual(os.listdir(other), ["ideas.md"])

    def test_a_new_project_needs_a_code_once(self):
        self.put(".soul/witness.md", "# Witness log\n")
        self.assertEqual(self.note("idea", "x\n").returncode, 3)
        self.assertEqual(self.note("idea", "x\n", "--code", "SOUL").returncode, 2)
        self.assertIn("PARK-I001", self.note("idea", "x\n", "--code", "PARK").stdout)
        self.assertIn("PARK-001", self.note("witness", "WHAT: y.\nTYPE: Work\n").stdout)

    def test_many_sessions_at_once_lose_nothing(self):
        ps = [subprocess.Popen([sys.executable, os.path.join(TOOLS, "note.py"), self.d, "idea"], stdin=subprocess.PIPE,
                               stdout=subprocess.DEVNULL, text=True) for _ in range(6)]
        for i, p in enumerate(ps):
            p.stdin.write("idea {}\n".format(i)); p.stdin.close()
        self.assertEqual([p.wait() for p in ps], [0] * 6)
        text = self.get(".soul/ideas.md")
        for i in range(6):
            self.assertIn("idea {}\n".format(i), text)
            self.assertEqual(text.count("## T-I00{} ".format(i + 1)), 1)


class Options(Case):
    def options(self, d=None):
        r = run("options.py", d or self.d)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout

    def test_gathers_every_source(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\nNOW: x\nOWED: which colour?\n")
        self.put(".soul/ideas.md", "# Ideas\n\n## T-I001 \u2014 A pump\nSTATUS:    Raw\n")
        self.put("CLAUDE.md", "# P\n\n**Stage: pre-release** since 2026-12-01\nNext stage when: a user asks\n\nother\n")
        text = self.options()
        for want in ("which colour?", "A pump", "T-001", "a user asks"):
            self.assertIn(want, text)
        self.assertNotIn("other", text)
        self.assertNotIn("UPSTREAM", text)
        self.assertNotIn("could not be read", text)

    def test_long_lists_keep_the_newest_and_the_maturing(self):
        self.put(".soul/ideas.md", "# Ideas\n" + "".join("\n## T-I{:03d} \u2014 idea{}\nSTATUS:    {}\n".format(
            i, i, "Maturing" if i == 2 else "Raw") for i in range(1, 31)))
        text = self.options()
        for want in ("idea30", "idea23", "idea2\n", "21 older"):
            self.assertIn(want, text)
        self.assertNotIn("idea22", text)

    def test_nothing_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("Nothing is recorded yet", self.options(d))


if __name__ == "__main__":
    unittest.main()
