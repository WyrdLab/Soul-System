---
name: soul-capture
description: "Capture to the record: idea, witness or finding (the mode is the first argument). Use when the user asks to capture; in a project without Soul, a capture the user types offers to just keep notes there or to set up Soul. Use it on your own only in a project that already uses Soul or keeps Soul notes, in idea or witness mode, for a fact, decision or convention a later session could not work out again: append it at once and say so in one line; the user's no marks it declined, never deletes it. Never start finding mode yourself."
---

# /soul-capture: keep it

Write down what a later session could not work out again: a decision and its reason, a fact, what
the owner said. Skip what anyone could re-derive by reading the project. Only what happened; never
a story a rule "deserves".

`<root>` is two levels above this skill's base directory. **Codex:** read
[the host integration](../../operations/codex.md) first.

- **Idea**, something we could do. First line the title:

  ```
  sh <root>/tools/py.sh tools/note.py . idea <<'NOTE'
  A quieter fountain pump
  NOTE
  ```

- **Witness**, something that happened. `WHAT` starts with a headline sentence that stands on its
  own, then the owner's words whole; no "should". `TYPE` is one of Result, Milestone, Outside (work
  worth reporting: these need `MATTERS`, one plain sentence on who gains, with its source, or
  `unknown`), Decision, Finding, Problem, Concern, Work.

  ```
  sh <root>/tools/py.sh tools/note.py . witness <<'NOTE'
  WHAT: The fountain stands beside the tree's place. The owner: "keep both".
  TYPE: Decision
  WHERE: park.py, FOUNTAIN_AT
  FILES: park.py
  REPLACES: PARK-012
  NOTE
  ```

  `REPLACES` only when this decision takes an older one's place: an id, or an id and the part in
  brackets, `PARK-012 (the bench)`. The old entry is marked and what still cites it is listed: look
  at each. You only infer it: ask. `CONSEQUENCE` when it cost something: the damage before it was
  named, or what putting it right took. Unsure of a fact: say so in the words, with a `?`. A routine merge is Work, not a Milestone. If a picture of a
  Result costs little (a plot at hand, a screenshot), save it in the project and name it in `FILES`.

- **A state that changed**: an entry settled, an idea built, parked or declined. Use the command, not
  an edit: it changes the one line the status tools read, and refuses when that is unclear.

  ```
  sh <root>/tools/py.sh tools/note.py . status PARK-I006 <<'NOTE'
  Built — PARK-031
  NOTE
  ```

  An idea is Raw, Maturing, Parked, Built or Declined, then ` — <note>`; built in part stays
  `Maturing — built in part (what is left)`. A record entry is Open, Resolved, or
  `Superseded by <id>`.

- **A promise**, something the owner asked to keep true from now on: `.soul/promises.md`, in
  their exact words. Every session and helper agent is shown that list: do not copy it into
  `CLAUDE.md` or ask to.

  ```
  sh <root>/tools/py.sh tools/promises.py add . <<'WORDS'
  Keep the middle clear, a big tree goes there later.
  WORDS
  ```

- **Finding**, a lesson about Soul itself: only when the owner types `finding`. Follow
  [details.md](details.md), *Mode finding*.

The command takes the next id, the date and the file's layout. If it refuses, it says why; fix that.
No mode given: pick idea or witness by the lines above; ask only when it could be either, or when
the owner typed no text. A log in an older layout, or with its own TYPE words: [details.md](details.md).

**It counts at once. Never ask first, never hold a draft.** Started by you: one line in your reply,
*"☀  Added THERMAL-231 — say no to strike it."* Typed by the owner: show the entry it printed, with
the same words. To correct what an entry from this session says, edit it; an older one gets a new entry.
On a no, the entry stays and its `STATUS` becomes `Declined by the owner <date>` (an idea:
`Declined — by the owner <date>`). Do not commit.

**A Soul project with no record file yet:** the command starts the file; it may first need the ids'
short code (`--code`), which is the owner's to pick.

**Exit 3: no Soul here.** A Soul project further up whose record is missing: say which folder,
and `/soul-init` there. Otherwise, started by you: write nothing, say nothing. Typed by the owner:
[details.md](details.md), *Where it writes*, has the two choices to offer. Create no file before
they choose.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
