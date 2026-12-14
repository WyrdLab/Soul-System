---
name: soul-capture
description: "Capture to the record in one of three modes — idea (frictionless, forward), witness (light scaffold, backward), finding (earned scaffolder). The mode token is the first arg. Use when the Body asks to capture; in a project without Soul, a capture the Body types offers to just keep notes there or to set up Soul. Use it on your own only in a project that already uses Soul or keeps Soul notes: proactively when you spot an UNGUESSABLE mid-session — a fact, decision, or convention a later session could not re-derive (F044 triage) — in idea/witness mode only: append it at once, unmarked, and say so in one line (\"say no to strike it\") — the Body's no marks it declined. A witness entry the Body types is appended the same way and shown in full. Never self-invoke finding mode; graduation is the Body's explicit call (A022)."
---

# /soul-capture — capture to the record

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

**Windows without WSL:** in the Bash tool, run every `python3 <root>/tools/x.py …` below as
`sh <root>/tools/py.sh tools/x.py …`. Plain `python3` there is usually a Microsoft Store
placeholder.

**First, before any mode: does this project use Soul?** Run the check in *Where it
writes*. In one that does not, a capture you started gets no file and no word, and one the
Body typed gets the offer there.

`/soul-capture <mode> [text]` where **mode** is `idea`, `witness`, or `finding`.
The mode selects three things at once: **friction**, **target store**, and **format**.
The token *is* the capture ratchet made visible — typing `finding` is the deliberate
earning act. If no mode is given, **ask** ("idea / witness / finding?") — do not guess
the store.

**What earns capture (the measured triage rule, F044):** record the UNGUESSABLE — a
fact or arbitrary convention a later session cannot re-derive (those carried 0/30
drift at every model tier). The derivable regenerates on its own (the frontier
re-derives it 10/10) and only inflates the store. When in doubt: "could a fresh
session reason its way back to this?" No → capture. Yes → skip. And per contract
rule 2: capture what HAPPENED — never dramatize, never invent the incident a rule
"deserves" (SOUL-164).

## Who fires this (A022 — model-proposable; A031 — accepted unless the Body says no)

The Body can invoke this at any time. The MODEL may also invoke it **proactively**
— the capture gap is the program's most universal failure (in every condition
tested, a mid-session finding died at the session boundary unless an instrument
caught it, SOUL-163/164) — under these limits:

- **Modes `idea` and `witness` only.** Never self-invoke `finding` — graduation
  is the Body's explicit, earned act (Rule 7 / I024).
- **The F044 triage rule is the trigger.** Capture only the unguessable; do
  not capture what a fresh session would re-derive.
- **Append at once, with no mark — the entry counts as accepted.** Do not draft
  and wait, and do not ask. This holds whether or not the Body is there. A
  witness entry the Body types is appended at once too, and shown in full
  (witness step 5).
- **Say so in one short line** in the reply that appended it, e.g. *"☀  Added
  THERMAL-231 to witness.md — say no to strike it."* No question; silence keeps it.
  The `☀  ` mark starts a line about something the Soul did on its own
  (`/soul-handoff` step 5); an entry the Body typed carries none.
  `/soul-handoff` lists it again in the cursor's `NEW ENTRIES`.
- **On the Body's no, the entry stays and is marked declined** — the record is
  append-only, corrected forward:
  - **Witness entry:** its `STATUS` says `Declined by the Body <date>`
    (`STATUS` is the one field an entry may change).
  - **Idea:** its `STATUS` line becomes `STATUS:    Declined — by the Body <date>`
    (an older idea with no `STATUS` line gets one).

*Why opt-out (SOUL-A031, from SOUL-I085):* this used to be opt-in. The Body had to
confirm each entry the model started — a "go" before it was appended, or, when the
Body had been away and it was appended with an `unconfirmed` mark, a ratify later —
and the record took a commit for it. The Body: "i have to "ratify"
something all the time. i hate it. ... should be autoratified with opt out. this
way it isn't an extra commit or extra step." Two older reasons still point the same
way: a held draft has nowhere durable to wait, so at session end "hold" meant
"discard" (F065); and four sessions in four projects had already appended rather
than held (SOUL-202). A wrong entry costs a correction; a lost one cannot be
recovered. The one-line mention is what keeps the veto real: every entry the model
adds is named in chat — in the reply that adds it, and again through the cursor's
`NEW ENTRIES` (`/soul-handoff` step 5, `/soul-resume` step 3). Finding mode is never covered by this — graduation always
waits for the Body.

## Where it writes (target — read this first)

The record is **this project's**, in the directory the session started in (do not
search upward for a place to write).

**The check — does this project use Soul?** Yes when that directory holds any of:

- `.soul/witness.md`, `.soul/ideas.md`, `.soul/settings.md` or `.soul/init.md` (its older
  name) (`.soul/events.jsonl` alone does not count: a hook writes it, not the owner);
- a root `witness.md` in Soul's format (entries with `ID:` and `WHAT:` fields, or a
  header naming it a Witness log);
- the rules copy, a `.claude/rules/soul.md` whose first line is Soul's own header;
- a line or block that loads Soul's rules in `CLAUDE.md`, `.claude/CLAUDE.md`,
  `CLAUDE.local.md`, `AGENTS.md` or `AGENTS.override.md`.

A root `ideas.md` **alone is not evidence**: it may be the owner's own file. Never
append to it on that basis.

Then the first of these that matches applies:

- **`.soul` is a link to a folder that is not there:** with Soul's `witness.md` at the
  root, or a root `ideas.md` with Soul ids (like `THERMAL-I001`), the record is still in
  reach: append there, and say in the same reply that the
  link is broken. With none, write nothing: say that Soul's record is out of reach
  because the `.soul` link is broken, and that `/soul-init` repairs it or says what is
  missing.
- **It uses Soul:** go on, with the two layouts below.
- **It does not, but the git top level of this directory holds a Soul record** (the
  session started in a subfolder): write nothing yet, whoever started the capture. Say in
  one line what you would keep and where that record is, and add it there on their yes.
- **It does not, and that top level uses Soul (the same check, run there) but has no
  record in reach:** write nothing. Say which it is: the record file is missing, or the
  `.soul` link there is broken. Name that folder and `/soul-init`, run there. Do not say
  the project is not set up for Soul.
- **Neither, and the MODEL started the capture:** write nothing and say nothing.
- **Neither, and the Body typed it:** offer two choices (*Just keep notes*, below).

**Just keep notes — the offer.** For `finding`, apply that mode's entry test first: when
nothing would be written, say so and ask nothing. Otherwise ask ONE time, with every
question the capture needs in the same `AskUserQuestion` call:

1. *"This project does not use Soul. How should I keep this?"*
   - **Just keep notes (Recommended)** — *"Saves it in a .soul/ folder here, on this
     computer only. Nothing else of Soul is turned on."*
   - **Set up Soul** — *"Saves nothing yet. You run /soul-init, and I add the entry at the
     end of it."*
2. *"Which short code should the entry ids start with?"* — first a code made from the
   folder name (`thermal-kit` → `THERMAL`; capitals, the first telling word, never `SOUL`),
   then a shorter one (`TK`); they can type their own.
3. *"What kind of entry is it?"* (idea / witness / finding), only when no mode was typed.

Then:

- **Just keep notes:** run `python3 <root>/tools/init-status.py keep-notes .` (`<root>` is
  two levels above this skill's base directory) **before writing any other file**. It
  writes the one answer that keeps every Soul hook off here (`mode: notes` in
  `.soul/settings.md`) and has git ignore `.soul/`. Exit 2: nothing is saved; say why in
  its words, and stop. Exit 0: create the record file this mode needs under `.soul/`
  with a header that names the code (`# Witness log — <project> · IDs <CODE>-001,
  <CODE>-002, …`, or `# Ideas — <project> · IDs <CODE>-I001, …`), add the entry by the
  mode's rules, and report it with one line more: *"This project now keeps notes in
  .soul/, only on this computer. Nothing else of Soul is on; `/soul-init` sets up the
  rest."* From then on the check above says yes, and captures work as usual, yours
  included.
- **Set up Soul:** you cannot start `/soul-init` yourself. Say: *"Run `/soul-init`; I will
  add this entry once it is done."* Leave their words in the conversation as typed, never
  reworded; `/soul-init` adds the entry once the record exists (its step 5).
- **No answer** (the dialog was closed, or nobody can answer, as under `claude -p`): create
  no file. Say: *"This project is not set up for Soul, so nothing was saved."*

*Why:* a record file is what tells Soul that a project chose it. One stray
`.soul/witness.md` turns on the completion check and the secret guard there, and the
next session start writes Soul's rules into the project (`_is_soul_project()` in
`hooks/pre-completion-verify.py`, `has_record()` in `tools/rules-copy.py`), all in a
project whose owner never asked for Soul. That is also why `mode: notes` is written first:
with it, every hook stays silent whatever the record holds (`notes_only()` in
`tools/vault.py`). The offer is the owner's ruling, 2026-12-14; before it, a typed capture
was refused.

Two layouts are valid and you must detect, never assume:

1. **`.soul/witness.md` / `.soul/ideas.md`** — what `/soul-init` creates now.
2. **`witness.md` / `ideas.md` at the project root** — the older layout, still
   first-class. When the root `witness.md` is Soul's, or the root `ideas.md` holds ids
   like `THERMAL-I001`, these ARE the record: append there, and never create a second
   copy under `.soul/`.

When the project uses Soul but the file this mode writes to is missing, create it in
the layout the project has (neither layout yet: the `.soul/` form) — a freshly
`soul-init`'d or hand-wired project may have no store yet, and its absence never means
"write elsewhere." **Never write the record into the Soul System source repo** (where the
contract and skills come from) — that is the bug this rule
prevents. *Exception:* when the current project **is** the Soul System repo, that
repo's own record is the target.

---

## Mode `idea` — frictionless, forward (→ `ideas.md`)

Near-zero ceremony. Append the Body's forward-looking possibility to `ideas.md`
with a fresh id. Minimal at capture; enrich later. Jot it, confirm the ID, done.
No interview, no scaffolding beyond the ID, a one-line title and `STATUS:    Raw`. Ideas are cheap by
design (Rule 7). An idea the model starts is appended the same way, then named in one
line with the opt-out (*Who fires this*).

**The id rule — three lines:**

- Form is `<PROJECTCODE>-I###`, where `<PROJECTCODE>` is the same code the
  project's witness log uses (`THERMAL-001` → `THERMAL-I001`), or the one the header of
  either file names. If the project has no
  code yet, ask for one, suggesting one made from the folder name — do not default to
  `SOUL-I`, which belongs to the Soul System's own ideas and collides the moment a project
  cites an upstream idea by number.
- Assigned **at capture**, never retrofitted. Scan for the highest existing id and
  increment.
- **Permanent handle**: a closed, resolved or struck-through entry keeps its id
  forever, ids are never reused, and nothing is ever renumbered.

**The state — one line per idea,** written `STATUS:    Raw` at capture:

    STATUS:    <word>[ — <date or note>]

- Five words: **Raw** and **Maturing** are open, **Parked** waits, **Built** and
  **Declined** are closed. A partly built idea stays `Maturing — built in part (…)`.
- On a line of its own, inside the idea: indented under a list item, or under the
  heading above any sub-heading. When the state changes, edit that line in place;
  never add a second one.
- `python3 <root>/tools/ideas-status.py .` (`<root>` is two levels above this
  skill's base directory) prints the open ideas and flags any idea with no state, a
  word outside the five, or two `STATUS` lines. It reads an idea that starts at an
  `ID:` line, a `- **<id>**` list item or a `##`–`####` heading with the id.

*Why (SOUL-I096):* a captured idea used to have no state. In MODEL-LIB's store of 73
ideas, none had a `STATUS` line of its own (fresh review, 2026-11-24, from the vault
history), and its cursor carried 6 ideas as `[inherited]` that no session had
re-checked. That owner's worry,
asking about moving to an issue tracker: "it is really to make sure you don't forget
our work".

Nothing else is specified. Heading-per-entry, bold-bullet-per-entry and `ID:` field
blocks are all fine — match whatever the file already does.

*Why only this much:* six adopting projects produced four id schemes and two
layouts. The layout variation cost nothing measurable; the id variation cost one
project a retrofit of 61 entries two months in, and left another reusing `SOUL-I`
because this skill used to name that prefix literally (2026-08-20 retrospective).
So the id gets a rule and the layout does not. Existing stores are grandfathered —
renaming ids across six projects would break permanent handles for no gain.

## Mode `witness` — light scaffold, backward (→ `witness.md`)

Hybrid capture: the Body types the observation, or the model starts the capture (*Who
fires this*); the command fills the standard fields. Either way the entry is appended
at once; a Body-typed one is shown in full afterwards (step 5).

1. Take the observation as typed. Body-typed with no observation: ask one short
   question — do not interview field-by-field. A capture the model starts asks
   nothing.
2. Next ID: scan `witness.md` for the highest `^ID: +[CODE]-\d+`, increment. `[CODE]` is
   this project's own code, taken from the log header, or from `ideas.md` when there is no
   log yet. **Do NOT default to `SOUL`** —
   that prefix belongs to the Soul System's own witness log, and a project using it
   collides the moment it cites an upstream entry by number (`SOUL-178`), which
   projects routinely do. If neither names a code, ask for one, suggesting one made from
   the folder name. The same rule and
   the same reason as the idea-id rule above; both were defaulting to the upstream
   prefix, and only the idea half was fixed in v2.1.0.
3. **I027 protocol — re-read-verify before write.** Right before appending, re-scan to
   confirm the ID is still free (`witness.md` is the highest-collision record). If taken,
   increment and retry; if three re-scans keep colliding, **stop and tell the Body** — never
   silently clobber.
4. Scaffold the fenced entry (format per `operations/witness-log-format.md`), one field
   per line: `ID / WHEN / WHERE / WHAT / TYPE / FILES / MATTERS / CONSEQUENCE / STATUS`,
   FILES and MATTERS left out when they do not apply. Preserve the Body's voice in
   WHAT; do not add interpretation or the word "should".
   - **WHEN** starts with today's date, `YYYY-MM-DD`; anything else follows after ` / `.
     Read the date from the clock — `date` in the command that writes the entry, or a
     commit or log time — never estimate it (a long session's guesses ran up to 5.5
     hours ahead, SENSOR-BED, 2026-12-01).
   - **WHAT**'s first sentence is the headline: it stands on its own (not "This fixes
     it.") and stays under ~150 characters. When the Body's own first sentence runs
     longer, put a short headline sentence before their words; never cut their words.
   - **TYPE** starts with one of eight words, detail after ` — `: **Result**,
     **Milestone**, **Outside** (the highlight words: work worth reporting), or
     **Decision**, **Finding**, **Problem**, **Concern**, **Work**. The older kinds are
     the detail: `Problem — Failure Mode: <name>`, `Concern — Felt Wrong`, and the rest
     the format lists. Mark the word with `?` if uncertain: `Finding?`. Milestone is a
     release, a delivery, or a merge into a line others use — never a routine merge or
     pull request.
   - **FILES**, on any entry that produced files: their paths, comma-separated, from
     the project's repo root with forward slashes (or absolute). Nothing is moved or
     copied.
   - **On a Result, Milestone or Outside entry:**
     - **MATTERS:** one plain sentence for an outside reader, about 25 words — who
       gains, and what they can now do; no internal ids, file names or project terms;
       numbers stay in WHAT. End it with its source in parentheses — the plan item it
       finishes, an idea, the Body's words — or write the whole value as `unknown`.
       Never guess one (contract rule 2).
     - **A picture only when cheap:** if the result can be shown and a picture costs
       little — a plot of numbers already at hand, a screenshot of what is on screen
       — save it in the project's own folders and name it in FILES. Never a render
       or a video made just for the record.

   *Why (SOUL-I103):* a reporting pipeline the Body runs writes weekly and monthly
   highlights from these entries; it picks them by TYPE word, quotes MATTERS and copies
   FILES. The Body: "i don't want to unnecessarily force files to be moved around ...
   this isn't supposed to create a huge burden on the system".
5. **Append at once** (with the I027 re-verify), then report it. Do not reorder
   existing entries.
   - **Body-typed:** the Body wrote WHAT, but the fields around it are yours, so
     show the whole entry in the reply: *"Added THERMAL-231 to witness.md: <the
     entry> — say no to strike it, or tell me what to change."* A change is made the
     way the record allows: in an entry just appended this session, edit it; later,
     correct it forward.
   - **Model-started:** name it in one line with the opt-out — *"☀  Added THERMAL-231
     to witness.md — say no to strike it"* (*Who fires this*).

   *Why no draft step (2026-11-05, v3.9.1):* v3.9.0 kept a go / edit / cancel draft
   for a witness entry the Body typed. Asked whether that step should go too, the
   Body: "opt out too".

## Mode `finding` — earned scaffolder (→ upstream, or `findings/open/` at home)

**Findings are a Soul System store, not a project store.** `findings/` records
lessons about the *system* — its gates, instruments and doctrine — and is governed
by `operations/amendment-process.md` alongside `amendments/`, which `/soul-init`
has always (correctly) declined to scaffold locally. From 2026-08-20 init does not
scaffold `findings/` either. In a domain project, this mode's output goes to
`upstream.md` beside the project's other records, where a later mining pass collects
it; it lands in `findings/open/` only when the session is running in the Soul System
repo itself (there the findings folder lives in the repo's record under `.soul/`, the
maintainer's private vault, or at the root).

*What made this explicit:* six adopting projects held zero findings between them
over three-plus months while the source repo accumulated 62, and three of them
carried permanently empty `findings/open/` + `findings/closed/` directories that
init had created. The store was never a project store; the scaffold said otherwise.

### STEP 0 — WHICH REPO ARE YOU IN? Answer this before step 1.

Some adopting projects also carry an empty `findings/open/`, so a findings folder
proves nothing; check all three files below. Decide once, here:

- **In the Soul System repo** (`operations/CLAUDE.md` **and** `SYSTEM-VERSION.md`
  **and** `.claude-plugin/plugin.json` named `soul-system`, all at the repo root —
  public, tracked files, never the record, which is private under `.soul/`): run
  steps 1–7 as written, in the findings folder wherever it is.
- **In any other project that uses Soul** (*Where it writes* checks this first; one that
  does not gets no file): apply the entry test first — **name the file in the
  Soul System that would change**, exactly as `/soul-handoff` step 1b spells it out
  (`../soul-handoff/SKILL.md`: the files that count, and its two cautions). This
  branch routes to the same store, so it uses the same test.

  - **You can name one:** run steps 1–3 to draft the finding, then **STOP at step
    3**. Do NOT scan for an id, do NOT assign one, do NOT create `findings/`.
    Append the drafted text to `upstream.md` — beside `witness.md`, or in `.soul/`
    if that is where the record lives; create the file if absent — under a dated
    `### ` heading. Tell the Body in **one short clause** that it went there, and
    stop. Do not report a count, do not say how many entries are uncollected, do
    not ask them to send it anywhere. Steps 4–7 do not apply and following them is
    a defect.
  - **You cannot name one:** this is a project lesson, not a finding. **Say so and
    stop — do not silently re-route it.** The Body typed `finding`, and A022 makes
    that their call; a session that quietly downgrades it has taken a decision that
    is not its own. Name the destination you would suggest — `witness.md` for an
    incident (run **witness mode** for it — the Body typed it, so the project-code
    id scan, the re-read-verify and the full-entry report all apply — this
    branch must not append to `witness.md` by itself), `mind.md` at the next `/soul-distill` for a
    convention, a proposed line in the project's `CLAUDE.md` for a standing rule —
    and let the Body choose.

Why this branch is spelled out rather than left to judgment: without it, a session
in a domain project follows the numbered steps literally, finds no `findings/`
directory to scan, concludes the highest existing id is none, assigns `SOUL-F001`
— colliding with 63 real upstream ids — and recreates the directory this release
deleted. Caught by fresh-context review of v2.1.0 before any project ran it.

A finding is earned: the Body has decided this graduates. This mode does the **mechanical**
part (ID, format, placement) — it does NOT graduate on its own.

1. **Confirm the graduation is the Body's call.** If the Body hasn't explicitly said "this
   is a finding," stop and ask. A finding without explicit graduation is the inflation
   failure mode this guards against (Rule 7 / I024).
2. **If writing from a reference project for upstreaming (the I014 obligation), run the
   Soul-meta boundary check:** *remove this project's domain entirely — is the lesson still a
   Soul System lesson?* If no, it stays home (project-paradigm content); only Soul-meta
   content (gates, instruments, roles, doctrine) goes upstream.
3. Gather: **WHAT** (2–6 sentences, what is / what should be), **WITNESS IDS** (≥1),
   **WHY NOT YET AMENDMENT**, **RELATED** (`[[SOUL-F###]]`/`[[SOUL-I###]]`), **FILED BY**
   (role(s)).
4. *(Soul System repo only — see step 0.)* Next ID: scan **both** `findings/open/`
   AND `findings/closed/` (under `.soul/` or at the root) for the highest
   `SOUL-F###`, increment. An empty or absent `findings/` directory means you are
   in the wrong repo or the record is out of reach (a missing `.soul/` link), NOT
   that the id space is free — stop and re-read step 0.
5. **I027 re-read-verify before write** (live collision evidence: SOUL-064 on F030). Same
   stop-don't-clobber rule as witness mode.
6. *(Soul System repo only — see step 0.)* Write
   `findings/open/SOUL-F###-<kebab-slug>.md` with the standard fenced format:
   `FINDING ID / DATE / WITNESS IDS / WHAT / WHY NOT YET AMENDMENT / FILED BY / RELATED /
   STATUS: Open`.
7. Report the path + ID. **Do not commit.**

---

## What not to do

- Do not create any file in a project that does not already use Soul, except after the
  Body picks *Just keep notes* (*Where it writes*).
- Do not guess the mode — ask if it's omitted.
- Do not graduate witness entries to findings unilaterally — that's the Body's call.
- Do not skip the I027 re-read-verify in witness/finding modes — silent ID-clobber is
  forbidden (Invariant). Idea mode also takes a fresh ID but is lower-collision.
- Do not insert "should" or interpretation into a witness WHAT.
- Do not write to `findings/closed/` (closing is a separate deliberate act). Do not commit —
  the Body owns the commit moment.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
