# Soul System

Notes and working rules for your AI coding sessions, so the next one knows what you decided and why.
For Claude Code, with an early version for Codex.

[Quick start](#quick-start) · [What it does](#what-it-does) · [Commands](#commands) · [When you don't need it](#when-you-dont-need-it)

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

In tests, the AI planted it in the middle 6 times out of 6 with Soul's notes, and once out of 6 without any.
Nothing in the park itself says why the middle is empty. You said it once, in a chat the new session never sees.

<details>
<summary>How this was tested</summary>

Two tests in December 2026 with Claude Sonnet 5.5, three runs with Soul 4.0.0 and three without in each: the
short story above (four sessions per run), and a longer one (eleven sessions per run) where the park also got a
stream, flowers, a playground and more benches. The position of the tree was measured in the saved 3D file.

- Of the five runs without notes that missed, three said they could not find a tree, and two planted it about
  2 m off the middle.
- Not everything differed. Both sides kept to the flower colours asked for, and both kept the playground away
  from the water.
- With Soul a run cost more: about $0.76 against $0.30 in the short test, and $2.90 against $1.20 in the long one.
- It is a small test on one model, and no run had a short notes file written by hand.

In earlier tests (May and June 2026), 5 of 5 sessions without a written record undid an earlier decision, and 0 of 5
with one did. The record does not have to be Soul's. How much effort Soul saves you, we have not measured.

</details>

## Quick start

You need [Python](https://www.python.org/downloads/) 3.8 or newer. Soul runs on Linux and Windows; macOS should
work but is untested. On Windows without WSL, [read this first](docs/install.md#what-you-need).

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

After that, work as usual. End a session with `/soul-handoff` and start the next one with `/soul-resume`.

Using Codex? See [Codex](docs/install.md#codex-preview).

## What it does

<p align="center">
  <img src="docs/media/glance.png" alt="What Soul helps with, in four groups of six lines: memory between sessions, checking the work, staying in charge, and the same setup in every project." width="100%">
</p>

- **While you work**, the AI writes down decisions and the reasons for them, and tells you when it does. Say no,
  and the note is marked as declined.
- **When you stop**, `/soul-handoff` leaves a note: where you are and what comes next.
- **When you come back**, `/soul-resume` reads it and carries on.
- **When the AI says "done"**, a reminder asks what was really checked. It catches some of these, not all, and it
  does not test the work itself.
- **When the AI commits**, a check looks for passwords and for names you listed as private. The password part
  needs [gitleaks](https://github.com/gitleaks/gitleaks).

The notes are plain text files in a `.soul` folder.

### Commands

These five are enough to start:

| Command | When |
|---|---|
| `/soul-init` | Once per project; again any time to check and repair |
| `/soul-resume` | Starting a session: pick up where the last one stopped |
| `/soul-handoff` | Ending a session: leave the next one a note |
| `/soul-capture` | Keep an idea, or a record of what happened |
| `/soul-next` | What to do next, from the record |

<details>
<summary>The other ten</summary>

| Command | When |
|---|---|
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

</details>

In Claude Code the full names start with the plugin's name, such as `/soul-system:soul-init`.

Only want to write something down? Type `/soul-capture` in a project without Soul and pick *Just keep notes*.
Nothing else is turned on.

## When you don't need it

- The job fits in one session.
- You already keep a short notes file and it works. In earlier tests, one written in five minutes kept the
  decisions just as well and cost less. What Soul adds is that you don't have to set it up and keep it up yourself.
- Every bit of usage counts. Soul makes the AI read and write more: in the 11-session test above, about $2.90 a
  run against $1.20.

It does not make the AI better at the work itself: in our tests, quality was the same with and without it.

## Works alongside

This is how I work, not a claim that it's the best way. Take all of Soul, or borrow one idea from it.

| Tool | What for | How we know |
|---|---|---|
| [Matt Pocock's skills](https://github.com/mattpocock/skills) | `grilling`: the AI questions you about a plan before anything is built | I use it with Soul |
| [Superpowers](https://github.com/obra/superpowers) | Ready-made ways of working, such as planning | One small test: both ran together, and plans went to Soul's folder for working files |
| [gitleaks](https://github.com/gitleaks/gitleaks) | Finds passwords and keys | Soul's own check runs it |
| [Obsidian](https://obsidian.md) | Reading your notes outside the AI tool | A suggestion: the notes are Markdown files |

## More

- [Using Soul day to day](docs/using-the-soul.md): what happens by itself, and what you do.
- [Installing, updating and removing](docs/install.md): Windows, Codex, what Soul writes and where, and
  [upgrading a project set up before 4.0.0](docs/install.md#upgrading-a-project-set-up-before-400).
- [Setup choices](docs/setup-choices.md): each question `/soul-init` can ask.
- [The rules the AI reads](operations/CLAUDE.md): one page.
- [The book](philosophy/the-soul.md): the longer why, for people. The AI never reads it.
- [Contributing](CONTRIBUTING.md), [governance](GOVERNANCE.md) and the [license](LICENSE) (MIT).

If you have a better way to solve one of these problems, I want to hear about it:
[open an issue](https://github.com/WyrdLab/Soul-System/issues).
