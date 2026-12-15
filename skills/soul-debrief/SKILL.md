---
name: soul-debrief
description: Tell the story of a stretch of work in plain language — one page for someone who knows the project but not its code, with the pictures worth showing, and a short summary in the chat. Takes any period, audience, focus or tone. Use when the user asks for a debrief in their own words, like "give me a debrief of this week", or types /soul-debrief. Never start it unasked.
---

# /soul-debrief — tell the story of the work

`/soul-debrief [what you want]`, in the user's own words: "last week, for the team meeting",
"version 4, for users", "only the sensor work", "short, no page". What they say wins over
anything below. With nothing said: the time since the last debrief (the last seven days when
there is none), for someone who knows the project but not its code. That reader is also the
user after time away.

**Codex:** read [the host integration](../../operations/codex.md) first.

## 1. Find the story

Read what the period left behind: the commits, the record's entries, the plan, the last
debrief in `.soul/debriefs/`, a long run's decisions log (the handoff note names it), and what
is still in this conversation. In a long record, read
the headlines first and then only the entries you chose. Then answer, for yourself:

- What were we trying to do, and why did it matter?
- What came of it? What can someone do now that they could not before? Keep what people can
  already use apart from what is built but not out yet.
- What is still not true, not finished, or not looked at?
- What comes next?

A week can hold thirty entries and two or three things worth telling. You know this project,
so choosing them is your job. A reason nobody recorded is left out or called unknown, never
made up.

## 2. Write it

A title that says the outcome, and two to four sentences that work on their own. Then only
the parts that have something to say: why we did this, what came of it (most important
first, not by date), what is not done yet, what is next. Give each result a heading that
states its point, so a section can become a slide or a paragraph of a post. Usually 400 to
700 words. If it runs long, drop the least important result, never a caveat.

Write it the way you would tell a colleague from another team:

- **Say what happened.** Not that it is important, significant, exciting or a milestone.
- **Plain, whole sentences.** No slogans, no "not X but Y", no groups of three for rhythm, no
  stacked adjectives, no stock phrases ("it is worth noting", "a key step", "robust",
  "seamless", "leverage"). Contractions are fine.
- **Nothing the reader must look up.** No record ids, file names, branches, commit ids or
  test counts. A number needs something to compare it with. A small example beats a
  paragraph of description.
- **Read it once more and ask: would a person say this to a colleague?** If not, rewrite it.

If the user has a writing guide of their own (they name one, or their instructions do), it
wins over this list.

## 3. Check it yourself

Go through every number and every "done", "works", "first" and "nobody has", and find it in
the file or command output it came from. A record entry will do when the output is gone; a
session's closing summary or a helper's report will not. For a comparison, check what it was
compared with. Cut or correct what you cannot
confirm. If the result is something to look at, such as a model or a plot, say whether a
person has opened it. A separate checker runs only when the user asks for one.

## 4. The page

One HTML file that opens by itself, `.soul/debriefs/<date>-<name>.html` (beside the record
when that is at the project root). Skip it when the user says so.

- **Pictures** the work already made, where they help. Look at each one first, and choose a
  typical one, not the best. At most one new one, and only if it is quick: a simple redraw is
  worth it when the original's labels would need explaining. None is fine.
  Shrink them to what the page needs and put them inside the file; a click opens one larger
  in a native `<dialog>`. Each has a caption that says what to notice.
- **Looks:** one column, easy to read on a phone and in print, light and dark. Quoted
  Markdown is shown formatted. Code only when it is the point. No badges or tabs. Something
  interactive only when the user asks.
- **Sources:** one folded list at the end. One line per claim that someone may want to
  trace: the claim in a few words, and the entry, commit or file behind it. A link only where
  it will open for the reader.

## 5. Worth sharing

Choose up to three things from this period that people outside the project would care about;
often it is none. Someone who collects news from many projects cannot judge the work; you
can. Each needs an entry in the witness log typed Result, Milestone or Outside, with its
`MATTERS:` line (`../../operations/witness-log-format.md`). When the work has no such entry,
add one through `/soul-capture witness`, with the picture's path in `FILES:`. Hold back what
is true but not ready to be told, such as a doubt about someone else's data they have not
heard yet, and say so in the chat.

## 6. In the chat

Three to five sentences that tell the story, the link to the page, the worth-sharing picks in
one line so the user can change them, and what needs the user, if anything does. They may
then ask for another shape, such as a version note, talking points, slides or a blog draft:
write it from the page.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
