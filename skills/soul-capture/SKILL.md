---
name: soul-capture
description: "Capture to the record in one of three modes — idea (quick, forward-looking), witness (light structure, what happened), finding (a full write-up). The mode is the first argument. Use when the user asks to capture; in a project without Soul, a capture the user types offers to just keep notes there or to set up Soul. Use it on your own only in a project that already uses Soul or keeps Soul notes: when you spot something a later session could not work out again — a fact, decision or convention — in idea or witness mode only: append it at once, unmarked, and say so in one line (\"say no to strike it\"); the user's no marks it declined. A witness entry the user types is appended the same way and shown in full. Never start finding mode yourself; turning a note into a finding is the user's call."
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
  NOTE
  ```

- **A promise**, something the owner asked to keep true from now on: `.soul/promises.md`, in
  their exact words. That list is its home: do not copy it into `CLAUDE.md` or ask to.

  ```
  sh <root>/tools/py.sh tools/promises.py add . <<'WORDS'
  Keep the middle clear, a big tree goes there later.
  WORDS
  ```

- **Finding**, a lesson about Soul itself: only when the owner types `finding`. Follow
  [details.md](details.md), *Mode finding*.

The command takes the next id, the date and the file's layout. If it refuses, it says why; fix that.
No mode given: pick idea or witness by the two lines above; ask only when it could be either.

**It counts at once. Never ask first, never hold a draft.** Started by you: one line in your reply,
*"☀  Added THERMAL-231 — say no to strike it."* Typed by the owner: show the entry it printed, with
the same words. On a no, the entry stays and its `STATUS` becomes `Declined by the owner <date>`
(an idea: `Declined — by the owner <date>`). Do not commit.

**Exit 3: no Soul record here.** Started by you: write nothing, say nothing. Typed by the owner:
[details.md](details.md), *Where it writes*, has the two choices to offer. Create no file before
they choose.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
