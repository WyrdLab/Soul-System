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
import datetime
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = "Keep the middle clear, a big tree goes there later."


_n = itertools.count(1)


def run(tool, *args, stdin="", env=None, cwd=None):
    """One command, in a session of its own unless env names one."""
    e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    e["CLAUDE_CODE_SESSION_ID"] = "s{:07d}-x".format(next(_n))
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

    def before(self):
        """Every replaced handoff file, joined."""
        folder = os.path.join(self.d, ".ai", "handoff-before")
        return "".join(self.get(os.path.join(".ai", "handoff-before", n)) for n in sorted(os.listdir(folder)))

    def hook(self, tool, mode, **data):
        r = run(tool, mode, stdin=json.dumps(dict({"cwd": self.d}, **data)))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout) if r.stdout.strip() else None

    def beside(self, prompt="Put a fountain in the middle."):
        out = self.hook("promises.py", "prompt-hook", prompt=prompt)
        return out and out["hookSpecificOutput"]["additionalContext"]


    def git(self, *a, d=None, **env):
        return subprocess.run(["git", "-C", d or self.d, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True, text=True,
                              env=dict(os.environ, **env)).stdout


class Promises(Case):
    def test_exact_words_and_a_near_match(self):
        for words in ("Keep the price under $500 `date` \\n", "Never delete the logs on staging", "Never delete the logs"):
            self.assertEqual(run("promises.py", "add", self.d, stdin=words).returncode, 0)
            self.assertIn('"{}"'.format(words), self.get(".soul/promises.md"))

    def test_a_hand_edited_file_keeps_every_line(self):
        hand = ("\ufeff- first, after a byte-order mark\n1. numbered\n\n### my notes\nkeep this note\n\n- last\n  wrapped\n\n"
                "## Let go\n- old one\n  wrapped reason\n")
        self.put(".soul/promises.md", hand)
        run("promises.py", "add", self.d, stdin="new one")
        run("promises.py", "drop", self.d, "2", stdin="over")
        text = self.get(".soul/promises.md")
        for line in hand.splitlines():
            if line and "numbered" not in line:
                self.assertIn(line + "\n", text)
        self.assertEqual(run("promises.py", "list", self.d).stdout.count("\n"), 3)
        self.assertIn('- numbered Ended ', text)
        run("promises.py", "drop", self.d, "2", stdin="over too")  # the wrapped one goes whole
        self.assertIn("- last wrapped Ended ", self.get(".soul/promises.md"))
        self.assertNotIn("\n  wrapped\n", self.get(".soul/promises.md"))

    def test_an_unreadable_list_is_said_and_never_replaced(self):
        p = os.path.join(self.d, ".soul", "promises.md")
        with open(p, "wb") as f:
            f.write(b"- caf\xe9\n")
        self.assertEqual(run("promises.py", "add", self.d, stdin="new").returncode, 1)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"- caf\xe9\n")
        self.assertIn("could not be read", self.beside())

    def test_a_link_out_of_the_record_is_not_read(self):
        with tempfile.TemporaryDirectory() as other:
            secret = os.path.join(other, "x.md")
            with open(secret, "w") as f:
                f.write("- NOW: private words\n")
            for name in ("promises.md", "handoff.md"):
                os.symlink(secret, os.path.join(self.d, ".soul", name))
            self.assertNotIn("private words", self.beside())
            out = json.dumps(self.hook("brief.py", "session-start", source="startup"))
            self.assertNotIn("private words", out)
            self.assertEqual(run("save.py", self.d, stdin="NOW: x").returncode, 1)

    def test_one_record_from_a_subfolder_and_a_worktree(self):
        self.put(".gitignore", ".soul/\n")
        self.put("CLAUDE.md", "uses /soul-resume\n")
        self.put("src/a.py", "")
        self.git("init", "-q"); self.git("add", "-A"); self.git("commit", "-qm", "x")
        sub = os.path.join(self.d, "src")
        self.assertEqual(run("promises.py", "add", stdin=TREE, cwd=sub).returncode, 0)
        self.assertEqual(run("save.py", ".", stdin="NOW: x", cwd=sub).returncode, 0)
        self.assertEqual(os.listdir(sub), ["a.py"])
        self.assertIn(TREE, self.beside())
        with tempfile.TemporaryDirectory() as w:
            wt = os.path.join(w, "wt")
            self.git("worktree", "add", "-q", wt)
            out = self.hook("promises.py", "prompt-hook", prompt="hi", cwd=wt)
            self.assertIn(TREE, json.dumps(out))
            self.assertEqual(run("promises.py", "add", wt, stdin="No blue.").returncode, 0)
            with open(os.path.join(wt, "new.txt"), "w") as f:
                f.write("x")
            out = json.dumps(self.hook("brief.py", "session-start", source="startup", cwd=wt))
            self.assertIn("Uncommitted: 1 file on wt.", out)
            self.assertIn("No blue.", self.get(".soul/promises.md"))

    def test_the_nearest_record_and_only_soul_s_own(self):
        self.git("init", "-q")
        self.put("app/.soul/witness.md", "# W\n" + entry(1)); self.put("app/src/a.py", "")
        self.put("docs/witness.md", "## CASE-001 Mr Hill\nour own notes\n")
        r = run("promises.py", "add", stdin=TREE, cwd=os.path.join(self.d, "app", "src"))
        self.assertIn(os.path.join("app", ".soul", "promises.md"), r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.d, ".soul", "promises.md")))
        run("promises.py", "add", stdin="two", cwd=os.path.join(self.d, "docs"))
        self.assertIn("two", self.get(".soul/promises.md"))
        with tempfile.TemporaryDirectory() as other:
            with open(os.path.join(other, "witness.md"), "w") as f:
                f.write("## CASE-001 Mr Hill\nour own notes\n")
            self.assertEqual(run("note.py", other, "witness", stdin="WHAT: y.\nTYPE: Work\n").returncode, 3)

    def test_many_sessions_at_once_lose_nothing(self):
        ps = [subprocess.Popen([sys.executable, os.path.join(TOOLS, "promises.py"), "add", self.d], stdin=subprocess.PIPE,
                               stdout=subprocess.DEVNULL, text=True) for _ in range(8)]
        for i, p in enumerate(ps):
            p.stdin.write("promise {}\n".format(i)); p.stdin.close()
        self.assertEqual([p.wait() for p in ps], [0] * 8)
        self.assertEqual(run("promises.py", "list", self.d).stdout.count("\n"), 8)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, ".soul"))), ["promises.md", "witness.md"])

    def test_shown_beside_a_request_with_the_order(self):
        run("promises.py", "add", self.d, stdin=TREE)
        text = self.beside()
        self.assertIn(TREE, text)
        self.assertLess(text.index("Before you change anything"), text.index("change nothing yet"))
        self.assertLess(text.index("change nothing yet"), text.index("ask one question"))

    def test_a_broken_link_is_said_out_loud(self):
        """The hook went silent, or said no promises were kept (review, 2026-12-22)."""
        run("promises.py", "add", self.d, stdin=TREE)
        os.replace(os.path.join(self.d, ".soul"), os.path.join(self.d, "moved"))
        os.symlink(os.path.join(self.d, "gone"), os.path.join(self.d, ".soul"))
        self.put("CLAUDE.md", "Run /soul-handoff at the end. @.claude/rules/soul.md\n")
        run("rules-copy.py", "write", self.d)
        for root in (False, True):
            if root:
                self.put("witness.md", "# Witness log\n" + entry(1))
            self.assertIn("could not be read", self.beside() or "", root)
            said = self.hook("promises.py", "agent-hook")
            self.assertIn("could not be read", said["hookSpecificOutput"]["additionalContext"], root)
        self.assertEqual(run("promises.py", "add", self.d, stdin="x").returncode, 1)

    def test_dropping_one_leaves_its_neighbours_and_inner_quotes_stay(self):
        for w in ("one", 'Name the door "the big one"', "\u201cthree\u201d"):
            run("promises.py", "add", self.d, stdin=w)
        run("promises.py", "drop", self.d, "1", stdin="over")
        said = run("promises.py", "list", self.d).stdout
        self.assertEqual(said.count("\n"), 2)
        self.assertIn('"Name the door "the big one"" (', said)
        self.assertIn('"three" (', said)
        self.assertIn("already on the list", run("promises.py", "add", self.d, stdin='name the door "the big one"').stdout)

    def test_private_where_the_record_is(self):
        self.git("init", "-q")
        self.put(".gitignore", ".soul/witness.md\n.soul/handoff.md\n")
        self.assertNotIn("git", run("promises.py", "add", self.d, stdin="Never name ACME.").stdout)
        self.assertNotIn("promises", self.git("status", "--porcelain", "-uall"))
        os.remove(os.path.join(self.d, ".soul/promises.md")); self.put(".gitignore", ""); self.put(".git/info/exclude", "")
        self.assertIn("in the project's git", run("promises.py", "add", self.d, stdin="a").stdout)
        self.assertNotIn("in the project's git", run("promises.py", "add", self.d, stdin="b").stdout)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs a folder it may not write")
    def test_a_read_only_git_folder_stops_no_write(self):
        """Codex's sandbox: note, promise and save all failed on .git/info/exclude (review, 2026-12-22)."""
        self.git("init", "-q")
        info = os.path.join(self.d, ".git", "info")
        ex = os.path.join(info, "exclude")
        open(ex, "a").close(); os.chmod(ex, 0o444); os.chmod(info, 0o555)
        try:
            for args, text in ((("promises.py", "add", self.d), "a"), (("note.py", self.d, "witness"), "WHAT: y.\nTYPE: Work\n"),
                               (("save.py", self.d), "NOW: a\n"), (("save.py", self.d), "NOW: b\n")):
                r = run(*args, stdin=text)
                self.assertEqual((r.returncode, r.stderr), (0, ""), args)
            self.assertIn("was not kept", r.stdout)
            self.assertFalse(os.path.exists(os.path.join(self.d, ".ai", "handoff-before")))
        finally:
            os.chmod(info, 0o755); os.chmod(ex, 0o644)

    def test_two_writers_who_both_see_a_dead_lock(self):
        """B reads the dead lock's age, A clears it and writes, then B goes on: B removed A's live
        lock, and one of the two entries was lost."""
        import threading, time
        sys.path.insert(0, TOOLS)
        import record
        path = os.path.join(self.d, ".soul", "x.md")
        name = os.path.join(self.d, ".soul", ".soul-x.md.lock.tmp")
        self.put(".soul/.soul-x.md.lock.tmp", "")
        os.utime(name, (time.time() - 120,) * 2)
        inside, let_b, real, seen = threading.Event(), threading.Event(), record._old, []

        def old(n):
            got = real(n)
            if threading.current_thread().name == "B" and n == name and not seen:
                seen.append(1); let_b.set(); inside.wait(5)
            return got

        most, now = [0], [0]

        def work():
            with record.lock(path):
                now[0] += 1; most[0] = max(most[0], now[0]); inside.set(); time.sleep(0.4); now[0] -= 1
        record._old = old
        try:
            b = threading.Thread(target=work, name="B"); b.start(); let_b.wait(5)
            a = threading.Thread(target=work, name="A"); a.start(); a.join(); b.join()
        finally:
            record._old = real
        self.assertEqual(most[0], 1)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, ".soul"))), ["witness.md"])

    def test_empty_list_asks_only_to_record(self):
        text = self.beside()
        self.assertIn("record their exact words", text)
        self.assertNotIn("Before you change anything", text)

    def test_silent_where_it_must_be(self):
        run("promises.py", "add", self.d, stdin=TREE)
        self.assertIsNone(self.beside("/soul-next"))
        self.assertIsNone(self.beside("/soul-init revisit guard"))
        self.assertIn(TREE, self.beside("/soul-discuss put a pond in the middle"))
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
        run("promises.py", "add", self.d, stdin=TREE)
        run("promises.py", "add", self.d, stdin="No blue flowers.")
        self.assertEqual(run("promises.py", "drop", self.d, "1", stdin="forget the tree").returncode, 0)
        self.assertEqual(run("promises.py", "list", self.d).stdout.count("\n"), 1)
        run("promises.py", "add", self.d, stdin="Lamps beside paths.")  # a later write keeps it
        self.assertIn("forget the tree", self.get(".soul/promises.md"))
        self.assertNotIn(TREE, self.beside())

    def test_refusals_change_nothing(self):
        run("promises.py", "add", self.d, stdin=TREE)
        before = self.get(".soul/promises.md")
        for args, words, code in ((("drop", self.d, "2"), "x", 1), (("drop", self.d, "1"), " ", 1), (("add", self.d), '""', 1),
                                  (("drop", self.d, "one"), "x", 2), (("add", self.d, "words as an argument"), "", 2)):
            self.assertEqual(run("promises.py", *args, stdin=words).returncode, code, args)
        self.assertIn("already on the list", run("promises.py", "add", self.d, stdin=TREE.upper()).stdout)
        self.assertEqual(self.get(".soul/promises.md"), before)

    def test_a_very_long_list_says_what_it_left_out(self):
        self.put(".soul/promises.md", "".join("- promise {} {}\n".format(i, "x" * 200) for i in range(60)))
        text = self.beside()
        self.assertLess(len(text), 6000)
        self.assertIn("more in .soul/promises.md", text)


    def test_a_session_started_in_a_subfolder_is_a_soul_session(self):
        """Promises, start page and helper agents were silent there, and nothing said so."""
        self.git("init", "-q")
        self.put("src/deep/x.py", "")
        run("promises.py", "add", self.d, stdin=TREE)
        sub = os.path.join(self.d, "src", "deep")
        for tool, arg, data in (("promises.py", "prompt-hook", {"prompt": "add a fountain"}), ("promises.py", "agent-hook", {}),
                                ("brief.py", "session-start", {"source": "startup"})):
            said = run(tool, arg, stdin=json.dumps(dict(data, cwd=sub)), env={"CLAUDE_PROJECT_DIR": sub}).stdout
            self.assertIn("big tree" if tool == "promises.py" else "1 promise", said, arg)
        self.put("src/deep/.soul/settings.md", "mode: notes\n")  # a project inside that only keeps notes stays quiet
        self.assertEqual(run("promises.py", "prompt-hook", stdin=json.dumps({"prompt": "add a fountain", "cwd": sub})).stdout, "")

    def test_a_line_added_by_hand_under_let_go_is_not_lost(self):
        run("promises.py", "add", self.d, stdin=TREE)
        run("promises.py", "add", self.d, stdin="No blue flowers.")
        run("promises.py", "drop", self.d, "2", stdin="blue is fine now")
        ask = lambda: json.loads(run("promises.py", "prompt-hook", stdin=json.dumps({"prompt": "go on", "cwd": self.d})).stdout)[
            "hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("blue", ask())
        self.put(".soul/promises.md", self.get(".soul/promises.md") + '- "Never email customers."\n')
        self.assertIn("Never email customers", ask())
        self.assertIn("ask the owner once", ask())
        self.assertIn("Never email customers", run("promises.py", "agent-hook", stdin=json.dumps({"cwd": self.d})).stdout)
        self.assertIn("2 promises", run("brief.py", self.d).stdout)
        self.assertNotIn("blue", ask())
        self.assertIn("Never email", run("promises.py", "list", self.d).stderr)


class Brief(Case):
    def start(self, source="startup"):
        return self.hook("brief.py", "session-start", source=source)

    def text(self):
        return self.start()["hookSpecificOutput"]["additionalContext"]

    def test_says_where_it_stands(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20 10:00\n\nNOW: The stream is in.\n\nNEXT: build the bridge\n")
        out = self.start()
        self.assertIn("build the bridge", out["systemMessage"])
        for want in ("The stream is in.", "T-001 [Open] The park has a path.", "1 still open"):
            self.assertIn(want, out["hookSpecificOutput"]["additionalContext"])

    def test_old_layout_next_step(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-20\nNEXT-SESSION FOCUS: none given\n"
                 "NEXT STEP:          plant the tree [read]\nNEW ENTRIES:        none\n")
        self.assertIn("next: plant the tree", self.start()["systemMessage"])
        self.assertNotIn("FOCUS", self.start()["systemMessage"])

    def test_silent_on_resume_and_elsewhere(self):
        self.assertIsNone(self.start("resume"))
        self.assertIsNotNone(self.start("clear"))
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(self.hook("brief.py", "session-start", source="startup", cwd=other))

    def test_after_a_summary_the_page_and_the_promises_come_again(self):
        """In the middle of a task no new request brings the promises back."""
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20 10:00\n\nNOW: The stream is in.\n\nNEXT: build the bridge\n\nNEW ENTRIES: T-001\n")
        run("promises.py", "add", self.d, stdin=TREE)
        out = self.start("compact")
        text = out["hookSpecificOutput"]["additionalContext"]
        for want in ("A summary just replaced", "written 2026-12-20 10:00", "The stream is in.", "T-001 [Open]", "1. ", TREE.strip().strip('"')):
            self.assertIn(want, text)
        for start_only in ("in two or three lines", "say no to any entry"):
            self.assertNotIn(start_only, text)
            self.assertIn(start_only, self.text())
        self.assertNotIn("Picked up", out["systemMessage"])
        self.put(".soul/settings.md", "upkeep: off\n")
        self.assertIsNotNone(self.start("compact"))
        self.put(".soul/settings.md", "mode: notes\n")
        self.assertIsNone(self.start("compact"))

    def test_after_a_summary_long_promises_push_out_the_handoff_not_the_reverse(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\n" + "NOW: " + ("word " * 20 + "\n") * 400 + "NEXT: " + "step " * 200)
        self.put(".soul/witness.md", "".join(entry(i, "long " * 400) for i in range(1, 60)))
        self.put(".soul/promises.md", "".join("- promise {} {}\n".format(i, "keep " * 38) for i in range(20)))
        text = self.start("compact")["hookSpecificOutput"]["additionalContext"]
        self.assertLessEqual(len(text), 9500)
        self.assertIn("promise 18 ", text)
        self.assertIn("read the rest of .soul/handoff.md)", text)
        self.assertIn("did not fit whole", text)
        self.assertNotIn("is all here", text)

    def test_after_a_summary_nothing_goes_missing_without_a_word(self):
        """What the review of 2026-12-22 found: each of these said nothing, or something false."""
        page = lambda: (self.start("compact") or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
        hand = os.path.join(self.d, ".soul", "handoff.md")
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\nNOW: x\nRUNNING: the long job\n")
        self.assertIn("is all here", page())
        self.assertNotIn("soul-debrief", page())
        self.assertIn("soul-debrief", self.text())
        self.put(".soul/handoff.md", "")
        self.assertIn("cannot be read", page())
        self.assertNotIn("no handoff file yet", page())
        os.remove(hand)
        self.assertIn("no handoff file yet", page())
        run("promises.py", "add", self.d, stdin=TREE)
        self.put(".soul/witness.md", "# W\n")
        self.assertIn(TREE.strip(), page())  # the promises alone are reason enough
        self.put(".soul/settings.md", "lead: ../no-such-repo\n")
        self.assertIn(TREE.strip(), page())
        self.assertIn("could not be gathered", page())
        self.assertNotIn("Read .soul/handoff.md", page())  # the lead keeps it; the one here is an old one
        os.remove(os.path.join(self.d, ".soul", "settings.md"))
        os.rename(os.path.join(self.d, ".soul", "promises.md"), os.path.join(self.d, "p.md"))
        os.symlink("../p.md", os.path.join(self.d, ".soul", "promises.md"))
        self.assertIn("promises could not be read", page())

    def test_every_kind_of_start_is_wired(self):
        with open(os.path.join(os.path.dirname(TOOLS), "hooks", "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]["SessionStart"]
        wired = [s for g in hooks for s in g.get("matcher", "").split("|") if any("brief.py" in h["command"] for h in g["hooks"])]
        self.assertEqual(sorted(wired), ["clear", "compact", "resume", "startup"])

    def test_missing_files_and_later_commits(self):
        git = lambda *a: subprocess.run(["git", "-C", self.d, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                         "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
        self.put(".soul/handoff.md", "# Handoff \u2014 2020-01-01 10:00\nNOW: see `src/gone.py`, `bare.py`, `.soul/witness.md` and `*.md`\n")
        git("init", "-q"); git("add", "-A"); git("commit", "-qm", "later work")
        self.put("new.txt", "x")
        text = self.text()
        self.assertIn("not found: src/gone.py\n", text)
        self.assertIn("later work", text)
        self.assertIn("Uncommitted: 1 file ", text)

    def test_stays_under_the_limit(self):
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\n" + "NOW: " + ("word " * 20 + "\n") * 400)
        self.put(".soul/witness.md", "".join(entry(i, "long " * 400) for i in range(1, 60)))
        text = self.text()
        self.assertLess(len(text), 10000)
        self.assertIn("cut here", text)


    def test_commit_times_in_one_clock_and_an_honest_count(self):
        self.git("init", "-q"); self.git("add", "-A")
        at = lambda when, what: self.git("commit", "-q", "--allow-empty", "-m", what, GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        at("2026-12-19T14:00:00 +0000", "an hour before")
        at("2026-12-19T07:30:00 -0800", "half an hour after")
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-19 10:00\nNOW: x\n")
        out = subprocess.run([sys.executable, os.path.join(TOOLS, "brief.py"), self.d], capture_output=True, text=True,
                             env=dict(os.environ, TZ="America/New_York")).stdout
        self.assertIn("half an hour after", out)
        self.assertNotIn("an hour before", out)
        for i in range(40):
            at("2026-12-19T20:00:00 +0000", "later {}".format(i))
        self.assertIn("handoff was written (41):", self.text())
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-19\nNOW: x\n")
        self.assertIn("handoff's day or later (42)", self.text())

    def test_a_slow_git_leaves_no_lock(self):
        with tempfile.TemporaryDirectory() as b:  # a git that takes the lock a real `git status` takes
            p = os.path.join(b, "git")
            with open(p, "w") as f:
                f.write('#!/bin/sh\ncase " $* " in *" status "*) case " $* " in *" --no-optional-locks "*) ;; '
                        '*) touch "{}/LOCK";; esac; exec sleep 30;; esac\nexit 1\n'.format(b))
            os.chmod(p, 0o755)
            self.put(".git/HEAD", "x")
            r = run("brief.py", "session-start", stdin=json.dumps({"cwd": self.d, "source": "startup"}),
                    env={"PATH": b + os.pathsep + os.environ["PATH"]})
            self.assertIn("uncommitted files are unknown", r.stdout)
            self.assertFalse(os.path.exists(os.path.join(b, "LOCK")))

    def test_plan_in_hand_and_a_plan_kept_outside(self):
        self.put(".soul/settings.md", "plan: docs/ROADMAP.md\n")
        self.assertIn("kept outside Soul: docs/ROADMAP.md", self.text())
        self.put(".soul/plan.md", "# Plan\nUpdated: 2026-12-20\n\n## Now\n\n- [PL01] Build the bridge \u2014 Doing \u00b7 after: \u2014 \u00b7 source: T-001\n")
        self.assertIn("PL01", self.text())

    def test_only_open_entries_are_counted(self):
        self.put(".soul/witness.md", "# W\n" + entry(1) + entry(2, status="Closed") + entry(3, status="open: later"))
        self.assertIn("(2 still open", self.text())


class Save(Case):
    def test_what_a_new_list_drops_is_printed(self):
        self.save("NOW: x\nOWED:\n- which colour\n- refund Mrs Hill\nWATCH OUT: the pump is loud\n")
        r = self.save("NOW: y\nOWED:\n- which colour\n- how tall is the wall?\n")
        self.assertIn("refund Mrs Hill", r.stdout)
        self.assertNotIn("which colour", r.stdout)
        self.assertIn("the pump is loud", self.get(".soul/handoff.md"))
        self.assertIn("refund Mrs Hill", run("save.py", "--check", self.d).stdout + self.before())
        self.assertIn("how tall is the wall?", run("save.py", "--check", self.d).stdout)

    def test_the_last_sessions_now_is_said_when_another_replaces_it(self):
        run("save.py", self.d, stdin="NOW: half migrated; do not deploy until step 3\nNEXT: step 3\n")
        env = {"CLAUDE_CODE_SESSION_ID": "bbbbbbbb2"}
        r = run("save.py", self.d, stdin="NOW: Fixed the footer.\nNEXT: none\n", env=env)
        self.assertIn("do not deploy", r.stdout)
        r = run("save.py", self.d, stdin="NOW: Fixed the header.\nNEXT: none\n", env=env)
        self.assertIn("footer", r.stdout)  # the owner may have edited it since: nothing tells the two apart

    def test_a_heading_in_another_dress_or_of_another_name(self):
        r = run("save.py", self.d, stdin="NOW: parser built\n## ASK: Delete the old table?\n**OWED:** the migration test\n**NEXT**: go\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.get(".soul/handoff.md")
        for line in ("ASK: Delete the old table?", "OWED: the migration test", "NEXT: go"):
            self.assertIn("\n" + line, text)
        self.save("NOW: x\nOWED:\n- run the test\n  NEXT: only after the key\n- tell Ana\n## ASK\nDelete it?\n")
        text = self.get(".soul/handoff.md")
        self.assertIn("- run the test\n  NEXT: only after the key\n- tell Ana", text)  # a wrapped line is no heading
        self.assertIn("\nASK: Delete it?", text)
        for bad in ("BLOCKED: waiting on the key", "## Question: which key?".upper(), "OPEN GATES: x"):
            r = run("save.py", self.d, stdin="NOW: a\n" + bad + "\n")
            self.assertNotEqual(r.returncode, 0, bad)
            self.assertEqual(self.get(".soul/handoff.md"), text)
        self.assertEqual(run("save.py", self.d, stdin="NOW: a\nDETAILS: x.md\nREADME: how to run it\n").returncode, 0)

    def test_a_session_that_recorded_nothing_is_asked_what_was_decided(self):
        """The shorter skill let 11 sessions of decisions end with no entry; the older one wrote 12."""
        run("save.py", self.d, stdin="NOW: a\n")
        r = run("save.py", self.d, stdin="NOW: b\n")
        self.assertIn("No record entry was added", r.stdout)
        run("note.py", self.d, "witness", stdin="WHAT: The hedge is low.\nTYPE: Decision\n")
        self.assertNotIn("No record entry was added", run("save.py", self.d, stdin="NOW: c\n").stdout)

    def test_a_long_watch_out_or_ask_is_told_never_refused(self):
        r = self.save("NOW: x\nWATCH OUT: " + "the pump is loud. " * 100 + "\nASK: short\n")
        self.assertEqual(r.returncode, 0)
        self.assertIn("WATCH OUT is 1799 characters", r.stdout)
        self.assertNotIn("ASK is", r.stdout)
        self.assertNotIn("characters (keep", self.save("NOW: y\nWATCH OUT: the pump is loud\n").stdout)

    def test_every_older_way_of_writing_what_is_owed(self):
        for head in ("OPEN GATES [read]:", "## OPEN GATES\n", "**OPEN GATES:**", "Open gates:", "## Open gates (2)\n", "OWED:"):
            self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\n{} None of the 12 invoices is sent\nNEXT STEP: x\n".format(head))
            self.save("NOW: one.\n")
            self.assertIn("OWED: None of the 12 invoices is sent [unchecked since ", self.get(".soul/handoff.md"), head)

    def test_no_line_goes_unsaid(self):
        long = "".join("- question {} {}\n".format(i, "word " * 20) for i in range(15))
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\nabove every heading\nOPEN GATES (Bob must answer by Friday): which colour\n"
                 "LIVE AL: the frame\nHELD BY THE OWNER:\n" + long + "## Open gates\n### Blocking\n- the pump\n## Odd\nodd text\n")
        check = run("save.py", "--check", self.d).stdout
        r = self.save("NOW: x\n")
        for want in ("Bob must answer by Friday", "which colour", "Blocking", "the pump"):
            self.assertIn(want, self.get(".soul/handoff.md"))
            self.assertIn(want, check)
        for want in ["above every heading", "the frame", "odd text", "handoff-before"] + ["question {} ".format(i) for i in range(15)]:
            self.assertIn(want, r.stdout)
        self.save("NOW: x\nOWED: merge PR 1\n")
        self.assertIn("OWED: merge PR 1\n", self.save("NOW: x\nOWED: merge PR 12\n").stdout)

    def test_a_line_added_by_hand_and_a_bracketed_line(self):
        self.save("NOW: x\nOWED: see below\nNEXT (after the merge): refund Mrs Hill\nRUNNING [two]: a render\n")
        self.save("NOW: y\n")
        for want in ("NEXT (after the merge): refund Mrs Hill", "RUNNING [two]: a render"):
            self.assertIn(want, self.get(".soul/handoff.md"))
        with open(os.path.join(self.d, ".soul/handoff.md"), "a", encoding="utf-8") as f:
            f.write("Owner note: ring Bob on Monday\n")
        self.assertIn("ring Bob on Monday", run("save.py", "--check", self.d).stdout)
        r = self.save("NOW: z\n")
        self.assertIn("ring Bob on Monday", r.stdout)
        self.assertNotIn("Added", r.stdout)

    def test_a_killed_save_leaves_nothing_git_would_take(self):
        self.put(".gitignore", ".soul/handoff.md\n")
        self.git("init", "-q"); self.git("add", "-A"); self.git("commit", "-qm", "x")
        code = ("import os,sys; sys.path.insert(0,{!r}); import record; os.replace=lambda *a: os._exit(9)\n"
                "with record.lock({!r}): record.write({!r}, 'private words')").format(TOOLS, *[os.path.join(self.d, ".soul", "handoff.md")] * 2)
        self.assertEqual(subprocess.run([sys.executable, "-c", code]).returncode, 9)
        left = [n for n in os.listdir(os.path.join(self.d, ".soul")) if n.endswith(".tmp")]
        self.assertEqual(len(left), 2)
        self.assertEqual(self.git("status", "--porcelain"), "")
        for n in left:  # a minute later
            os.utime(os.path.join(self.d, ".soul", n), (1, 1))
        self.assertEqual(self.save("NOW: x\n").returncode, 0)
        self.assertEqual([n for n in os.listdir(os.path.join(self.d, ".soul")) if n.endswith(".tmp")], [])

    def test_a_capital_word_does_not_cut_a_list(self):
        self.save("NOW: x\nOWED:\n- one\nAPI: the key is missing\nTODO: two\n- three\n")
        self.save("NOW: y\n")
        for want in ("- one", "API: the key is missing", "TODO: two", "- three"):
            self.assertIn(want, self.get(".soul/handoff.md"))

    def test_private_notes_stay_out_of_git(self):
        self.put(".gitignore", ".soul/handoff.md\n")
        self.git("init", "-q")
        self.save("NOW: x\n"); self.save("NOW: y\n")
        self.git("add", "-A")
        self.assertEqual(sorted(self.git("diff", "--cached", "--name-only").split()), [".gitignore", ".soul/witness.md"])
        self.assertEqual(self.get(".gitignore"), ".soul/handoff.md\n")
        self.assertIn("NOW: x", self.before())
        self.assertTrue(os.path.exists(os.path.join(self.d, ".ai", "soul-home.html")))

    def test_new_entries_after_an_old_file_and_an_empty_record(self):
        self.put(".soul/ideas.md", "# Ideas\n" + "".join("\n## T-I{:03d} \u2014 x\nSTATUS:    Raw\n".format(i) for i in range(1, 13)))
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-20\nNEW ENTRIES: T-001\nPOINTERS:\n  - ideas: T-I002, T-I005\n")
        self.assertNotIn("Added", self.save("NOW: x\n").stdout)
        self.put(".soul/witness.md", "# W\n"); self.put(".soul/ideas.md", "# I\n"); self.put(".soul/handoff.md", "")
        self.save("NOW: x\n")
        self.put(".soul/witness.md", "# W\n\n## UTF-8 notes\n" + entry(1))
        self.assertIn("Added T-001 ", self.save("NOW: x\n").stdout)
        self.put(".soul/ideas.md", "# I\n\n## T-I001 \u2014 x\nSTATUS:    Raw\n")
        self.assertIn("Added T-I001 ", self.save("NOW: x\n").stdout)

    def test_a_first_save_in_a_long_record_names_only_todays_entries(self):
        self.put(".soul/witness.md", "# W\n" + "".join(entry(i) for i in range(1, 61)) +
                 entry(61).replace("2026-12-20", datetime.date.today().isoformat()))
        self.assertIn("Added T-061 ", self.save("NOW: x\n").stdout)
        os.remove(os.path.join(self.d, ".soul/handoff.md"))  # a fresh clone
        self.put(".soul/witness.md", "# W\n" + entry(1) + entry(2))
        self.assertNotIn("Added", self.save("NOW: x\n").stdout)

    def test_lists_indented_under_an_old_heading_stay_lists(self):
        for gates in ("OPEN GATES:\n  - one [read]\n  - two\n    and more\n  - three\n",
                      "OPEN GATES:   - one [read]\n              - two\n                and more\n              - three\n",
                      "OPEN GATES: - one\n- two\n  - under two\n- three\n",
                      "OPEN GATES:\n- one\n  - under one\n- two\n- three\n"):
            self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\n" + gates + "NEXT STEP: x\n")
            self.save("NOW: a.\n")
            text = self.get(".soul/handoff.md")
            self.assertEqual(text.count("[unchecked since"), 3, gates + text)
        self.assertIn("  - under one", text)
        r = self.save("NOW: b\nOWED:\n  - four\n  - five\n")
        self.assertEqual(self.save("NOW: c\n").stdout.count("  OWED: "), 2)

    def test_two_repos_one_lead(self):
        self.put("inner/.soul/witness.md", "# W\n" + entry(1).replace("T-", "IN-"))
        self.put("inner/.soul/settings.md", "lead: ..\n")
        inner = os.path.join(self.d, "inner")
        self.save("NOW: lead.\n")
        run("save.py", inner, stdin="NOW: inner.\n")
        self.assertFalse(os.path.exists(os.path.join(inner, ".soul", "handoff.md")))
        self.put(".soul/witness.md", "# W\n" + entry(1) + entry(2))
        self.put("inner/.soul/witness.md", "# W\n" + (entry(1) + entry(2)).replace("T-", "IN-"))
        self.assertIn("Added T-002 ", self.save("NOW: lead.\n").stdout)
        self.assertIn("Added IN-002 ", run("save.py", inner, stdin="NOW: inner.\n").stdout)
        self.put("inner/.soul/settings.md", "lead: ../gone\n")
        self.assertEqual(run("save.py", inner, stdin="NOW: x\n").returncode, 1)
        self.assertFalse(os.path.exists(os.path.join(self.d, "gone")))

    def test_the_projects_own_plan_is_left_alone(self):
        self.put("plan.md", "my holiday plan\n")
        self.assertIn("project's own, never edited", run("save.py", "--check", self.d).stdout)
        self.put(".soul/plan.md", "# Plan\n")
        self.assertIn(".soul/plan.md", run("save.py", "--check", self.d).stdout)
        self.put(".soul/settings.md", "plan: off\n")
        self.assertNotIn("plan", run("save.py", "--check", self.d).stdout.lower())

    def test_two_saves_at_once_both_finish(self):
        self.save("NOW: first.\nOWED: the old question\n")
        ps = [subprocess.Popen([sys.executable, os.path.join(TOOLS, "save.py"), self.d], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(4)]
        for i, p in enumerate(ps):
            p.stdin.write("NOW: s{0}.\nOWED: question {0}\n".format(i)); p.stdin.close()
        said = "".join(p.stdout.read() for p in ps)
        self.assertEqual([p.wait() for p in ps], [0] * 4, said)
        for p in ps:
            p.stdout.close()
        kept = self.get(".soul/handoff.md")
        for i in range(4):  # in the file, or named as gone to the session that replaced it
            self.assertTrue("question {}".format(i) in kept or "OWED: question {}".format(i) in said, i)

    def save(self, notes):
        return run("save.py", self.d, stdin=notes)

    def test_writes_and_lists_only_what_is_new(self):
        self.put(".soul/witness.md", "# W\n" + entry(1).replace("2026-12-20", datetime.date.today().isoformat()))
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
        self.assertIn("NOW: later.", self.before())

    def test_keeps_what_is_owed_until_told(self):
        self.save("NOW: one.\nOWED: the owner picks a colour\nRUNNING:\n- a render, log x\n- a test\n")
        r = self.save("NOW: two.\n")
        self.assertIn("OWED: the owner picks a colour", r.stdout)
        for want in ("the owner picks a colour", "- a render, log x [unchecked since ", "\n- a test [unchecked since "):
            self.assertIn(want, self.get(".soul/handoff.md"))
        self.save("NOW: three.\nOWED: none\nRUNNING: none\n")
        self.assertNotIn("carried", self.save("NOW: four.\n").stdout)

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
        self.assertIn("HELD BY THE OWNER: the colour question", r.stdout)
        self.assertNotIn("old file", self.save("NOW: one.\nOWED: the colour question\n").stdout)
        self.assertIn("the colour question", self.before())
        self.assertIn("HELD BY THE OWNER", self.before())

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


class LongProject(Case):
    """What the old instructions did and the first short version lost (audit and long-project
    test, 2026-12-20). The owner: "we need to retain all of our capabilities"."""

    def save(self, notes, session=None):
        return run("save.py", self.d, stdin=notes, env={"CLAUDE_CODE_SESSION_ID": session} if session else None)

    def more(self, n, **kw):
        with open(os.path.join(self.d, ".soul/witness.md"), "a", encoding="utf-8") as f:
            f.write(entry(n, **kw))

    def check(self, **env):
        return run("save.py", "--check", self.d, env=env).stdout

    def test_a_second_save_in_one_session_keeps_the_list(self):
        self.save("NOW: a\n", "one11111")
        self.more(2)
        self.save("NOW: b\n", "two22222")
        self.more(3)
        self.assertIn("Added T-002, T-003 ", self.save("NOW: c\n", "two22222").stdout)
        self.assertIn("NEW ENTRIES: T-002, T-003\n", self.get(".soul/handoff.md"))
        self.assertNotIn("Added", self.save("NOW: d\n", "three333").stdout)

    def test_the_owner_hears_of_new_entries_at_the_next_start(self):
        self.put(".soul/witness.md", "# W\n" + entry(1).replace("2026-12-20", datetime.date.today().isoformat()))
        self.save("NOW: a\n")
        said = run("brief.py", self.d).stdout
        self.assertIn("added last time: T-001, say no to strike any", said.splitlines()[0])
        self.assertIn("never delete it", said)
        self.save("NOW: b\n")
        self.assertNotIn("say no", run("brief.py", self.d).stdout.splitlines()[0])

    def test_a_struck_or_replaced_entry_is_shown_as_such(self):
        """Shown bare, a declined entry read as one that stands (review, 2026-12-22)."""
        self.put(".soul/witness.md", "# W\n" + entry(1, "a", "Declined by the owner 2026-12-20; before: Resolved") + entry(
            2, "b", "Resolved; superseded in part: (1) by T-003") + entry(3, "c", "Resolved"))
        said = run("brief.py", self.d).stdout
        for want in ("T-001 [Declined by the owner 2026-12-20] a", "T-002 [superseded in part: (1) by T-003] b", "T-003 c"):
            self.assertIn(want, said)
        run("home.py", self.d)
        self.assertIn("T-001 \u00b7 Declined by the owner 2026-12-20<", self.get(".ai/soul-home.html"))
        self.put(".soul/witness.md", "# W\n" + entry(1, "a", "Open <b>x</b>"))
        run("home.py", self.d)
        self.assertIn("Open &lt;b&gt;x", self.get(".ai/soul-home.html"))

    def test_an_old_long_handoff_shows_its_next_step_and_the_stage(self):
        self.put("CLAUDE.md", "**Stage: prototype since 2026-12-01.** Things break.\n")
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\nWHERE WE ARE: " + "word " * 1800 + "\nNEXT STEP: weld the gate\n")
        said = run("brief.py", self.d).stdout
        self.assertIn("Its next step: weld the gate", said)
        self.assertIn("Stage: prototype since 2026-12-01", said)
        self.put(".soul/witness.md", "# W\n" + "".join(entry(i, "w " * 90, "Open \u2014 " + "s " * 60) for i in range(1, 4)))
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-19\nWHERE WE ARE: " + ("word " * 15 + "\n") * 120 + "NEXT STEP: weld " + "the gate " * 90 + "\n")
        sys.path.insert(0, TOOLS)
        import brief
        facts, cap = brief.gather(self.d), brief.CAP
        try:
            for brief.CAP in (cap, 5000, 3600):  # as when plan, commits and entries fill the page
                said = brief.context(facts)
                self.assertIn("Its next step: weld", said)
                self.assertTrue(said.endswith("(cut here: read the rest of .soul/handoff.md)"), (brief.CAP, said[-200:]))
        finally:
            brief.CAP = cap

    def test_unchecked_work_shows_its_age_and_comes_due(self):
        self.save("NOW: a\nOWED:\n- the flood height\n  at the bridge\n- the colour\n", "a0000001")
        self.assertNotIn("nobody has checked", self.save("NOW: b\n", "b0000001").stdout)
        self.save("NOW: b\n", "b0000001")  # the same session: not a save older
        text = self.get(".soul/handoff.md")
        self.assertEqual(text.count(", 1 save]"), 2)
        self.assertIn("- the flood height\n  at the bridge [unchecked", text)
        self.assertNotIn("nobody has checked", self.save("NOW: c\n").stdout)
        r = self.save("NOW: d\n").stdout
        self.assertIn("nobody has checked these", r)
        self.assertIn("3 saves]", self.get(".soul/handoff.md"))
        self.assertNotIn("nobody has", self.save("NOW: e\nOWED: the flood height is 2 m\n").stdout)
        self.assertNotIn("unchecked", self.get(".soul/handoff.md"))

    def test_saving_again_in_one_session_adds_no_blank_lines(self):
        """This repo's own note gained one blank line per owed item at every save (2026-12-22)."""
        self.save("NOW: one.\nOWED:\n- the colour\n- the height\n- the bench\n", "a0000001")
        first = self.get(".soul/handoff.md").count("\n")
        for _ in range(3):
            self.save("NOW: one.\n", "a0000001")
        self.assertEqual(self.get(".soul/handoff.md").count("\n"), first)

    def test_check_shows_the_plans_flags_the_ideas_and_the_mind(self):
        self.put(".soul/plan.md", "# Plan \u2014 T\nUpdated: 2026-12-19\n\n## Now\n- [PL01] Rain \u2014 Done \u00b7 after: \u2014 \u00b7 source: T-I001\n"
                 "- [PL02] Frost \u2014 Soon \u00b7 after: PL09 \u00b7 source: x\n\n## Next\n")
        self.put(".soul/ideas.md", "# Ideas\n\n## T-I001 \u2014 Rain\nSTATUS:    Raw\n\n## T-I002 \u2014 Idle\nSTATUS:    Raw\n\n"
                 "## T-I003 \u2014 Growing\nSTATUS:    Maturing\n")
        self.put(".soul/mind.md", "# Mind\n**Last distilled:** 2026-11-01\n")
        self.put(".soul/witness.md", "# Witness log\n" + "".join(entry(i) for i in range(1, 17)))
        said = self.check()
        for want in ("Done, remove once", "Unknown status word", "PL02 \u2192 PL09", "T-I001", "T-I003", "Built or Declined",
                     "The Mind is due: 16 ", "Superseded by"):
            self.assertIn(want, said)
        self.assertNotIn("T-I002", said)

    def test_check_offers_a_plan_once_and_only_when_it_may(self):
        self.assertIn("No plan.md yet", self.check())
        self.assertNotIn("No plan.md yet", self.check(CLAUDE_CODE_SESSION_ATTENDED="0"))
        self.put(".soul/settings.md", "upkeep: off\n")  # stops what Soul starts itself, not this offer
        self.assertIn("No plan.md yet", self.check())
        self.put("inner/.soul/witness.md", "# W\n" + entry(1).replace("T-", "IN-"))
        self.put("inner/.soul/settings.md", "lead: ..\n")
        self.assertNotIn("plan.md", run("save.py", "--check", os.path.join(self.d, "inner")).stdout)
        self.put(".soul/settings.md", "plan: Notes/Roadmap.md\n")
        self.assertIn("Notes/Roadmap.md, and nothing is there", self.check())
        self.put("Notes/Roadmap.md", "x")
        self.assertNotIn("plan", self.check().lower())

    def test_a_replaced_decision_is_marked_and_its_citations_listed(self):
        self.put(".soul/witness.md", "# Witness log\n" + "".join("\n```\nID:          T-00{}\nWHEN:        2026-12-01\nWHAT:        {}\n"
                 "TYPE:        Decision\nSTATUS:      {}\n```\n".format(*x) for x in (
                     (1, "Watering starts at 06:00.", "Resolved"), (2, "The report goes out weekly.", "Resolved \u2014 agreed by Ann,\n  in March"),
                     (3, "Pumps are green.", "Resolved"))))
        self.put("run.py", "START = 6  # T-001\n")
        self.git("init", "-q"); self.git("add", "run.py")
        note = lambda text: run("note.py", self.d, "witness", stdin=text)
        r = note("WHAT: Watering starts at 04:00.\nTYPE: Decision\n").stdout
        self.assertIn("  T-001  Watering starts at 06:00.", r)
        self.assertNotIn("T-003", r)
        r = run("note.py", self.d, "status", "T-001", stdin="Superseded by T-004").stdout
        self.assertIn("run.py:1", r)
        r = note("WHAT: Reports go out daily.\nTYPE: Decision\nREPLACES: T-002, T-003 (the colour)\n")
        self.assertIn("T-003 is now: Resolved; superseded in part: the colour by T-005", r.stdout)
        text = self.get(".soul/witness.md")
        self.assertIn("STATUS:      Superseded by T-005; before: Resolved \u2014 agreed by Ann,\n  in March\n```", text)
        self.assertNotIn("REPLACES", text)
        flags = run("witness-status.py", self.d).stdout
        self.assertNotIn("not in this log", flags)
        self.assertNotIn("neither form", flags)
        self.assertEqual(text.count("ID: "), 5)
        before = self.get(".soul/witness.md")
        self.assertEqual(note("WHAT: x.\nTYPE: Decision\nREPLACES: T-099\n").returncode, 1)
        self.assertEqual(self.get(".soul/witness.md"), before)

    def test_status_in_every_layout_and_never_a_bad_word(self):
        self.put(".soul/ideas.md", "# Ideas\r\n\r\n- **T-I001** \u2014 One\r\n  STATUS:    Raw\r\n- **T-I002** \u2014 Two\r\n\r\n## T-I0010 \u2014 x\r\nSTATUS:    Raw\r\n")
        with open(os.path.join(self.d, ".soul/ideas.md"), "w", encoding="utf-8", newline="") as f:
            f.write("# Ideas\r\n\r\n- **T-I001** \u2014 One\r\n  STATUS:    Raw\r\n- **T-I002** \u2014 Two\r\n\r\n## T-I003 \u2014 x\r\nSTATUS:    Raw\r\n")
        say = lambda i, w: run("note.py", self.d, "status", i, stdin=w).returncode
        self.assertEqual([say("T-I001", "Built \u2014 T-001"), say("T-I002", "Parked"), say("T-I003", "Maturing")], [0, 0, 0])
        self.assertEqual([say("T-I001", "Finished"), say("T-I009", "Built"), say("T-I001", "Built, mostly")], [1, 1, 1])
        with open(os.path.join(self.d, ".soul/ideas.md"), encoding="utf-8", newline="") as f:
            text = f.read()
        self.assertEqual(text.count("\n"), text.count("\r\n"))
        out = run("ideas-status.py", self.d).stdout
        self.assertIn("1 open (Raw 0, Maturing 1) \u00b7 1 parked \u00b7 1 closed", out)
        self.assertNotIn("Two STATUS", out)

    def test_the_start_names_what_the_handoff_does_not_know(self):
        self.put("docs/adr/1.md", "x")
        self.save("NOW: a\nRUNNING: a render\nDETAILS: docs/adr/1.md, docs/adr/2.md\n")
        self.put(".soul/plan.md", "# Plan \u2014 T\n\n## Now\n\n## Next\n- [PL01] Rain \u2014 Todo \u00b7 after: \u2014 \u00b7 source: x\n")
        self.put(".soul/mind.md", "# Mind\n**Last distilled:** 2026-11-01\n")
        self.more(2)
        said = run("brief.py", self.d).stdout
        for want in ("added after it: T-002", "not found: docs/adr/2.md\n", "then: PL01", "Work was left RUNNING", "last distilled 2026-11-01"):
            self.assertIn(want, said)

    def test_a_long_handoff_keeps_its_foot(self):
        self.put(".soul/witness.md", "# W\n" + entry(1, "The park has a path.").replace("2026-12-20", datetime.date.today().isoformat()))
        self.save("NOW: a\nASK: which colour?\nOWED:\n" + "".join("- item {} {}\n".format(i, "word " * 20) for i in range(80)) +
                  "RUNNING: a render\nWATCH OUT: the pump is loud\n")
        said = run("brief.py", self.d).stdout
        for want in ("which colour?", "a render", "the pump is loud", "NEW ENTRIES: T-001", "more OWED lines"):
            self.assertIn(want, said)

    def test_a_helper_agent_is_given_the_promises(self):
        self.assertIsNone(self.hook("promises.py", "agent-hook"))
        run("promises.py", "add", self.d, stdin=TREE)
        out = self.hook("promises.py", "agent-hook")["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SubagentStart")
        self.assertIn(TREE, out["additionalContext"])
        with open(os.path.join(os.path.dirname(TOOLS), "hooks", "hooks.json"), encoding="utf-8") as f:
            self.assertIn("promises.py agent-hook", json.dumps(json.load(f)["hooks"]["SubagentStart"]))

    def test_a_broken_link_beside_a_root_record(self):
        os.rename(os.path.join(self.d, ".soul/witness.md"), os.path.join(self.d, "witness.md"))
        os.rmdir(os.path.join(self.d, ".soul"))
        os.symlink(os.path.join(self.d, "gone"), os.path.join(self.d, ".soul"))
        r = run("note.py", self.d, "witness", stdin="WHAT: y.\nTYPE: Work\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("link here is broken", r.stdout)
        self.assertIn("T-002", self.get("witness.md"))


class Layouts(Case):
    """Every layout the record allows, and the cases a review broke on 2026-12-20: a status change
    edits one line, the one the status tools read, or refuses and writes nothing."""

    def status(self, eid, words):
        return run("note.py", self.d, "status", eid, stdin=words)

    def same_but(self, rel, before, *lines):
        """The file is `before` with only these lines changed or added."""
        import collections
        after, was = collections.Counter(self.get(rel).split("\n")), collections.Counter(before.split("\n"))
        self.assertEqual((sorted((after - was).elements()), sum((was - after).values()) <= len(lines)),
                         (sorted(lines), True), self.get(rel))

    def test_a_list_idea_whose_title_wraps_and_has_no_state(self):
        text = ('# Ideas\n\n- **T-I001** \u2014 A quieter pump, so that the ducks\n  sleep. The owner: "rubber feet first".\n'
                '- **T-I002** \u2014 Two\n  STATUS:    Raw\n  The owner: "later".\n  - a sub-point\n')
        self.put(".soul/ideas.md", text)
        self.assertEqual(self.status("T-I001", "Parked").returncode, 0)
        self.same_but(".soul/ideas.md", text, "  STATUS:    Parked")
        self.assertEqual(self.get(".soul/ideas.md").index("STATUS:    Parked") > self.get(".soul/ideas.md").index("rubber"), True)
        self.assertEqual(self.status("T-I002", "Maturing").returncode, 0)
        self.assertIn('  STATUS:    Maturing\n  The owner: "later".\n  - a sub-point\n', self.get(".soul/ideas.md"))
        self.assertEqual(self.status("T-I001", "Built \u2014 T-001").returncode, 0)
        self.assertEqual(run("ideas-status.py", self.d).stdout.count("Two STATUS"), 0)

    def test_a_quoted_status_line_or_two_entries_with_one_id_are_refused(self):
        text = ("# Witness log\n\n```\nID:          T-001\nWHEN:        2026-12-01\nWHAT:        It said\n"
                "STATUS: Open, says the old tool\n  and more\nTYPE:        Work\nSTATUS:      Open\n```\n" + entry(2) + entry(2))
        self.put(".soul/witness.md", text)
        for eid in ("T-001", "T-002"):
            r = self.status(eid, "Resolved")
            self.assertEqual((r.returncode, "by hand" in r.stderr), (1, True), r.stderr)
        self.assertEqual(self.get(".soul/witness.md"), text)

    def test_never_a_line_outside_the_entry(self):
        text = ("# Ideas\n\n## T-I001 \u2014 pump\nbody\n\n## Release notes\nSTATUS: shipping Friday, ask Ann\n\n"
                "```\n- **T-I002** \u2014 quoted\n  STATUS:    Raw\n```\n- **T-I002..I004 \u2014 all shipped**\n\n## T-I002 \u2014 real\nSTATUS:    Raw\n")
        self.put(".soul/ideas.md", text)
        self.assertEqual(self.status("T-I001", "Parked").returncode, 0)
        self.assertEqual(self.status("T-I002", "Built").returncode, 0)
        self.same_but(".soul/ideas.md", text, "STATUS:    Parked", "STATUS:    Built")
        out = self.get(".soul/ideas.md")
        self.assertIn("## T-I001 \u2014 pump\nSTATUS:    Parked\nbody\n", out)
        self.assertIn("STATUS: shipping Friday, ask Ann\n", out)
        self.assertIn("## T-I002 \u2014 real\nSTATUS:    Built\n", out)

    def test_a_long_wrapped_status_keeps_every_word(self):
        long = "".join("\n  line {} of the old note".format(i) for i in range(24))
        text = "# Witness log\n" + entry(1, "A.", "Resolved \u2014 run by Ann" + long) + entry(2, "B.")
        self.put(".soul/witness.md", text)
        r = self.status("T-001", "Superseded by T-002")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.same_but(".soul/witness.md", text, "STATUS:      Superseded by T-002; before: Resolved \u2014 run by Ann")
        r = run("note.py", self.d, "witness", stdin="WHAT: C.\nTYPE: Decision\nREPLACES: T-002 (1), T-002 (3)\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("STATUS:      Open; superseded in part: 1 by T-003; 3 by T-003\n", self.get(".soul/witness.md"))
        flags = run("witness-status.py", self.d).stdout
        self.assertNotIn("neither form", flags)
        self.assertNotIn("not in this log", flags)

    def test_two_letter_ids_and_a_heading_log(self):
        text = ("# Witness log\n\n## HL-WA001 \u2014 pump\n- **WHEN:** 2026-12-01\n- **WHAT:** It runs.\n"
                "  - **HL-WA002** takes the pump\n- **STATUS:** Resolved\n\n## HL-WA002 \u2014 relay\n- **WHEN:** 2026-12-02\n"
                "- **WHAT:** A relay.\n- **STATUS:** Open\n")
        self.put(".soul/witness.md", text)
        r = self.status("HL-WA002", "Resolved")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.same_but(".soul/witness.md", text, "- **STATUS:** Resolved")
        self.assertIn("- **WHAT:** A relay.\n- **STATUS:** Resolved\n", self.get(".soul/witness.md"))
        r = run("note.py", self.d, "witness", stdin="WHAT: x.\nTYPE: Work\n")
        self.assertEqual((r.returncode, "HL-WA003" in r.stdout), (0, True), r.stderr)

    def test_superseded_needs_an_entry_that_is_there(self):
        self.put(".soul/witness.md", "# Witness log\n" + entry(1) + entry(2))
        before = self.get(".soul/witness.md")
        for bad in ("Superseded", "Superseded by T-099", "Resolved; superseded in part: x by T-001", "Superseded by T-001",
                    "Superseded by docs/T-002.md", "Resolved, superseded by T-002", "Superseded by T-002 and notes.md",
                    "Resolved; superseded in part: x by T-002 and -049"):
            self.assertEqual(self.status("T-001", bad).returncode, 1, bad)
        self.assertEqual(self.get(".soul/witness.md"), before)

    def test_the_same_word_keeps_the_note(self):
        self.put(".soul/witness.md", "# Witness log\n" + entry(1, "A.", "Resolved \u2014 fixed in commit abc, see PR 12") +
                 entry(2, "B.", "Open: waiting on the vendor\n  until Friday") + entry(3, "C.", "Open"))
        for eid in ("T-001", "T-002"):
            self.assertEqual(self.status(eid, eid == "T-001" and "Resolved" or "Open").returncode, 0)
        text = self.get(".soul/witness.md")
        self.assertIn("STATUS:      Resolved; before: Resolved \u2014 fixed in commit abc, see PR 12\n", text)
        self.assertIn("STATUS:      Open; before: Open: waiting on the vendor\n  until Friday\n", text)
        r = run("note.py", self.d, "witness", stdin="WHAT: D.\nTYPE: Decision\nREPLACES: T-002 (the colour)\n")
        self.assertEqual(r.returncode, 1)  # a wrapped STATUS takes a part mark only by hand
        self.status("T-001", "Resolved; superseded in part: the colour by -049")
        self.put(".soul/witness.md", self.get(".soul/witness.md").replace(
            "Resolved; before: Resolved \u2014 fixed", "Resolved; before: Open \u2014 x; superseded in part: c by -049; before: R"))
        self.assertIn("-049", run("witness-status.py", self.d).stdout)

    def test_a_bom_and_odd_line_breaks(self):
        with open(os.path.join(self.d, ".soul/ideas.md"), "w", encoding="utf-8") as f:
            f.write("\ufeff```\nID:        T-I001\nIDEA:      a\n```\n\n## T-I002 \u2014 b\nSTATUS: Raw\n")
        self.assertEqual(self.status("T-I001", "Built").returncode, 0)
        out = run("ideas-status.py", self.d).stdout
        self.assertIn("1 open (Raw 1", out)
        self.assertNotIn("No state", out)
        self.put(".soul/witness.md", "# Witness log\n\nID:          T-001\nWHEN:        2026-12-20\nWHAT:        A.\n"
                 "STATUS: Open\u2028more words\n\nID:          T-002\nWHEN:        2026-12-20\nWHAT:        B.\nSTATUS:\n")
        self.assertEqual([self.status("T-001", "Resolved").returncode, self.status("T-002", "Resolved").returncode], [0, 0])
        text = self.get(".soul/witness.md")
        self.assertIn("STATUS: Resolved\u2028more words\n", text)  # the break stays where it was
        self.assertIn("STATUS: Resolved\n", text)

    def test_the_pre_write_check_catches_a_change_elsewhere(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("note_t", os.path.join(TOOLS, "note.py"))
        note = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(note)
        old = "# Witness log\n" + entry(1, "A.") + entry(2, "B.")
        for new, changed in ((old.replace("WHAT:        B.", "WHAT:        X."), {}),
                             (old.replace("STATUS:      Open", "STATUS:      Resolved"), {"T-001": "Resolved"})):
            with self.assertRaises(note.Refuse):
                note._same_but("witness", old, new, changed)
        with open(os.path.join(self.d, ".soul/ideas.md"), "w", encoding="utf-8") as f:
            f.write("# Ideas\n\n```\n## T-I001 \u2014 a\nSTATUS:    Raw\n")
        r = run("note.py", self.d, "idea", stdin="b\n")
        self.assertEqual((r.returncode, "fence" in r.stderr), (1, True))

    def test_archived_ids_are_never_reused_and_still_count_as_new(self):
        self.put(".soul/witness.md", "# Witness log\n" + entry(1) + entry(2))
        run("save.py", self.d, stdin="NOW: a\n")
        self.put(".soul/witness/2026.md", "# Archive\n" + entry(1) + entry(2))
        self.put(".soul/witness.md", "# Witness log \u00b7 IDs T-001, T-002\n")
        r = run("note.py", self.d, "witness", stdin="WHAT: y.\nTYPE: Work\n")
        self.assertIn("T-003", r.stdout)
        self.assertIn("Added T-003 ", run("save.py", self.d, stdin="NOW: b\n").stdout)

    def test_a_struck_entry_is_not_announced_again(self):
        run("save.py", self.d, stdin="NOW: a\n", env={"CLAUDE_CODE_SESSION_ID": "same0001"})
        self.status("T-001", "Declined by the owner 2026-12-20")
        r = run("save.py", self.d, stdin="NOW: b\n", env={"CLAUDE_CODE_SESSION_ID": "same0001"})
        self.assertNotIn("Added", r.stdout)
        self.assertNotIn("say no", run("brief.py", self.d).stdout.splitlines()[0])

    def test_only_owed_and_running_come_due(self):
        save = lambda n: run("save.py", self.d, stdin=n).stdout
        save("NOW: a\nOWED: one thing\nRUNNING: a render\nWATCH OUT:\n- the pump\n")
        for n in range(3):
            said = save("NOW: b\nOWED: one thing, checked\n")
        self.assertIn("nobody has checked", said)
        self.assertIn("a render [unchecked since", said)
        self.assertNotIn("the pump", said.split("nobody has checked")[1])

    def test_a_save_of_another_project_does_not_count_here(self):
        with tempfile.TemporaryDirectory() as other:
            os.makedirs(os.path.join(other, ".soul"))
            with open(os.path.join(other, ".soul", "witness.md"), "w") as f:
                f.write("# Witness log\n" + entry(1))
            r = run("save.py", other, stdin="NOW: x\n")
            self.assertTrue(r.stdout.startswith("saved " + os.path.join(other, ".soul", "handoff.md")), r.stdout)

    def test_the_start_names_settled_work(self):
        self.put(".soul/ideas.md", "# Ideas\n\n## T-I001 \u2014 pump\nSTATUS:    Raw\n")
        run("save.py", self.d, stdin="NOW: a\nNEXT: build T-I001\nDETAILS: $HOME/notes/road.md, my docs/plan two/x.md\n")
        self.status("T-I001", "Declined \u2014 by the owner 2026-12-20")
        said = run("brief.py", self.d).stdout
        self.assertIn("settled now: T-I001 (Declined)", said)
        self.assertNotIn("not found", said)


class Home(Case):
    def page(self):
        r = run("home.py", self.d)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return self.get(".ai/soul-home.html")

    def test_shows_what_waits_and_what_is_kept(self):
        run("promises.py", "add", self.d, stdin=TREE)
        r = run("save.py", self.d, stdin="NOW: one.\nNEXT: plant it\nASK:\n- which colour?\n- how tall?\nOWED: see docs/a b/x.md, docs/plan.md and ../out/y.md.\n")
        self.assertIn("soul-home.html", r.stdout)
        page = self.get(".ai/soul-home.html")
        for want in ("Waiting for you", "<li>which colour?</li><li>how tall?</li>", TREE, "plant it", "The park has a path."):
            self.assertIn(want, page)
        self.assertLess(page.index("how tall?"), page.index("Still open"))
        self.put("docs/plan.md", "x");
        self.assertIn('<a href="../docs/plan.md">docs/plan.md</a> and ../out/y.md', self.page())
        self.assertIn("2 waiting for you", self.hook("brief.py", "session-start", source="startup")["systemMessage"])
        run("save.py", self.d, stdin="NOW: one.\nASK: none\n")  # open work is not a question for the owner
        page = self.page()
        self.assertIn("Nothing is waiting for you", page)
        self.assertIn("Still open", page)

    def test_old_layout(self):
        self.put(".soul/handoff.md", "# Handoff cursor \u2014 2026-12-20\nNEXT-SESSION FOCUS: none given\n"
                 "WHERE WE ARE (run `git status`): all well\nOPEN GATES:  one [read]\n             two [read]\n"
                 "NEXT STEP:   plant it [read]\nNEW ENTRIES: none\n")
        page = self.page()
        for want in ("all well</li>", "<li>one</li><li>two</li>", "<li>plant it</li>"):
            self.assertIn(want, page)
        self.assertNotIn("FOCUS", page)

    def test_record_text_cannot_run_as_code(self):
        bad = "<script>alert(1)</script><img src=x onerror=alert(1)>"
        self.put(".soul/witness.md", "# W\n" + entry(1, bad))
        self.put(".soul/promises.md", "- " + bad + "\n")
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\nNOW: " + bad + "\nASK: " + bad + "\nOWED: " + bad + "\n")
        page = self.page()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("&lt;script&gt;alert"), 5)

    def test_plan_dates_and_ids_cannot_run_as_code_either(self):
        self.put(".soul/plan.md", "# Plan\nUpdated: 2026-12-20\n\n## Now\n\n- [PL01] <img src=x> \u2014 Doing \u00b7 after: \u2014 \u00b7 source: <img src=y>\n")
        self.put(".soul/witness.md", "# W\n" + entry(1).replace("WHEN:        2026-12-20", "WHEN:        <img src=z>"))
        self.assertNotIn("<img", self.page())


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

    def test_headings_that_are_not_entries_do_not_number_them(self):
        self.put(".soul/witness.md", "# W\n" + entry(1) + "\n## ISO-9001 audit notes\ntext\n  - **JIRA-4821** closed\n")
        self.assertIn("Added T-002", self.note("witness", "WHAT: y.\nTYPE: Work\n").stdout)
        self.assertNotIn("ISO", run("save.py", self.d, stdin="NOW: x\n").stdout)
        self.put(".soul/witness.md", "# W\n" + entry(29).replace("T-", "HL-W"))
        self.assertIn("Added HL-W030", self.note("witness", "WHAT: y.\nTYPE: Work\n").stdout)
        self.assertIn("Added HL-I001", self.note("idea", "a pump\n").stdout)

    def test_a_fence_cannot_hide_later_ideas_and_a_linked_store_keeps_its_file(self):
        self.assertEqual(self.note("idea", "one\n```\nopen\n").returncode, 1)
        with tempfile.TemporaryDirectory() as other:
            real, link = os.path.join(other, "w.md"), os.path.join(self.d, ".soul", "witness.md")
            os.replace(link, real); os.symlink(real, link)
            self.assertIn("to .soul/", self.note("witness", "WHAT: y.\nTYPE: Work\n").stdout)
            self.assertTrue(os.path.islink(link))
            with open(real) as f:
                self.assertIn("T-002", f.read())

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

    def test_a_soul_project_with_no_record_file_yet_keeps_the_capture(self):
        """Refused with exit 3, "say nothing", so what the AI kept there was lost (review, 2026-12-22)."""
        os.remove(os.path.join(self.d, ".soul/witness.md"))
        self.put(".claude/rules/soul.md", self.get_rules())
        for mode, text in (("witness", "WHAT: y.\nTYPE: Work\n"), ("idea", "A pump\n")):
            said = self.note(mode, text)
            self.assertEqual((said.returncode, "ask the owner" in said.stderr), (1, True), said.stderr)
        self.assertIn("Added PARK-001 to .soul/witness.md", self.note("witness", "WHAT: y.\nTYPE: Work\n", "--code", "PARK").stdout)
        self.assertIn("Added PARK-I001 to .soul/ideas.md", self.note("idea", "A pump\n").stdout)

    def get_rules(self):
        made = tempfile.mkdtemp(dir=self.d)
        os.makedirs(os.path.join(made, ".soul"))
        run("rules-copy.py", "write", made)
        with open(os.path.join(made, ".claude/rules/soul.md"), encoding="utf-8") as f:
            return f.read()

    def test_a_broken_link_and_a_root_ideas_file(self):
        import shutil
        shutil.rmtree(os.path.join(self.d, ".soul"))
        os.symlink(os.path.join(self.d, "gone"), os.path.join(self.d, ".soul"))
        self.assertEqual(self.note("idea", "x\n").returncode, 1)
        self.put("ideas.md", "# Ideas\n\n## T-I001 \u2014 x\nSTATUS:    Raw\n")
        r = self.note("idea", "A pump\n")
        self.assertIn("Added T-I002 to ideas.md", r.stdout + r.stderr)
        self.assertIn("link here is broken", r.stdout)

    def test_older_logs_it_cannot_add_to_say_why(self):
        log = "# W\n\n## W001 \u2014 a\nwords\n"
        self.put(".soul/witness.md", log)
        self.assertIn("its own way (W001)", self.note("witness", "WHAT: y.\nTYPE: Work\n").stderr)
        log = "# W\n\n## HL-W001 \u2014 a\n- **WHEN:** session 1\n- **STATUS:** Open\n"
        self.put(".soul/witness.md", log)
        self.assertIn("a heading with the id HL-W002", self.note("witness", "WHAT: y.\nTYPE: Work\n").stderr)
        self.assertEqual(self.get(".soul/witness.md"), log)
        self.put(".soul/witness.md", "# W\n" + entry(1))
        self.assertIn("second STATUS", self.note("witness", "WHAT: y.\n  STATUS: odd\nTYPE: Work\n").stderr)

    def test_a_worktree_never_holds_the_only_copy(self):
        """A record begun in a linked worktree went with it when it was removed (review, 2026-12-22)."""
        import shutil
        shutil.rmtree(os.path.join(self.d, ".soul"))
        self.put("CLAUDE.md", "Run /soul-handoff at the end. @.claude/rules/soul.md\n"); self.put(".gitignore", ".soul/\n")
        self.git("init", "-q"); self.git("add", "-A"); self.git("commit", "-qm", "x")
        with tempfile.TemporaryDirectory() as other:
            wt = os.path.join(other, "wt")
            self.git("worktree", "add", "-q", wt, "-b", "wt")
            r = run("note.py", wt, "witness", "--code", "PARK", stdin="WHAT: y.\nTYPE: Work\n")
            self.assertIn("Added PARK-001", r.stdout, r.stderr)
            self.assertIn("1 added", run("promises.py", "add", wt, stdin="a").stdout)
            self.assertFalse(os.path.exists(os.path.join(wt, ".soul")))
            self.assertIn("PARK-001", self.get(".soul/witness.md"))
            self.assertIn('"a"', self.get(".soul/promises.md"))

    @unittest.skipIf(os.name == "nt", "PATH is searched another way")
    def test_no_git_on_the_machine(self):
        with tempfile.TemporaryDirectory() as empty:
            for args, text in ((("note.py", self.d, "witness"), "WHAT: y.\nTYPE: Work\nREPLACES: T-001\n"),
                               (("promises.py", "add", self.d), "a"), (("save.py", self.d), "NOW: a\n")):
                r = run(*args, stdin=text, env={"PATH": empty})
                self.assertEqual((r.returncode, r.stderr), (0, ""), args)
        self.assertIn("Superseded by T-002", self.get(".soul/witness.md"))

    def test_a_vault_that_holds_the_record_and_the_owners_own_witness_file(self):
        sys.path.insert(0, TOOLS)
        import note, record
        os.remove(os.path.join(self.d, ".soul/witness.md"))
        v = record.vault()
        real, v.check = v.check, lambda p: {"state": "not-linked", "vault_has": "park", "target": "x"}
        try:
            with self.assertRaises(record.Refuse) as e:
                note.add(self.d, "witness", "WHAT: y.\nTYPE: Work\n", "PARK")
            self.assertIn("vault holds", e.exception.args[1])
        finally:
            v.check = real
        self.put("witness.md", "What the witness said in court.\n")
        self.put("CLAUDE.md", "@.claude/rules/soul.md /soul-handoff\n"); run("rules-copy.py", "write", self.d)
        self.assertIn("to .soul/witness.md", self.note("witness", "WHAT: y.\nTYPE: Work\n", "--code", "PARK").stdout)
        self.assertEqual(self.get("witness.md"), "What the witness said in court.\n")

    def test_a_vault_on_another_drive(self):
        sys.path.insert(0, TOOLS)
        import note
        def other_drive(*a):
            raise ValueError("path is on mount 'D:', start on mount 'C:'")
        real, os.path.relpath = os.path.relpath, other_drive
        try:
            self.assertEqual(note.add(self.d, "witness", "WHAT: y.\nTYPE: Work\n")[:2], ("T-002", ".soul/witness.md"))
        finally:
            os.path.relpath = real

    def test_a_new_project_needs_a_code_once(self):
        self.put(".soul/witness.md", "# Witness log\n")
        said = self.note("idea", "x\n")
        self.assertEqual((said.returncode, "ask the owner" in said.stderr), (1, True))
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
        self.put(".soul/handoff.md", "# Handoff \u2014 2026-12-20\nNOW: x\nASK: which colour?\nOWED: an open check\n")
        self.put(".soul/ideas.md", "# Ideas\n\n## T-I001 \u2014 A pump\nSTATUS:    Raw\n")
        self.put("CLAUDE.md", "# P\n\n**Stage: pre-release** since 2026-12-01\nNext stage when: a user asks\n\nother\n")
        text = self.options()
        for want in ("OWNER\nwhich colour?", "HANDOFF\nan open check", "A pump", "T-001", "a user asks"):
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


class SideBySide(Case):
    """Several sessions in one folder (SOUL-324, Q146)."""

    def began(self, sid, minutes):
        when = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
        self.put("cfg/projects/p/{}.jsonl".format(sid), json.dumps({"type": "mode"}) + "\n" + json.dumps(
            {"timestamp": when.strftime("%Y-%m-%dT%H:%M:%S.000Z")}) + "\n")
        return {"CLAUDE_CODE_SESSION_ID": sid, "CLAUDE_CONFIG_DIR": os.path.join(self.d, "cfg")}

    def save(self, text, env):
        r = run("save.py", self.d, stdin=text, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.d, ".soul", "handoff.md"), encoding="utf-8") as f:
            return f.read()

    def test_a_save_keeps_the_next_step_of_a_session_beside_it(self):
        hall, side, bath, next_day = (self.began(x * 8 + "-1", m) for x, m in (("a", -60), ("b", -30), ("d", -20), ("c", 2)))
        self.save("NOW: painting the hall.\nNEXT: hall: the second coat.", hall)
        got = self.save("NOW: a side question answered.\nNEXT: nothing owed", side)
        self.assertIn("NEXT: - hall: the second coat.", got.replace("NEXT:\n", "NEXT: "))
        got = self.save("NOW: tiles are up.\nNEXT: bath: the grout.", bath)
        self.assertRegex(got, r"NEXT:\s*- bath: the grout\.\n- hall: the second coat\.")
        r = run("brief.py", "session-start", cwd=self.d, stdin=json.dumps({"cwd": self.d, "source": "startup"}))
        self.assertIn("next: bath: the grout. / hall: the second coat.", json.loads(r.stdout)["systemMessage"])
        got = self.save("NOW: the hall is done.\nNEXT: bath: the grout.", next_day)  # it began after, and picked all up
        self.assertNotIn("second coat", got)

    def test_where_the_start_is_not_known_nothing_changes(self):
        self.save("NOW: one.\nNEXT: go on.", {"CLAUDE_CODE_SESSION_ID": "aaaaaaaa-1"})
        self.assertNotIn("NEXT", self.save("NOW: two.", {"CLAUDE_CODE_SESSION_ID": "../../x"}))


if __name__ == "__main__":
    unittest.main()
