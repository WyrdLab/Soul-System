---
name: soul-resume
description: Resume a Soul session from the handoff file (.soul/handoff.md) — load it and the durable records it points to, restate where we are, and continue from the next step. The twin of /soul-handoff.
disable-model-invocation: true
---

# /soul-resume: where were we?

In a Soul project this has usually happened already: a message that starts `[Soul] Where this
project stands` came with the session. **If you have it, read nothing more.** Answer from it:

- where things stand, and the next step, in two or three lines;
- one line for anything it flags: commits or record entries after the handoff, files not found,
  background work that was running (see whether it ended), work it names that is settled now;
- the stage, in one phrase, when it gives one;
- its `NEW ENTRIES`, if any, as *"☀  Last session added THERMAL-231 — say no to strike any."*
  (`☀  ` marks something Soul did on its own). A no is recorded on the entry (`/soul-capture`);
  silence keeps it.

Then go on with the next step. No handoff and no task: say what the record shows and ask what they
want to do. Ask first when it is a large build or a choice only the owner can
make, or when the notes say a word's meaning is unknown.

**If you do not have it**, run `sh <root>/tools/py.sh tools/brief.py .` (`<root>` is two levels
above this skill's base directory) and answer from that. It is not given in a project with nothing
recorded yet, in a resumed conversation, after a summary, or with `mode: notes`. In a new conversation that is
none of these, say in one line that it did not load by itself: Soul's hooks may not be running
here, and `/soul-init` finds out why.

**Are Soul's rules loaded?** From memory, without opening a file: how many numbered rules does
the contract have, and what does rule 3 require? If you are not certain, they did not load. Say
so, and follow [details.md](details.md), step 0. The same page covers a broken vault link, a
repo inside a lead repo, and an older record. With `mode: notes` in `.soul/settings.md` the rules
are off on purpose: skip this.

**Codex:** read [the host integration](../../operations/codex.md) first.

Do not re-read the old conversation, and do not change the plan without saying so.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
