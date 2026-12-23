# Installing, updating and removing Soul

The quick start is in the [README](../README.md#quick-start). This page holds the rest.

## What you need

Python 3.8 or newer. Soul works on Linux and on Windows, with or without WSL; macOS should
work but is untested. Windows without WSL also needs
[Git for Windows](https://git-scm.com/downloads/win), and Python from
[python.org](https://www.python.org/downloads/) with *Add python.exe to PATH* ticked: the
`python3` that Windows comes with is only a link to the Microsoft Store.

The [secret guard](#the-secret-guard) needs git 2.31 or newer, and its password check also needs
[gitleaks](https://github.com/gitleaks/gitleaks) 8.19 or newer. Without gitleaks every commit says that passwords
were not checked; everything else works.

## What Soul writes, and where

| Where | What | In the project's git? |
|---|---|---|
| `.claude/rules/soul.md` | The page of rules the AI reads. Claude Code loads it by itself, and Soul keeps it current. | No |
| `.soul/witness.md` | What happened, and why | Your choice at setup |
| `.soul/ideas.md` | Ideas for later | Your choice |
| `.soul/mind.md` | The few facts a new session cannot work out for itself. It comes later, if the project needs it. | Your choice |
| `.soul/plan.md` | The agreed work, in order, if you want one | Your choice |
| `.soul/settings.md` | Your setup answers | Your choice |
| `.soul/promises.md` | What you asked to keep true, in your own words. It comes with the first promise. | Your choice |
| `.soul/handoff.md` | Where the last session stopped, and what comes next | No. In a private vault it is kept with the rest |

"Your choice" is one answer for all of them: the project's git, a private vault, or only on your computer.
With the project's git, your promises are kept there word for word, like the other notes.

Soul also makes two things in `.ai/`, which it has git ignore and which you can delete at any time:
`.ai/soul-home.html`, a page with what waits for you and where things stand, and `.ai/handoff-before/`,
the last five handoff files.

These are the main files. Setup also adds lines to `.gitignore`, and can add a `.gitattributes` file and fix line endings
in one commit; the list of settings says so before you save. If you list private names, they go in `.soul/private-names.txt`, which the
project's git ignores and a private vault keeps. Soul's own event log, `.soul/events.jsonl`, is ignored too.

Put your own rules in `CLAUDE.md`, not in Soul's rules file: Soul never overwrites a copy you changed, so an
edited one stops updating. In Claude Code, Soul adds nothing to your `CLAUDE.md` unless you pick a stage, with
`/soul-stage` or during setup. Each setup choice is explained in [Setup choices](setup-choices.md).

**What the AI reads each session:** about a thousand words of rules, a short description of the commands it may start
itself, `mind.md` if there is one, and where the project stands: the handoff file, the plan's current items and the
newest three entries. Your promises come with each request. The other notes are opened when they are needed.

**What goes over the network:** Soul has no server and collects nothing. By itself it uses the network for two things:
if you have GitHub's `gh` tool, Soul asks it about your repo (whether it is private, and whether GitHub's own password
check is on); and if you keep your notes in a private vault that has a remote, Soul syncs it there. Two commands reach
further when they are run: `/soul-workflow` sends work to the other models you use it with (Codex too, when it is
installed), and `/soul-discuss` may search the web. The AI reads your notes the way it reads any other file in the
project.

## The secret guard

Checks each commit and push the AI makes. A password or key stops
it (this part needs [gitleaks](https://github.com/gitleaks/gitleaks) installed); a name
you listed as private gets a warning, unless GitHub says the repo is private. In Claude
Code it is on in every Soul project, from the first session after `/soul-init`. It
changes how git finds its hooks for the whole session, so `pre-commit install` and
`git lfs install` fail during one: run those in your own terminal. `/soul-init revisit
guard` turns it off in one project; one line at the start of each session there says so.
Details: [the secret guard](../operations/secret-guard.md). Names you want guarded in every
project go in `~/.claude/soul-private-names.txt`, which stays if you remove the plugin.

## A vault on Windows without WSL

A vault is one private git repo that can hold the notes of all your projects
([why and how](adr/0001-soul-vault.md)). Skip this part if you don't use one.

On Windows without WSL, a record kept in a vault is reached through a junction (a
folder link Windows makes without Developer Mode). Never run `robocopy /MIR` onto a
project that has one: it deletes the vault's files through the link. Before a big
cleanup, run `/soul-handoff` or sync the vault first. If the project's git history once
held `.soul`, Git for Windows can also write old copies into the vault, or delete files
there, on a checkout, stash, reset or restore: in such a project use git from WSL, or
sync the vault first.

## Codex (preview)

Install through the Codex CLI:

```bash
codex plugin marketplace add WyrdLab/Soul-System
codex plugin add soul-system@soul-system-codex
```

For a local checkout, pass its absolute directory to `codex plugin marketplace add`
in place of the GitHub slug.

Start a new Codex session at the target project root and run `$soul-system:soul-init`.
It previews a portable addition to `AGENTS.md` (or its active override) and uses
the same record as Claude Code. If you previously initialized with a local contract
path, run init once to migrate that block. In the CLI, review the bundled hooks
with `/hooks` to enable automatic contract delivery and the completion reminder.
Updating: see [Updates](#updates). See the [Codex host guide](../operations/codex.md) for coverage and supported workflows.

**Using the project from several AI tools?** Keep the shared instructions in `AGENTS.md`
and make `CLAUDE.md` one line, `@AGENTS.md`. Claude Code reads `AGENTS.md` only when
there is no `CLAUDE.md`; with both, it reads `CLAUDE.md` alone, so that one line makes
it read both. This is the pattern its
[memory docs](https://code.claude.com/docs/en/memory) give. Avoid making `CLAUDE.md` a
symlink to `AGENTS.md`: on Windows a cloned symlink can turn into a one-line text file,
and Claude's edit tools refuse to write through one. This is advice only; Soul never
moves these files.

## Updates

Each release raises the plugin's version number; that is the change both tools look for.

- **Claude Code:** turn on auto-update once, in `/plugin` → Marketplaces →
  soul-system → enable auto-update. It is off by default for marketplaces outside
  Anthropic's, and a plugin cannot turn it on for you. A new version loads at the next
  start (or `/reload-plugins`). By hand: `claude plugin update soul-system@soul-system`.
- **Codex:** the CLI (0.174.0) refreshes Git marketplaces when it starts, though its
  docs do not say so. If a new version has not arrived, run
  `codex plugin marketplace upgrade soul-system-codex` and start a new session. An
  update can ask for a fresh hook review (`/hooks`).

### Upgrading a project set up before 4.0.0

1. Update Soul on every computer where you use the project. An older Soul cannot write the
   new rules copy, so once the project is upgraded, sessions there load no rules and setup
   does not find your saved answers.
2. Run `/soul-init` once in each project. It writes the rules copy, takes out the lines in
   `CLAUDE.md` that loaded the rules and `mind.md` (the copy loads both now), and renames
   `.soul/init.md` to `.soul/settings.md`.

Until step 2 the old setup keeps working, though a project can go on loading the older
rules. One exception: a project whose only sign of Soul is a `witness.md` in its main folder
is no longer taken for a Soul project, so its reminder and secret guard are off.

Three commands changed. `/soul-migrate` is now `/soul-move`. `/soul-restate` writes your
message back as a clear version of what you meant, not as a numbered list.
`/soul-debrief` tells the story of a stretch of work for people who don't read code; it
was a results page for long runs.

## Uninstalling

Removing the plugin leaves `.claude/rules/soul.md` in each project, and Claude Code keeps
loading it until you delete it. If you set up the hand-commit hooks, delete
`pre-commit`, `commit-msg` and `pre-push` from `.git/hooks` too (the ones marked "Soul
System secret check"; keep any lines of your own). Your record in `.soul/` is yours to keep.

"Hand-commit hooks" are the optional git hooks that run the same secret check on commits you make yourself; see
[Setup choices](setup-choices.md#check-your-own-commits).

## Working on Soul itself

Clone the repo to a stable place and point your skills at the clone (a symlinked
skills folder); `/soul-init` then copies the rules from the clone. After you edit the
rules, run it again in a project to bring them there: without the plugin's hooks, no
session start refreshes the copy.

```
operations/   The page of rules the AI reads (operations/CLAUDE.md)
skills/       The /soul-* commands
hooks/        The reminder before "done", the secret guard, plugin hooks
tools/        Scripts the commands run (vault, line endings, layout, migrate)
philosophy/   The book for people
docs/         Specs, decisions (adr/), user guides
```
