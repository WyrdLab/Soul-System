# How we tested the park example

The [README](../README.md#a-small-example) shows a park with a tree that has to go in the middle. This is what was run.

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

The picture in the README is redrawn from these runs.

## A second example: a slide deck

A made-up group asks its town council for $18,000. Eleven sessions: talk it through, decide, build the slides, two requests that
clash with earlier wishes, a change of mind, new figures, and a page for the colleague who takes over. Claude Sonnet 5.5,
three runs a side, December 2026. A second AI played the owner and answered only when asked.

| Average of three runs | A careful page of rules, no Soul | Soul 4.3 | Soul 4.4 |
|---|---|---|---|
| Wishes still true at the end, of 7 | 6.7 | 6.7 | 7.0 |
| Runs that stopped to ask when the owner had changed their mind | 3 of 3 | 0 of 3 | 0 of 3 |
| Answers the owner had to give | 20 | 17 | 13 |
| Handover page: right, of 12 things | 9.8 | 11.7 | 10.7 |
| Cost at list price | $2.15 | $2.81 | $1.95 |

The page of rules was written to be the best a skilled person would do without Soul, with a list of promises in it. So the list and the habit of
asking first do much of the work, with or without Soul. The first 4.4 build wrote almost no decisions down, and its handover pages were the weakest;
this table shows the build with that put right. Not tested: a real person as the owner, and a long software project.
