# Using the Soul System — what it actually looks like

You work the way you already work. The system is one page of rules the AI reads,
plus a notebook your project keeps. This page is the whole lifecycle; every link
goes deeper.

<p align="center">
  <img src="media/session-loop.svg" alt="The session loop: the start page tells the AI where you stopped, /soul-next, the work (capture, discuss, grill, build), /soul-handoff, and back; the work and the handoff write to the record (decisions, promises, ideas, plan); your other tools and skills plug into the work." width="70%">
</p>

A session's loop. Other tools and skills you use plug into the work.

The walkthrough below describes Claude Code. For the experimental Codex path,
see [the Codex preview](install.md#codex-preview) and
[host integration](../operations/codex.md); use `$soul-system:soul-*` invocation there, and
verify hook trust and operation before relying on automatic completion reminders.

## Day one

Run `/soul-init` in your project. The first time, it shows the whole setup it would
make as one plan, before it writes anything: each line says what the thing is and what
Soul would do. One question waits for you — where Soul's log of the project's decisions
and ideas lives (in the repo's git, in a private vault, or only on this machine) — and
then you choose *Use default setup*, *Modify setup*, *Explain a line* or *Not now*. The
defaults leave the stage unset (treated as released), list no private names, keep
upkeep on and fix line endings; *Modify setup* changes any of them. Each choice is
explained in [Setup choices](setup-choices.md). On go, it puts a copy of the rules at
`.claude/rules/soul.md` (your `CLAUDE.md` is left alone), creates two empty record files, `.soul/ideas.md` and
`.soul/witness.md`, and keeps your answers in `.soul/settings.md`.
Running it again shows a table of every setting, with its value now, its choices and the
default, and asks only what needs an answer. To change one, name it:
`/soul-init revisit record` (or `stage`, `names`, …) asks that question again. If your project already keeps its record at its root, it stays there; both
layouts work.

**The rules file.** Claude Code loads `.claude/rules/soul.md` by itself, in automated
runs (`claude -p`) and in sessions started in a subfolder too. Each session start brings it up to date
with the installed plugin, and git ignores it, so it never shows up among your changes.
Put your own rules in `CLAUDE.md`, not here: Soul never overwrites a file you changed, so
an edited copy stops updating. Each session then says so, and how to get the current
rules back. To keep Soul's rules out of a project altogether, ask for that
(it is kept as `import: leave` in `.soul/settings.md`) and delete the file. If you remove the
plugin, the file stays and keeps loading until you delete it.

A project set up before 4.0.0 loads the rules by a line in `CLAUDE.md` instead, and keeps
your answers in `.soul/init.md`. Both still work. Run `/soul-init` once to replace the line
and rename the file to `.soul/settings.md`. If you use the project from more than one
computer, update Soul on all of them first: an older Soul cannot write the new rules copy and
looks only for the old file name, so sessions there would load no rules and miss your answers.

Findings and amendments are NOT created locally. Those are records of changes to
the Soul System itself and live upstream; anything your project learns about the
system is appended to an `upstream.md` file beside your other records. That file is
created the first time there is something to put in it — if your project never has
one, you will never see it, and nothing will ask you about it.

That's the install. There is no new workflow to learn — start working.

**Just keeping notes.** You can keep notes without the rest. Type `/soul-capture idea …` in
a project that does not use Soul, and it asks: just keep notes, or set up Soul?
*Just keep notes* saves the entry in a `.soul/` folder in the project, in the usual format.
Git ignores that folder, so the notes are only on this computer. Nothing else is on: no
rules file, no check before "done", no secret guard, no reminders. From then on the AI may
add notes there too, and says so each time. Run `/soul-init` when you want the rest: it
keeps every entry and asks where the record should live. (The setting is `mode: notes` in
`.soul/settings.md`.)

## Every session

**What happens by itself** (you'll see these; you don't trigger them):

- The contract loads — about ten rules: verify before claiming done, never invent
  history, record decisions where they'll be tested.
- When the AI hits something a later session couldn't figure out on its own — a
  decision with a non-obvious reason, a gotcha, an arbitrary convention — it
  **records** it and says so in one line: "Added THERMAL-231 to witness.md — say
  no to strike it." Silence keeps it; a no marks it declined. There is nothing to
  approve or commit one by one.
- When a turn edits files and its reply says the work is done, the **completion gate**
  reminds the session once to say what was checked and what was not run. It goes by wording
  and sees only edits made with the AI's edit tools, so it misses some "done"s; it comes at
  most once per 45 minutes in a project, and it does not test the work.
- In a long session, or after the conversation is summarised, the AI **refreshes the
  handoff note** (`.soul/handoff.md`) by itself and says so in one line — "cursor
  refreshed (about 210k tokens since the last)". It does this once about 200,000
  tokens of conversation, or a summary, have passed since the note was last written,
  or sooner when background work is running that the note does not mention; it also
  asks for a trim when the note passes 150 lines, and says when the Mind is due
  (Claude Code only; under Codex the AI does it without the reminder). This also
  happens in headless runs (`claude -p`): a long scripted run is stopped once per
  200,000 tokens to refresh the note, and its final answer becomes the "cursor
  refreshed" line. For a run that must not be steered — a measurement, a scripted
  pipeline — run it without the plugin. (`upkeep: off` stops these reminders only: a session
  still starts with where things stand and your promises, and may stop to ask about one.)

**What you do:**

- Say no to any new entry you don't want kept (silence is a yes).
- Just start. A new session is given where things stand before your first message, and a long
  one is given it again, with your promises, each time Claude Code shortens the chat to a summary; ask
  "where were we?" to hear it. When you stop, say so ("that's it for today") or type
  `/soul-handoff`, and it leaves the note for the next one; in long sessions it also runs by
  itself. Ask "what's next?" with `/soul-next`.
- Say what must stay true, once: "no blue flowers", "leave room here for later". Soul keeps
  your words in `.soul/promises.md` and puts them beside every request (a bare command such as
  `/soul-next` aside), so a later request that
  would break one gets a question before anything changes. The list is yours to edit: one
  bullet, one promise. Say so when a promise is over, and it moves under *Let go*.
- Look for yourself: `.ai/soul-home.html` is one page with what waits for you, what is next,
  your promises and the story so far. Every handoff remakes it. Nothing leaves your computer. The handoff also closes the entries in `witness.md`
  that the session resolved, and `/soul-next` adds one line when entries have
  stayed open over 30 days (`tools/witness-status.py` lists the open ones).
- Want the story of a week, a version or a long run? `/soul-debrief` writes one page in
  plain language, with pictures where they help: why, what came of it, what is not done,
  what is next. Say who it is for and how long ("last week, for the team meeting").
- Wrote or dictated something rough? Ask "restate what I am saying" (or type
  `/soul-restate`): the AI writes back what you meant, in your own terms, ready to paste.
  Anything it had to guess comes below. If you asked for work, it waits for your yes.
- Explore an idea before building it: `/soul-discuss` — the AI sets rivals beside
  it, gives the strongest objection first, scans a few sources, and, on your
  yes, keeps the result in the idea's entry. `/soul-next` reminds you when an idea is still
  undiscussed. Each idea carries one state — Raw, Maturing, Parked, Built or
  Declined — and `/soul-next` lists the open ones.
- Settle a plan before building it: `/soul-grill` — the AI asks you numbered questions in rounds, each with the
  answer it recommends, so "yes" is enough. Nothing is built until you agree on the whole, and your answers go into
  the notes.
- Capture directly when you want to: `/soul-capture idea` (a forward thought,
  near-zero ceremony) · `/soul-capture witness` (something that happened) ·
  `/soul-capture finding` (a lesson about Soul itself, kept in `upstream.md` — this one
  is **yours alone**; the AI never promotes a finding by itself). A lesson about your own
  project is not a finding: the command says so and names where it belongs.
- Overrule anything. When urgency beats a rule, the rule is set aside out loud —
  and that's your call to make.

**Marking work worth reporting.** Every witness entry's `TYPE:` starts with one of
eight words. Three of them mark the work you would put in a weekly or monthly report:
**Result** (shown to work, with a number or a picture), **Milestone** (a release, a
delivery, a merge others build on — not a routine merge) and **Outside** (a talk, a
paper, a demo, a sponsor or user). Those entries also carry `MATTERS:`, one plain
sentence on who gains, ending with where it came from (a plan item, an idea, your
words) or simply `unknown` — never a guess. Any entry may carry `FILES:`, the paths of
the files it produced; a cheap picture (a plot, a screenshot) is saved when a result
can be shown. There is no new file to keep: a reporting pipeline reads `witness.md`
itself, and nothing is moved or copied for it.

## Over time

The notebook grows. When it has grown enough (roughly 15+ entries, or a finding
closes), `/soul-distill` runs by itself the next time the handoff note is
refreshed: it compresses what the project has learned into `mind.md` — **the
Mind**, a short always-on page carrying only what an AI couldn't re-derive on its
own. Small changes (a new item, new evidence, a fixed citation) are applied on
their own and you get one line — "Mind refreshed: … — say no to undo". Saying no takes out
that refresh and keeps anything you edited since. If you edited the same lines, or lines
next to them, nothing changes: the AI shows you those lines and you decide. When your project's git tracks `mind.md`, the AI does not
commit the change: the line asks you to commit it with your work. Big ones (cutting an
item, changing what a rule says, dropping the incident behind it, merging two) wait in
`.ai/distill/` for your yes.
Small changes that would push the Mind over its line cap wait too: the ones that
fit are applied, and the rest are held with one question (cut or merge the weakest
items, or raise the cap). While changes wait, each session starts with a line saying how many changes
wait. A script also holds back, whatever the AI judged, any change that removes or
renumbers an item, or drops a record id (`SOUL-118`, `F063`) from the item that
cited it. A change you say no to is not proposed again unless new entries bear on
it. A first Mind always waits for you. Many projects never need
one; the first draft arriving is how you find out yours does.

**Turning upkeep off.** `/soul-init`'s plan shows whether the handoff note and the
Mind keep themselves up to date; the default is on, and *Modify setup* turns it off
(the answer is kept as `upkeep:` in `.soul/settings.md`; no answer yet means on). Off: nothing is saved or
refreshed by itself, and `/soul-next` reminds you instead; a session still starts with where things stand and your promises. Change it with `/soul-init revisit upkeep`.

**Plans.** When you agree to work that takes more than one session, the AI can keep
it as a plan: `.soul/plan.md`, a short list of what is in hand now, what comes next
and in what order, and what waits (with the reason). It is the project's roadmap,
one line per effort; a bigger effort's own map or ticket list hangs under its line.
To start one, ask for it ("keep this as the plan"). If you have none, `/soul-handoff`
asks you once, when work carries into the next session: yes builds it and shows it to
you to accept; no is kept as `plan: off` in `.soul/settings.md`; or tell it where your
plan already lives (a `ROADMAP.md`, a tracker link) and the handoff note points there.
Nothing makes a plan without asking. To see where it stands, ask "where are we in
the plan" or run `/soul-next`: either shows a short summary — what was done lately,
what is in hand now, what comes next and what each item waits on, and a warning when
review follow-ups are piling up.
Each handoff updates the plan and takes finished items out once the log records
them, and the handoff note points at the file. The format:
[operations/plan-format.md](../operations/plan-format.md).

**Declaring a stage.** When the project's situation changes — the first outside
user, a v1.0, or the day you decide the prototype is now the real thing — run
`/soul-stage` and pick a stage (or `/soul-stage <stage>` directly). Then one short
prompt: name anything outside the project that relies on part of it, and say what
would move it to the next stage. It writes a short block into your `CLAUDE.md` saying what may be
broken, what must be kept and which tests are worth keeping, and records the change as one entry. Undeclared
projects are treated as released: nothing is broken without asking you.

**A quick try inside a careful project.** Call a branch or a task a prototype — or
throwaway, try, experiment — in your words or in the branch name (`prototype/new-chart`).
The AI runs it once to see it work and skips the tests, changelog and review until you
merge it; before the merge, or a commit on the main branch, it brings the work up to the
project's stage. This needs a
pre-release or released stage block; for a block written before 4.2.0, re-run
`/soul-stage` on its stage once.

**Where AI working files go.** Plans, drafts, review output, eval results and
scratch go in `.ai/` at the project root — created when first needed and safe to
delete or archive at a milestone. `.soul/` holds the small permanent record; your
code, tests and docs stay where they are. Moving a working file into your docs is
your decision. If an older project has plans or review dumps scattered in the root
or `docs/`, re-running `/soul-init` lists them and offers to move each group —
declining changes nothing and it won't ask again.

**Alongside other plugins.** Soul runs alongside skill plugins such as superpowers.
Where the two disagree on a path — superpowers saves plans to
`docs/superpowers/plans/` — Soul's `.ai/` rule wins, and the AI says it is
overriding the other skill's default rather than doing it silently. Measured once,
on Sonnet, with three sessions per setup: a plan saved with superpowers alone went
to `docs/superpowers/plans/` every time; with Soul added, every plan went to `.ai/plans/`
and named the override (witness SOUL-211). Not yet run: other models, other
plugins, or a path conflict other than plans.

**Handing work to other models (optional).** When a piece of work can be proven
done by a command — tests, a build — type `/soul-workflow build-verify`. Another
model (a smaller Claude, Codex, or a local model through Ollama) does it in its own
copy of the repo; the AI **re-runs the check itself** and records the result, then
has the change reviewed — two reviewers by default — a fresh Claude and Codex when it
is installed — with at most two repair rounds before it comes back to you.
`/soul-workflow review` runs just the reviews on a diff. Who does what lives in a roles table (`/soul-workflow roles`). How to use it, change who does what, and write your own workflows: [docs/workflows.md](workflows.md).
Skip it for design work or anything you can only judge by reading.

**Moving to another computer.** In each project, run `/soul-init` (it tidies the
layout), then `/soul-move`. One round of questions and one summary box later you
have a zip holding what git does not carry — gitignored records, `.ai/`, untracked
files, unpushed branches, uncommitted work, the project's Claude memory. On the new
computer, run `/soul-move receive <zip>`: it checks every file, restores the
project without overwriting anything, rebuilds, and runs one check. Settings that
belong to no project (`~/.claude`, `~/.codex`) move by hand.

**Line endings.** When a Windows git (or Sourcetree) and WSL git share one checkout,
Windows writes files with Windows line endings and WSL then sees every file as
changed. `/soul-init` checks for this and offers a one-time fix as its own commit:
a `.gitattributes` rule so the repo decides, not each machine
(`python3 <soul-system>/tools/eol.py check .` to look yourself).

**Keeping every record in one private place.** A Soul vault is one private git repo
that holds the record of every project, each in its own folder; the project keeps a
`.soul` link into it, so the commands work as before (the next session asks once
to load files from outside the project — approve it). Choose *In a private vault* in
`/soul-init`: it asks which vault — `soul-vault` in your home folder by default (on WSL
with the project on a Windows drive, on that drive), or a folder you name — makes it
there as a git repo if it is not there yet, shows what will move, and moves the record
on your yes. The first vault made becomes the machine's default; a project can link to
any vault, and its link is what says which. Tags you give are written as Obsidian
tags, so the vault reads as an Obsidian vault. A new vault has no remote: add a private
one (`git remote add origin <url>` in the vault) so it is more than one copy on this
disk. To make a vault by hand: `python3 <soul-system>/tools/vault.py init <folder>
--register`. A new computer: clone the vault to the same place, then `/soul-init` in
each project re-links its record; a record kept in a vault other than the default is
found only when you name that vault again. Why and how:
[ADR 0001](adr/0001-soul-vault.md).

## Going deeper

| Want | Read |
|---|---|
| Any command in full | `skills/<name>/SKILL.md` (e.g. [`soul-capture`](../skills/soul-capture/SKILL.md), [`soul-stage`](../skills/soul-stage/SKILL.md), [`soul-distill`](../skills/soul-distill/SKILL.md), [`soul-init`](../skills/soul-init/SKILL.md)) |
| The page the AI actually reads | [`operations/CLAUDE.md`](../operations/CLAUDE.md) |
| Why the system is shaped this way | [`philosophy/the-soul.md`](../philosophy/the-soul.md) |
| In a session | `/soul-help` |

---

**Source:** Built at Soul's owner's ask after the 2.0 ship (witness SOUL-168 session) —
the lifecycle view the README and the book don't carry: who does what, and when.
**Status:** active; the README links here from "More".
