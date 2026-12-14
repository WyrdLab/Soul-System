---
name: soul-next
description: "Refresh the task tracker against the durable records, then present a tiered list of likely next options (now / next / later) and report what Mind upkeep ran or what waits for the Body. The forward-momentum guardrail — surfaces grounded next steps so the agent doesn't invent direction and the Body doesn't have to ask. Also use when the Body asks where the plan stands (\"where are we in the plan?\"): with a plan.md, the reply opens with tools/plan-status.py --summary."
---

# /soul-next — refresh the tracker, show what's next

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

**Windows without WSL:** in the Bash tool, run every `python3 <root>/tools/x.py …` below as
`sh <root>/tools/py.sh tools/x.py …`. Plain `python3` there is usually a Microsoft Store
placeholder.

The forward guardrail (pairs with `/soul-explain` as present↔next): surface where to go
next, grounded in the durable records, so the agent doesn't invent direction and the Body
doesn't have to ask (SOUL-I010 / proactive-next-steps). The harness task list goes stale
across sessions; this reconciles it with reality and emits a tiered next-options view.

## What to do

1. **Reconcile the tracker with reality.** Read the durable forward stores — the open
   ideas (run `python3 <root>/tools/ideas-status.py .`, `<root>` two levels above this
   skill's base directory, and read the entries you will list; it lists open and
   parked ideas only, closed ones as a count. If it finds no entries or cannot read the store (another layout, or a
   one-line pointer to the real file), read the store as before.),
   the `witness.md` tail (recent state), `findings/open/` (open
   questions — Soul System repo only, in its record under `.soul/` or at the root;
   domain projects have none),
   and `.soul/handoff.md` if present. Update or prune the harness task list so it reflects
   active work, not a stale snapshot.
   **A plan exists** (`plan.md` beside `witness.md` — in `.soul/` when the record is
   there, at the root when the record is — the accepted work that spans sessions; a
   `plan.md` anywhere else is the project's own)? Run `python3 <root>/tools/plan-status.py . --summary` (the block
   step 3 opens with) and `python3 <root>/tools/plan-status.py . --json` (its flags).
   If it cannot read the file, read the file. **A `lead: <path>` line** in
   `.soul/settings.md` (`.soul/init.md` in a project not yet renamed; the same wherever this
   skill names the file), not `off`: the plan is the lead repo's, so run both with `<path>`
   in place of `.` (SOUL-I107). With a plan or
   without, run `python3 <root>/tools/witness-status.py .` for the witness entries
   still Open; if it reads no entries (another layout), skip its line in step 3.
   Also read the project CLAUDE.md's Stage block (a line starting `**Stage:`) if there is one — its
   "Next stage when" line is the exit trigger this view exists to re-read.

2. **Mind upkeep — report what ran, or what waits.** `/soul-distill` runs by itself
   when the cursor refreshes (SOUL-A032), so this step reports rather than reminds:
   - **Major changes waiting** — a `.ai/distill/mind-held-<date>.md`: one Now-tier
     line, *"Mind: N changes wait for your yes — <short names> (.ai/distill/<file>)"*.
   - **It ran today** (the stamp is today, or `.ai/distill/` holds a
     `mind-before-<today>*.md`): one Later-tier line, *"Mind refreshed today: <what changed>"*.
   - **Due but not run** — the growth signal is met (≈15+ new witness entries, or a
     finding closed or an amendment accepted since the stamp): with `upkeep: off` or
     `mode: notes` (the project only keeps notes) in `.soul/settings.md`, surface **"consider re-distilling the Mind (N new since last
     distill) → `/soul-distill`"** as a Next-tier item, as before. Otherwise the
     Next-tier line is *"Mind due (N new) — it runs at the next cursor refresh"*; run
     it now only if the Body asks.
   Nothing to report: no line. In MODEL-LIB the reminder said "distill due" two days
   running and nothing ran (SOUL-235) — the reason the reminder became a report.

2b. **Upstream backlog — Soul System repo ONLY.** The guard is
   `operations/CLAUDE.md` **and** `SYSTEM-VERSION.md` **and**
   `.claude-plugin/plugin.json` named `soul-system`, all at the repo root — public,
   tracked files, never the record, which is private under `.soul/` — the same
   predicate as `is_source_repo` in `hooks/secret-guard.py`. Do not weaken it to "the
   witness log uses `SOUL-###`": seven adopting projects still carry an empty
   `findings/open/`, and two of them cite upstream `SOUL-###` ids in their own
   witness logs, so that pair reads TRUE outside this repo (measured 2026-08-28).
   When the guard passes, run `python3 tools/upstream-status.py` **from the repo
   root** (the path is relative). It counts entries in the
   registered adopting projects' `upstream.md` files that carry no `**Mined:**`
   line. If the total is non-zero, surface ONE Later-tier line: *"N unmined upstream
   notes across M projects → mining pass."* Nothing more — no per-project breakdown
   unless the Body asks.

   **In any other project, this step does not exist.** Do not count, do not mention
   `upstream.md`, do not report a backlog. That reporting fired in the adopting
   project's session for eight days and it was the wrong seat: the owner there can
   do nothing about it, and a mining pass can only be run from here (2026-08-28,
   SOUL-I062). `registry/PROJECTS.txt` is gitignored — the paths are private and
   never reach public main.

3. **Present a TIERED next-options list:**
   - **Now** — in-flight or immediate.
   - **Next** — ripe; earns doing soon (the distill prompt lands here when due).
   - **Later** — parked, trigger-gated, or awaiting evidence.
   **With a plan, the reply opens with its summary** (the Body, 2026-12-08, SOUL-I098
   round 3: "B"): the `--summary` text as the tool prints it, in a code block — what
   was done lately, Now, Next with what each item waits on, counts for the rest, and
   whether the follow-ups are piling up. A plan the Body accepted is the order of work
   (2026-12-07), so the tiers below the block neither rebuild nor repeat it:
   - **Now** and **Next** — no plan items (the block shows them), and no follow-ups
     one by one (the block's side-work line counts them; list them only when the Body
     asks). They keep everything else they would hold without a plan: the Stage
     line, step 2's Mind lines in the tiers step 2 gives them, and the plan's flags as
     one Next-tier line: *"Plan: N flags — <what they are> → fix at the next
     /soul-handoff"*.
   - **Later** — not the plan's Later items (the block counts them); everything else
     as without a plan: the open ideas, the Later lines of steps 2 and 2b (the Mind refreshed
     today, the upstream backlog).
   Without a plan, build the tiers as before. **A plan kept outside Soul** (a
   `plan: <path or link>` line in `.soul/settings.md`, and no `plan.md`): build the
   tiers as without a plan, plus one line at the top of Now naming where the plan
   lives — *"Plan: kept outside Soul at <path or link>"*. Do not fetch a link
   (SOUL-I101). Either way, when `witness-status.py`
   counts Open entries over 30 days, one Later-tier line: *"N witness entries open
   over 30 days — close or keep"* (SOUL-I100).
   **If a Stage block exists**, one line at the top of Next:
   `Stage: <stage> since <date> · next stage when: <trigger> — met?` When the
   records suggest it has been (an outside consumer appeared, the first release was
   cut), say so and point at `/soul-stage`; do not run it. No block, no line. For
   `released` — the last stage — the line is just `Stage: released since <date>`: no
   trigger, no "met?", and a later release is not a reason to suggest `/soul-stage`
   (a version tag in a released project once prompted it; mining pass 3, SOUL-234).
   Each item **points at its durable source** (idea ID, finding ID, spec) — do not copy the
   content in.
   An idea listed under Now or Next whose `STATUS` is `Raw`, or that has no
   `STATUS:` line, gets ` — not discussed yet; /soul-discuss first?` appended.
   `/soul-discuss` sets `STATUS: Maturing` when a discussion is kept (SOUL-I078).
   If the tool flagged ideas (no state, a word outside the five, two `STATUS`
   lines), one Next-tier line: *"N ideas need a state word → set them (ids)"* —
   the words are `/soul-capture`'s; keep an old word in the note (SOUL-I096).

4. **Tag by value/effort** where it helps. Keep it skimmable.

5. **Recommend the single best next move** — but do not start it. The Body chooses.

## What not to do

- Do **not** duplicate the durable records into the task list — surface and point.
- Do **not** begin the work. This is the forward VIEW, not execution.
- Do **not** invent options ungrounded in the records (the forward twin of
  [[clarification-drift]]: real next steps, not speculative ones).

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
