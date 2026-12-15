---
name: soul-resume
description: Resume a Soul session from the handoff file (.soul/handoff.md) — load it and the durable records it points to, restate where we are, and continue from the next step. The twin of /soul-handoff.
disable-model-invocation: true
---

# /soul-resume — pick up where the last session left off

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

**Windows without WSL:** in the Bash tool, run every `python3 <root>/tools/x.py …` below as
`sh <root>/tools/py.sh tools/x.py …`. Plain `python3` there is usually a Microsoft Store
placeholder.

Resume from the handoff cursor without re-deriving state. The durable records are the
source of truth; this loads them and continues.

## What to do

0. **Wiring check — one line, before anything else.** Skip it, and say nothing about it,
   when `.soul/settings.md` holds `mode: notes`: that project only keeps notes, so the
   rules, the checks and the reminders are off on purpose (`/soul-capture`, *Just keep
   notes*). Go to step 1. Otherwise: the system's failure mode
   for "you are not actually wired in" has been silence, so say it out loud:

   - **Contract loaded?** State, from context alone and WITHOUT opening any file:
     how many numbered rules the contract has, and what rule 3 requires. A sentinel
     must ask for something this skill does not itself contain — an earlier version
     asked you to quote rule 10's name and printed that name in this very file, so a
     session whose rules had silently failed to load could read the answer here and pass
     (caught by fresh-context review, 2026-08-20). Do not add the answers to this
     file; that re-breaks it.
     If you cannot answer, the rules did not load. They live in `.claude/rules/soul.md`,
     a copy Soul writes and keeps current at session start (ADR 0002). `python3
     <root>/tools/rules-copy.py status .` says which it is (`<root>` is two levels above
     this skill's base directory): the copy is missing, was changed by hand, or is
     another tool's file; or an older project still loads the rules by a line in
     `CLAUDE.md` whose one-time approval dialog was declined;
     or `import: leave` keeps them out on purpose. If it says `current`, the copy may
     have been written after this session loaded its rules: a new session has them. Say
     which, and do not proceed as if doctrine were loaded. Confabulation is the
     expected failure — a plausible answer that is wrong reads exactly like a correct
     one, so if you are not certain the text is in context, treat that as a NO.
   - **Vault link?** Only if a vault is in play — `.soul` is a link (`test -L .soul`),
     or this machine names one (`vault.py where` exits 0): run
     `python3 <root>/tools/vault.py check .`. Exit 1 means a problem — report its one
     line: BROKEN (the vault folder is missing; fix: clone the vault there, or re-run
     `/soul-init`) or TWO COPIES (the project and the vault each hold a record — the
     owner picks which is current). A broken link hides every file behind it — the
     whole record, or only `.soul/` for a sidecar link (`--sidecar`: the record
     stays at the project root) — and git stays quiet, and the completion gate
     stays on only through the rules copy or a Soul marker in an instruction file (the
     next item but one). With no record here, it also says when the vault already
     holds this project's record and only the link is missing (a fresh clone).
   - **Stores found?** Name where they are — project root or `.soul/`. Both are
     valid; a project with neither has never been initialized.
   - **Project recognised?** Check exactly what the hooks check — `_is_soul_project()` in
     `hooks/pre-completion-verify.py`: **`.soul/witness.md`; a root `witness.md` beside
     `.soul/settings.md`, `.soul/init.md` or `.soul/handoff.md`; a specific Soul marker in
     `CLAUDE.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md`, `AGENTS.md`, or
     `AGENTS.override.md`; or a `.claude/rules/soul.md` whose first line is Soul's own
     header**. Nothing else counts: a root `witness.md` alone does not (an ordinary file
     name), so a project with only that needs `/soul-init` once. This shows that the
     hooks would act here, not that one has run: never call a hook armed or tested from it.
     Nor from `.soul/events.jsonl`: it proves only that the reminder fired at some point in
     the past. A project that later deleted its `CLAUDE.md` keeps a stale event log and
     would report all well while no hook acts, which is the exact failure this check exists
     to end.
   - **Mind loaded?** Only if a `mind.md` exists (`.soul/` or root): state one of
     its items from context alone, WITHOUT opening it. Cannot → it is not loaded:
     nothing imports it, or the import path is wrong. Soul's rules file,
     `.claude/rules/soul.md`, imports it (its last line, `@../../.soul/mind.md` or
     `@../../mind.md`); an older project may still load it by a line in `CLAUDE.md`
     until `/soul-init` moves it. An `@` path resolves against the file that holds it,
     so `@.soul/mind.md` written into `.claude/CLAUDE.md` points at
     `.claude/.soul/mind.md` — MODEL-TEST's Mind sat unloaded
     that way, invisible to the checks above (mining pass 2, SOUL-202). With a vault
     link the path also leads outside the project: the approval dialog may have been
     declined once and will not ask again, or this is a `claude -p` run, where such imports fail
     silently and get confabulated (SOUL-F038). Same confabulation caution as the
     contract sentinel. No `mind.md`: say nothing.

   Report only what is BROKEN — one line, and the repair is `/soul-init`, which is
   idempotent and backfills whatever is missing. All green: say "rules loaded, project
   recognised" and move on. Do not recite passing checks (the SOUL-055 gap-only discipline).

   *Why this exists:* one adopting project relocated its record into `.soul/` and
   dropped its `CLAUDE.md`, matching neither arm of the completion hook's scoping
   predicate. It ran with the verification gate disabled for three months while
   remaining the second-heaviest record user in the set, and nothing ever said so
   (2026-08-20 cross-repo retrospective). The predicate is fixed; this check is
   what makes the *next* wiring failure visible instead of silent.

1. **Read `.soul/handoff.md`** (the cursor). If it does not exist, fall back: read the
   `witness.md` tail, `ideas.md`, the Mind, and the task tracker (plus `findings/`
   only in the Soul System repo — domain projects have none); report the
   state; and ask the user for direction.
   **A `lead: <path>` line in `.soul/settings.md`** (`.soul/init.md` in a project not yet
   renamed; not `off`): this repo sits inside a
   lead repo that keeps its plan and cursor (SOUL-I107). The cursor is
   `<path>/.soul/handoff.md` and the plan is the lead's: read those, not this repo's,
   and tell the user which cursor you read; its relative paths (and the tools run on
   its pointers, `plan-status.py`, `ideas-status.py`) are read from the lead's folder,
   `<path>`. Read this repo's own `witness.md` tail too: the entries about this repo
   are kept here.
2. **Resolve every pointer the cursor names** (A023/F061), in priority order — witness
   tail, the plan (`PLAN:`), ripe ideas, the task tracker, the named specs/ADRs. Actually
   read what resolves, so the durable state is in context; don't just glance at the
   cursor. When a named path or artifact **cannot be found, report the miss explicitly**
   ("cursor names X; X not found") — a miss is a signal worth surfacing, never a silent
   skip. The pointer most in need of resolution is exactly the one that doesn't resolve.
   Treat `[inherited]` pointers, OPEN GATES and NEXT STEP items (and any unmarked ones
   from older cursors) as claims to verify before repeating them to the user — a cursor
   entry is a claim, not a fact (F067). For the ideas pointer, run
   `python3 <root>/tools/ideas-status.py .` (`<root>` is two levels above this skill's base directory): for an id the cursor
   names that it does not list as open, read the entry and say what it is now —
   parked, closed, or not found; leave its flags to `/soul-next` (SOUL-I096).
   If it finds no entries or cannot read the store (another layout, or a
   one-line pointer to the real file), read the store as before.
   For the `PLAN:` pointer, run `python3 <root>/tools/plan-status.py <path>`: it
   prints the plan's Now and the head of Next, which is what NEXT STEP was taken
   from. The file missing is a miss like any other ("cursor names X; X not found");
   if the tool cannot read it, read the file. Step 3 gets no plan block, and the
   plan's flags are left to `/soul-next`: the plan shows in `/soul-next`'s lists
   (Soul's owner, 2026-12-07, SOUL-I098). A plan kept outside Soul (the cursor marks it
   outside; a `plan: <path or link>` line in `.soul/settings.md`) is named as outside and
   not run through plan-status: say where it is. A link is not fetched; a path is
   checked only for existence (SOUL-I101).

   **Then list what landed after the cursor** — `git log --since=<cursor date>
   --oneline`, plus record entries (witness, ideas) newer than the cursor's witness
   tail — and say "the cursor does not know about X" for each that bears on its
   claims. A date-only `--since` also lists that day's earlier commits; over-listing
   is the safe direction. Resolving pointers proves they exist, not that nothing
   moved since: the owner pushing in between is a recorded staleness route (F067),
   and SENSOR-VIEW found a resume blind to what landed after its cursor (mining
   pass 2, SOUL-202).

   If NEXT-SESSION FOCUS says "referent unknown — ask", ask the user that one
   narrow question — what the quoted words referred to — before any wider one
   (`/soul-handoff` step 3; LEARN-APP, upstream mining 2026-11-12).

   If the cursor says an unattended run was started and results have landed since,
   suggest `/soul-debrief` once, in one line; do not run it (SOUL-I086).
3. **Restate, in 2–3 lines:** where we are · the live design frame (if any) · the
   next step · and, if a line in the project's CLAUDE.md starts `**Stage:`, the
   stage in one phrase ("stage: pre-release since 2026-08-26"). Say nothing about
   stage when there is no line — absence is the default, not a gap. Say "the
   current design frame" rather than "the LIVE AL"; plain language throughout.

   **Then name the cursor's `NEW ENTRIES` in one line**, if it lists any — every
   entry the model added last session: *"☀  Last session added THERMAL-231,
   THERMAL-I086 — say no to strike any."* (`☀  ` marks a line about something the
   Soul did on its own: `/soul-handoff` step 5.) No question; they are already
   accepted, and silence keeps them. A no → the entry stays and says so, corrected
   forward: the entry's `STATUS` records the no — for an idea,
   `STATUS:    Declined — by the owner <date>` (`/soul-capture`, *Who fires this*).

   *Older records:* a cursor written before v3.9.0 may carry an `UNCONFIRMED` field
   instead. Its ids are treated as accepted: name them the same one-line way. This
   step reads only that field — it does not scan the stores for the old mark
   `unconfirmed — owner to ratify`, and a leftover mark in the stores is ignored. It
   is harmless text; taking it off would be the extra commit Soul's owner objected to
   (SOUL-I085).
4. **Continue from the NEXT STEP** — but if it is a non-trivial build or a decision the
   user should make, confirm first rather than diving in (explore before execute).

## What not to do

- Do **not** re-read the whole prior conversation or re-derive the abstraction layer —
  the cursor plus the durable records ARE the resume.
- Do **not** silently change the plan the cursor records; if you think it should change,
  say so explicitly.
- Do **not** treat a missing cursor as an error — fall back to the durable records.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
