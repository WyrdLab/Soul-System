---
name: soul-handoff
description: Write a thin Soul-native handoff file (.soul/handoff.md) so the next session resumes without re-deriving state. Flushes volatile state into the durable records first; leans on /compact for the prose recap.
---

# /soul-handoff: save where things stand

The next session starts from this file without being told anything. You write the few lines
only you know; code writes the rest. The date, the list of new entries and the vault sync are
not yours to do.

`<root>` is two levels above this skill's base directory. **Codex:** read
[the host integration](../../operations/codex.md) first.

1. **Record what would be lost.** Run `sh <root>/tools/py.sh tools/save.py --check .` and settle
   each line it prints. A decision, a fact or an idea from this session that no file holds yet
   goes into the record now (`/soul-capture`: append it at once, unmarked; it counts as
   accepted, and silence keeps it). Do not hold a draft for a go: the owner is usually leaving.
   A lesson about Soul itself goes through [the test in step 1b](details.md).

2. **Save**, in one command. Plain words, no transcript, nothing a file already says:

   ```
   sh <root>/tools/py.sh tools/save.py . <<'NOTES'
   NOW: where things stand, two or three sentences
   NEXT: the next action, or "nothing owed"
   ASK: what only the owner can do, a question or a thing to look at, written to them
   OWED: an open check, work not done
   RUNNING: background work: what, where its output goes, what to do when it ends
   WATCH OUT: what a newcomer would get wrong and no file says
   NOTES
   ```

   Only `NOW` is required. `ASK`, `OWED`, `RUNNING` and `WATCH OUT` carry over when left out. The
   owner reads `ASK` on their own page (`.ai/soul-home.html`). When you write one of these four, it replaces the whole old list: include every line that still holds, and write
   `none` when it is over. The command prints each line that went; save again if one still holds.
   `DETAILS:` takes paths worth opening. Write a claim only if you checked it in
   this session; otherwise say it is unchecked. Give the command that shows a number, not the
   number, when it will change by itself. Keep the owner's own words for a topic they named, and
   what the words pointed at.

3. **Tell the owner in one line**, passing on what it printed: `NEW ENTRIES` as *"☀  Added
   THERMAL-231 — say no to strike any."*, and anything "not found" or "not pushed". `☀  ` starts
   a line about something Soul did on its own, and nothing else. If Soul's own reminder started
   this save, that line is the whole reply: the answer before it stands, and you go back to the
   work.

Open [details.md](details.md) when: a vault sync reports an exit code; the project has no
`plan.md` and carries work into the next session (the one-time offer, step 1); the repo sits
inside a lead repo; or `--check` names something you cannot settle.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
