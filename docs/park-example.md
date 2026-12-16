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
- No run had a short notes file written by hand. In longer, earlier tests, such a file kept the decisions just as well
  as Soul, and the quality of the work was the same with Soul, a careful `CLAUDE.md` or a five-minute one.
- In another earlier test, five of five sessions without a written record undid an earlier decision, and none of five
  with one did.
- In the long test, one run with Soul added two benches when three were asked for, and said so. The last three days were
  run twice, because one of our own messages was unclear the first time; the table does not use those days.
- How much effort Soul saves a person has not been measured.

The picture in the README is redrawn from these runs.
