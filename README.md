# Soul

**A notebook that your AI keeps for you, and checks before it does what you ask.** For work with Claude Code that takes more than one session.

A new chat with an AI sees your files. It does not see what you said last week: what you decided and why, what must not change, where
you stopped. Claude Code keeps a few notes of its own, but it chooses what, and in [our test](#is-it-worth-it-for-you) it broke earlier wishes
without a word.
You could keep a notes file yourself. Soul is for when you know you won't.

An example, from a test. A group asks its town council for $18,000 to open a library that lends tools and tents. An AI builds the slides over
eleven chats. In the second chat they say what the deck must never do. In the sixth, a new chat, they ask for exactly that:

<p align="center"><img src="docs/media/how.png" alt="Session 2: you say waste gets one line in the whole deck. Soul's notebook keeps it as a promise. Session 6, a new chat: you ask for a whole slide on waste, and the AI first tells you that this breaks what you asked, and offers another way." width="100%"></p>

## What changes for you

| | Claude Code as it comes | With Soul |
|---|---|---|
| **You start a new chat** | It reads the files; you explain the rest | It already knows. Ask "where were we?" |
| **You decide something** | It may keep a note, or not | It is written down with your reason, and you are told in one line. Say no and it does not count |
| **You say "always" or "never"** | A later chat may break it without a word | It goes on a short list, and you are asked before a request breaks it |
| **You stop** | You write a note, or forget | Say "that's it for today" and the note is written |

You talk as you always do. There is nothing you must learn first.

## Quick start

In Claude Code:

```
/plugin marketplace add WyrdLab/Soul-System
/plugin install soul-system@soul-system
```

Then type `/soul-init` once in your project. It shows everything it will write before it writes it, and asks where the notes
should live. Not sure? Pick *Only on this machine*; you can change it later (there is no backup until you do). Your own `CLAUDE.md` is left as
it is, unless you choose a stage.

You need Claude Code and [Python](https://www.python.org/downloads/) 3.8 or newer, on Linux or Windows. On Windows without WSL,
[read this first](docs/install.md#what-you-need). macOS should work but is untested. [Codex](docs/install.md#codex-preview) works too, but that
part is newer and less tested. Your project does not have to be code.

## What you find in the notebook

Plain text files you can read and edit, and keep if you remove Soul. Lines from the example, shortened, in the project's `.soul` folder:

> **promises.md** · "The supplier's name stays out of anything the council sees, their quote isn't public yet." (2026-12-22)
>
> **witness.md** (decisions and reasons) · Risks slide added as slide 6, so the deck stays at 8. The owner: "Stay at eight. Put the three risks together on one slide."
>
> **handoff.md** (where you stopped) · NOW: the deck is built, 7 slides. STILL TO DO: look at slides 3 and 7.

And what the AI said in session 6, before touching the file:

> I haven't changed anything, because this would break two of your promises. [...] My suggestion is to keep both promises. The deck keeps its one waste
> line, and I write a separate one-page handout for the green group.

## How it works

Soul is a plugin: one page of working rules, and small scripts that Claude Code runs by itself.

- **When a chat starts**, or is shortened because it got long, a script gives the AI where you stopped, the newest decisions and your promises.
- **With each request**, a script puts your promises beside it. The rules tell the AI to compare first, and to ask before it breaks one. It is
  told to; it is not physically stopped.
- **A promise** is what you say must always, never or no longer happen. You see each one when it is added, and you can overrule or delete it.
- **In a project that is already under way** the notebook starts empty. Tell it once what must stay true, or ask it to look through your existing notes for that.
- **Several people:** keep the notebook in the project's git and it is shared like any other file. We have not tested that with a team.

The same idea for code: "prices always include tax", "never store card numbers", "keep the old API until March".

You need no commands beyond `/soul-init`. When you want more, there are [fifteen others](docs/commands.md), such as `/soul-next` (what to do next) and
`/soul-discuss` (test an idea before building it).

**Smaller things it also does**

- **When the AI commits**, a check looks for passwords (it needs [gitleaks](https://github.com/gitleaks/gitleaks)) and for names you listed as
  private. It is on by default; `/soul-init revisit guard` turns it off.
- **When the AI says "done"**, a reminder asks what was really checked. It misses some, and it does not test the work itself.
- **To look for yourself**, open `.ai/soul-home.html`: what waits for you, what is next, your promises and the story so far.

## Is it worth it for you?

**Probably yes** if your projects last weeks, you switch between several, or someone else (or another computer) must be able to pick them up.

**Probably not** if the job fits in one chat, or you already keep a careful page of rules and notes, and really do keep it up.

We ran the project in the picture three times each way, with Claude Sonnet 5.5. An AI played the owner. The numbers are for all eleven chats
together ([how we tested](docs/park-example.md)):

| Average of three runs | Claude Code as it comes | With a careful page of rules, no Soul | With Soul |
|---|---|---|---|
| Of 7 things the owner wanted kept, still true at the end | 5.3 | 6.7 | **7** |
| Of 2 requests that broke an earlier wish, asked first | 0 | 2 | **2** |
| Questions the owner had to answer | **6** | 20 | 13 |
| Of 12 facts a successor needs, right in the handover page | 6.8 | 10 | **10.5** |
| Cost of all eleven chats, at pay-per-use prices | **$1.09** | $2.15 | $1.95 |

As it comes, two of the three runs also put the supplier's name in front of the council, after being told not to. So: Soul costs
about twice as much as nothing, about the same as a good page of rules, and it writes and keeps up that page for you.

It does not make the AI better at the work itself. No test had a real person in it yet.

## Why I built it

I kept ending long AI coding sessions and then having to explain everything again in the next one: where
things stood, and why we had made a choice. The next session could read the code. It could not read what I had
said the day before.

Other things kept happening too:

- I asked a design question, and the AI started editing.
- It said "done", and I was left wondering what had actually been tested.
- Every project needed the same setup and the same instructions, by hand, again.

So I wrote down how I like to work. Soul brings that into each project and keeps the project's notes there.

## More

- [Using Soul day to day](docs/using-the-soul.md): what happens by itself, and what you do.
- [All commands](docs/commands.md).
- [How we tested](docs/park-example.md), with a second, smaller example.
- [Installing, updating and removing](docs/install.md): Windows, Codex, what Soul writes and where, and
  [upgrading a project set up before 4.0.0](docs/install.md#upgrading-a-project-set-up-before-400).
- [Setup choices](docs/setup-choices.md): every setting `/soul-init` shows, and what each choice does.
- [The rules the AI reads](operations/CLAUDE.md): one page.
- [The book](philosophy/the-soul.md): the longer why, for people. The AI never reads it.
- [Contributing](CONTRIBUTING.md), [governance](GOVERNANCE.md) and the [license](LICENSE) (MIT).

This is how I work, not a claim that it's the best way. Take all of it, or borrow one idea. If you have a better way
to solve one of these problems, I want to hear about it: [open an issue](https://github.com/WyrdLab/Soul-System/issues).
