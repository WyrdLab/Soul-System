# The Plan

`plan.md` holds the work the owner has accepted that spans more than one session:
what is in hand now, what comes next and in what order, and what waits. It is an
optional record store, beside `witness.md` and `ideas.md`. **Soul's plan is the
`plan.md` beside `witness.md`:** `.soul/plan.md` when the record is in `.soul/`, the
root `plan.md` when the record is at the root (the older layout). A `plan.md`
anywhere else is never Soul's: a project whose record is in `.soul/` may keep its own
`plan.md` at the root, and Soul never reads or edits it (v3.19.0; Soul's owner, Q35).
With no `witness.md` yet, the tools look in `.soul/`, then the root. The vault tool
(`tools/vault.py`) does not move it: a `plan.md` stays where it is when a project's
record moves into a vault (v3.15.0 scoped check: listing it there raised false "two
copies" stops). A root-layout project that moves its record into the vault moves its
`plan.md` with it (`--also plan.md`), or the plan is no longer beside `witness.md`.
The witness log says what happened; the plan says what is still to do.

**When it exists.** A session creates it when the owner accepts work that spans
sessions or asks for a plan, or says yes to `/soul-handoff`'s one-time offer (see
[the `plan:` line](#the-plan-line)). No skill creates one unasked: the offer is the
asking. A project with no `plan.md` works as before.

**Why a store and not a file in `.ai/`.** `.ai/` is safe to delete, so a plan kept
only there can vanish, and a later session cannot tell what order the work was in
or why an item was set aside. A detailed plan may still live in `.ai/plans/`; the
item in `plan.md` carries the order, the status and the reason, so nothing is lost
if `.ai/` is cleared (SOUL-I098; SOUL-245 found plans scattered in every form).

**Where it sits: the roadmap layer.** `plan.md` is the project's roadmap: one item
per effort. An effort big enough for its own map (for example Pocock's `wayfinder`
skill, a map of decision tickets) hangs under an item through `detail:`. Build tasks
(for example `to-tickets`) and sessions sit below that. A design tree lives in those
tools, never in `plan.md`: the format stays flat. A milestone is a free line in the
head (`Milestone: ...`), not a field (SOUL-I101).

```
plan.md (the roadmap)    Now / Next / Later: the whole project, one line per effort
  └ an item, detail: ──► a map of one big effort (e.g. wayfinder): its decisions
                            └ tickets (e.g. to-tickets): the build tasks
                                 └ a session: the work itself
```

---

## The file

```
# Plan — HEATLAB
Updated: 2026-11-20 by <model> in <tool>
Status words: Todo · Doing · Deferred · Done · Dropped
Rule: no new pump models without the owner's word.

## Now
- [PL04] Wire the second heater — Doing · after: — · source: HEATLAB-031

## Next (in order)
- [PL05] Size the drain tank — Todo · after: PL04 · source: HEATLAB-032
- [PL06] Write the run notes — Todo, short · after: — · source: HEATLAB-033 · kind: record

## Later
- [PL07] Port the model to the new solver — Todo · after: PL05 · source: ideas HEATLAB-I004

## Deferred and dropped (with the reason)
- [PL02] Tune the valve table — Deferred, waits for the test-rig data · after: — · source: HEATLAB-020
- [PL03] Keep the old plotting script — Dropped, the notebook replaced it · source: HEATLAB-021

## Open follow-ups (from reviews)
- [PL08] Rename the bus signals — Todo · source: review of PL04 (.ai/reviews/pl04.md)
```

**The head.** `# Plan — <project>`, then `Updated: <date> by <model> in <tool>`,
then the `Status words:` line. Free lines may follow before the first section — a
working rule, a milestone. They are read by people, not by the tool.

**The sections, in this order:** `## Now`, `## Next (in order)`, `## Later`,
`## Deferred and dropped (with the reason)`, `## Open follow-ups (from reviews)`.
A section may be empty. Next is in order: the first item is the one to do next.

**An item** is one line (an indented line under it continues it):

```
- [PLnn] <text> — <Status>[, <note>] · after: <ids or —> · source: <witness id / file §> [· detail: <path>] [· kind: <word>]
```

- **The id** is `PL` and a number, unique in the project and never reused. A plain
  `P01` clashed with a project's own build tasks P1-P6 (SIM-LAB's trial, 2026-12-07).
- **The status** follows the first ` — ` (a spaced em dash) and is one of five
  words, matched exactly: `Todo`, `Doing` (open); `Deferred` (waiting); `Done`,
  `Dropped` (closed). `Deferred` and `Dropped` carry the reason as the note.
- **The note** after the status word, set off by a comma, says what the item is
  waiting on, or why it was set aside: `Todo, waits on the owner`.
- **`after:`** names the items that must finish first, or `—`.
- **`source:`** says where the item came from: a witness id, an idea id, a file
  and section. **`detail:`** points at a longer plan, usually in `.ai/plans/`.
  **`kind:`** is an optional tag a project may use to sort its items.

## Keeping it current

`/soul-handoff` updates the plan before it writes the cursor: status words, new
follow-ups with their source, finished items out, replaced decisions marked. The
cursor carries a `PLAN:` pointer to the file for as long as it exists.

- **Done items leave the file** at the handoff that finishes them, once a witness
  entry records the result. There is no Done section: the witness log is the
  history, the plan is what is left. Several Done items with no entry yet may share
  one entry that lists them (SIM-LAB's migration wrote one for seven).
- **A replaced decision is not kept in the plan.** Edit the old witness entry's
  `STATUS` line (STATUS lines are the one part of an entry edited in place: [the
  witness log format](witness-log-format.md)), and update any open item that
  depended on it:
  - the whole entry replaced: `Superseded by <id>`;
  - some of its decisions replaced, the rest still standing:
    `<word>; superseded in part: <part> by <id>[; <part> by <id>]` — `<word>` is the
    entry's own status (Open, Resolved), `<part>` the decision's number, e.g. `(3)`,
    or a few words naming it; a part replaced by several entries:
    `<part> by <id>, <id>`. A later part is added to the same line;
  - `<id>` is always the full id of a witness entry, never a file path or a
    shortened id. `tools/witness-status.py` flags an id it cannot find and a mark
    in neither form; fix what it flags. If a plan
    file, a spec or a chat decided the change, write a short entry for the new
    decision first and name that, since `.ai/` can be deleted. If the old decision
    lived in a spec, not an entry, there is nothing to mark: the new entry says what
    it replaces.
  - A replacement you only infer (nothing ever said the old decision was dropped) is
    not marked: note it on the open plan item it affects, or in the cursor if there
    is none, and ask the owner.
  These forms came from SIM-LAB's move to this shape (its upstream note, 2026-12-07):
  19 of its 20 replaced decisions were part of a larger entry, most named in words,
  not by number, and it wrote three spellings of the mark and shortened ids. One
  fixed phrase and full ids, checked by the tool, replace that.

## The `plan:` line

`.soul/settings.md` keeps the project's remembered setup answers, one dated line each
(the `upkeep:` line lives there too). Until 4.0.0 it was `.soul/init.md`; a project where
`/soul-init` has not run since still has that name, and every tool reads it. A `plan:` line there says what the project does
about a plan. It takes three forms:

- **No line:** `/soul-handoff` offers a `plan.md` once, when the cursor carries open
  work into the next session and no plan exists — only in a handoff the owner runs,
  never in an automatic refresh or a headless run.
- **`plan: off`:** this project keeps no plan. No offer.
- **`plan: <path or link>`:** the plan lives outside Soul (a `ROADMAP.md`, a tracker
  link). The cursor's `PLAN:` points there. Soul never edits it, `plan-status.py`
  cannot read it, and `/soul-next` cannot build its lists from it: it says where the
  plan is instead.

Record it with `python3 <root>/tools/init-status.py record . plan <value>` (`<root>`
is the Soul System's folder). `/soul-init` never asks it; `/soul-handoff` records the
owner's answer to its offer, or the owner sets it by hand.

**Changing or undoing it.** To change the line, record the new value:
`python3 <root>/tools/init-status.py record . plan '<x>'` (quoted: a link with `&` is
cut short otherwise), or `... record . plan off`. To forget it, run
`/soul-init revisit plan`: the line goes, and the next handoff the owner runs offers a
plan again. A bare `/soul-init revisit` (no setting named) keeps the line: it is not
one of `/soul-init`'s questions, and forgetting it would re-arm the offer unseen
(v3.19.0).

**A moved outside plan.** A `plan:` value with no `://` is a file path, read from the
project root. When it is not there, `/soul-handoff` asks the owner once where the plan
went and records the answer (the new path or link, or `off`); in a refresh the upkeep
hook started, a headless run or with the owner away, it asks nothing and names the
missing path in the cursor's OPEN GATES. A link is never fetched or checked.
`init-status.py status` marks a missing path too (`missing` in its JSON, "(not found)"
on its screen), where the line shows as the "plan.md setting" (v3.19.0).

## A repo inside another Soul project

Some projects are an umbrella: one repo (the **lead**) holding other repos (the
**inner** repos, as git submodules or repos added inside it), each with its own `.soul`
record. One session in the lead works across all of them, so the plan and the handoff
cursor are kept only in the lead's record (SOUL-I107; Soul's owner, Q45–Q49 and Q52).

An inner repo says so with a `lead:` line in its `.soul/settings.md`: `lead: ..` (a path
relative to the inner repo, or absolute; `~` is the home folder), or `lead: off` when
it keeps its own. `/soul-init` asks it once, when a parent folder holds a Soul record.
A session started inside the inner repo then gets a session-start line naming the
lead's cursor, the upkeep hook watches the lead's cursor, and `/soul-resume`,
`/soul-next` and `/soul-handoff` read and write the lead's cursor and plan. An old
cursor in the inner repo is left alone.

Entries are written to the record of the repo the session started in, as before: a
session in the lead writes the lead's record, one in an inner repo writes that repo's.

**Known limit:** a Windows-style `lead:` path (`D:\work\lead`) is not handled; write
it as the path this machine's shell uses.

## Starting a plan in an existing project

The steps `/soul-handoff`'s offer and the generic brief both follow.

**Already a `plan.md` beside `witness.md`?** Do not gather or write it again: run
`python3 <root>/tools/plan-status.py .`, fix what it flags (stale statuses, a Done item
still listed), and show the owner Now and Next (SIM-LAB's note, 2026-12-08: the prompt
named three cases and not this one, and a literal reading would write the plan anew).

1. **Gather the open work:** the cursor's NEXT STEP and its open gates and items;
   the open witness entries (`python3 <root>/tools/witness-status.py .`); the ideas
   the owner has accepted for work (`python3 <root>/tools/ideas-status.py .`); the
   files in `.ai/plans/` and any other plan files.
2. **Write `plan.md`** beside `witness.md`: one item per effort. Each follow-up from
   a review is its own item, with its source. A detailed plan file is linked by
   `detail:`, not copied.
3. **Check it:** `python3 <root>/tools/plan-status.py .`, and fix what it flags.
4. **Ask the owner to accept it.** Show them Now and Next (the plan-status output).
   The plan holds accepted work, so it is not final until they say yes. A **no**:
   delete the draft `plan.md` (an unaccepted plan left on disk would be read as
   accepted work), then ask once whether to record `plan: off`.
5. **Keep it:** from the handoff that carries the accepted plan on, the cursor holds
   `PLAN:` and each `/soul-handoff` keeps the plan current.

## Reading it

`python3 tools/plan-status.py <plan.md | project dir> [--json]` prints Now, the
head of Next, and counts for the rest; given a project folder, it reads the `plan.md`
beside `witness.md`. `--json` lists the items of every section (`now`, `next`,
`later`, `deferred`, `followups`). It flags an item with no status or a word
outside the five, a duplicate id, a list line in a section that is not a `[PLnn]`
item (it would not be read; a placeholder wholly in brackets, `- (nothing in work)`,
is fine), a Done item still in Now, Next or Later (remove
it once its witness entry exists), a Dropped or Deferred item outside Deferred and
dropped (move it there and keep the reason), an `after:` naming an id the plan
does not hold or a Dropped item, and an `Updated:` date older than the cursor's. It never changes the file.

`--summary` prints the short block for "where are we in the plan?", and asking that
in words gets this block (through `/soul-next`): what was done since the window start (the newest five, then "and N more"), Now (the first item
marked `◀ here`), every Next item with what it waits on, counts for Later and for
Deferred and dropped, and the open follow-ups with how many were added and closed in
the window (`· growing` when more came than went). The wait is the item's status note
(`Todo, waits on the owner`), else the `after:` ids not yet Done or Dropped. The window
starts 7 days back, or at `--since YYYY-MM-DD`; what was done is read from the plan's
git history (a plan younger than the window counts from its first commit), so a plan
outside git shows the rest and says the history is missing. `/soul-next` opens with
this block when a plan exists, and keeps its own lists for what is not in the plan.

An older plan with a `## Done` or `## Replaced decisions` section still reads: the
tool names those sections as an older shape and counts their items apart.
