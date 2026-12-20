---
name: soul-next
description: "Refresh the task tracker against the project's record, then present a tiered list of likely next options (now / next / later) and report what Mind upkeep ran or what waits for the user. It surfaces grounded next steps so the AI does not invent direction and the user does not have to ask. Also use when the user asks where the plan stands (\"where are we in the plan?\"): with a plan.md, the reply opens with tools/plan-status.py --summary."
---

# /soul-next: what could we do next?

`<root>` is two levels above this skill's base directory. **Codex:** read
[the host integration](../../operations/codex.md) first.

1. Run `sh <root>/tools/py.sh tools/options.py .` It reads the plan, the open ideas, the open
   record entries, what waits for the owner and the stage. Read nothing else unless an option
   needs it.

2. Answer in this order, short:
   - **The plan block**, if it printed one, as it is, in a code block. The plan is the order of
     work the owner accepted: do not rebuild or repeat it below.
   - **Now**: what waits for the owner, then work in hand.
   - **Next**: what is ripe. The stage in one line (`Stage: <stage> since <date> · next stage
     when: <trigger> — met?`; if it is, point at `/soul-stage`, do not run it). `MIND due` or `HELD FOR A YES` as one line each. Flags as one line:
     what they are, fixed at the next save.
   - **Later**: the ideas worth a look, not the whole list; *"N entries open over 30 days: close or
     keep"*.

   Point at each item's id or file. An idea marked `Raw` gets "not discussed yet; `/soul-discuss`
   first?" when you put it in Now or Next. A plan kept outside Soul is named with its place, not
   fetched.

3. **Recommend one**, with the reason in a sentence, and stop. The owner chooses. Offer only what
   the record holds: an option you made up is worse than a short list.

Bring the session's own task list in line with this if it has gone stale; never copy the record into it.
[details.md](details.md) has the reasons, the `released` stage's line, and a repo inside a lead repo.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
