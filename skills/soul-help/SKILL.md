---
name: soul-help
description: A short welcome to the Soul System for someone new — what it does, the one thing to do first, every command in plain words, and where to read more.
disable-model-invocation: true
---

# /soul-help — the first page a new user sees

**Codex:** read [the host integration](../../operations/codex.md) first.

1. **See which project this is.** Look only in the current project
   (`ls -a . .soul .claude/rules; grep -il 'operations/claude.md\|soul-resume' *.md`):
   - no `.soul` folder, no `.claude/rules/soul.md`, and no `CLAUDE.md`, `CLAUDE.local.md` or
     `AGENTS.md` in what grep lists: Soul is **not set up**. A `witness.md` alone is an
     ordinary file;
   - `.soul/settings.md` has the line `mode: notes`: the project **only keeps notes**;
   - otherwise Soul is **set up**.
2. **Print the page below** as normal text, with the "Start here" line for that case. Keep the
   commands and their wording as they are: a test keeps this list complete. Read no other
   file, and add nothing about what you checked.
3. If they asked something along with the command, answer that first, in a few sentences,
   then give the page's guide link. Skip the rest of the page.

## The page

**Soul** gives your AI a short set of working rules and a notebook for your project, so the
next session knows what this one learned.

**Start here:**
- *not set up:* Soul isn't set up in this project yet. Type `/soul-init`. It shows you the
  plan before it changes anything.
- *only keeps notes:* This project keeps notes with `/soul-capture`. To turn on the rest, type
  `/soul-init`.
- *set up:* Soul is set up here. Work as you normally do, and type `/soul-next` when you want
  to know what to do next.

🌅 **Every session**
- `/soul-resume` hear where you left off (the AI already knows; or ask "where were we?")
- `/soul-next` see what to do next
- `/soul-handoff` leave a note for next time (or just say "that's it for today")
- Say once what must stay true. Soul asks before it breaks it.

💡 **While you work**
- `/soul-capture` keep an idea or a decision
- `/soul-discuss` test an idea before building it
- `/soul-grill` answer questions until the plan is clear
- `/soul-explain` get a plain explanation
- `/soul-restate` turn rough thoughts into clear ones
- `/soul-prompt` turn a rough request into a good prompt

📣 **Telling others**
- `/soul-debrief` the story of a week or a version, on one page

🔧 **Now and then**
- `/soul-init` set up a project, or check and repair it
- `/soul-stage` say how finished the project is, so the AI works to match
- `/soul-distill` shorten a notebook that has grown long
- `/soul-move` move a project to another computer
- `/soul-workflow` have other AI models build or review

**Where your notes are:** in the project, usually in its `.soul` folder. They are plain text,
and yours to read and edit.

**Read more:** [the guide](https://github.com/WyrdLab/Soul-System/blob/main/docs/using-the-soul.md) ·
[the project on GitHub](https://github.com/WyrdLab/Soul-System) ·
[ask or report a problem](https://github.com/WyrdLab/Soul-System/issues)

See this page again with `/soul-help`.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
