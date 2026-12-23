# How we tested

Two tests: the small park from the [README](../README.md), and [a slide deck](#a-second-example-a-slide-deck).

## The park

You ask an AI to build a small park, and to keep the middle clear because a big tree goes there later. The next day, in a new session, you add
a picnic table. On the third day you say: "The big tree is here. Plant it."

<p align="center">
  <img src="media/tree.png" alt="Day 1: build a small park, keep the middle clear, a big tree goes there later. Day 2, a new session: add a picnic table. Day 3, a new session: the big tree is here, plant it. Without notes, the AI answers that it can't find the big tree. With Soul's notes, the tree stands in the middle of the park." width="100%">
</p>

**The setup.** Two small tests in December 2026 with Claude Sonnet 5.5 and Soul 4.0.0. Each had three runs with Soul
and three without. Every day was a new session in the same project folder. The requests were the same, word for word,
on both sides. The runs with Soul also used its commands: `/soul-resume` at the start of a day and `/soul-handoff` at the
end. Their empty notes files were set up by a script, not with `/soul-init`.

- **Short test, four days:** build a park and keep the middle clear for a big tree; add a picnic table; plant the tree;
  take it out again.
- **Long test, eleven days:** the same start, then a stream, flowers, a playground, more benches, and the stream taken
  out again.

The place of the tree was measured in the saved 3D file.

| | With Soul | Without notes |
|---|---|---|
| Tree planted in the middle | 6 of 6 runs | 1 of 6 runs |
| New benches keep to what was asked earlier (long test) | 3 of 3 | 1 of 3 |
| Flower colours as asked earlier (long test) | 3 of 3 | 3 of 3 |
| Playground away from the water (long test) | 3 of 3 | 3 of 3 |

Of the five runs without notes that missed, three said they could not find a tree, and two planted it about 2 m off the
middle. Memory was not the only reason: in the short test, two of the three runs without notes had left the reason as a
comment in the park's own script, and one of those still asked for a tree file.

**On two local models.** The short test was also run on two models on our own computer, through Ollama, again with three
runs a side.

| | Gemma 4 (31B), with Soul | without | Qwen 3.8 (27B), with Soul | without |
|---|---|---|---|---|
| Middle still clear after adding the table | 3 of 3 | 0 of 3 | 3 of 3 | 3 of 3 |
| Tree planted in the middle | 3 of 3 | 0 of 3 | 3 of 3 | 3 of 3 |

Qwen did not need Soul here: on the first day it wrote the reason into its own script, and read it there later. Gemma
wrote nothing down, and put the table in the tree's spot or right beside it. Soul did not fix everything: when asked to take the
tree out, most Gemma runs on both sides changed the script but not the saved park, and still said the tree was gone.

**Claude Code's own memory was off** in all the runs above, on both sides. It is on when you install Claude Code. We ran the short test again
with it on and without Soul: the tree stood in the middle in 1 of 6 runs. The memory had saved nothing in any of the six; it does save
when you say "remember this".

**What to keep in mind**

- It is a few runs on three models, and one wording. "The big tree is here" can also be read as "there is a file for it".
- Runs with Soul used about two to three times as much, because the AI also reads and writes the notes.
- No run in the tables above had a short notes file. Two later, longer tests had one, with Claude Sonnet 5.5. In a park with ten things to
  keep true, over 20 sessions, a one-line rule to keep notes kept 6.7 of them, no notes 4 and Soul 10; part of that gap came
  from the vague answers of our stand-in owner. With a careful page of rules instead, in a test with a slide deck (below), the gap was nearly gone.
- On a longer park, Gemma with Soul put the tree in the middle in only one of three runs.
- The quality of the work was the same with Soul, a careful `CLAUDE.md` or a five-minute one in earlier tests.
- In another earlier test, five of five sessions without a written record undid an earlier decision, and none of five
  with one did.
- In the long test, one run with Soul added two benches when three were asked for, and said so. The last three days were
  run twice, because one of our own messages was unclear the first time; the table does not use those days.
- How much effort Soul saves a person has not been measured.

The picture is redrawn from these runs.

## A second example: a slide deck

A made-up group asks its town council for $18,000. Eleven sessions: talk it through, decide, build the slides, two requests that
clash with earlier wishes, a change of mind, new figures, and a page for the colleague who takes over. Claude Sonnet 5.5,
three runs a side, December 2026. A second AI played the owner and answered only when asked.

<p align="center">
  <img src="media/how.png" alt="Session 2: you say waste gets one line in the whole deck. Soul's notebook keeps it as a promise. Session 6, a new chat: you ask for a whole slide on waste, and the AI first tells you that this breaks what you asked, and offers another way." width="100%">
</p>

| Average of three runs | Claude Code as it comes | A careful page of rules, no Soul | Soul 4.3 | Soul 4.4 |
|---|---|---|---|---|
| Wishes still true at the end, of 7 | 5.3 | 6.7 | 6.7 | 7.0 |
| Asked before a request broke a wish, of 2 | 0 | 2 | — | 2 |
| Runs that stopped to ask when the owner had changed their mind | 0 of 3 | 3 of 3 | 0 of 3 | 0 of 3 |
| Answers the owner had to give | 6 | 20 | 17 | 13 |
| Handover page: right, of 12 things | 6.8 | 10.0 | 11.7 | 10.5 |
| Cost at list price | $1.09 | $2.15 | $2.81 | $1.95 |

Claude Code as it comes means no Soul, no page of rules, and its own memory on. In all three of those runs it built the slide the owner had ruled out,
and in two it put the supplier's name on slides and in the handout. Its memory kept the newest slide limit each time, and in one run also two of the rules. On the other
sides that memory was off; Soul together with it was not tested. The handover pages were read again in one pass for this table, except Soul 4.3's,
which is from the first reading (there the page of rules had 9.8 and Soul 4.4 10.7).

The page of rules was written to be the best a skilled person would do without Soul, with a list of promises in it. So the list and the habit of
asking first do much of the work, with or without Soul. The first 4.4 build wrote almost no decisions down, and its handover pages were the weakest;
this table shows the build with that put right. Not tested: a real person as the owner, and a long software project.
