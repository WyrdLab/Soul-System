"""Behaviour test for tools/plan-status.py, the plan report (SOUL-I098).

FENCE: plan.md holds the accepted work that spans sessions (operations/plan-format.md).
This script prints Now, the head of Next and counts for the rest, and it flags what
would mislead a reader: an item with no status or a word outside the five (matched
exactly, never mapped), a duplicate id (a project's P01 clashed with its tasks P1-P6),
a Done item still in Now, Next or Later (remove it once its witness entry exists), a
Dropped or Deferred item outside "Deferred and dropped" (move it there and keep the
reason, never delete it), an `after:` naming an id the plan does not hold or a Dropped
item, and an `Updated:` date older than the cursor's. An older plan with a
`## Done` or `## Replaced decisions` section is read and named, not a crash. It is a
report, not a gate: exit 0 always, a missing or unreadable file included.

--summary (SOUL-I098 round 3) is the short block for "where are we in the plan?": done
since the window start (from the plan's git history, through a .soul symlink into a
vault repo too), Now, Next with what each waits on, and the follow-up trend; with no
history it says so and still prints the rest. The default report and --json do not
change.

v3.19.0: for a project dir, Soul's plan is the plan.md beside witness.md, never a
project's own plan.md elsewhere (PL25); --json lists the items of every section, and
a list line that is not a [PLnn] item is flagged, not dropped (PL15).

Each case writes a plan to a temp folder and runs the script as a session does.

Run: python3 tools/test_plan_status.py  (exit 0 = PASS)
"""

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plan-status.py")

PLAN = """# Plan — HEATLAB
Updated: 2026-11-20 by a model in a tool
Status words: Todo · Doing · Deferred · Done · Dropped
Rule: no new pump models without the owner's word.

## Now
- [PL01] Wire the second heater — Doing · after: — · source: HEATLAB-012

## Next (in order)
- [PL02] Size the drain tank — Todo · after: PL01 · source: HEATLAB-013
- [PL03] Write the run notes — Todo, short · after: — · source: HEATLAB-014 · kind: record
- [PL04] Check the valve table — Todo · after: PL03 · source: HEATLAB-015
- [PL05] Port the heater map — Todo · after: PL09 · source: ideas HEATLAB-I002
- [PL06] Plot the warm-up — Todo · after: — · source: HEATLAB-016
- [PL07] Tidy the input deck — Todo · after: — · source: HEATLAB-017
- [PL08] Second rig test — Todo · after: PL01, PL06 · source: HEATLAB-018

## Later
- [PL10] Calibrate against the rig — Todo · after: PL08 · source: HEATLAB-019
- [PL11] Export the model — Todo · after: PL10 · source: HEATLAB-019

## Deferred and dropped (with the reason)
- [PL09] Move to the new solver — Deferred, waits for the licence · after: — · source: HEATLAB-020
- [PL12] Keep the old plotting script — Dropped, the notebook replaced it · source: HEATLAB-021

## Open follow-ups (from reviews)
- [PL13] Rename the bus signals — Todo · source: review of PL01
"""

FLAG_KEYS = ("no_status", "unknown_status", "duplicate", "done_in_open", "to_deferred",
             "unknown_after", "after_dropped")


class PlanStatus(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="soul-plan-status-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, text, rel="plan.md"):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, _TOOL, *args], capture_output=True, text=True)
        return r.returncode, r.stdout, r.stderr

    def report(self, text, rel="plan.md"):
        code, out, err = self.run_tool(self.write(text, rel), "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_sections_and_counts(self):
        rep = self.report(PLAN)
        self.assertEqual([(i["id"], i["status"]) for i in rep["now"]], [("PL01", "Doing")])
        self.assertEqual([i["id"] for i in rep["next"]],
                         ["PL02", "PL03", "PL04", "PL05", "PL06", "PL07", "PL08"])
        self.assertEqual(rep["counts"], {"now": 1, "next": 7, "later": 2, "deferred": 2,
                                         "follow_ups": 1})
        self.assertEqual(rep["updated"], "2026-11-20")
        self.assertEqual([rep[k] for k in FLAG_KEYS], [[]] * len(FLAG_KEYS))
        self.assertIsNone(rep["stale"])
        self.assertEqual(rep["other_sections"], [])

    def test_title_and_after(self):
        rep = self.report(PLAN)
        by_id = {i["id"]: i for i in rep["next"]}
        # The title stops before the status; the kind field is not part of it.
        self.assertEqual(by_id["PL03"]["title"], "Write the run notes")
        self.assertEqual(by_id["PL08"]["after"], ["PL01", "PL06"])
        # PL01 is Doing, so PL02 waits on it; PL09 is Deferred, so PL05 waits too;
        # PL04's PL03 is Todo; PL06 has no after.
        self.assertEqual(by_id["PL02"]["waiting_on"], ["PL01"])
        self.assertEqual(by_id["PL05"]["waiting_on"], ["PL09"])
        self.assertEqual(by_id["PL04"]["waiting_on"], ["PL03"])
        self.assertEqual(by_id["PL06"]["waiting_on"], [])

    def test_status_after_a_kind_field(self):
        # One trial plan wrote the kind before the status:
        # `- [PL20] text · kind: structure — Todo, note · after: — · source: …`.
        rep = self.report("## Next (in order)\n"
                          "- [PL20] Retest the tee at a low flow · kind: structure — Todo, "
                          "owner asked · after: — · source: HEATLAB-030\n")
        self.assertEqual(rep["next"], [{"id": "PL20", "status": "Todo",
                                        "title": "Retest the tee at a low flow",
                                        "after": [], "waiting_on": []}])
        self.assertEqual(rep["unknown_status"] + rep["no_status"], [])

    def test_text_report_shows_now_and_first_five_of_next(self):
        code, out, err = self.run_tool(self.write(PLAN))
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertTrue(lines[0].endswith(": Now 1 · Next 7 · Later 2 · Deferred and "
                                          "dropped 2 · Open follow-ups 1"), out)
        self.assertEqual(lines[1], "Now:")
        self.assertEqual(lines[2].split(), ["PL01", "Doing", "Wire", "the", "second",
                                            "heater"])
        self.assertEqual(lines[3], "Next (in order):")
        self.assertEqual([ln.split()[0] for ln in lines[4:9]],
                         ["PL02", "PL03", "PL04", "PL05", "PL06"])
        self.assertTrue(lines[4].endswith("(waits on PL01)"), lines[4])
        self.assertFalse(lines[5].endswith(")"), lines[5])
        self.assertEqual(lines[9].strip(), "…2 more")
        self.assertEqual(len(lines), 10, out)

    def test_empty_now(self):
        text = PLAN.replace("- [PL01] Wire the second heater — Doing · after: — · "
                            "source: HEATLAB-012\n", "- (nothing in work)\n")
        code, out, _ = self.run_tool(self.write(text))
        lines = out.splitlines()
        self.assertEqual(lines[1], "Now: nothing in work")
        self.assertEqual(lines[2], "Next (in order):")

    def test_no_status_and_unknown_word(self):
        text = PLAN + ("\n## Later\n- [PL30] No status here · after: — · source: x\n"
                       "- [PL31] Lower case — todo · after: —\n"
                       "- [PL32] A word outside the five — Blocked on the rig · source: y\n")
        rep = self.report(text)
        self.assertEqual(rep["no_status"], ["PL30"])
        self.assertEqual(rep["unknown_status"], [
            {"id": "PL31", "value": "todo"},
            {"id": "PL32", "value": "Blocked on the rig"}])
        self.assertEqual(rep["counts"]["later"], 5)
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("No status (1): PL30", out)
        self.assertIn('Unknown status word (2): PL31 "todo", PL32 "Blocked on the rig"', out)

    def test_duplicate_id(self):
        text = PLAN + "- [PL02] A second item with an old id — Todo · source: z\n"
        rep = self.report(text)
        self.assertEqual(rep["duplicate"], ["PL02"])
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("Duplicate id (1): PL02", out)

    def test_a_later_duplicate_does_not_overwrite_the_first_status(self):
        # PL01 is Doing in Now; a later PL01 marked Done must not make PL02's after: met.
        text = PLAN + "- [PL01] A reused id — Done · source: z\n"
        rep = self.report(text)
        self.assertEqual(rep["duplicate"], ["PL01"])
        self.assertEqual([i["waiting_on"] for i in rep["next"] if i["id"] == "PL02"],
                         [["PL01"]])

    def test_done_in_an_open_section_goes_once_witnessed(self):
        text = PLAN.replace("Tidy the input deck — Todo", "Tidy the input deck — Done, "
                            "commit abc123")
        rep = self.report(text)
        self.assertEqual(rep["done_in_open"], [{"id": "PL07", "section": "Next"}])
        self.assertEqual(rep["to_deferred"], [])
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("Done, remove once its witness entry exists (1): PL07 (Next)",
                      out.splitlines())

    def test_dropped_or_deferred_outside_its_section_moves_there(self):
        # A Dropped item carries its reason: the flag must not invite deleting it.
        text = (PLAN.replace("Export the model — Todo", "Export the model — Dropped, not "
                             "needed")
                .replace("Plot the warm-up — Todo", "Plot the warm-up — Deferred, no rig")
                .replace("Rename the bus signals — Todo", "Rename the bus signals — "
                         "Dropped, kept the names"))
        rep = self.report(text)
        self.assertEqual(rep["to_deferred"], [
            {"id": "PL06", "status": "Deferred", "section": "Next"},
            {"id": "PL11", "status": "Dropped", "section": "Later"},
            {"id": "PL13", "status": "Dropped", "section": "Open follow-ups"}])
        self.assertEqual(rep["done_in_open"], [])
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("Move to Deferred and dropped, keep the reason (3): PL06 Deferred "
                      "(Next), PL11 Dropped (Later), PL13 Dropped (Open follow-ups)",
                      out.splitlines())
        self.assertNotIn("can go", out)

    def test_after_a_dropped_item_is_flagged_not_waited_on(self):
        text = PLAN.replace("[PL06] Plot the warm-up — Todo · after: —",
                            "[PL06] Plot the warm-up — Todo · after: PL12")
        rep = self.report(text)
        pl06 = [i for i in rep["next"] if i["id"] == "PL06"][0]
        self.assertEqual(pl06["waiting_on"], [])
        self.assertEqual(rep["after_dropped"], [{"id": "PL06", "after": "PL12"}])
        self.assertEqual(rep["unknown_after"], [])
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("after: depends on a dropped item (1): PL06 → PL12", out.splitlines())
        # A Done dependency is met: neither waited on nor flagged.
        text = PLAN.replace("Wire the second heater — Doing", "Wire the second heater — Done")
        rep = self.report(text)
        self.assertEqual([i["waiting_on"] for i in rep["next"] if i["id"] == "PL02"], [[]])
        self.assertEqual(rep["after_dropped"], [])

    def test_after_ids_in_later_deferred_and_follow_ups_are_known(self):
        text = PLAN.replace("[PL07] Tidy the input deck — Todo · after: —",
                            "[PL07] Tidy the input deck — Todo · after: PL10, PL09, PL13")
        rep = self.report(text)
        self.assertEqual(rep["unknown_after"], [])
        pl07 = [i for i in rep["next"] if i["id"] == "PL07"][0]
        # PL10 Todo (Later), PL09 Deferred, PL13 Todo (follow-up): all still open.
        self.assertEqual(pl07["waiting_on"], ["PL10", "PL09", "PL13"])

    def test_after_names_an_unknown_id(self):
        text = PLAN.replace("after: PL08 ·", "after: PL08, PL99 ·")
        rep = self.report(text)
        self.assertEqual(rep["unknown_after"], [{"id": "PL10", "after": "PL99"}])
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn("after: names an id not in the plan (1): PL10 → PL99", out)

    def test_updated_older_than_the_cursor(self):
        self.write("# Handoff cursor — 2026-11-25 (a note)\nNEXT STEP: x\n",
                   "proj/.soul/handoff.md")
        rep = self.report(PLAN, "proj/.soul/plan.md")
        self.assertEqual(rep["stale"], {"updated": "2026-11-20", "cursor": "2026-11-25"})
        code, out, _ = self.run_tool(os.path.join(self.dir, "proj"))
        self.assertIn("Updated 2026-11-20 is older than the handoff file (2026-11-25): the plan "
                      "may be stale", out)
        # Same day: not stale. A plan at the root reads the cursor in .soul/.
        self.write("# Handoff cursor — 2026-11-20\n", "flat/.soul/handoff.md")
        self.assertIsNone(self.report(PLAN, "flat/plan.md")["stale"])
        # No Updated: line, cursor present: said, since staleness cannot be checked.
        rep = self.report(PLAN.replace("Updated: 2026-11-20 by a model in a tool\n", ""),
                          "proj/.soul/plan.md")
        self.assertEqual(rep["stale"], {"updated": None, "cursor": "2026-11-25"})

    def test_older_shape_sections_are_named(self):
        text = PLAN + ("\n## Replaced decisions\n- HEATLAB-003 \"one pump\" → replaced by "
                       "HEATLAB-007\n- HEATLAB-005 → replaced by HEATLAB-009\n"
                       "\n## Done\n- [PL40] Build the first heater — Done, commit 1a2b3c\n"
                       "- [PL41] Fix the units — Done\n- [PL42] Draw the loop — Done\n")
        rep = self.report(text)
        self.assertEqual(rep["other_sections"], [{"name": "Replaced decisions", "items": 2},
                                                 {"name": "Done", "items": 3}])
        self.assertEqual(rep["done_in_open"] + rep["to_deferred"], [])
        self.assertEqual(rep["counts"]["next"], 7)
        code, out, _ = self.run_tool(self.write(text))
        self.assertEqual(code, 0)
        self.assertIn("Older shape: Replaced decisions (2), Done (3) — sections not in "
                      "operations/plan-format.md", out)

    def test_duplicate_found_across_an_older_section(self):
        text = PLAN + "\n## Done\n- [PL05] An old item reusing PL05 — Done\n"
        self.assertEqual(self.report(text)["duplicate"], ["PL05"])

    def test_no_plan_and_unreadable(self):
        code, out, err = self.run_tool(self.dir)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.strip(), "no plan.md")
        code, out, err = self.run_tool(os.path.join(self.dir, "plan.md"), "--json")
        self.assertEqual((code, out.strip()), (0, "no plan.md"))
        p = os.path.join(self.dir, "bad", "plan.md")
        os.makedirs(os.path.dirname(p))
        with open(p, "wb") as f:
            f.write(b"# Plan\n\xff\xfe broken\n")
        code, out, err = self.run_tool(p)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("plan-status: cannot read "), out)
        self.assertEqual(len(out.strip().splitlines()), 1, out)

    def test_directory_prefers_dot_soul(self):
        self.write(PLAN, "proj/plan.md")
        self.write(PLAN.replace("[PL13]", "[PL14]"), "proj/.soul/plan.md")
        code, out, err = self.run_tool(os.path.join(self.dir, "proj"), "--json")
        rep = json.loads(out)
        self.assertEqual(rep["path"], os.path.join(self.dir, "proj", ".soul", "plan.md"))
        self.write(PLAN, "flat/plan.md")
        code, out, err = self.run_tool(os.path.join(self.dir, "flat"), "--json")
        self.assertEqual(json.loads(out)["path"], os.path.join(self.dir, "flat", "plan.md"))

    def test_directory_reads_the_plan_beside_witness(self):
        # v3.19.0 (PL25, Soul's owner's Q35): Soul's plan.md is the one beside witness.md. A
        # project whose record is in .soul/ may keep its own, non-Soul plan.md at the
        # root: that file is never read as Soul's plan (the handoff would edit it).
        proj = os.path.join(self.dir, "proj")
        self.write("# Witness\n", "proj/.soul/witness.md")
        self.write("# Our roadmap, not Soul's\n- ship it\n", "proj/plan.md")
        code, out, err = self.run_tool(proj, "--json")
        self.assertEqual(out.splitlines(), [
            "no plan.md", "(plan.md is not Soul's plan: Soul's sits beside .soul/witness.md)"],
            out + err)
        self.assertEqual(code, 0)
        self.write(PLAN, "proj/.soul/plan.md")
        code, out, err = self.run_tool(proj, "--json")
        self.assertEqual(json.loads(out)["path"], os.path.join(proj, ".soul", "plan.md"))
        # The older layout, the record at the root: the root plan.md, even beside a
        # stray .soul/plan.md.
        flat = os.path.join(self.dir, "flat")
        self.write("# Witness\n", "flat/witness.md")
        self.write(PLAN, "flat/plan.md")
        self.write(PLAN.replace("[PL13]", "[PL14]"), "flat/.soul/plan.md")
        code, out, err = self.run_tool(flat, "--json")
        self.assertEqual(json.loads(out)["path"], os.path.join(flat, "plan.md"))

    def test_json_lists_every_section(self):
        # v3.19.0 (PL15): Later, Deferred and dropped, and the follow-ups get item lists
        # in the shape of Now and Next; the existing keys are unchanged.
        rep = self.report(PLAN)
        self.assertEqual(rep["later"], [
            {"id": "PL10", "status": "Todo", "title": "Calibrate against the rig",
             "after": ["PL08"], "waiting_on": ["PL08"]},
            {"id": "PL11", "status": "Todo", "title": "Export the model",
             "after": ["PL10"], "waiting_on": ["PL10"]}])
        self.assertEqual([(i["id"], i["status"]) for i in rep["deferred"]],
                         [("PL09", "Deferred"), ("PL12", "Dropped")])
        self.assertEqual(rep["followups"], [
            {"id": "PL13", "status": "Todo", "title": "Rename the bus signals",
             "after": [], "waiting_on": []}])
        self.assertEqual(rep["counts"], {"now": 1, "next": 7, "later": 2, "deferred": 2,
                                         "follow_ups": 1})
        self.assertEqual([i["id"] for i in rep["next"]],
                         ["PL02", "PL03", "PL04", "PL05", "PL06", "PL07", "PL08"])

    def test_a_list_line_that_is_not_an_item_is_flagged(self):
        # v3.19.0 (PL15): a list line in a plan section that is not a [PLnn] item used to
        # vanish without a word. A placeholder wholly in brackets ("- (nothing in
        # work)"), a list line in the head and an older-shape section's lines are not
        # flagged.
        text = (PLAN.replace("Status words:", "- a list line in the head\nStatus words:")
                .replace("## Later\n", "## Later\n- PL40 Size the pump — Todo · after: —\n")
                .replace("## Deferred and dropped (with the reason)\n",
                         "## Deferred and dropped (with the reason)\n- (none yet)\n")
                + "* [PL41 Rename the tags — Todo\n"
                + "\n## Done\n- an old done line\n")
        rep = self.report(text)
        self.assertEqual(rep["malformed"], [
            {"section": "Later", "line": "- PL40 Size the pump — Todo · after: —"},
            {"section": "Open follow-ups", "line": "* [PL41 Rename the tags — Todo"}])
        self.assertEqual(rep["counts"]["later"], 2)
        code, out, _ = self.run_tool(self.write(text))
        self.assertIn('Not a [PLnn] item, so not read (2): Later "- PL40 Size the pump — '
                      'Todo · after: —", Open follow-ups "* [PL41 Rename the tags — Todo"',
                      out.splitlines())
        # The summary counts it among its flags. git runs in the temp folder only.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = self.dir
        r = subprocess.run([sys.executable, _TOOL, self.write(text), "--summary", "--json"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(json.loads(r.stdout)["flags"], 2, r.stdout + r.stderr)
        self.assertEqual(self.report(PLAN)["malformed"], [])

    def test_continuation_line_joins_the_item(self):
        rep = self.report("## Now\n- [PL50] A long item that wraps\n"
                          "  onto a second line — Doing · after: —\n")
        self.assertEqual(rep["now"][0]["title"], "A long item that wraps onto a second line")
        self.assertEqual(rep["now"][0]["status"], "Doing")


def plan(now=(), nxt=(), later=(), deferred=(), fu=(), updated="2026-11-20"):
    """A plan in the format; each item is the text after `- `."""
    out = ["# Plan — HEATLAB", "Updated: {} by a model in a tool".format(updated),
           "Status words: Todo · Doing · Deferred · Done · Dropped", ""]
    for head, items in (("Now", now), ("Next (in order)", nxt), ("Later", later),
                        ("Deferred and dropped (with the reason)", deferred),
                        ("Open follow-ups (from reviews)", fu)):
        out += ["## " + head] + ["- " + i for i in items] + [""]
    return "\n".join(out)


class PlanSummary(unittest.TestCase):
    """--summary (SOUL-I098 round 3, Soul's owner's pick "B", 2026-12-08): what was done
    since the window start, Now, Next with its waits, and the follow-up trend, read from
    the plan's git history. Each case builds its own repo in a temp folder, with commit
    dates set, and runs the tool with TZ=UTC so a commit's day is fixed."""

    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="soul-plan-summary-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        # git never looks above the temp folder, so "no git" holds wherever it sits.
        # Inherited GIT_DIR / GIT_INDEX_FILE / GIT_WORK_TREE (a hook's environment)
        # would point every git call here at another repo: drop all GIT_* first.
        base = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env = dict(base, TZ="UTC", GIT_CEILING_DIRECTORIES=self.dir)

    def git(self, repo, *args, day=None):
        # Every git command here runs in a repo inside the temp folder, never this one.
        self.assertTrue(repo.startswith(self.dir + os.sep), repo)
        env = dict(self.env)
        if day:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = day + "T12:00:00+0000"
        r = subprocess.run(["git", "-C", repo, "-c", "user.name=t",
                            "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                            "-c", "core.hooksPath=" + os.devnull, *args],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def repo(self, name="proj"):
        d = os.path.join(self.dir, name)
        os.makedirs(d)
        self.git(d, "init", "-q")
        return d

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self, repo, rel, text, day):
        self.write(os.path.join(repo, rel), text)
        self.git(repo, "add", rel)
        self.git(repo, "commit", "-q", "-m", "plan " + day, day=day)

    def run_tool(self, target, *args, env=None):
        r = subprocess.run([sys.executable, _TOOL, target, "--summary", *args],
                           capture_output=True, text=True, env=env or self.env)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout

    def summary(self, target, *args):
        return json.loads(self.run_tool(target, "--json", *args))

    def history_repo(self):
        """Baseline 11-01; 11-05 PL01 leaves and PL04 comes; 11-06 PL04 leaves;
        on disk (uncommitted) PL02 is Done but still listed."""
        d = self.repo()
        self.commit(d, "plan.md", plan(
            now=["[PL01] Wire the heater — Doing · after: —"],
            nxt=["[PL02] Size the tank — Todo · after: PL01",
                 "[PL03] Write the notes — Todo · after: —"]), "2026-11-01")
        self.commit(d, "plan.md", plan(
            now=["[PL04] Fix the valve — Doing · after: —"],
            nxt=["[PL02] Size the tank — Todo · after: —",
                 "[PL03] Write the notes — Todo · after: —"]), "2026-11-05")
        self.commit(d, "plan.md", plan(
            now=["[PL02] Size the tank, second try — Doing · after: —"],
            nxt=["[PL03] Write the notes — Todo · after: —"]), "2026-11-06")
        self.write(os.path.join(d, "plan.md"), plan(
            nxt=["[PL02] Size the tank, done — Done · after: —",
                 "[PL03] Write the notes — Todo · after: —"]))
        return d

    def test_done_across_versions(self):
        d = self.history_repo()
        s = self.summary(d, "--since", "2026-11-03")
        # PL01 left on 11-05, PL04 came and went inside the window, PL02 turned Done
        # on disk and is still listed: it counts once. PL03 is still open.
        self.assertEqual(s["done"], [{"id": "PL01", "title": "Wire the heater"},
                                     {"id": "PL04", "title": "Fix the valve"},
                                     {"id": "PL02", "title": "Size the tank, done"}])
        self.assertEqual((s["since"], s["since_is_plan_start"], s["history"]),
                         ("2026-11-03", False, True))
        self.assertEqual(s["flags"], 1)  # PL02 Done in Next
        lines = self.run_tool(d, "--since", "2026-11-03").splitlines()
        self.assertEqual(lines[:6], ["Plan · HEATLAB · updated 11-20", "",
                                     "Done since 11-03 (3)", "  PL01 Wire the heater",
                                     "  PL04 Fix the valve", "  PL02 Size the tank, done"])
        self.assertEqual(lines[7], "Now   nothing in work")
        self.assertEqual(lines[-1], "Flags: 1 — run plan-status.py without --summary")

    def test_done_before_the_window_is_not_done_since(self):
        d = self.repo()
        # PL05 and PL06 were already Done in the baseline. PL05 leaves in the window,
        # PL06 is still listed: neither was done in the window. PL07 turns Done in it.
        self.commit(d, "plan.md", plan(
            nxt=["[PL05] Old task — Done · after: —",
                 "[PL06] Older task — Done · after: —",
                 "[PL07] New task — Todo · after: —"]), "2026-11-01")
        self.commit(d, "plan.md", plan(
            nxt=["[PL06] Older task — Done · after: —",
                 "[PL07] New task — Done · after: —"]), "2026-11-05")
        s = self.summary(d, "--since", "2026-11-03")
        self.assertEqual([i["id"] for i in s["done"]], ["PL07"])

    def test_done_list_shows_the_newest_five(self):
        d = self.repo()
        items = ["[PL{:02d}] Task {} — Todo · after: —".format(i, i) for i in range(1, 9)]
        self.commit(d, "plan.md", plan(nxt=items + ["[PL20] Keep — Todo · after: —"]),
                    "2026-11-01")
        for i in range(1, 8):  # PL01..PL07 leave one a day, in order
            items = items[1:]
            self.commit(d, "plan.md", plan(nxt=items + ["[PL20] Keep — Todo · after: —"]),
                        "2026-11-{:02d}".format(i + 1))
        out = self.run_tool(d, "--since", "2026-10-01").splitlines()
        i = out.index("Done since 11-01 (7)")
        self.assertEqual(out[i + 1:i + 7], ["  PL03 Task 3", "  PL04 Task 4", "  PL05 Task 5",
                                            "  PL06 Task 6", "  PL07 Task 7", "  … and 2 more"])
        self.assertEqual(len(self.summary(d, "--since", "2026-10-01")["done"]), 7)

    def test_since_moves_the_baseline(self):
        d = self.history_repo()
        # From 11-06 the baseline is the 11-05 version: PL01 had already left.
        s = self.summary(d, "--since", "2026-11-06")
        self.assertEqual([i["id"] for i in s["done"]], ["PL04", "PL02"])
        # After every commit only the uncommitted edit is new.
        s = self.summary(d, "--since", "2026-11-20")
        self.assertEqual([i["id"] for i in s["done"]], ["PL02"])
        self.assertFalse(s["since_is_plan_start"])

    def test_young_plan_baseline_is_its_first_version(self):
        d = self.history_repo()
        s = self.summary(d, "--since", "2026-10-01")
        # No version before 10-01: the window starts at the first commit, and an item
        # in that first version that has gone since is done.
        self.assertEqual((s["since"], s["since_is_plan_start"]), ("2026-11-01", True))
        self.assertEqual([i["id"] for i in s["done"]], ["PL01", "PL04", "PL02"])
        self.assertIn("Done since 11-01 (3)", self.run_tool(d, "--since", "2026-10-01"))

    def test_default_window_is_seven_days(self):
        d = self.repo()
        today = datetime.datetime.now(datetime.timezone.utc).date()
        day = lambda n: (today - datetime.timedelta(days=n)).isoformat()
        self.commit(d, "plan.md", plan(now=["[PL01] Old one — Doing · after: —",
                                            "[PL02] New one — Doing · after: —"]), day(30))
        self.commit(d, "plan.md", plan(now=["[PL02] New one — Doing · after: —"]), day(10))
        self.commit(d, "plan.md", plan(now=[]), day(2))
        s = self.summary(d)
        self.assertEqual((s["since"], [i["id"] for i in s["done"]]), (day(7), ["PL02"]))

    def test_now_and_next_waits(self):
        d = self.repo()
        self.commit(d, "plan.md", plan(
            now=["[PL01] Wire the heater — Doing · after: —",
                 "[PL08] Check the pump — Doing · after: —"],
            nxt=["[PL05] Send the brief — Todo, waits on the owner · after: PL01",
                 "[PL06] Test the map — Todo · after: PL05, PL07",
                 "[PL07] Tidy the deck — Todo · after: —"],
            later=["[PL09] Port it — Todo · after: —", "[PL10] Ship it — Todo · after: —"],
            deferred=["[PL11] New solver — Deferred, no licence · after: —"]), "2026-11-01")
        s = self.summary(d, "--since", "2026-11-02")
        # The status note wins over after:; else the unmet after: ids; else no wait.
        self.assertEqual(s["next"], [
            {"id": "PL05", "title": "Send the brief", "wait": "waits on the owner"},
            {"id": "PL06", "title": "Test the map", "wait": "after PL05, PL07"},
            {"id": "PL07", "title": "Tidy the deck", "wait": None}])
        lines = self.run_tool(d, "--since", "2026-11-02").splitlines()
        self.assertEqual(lines[2], "Done since 11-02: none")
        self.assertEqual(lines[4:11], [
            "Now   PL01 Wire the heater  ◀ here",
            "      PL08 Check the pump",
            "Next  PL05 Send the brief  (waits on the owner)",
            "      PL06 Test the map  (after PL05, PL07)",
            "      PL07 Tidy the deck",
            "Later 2 · Deferred and dropped 1", ""])

    def test_long_titles_are_cut(self):
        d = self.repo()
        long = "Port the whole heater model to the new solver and check every case"
        self.commit(d, "plan.md", plan(nxt=["[PL05] " + long + " — Todo, waits on the "
                                            "rig data from the second test bench · after: —"]),
                    "2026-11-01")
        line = [ln for ln in self.run_tool(d, "--since", "2026-11-02").splitlines()
                if ln.startswith("Next")][0]
        # A long wait squeezes the title, but never below 30 characters.
        self.assertEqual(line, "Next  PL05 Port the whole heater model t…  "
                               "(waits on the rig data from…)")
        self.assertEqual(self.summary(d, "--since", "2026-11-02")["next"][0]["wait"],
                         "waits on the rig data from the second test bench")

    def test_follow_ups_added_closed_and_growing(self):
        d = self.repo()
        self.commit(d, "plan.md", plan(fu=["[PL10] Rename the signals — Todo · after: —",
                                           "[PL11] Fix the units — Todo · after: —"]),
                    "2026-11-01")
        self.commit(d, "plan.md", plan(fu=["[PL10] Rename the signals — Todo · after: —",
                                           "[PL12] Plot the drift — Todo · after: —"]),
                    "2026-11-05")
        self.write(os.path.join(d, "plan.md"), plan(fu=[
            "[PL10] Rename the signals — Todo · after: —",
            "[PL12] Plot the drift — Todo · after: —",
            "[PL13] Check the log — Todo · after: —"]))
        s = self.summary(d, "--since", "2026-11-03")
        self.assertEqual(s["followups"], {"open": 3, "added": 2, "closed": 1})
        self.assertEqual(self.run_tool(d, "--since", "2026-11-03").splitlines()[-1],
                         "Side work: 3 follow-ups · 2 added, 1 closed since 11-03 · growing")
        # PL12 came and went in the window: added and closed both; 1 added, 2 closed.
        self.write(os.path.join(d, "plan.md"), plan(fu=[
            "[PL10] Rename the signals — Todo · after: —"]))
        self.assertEqual(self.run_tool(d, "--since", "2026-11-03").splitlines()[-1],
                         "Side work: 1 follow-up · 1 added, 2 closed since 11-03")

    def test_plan_through_a_symlink_into_another_repo(self):
        vault = self.repo("vault")
        rel = os.path.join("projects", "heatlab", "plan.md")
        self.commit(vault, rel, plan(now=["[PL01] Wire the heater — Doing · after: —"]),
                    "2026-11-01")
        self.commit(vault, rel, plan(now=["[PL02] Size the tank — Doing · after: —"]),
                    "2026-11-05")
        # The project is its own repo; its .soul is a link into the vault.
        proj = self.repo("proj")
        os.symlink(os.path.join(vault, "projects", "heatlab"), os.path.join(proj, ".soul"))
        s = self.summary(proj, "--since", "2026-11-03")
        self.assertEqual((s["history"], s["done"]),
                         (True, [{"id": "PL01", "title": "Wire the heater"}]))
        self.assertEqual(s["path"], os.path.join(proj, ".soul", "plan.md"))

    def test_no_git_history_prints_the_fallback(self):
        text = plan(now=["[PL01] Wire the heater — Doing · after: —"],
                    fu=["[PL10] Rename the signals — Todo · after: —"])
        plain = os.path.join(self.dir, "plain")
        self.write(os.path.join(plain, "plan.md"), text)
        untracked = self.repo("untracked")
        self.write(os.path.join(untracked, "plan.md"), text)
        no_git_bin = dict(self.env, PATH=os.path.join(self.dir, "empty-bin"))
        for target, env in ((plain, None), (untracked, None), (self.history_repo(), no_git_bin)):
            out = self.run_tool(target, env=env)
            lines = out.splitlines()
            self.assertEqual(lines[2], "(no git history: done and side-work trend not shown)",
                             out)
            self.assertNotIn("Done since", out)
            self.assertTrue(lines[-1].startswith("Side work: ")
                            or lines[-2].startswith("Side work: "), out)
            self.assertNotIn("added", out)
        s = self.summary(plain)
        self.assertEqual((s["history"], s["done"], s["followups"]),
                         (False, None, {"open": 1, "added": None, "closed": None}))

    def test_bad_since_prints_usage(self):
        d = self.repo()
        self.write(os.path.join(d, "plan.md"), plan())
        out = self.run_tool(d, "--since", "12-07")
        self.assertTrue(out.startswith("usage: plan-status.py"), out)

    def test_plain_report_ignores_summary_fields(self):
        # The status note feeds --summary only; the default --json keeps its shape.
        d = self.repo()
        self.write(os.path.join(d, "plan.md"), plan(
            nxt=["[PL05] Send the brief — Todo, waits on the owner · after: —"]))
        r = subprocess.run([sys.executable, _TOOL, d, "--json", "--since", "2026-11-01"],
                           capture_output=True, text=True, env=self.env)
        rep = json.loads(r.stdout)
        self.assertEqual(rep["next"], [{"id": "PL05", "status": "Todo",
                                        "title": "Send the brief", "after": [],
                                        "waiting_on": []}])
        self.assertNotIn("since", rep)


if __name__ == "__main__":
    unittest.main()
