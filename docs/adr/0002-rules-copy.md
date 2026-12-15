# ADR 0002 — The rules live in each project as a self-updating copy

**Status:** accepted by the owner, 2026-12-14; built for 4.0.0. **Source:** SOUL-272,
SOUL-273; blocker 1 of `docs/release-decision.md`, which this changes in one point (no
line in `CLAUDE.md`).

## Context

`/soul-init` wrote a line into the project's `CLAUDE.md` that loads the rules
(`operations/CLAUDE.md`) from the plugin's install folder. For a plugin listed from its
own repo that folder is named after the version. An update orphans it and it is removed
later, so the rules go stale and then stop loading, with no warning. The line also points
outside the project, so Claude Code asks for approval once, and a single "no" turns the
rules off for good.

Measured 2026-12-14, Claude Code 2.1.346, throwaway projects, `claude -p`, Haiku:

| | Line in `CLAUDE.md` to a copy in the project | Copy in `.claude/rules/` |
|---|---|---|
| A copy refreshed (or created) by a SessionStart hook reaches that same session | 4 of 4 | 4 of 4 |
| The rules load in a session started in a subfolder | 0 of 4 | 4 of 4 |

Also seen for `.claude/rules/`: the hook may come from a plugin (2 of 2), a copy git
ignores still loads (1 of 1), and a subagent gets it (1 of 1). Not measured here: an
interactive session. If one loads its rules before the hook runs, new rules arrive one
session later; nothing else breaks.

## Decision

1. **The copy is `.claude/rules/soul.md`**, which Claude Code loads by itself. Soul adds
   no rules line to `CLAUDE.md`.
2. **Its first line is a header** (an HTML comment) naming the plugin version and a hash
   of the body, and telling the reader to put their own rules in `CLAUDE.md`.
3. **Session start keeps it current.** It writes the installed rules when the copy is
   missing from a project that has a Soul record, or is unedited and not newer than the
   plugin. An older plugin never overwrites a newer copy. A git worktree without a record
   of its own (git ignores the record, say) goes by its main checkout: a record or a copy
   there, or a recorded no, counts for the worktree too.
4. **An edited copy is never overwritten.** Nor is a `soul.md` that Soul did not write.
   Session start says it no longer updates, and that deleting it brings the current rules
   back.
5. **Git ignores the copy** through `.git/info/exclude`, so an update never shows up as a
   change in the user's repo.
6. **Existing projects keep their old line until `/soul-init` runs once.** While any
   instruction file still loads Soul's `operations/CLAUDE.md`, session start writes no
   copy: otherwise the rules would load twice. A line whose target is gone loads nothing,
   so session start writes the copy despite it, and `/soul-init` takes the line out.
   A line is Soul's only when its target belongs to a Soul install, or is gone from
   outside the project and has "soul-system" in its path; a project's own
   `operations/CLAUDE.md` is never touched, nor is a line inside a code block or a
   comment. If a line and the copy both load the rules (a missing folder came back),
   session start says so and names `/soul-init`.
7. **The optional hand-commit git hooks get the same care.** They name the guard script
   in the plugin's folder; session start repoints that one line when its target is gone
   or is an older version's install folder, never from a newer one to an older one.

## Consequences

- A fresh clone gets its copy at the first session only if the person has Soul installed
  and the project's record is in git. Otherwise they run `/soul-init`.
- A git worktree gets its own copy. One nested in the main checkout does not load the
  main checkout's `.claude/rules/` (measured 2026-12-14, 2 of 2).
- A Soul project inside another Soul project loads the rules twice when its session also
  loads the parent's folder (measured 2026-12-14, 2 of 2): the same text, about 6 KB.
  Accepted, rather than adding a rule for it.
- `tools/dispatch.py` needs no change: with the flags it gives its Claude workers, neither
  `CLAUDE.md` nor `.claude/rules/` loads (6 of 6, 2026-12-14).
- Uninstalling Soul leaves the copy behind, and it keeps loading until it is deleted. The
  README says so.
- The Mind was still loaded by a line in `CLAUDE.md`, so it was missing in sessions
  started in a subfolder (0 of 2, same day). Since the 2026-12-15 amendment below the copy
  imports it, but that does not fix this: from a subfolder session the copy loads and
  its Mind import does not (measured 2026-12-15, 1 of 1), so the Mind is still missing
  there, as it was with the `CLAUDE.md` line.
- The Soul System repo keeps loading `operations/CLAUDE.md` directly and gets no copy.

## 2026-12-15: the Mind comes through the copy

**Decision.** Soul writes no line into the user's instruction files for the Mind either.
When the project has a `mind.md` (`.soul/mind.md` first, else the root `mind.md`), the
copy ends with a line that imports it: `@../../.soul/mind.md` or `@../../mind.md`, since
an import resolves from the file that holds it (measured 2026-12-15, Claude Code
2.1.347: such a line in `.claude/rules/soul.md` loads the Mind). The header's hash covers
that line too, so edits are still found; a Mind created later, or moved from the root
into `.soul/`, makes an unedited copy stale, and session start rewrites it.

**Why.** Soul's lines in the user's files were the source of the breakage this ADR
fixes. With the Mind in the copy there is one file the user owns (`CLAUDE.md`) and one
Soul owns (`.claude/rules/soul.md`). The owner's decisions Q47 and Q48, 2026-12-15.

**Old projects.** A project an older Soul set up keeps its `@.soul/mind.md` or `@mind.md`
line until `/soul-init` runs: `rules-copy.py migrate` writes the copy with the import,
reads it back, and only then takes the old line out, as it does for the old rules line
(decision 6). While such a line still loads the Mind, the copy leaves the import out, so
the Mind never loads twice. A Mind line with other words on it stays where it is and
keeps loading the Mind. An `AGENTS.md` line counts only when Claude Code reads that
file: when there is no `CLAUDE.md`, `CLAUDE.local.md` or `.claude/CLAUDE.md`, or one
imports it (measured 2026-12-15); otherwise the copy imports the Mind and `migrate`
leaves the line. Session start never edits a tracked instruction file: the
edit would show up as a change the user did not make. The Soul System repo keeps its own
`@.soul/mind.md` line and gets no copy.

**5.0 removes the code that reads and moves old rules lines and old Mind lines.** Each
block is marked `Old-line support: remove in 5.0 (ADR 0002, 2026-12-15)`.

## Rejected

- **A copy loaded by a `CLAUDE.md` line** (the first form of this decision): the rules do
  not load from a subfolder.
- **A copy under `.soul/`:** with a vault that path leads outside the project, so the
  approval prompt returns, and two machines on different versions would fight over it.
- **Overwriting edits, or backing them up first:** the first destroys someone's work, the
  second adds files nobody asked for.
