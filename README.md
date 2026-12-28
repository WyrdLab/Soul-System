# Soul System

<!-- Soul's owner on this page: it is for people. It opens with the problem and the tree; no tool named in the opening,
no counts or prices, no list of other people's tools (2026-12-16). A rewrite of 2026-12-22 that broke these was taken
back: "really ruined it" (2026-12-23). Numbers go in docs/park-example.md. Show the owner any rewrite first. -->

Soul keeps notes on your project while you work with an AI, so you don't have to explain it all again tomorrow. It also
gets the AI to talk an idea through before building it, and to tell you what it really tested.

## Why I built it

Every new AI session meant explaining the project again: where we were, and why we'd picked one thing over another. The
AI could read the code, but it had no idea what I'd told it the day before.

A few other things kept bugging me:

- I'd ask a question about the design, and it would start editing files.
- It would say "done", and I couldn't tell what it had tested.
- I had to set up every project by hand, with the same instructions.

So I wrote down how I like to work and turned it into a plugin.

## A small example

You're building a small park with an AI. On day one you ask it to keep the middle clear, because a big tree is going
there. On day two, in a new session, you add a picnic table. On day three you say: "The big tree is here. Plant it."

<p align="center">
  <img src="docs/media/tree.png" alt="Day 1: build a small park, keep the middle clear, a big tree goes there later. Day 2, a new session: add a picnic table. Day 3, a new session: the big tree is here, plant it. Without notes, the AI answers that it can't find the big tree. With Soul's notes, the tree stands in the middle of the park." width="100%">
</p>

That third session never saw what you said on day one. With Soul's notes, the tree ended up in the middle almost every
time we tried it. Without them, it usually didn't. ([How we tested](docs/park-example.md))

Watch it: [the 30-second intro](https://www.youtube.com/watch?v=I25uk-HMZoM) or [the park story as a short
film](https://www.youtube.com/watch?v=Uf7fAXBFd2Q) (2 minutes). Or download [the
slides](https://github.com/WyrdLab/Soul-System/releases/download/v4.5.0/soul-system-deck.pptx) (PowerPoint).

## Quick start

You need Claude Code and [Python](https://www.python.org/downloads/) 3.8 or newer, on Linux or Windows
([read this first](docs/install.md#what-you-need) if you're on Windows without WSL). It should work on a Mac, but nobody
has tested that. It also works in [Codex](docs/install.md#codex-preview), with less testing behind it.

In Claude Code:

```
/plugin marketplace add WyrdLab/Soul-System
/plugin install soul-system@soul-system
```

Then, in your project:

```
/soul-init
```

You get one screen with all the settings. The only one you have to answer is where to keep the notes: in the project's
git, in a private repo, or just on your computer. Nothing is written until you save.

Then work the way you normally do. When you're finished, say "that's it for today". The next session picks up from there.

## What it does

<p align="center">
  <img src="docs/media/glance.png" alt="What Soul helps with, in four groups of six lines: memory between sessions, checking the work, staying in charge, and the same setup in every project." width="100%">
</p>

Most of this happens by itself:

- It writes down what you decide and why, and tells you each time. If you don't want it, say no.
- Tell it something must always or never happen and it goes on a list. The AI is told to check with you before it breaks
  one.
- When the AI says it's done, a reminder asks what it checked. It misses some, and it won't run the tests for you.
- When the AI commits, a check looks for names you've marked private, and for passwords if you have
  [gitleaks](https://github.com/gitleaks/gitleaks).

The notes are plain text files in a `.soul` folder. You can read and edit them, and they stay if you remove Soul.

### Commands

`/soul-init` is the only one you need. These are good ones to try next:

| Command | What it does |
|---|---|
| `/soul-discuss` | Argues with your idea before you build it, and looks at what else is out there |
| `/soul-grill` | Asks you questions about a plan until nothing is left open. I use this one a lot |
| `/soul-next` | Shows what you could work on next |
| `/soul-capture` | Saves an idea, or something that happened |

There are [eleven more](docs/commands.md).

<p align="center">
  <img src="docs/media/session-loop.svg" alt="The session loop: a new session starts knowing where you stopped, then /soul-next, the work (capture, discuss, grill, build), /soul-handoff, and back; the work and the handoff write to the record (decisions, promises); your other tools and skills plug into the work." width="70%">
</p>

## When you don't need it

- The job fits in one session.
- You already keep good notes and rules, and keep them up to date. That did nearly as well in our tests.
- You're watching your usage. Soul makes the AI read and write more.

It won't make the AI any better at the work itself.

## More

- [Using Soul day to day](docs/using-the-soul.md)
- [Installing, updating and removing](docs/install.md), and [upgrading a project from before 4.0.0](docs/install.md#upgrading-a-project-set-up-before-400)
- [All the settings](docs/setup-choices.md)
- [The rules the AI reads](operations/CLAUDE.md), one page
- [The book](philosophy/the-soul.md), if you want the long version of why
- [Contributing](CONTRIBUTING.md), [governance](GOVERNANCE.md) and the [license](LICENSE) (MIT)

This is how I work, and it may not suit you. Take the parts you like. If you've found a better way to do any of it,
[tell me](https://github.com/WyrdLab/Soul-System/issues).
