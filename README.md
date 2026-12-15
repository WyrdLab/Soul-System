# Soul System

A project memory and a "did you check it?" reminder for AI coding sessions, in Claude Code
(and Codex, as a preview).

Every new AI session starts without the decisions made before it, the reasons
behind them, or what was half-finished, and a session will say "done" without
having run anything. The Soul keeps a short record in your project, and when a session
says it is done, reminds it to check the work first.

<p align="center">
  <img src="docs/media/handoff-resume.gif" alt="Animation: a session ends before the work does; /soul-handoff writes .soul/handoff.md (where we are, next step, pointers); the next session runs /soul-resume and continues with nothing re-derived." width="100%">
</p>

## Install

Needs Python 3.8 or newer. Works on Linux and on Windows, with or without WSL; macOS should
work but is untested. Windows without WSL also needs
[Git for Windows](https://git-scm.com/downloads/win), and Python from
[python.org](https://www.python.org/downloads/) with *Add python.exe to PATH* ticked: the
`python3` that Windows comes with is only a link to the Microsoft Store.

On Windows without WSL, a record kept in a vault is reached through a junction (a
folder link Windows makes without Developer Mode). Never run `robocopy /MIR` onto a
project that has one: it deletes the vault's files through the link. Before a big
cleanup, run `/soul-handoff` or sync the vault first. If the project's git history once
held `.soul`, Git for Windows can also write old copies into the vault, or delete files
there, on a checkout, stash, reset or restore: in such a project use git from WSL, or
sync the vault first.

In Claude Code:

```
/plugin marketplace add WyrdLab/Soul-System
/plugin install soul-system@soul-system
```

Then, in your project:

```
/soul-init
```

The first run shows the whole setup as one plan before it writes anything, and
asks one question: where the record lives. Everything else has a default you can
change (the stage stays unset), and the answers are kept in `.soul/settings.md`. Run
it again any time: it says what is set, repairs what broke, and asks only what is
new.

Only want to write something down? Type `/soul-capture` in a project without Soul and pick
*Just keep notes*: the entry goes into a `.soul/` folder that git ignores, and nothing else
is turned on. `/soul-init` sets up the rest later and keeps every entry.

## What you get

- **One page of rules the AI reads**: ten rules, such as "nothing is done until
  it is verified by running it" and "never invent history". `/soul-init` puts a copy at
  `.claude/rules/soul.md`, which Claude Code loads by itself. Soul keeps the copy current
  when the plugin updates and git ignores it. Put your own rules in `CLAUDE.md`: Soul
  never overwrites a copy you changed, so an edited one stops updating. For Claude Code
  Soul writes nothing into your `CLAUDE.md` or `AGENTS.md` (only `/soul-stage` adds a
  Stage block, when you ask): its rules, and the project's `mind.md` once there is one,
  come through `.claude/rules/soul.md`.
- **A record in your project**: `.soul/witness.md` (what happened, and why),
  `.soul/ideas.md` (what might), and later `mind.md` (the few facts a new session
  cannot work out for itself) and, if you want one, `.soul/plan.md` (the agreed
  work, in order; the handoff offers it once).
- **A reminder before "done"** (the completion gate): when a turn edits files and its
  reply says the work is done, a hook keeps the session from ending once and asks what was
  really checked. It goes by wording and sees only edits made with the AI's edit tools, so
  it misses some "done"s, and it comes at most once per 45 minutes in a project. It does
  not test the work itself.
- **A secret guard**: checks each commit and push the AI makes. A password or key stops
  it (this part needs [gitleaks](https://github.com/gitleaks/gitleaks) installed); a name
  you listed as private gets a warning, unless GitHub says the repo is private. In Claude
  Code it is on in every Soul project, from the first session after `/soul-init`. It
  changes how git finds its hooks for the whole session, so `pre-commit install` and
  `git lfs install` fail during one: run those in your own terminal. `/soul-init revisit
  guard` turns it off in one project; one line at the start of each session there says so.
  Details: [the secret guard](operations/secret-guard.md). Names you want guarded in every
  project go in `~/.claude/soul-private-names.txt`, which stays if you remove the plugin.

| Command | When |
|---|---|
| `/soul-init` | Once per project; again any time to check and repair |
| `/soul-resume` | Starting a session: pick up where the last one stopped |
| `/soul-handoff` | Ending a session: leave the next one a note |
| `/soul-capture` | Keep an idea, or a record of what happened |
| `/soul-next` | What to do next, from the record |
| `/soul-discuss` | Test an idea against rivals and objections before building it |
| `/soul-explain` | Explain where things stand, without deciding anything |
| `/soul-restate` | Turn a rough or rambling message into a clear version of what you meant; if it asks for work, wait for your yes |
| `/soul-debrief` | Tell the story of a stretch of work in plain language: one page with pictures, for a team update or after time away |
| `/soul-distill` | Compress a grown record into `mind.md` |
| `/soul-stage` | Declare prototype, pre-release or released |
| `/soul-prompt` | Turn a rough prompt into a clear one |
| `/soul-workflow` | Have other models (Claude, Codex, a local model) build or review; checks and judgment stay here — [how to use it](docs/workflows.md) |
| `/soul-move` | Move a project to another computer |
| `/soul-help` | A short tour |

<p align="center">
  <img src="docs/media/session-loop.svg" alt="The session loop: /soul-resume, /soul-next, the work (capture, discuss, explain, build), /soul-handoff, and back; the work and the handoff write to the record (witness, ideas, plan); outside tools such as grilling plug into the work." width="70%">
</p>

A session's loop. Outside tools plug into the work: `grilling`, from
[Matt Pocock's skills](https://github.com/mattpocock/skills) (installed separately), is one example.

In Claude Code the commands carry the plugin's name: `/soul-system:soul-capture`.
Keeping every project's record in one private repo: the
[Soul vault](docs/adr/0001-soul-vault.md). Day to day, who does what:
[`docs/using-the-soul.md`](docs/using-the-soul.md).

## Does it help?

We measured it. On current models it does not make the work itself better:
quality tied whether a session had the Soul, a careful `CLAUDE.md`, or a
five-minute one.

What helps is having a written record at all. Without one, 5 of 5 sessions undid an
earlier decision; with one, 0 of 5 did, and the strongest model undid it too when the
record was missing (pre-registered experiments, May–June 2026). The record does not have
to be Soul's: in longer tests a five-minute `CLAUDE.md` also kept every decision we
planted. Soul's part is to set up and keep such a record in each project for you. How much
effort that saves, we have not measured.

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
Updating: see below. See the [Codex host guide](operations/codex.md) for coverage and supported workflows.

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

## The philosophy

The rules came out of a longer book for people, `philosophy/the-soul.md`, with
names for the perspectives careful work takes (the Witness, the Council, the
Judge). The AI never reads it; it is there when you want the why. The book
draws the roles and how they fit together near its start.

## Contributing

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

`AGENTS.md` points other agent tools (Cursor, Aider, Gemini CLI, Zed) at the
same entry points. See `CONTRIBUTING.md`, `GOVERNANCE.md` and `LICENSE` (MIT).
