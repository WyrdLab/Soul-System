---
name: soul-handoff
description: "Write the handoff note (.soul/handoff.md) so the next session resumes without working the state out again; it saves what would be lost to the record first. Use when the user stops for now (\"that's it for today\") or asks for a handoff."
---

# /soul-handoff: save where things stand

The next session starts from this file without being told anything. You write the few lines
only you know; code writes the rest. The date, the list of new entries and the vault sync are
not yours to do.

`<root>` is two levels above this skill's base directory. **Codex:** read
[the host integration](../../operations/codex.md) first.

1. **Record what would be lost.** Go through the session: what did the owner decide, turn down, or change
   their mind about, and why? Each is a record entry with their reason in it (`/soul-capture`: append it at
   once, unmarked; it counts as accepted, and silence keeps it), also when a file already shows the result:
   the file shows what was done, never why, nor what was turned down. So is a choice they left to you, and a fact or an idea
   no file holds. Not again what `promises.md` holds whole. A session where nothing was decided adds nothing.
   Do not hold a draft for a go: the owner is usually leaving.
   A design settled in chat only goes into a spec or ADR (`docs/adr/`). Can you name the file of
   Soul's own that a lesson would change? Then it goes [upstream, step 1b](details.md); if not, it is
   an ordinary record entry. A rule this session leaned on goes with the incident behind it, or the next
   session explains it away. Bring your own task list up to date.

2. **Save**, in one command. Plain words, no transcript, nothing a file already says:

   ```
   sh <root>/tools/py.sh tools/save.py . <<'NOTES'
   NOW: where things stand, two or three sentences
   NEXT: the next action, a line for each piece of work in hand, or "nothing owed"
   ASK: what only the owner can do, a question or a thing to look at, written to them
   OWED: an open check, work not done
   RUNNING: background work: what, where its output goes, what to do when it ends
   WATCH OUT: what a newcomer would get wrong and no file says (a rule the code checks: a comment there)
   NOTES
   ```

   **A next step the owner named is agreed**, also with "not now" or "next time": that means not in this
   session. It goes in `NEXT`, in their words, after the name of the piece of work it belongs to; never only
   among the ideas, and never as "waits for your go". Another session may be at work here too: its line in `NEXT` stays until that step is done.
   Words typed after `/soul-handoff` say what the next session is for: put that first in `NEXT`, quoted.
   A design still open goes in `NOW`: what is settled, what may still vary. Only `NOW` is required. Every part but `NOW` and `NEXT` carries over when left out. A part you
   write replaces the whole old one, so include every line that still holds, and write `none`
   when it is over. The command prints each old line that is not in the new file: save again if
   one still holds. The owner reads `ASK` on their own page (`.ai/soul-home.html`). `DETAILS:`
   takes paths worth opening, and a skill the next session should use. Write a claim only if you checked it in this session; otherwise say
   it is unchecked. After the save it prints what to settle in the record: settle each line
   (a STATUS to set, an entry to mark, a promise heard), and save again only if the note changes.
   Give the command that shows a number, not the number, when it will change by
   itself. An `OWED` line marked `[unchecked since …]` is an old claim: check it now and write it
   fresh, or drop it and say so. Keep the owner's own words for a topic they named, and what the words pointed at.

3. **Then your reply, whole.** It is the last thing the owner reads, so it holds the answer to
   what they asked, any question from `ASK`, and the save as one line. Pass on what the command
   printed: `NEW ENTRIES` as *"☀  Added THERMAL-231 — say no to strike any."*, and anything "not
   found" or "not pushed". `☀  ` starts a line about something Soul did on its own, and nothing
   else. One exception: when Soul's own reminder started this save, that one line, with any
   `Added` ids, is the whole reply, because the answer before it stands; then go back to the work.

**Save before a long run you will not watch, too,** not only at the end. `RUNNING` then says what
runs, what its result decides, and the next step for each way it can end. A run that makes choices
alone lists each one and its reason in `.ai/runs/<date>-<run>-decisions.md`; name that file there.

Open [details.md](details.md) when: a vault sync reports an exit code; the save says to offer a
plan; the repo sits inside a lead repo; or it names something you cannot settle.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
