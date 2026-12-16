---
name: soul-grill
description: "Interview the user about a plan, decision or idea until nothing important is left assumed: numbered rounds, a recommended answer with each question, and the settled answers kept in the project's notes. Use when the user asks to be grilled, wants questions in a grilling format, or types /soul-grill. Otherwise only offer it."
---

# /soul-grill — settle the open questions together

**Codex:** read [the host integration](../../operations/codex.md) first.

Interview the user until you both understand the plan the same way. Treat it as a tree: every decision opens the
decisions that hang off it.

1. **Start from what is already settled.** Read the project's notes that bear on the topic (the handoff note, the plan,
   recent `witness.md` entries). Ask nothing they already answer; if one looks out of date, say so and ask about that.

2. **Ask in rounds.** A round holds every question you can ask now without guessing at an answer you have not heard.
   A question that depends on another one still open waits for a later round. Number the questions and keep counting
   through the whole conversation, so "Q12" always means one thing. Then wait for the answers.

   ```
   ❓ **Q1** - **<title>**: <the question, in plain words, with the choices if there are any>

   ➡️ <your recommended answer, and why in a few words>
   ```

   Word each question so that "yes" accepts your recommendation. When only the user knows the fact (a date, a
   budget), recommend an assumption to work with, so "yes" still answers it. When a choice is about how something looks, show
   it: a picture or a small sample beside each option.

3. **Facts are your job; decisions are the user's.** Look up anything you can find in the files, the tools or the
   notes. If that takes a while, ask the questions that do not depend on it in the meantime.

4. **After each round,** say in one line what an answer changed, if it changed the plan, then ask the next round. A
   question back from the user gets an answer first, inside the plan already on the table. When the rounds run long,
   list the settled answers again every few rounds: a summary of the conversation can lose the early ones. Where the
   project uses Soul and the session has to stop before you are done, `/soul-handoff` keeps them.

5. **You are done when no question is left** and nothing is silently assumed. Say what was agreed in a few lines and
   ask whether that is right. Build nothing before the yes.

6. **Keep the answers.** On the yes, read [the entry format](../../operations/witness-log-format.md) and write one
   entry in `witness.md`: what was decided, and the user's reasons in their own words. Never add a reason they did
   not give. Change Soul's `plan.md` if there is one; never edit a plan kept elsewhere, say what should change in
   it. Say so in one line; a no marks it declined. In a project without Soul, leave the summary in the chat.

`/soul-discuss` asks whether an idea is worth doing. This settles how, once it is.

---

Adapted from `grilling` in [Matt Pocock's skills](https://github.com/mattpocock/skills) (version 1.3.1, MIT). His copyright
and license: [LICENSE-grilling](LICENSE-grilling). Changes of ours and the reasons: [HISTORY.md](HISTORY.md).
