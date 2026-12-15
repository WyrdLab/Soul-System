---
name: soul-restate
description: Write the user's own rough message back as what they meant — clear, in their voice, nothing added. For run-on thoughts, dictation, or a message with many parts. Use when the user asks it of their own words, like "restate what I am saying", "how do you interpret this", "restate what I am asking for confirmation", or types /soul-restate. Not for rewording the AI's text. Never offer or run it unasked.
---

# /soul-restate — what you meant, written clearly

The user wrote or dictated something rough. Work out what they were trying to say and
write that, the way they would have with more time. They will check it, and may paste it
somewhere else.

The target is the message that asked for it, or the one before it when the request stands
alone. Reading a file to understand their words is fine.

**Codex:** read [the host integration](../../operations/codex.md) first.

1. **The restatement comes first, with nothing before it.** Plain prose for one line of
   thought; a numbered item for each separate idea or ask, in their order. Keep their
   terms, their tone and any numbers they used.
2. **Every point comes from something they said.** Where they were unsure, say they are
   unsure. Add no idea, reason or conclusion, and drop none because it seems small.
3. **Below a `---` line, only what applies:**
   - answers they gave to earlier questions: *"Noted: Q1 yes, Q4 no."*
   - a guess that would change the meaning if wrong: *"I read 'the new layout' as the
     page, not the folder."*
   - the answer to a question they asked along with it ("… and how does this affect D6?").
4. **If the message asks for work, end with "Is that right?"** and start none of it until
   they say yes. When it is unclear whether they want work done, ask that. If they were
   only thinking out loud, the restatement is the result.

This says what they meant and adds nothing. `/soul-prompt` is the next step up: it turns a
rough request into instructions for an AI, with facts from the project.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
