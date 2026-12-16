# ADR 0003 — Names that stay fixed once Soul is listed

**Status:** accepted by the owner, 2026-12-11; names settled 2026-12-14; holds from the
listing in Anthropic's plugin directory (4.0.0). **Source:** SOUL-272, SOUL-275, SOUL-277;
blocker 9 of `docs/release-decision.md`.

## Decision

People type these names, and their projects hold these files. After the listing a name below
is not changed or removed without keeping the old one working.

**Commands:** `/soul-capture` `/soul-debrief` `/soul-discuss` `/soul-distill` `/soul-explain`
`/soul-grill` `/soul-handoff` `/soul-help` `/soul-init` `/soul-move` `/soul-next` `/soul-prompt`
`/soul-restate` `/soul-resume` `/soul-stage`

**Files in a project's `.soul/`:** `witness.md` `ideas.md` `handoff.md` `plan.md` `mind.md`
`settings.md` `upstream.md` `private-names.txt`

**Not fixed:**
- What is inside the files and what a command does. Both keep improving.
- New commands and files may be added.
- `/soul-workflow`: the owner decides separately whether it stays (SOUL-277). It ships in
  4.0.0 as it was in 3.24.0; before the directory listing it joins the list or goes, and this
  line goes with it (the owner, 2026-12-15: the listing waits for that decision).

`init.md`, the name of `settings.md` before 4.0.0, is still read. `/soul-migrate`, the name of
`/soul-move` before 4.0.0, is gone: it changed before the listing.

## Why

Before the listing a rename reaches only the owner's own projects. After it, a rename breaks
what strangers type and the files their projects already hold.

`tools/test_names.py` fails when a name here has no command or no code behind it, or when a
command is on neither list. To change a name on purpose, keep the old one working first, then
change this page and the test together.
