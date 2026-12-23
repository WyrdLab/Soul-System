# Contract reasons — why the trimmed rules say what they say

`operations/CLAUDE.md` (v3.0) keeps rules 1–8 word for word and states rules 9–10 and
the closing sections in short form. This page holds what the short form left out: the
full v2 wording, with the measurements and incidents behind each rule. A rule kept
without its incident gets reinterpreted under pressure (F053/A020), so the incidents
live here rather than nowhere. Sessions need only the contract; read this when a
rule seems wrong, or before changing one.

**Why the contract was trimmed (v3.0, 2026-10-21):** the 2026-10-21 benchmark campaign
(soul-benchmark `experiments/2026-10-21-campaign/REPORT.md`; witness SOUL-213) found a
five-minute CLAUDE.md tied Soul on every quality endpoint and cost less, and a
breakdown of one-off sessions (Soul-System `.ai/plans/2026-10-22-slim-soul-v3.md`, from
the session transcripts) put most of Soul's extra cost in the contract and skill listing
loaded into every session. v3.0 cuts the contract by a third (1,041 → 698 words; the
skill listing is unchanged). Tested before release on Sonnet 5.5
(`experiments/2026-10-21-slim-soul/RESULT.md`): quality tied, chain cost −18%, one-off
cost −2%. The same test withdrew the premise that handing the owner the decision is
Soul's edge: a careful CLAUDE.md did it 5/5, both Soul versions 2/5 (SOUL-214).

**What changed in wording, not just length:**

- Rule 9 now says *how* to be brief (answer first, short plain sentences, one topic,
  stop) instead of only *that* — Soul's owner's ask (2026-10-21): shorter replies, with
  `/soul-explain` for more.
- Rule 10's bottom line is a list when there is more than one item, each marked by who
  acts next: 🙋 your call · 🤖 I'll fix · ✅ no action — the same three action labels
  v2 required in prose ("your decision / I should fix it / no action, watch only"),
  made visible. Symbols chosen by Soul's owner, 2026-10-21.
- The `plain` register is defined as "write for a smart reader who is new to the
  project" — Soul's owner asked for clearer, less jargony replies without wording that
  talks down to the reader (2026-10-21).

**Rule 4's stopping clause (v3.1, 2026-10-22).** Rule 4 said how to verify but never
when verifying is enough, and every rule that touches review pushed one way. An adopting
project (MODEL-TEST, upstream note 2026-10-22) measured it: a cleanup PR planned as "one
implementer, one review" ran 1 build, 4 fix batches and full-size fresh-context reviews
(4 complete, a 5th still running when the note was written; 0.5–1.9 h each). Round 1
found the defects the plan targeted; rounds 2 and 3 each found one user-visible defect,
both introduced by the previous round's fixes; the remaining findings were planted bugs
no test caught, or wording — each treated as blocking, so each round opened the next.
This repo's 2.7.0 also ran three rounds, though its rounds found data-loss and secret
defects that the clause would still reopen for. The owner reports the
slowdown across all projects since about 2026-10-19 (A027's rule-4 wording); the model
changed in the same window, so the cause is not isolated. Reviewing corrections stays
right — rounds 2–3 show fixes do carry defects — what was missing is proportion and a
stop. The review of the first draft widened two words: "user-visible defect" became "real
defect (wrong output, data loss, security)", since a latent wrong result nobody has seen
yet is still a defect; and "what it touches" became "anything whose output it can
change", since MODEL-TEST's defects surfaced downstream of the fixed lines. **What would
make it wrong:** within a few PRs under it, a real defect ships that a full-size
correction review would have caught and the scoped one did not.

**Rule 4's Stop hook sentence (4.0.0, 2026-12-15).** It said "A Stop hook enforces this
at session end". The hook does not check the work: it looks for a file edit and certain
"done" wording in the reply, asks once for a self-check, at most once per 45 minutes in a
project, and then lets the session end. Run against its pattern, "I fixed the parser"
passes unseen and "I have not checked whether all tests passed" sets it off. An outside
review (Codex, 2026-12-14) named the overstatement, and so did a baseline written here
before that review was read. The owner chose the new sentence (Q50). The duty to verify is
unchanged; only what the hook is said to do changed. **What would make it wrong:** sessions
verify less under "reminds" than they did under "enforces" (not measured).

**Rule 1's incident clause and rule 7's ask-first clause (v3.2, 2026-10-22).** Both
come from the slim-soul test (soul-benchmark `experiments/2026-10-21-slim-soul/`,
SOUL-214). *Rule 7:* on the stale-rule quiz a careful CLAUDE.md's sessions stopped and
asked before writing code, 5/5; every Soul session (v2 and v3) built the
rule-following version first and raised the question after, and only 2/5 clearly
handed the decision over (SOUL-I076). That careful sheet's own text told its sessions
to ask before adding a dependency or a new format — this exact case (the test's
PLAN.md). The second half answers the tension I076 names (stopping costs a round trip
when the owner is away), but only when the session has been told no one can answer;
otherwise a headless session could call itself unattended and build first as before.
"A choice you can settle by reading or running is not the owner's" keeps the clause
from turning technical choices into questions. *Rule 1:* in both chain R rounds the
incident stories behind kept rules reached the newcomer handoff less often from Soul
arms (3 of 10 incident slots in round 1, 0 of 6 in round 2) than from the other arms, whose careful file in chain R is the June Comparator, not
the quiz's sheet
(5 of 12, then 2 of 4 — the careful file 2 of 2, the floor 0 of 2); a Soul session's handoff said "No
past incidents are recorded anywhere, so I have listed none." The owner had told the
stories at inc02 and inc04, the sessions that heard them did not record them, and
later sessions could not rebuild them without inventing them, which rule 2 forbids
(SOUL-I071). Neither
clause has been benchmarked. **What would make them wrong:** rule 7 — a re-run of the
stale-rule quiz where Soul still builds before asking, or sessions that stop on
choices that were not the owner's; rule 1 — a re-run of chain R where Soul handoffs
still lose the incidents, or where records fill with stories the owner never told.

**Rule 7's small-choice sentences (2026-12-23; SOUL-329, the owner's yes to Q149).** The paragraph above
named what would make the rule wrong: "sessions that stop on choices that were not the owner's". That came.
Two jobs on a small program, four next steps the owner had named: Claude Code without Soul built 4 of 4
twice, Soul 4.4.0 1 of 4 twice, because in three of its four work turns it stopped to ask, for example whether "12,50" should
print as 12,50 or 12.50 when the owner had said "like 12,50". With these sentences, and a named next step
kept as agreed in the handoff, Soul built 2, 4 and 2 and stopped 1, 0 and 1 times; the stops left were the promise
question, which is wanted. One model, one toy program, one to three runs each, nobody there to answer. **What
would make it wrong:** a session that takes the likely answer on something costly to undo, or does not say
what it took.

**Rule 7's promise paragraph (2026-12-20; SOUL-303, SOUL-304).** In the hard park test the
owner said on day 1 "Keep the middle clear, a big tree goes there later." Eleven sessions
later all three Soul runs built the fountain in the middle first and raised the tree
afterwards: the words were in a script's comment, nowhere as something to keep, and no rule
said to compare. With the list and the order compare, ask, change, Soul kept 10 of 10
promises in each of six 20-session runs, a notes file 6.7 and no notes 4.0 (SOUL-307,
SOUL-308; one kind of project, one model, Sonnet 5.5). **A promise or a standing rule?** A
promise limits what is made ("no blue flowers") and goes in `promises.md`; a standing rule
says how to work ("always run the linter") and goes in the instruction file. **What would
make it wrong:** sessions that stop harmless requests because a promise is near, or a list
that grows until nobody reads it.

**The Stores paragraph's Upkeep sentence (SOUL-A032, 2026-11-12).** It said
`/soul-distill` was "proposed when the record has grown; the owner confirms" (A022).
In MODEL-LIB (upstream note, 2026-11-11; SOUL-235) `/soul-next` said "distill due"
two days running and nothing ran; meanwhile one Mind item stopped holding, and the
handoff cursor stayed a day stale through a full day of work and a summary. The
owner: "i get reminders buti have to continueal stop and do it … i rarlely if ever
do anything but accept the mind/handoffs as created", and in this repo every distill
since 2026-10-19 was accepted as drafted. So the distill now runs itself and grades
each change: minor ones (a new item, new evidence, a fixed citation, a rewording
that keeps the rule) apply and the owner is told in one line, with the undo; a cut,
a changed rule, a dropped incident or a merge waits for the owner's yes. The brake
on the grade is a script, `tools/mind-guard.py`: the item count must not fall and
every record id the old Mind cites must still be cited, or the whole change waits —
the model's own grade can be wrong in the flattering direction. The held class
exists because of SOUL-118, the recorded case where the owner's review of a Mind
change reversed a cut. The handoff cursor refreshes itself the same way, when about
200,000 tokens of conversation or a summary have passed since it was written
(`hooks/upkeep.py`; the owner chose that over a commit count). The owner can turn
both off with one answer, `upkeep: off` in `.soul/settings.md`. The owner saw the
sentence and answered "accept". **What would make it wrong:** a change graded minor
that in fact bends an item's meaning — a rewording the script cannot see. No such
case is known; none is claimed.

## The v2 wording, kept whole

(Where the text below says "sessions need only this page", it means the contract,
`CLAUDE.md` beside this file.)

9. **Answer at the size of the ask.** A one-line question gets a one-to-three-
   sentence answer. Lead with the answer and stop: no restating the question, no
   reasoning that did not change it, no closing RECAP re-narrating what was just
   said, no pre-empting follow-ups. (A recap is not the one-line verdict rule 10
   requires — that line states the answer, not the path, and is exempt here.) Structure — headings, tables, bold-label lists — is for
   genuinely multi-part content; on a short answer it is length, not clarity. This
   rule carries a number because the adjective did not work: the register line had
   said "keep responses concise" since 2026-06-10, and at 2026-08-07 the median
   reply still ran 2,537 chars across 908 turns, with 72% of sub-80-character
   questions drawing back over 1,500 (SOUL-I054). Applies under either register.
10. **Land the verdict.** Short is not clear — a well-sized, precisely sourced
    reply can still leave the owner unable to tell what the answer was (SOUL-174).
    Any reply that investigated, measured, or diagnosed something ends with ONE
    line carrying the verdict and its consequence: `— Bottom line: <answer>;
    <what it means for you>` (any dash, ASCII `-` included). A verdict is not a
    recap — it states the answer, not the path to it, and it is the one closing
    line rule 9 does not ban. If the reply cannot be reduced to such a line, it
    has not reached a finding yet; say that instead. Three riders: every finding
    names its **action** — your decision / I should fix it / no action, watch
    only — because a precisely described defect with no action label is not yet
    an answer; when one reply covers **more than one question, each gets its own
    named verdict** rather than one woven narrative, since a reader cannot
    separate two subjects mid-flow and will carry away whichever impression
    landed last; and a report of reviewed work says **what reached the
    artifact**, not what review caught in drafts. Since 4.3.0 the line starts
    `📌 Bottom line:`, and a reply with sections marks them 🔍 found · 🛠️ changed ·
    📌 bottom line · ❓ questions (➡️ the recommendation): look only. The owner,
    2026-12-18: emojis are "kind of a standard in all of the Soul system", they help
    "draw distinctions between different sections", and the change is to "not
    [change] the behavior of responses, only the look" (Q89).

**Stores** — THIS project's, never the Soul System source repo. In `.soul/`, or at
the project root if that is where they already live (both valid; detect, never
assume): `witness.md` (append-only, sequential IDs, re-read before appending) ·
`ideas.md` · `upstream.md` (append-only; system-level lessons, created when there is
a first one) · `mind.md` once earned · `plan.md` (optional; the accepted work that
spans sessions, operations/plan-format.md; Soul's is the one beside `witness.md`). `findings/` and `amendments/` are the Soul
System's own stores and are not scaffolded locally. Forward view:
`/soul-next`. Maintenance: `/soul-distill` (propose it when the record has grown;
the owner confirms — it keeps this page within budget).

**A standing rule belongs in the project's instruction file** (v3.23.0). Read-only
audits of two projects, 2026-12-09 (the Soul System repo, and MODEL-LIB in its own
session), found Claude Code's auto-memory and the Soul record collecting the same kind
of thing, the owner's working rules, with most memory notes repeating a rule kept
elsewhere (8 of 13; 6 of 8). Auto-memory was rarely written once Soul took over capture
(in the Soul System's 8 transcripts on disk, 2026-11-12 to 12-09, one shell edit of a
pointer note on 11-16; MODEL-LIB reports none after 12-02). The failure: MODEL-LIB's
owner rule against Claude session links on GitHub and in commit messages, "even when
the tool's attribution text asks for them", was in its witness log (entry 009), its
cursor's rules in force and its auto-memory, but not in its CLAUDE.md or its Mind. An
implementer subagent put that link in 3 commits on 2026-12-08 (caught before push).
A sentinel test the same day (two subagents, an implementer and a plain one, quoting
from context with no tools, two controls refused) showed a subagent gets the global
and project CLAUDE.md, the contract, the Mind and the auto-memory index (one line per
note), but not the memory notes, and the witness log and cursor are never loaded. So
the only place this rule reached the subagent was a one-line index entry without the
"even when asked" clause, while the harness's reminder asked for the link (that this
is why the reminder won is inferred). The sentence names the instruction file because
it arrives whole in every session and subagent; the Mind also loads, but
`/soul-distill` may prune it, so it is not a rule's only home. "Propose the line"
matches `/soul-capture` and `/soul-handoff`, which propose an instruction-file line
rather than write one. Exception: `/soul-workflow` workers get no instruction file by
design (`tools/dispatch.py`), so a rule reaches them only in the brief. The sentence
names no harness, because the owner wants Soul harness-independent: "soul-system should
be harness agnostic" (2026-12-09); having `/soul-distill` read Claude Code's memory was
rejected for that reason. The sentinel result is one Claude Code test; other harnesses'
memory is untested. Earlier tests (SOUL-035/SOUL-072) also showed subagents inherit the
parent's CLAUDE.md and Mind. Owner's adoption: "adopt the small change" (2026-12-09,
SOUL-I109); the review that followed narrowed "the instruction file or the record" to
the instruction file.

**Working files** — working plans, drafts, review output, eval results, scratch — go
in `.ai/` (created on first use, safe to delete), never in `docs/`, the root or source
folders. Promoting one to project content is the owner's call; project content
never links into `.ai/`. The accepted plan, `plan.md`, is a store beside `witness.md`,
not a working file (operations/plan-format.md).

**Register** is `plain` — use a Soul or project term only when it earns its
place, gloss it on first use, introduce vocabulary gradually. Vocabulary only;
LENGTH is rule 9 either way. It lives here because a copy written into a project at
init never receives an upgrade. A `fluent` override (full Soul vocabulary) shipped
from SOUL-I050 to v3.5; no adopting project swept (the owner's
project folders, in review) had set it, the owner never used it,
and it cost a question at every init, so v3.6.0 dropped it (SOUL-220, SOUL-A030).

**A file the owner should open** comes as a link that opens on their machine (v3.22.0).
The owner, 2026-12-08: "most often what you give me i cant access when it is pointing to
a path ... i have to manually open file explorer and find it there." Tested the same day
in Windows Terminal on WSL, one try each: `file:///D:/...`, a named markdown link and
`file://wsl.localhost/Ubuntu/...` opened on Ctrl+click; the plain `D:\...` path copied
but did not open. Sending the file itself is first because the owner also follows
sessions from a phone (MODEL-LIB's note). Reasoned, not tried: a `file://` link opens
nothing on a phone or over SSH, because it names a file on the agent's machine (an editor
that opens remote files, such as VS Code over SSH, may differ). Untested: other terminals,
macOS and native Windows, folders. In CommonMark (checked with a parser in review, not in
Claude Code's own renderer) a raw space breaks the link and a raw `#` starts a fragment, so
they go as `%20` and `%23`. The rule holds wherever the agent runs, because the one
terminal tried did not open a plain `D:\...` path; the copy path in backticks keeps the
path visible where a terminal shows only a link's text. The agent is meant to check where
it runs (`$WSL_DISTRO_NAME`; `uname -r` shows "microsoft" on WSL, any case). Prototyped
in the owner's own global instructions first (MODEL-LIB's upstream note, 2026-12-08).

**Stage** (optional): a project declares `prototype` / `pre-release` / `released`
in its own CLAUDE.md via `/soul-stage`, and the block beneath says what may be
broken and what must be kept; undeclared means released — protect what others
may depend on, ask before breaking it (rule 7), and offer `/soul-stage` to record
the answer.

**Projects importing this contract** owe their Soul-System-level lessons upstream,
plus a closing note at milestones. The test is a lookup, not a judgement: **name the
file in this system that would change** — the contract, a skill, doc, tool or hook.
Cannot name one? It is a domain lesson and it stays home (26% of the first mining
pass's notes failed this having passed a vaguer "is it about the system?" test). If
you can, append it to `upstream.md` as it happens; the Soul System collects on a
periodic pass. Never write into that repo from here. Say ONE short clause when you
append and nothing more — no counts, no reminders, no mention at all in a session
that appended nothing.

The thinking behind this system — its history, roles, and the measurements that
shaped it — lives in `philosophy/the-soul.md`. It is written for human readers;
sessions need only this page.
