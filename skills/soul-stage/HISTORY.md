# /soul-stage — history

**Source:** Built 2026-08-26 from an adopting project's OWED UPSTREAM item (project
stage as a contract dimension, with two carve-outs learned by running under a
hand-written beta block, 2026-08-24/25) and a second project's owner stating the
same rule by hand the day before. Design grilled with the Body:
`docs/specs/2026-08-26-development-stage.md`. Idea: SOUL-I061. Prototype preset
substance credited to mattpocock-skills `prototype`. **Adopted:** 2026-08-26
(v2.2.0). **Amended:** 2026-08-26 (v2.2.1) — the screen is asked through the harness's
question prompt, and a bare `/soul-stage` only looks; both from the first live run, the
Body's test on this repo (SOUL-181). **Amended:** 2026-08-26 (v2.2.2) — reverses the
look-only half: a bare run offers the selection (*Just looking* first) and `/soul-init`
reuses it, after the record scaffold; from the second test, same day. **Amended:**
2026-10-26 (v3.6.0, SOUL-I082) — `/soul-init` asks its own stage question (fixed
wording, the same descriptions, "Not now" as the skip, remembered) and hands a chosen
stage here as the argument. **Amended:** 2026-11-06 (v3.11.0, mining pass 3, SOUL-234)
— released skips the next-stage question; "the first release is cut"; no version
numbers in the block; the block goes in `CLAUDE.local.md` when the wiring is there.
**Status:** active.
**Amended:** 2026-12-08 (v3.18.0, SOUL-I103) — the stage-change entry's `Decision`
TYPE is now one of the format's eight words, no longer an addition to its list.
**Amended:** 2026-12-14 (for 4.0.0, ADR 0002) — with no `@` import line in `CLAUDE.md` (usual now
that the rules are a file of their own) the block goes at the top.
**Amended:** 2026-12-14 (for 4.0.0; the owner's skill review, Q29-Q31) — each stage says which
tests to keep and when to delete them. The owner: "too much effort goes into tests that end up
being thrown away"; they wanted a few that "keep me anchored". Measured, the growth was in
pre-release, and prototypes had almost none (the numbers are in the skill). Prototype now means
finding out what to build, not only throwaway code: two of the owner's prototypes had grown to
about 14,000 lines or more. No fourth stage, and no label on each test saying what it protects:
more upkeep than they save. No outside guidance was searched for; the rules are long-standing
general advice. `/soul-init` points out a block that still has the old text.
One independent review (2026-12-14) found four wording defects, all fixed: a refresh could not
tell Soul's old lines from the owner's (they are listed now), setup gave two opposite
instructions, the block argued with the contract's rule 1, and the prototype lines could be
read as leave to delete an existing test suite. Then one live refresh on an old block, headless:
it showed the change, waited, kept the owner's own rule, and left six tests alone.
**Amended:** 2026-12-17 (4.2.0, SOUL-I115) — pre-release and released blocks carry one line
that lets a branch or a task be worked as a prototype until it merges, without changing the
project's stage. The owner asked for a stage below prototype and for experimental branches
that skip release-grade testing; we settled on one line using the existing word (Q81, Q82),
tested headless before release (33 runs; the numbers are in the skill, the runs in the
record's SOUL-I115). An existing block gets the line when `/soul-stage` is
re-run on its stage.
