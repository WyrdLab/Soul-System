---
name: soul-stage
description: Declare or change the project's development stage — prototype, pre-release, or released — and write its rules into the project's CLAUDE.md (in a Codex-only project, its AGENTS.md). Owner-invoked only; each change is one witness entry. Run with no argument to see the current stage and pick one from a selection; the current stage refreshes the block.
disable-model-invocation: true
---

# /soul-stage — say what may be broken and what must be kept

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

`/soul-stage` shows the current stage, then offers the choice — *Just looking* stops; a stage continues.
`/soul-stage <prototype|pre-release|released>` is the shortcut; the current stage refreshes it.

**What this is.** The contract's rule 7 says: when the right choice depends on
knowledge only the owner has, ask. Whether anyone relies on this code, and whether
its shape is settled, is exactly that knowledge. Without it a session falls back to
release-grade caution — keeping the shim, adding the alias, accepting-and-ignoring
the flag — which is right for a released project and waste in a pre-release one.
The stage is that answer, recorded once, where the pressure arrives (rule 1): the
project's own `CLAUDE.md`. It is not a workflow, it has no gates, and it changes
nothing about the completion gate or the record's rules. Only which tests rule 1 asks for
depends on it.

**Where it writes.** The project's `CLAUDE.md` in the directory the session started
in — never the Soul System source repo (unless the session is running in that repo,
whose own `CLAUDE.md` is then the target, the same exception `/soul-capture` makes).
When Soul's lines (an existing Stage block, or an old line that loaded the rules or the
Mind) are in `CLAUDE.local.md` — the local file, normally gitignored — the block goes
there instead, never into a tracked public
`CLAUDE.md` (mining pass 3, SOUL-234). First run `git check-ignore -q CLAUDE.local.md`:
not ignored, it may be tracked and public — say so and ask before writing there.
The block goes directly under the `**Register:**` line if there is one, otherwise
directly under the `@` import lines, otherwise at the top. One block per file. A nested `CLAUDE.md` — a
sub-deliverable with a different stage, such as a library living inside a larger
project — may carry its own block; Claude Code loads nested files when it works in
that directory and concatenates them with the root file.

**No stage line means released.** Protect what others may depend on, and ask
before breaking it. That is the contract's default and today's behaviour;
declaring a stage is how a project opts out of it.

## The screen — the stage first, then two facts and one free line

Three short asks: the stage (argument or the opening selection), the two facts in
one prompt, the additions as one line. The preset supplies the defaults and the owner
changes only what differs. Plain words — the owner may never have heard of the Soul.

**How to ask it.** The stage comes first — as the argument, or from the opening
selection a bare `/soul-stage` shows (`/soul-init` offers the same choice with the same
descriptions on its setup plan, from `tools/init-status.py`, and hands a chosen stage
here) — so
the screen asks the two facts through the harness's question prompt (`AskUserQuestion`)
whenever that tool is available — one call, two questions, the recommended option
first: question 1 as *Nothing* / *Not sure yet* (the list itself comes through the
prompt's free-text "Other"; *Not sure yet* writes "not known yet — confirm before
changing any public surface"); question 2 as *First outside user* / *A v1.0 tag* /
*Not sure yet* (or their own line through "Other"). When a block already exists, the
first option of each is *Keep: <the current answer>*. Then ask the additions as one
plain line of prose — "Anything to change or add? Say none, or type it" (quoting the
current additions if a block exists) — because a one-option prompt is not allowed and
a chosen label carries no text. Skip question 1 for prototype; for released, *Nothing*
and *Not sure yet* are both refused — ask again for the list. Skip question 2 for
released: it is the last stage, so there is no next one to name (mining pass 3,
SOUL-234 — a released project was asked it, and both suggestions had already happened). Fall back to the prose
screen below only when the prompt is unavailable (a `claude -p` run). Never draft the
owner's answers for them beyond the preset's defaults — the first live run pre-filled
question 1 with a paragraph of this repo's internals, the opposite of approachable (Soul's
owner's test, 2026-08-26, SOUL-181).

The prose screen below is the `claude -p` fallback only; there the stage is already
the argument — show the chosen one with its description, do not re-ask it.

> **Which stage is this project in?**
> - **prototype** — finding out what to build; it may be thrown away or grow, and nothing is promised to anyone
> - **pre-release** — building the real thing; still free to rename, reorganise and delete
> - **released** — people rely on it; changes are careful and announced
>
> **1. Does anything outside this project rely on part of it?** A library other
> code imports, a command-line tool, a file format it writes. List them, or
> "nothing". *(skipped for prototype; required — must not be empty — for released)*
>
> **2. What would tell you it has moved on to the next stage?** One line, e.g.
> "first outside user", "the v1.0 tag", "we start depending on it from project X".
> *(optional; skipped for released — it is the last stage)*
>
> **Anything to change or add?** *(optional — recorded as your additions)*

*Why only this much:* the stage the owner picks already answers who uses the code,
how settled the design is, and what a change ships with — the preset carries those.
Question 1 is the one fact no preset can know: a change on one side of a published
seam, made as if it were single-repo, doubled every sensor in the downstream viewer's
panel until that viewer's own suite failed `4 == 2` (an adopting project, 2026-08-24). Question 2 is the exit
trigger: an owner-gated decision with no date sits forever (SOUL-F064). Everything
else is customisation, and it gets one line.

## The presets

A preset is the rule lines the block carries. Copy them verbatim; put the owner's
changes in "Owner's additions" rather than editing preset lines, so a later refresh
can tell the two apart.

### prototype
- We're finding out what to build. It may be thrown away or grow into the real thing. Nothing here is promised to anyone — change anything freely.
- Make it easy to run and easy to change, and skip the polish: no extra error handling, no abstractions.
- Save to disk only what you need, and name it so it's obviously from a prototype.
- Write only a handful of tests that run the main thing from start to end, and none for details. When the direction changes, delete the tests for what was dropped. Other existing tests stay unless the owner says so.
- Before code or a test is thrown away, write down what it taught (`/soul-capture idea` or `witness`). The code can go; the answer can't.

*(Substance from Matt Pocock's `prototype` skill — mattpocock-skills,
`skills/engineering/prototype` — restated here so this does not depend on that
plugin being installed.)*

### pre-release
- Build fast. Test what someone using the code would notice, not how it works inside. Add detailed tests only for tricky logic and the parts others rely on.
- When a requested change alters behaviour, update or delete its tests in the same commit.
- No backwards compatibility — except the surfaces listed in this block. Those are promises; changing one is a coordinated change with whoever relies on it.
- Old data, not old code: code that reads files may tolerate a field that didn't exist yet; code that writes never leaves it out. Anything else that only exists to keep old code paths alive gets deleted.
- Delete as you go: no-op flags and options, unused parameters, shims, dead code. No deprecation paths, aliases or migration layers.
- Rename, change signatures and reorganise freely when it makes things clearer.
- Fix the cause, not the symptom: if a bug points at a structural problem, fix the structure as part of the work.
- Refactors go in their own commits, tied to code you're already touching; call out bigger problems instead of silently widening the change.

### released
- People rely on this. The surfaces listed in this block are the public contract; changing any of them is a deliberate, announced change — never a side effect.
- Deprecate, don't delete: keep the old way working with a warning, say when it goes away, and point at the new way.
- Every change ships with tests and a changelog line, and every bug fix with a test that would have caught it; a change to a public surface also ships with upgrade instructions.
- Remove a test of something people rely on only when that behaviour is deliberately changed.
- New behaviour is opt-in; existing behaviour stays as it is unless changing it is the point.
- Fix the symptom when the structural fix is out of scope — and record the debt (`/soul-capture idea`) so it isn't lost.

`frozen` — security and critical fixes only, no refactors — exists in the wider
vocabulary (repostatus.org "inactive", Node's "legacy" stability index). No
adopting project has needed it, so it is not a preset; add it when one does.

### Old preset lines
In blocks written before 4.0.0. A refresh drops these; they are Soul's, not the owner's.
- prototype: "This code exists to answer a question. Name or place it so nobody mistakes it for the real thing."
- prototype: "Make it easy to run and skip the polish: no tests beyond what makes it run, no error handling beyond that, no abstractions."
- prototype: "Don't save state to disk unless saving is the question; if you must, name it so it's obviously disposable."
- prototype: "Nothing here is promised to anyone — change anything freely."
- prototype: "Before the code is thrown away, write down the answer it produced … Main keeps only the decision."
- pre-release: "Build fast, with tests."
- released: "Every change ships with tests and a changelog line; a change to a public surface also ships with upgrade instructions."

## The block

Header, then the answers, then the preset lines, then the fixed lines. Keep it
under about fifteen lines; it is always-on text for every session in the project.

```
**Stage: pre-release** (owner, 2026-08-26 · written by /soul-stage — re-run with a stage to change or refresh)
- Relied on from outside: common/sensor_discovery.py (SensorInstance,
  discover_sensors) · src/provider.py — changing these is a
  coordinated change.
- Rules:
  - Build fast. Test what someone using the code would notice, ...
  - <the rest of the preset's lines, verbatim>
- A branch or task the owner calls a prototype (or throwaway, try, experiment), or whose
  branch name says so, is worked as a prototype: run it once to see it work, and stop there.
  The rules above (tests, changelog, upgrade notes), the full test run and the review wait
  until it merges; if it keeps growing, add a few tests that run the main thing. Say in one
  line that you are treating it this way. Before it merges, or before it is committed on the
  main branch, it meets this project's stage in full.
- Next stage when: a consumer beyond the viewer appears.
- Owner's additions: none.
- Propose `/soul-stage` if something outside this project starts relying on it,
  the first release is cut, a rule above is about to be overridden, or you find yourself
  adding a deprecation path, alias or shim — one sentence, then wait; only the
  owner changes the stage.
- Always check that a change works (rule 4). Which new tests to write is set by this stage,
  for rule 1 too: where it asks for none, a comment records the decision.
The contract's rules and the completion gate apply unchanged.
```

*Why the test lines:* four of the owner's prototypes had grown to thousands of lines each
with almost no tests, because the old text ruled out even the few that show the main thing
still works. In three pre-release projects, whose only rule was "Build fast, with tests",
about as much test code as code was added, and about 3% of it was ever removed (lines in
commits since each stage was declared, tests told by file name; measured 2026-12-14).

*Why the branch line:* a stage covers the whole project, so a quick try on a branch carried
every rule of a released one. Soul's owner: "some experimetnal/prototype/throwaway branch for
example doesn't get all the weeight of a higher testing thign like release" (2026-12-17,
SOUL-I115). The word is the stages' own, "prototype"; no fourth stage and no rules for naming
branches: "i'm concerned with us overstepping soul-systems intent". Tested before release in
33 headless runs on Sonnet 5.5, one small project marked released: on a prototype branch or a
task called throwaway, no tests, changelog or test run 6 of 6; ordinary work, a branch named
`retry-chart` included, still got its tests 6 of 6; a prototype brought up to the stage before
its merge 3 of 3. A first wording that listed only what to skip saved nothing when only the
branch name said prototype. "Or before it is committed on the main branch" came from review: a
task on main never merges. With it, "Throwaway: try …" on main went to a new branch and left
main as it was, 3 of 3; "Try fixing …" was read as the trigger once in 3, said so in its first
line and offered the full steps. Not shown: that the line causes the catch-up before a merge (no
merge was run without it), a saving on reviews (no run started one), work under a pre-release
block, a long session, other models.

For `prototype` the "Relied on from outside" line reads `nothing — nothing is
promised`, and the branch line is left out: the whole project already works that way. For `released` the "Next stage when" line reads `none — released is the
last stage`, and the trigger line leaves out "the first release is cut" (a version tag
in a released project fired it, mining pass 3, SOUL-234). The block holds no version
numbers: "already released (v1.0)" goes stale at the next release. The "Propose" bullet is where the model's proposal triggers live: this skill
is invisible to the model by design, so the always-on block has to carry them.

## What to do

1. **Find the existing block.** Read `CLAUDE.md` (or `CLAUDE.local.md`, per *Where it
   writes*, or the file a `/soul-init` notice names) in the directory the session started in (do not search upward). The block runs from a line starting `**Stage:` through the line
   `The contract's rules and the completion gate apply unchanged.` A line starting
   `**Phase:` from before this skill existed counts as the header of a hand-written
   block. What that block covers is only: the Phase paragraph itself, plus any later
   paragraph that states a compatibility rule or names the published seams. Every
   heading and every other paragraph — house rules, checklists — stays exactly where
   it is, even when it sits between those paragraphs. Show the owner the exact line
   ranges you intend to replace before doing it. If a block exists, show its stage, date, relied-on list, trigger and
   additions.
   - **No argument: report, then offer the choice.** Report the stage, date, relied-on
     list, trigger and additions if a block exists — or "no stage declared; treated as
     released". Then one selection through the harness's question prompt, four
     options with these exact descriptions: *Just looking* first (see the current stage
     and change nothing — the safe default), then *prototype* (finding out
     what to build; it may be thrown away or grow, and nothing is promised to anyone), *pre-release* (building the real
     thing; still free to rename, reorganise and delete), *released* (people rely on
     it; changes are careful and announced). With a block present, mark the current
     stage's option "(current — refreshes the block)". *Just looking* stops; nothing is
     written or drafted. A chosen stage continues exactly as if it had been the
     argument; `/soul-init` hands its chosen stage over the same way. Anything typed under the prompt's "Other" (`beta`, `frozen`, a
     sentence) is not a stage: name the three and ask again — the same for an unknown
     argument. Without the prompt tool (`claude -p`), print the three commands as the
     hint — `/soul-stage prototype` · `/soul-stage pre-release` · `/soul-stage released`,
     each with its description; the current stage refreshes — and stop. A look never
     writes and never drafts: the first live run answered a look with the full screen
     and a drafted proposal (2026-08-26); the fix was to stop drafting, not to stop
     asking — the 2.2.1 run printed a hint and stopped, and Soul's owner asked whether the
     stage should be typed or picked (same day). **Argument equal to the current stage:
     refresh** — rewrite the block from the current preset keeping the owner's
     answers. Drop the lines under *Old preset lines* below; any other rule line that is not
     in the current preset is the owner's own, so move it to "Owner's additions". Then show
     the new block with every line that moved or went, and any preset line the owner had
     taken out that comes back, and write it on their go. Ask nothing else and write no witness entry unless the owner then asks to
     change an answer.
   **Handed a stage by `/soul-init`** (prototype or pre-release, a project with no
   block): skip steps 2 and 3. The block takes the preset's defaults — relied on from
   outside: prototype `nothing — nothing is promised`, pre-release `not known yet —
   confirm before changing any public surface`; next stage when: `not known yet`;
   owner's additions: none — then steps 4 and 5 as usual. `/soul-init` shows its whole
   setup as one plan and a fresh project should not get three more questions here
   (the v3.6.0 live trial, 2026-10-26). *Released* always gets the screen: its list
   of what outsiders rely on has no default.
2. **Ask the screen** (the prompt, or the prose fallback) for a new or changed stage:
   the stage is known (argument or selection); an existing block's answers appear as *Keep:* options,
   otherwise only the preset's defaults. Wait for the owner. Check: `released` needs
   a real list for question 1 — ask again rather than write an empty public contract.
3. **Compose the block** from the template and show it. Wait for go / edit / cancel.
4. **Write it:** replace the existing block in place, or insert it directly under
   the `**Register:**` line, or — with no Register line — directly under the last
   `@` import line. If `CLAUDE.md` is absent, or has neither (usual since 4.0.0: the
   rules are a file of their own, `.claude/rules/soul.md`), put the block at the top of `CLAUDE.md`, creating the file
   if needed, and say so. Touch nothing else in the file. A sub-deliverable's own
   block is written by a session started in that directory; this skill never
   searches upward or downward.
5. **Record the transition** — one witness entry, following `/soul-capture
   witness`'s rules (this project's code from the log header, next id, re-read
   before appending, never `SOUL-` outside the Soul System repo):
   - WHEN: today · WHERE: `CLAUDE.md`, the Stage block
   - WHAT: `Stage <previous stage, or "undeclared"> → <new stage> (owner, <date>).
     Why: <the owner's words>. Changed: <what differs from the previous block —
     the relied-on list, the trigger, the additions — or "first declaration">`
   - TYPE: `Decision — stage change` (Decision is one of the format's eight TYPE
     words; the detail names what happened) ·
     CONSEQUENCE: the preset's headline rule now applies (e.g. "no backwards
     compatibility beyond two named surfaces") · STATUS: `Resolved`. WHAT runs to
     three sentences on purpose: the why is the unguessable part.
   A refresh that changes neither the stage nor an answer writes no entry. Show
   the draft; append on go.
6. **Report:** the file and what changed; that the rules apply from the *next*
   session (this one loaded `CLAUDE.md` at start); and, except for released, that
   `/soul-next` will show the exit trigger from now on.

## What not to do

- Do not run this on the model's own initiative. The model proposes in one
  sentence and waits; the skill is owner-invoked (`disable-model-invocation`),
  like `/soul-init` and for the same reason — it writes `CLAUDE.md`.
- Do not refuse a backwards move (released → pre-release). Stages are not one-way;
  the witness entry carries the why.
- Do not add a stage field to other witness entries. Which stage an entry fell in
  is derivable from its date and the transition entries.
- Do not touch the completion gate, the hook, or the contract's rules. The block's
  last line says they apply unchanged, and it must stay true.
- Do not commit — the owner owns the commit moment.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
