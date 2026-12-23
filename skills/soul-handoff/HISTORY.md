# /soul-handoff — history

**Source:** Built by the Artificer for the handoff design
(docs/specs/2026-05-21-soul-handoff-design.md); grows only the Soul delta, leaning on
`/compact` + the durable records (SOUL-I007). Pocock's handoff skill informed the
"reference, don't duplicate" principle. **Amended:** SOUL-A023 (2026-07-16) — pointer
provenance marks, from F061 (a cursor pointer propagated a false claim into a Body
decision). **Amended:** 2026-08-28 (v2.3.0) — `OWED UPSTREAM` leaves the cursor for a
durable `upstream.md`; the carry-forward clause, the three-cursor escalation and all
other nagging go with it (SOUL-I062;
`docs/specs/2026-08-28-upstream-store.md`). **Amended:** 2026-08-28 (v2.3.1) — the
name-the-file test and the routing for what fails it, from the first mining pass
(26% misfiled), and its routing for what fails it. **Amended:** 2026-10-19 (mining
pass 2, SOUL-202) — F065 ruled (append marked unconfirmed; step 1 collects every
marked entry into the new `UNCONFIRMED` field; cursor first, then show); F067's fix
(an inherited OPEN GATES / NEXT STEP obligation is checked or dropped, pending the
Body's confirmation; commands, not counts, in WHERE WE ARE); flush before a long unattended run;
`git check-ignore` instead of asserting the cursor is ignored; 1b's surface gains
`operations/*.md` and `tools/*`. **Amended:** 2026-10-21 (v2.10.1, SOUL-208) — 1b
first checks for the Soul System repo itself, where there is no upstream (SOUL-187).
**Amended:** 2026-11-05 (v3.9.0, SOUL-A031) — model-initiated captures are appended
accepted with an opt-out; the unconfirmed mark and the ratify step are retired, and
the cursor's `UNCONFIRMED` field becomes `NEW ENTRIES` (SOUL-I085).
**Amended:** 2026-11-05 (v3.10.0, SOUL-I086) — a long unattended run keeps a
decisions log for `/soul-debrief`; POINTERS gains the newest debrief.
**Amended:** 2026-11-06 (v3.11.0, mining pass 3, SOUL-234) — a vault-linked cursor is
checked in the vault and committed with `vault.py sync`.
**Amended:** 2026-11-12 (v3.12.0, SOUL-A032) — runs itself when the cursor is stale
(about 100,000 tokens, or a summary, since the last write; `hooks/upkeep.py`), and checks
whether the Mind is due (step 1c).
**Adopted:** 2026-05-21. **Status:** active.
**Amended:** 2026-11-13 (v3.13.0, SOUL-239) — the step is about 100,000 tokens; `☀  ` starts every line about something the Soul did on its own.
**Amended:** 2026-12-07 (v3.15.0, SOUL-I098/I100) — step 1 records first, then updates
`plan.md` if there is one (Done items out once a witness entry holds them; a replaced
decision marked `Superseded by <id>` on its old witness entry) and closes witness entries
the session resolved; the cursor keeps a `PLAN:` line (SIM-LAB re-added it by hand).
**Amended:** 2026-12-07 (v3.16.0, SOUL-I101) — with no `plan.md`, step 1 reads the
`plan:` line in `.soul/init.md`: `off` skips; a path or link is named in `PLAN:` as kept
outside Soul; no line, with open work carried forward, offers a `plan.md` once and records
the answer (`init-status.py record . plan ...`). A headless run asks nothing.
The offer is made only in a handoff the Body runs, never in an automatic refresh (the
Body, 2026-12-07, Q18).
**Amended:** 2026-12-07 (v3.16.1) — a replaced decision may be part of an entry:
`<word>; superseded in part: <part> by <id>`, later parts on the same line; `<id>` is the
full id of a witness entry, never a file path, and witness-status flags one it cannot
find (SIM-LAB's move to the 3.15 plan shape: 19 of 20 replacements were partial, most
named in words; the Body, Q24).
**Amended:** 2026-12-08 (v3.18.0, SOUL-I103) — step 1 fixes what witness-status flags
about the new entry shape (date-first WHEN, one of eight TYPE words, a short headline,
a sourced MATTERS on Result, Milestone and Outside) on entries this session added; an
entry from an earlier session is left alone.
**Amended:** 2026-12-08 (v3.19.0, PL25 and Q36) — Soul's plan is the `plan.md` beside
`witness.md`; a project's own `plan.md` elsewhere is never read or edited (a `.soul/`
project's root `plan.md` was). A `plan:` path that is not there: ask the Body once where
the plan went and record it; in a refresh, a headless run or with the Body away, name it
in OPEN GATES instead. A link is never checked (the Body, Q35 and Q36).
**Amended:** 2026-12-08 (v3.20.0, SENSOR-BED's notes) — step 2: a `RUNNING:` field
(what runs, where its output goes, what to do when it ends or if the session ends
first; replaced whole; `none`), which the Stop check's background request now names
instead of "add a line"; the header date is read from the clock, never estimated.
**Amended:** 2026-12-08 (v3.21.0, SOUL-I107) — with a `lead:` line the plan and cursor are
the lead repo's: plan-status, the link test and the sync run on the lead's path, and no
cursor or plan offer is written in the inner repo; entries stay in this repo's record.
**Amended:** 2026-12-14 (for 4.0.0, ADR 0002) — step 1b finds Soul's files from this skill's own
folder, since `CLAUDE.md` no longer names the plugin's path.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 9) — the saved answers file is
`.soul/settings.md`; `.soul/init.md`, its older name, is still read until `/soul-init` renames it.
**Amended:** 2026-12-14 (for 4.0.0) — `mode: notes` (the project only keeps notes) counts as `upkeep: off`.
**Amended:** 2026-12-14 — the debrief pointer names the newest page in `.soul/debriefs/`; the old index is gone.
**Amended:** 2026-12-22 (4.4.0) — `SKILL.md` keeps the steps and `details.md` the full earlier text; `tools/save.py` writes the file. On purpose: no `[read]`/`[inherited]` marks and no `PLAN:` line.
**Amended:** 2026-12-23 (4.5.0) — `NEXT` holds a line for each piece of work, and a next step the owner named is agreed, "not now" or not: filed as an idea waiting for a go, the next session asked what had been agreed (SOUL-329). A save keeps the next step another open session saved (SOUL-324).
