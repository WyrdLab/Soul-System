---
name: soul-help
description: A short intro to the Soul System — what it is, the usage lifecycle (docs/using-the-soul.md), the commands, and where the durable record lives. The onboarding entry point ("--help" for the Soul). Reads skills/ at runtime so the list stays current.
disable-model-invocation: true
---

# /soul-help — what the Soul System is

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

A short, plain-language intro for someone new to this project (or a returning Body who
wants the lay of the land). Not a deep philosophy dump — point to depth, don't recite it.

## What to do

1. **One-paragraph what-it-is.** The Soul is one plain contract the AI reads every
   session (~10 rules; `operations/CLAUDE.md` here, kept as a copy at
   `.claude/rules/soul.md` in each project) plus a durable record that accumulates
   across sessions (`witness.md`, `findings/`, `ideas.md`, `amendments/`). The contract
   orients; the record remembers what a later session couldn't re-derive. The book for
   humans: `philosophy/the-soul.md`.

2. **The lifecycle in three lines** (the full page: `docs/using-the-soul.md` — read it
   and summarize rather than reciting from memory): day one is `/soul-init` and nothing
   else; every session, the completion gate fires by itself and the AI records what a
   later session could not re-derive, naming each entry in one line (the Body says no
   to strike one; silence keeps it; only the Body promotes a `finding`); over time
   the handoff cursor and `/soul-distill` run by themselves when they are due — small
   Mind changes apply with a one-line notice, and a cut or a changed rule waits for
   the Body's yes (`upkeep: off` in `.soul/settings.md` turns this off).

3. **The commands.** Read `soul-*/SKILL.md` in the folder one level above this skill's
   base directory (the installed plugin's `skills/`, not the project's) at run time,
   and list each one by the `name:` in its frontmatter, with a one-line "when it fires" (the first sentence of
   its `description:`, ~100 char cap). (The `/soul-*` instruments are Claude Code
   **skills**, invoked by name — `/soul-capture`, etc.)

4. **Where the record lives:** `witness.md` (observations, append-only) · `findings/`
   (earned patterns) · `ideas.md` (forward possibilities) · `amendments/` (doctrine
   changes).

Keep it skimmable. Quiet and clear (SOUL-I008) — an intro, not a manual.

## What not to do

- Do not recite the full philosophy — point to `the-soul.md`.
- Do not hand-curate the command list from memory — generate from `skills/` so it can't
  drift; only list what is on disk.
- Read-only; no writes, no commits.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
