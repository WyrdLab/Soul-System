# The Witness Log

The Witness has one obligation — accuracy.

This log is not a journal. It is not an analysis. It is not a place for opinion,
interpretation, or recommendation. Those belong to the Council.

The Witness records what was. Nothing more.

If an entry's WHAT runs past two sentences something has gone wrong.
If an entry contains the word "should" the Witness has stopped witnessing.
If an entry explains why something happened the Council has been spoken for
before it was consulted.

Write what happened. Where. When. What kind of thing it was.
What it cost, or that the cost is not yet known.
Whether it is still open.

That is all.

One exception, and only one: an entry that marks work worth reporting (a Result,
Milestone or Outside entry) carries a `MATTERS:` line — a single sentence on who
gains from the work. It is allowed only because it is sourced: it names
where it came from (a plan item, an idea, the owner's words) or says `unknown`. An
unsourced MATTERS is interpretation, and interpretation belongs to the Council
([Entries worth reporting](#entries-worth-reporting)).

---

## Entry Format

```
ID:           [project-code]-[sequential number] e.g. THERMAL-001
              (cited from another project as <project>#<ID>, e.g. thermal#THERMAL-001)
WHEN:         [an ISO date YYYY-MM-DD first; anything may follow after " / "]
              e.g. 2026-05-15 / Session 3 / Implementation Phase
              Read the date (and any time) from the clock — `date` in the command
              that writes the entry, or a commit or log time — never estimate it:
              one long session's own sense of time ran up to 5.5 hours ahead, two
              entries on a day not yet come (SENSOR-BED, 2026-12-01).
WHERE:        [location in the work — file, method, module, library, document section,
               conversation phase. As specific as context allows.]
              e.g. HeatTransfer.cpp > computeRadiation() > Stefan-Boltzmann constant
WHAT:         [factual description. Two sentences maximum. No interpretation.
               The first sentence is the headline: it stands on its own (not "This
               fixes it.") and stays under ~150 characters.
               An entry that records more than one decision numbers them (1),
               (2), ... so a later entry can name the one it replaces.
               A fact about a system outside this repo is an as-of statement, not
               present fact: dated by WHEN, or by its own date if observed earlier.
               Re-check it before restating it as current.]
TYPE:         [one of eight words; detail may follow " — " (a spaced em dash).
               A trailing ? marks an uncertain word: Finding?]
              The three highlight words — work worth reporting:
                - Result      [shown to work, with a number or a picture]
                - Milestone   [a release, a delivery, or a merge into a line others
                               use — not a routine merge or pull request]
                - Outside     [a talk, paper, award, demo, or contact with a
                               sponsor or users]
              The rest:
                - Decision    [a choice by the owner, or one they agreed to]
                - Finding     [something learned, good or bad]
                - Problem     [something went wrong]
                - Concern     [noticed, not yet named or settled]
                - Work        [done and checked; not reportable by itself]
              The older kinds keep their place as the detail:
                - Problem — Failure Mode: <name>   [name the specific failure mode
                                                    if known]
                - Problem — Obligation Skipped: <which>  [name which obligation]
                - Problem — Universe Contradiction [assumption met reality and lost]
                - Concern — Felt Wrong        [unresolved — something noticed, not yet
                                               named; leave it Open until it resolves
                                               or is named]
                - Concern — Unnamed Tension   [two forces in conflict, not yet
                                               resolved]
                - Concern — Multiverse Signal [evidence the assumed Universe may be
                                               wrong; stop and convene the Council
                                               at once]
                - Finding — Council Note for <role>  [observation for a specific
                                                      Council role]
FILES:        [optional, any entry. Paths of files the entry produced, comma-separated:
               relative to the project's repo root with forward slashes, or absolute.
               Name the main file of a set. Nothing is moved or copied.]
MATTERS:      [Result, Milestone and Outside entries only. One plain sentence for an
               outside reader: who gains, and what they can now do. Ends with its
               source in parentheses, or the whole value is `unknown`.]
RESTS ON:     [optional. What the entry holds only as long as: an entry id, or a few
               words. When that is replaced or let go, tools/note.py and
               tools/promises.py list this entry as open again (SOUL-I114)]
CONSEQUENCE:  [damage before named / cost of correction / or: unresolved]
STATUS:       [Open / Resolved / Escalated to Council / Declined by the owner <date> /
               Superseded by <id> — a later decision replaced this whole entry /
               <word>; superseded in part: <part> by <id>[; <part> by <id>] —
               some of its decisions replaced, the rest still stand; <word> is
               the entry's own status (Open, Resolved). <part> is the decision's
               number, e.g. (3), or a few words naming it; a part replaced by
               several entries: `<part> by <id>, <id>`. Add a later part to the
               same line; never a second STATUS line. <id> is the full id of a
               witness entry, never a file path or a shortened id.
               tools/witness-status.py flags an id it cannot find and a mark in
               neither form (operations/plan-format.md)]
```

The fenced block, one field per line, is the only shape. FILES and MATTERS are left out
when they do not apply. Entries written before 2026-12-09 keep the shape they were
written in — the log is append-only and old entries are never rewritten; readers parse
the old shapes for history. From that date `tools/witness-status.py` flags a new entry
whose WHEN does not start with a date, whose TYPE does not start with one of the eight
words, whose headline runs over 150 characters, or whose MATTERS is missing on a
highlight word or has no source. It goes by the date in each entry's WHEN, so an
entry whose WHEN has no date takes the date of the entry before it, and the first such
entry after an older one is not checked: write the date.

---

## Entries worth reporting

A reporting pipeline (REPORT-DESK, Soul's owner's own) writes weekly and monthly highlights
from the witness log. It reads ordinary entries; there is no separate file
(SOUL-I103, Soul's owner, 2026-12-08).

- **The highlight words.** It picks entries by their TYPE word: **Result** (shown to
  work, with a number or a picture), **Milestone** (a release, a delivery, or a merge
  into a line others use — not a routine merge or pull request: the repository already
  shows those, and one library merged 81 in a month) and **Outside** (a talk, paper,
  award, demo, or contact with a sponsor or users). A finished plan item's witness entry
  is the usual highlight.
- **MATTERS: — why it matters, to an outsider.** One plain sentence, about 25 words:
  who gains, and what they can now do. No internal ids, file names or project terms in
  the sentence, no "significant" or "major"; numbers stay in WHAT. It ends with its
  source in parentheses — a plan item, an idea, the owner's words — and the plan item's
  text is the usual source. When there is no source, the whole value is `unknown`.
  Never a guess: a sentence made up to fill the line is invented history (contract
  rule 2). This is the one line about impact the log allows (the doctrine above).
- **FILES: — what the entry produced.** Optional, on any entry. Paths, comma-separated,
  relative to the project's repository root with forward slashes, or absolute. Any kind
  of file; name the main file of a set. Files stay where they are: nothing is moved or
  copied for the record. Size, count and copying are the reader's business.
- **A picture only when cheap.** On a Result, Milestone or Outside entry whose result
  can be shown, save a picture when it costs little — a plot of numbers already at hand,
  a screenshot of what is on screen — in the project's own folders, and name it in
  FILES:. Never a render or a video made just for the record.

```
ID:           SIMLAB-084
WHEN:         2026-12-08 / riser trial
WHERE:        modelica/Theta/Components/PoolStack.mo
WHAT:         The layer-stack block cut the riser's warm-up error from 6 K to 1 K. Tried on the riser only.
TYPE:         Result
FILES:        docs/media/riser-warmup.png
MATTERS:      The simulator now tracks the real plant's warm-up closely enough to start calibrating it against test data. (plan PL31; the owner, SIMLAB-057)
CONSEQUENCE:  Stack goes to the other pools next.
STATUS:       Resolved
```

---

## Example Entries

---

```
ID:           THERMAL-001
WHEN:         2026-05-15 / Session 1 / Problem Definition Phase
WHERE:        Conversation — problem framing, before any code
WHAT:         Solution proposed before constraints were established. Full physics ODE
              system suggested before fitness for purpose was discussed.
TYPE:         Problem — Failure Mode: Premature Sophistication
CONSEQUENCE:  One session lost. Required full reframe to lumped time-constant approach.
STATUS:       Resolved
```

---

```
ID:           THERMAL-002
WHEN:         2026-05-15 / Session 1 / Implementation Phase
WHERE:        ThermalSensor.cpp > updateTemperature()
WHAT:         Convection and radiation terms absent from initial implementation.
              Conduction only. No coverage check performed before proceeding.
TYPE:         Problem — Failure Mode: Partial Domain Coverage
CONSEQUENCE:  Required revision pass. Scope of heat transfer domain not mapped at outset.
STATUS:       Resolved
```

---

```
ID:           THERMAL-003
WHEN:         2026-05-15 / Session 2 / Validation Phase
WHERE:        HeatTransfer.cpp > computeRadiation() > Stefan-Boltzmann constant
WHAT:         Equation used but not verified against domain source before implementation.
              Validation only performed after human requested it.
TYPE:         Problem — Obligation Skipped: Universe must be consulted before work is
              called complete
CONSEQUENCE:  Unknown until validation run. Habit pattern: validation treated as optional.
STATUS:       Escalated to Council
```

---

```
ID:           THERMAL-004
WHEN:         2026-05-16 / Session 3 / Architecture Review
WHERE:        ThermalSystem.h — class structure
WHAT:         Something about the inheritance pattern feels wrong. Cannot articulate yet.
              Compiles and runs correctly. The feeling persists.
TYPE:         Concern — Felt Wrong
CONSEQUENCE:  Unresolved
STATUS:       Open
```

---

```
ID:           THERMAL-005
WHEN:         2026-05-16 / Session 3 / Architecture Review
WHERE:        ThermalSystem.h — class structure
WHAT:         THERMAL-004 resolved. Inheritance pattern assumes single heat source.
              System requirements allow multiple. Abstraction layer was not completed
              before implementation began.
TYPE:         Problem — Failure Mode: Defaulting to Instantiation Layer
              [resolves THERMAL-004]
CONSEQUENCE:  Refactor required. Estimated one session.
STATUS:       Escalated to Council
```

---

## Log Hygiene

Patterns are the signal: the same WHERE appearing repeatedly, the same TYPE
recurring, Obligations Skipped under the same conditions.

**Entries are never deleted.** Resolved entries are marked Resolved, not removed.
The record of what went wrong and how it was corrected is as valuable
as the record of what is currently open.

**The log is not a performance review.** It is evidence for the Council.
Entries that reflect poorly on the session are the most important entries.
A log with no failures is a log that stopped witnessing.

---

## Visual and Non-Automatable Witness

Some observations cannot be automated: visual correctness, cosmetic and legibility defects, aesthetic and layout judgment. Unit tests catch none of these — only looking does. Across the test runs, every cosmetic and legibility defect was caught by a human eye or a screenshot, never by a passing test.

This does not license "ask the owner to look." When a capture tool exists — a headless browser, a screenshot harness, an image diff — reaching for it is the Emissary's consultation. Deferring to "the owner will eyeball it" when such a tool is available is Universe Collapse: the tool was in the outward Universe and went unused. Capture the artifact, inspect the capture, record what was seen. Reserve the owner's eye for judgment the tool cannot make — not for observation the tool could have automated.

---

## Log Location and Lifecycle

The active witness log is `witness.md`, at the project root or in `.soul/` (where
`/soul-init` scaffolds it). One file,
append-only, chronological. Entries are added, never modified (except `STATUS`
updates).
A history rewrite that changes commit SHAs the log cites gets one appended map
entry (old → new SHA); earlier citations resolve through it and are never edited.

The log moves through three phases. Cadence is project-dependent — never time-fixed.

**Active** — `witness.md`. Append-only. Recent context.

**Archived** — `witness/<name>.md`. Triggered when the Steward judges the active
log impedes navigation, or when a natural phase ends (milestone, release,
doctrine amendment). Resolved entries move out of active; Open entries stay.
Archive names follow the project's rhythm — `witness/dogfood.md`, `witness/v1.md`,
`witness/2026-Q2.md` — Steward's call. Archive files are read-only once written.

**Retired** — archived files moved out of the working repo (or pruned). Reserved
for long timescales (project completion plus years, organizational change,
doctrine evolution making old entries reference outdated structures). Git
history preserves what was there. Default is to keep archives indefinitely;
retirement is deliberate and rare.

This preserves the witness record where it's needed, sheds noise where it
isn't, and never makes evidence irretrievable while git history exists.

---

## Naming Convention

`[PROJECT-CODE]-[NNN]`

Project codes are short, consistent, and defined at session start.
Sequential numbers never reset within a project.
Cross-references between entries use the full ID: `[resolves THERMAL-004]`

---

*The Council will refine this format as evidence accumulates.*
