---
name: soul-init
description: See and change every Soul setting for this project on one screen, and set Soul up where it is not yet — puts Soul's rules into the project as a file that keeps itself current, keeps the project's record (in git, local, or a Soul vault behind a `.soul` link), repairs what broke on this machine, and remembers every answer in `.soul/settings.md`.
argument-hint: "[revisit <setting>]"
disable-model-invocation: true
---

# /soul-init — every Soul setting, on one screen

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

**Windows without WSL:** in the Bash tool, run every `python3 <root>/tools/x.py …` below as
`sh <root>/tools/py.sh tools/x.py …`. Plain `python3` there is usually a Microsoft Store
placeholder.

`<root>` is two levels above this skill's base directory. [details.md](details.md) has how each answer
is carried out, and why.

Code shows the list and writes every answer that is only an answer; you carry out what needs work.
Nothing is written before the owner saves. In Claude Code a typed `/soul-init` opens a panel, and you
hear of it only when something is left to do. Elsewhere (the phone, Codex, an older version) the
prompt hook shows the same list as text. The owner: "a person should be presented with reasonable
options and they should understand where their choices will lead" (2026-11-12); "We need to have all
the options visible. People need to know what's on and off" (2026-12-22).

**Run quietly:** between questions, say nothing about the steps you are taking — speak to ask, to put
a tracked-file change to the owner, or to report a problem. Work from the directory the session
started in.

This run was started with: `$ARGUMENTS`

- nothing, or `show` → *The list*
- `go`, with or without `key=value` pairs → the owner has saved; those pairs are their answers → *Carry out*
- `revisit …` → *One setting*

## The list

1. The hook's note on this prompt says "Soul's prompt hook has already shown the owner, for this
   prompt": the list is on their screen, so do not print it again. The note says the owner has not seen it: print the list in it.
   No note at all (a run you started yourself, the hook did not run): print `python3 <root>/tools/init-status.py list . --markdown` as it is, never
   inside a code block, no line dropped or reworded. Then end your turn; under `claude -p` that is the
   end. Never answer for them. (On 2026-12-17 a session given the list skipped it and went straight to a
   question; the owner had already said: "it never showed me all the options".)
2. The list says the settings cannot be read yet: *Carry out*, step 1.
3. Their answer goes to code as they gave it: `python3 <root>/tools/init-status.py reply . '<their
   answer>'`. In other words ("make it a prototype") → the same in the list's form (`9b`); in doubt, ask. Do what
   it prints: tell them what it says, or go on to *Carry out* with the `go …` it names.

## One setting

`python3 <root>/tools/init-status.py revisit . <the names they gave>` forgets the answer; say what it
forgot. (No name: every answer but `plan:`, `guard:` and `mode:`; then *The list*.) Then `status . --json --ask <name>` for
each, and ask each question in `rounds` (*Asking*). An answer that is only an answer
(`upkeep`, `upkeep-step`, `guard`, `plan`, a no): `init-status.py record . <key> <value>`, and say so in one line. Any other goes to
*Carry out* as if it had been saved. `plan` has no question: /soul-handoff offers a plan again next time.

## Asking

Show a question's `text`, and each option's `label` and `description`, word for word, in one
`AskUserQuestion` call a round, no `preview`; add "(Recommended)" only to the option at
`recommended` (null: none). Never reword, add or drop an option, and never answer one for them.

## Carry out

1. **Status.** `python3 <root>/tools/init-status.py status . --json`, once: on a large repo on a
   Windows drive it can take minutes, so reuse its output and say why it is slow. Its `items` say what
   to do (`action`: none · repair · ask · stop); do not work the state out yourself. The pairs after
   `go` settle those keys: never ask them again.
   - **A `stop` item:** show its `detail` and end there. TWO COPIES: which record is current is the
     owner's call. A vault that is named but not there: it is cloned first, never scaffolded over.
   - **A `vault-link` repair or question comes before everything.** Repair: link again (details,
     `vault-link`), run `status` again, and go on from that; carry out nothing from the first one. Question: ask it;
     *Not now* ends the run, because nothing else can be set up here until it is linked.
   - **`notice: true`:** only the owner can settle it. The list has shown it; never edit, rename or
     delete that file yourself.
2. **What is left to ask**, before any work: each key in `rounds` (*Asking*), in order. *Move it to the
   vault* (`sidecar`) is carried out at once, then `status` again. For `record=vault`, the two vault
   questions now (details, `vault-link`). For `names=listed`, ask for the names. For `stage=released`, go on in
   `/soul-stage`, whose screen asks what others rely on.
3. **The work, in this order**; details.md has each one under its key. After each, save its answer:
   `python3 <root>/tools/init-status.py record . <key> <value>` (the history scan as `clean <sha12>`,
   `findings <sha12>` or `triaged <sha12>`). `record` is saved last, after the record exists.
   0. **Where the project only kept notes** (`mode` is `notes`): `python3 <root>/tools/init-status.py
      end-notes . <git|local|vault>`, the place just chosen. The entries are never moved or rewritten.
   1. **Line endings first** (a yes, or a repair): `eol.py fix` refuses once other files are edited.
   2. **The files:** `settings`, `import`, `existing-store`, `record` (the scaffold and the ignore
      lines), `mind`, `hand-hooks`, `names`, `lead`, `layout`.
   3. **`stage`**, after the record exists: it ends in a witness entry.
   4. **The vault move**, so the stage entry and the names go with it; then `vault.py sync .`.
   5. **One commit** of what this run wrote, when the record is in git: the record files, `.gitignore`,
      the stage block, a `CLAUDE.md` an old line was taken out of. Never the rules copy: git ignores it.
   6. **The history scan last**, so it covers every commit this run made.

   A repair that changes tracked files the owner did not pick (untracking a record, taking an old line
   out of a tracked `CLAUDE.md`, renaming a tracked `.soul/init.md`) is put to them first, in one line.
4. **Check.** `status` again: nothing left to repair or ask, or say what and why. **Then a capture that
   waited:** a `/soul-capture` typed earlier in this session that was not saved because Soul was not set
   up is added now, in the owner's words, and shown.
5. **Report, short.** "Done." and one line per change (a file, scripts, a commit with its hash). Nothing
   changed: "All set, nothing changed." Do not list checks that passed. Then only what applies, one line
   each:
   - first setup, not under Codex: *"From your next session on, Soul checks each commit and push I make: a
     password or key stops it, and in a public repo a name you listed as private gets a warning.
     `pre-commit install` and `git lfs install` fail inside a session, so run those in your own terminal."*
   - no `mind.md`: *"Your project's Mind (its notes for later sessions) starts after about 15 record
     entries; /soul-distill makes it sooner."*
   - what `vault.py sync .` printed after a move; `NOT PUSHED` means it is on this computer only
   - gitleaks missing: passwords are not checked until it is installed
   - a public GitHub repo with push protection off (`gh api repos/<owner>/<repo> --jq
     .security_and_analysis.secret_scanning_push_protection.status`)
   - plugin updates are off (details, *Updates*)
   - `import: leave`, or a stage block with old rules: the item's `detail` as a 🙋 line; a no changes nothing
   - a Mind now loads through a vault link for the first time: 🙋 *"approve the outside-files dialog the next
     session shows; declining keeps the project notes from loading, for good"* — in the bottom line, not
     only in the body (a session once never said it: SOUL-218)

## What not to do

- Do not ask what the tool did not list, and do not ask again what was saved. The follow-ups named here
  are not new decisions: the vault's folder and tags, the names, the layout groups, a tracked-file repair.
- Do not write Soul's rules into the project any other way than `rules-copy.py`: not into `CLAUDE.md`, no
  second copy, no edit to `.claude/rules/soul.md`. The philosophy is never copied.
- Beyond the rules copy and the record, write project content only where an answer says to.
- Do not classify layout files yourself: move only what the scan flagged and the owner chose; delete none.
- Do not modify the Soul System repo from this command.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
