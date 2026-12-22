# Soul System

Notes and working rules for your AI coding sessions, so the next one knows what you decided and why.
It adds to the AI tool you already use; it doesn't replace it.

[Quick start](#quick-start) · [What it does](#what-it-does) · [Requirements](#requirements) · [Commands](#commands) · [When you don't need it](#when-you-dont-need-it)

## Why I built it

I kept ending long AI coding sessions and then having to explain everything again in the next one: where
things stood, and why we had made a choice. The next session could read the code. It could not read what I had
said the day before.

Other things kept happening too:

- I asked a design question, and the AI started editing.
- It said "done", and I was left wondering what had actually been tested.
- Every project needed the same setup and the same instructions, by hand, again.

So I wrote down how I like to work. Soul brings that into each project and keeps the project's notes there.

## A small example

You ask an AI to build a small park, and to keep the middle clear because a big tree goes there later. The next
day, in a new session, you add a picnic table. On the third day you say: "The big tree is here. Plant it."

<p align="center">
  <img src="docs/media/tree.png" alt="Day 1: build a small park, keep the middle clear, a big tree goes there later. Day 2, a new session: add a picnic table. Day 3, a new session: the big tree is here, plant it. Without notes, the AI answers that it can't find the big tree. With Soul's notes, the tree stands in the middle of the park." width="100%">
</p>

The reason the middle is empty is often written nowhere. You said it once, in a chat the new session never sees. With
Soul's notes, the AI put the tree in the middle in every run of this test. Without notes, it usually didn't.
([How we tested this](docs/park-example.md))

## Requirements

- **An AI coding tool.** Soul is made for Claude Code. [Codex](docs/install.md#codex-preview) works too, but that part is
  newer and less tested. The rules and notes are plain files, so other tools may be able to use them; we haven't
  tried.
- **[Python](https://www.python.org/downloads/) 3.8 or newer**, on Linux or Windows. macOS should work but is untested.
  On Windows without WSL, [read this first](docs/install.md#what-you-need).
- **Optional: [gitleaks](https://github.com/gitleaks/gitleaks)**, for the check that keeps passwords out of commits.

## Quick start

In Claude Code:

```
/plugin marketplace add WyrdLab/Soul-System
/plugin install soul-system@soul-system
```

Then, in your project:

```
/soul-init
```

It shows the whole setup before it writes anything, and asks one question: where your notes should live. They
can go in the project's git, in a private repo of yours, or stay only on your computer.

After that, work as usual. Each session starts knowing where the last one stopped. Say "that's it for today" when
you finish, and Soul leaves a note for the next one.

## What it does

<p align="center">
  <img src="docs/media/glance.png" alt="What Soul helps with, in four groups of six lines: memory between sessions, checking the work, staying in charge, and the same setup in every project." width="100%">
</p>

- **While you work**, the AI writes down decisions and the reasons for them, and tells you when it does. Say no,
  and the note is marked as declined.
- **When you say something must stay true** ("keep the middle clear, a big tree goes there later"), Soul writes it on
  a short list of promises and shows the AI that list with every request. A request that would break one gets a
  question first.
- **When you stop**, say so, or type `/soul-handoff`: it leaves a note with where you are and what comes next.
- **When you come back**, the AI already has that note. Ask "where were we?".
- **When you want to see for yourself**, open `.ai/soul-home.html`: what waits for you, what is next, your promises and
  the story so far. Soul remakes the page at every handoff.
- **When the AI says "done"**, a reminder asks what was really checked. It misses some, and it does not test the
  work itself.
- **When the AI commits**, a check looks for passwords and for names you listed as private.

The notes are plain text files in a `.soul` folder.

### Commands

These five are enough to start:

| Command | When |
|---|---|
| `/soul-init` | Once per project; again any time to see the settings, or to repair |
| `/soul-resume` | Where were we? (a new session already knows; this asks it to tell you) |
| `/soul-handoff` | Ending a session: leave the next one a note |
| `/soul-capture` | Keep an idea, or a record of what happened |
| `/soul-next` | What to do next, from the record |

<p align="center">
  <img src="docs/media/session-loop.svg" alt="The session loop: /soul-resume, /soul-next, the work (capture, discuss, grill, build), /soul-handoff, and back; the work and the handoff write to the record (witness, ideas, plan); your other tools and skills plug into the work." width="70%">
</p>

<details>
<summary>The other eleven</summary>

| Command | When |
|---|---|
| `/soul-discuss` | Test an idea against rivals and objections before building it |
| `/soul-grill` | Let the AI question you about a plan until nothing is left open |
| `/soul-explain` | Explain where things stand, without deciding anything |
| `/soul-restate` | Turn a rough or rambling message into a clear version of what you meant; if it asks for work, wait for your yes |
| `/soul-debrief` | Tell the story of a stretch of work in plain language: one page with pictures, for a team update or after time away |
| `/soul-distill` | Compress a grown record into `mind.md` |
| `/soul-stage` | Declare prototype, pre-release or released |
| `/soul-prompt` | Turn a rough prompt into a clear one |
| `/soul-workflow` | Have other models (Claude, Codex, a local model) build or review; checks and judgment stay here — [how to use it](docs/workflows.md) |
| `/soul-move` | Move a project to another computer |
| `/soul-help` | A short tour |

</details>

In Claude Code the full names start with the plugin's name, such as `/soul-system:soul-init`.

Only want to write something down? Type `/soul-capture` in a project without Soul and pick *Just keep notes*.
Nothing else is turned on.

## When you don't need it

- The job fits in one session.
- You already keep a careful page of rules and notes, and it works. In our newest test, a good one kept what was asked
  about as well as Soul did. It asked more questions, and stopped to check when the owner had simply changed their mind.
- You are short on usage. Soul makes the AI read and write more.

It does not make the AI better at the work itself.

## More

- [Using Soul day to day](docs/using-the-soul.md): what happens by itself, and what you do.
- [Installing, updating and removing](docs/install.md): Windows, Codex, what Soul writes and where, and
  [upgrading a project set up before 4.0.0](docs/install.md#upgrading-a-project-set-up-before-400).
- [Setup choices](docs/setup-choices.md): each question `/soul-init` can ask.
- [The rules the AI reads](operations/CLAUDE.md): one page.
- [The book](philosophy/the-soul.md): the longer why, for people. The AI never reads it.
- [Contributing](CONTRIBUTING.md), [governance](GOVERNANCE.md) and the [license](LICENSE) (MIT).

This is how I work, not a claim that it's the best way. Take all of it, or borrow one idea. If you have a better way
to solve one of these problems, I want to hear about it: [open an issue](https://github.com/WyrdLab/Soul-System/issues).
