---
name: soul-init
description: Bring the current project under the Soul System, or check one that already is — puts Soul's rules into the project as a file that keeps itself current, keeps the project's record (in git, local, or a Soul vault behind a `.soul` link), repairs what broke on this machine, and asks only the decisions never answered, remembering every answer in `.soul/settings.md`.
disable-model-invocation: true
---

# /soul-init — bring a project under the Soul, or check one that is

**Codex:** Read [the host integration](../../operations/codex.md) before
following this workflow. Its Codex procedures replace Claude-specific loading,
instruction-file, tool, and invocation mechanics; the shared workflow follows.

**Windows without WSL:** in the Bash tool, run every `python3 <root>/tools/x.py …` below as
`sh <root>/tools/py.sh tools/x.py …`. Plain `python3` there is usually a Microsoft Store
placeholder.

Every run is the same three moves: **status** (what is set; in a project already set up,
shown as a table of every setting), **the plan** (every
decision never answered, shown at once with what Soul would do), then **carrying out**
the answers and the repairs (what broke on this machine, fixed from answers already
given). A fresh project gets one dialog; a project already set up usually gets none.
`tools/init-status.py` works out the state and holds every word the owner is shown;
this skill carries out the answers.

*Why a plan first* (SOUL-I092, the owner, 2026-11-12): "a person should be presented
with reasonable options and they should understand where their choices will lead and
not have to guess on when the setup will end." Until v3.13.0 a fresh project met three
picker screens, the vault's questions appeared only after it was picked, and the owner
asked twice what the "public" question did. So the whole setup is shown before anything
is written, every line says what the thing is, and the end is always the plan.

*Why this shape* (SOUL-I082, the owner, 2026-10-26): "it does the work correctly,
but the options that the user has to specify are not clear. Sometimes they seem kind
of strange, or if I've already initialized a project, it's unclear if I needed to
answer those certain questions again." Three exported runs showed it: re-runs
re-asked private names, hooks and the history scan, because "ask once" kept no
record; and each session worded its questions its own way.

## The Soul System root

**Derive it from this skill's own location (A022).** The harness states this
skill's base directory when it loads; the root is two levels up (`<base>/../..`).
That resolves for every distribution model: a symlinked skill resolves through the
symlink to the cloned repo (SOUL-F029); a plugin-installed skill resolves to the
plugin's installed copy, which ships the whole repo — so **plugin install +
`/soul-init` is a complete setup with no clone**. Below, `<root>` is that path.

**Version-pin guard (measured on the first live install)** — for the hand-commit
hooks, the one place a project still names this path (the rules are a copy since
4.0.0, below). A plugin-cache root looks like
`~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`, and that path DIES after
a plugin update. When the root matches that pattern, prefer the UNVERSIONED
marketplace clone — `~/.claude/plugins/marketplaces/<marketplace>/` — if it contains
`operations/CLAUDE.md`; it is updated in place. If only the versioned path exists, use
it: session start corrects the path after an update (`tools/rules-copy.py`, the same
choice). In the hook script, `<root>` means the root this guard chose.

**VERIFY before writing:** the root must contain `operations/CLAUDE.md` (resolve
symlinks first, e.g. `realpath`). If it does not, say so and ask the user where the
Soul System lives.

**The rules are a copy in the project** ([ADR 0002](../../docs/adr/0002-rules-copy.md)):
`.claude/rules/soul.md`, the exact text of `operations/CLAUDE.md` under one header line,
which Claude Code loads by itself. `tools/rules-copy.py` writes it, has git ignore it,
and refreshes it at session start; never write or edit it by hand. *This reverses the
old rule here, "do not vendor a copy into the project; a copy never receives contract
upgrades":* a copy that session start refreshes does receive them, while the line it
replaces (an `@` import in `CLAUDE.md` of a path in the plugin's install folder) went
stale and then stopped loading with no warning once an update removed that folder. The
copy also loads in a session started in a subfolder (4 of 4, against 0 of 4 for a line
in `CLAUDE.md`) and under `claude -p` (both measured 2026-12-14, ADR 0002). An automated
run with no project folder, such as an eval case, still needs
`--append-system-prompt-file <root>/operations/CLAUDE.md` (SOUL-F038).

**The Mind comes through the same copy** (ADR 0002, 2026-12-15): when the project has a
`mind.md` (`.soul/` first, else the root), the copy ends with a line that imports it,
`@../../.soul/mind.md` or `@../../mind.md`. Soul writes no line for its rules or the
Mind into `CLAUDE.md` or `AGENTS.md`. An older Soul put a Mind line (`@.soul/mind.md`, `@mind.md`) in `CLAUDE.md`;
while that line is there the copy leaves the Mind out, so it never loads twice, and
`rules-copy.py migrate` moves it, as it moves the old rules line. Session start never
edits the user's instruction files.

**The outside-files dialog** now concerns only a Mind reached through a vault link: the
rules are inside the project and ask for nothing. The Mind's import then resolves outside
the project, and Claude Code shows a one-time approval dialog. Per its documentation:
*"If you decline, the imports stay disabled and the dialog doesn't appear again."* One
mis-click keeps the Mind out for good, with no warning (step 0 of
`../soul-resume/details.md` catches it). Headless runs (`claude -p`) never get the dialog; an import from outside the project
did not load in 3 of 3 such runs (2026-10-19, Claude Code 2.1.303).

## What to do

Work from the directory the session started in; do not search upwards (the lead
question in step 3 only looks upwards, and writes nothing there). **Run
quietly:** between questions, say nothing about the steps you are taking ("Round 4",
"recording the answers") — speak to ask, to put a tracked-file change to the owner,
or to report a problem. The tool calls already show the work.

0. **`/soul-init revisit [key ...]`** — run `python3 <root>/tools/init-status.py
   revisit . [key ...]` first (no key: every answer but `plan:`, `guard:` and `mode:`, which
   the setup never asks. `plan:` is `/soul-handoff`'s plan.md setting: `revisit plan` forgets
   it, and the next handoff the owner runs asks again. `guard:` is asked by `revisit guard`
   alone; `mode: notes` ends with the full setup), say what it forgot, and in
   step 1 add `--ask <key>` for each named key: an answer read from the files (a
   tracked record, a Stage line) stays set otherwise, and `--ask` is the way back
   (e.g. moving a git record into the vault).

1. **Status.** Run `python3 <root>/tools/init-status.py status . --json`. Its
   `items` (each with an `action`: none · repair · ask · stop), its `rounds` and its
   `plan` ARE the plan. Do not work the state out yourself, and ask nothing that is
   not in them. On a large repo on a Windows drive (`/mnt/<drive>`) one call can take
   minutes (over 2 measured, SITE-WATCH): run it once, reuse that output until a step
   changes something (`--choose`, step 5), and tell the owner why it is slow.

   An item with `notice: true` is something only the owner can settle (a rules file
   changed by hand, a `soul.md` that is not Soul's, two settings files, a `guard:`
   line that does nothing, or a Mind loaded by the owner's own line or by nothing): say
   its `detail` once, before the questions, and go on. Never edit, rename or delete that
   file yourself. The one exception is the notice about a Stage
   block with old rules: that is an offer for the report (*How each answer is carried out*,
   `stage`).

   **A `mode` item with the value `notes`:** this project only keeps notes
   (`/soul-capture`'s *Just keep notes*). It is a first setup that already has a record:
   say the item's `detail`, then go on as for a new project. Two things differ. No repair
   is carried out before the owner's go: accepting the plan is the go, and when `plan` is
   null ask once, *"Set up the rest of Soul here? Every entry is kept."* And step 4 starts
   with `end-notes`. On *Not now* nothing changes and the project goes on keeping notes.

2. **Stop items first.** Show each one's `detail` and end the run there: TWO COPIES
   (which record is current is the owner's call — do not scaffold or link until they
   decide); a vault named on this machine but not cloned, or a `.soul` link pointing
   at a missing folder (clone the vault there first — scaffolding would make a second
   record the vault then refuses).

   **Then the settings table.** Soul's prompt hook shows every setting to the owner when
   they type `/soul-init`, before you answer, and the hook's note on THAT prompt (the one that
   started this run) says "Soul's prompt hook has already shown the owner, for this prompt":
   then do not print them again. A note on an earlier prompt does not count. Without one
   (Codex, a run you started yourself, or the hook did not run), print `settings` when it is
   not null, before any question and also when nothing is left to ask: Markdown, never
   inside a code block, no row dropped or reworded. It is how the owner sees what is set,
   what else they could choose and the default. *Why:* on a set-up project only the
   settings that needed an answer were shown, and *Modify setup*, tried twice, opened one
   question; the owner: "it never showed me all the options" (2026-12-16). Then a session
   given the table went straight to the setup question without it (a website project,
   2026-12-17), so the hook shows it now, not the session. When they then ask what the
   settings mean, print `init-status.py explain .`; to change one, go to step 0 with its
   name. Asked for the settings at any other time: `init-status.py settings .` prints the
   same table on any project, set up or not.

   **A `vault-link` repair comes before everything else.** The link is broken, so the saved
   answers and the record cannot be read: there is no table, no question and no plan. Re-link
   (*How each answer is carried out*, `vault-link`), repeat step 0 if this is a `revisit` (it
   could not reach the answer), run `status` again, and go on from its new output. Carry out nothing from the first one.

3. **Questions — hold every answer until the owner says go.** Nothing is recorded
   and nothing is written before that; the dialog's own words promise it. Show every
   question's `text` and every option's `label`, `description` and `preview` **word
   for word**; add "(Recommended)" only to the option at index `recommended` (null:
   none); `multi: true` allows several. Never reword, add or drop an option.
   1. **`rounds`, in order**, one `AskUserQuestion` call each: the single questions
      whose answer shapes the setup (`vault-link`, `existing-store`,
      `sidecar`, `layout`) and any key the owner asked to revisit (step 0). Hold the
      answers. Two of them are orders, not answers, and are carried out at once:
      `vault-link` *Link it* (link, then record `link`) and `sidecar`'s *Move it to the
      vault* (the vault steps below, then record `move`); run `status` again after
      either — it may list repairs from answers the vault already holds, and they join
      step 4. **`vault-link` *Not now* ends the run**: the vault holds this project's
      record, so until it is linked nothing else can be set up here (the tool gives no
      plan and `record` refuses; a local record would be a second copy). Say so; the
      next run asks again.
   2. **The plan**, when `plan` is not null. Print `plan.text` as it is — it is
      Markdown (bold names, the chosen setting as inline code; after Modify setup a
      changed setting is followed by a one-line `diff` block, "+   changed from …",
      which is what draws it green — keep its fence lines), so never inside a code
      block of your own. When the plan has a
      line-endings line whose count is above 0, print `python3 <root>/tools/eol.py
      check .`'s list of files first — some may need Windows line endings on purpose
      (`.eml`, `.ics` fixtures), and the fix stores them LF. Then show `plan.screen` in ONE `AskUserQuestion` call;
      the plan rides in the first option's preview, so it stays in view while the
      owner chooses (seen in a live mock, 2026-11-12). That box is small — about the
      terminal's height less 26 lines — and cuts the rest with "N lines hidden", so
      the tool keeps the plan to two short lines an item (the owner's first trial,
      2026-11-13: "i also see a \"3 lines hidden\" message"); the copy printed in
      chat is the one a short terminal can always read.
      - `use` → go. Record the held single answers, then each `plan.go` pair, then
        the record answer **last** — the one given in this dialog, which overrides a
        `record` pair in `plan.go`. `plan.todo` (the history scan) is carried out in
        step 4.
      - `modify` → ask `plan.change_rounds`, one call per round; hold the answers; run
        `status . --json --choose KEY=VALUE` once with every held answer (a safety
        check ticked is `yes`, unticked `no`; the record answer too, when it was
        given), and show the new plan the same way. Its first option now reads "Use
        this setup".
      - `explain` → print `python3 <root>/tools/init-status.py explain .` as it is
        — Markdown again (an icon and a bold name for each item, a bullet for each
        choice), never inside a code block and never reflowed into paragraphs — and
        `plan.more` (the link, and the same page's path on this machine), then show
        the plan again.
      - `not-now` → record nothing and write nothing; say "Nothing was set up. Run
        /soul-init again when you are ready." and stop.

      A record answer given beside `modify` or `explain` is kept with `--choose
      record=<value>`, so it is not asked twice.
   3. **Record = vault:** the two vault steps (below) come now, before anything is
      carried out. *Cancel* there returns to the plan with the record line waiting.
   4. **After go:** *Type them* (names) asks for the names, and *Released* (stage)
      continues in `/soul-stage`, both as before.

   With no plan and only `rounds` (a set-up project asked one thing), the answer is
   the go: record it and carry it out. Without the prompt tool (`claude -p`), print
   `plan.text` and each question with its options, and stop — never guess an answer.

   **A repo inside another Soul project (SOUL-I107)** — the one question this skill
   finds itself, asked once. When `status` shows no `lead` item, walk up from this
   repo's parent folder to the filesystem root and stop at the first folder whose
   `.soul` holds a record (`.soul/witness.md` or `.soul/ideas.md`, or a `witness.md` or
   `ideas.md` beside a `.soul`):
   ```sh
   d=$(dirname "$PWD"); while :; do if [ -e "$d/.soul" ] && { [ -f "$d/.soul/witness.md" ] || [ -f "$d/.soul/ideas.md" ] || [ -f "$d/witness.md" ] || [ -f "$d/ideas.md" ]; }; then echo "$d"; break; fi; [ "$d" = / ] && break; d=$(dirname "$d"); done
   ```
   Found one: after the go (or on its own, when nothing else is asked), ask one
   question — *"This repo sits inside the Soul project <folder>. Is this repo's plan
   and handoff cursor kept there?"* — **Yes, kept there** (its entries still go in this
   repo's own record) / **No, kept here**. Yes → `python3
   <root>/tools/init-status.py record . lead '<the folder, relative to this repo>'`;
   no → `... record . lead off`. A recorded answer is not asked again; `/soul-init
   revisit lead` forgets it. *Why:* a session started inside an inner repo loaded its
   own months-old cursor and Mind while the lead's record held the work (SENSOR-BED's
   report, 2026-12-08).

4. **Carry out the repairs and answers, in this order**, recording each answer with
   `python3 <root>/tools/init-status.py record . <key> <value>` (`plan.go`'s pairs
   exactly as given; for a question from `rounds`, the option's `value`; the history
   scan is recorded after it runs, as `clean <sha12>`, `findings <sha12>` or
   `triaged <sha12>`, and as `declined` when it was not chosen).
   A `no` is final until `revisit`; `layout` keeps its own list. Mechanics are in the
   next section.
   0. **Only where the project kept notes:** `python3 <root>/tools/init-status.py
      end-notes . <git|local|vault>`, with the place just chosen for the record. It takes
      the `mode: notes` line out, which turns Soul's hooks on, and for `git` also the line
      that had git ignore `.soul/` (for the other two that line stays). It prints
      what it did; a warning that another ignore rule still covers `.soul/` is the `record`
      section's to fix. The entries are never moved, rewritten or scaffolded over.
   1. **Line endings first** (a yes, or a repair), while nothing else has touched
      tracked files: `eol.py fix` refuses when tracked files have other edits.
   2. **The files:** `settings` (rename the settings file), `import` (write the rules copy, or replace the old rules line with
      it), `existing-store`, `record` (the scaffold and `.gitignore` lines,
      or the fix a disagreeing record's detail names), `mind`, `hand-hooks` (install
      the missing ones; repair a Soul hook as its detail says), the `names`
      file.
   3. **`stage`**, after the record exists (it ends in a witness entry).
   4. **The vault move**, if that was the answer, so the stage entry and the names
      file move with the record; then `vault.py sync .` (below).
   5. **One commit**, when the record is in git: what this run wrote — the record
      files, `.gitignore`, the stage block, and a `CLAUDE.md` the old
      rules or Mind line was taken out of (never the rules copy: git ignores it) — named in the
      report (the owner chose git; a record neither committed nor ignored is one
      `git add -A` from an accidental commit).
   6. **The history scan last**, so it covers every commit this run made.

   A repair that changes tracked files the owner did not choose (untracking a
   record; taking the old rules line out of a tracked `CLAUDE.md`; renaming a tracked
   `.soul/init.md`) is put to the owner
   first, in one line, with the detail as the reason.

5. **Check.** Run `status` again. Nothing should be left to repair or ask; if
   something is, say what and why.

   **Then a capture that waited.** If the owner typed a `/soul-capture` earlier in this
   session and it was not saved because the project was not set up, and the record now
   exists: add it now, in their own words and by that mode's rules, and show the entry in
   the report (`/soul-capture`, *Where it writes*).

6. **Report — short.** "Done." and one line per change (a file written, hooks
   installed, a commit with its hash). Nothing changed: "All set — nothing changed.",
   the stage offer if there is one, and stop; do not list the checks that passed (the gap-only rule, SOUL-055). Then
   only the notes that ask something of the owner, one line each, after one line about
   the secret guard on the run that first set the project up (under Codex leave it out;
   there the guard is an opt-in): *"From your next session on, Soul checks each commit and
   push I make: a password or key stops it, and in a public repo a name you listed as
   private gets a warning. `pre-commit install` and `git lfs install` fail inside a
   session, so run those in your own terminal. `/soul-init revisit guard` turns it off
   here."* Then:
   - after "Use default setup": what was taken by default (the stage left unset, no
     private names, upkeep on, line endings fixed, hooks and the history scan not set
     up — only the ones that applied), and that `/soul-init revisit <key>` changes any;
   - no `mind.md` after setup (root or `.soul/`): *"Your project's Mind (its notes for
     later sessions) starts after about 15 record entries; /soul-distill makes it
     sooner."* The upkeep hook asks for the first one at 15 witness entries; before
     this line, nothing told the owner a Mind would come (clean setup, 2026-12-15);
   - a vault with no remote: `vault.py sync .` printed `NOT PUSHED` — the vault is one
     copy on this disk until it has a private remote;
   - gitleaks missing: the credential check is not running until it is installed;
   - a public repo with a GitHub remote (no remote: say nothing): whether push
     protection is on —
     `gh api repos/<owner>/<repo> --jq .security_and_analysis.secret_scanning_push_protection.status`;
   - the record moved into the vault: what `vault.py sync .` printed — `NOT PUSHED`
     means committed on this machine but not yet on the vault's server;
   - Claude Code plugin updates are off, so Soul fixes will not arrive by themselves:
     only when the marketplace Soul came from is not a local folder and has no
     `"autoUpdate": true` — neither in `~/.claude/plugins/known_marketplaces.json` nor
     in its `extraKnownMarketplaces` entry in a settings file — say "turn on updates:
     `/plugin` → Marketplaces → <its name> → enable auto-update" (off by default
     outside Anthropic's marketplaces; a plugin cannot set it). Under Codex say
     nothing: its CLI refreshes Git marketplaces at start. Soul's owner asked for this
     line, 2026-12-07: the owner turns updates on, Soul only says how.

   **The outside-files dialog goes in the bottom line on the run after which a Mind is
   loaded through a vault link for the first time** (this run moved the record into the
   vault and a `mind.md` is there, or wrote the rules copy with a `mind.md` and `.soul` a
link) — as
   its own 🙋 item ("approve the outside-files dialog the next session shows; declining
   keeps the project notes from loading, for good"), not only in the body. A session once
   never told the owner about it at all (SOUL-218); a required bottom-line item is harder
   to drop than a bullet. On any other run leave it out: nothing asks.

   *Why short:* the owner, on the v3.6.0 live trial (2026-10-26): "is soul-init,
   logs are still pretty verbose and i'm not sure as a user i wound understand what
   most of it means." The `claude -p` note, the Codex opt-in and the Mind layer live in
   `docs/using-the-soul.md`, not in every report.

## How each answer is carried out

**`settings`** (repair) — the saved answers are in `.soul/init.md`, the file's name before
4.0.0. Run `python3 <root>/tools/init-status.py rename-settings .` and relay what it
prints. The same bytes move to `.soul/settings.md`; where git ignored the old name it is
told to ignore the new one first (`.git/info/exclude`), so a private file never shows up as
a new one. It commits nothing: a tracked file goes in step 4's one commit, and one in a
vault is committed by `vault.py sync .`. When the detail says the file is tracked by git, put the
rename to the owner first, in one line; a no leaves the old name, which every Soul tool
still reads. Exit 2: nothing was renamed; say why. Never rename it by hand, and never copy
one file into the other: with both there, which answers hold is the owner's call.

**`import`** — Soul's rules (the key keeps its old name, because recorded answers use
it). It is never asked: nothing goes into the owner's `CLAUDE.md`. What the detail names:
- *`rules-copy.py write`*: run `python3 <root>/tools/rules-copy.py write .`. Exit 1 says
  why nothing was written: relay that line.
- *`rules-copy.py migrate`* (an instruction file still holds the old line that loaded the
  rules, or used to: the detail says when its path no longer exists; or the old line
  that loads the Mind): run `python3
  <root>/tools/rules-copy.py migrate . --dry-run`. When it names a file tracked by git,
  put that to the owner first, in one line ("CLAUDE.md no longer needs the line that
  loads Soul's rules; take it out?", or "...the line that loads the project notes"); a
  no leaves everything as it is, and the old line goes on loading the rules (or the
  Mind) while its path exists (once a rules line's path is gone, session start writes
  the copy). Then run it without `--dry-run`: it writes the copy, with the Mind's import
  when there is a `mind.md`, checks it, and only then takes out exactly those lines.
  Relay what it prints. Exit 1: no line was taken out; say why. Exit 2: the copy is
  written but an old line is still there, so the rules load from both until it is
  removed (an old Mind line goes on loading the Mind, and the copy leaves it out): name
  the file and line it prints, and say the owner can delete that line.

A project whose owner wants Soul's records but not its rules keeps `import: leave` in
`.soul/settings.md` (`init-status.py record . import leave`, only when the owner asks for
it); nothing then writes the copy, and an existing copy is theirs to delete. Leaving out
the rules file also leaves out the Mind, which only that file imports: the `mind` notice
then gives the line the owner can add to `CLAUDE.md` themselves.
**Wiring in `CLAUDE.local.md`** (an old rules or Mind line, or a Stage line, is
there; or the file exists, git does not track it and `CLAUDE.md` holds none of these —
`migrate` leaves it in place even when empty, for this reason): write the Stage block
there too, never into a tracked `CLAUDE.md` — in a repo going public
that would publish them (mining pass 3, SOUL-234).
First run `git check-ignore -q CLAUDE.local.md`: not ignored, it may be tracked and
public — say so and ask before writing there.

**`record`** — where the record lives; `.gitignore` lines to match:
- *git*: ignore only the volatile runtime state, never the record —
  ```
  # Soul System runtime state (cursor, event log) — never the record itself
  .soul/handoff.md
  .soul/events.jsonl
  ```
  then commit the record files and `.gitignore` (step 4's one commit).
- *local*: ignore the whole directory, `.soul/`.
- *vault*: no `.gitignore` lines; the vault move (below) hides the link in
  `.git/info/exclude`, which never leaves this machine.

**Visibility** is read, never asked (v3.13.0). The tool takes GitHub's answer when the
repo has a GitHub remote, or a `public:` line an older run recorded. The question it
replaced wrote nothing and was not understood — the owner asked twice what it did
(SOUL-I092) — so its meaning now sits on the record options: the git option says a
tracked record can be read by whoever can read the repo.

Why the record question is asked, never assumed: a record outside git exists in one copy, on one
disk, with no history, and does not travel when the repo is cloned or used from a
second machine; two of six adopting projects had their record gitignored, one by
drift, in a plugin that gets submoduled (2026-08-20 retrospective). So the plan never
fills this line in by itself unless the repo is known to be private (then the tool
suggests git): with the repo public, or its visibility unknown, nothing is suggested
and the line waits for an answer. This reverses "repo visibility before the tracking
question" (mining pass 2, SOUL-202); what that rule guarded — a question that once
argued only for tracking (MODEL-TEST's note) — is kept by the git option's wording.

**Tracking is a `.gitignore` edit, never a file move.** A record untracked because
a broad `.soul/` rule swept it up is fixed by narrowing that rule and committing the
record where it sits. A live run once read older wording as requiring a move to the
root and proposed one (2026-08-20); moving a record costs a rewrite of every path
that points at it and buys nothing.

**The scaffold** (a fresh record) — under `.soul/`, so the other commands have a
local target (the record is THIS project's, **never** the Soul System repo's).
Create what is absent; never overwrite. `.soul/ideas.md` — a header `# Ideas —
<this project>`; `.soul/witness.md` — a header naming it this project's Witness log
and its ID code, the folder name in capitals (`# Witness log — <project> · IDs
<CODE>-001, <CODE>-002, …`; format: `operations/witness-log-format.md`), so the
first entry does not have to ask for one (found in the v3.6.0 live trial). **Existing projects keep their
layout**: stores at the root or under `.soul/` ARE the record — leave them where
they are. A root `witness.md` alone does not turn Soul's hooks on (an ordinary file can
have that name: `hooks/test_scope.py`, case 5); the rules copy this run writes does. Skip
`amendments/` and `findings/`: those record changes to the Soul and go upstream;
scaffolding them produced 0 artifacts across 6 projects in 3+ months (2026-08-20).

**`existing-store`** — a store outside root and `.soul/` (e.g. `docs/ideas.md`). On
*Use it*, write the `.soul/` file as a one-line pointer (`Ideas live in
docs/ideas.md — append there.`) instead of an empty store. MODEL-TEST's
`docs/ideas.md` was missed once and a second store scaffolded (SOUL-202).

**`vault-link`** and the vault steps. A vault is one private git repo that can hold
many projects' records, each reached by a `.soul` link (SOUL-I079, [ADR
0001](../../docs/adr/0001-soul-vault.md)). **The project's link is the record of which
vault it uses; the machine file names only the default vault offered next time.** The
owner, 2026-11-13: "we ask if they want a vault and which. they specify or take the
default. that's it right? it is then recorded in the links where the vault is for that
project. soul-system doesn't need to know about any others?" There are no labels and
nothing is refused: three of the four old labels changed nothing, and whose material
may go where is the owner's judgment, not the tool's (SOUL-I092 round 2). Re-link
(*Link it*, or a BROKEN repair): `python3 <root>/tools/vault.py link . --key <key>`.

The move (*In a private vault*) is two steps, asked before anything is carried out.
The move itself runs late in step 4 — after the stage entry and the names file are
written into the local record, so they move with it:
1. **Which vault** — `plan.followups["vault-which"]`, word for word. *Use {path}* is
   `plan.vault_default.path`; *Somewhere else* asks for the folder. When the chosen
   folder holds no vault yet (no `vault.md`), make one: `python3 <root>/tools/vault.py
   init <folder>`, adding `--register` when this machine names no default vault
   (`plan.vault_default.registered` is false). Relay each line it prints. If it says
   the folder was not made a git repo (it sits inside another repo, or git is
   missing), that vault cannot be synced: say so and ask this question again.
2. **Confirm** — run `vault.py link . --key <the repo's name> --vault <folder>
   --dry-run`, show its lines, then ask `plan.followups["vault-confirm"]`, its text
   taken from `template` with `{path}` replaced by the folder and nothing else changed.
   - *Add tags, then move*: ask for the tags (comma-separated), add `--tags`, and show
     the dry run again: it lists the tags as they will be written, in Obsidian's own
     form (spaces become hyphens). A refused tag is relayed word for word and asked
     again.
   - *Also move other private folders*: ask for the paths — plans, reviews, research
     folders (a project going public). Each is passed as `--also <path> …`, relative to
     the project; it lands in the vault's `soul/` at the same path, copied,
     hash-compared and only then removed here, like the record. Paths outside the
     project or inside `.git` are refused (SOUL-I081's narrow case, mining pass 3,
     SOUL-234). Show the dry run again.
   - *Cancel*: nothing moves; back to the plan.

   On *Move it*, step 4 runs the same command without `--dry-run`. The key — the
   repo's name — names the project's folder in the vault, so it survives the project
   moving; the dry run shows it. No label, key or remote is asked.

The move, when it runs: it moves a
root-layout record into `.soul/` first and repoints an old `@mind.md` import line; copies
`.soul/` into `<vault>/projects/<key>/soul/` and compares every hash; replaces
`.soul/` with a link and compares again. On WSL with the project on a Windows drive
the link is a Windows junction (Windows tools cannot follow a WSL symlink), so the
vault must be on a Windows drive too. On Windows without WSL it is a junction as well
(no Developer Mode needed), so the vault must be on a local drive. It adds `.soul` to
`.git/info/exclude` and the vault to `.claude/settings.local.json`
`permissions.additionalDirectories` (without
it Claude Code refuses writes through the link), then rewrites the vault's
`index.md`. All from the I079 link test (2026-10-22). **STILL TRACKED** printed:
recommend `git rm --cached` of those files and a commit, now — until then a reset,
stash or checkout puts the old copy back in place of the link and `check` reports
TWO COPIES (through a junction, Git for Windows writes the old copy into the vault
instead); the old copies stay in history (moving is not redaction, mind 6d).
**WARNING: this project's git history holds old copies** printed (a junction, and
history once tracked `.soul`): relay it as it is — on Windows, Git for Windows can
write old copies into the vault or delete files there on checkout, stash, reset or
restore (measured 2026-12-15); git from WSL does not.
The vault repo keeps the project's `private-names.txt` (it travels to the next machine
with the record) and leaves out only `events.jsonl`. Any other `link` failure: run
`vault.py check .` and report its line before going on. After a move, run
`eol.py check <vault>`: a vault made before v3.5.0 may lack the line-ending rule —
if line endings were a yes, fix and commit there too.
**Commit the vault with `vault.py sync .`**, never raw git: it commits only
`projects/<key>/`, under a lock in the vault's `.git/`, and pushes only when the
vault's server has not moved. It touches nothing else in the shared vault folder, where
other sessions keep uncommitted edits; two sessions once ran git there in the same
second (mining pass 3, SOUL-234). It does not commit `index.md`, which each machine
regenerates.
**What sync's exit means** (same text in `/soul-init` and `/soul-handoff`). Exit 0:
on the server, including "merged the server's N commits and pushed" — sync merges
the server's newer commits itself when git can do it cleanly and no file the
merge would change is in use (SOUL-243) — and "already on the server … not caught
up". Exit 2 with `NOT PUSHED`: committed in the vault, safe on this machine, not on
the server — say why (its line names it: a conflict, a file in use, something
staged, no upstream, a refused push). Then merging is a deliberate step — the
user's, or a session's when no other session is writing in the vault, with the
commands that line names (never stash, autostash, rebase or reset: SOUL-234) —
then sync again. Any other exit 2 (no `NOT PUSHED` in its line): nothing was
committed; report its line. Exit 4: a running sync holds the lock — nothing is committed; say so, and
sync again once it finishes. Or the lock "looks stale" — give the user its removal
step word for word (remove that file once they have checked no git runs in the
vault); never remove it yourself.
**`link` refuses** (exit 2): the record stayed where it was — every check runs before
anything changes, and a failed compare rolls the move back. Return to the plan with
the record line waiting again; a record must never be left neither tracked nor ignored
(step 4's one commit says why). **Exit 5:** the record moved and is linked, but an
`--also` path did not; its lines name each one and why, and it is back where it was —
report them, and do not ask the record question again.

**`sidecar`** — asked only when the record files are committed at the project root
and a `.soul/` beside them holding `handoff.md` or `private-names.txt` exists only on
this disk, with this machine's vault present and holding nothing for the project.
No option is recommended: whether it moves is the owner's call. *Move it to
the vault* moves `.soul/` alone; the root record stays tracked (SOUL-223, [ADR
0001](../../docs/adr/0001-soul-vault.md)). Run the two vault steps exactly as for the
vault move, adding `--sidecar` to both `link` calls (the dry run, then the real one
on *Move it*). Record `move` only after the link succeeds (like `vault-link`). *Keep
it here* is recorded `keep` and is final until `/soul-init revisit sidecar`.

**`names`** — *Type them*: write the names, one per line (`Name => TOKEN` suggests
a replacement), to `.soul/private-names.txt`; it is gitignored with the rest of
`.soul/` or by its own line — add one if the record is tracked. Names that cut
across projects belong in `~/.claude/soul-private-names.txt`; say so. The secret
guard (`operations/secret-guard.md`, SOUL-I070) already checks
the AI's commits in Claude Code: credentials block, private names warn.

**`hand-hooks`** — commits and pushes made outside an AI session run only the
repo's own hooks. Install `pre-commit`, `commit-msg` and `pre-push` in the directory
printed by `python3 <root>/hooks/secret-guard.py --own-hooks-dir` (it follows
worktrees, submodules and `core.hooksPath`; do NOT use `git rev-parse --git-path
hooks`, which inside a session answers the plugin's own wrapper directory). Never
overwrite an existing hook — it belongs to the owner or another tool (git-lfs,
carried by five adopting projects, installs `pre-push`); say which was skipped and
that hand commits or pushes are not checked at that step. The exception is a hook
carrying the Soul marker line below: it is Soul's own. Repair it as the status detail
says — a hook of only the template's lines is rewritten whole with the current
`<root>`; a hook merged by hand with other lines (e.g. `git lfs pre-push`) gets only
its `guard=` line rewritten, and the other lines are kept and named in one line. A
whole rewrite there would drop the merged LFS upload (mining pass 3, SOUL-234).
Otherwise write it executable, every `<hook>` replaced. It fails open, loudly, when
the plugin path is gone, and stays quiet when a session's wrapper already ran the
check. Under Windows git (Git for Windows' shell, `uname -s` MINGW, MSYS or CYGWIN)
it cannot reach the WSL guard at all, so it says that git is NOT checked and does not
suggest `/soul-init`, which cannot repair it (MODEL-LIB, 2026-11-10). A `pre-push` reads git's input once and, after the guard, runs `git lfs
pre-push` when git-lfs is installed and `.gitattributes` names `filter=lfs`: LFS
cannot install its own hook while this one holds the slot:
```sh
#!/bin/sh
# Soul System secret check (<hook>), installed by /soul-init (operations/secret-guard.md).
guard="<root>/hooks/secret-guard.py"
in=
[ "<hook>" = pre-push ] && in=$(cat; echo .) && in=${in%.}
if [ ! -f "$guard" ] || ! command -v python3 >/dev/null 2>&1; then
  case $(uname -s 2>/dev/null) in
  MINGW*|MSYS*|CYGWIN*) echo "Windows git cannot run the WSL guard — this git <hook> is NOT checked" >&2 ;;
  *) echo "Soul secret check NOT running — plugin path missing; re-run /soul-init to repair the hook" >&2 ;;
  esac
else
  printf '%s' "$in" | python3 "$guard" --hand-hook <hook> "$@"
  rc=$?
  [ "$rc" -eq 3 ] && exit 1
  [ "$rc" -ne 0 ] && echo "Soul secret guard failed (exit $rc) — this git <hook> was NOT checked" >&2
fi
if [ "<hook>" = pre-push ] && command -v git-lfs >/dev/null 2>&1; then
  case $(cat .gitattributes 2>/dev/null) in
  *filter=lfs*) printf '%s' "$in" | git lfs pre-push "$@" || exit $? ;;
  esac
fi
exit 0
```

**`history-scan`** — `gitleaks git --redact --no-banner`, results to the owner,
then record `clean <sha12>` or `findings <sha12>` (HEAD's first 12 characters).
Record `triaged <sha12>` only after each hit was read and none is a real secret
(status shows "hits checked, none real"); a false match left as `findings` was later
read to the owner as possible leaked secrets (mining pass 3, SOUL-234). It is
offered once; `/soul-init revisit history-scan` runs it again. The secret guard checks
each new commit as it is made, so the one scan covers what came before the guard
(the owner chose this over re-offering after every commit, 2026-10-26, v3.6.1). Rewrite nothing: a found credential is
rotated first, and any rewrite is the owner's separate call (on a native Linux
filesystem, not a `/mnt` drive; a rewritten-away commit stays fetchable by SHA on
GitHub).

**`stage`** — *Prototype* or *Pre-release*: write that preset's block with its
defaults and its witness entry, with no further questions, as
`<root>/skills/soul-stage/SKILL.md` describes for a stage handed over by
`/soul-init`; say in one line that `/soul-stage <stage>` refines it. When a block is
already there (`revisit stage`), never use the defaults: go on in that skill as if the stage
had been typed, so the owner's answers stay. *Released*
continues in that skill as if it had been the argument (its screen, block and
witness entry): what outsiders rely on has no default. The block lands where
that skill says. The live trial asked three follow-up questions here (the next-stage
trigger, additions, a confirm) on a fresh project (2026-10-26). *Not now* writes nothing but the answer: no stage line means
released-grade caution, the contract's default. Carried out after the record
exists, because a chosen stage ends in a witness entry (the 2.2.0–2.2.2 order had it
before the scaffold; found by fresh-context review, 2026-08-26). If the tool's
detail says a hand-written `**Phase:` block exists, show it before asking. *Why ask at all:* two adopting
projects had the owner write "no backwards compatibility — this is beta" by hand on
consecutive days (2026-08-24/25), into two files, in two wordings.

A **notice** that the block has the rules from before 4.0.0 is an offer, never a repair: put
it in the report as one 🙋 line. On a yes, follow that skill's refresh for the stage the block
already has: it keeps the owner's answers, shows the new block and waits for a go. A no, or
no answer, changes nothing.

**`upkeep`** — nothing to carry out but the answer (`on` or `off`). *On*, which is
also what a project that was never asked gets: the session refreshes the handoff
cursor by itself when it goes stale — about 200,000 tokens of conversation, a
summary, or background work it does not mention (`hooks/upkeep.py` notices) — and `/soul-distill`
runs by itself at its growth signal, applying small Mind changes and holding big ones
for the owner. Each tells the owner in one line, and a no undoes it. *Off*: neither
runs by itself; `/soul-next` reminds instead. To change it later: `/soul-init revisit
upkeep`. A project never asked is recorded as `upkeep: on` after the third refresh
line that carried the turn-off hint, and that line says so (SOUL-243: one owner saw the
hint many times and said "continue autonomously" in words, which nothing recorded).
*Why ask once:* the owner accepts the cursor and the Mind "as created" and
wanted the stop gone, with a way out (SOUL-A032).

**`guard`** — the secret guard, asked only after `/soul-init revisit guard`. Nothing to
carry out but the answer (`on` or `off`); no answer means on. *Off* stops its checks for
this project and nothing else: the hand-commit hooks stay installed and check nothing. Tell the
owner when it counts. In this session each commit and push here now says "Soul secret
guard: off for this repo (guard: off in <file>), not checked"; from the next session on,
one line at its start says the guard is off, and `pre-commit install` and `git lfs install`
work. Turned on again, it checks from the next session when this one started with it off. Record `off` only on the
owner's own answer, never because the guard stopped a commit. *Why per project:* the
owner's ruling, 2026-12-14.

**`layout`** (projects already set up) — `python3 <root>/tools/layout-cleanup.py
scan <project>` flags only text files whose name or folder marks them as working
material (plans, handoffs, reviews, scratch, stray `.soul/` files), never code,
tests, user docs or ADRs. On *Review*, show its grouped dry run and ask per group:
*move to `.ai/`* / *leave* / *it is project content*. Write the answers to a plan
file outside the project (`{"<path>": "move|leave|content"}`, paths from `scan
--json`), run `apply <project> --plan <file> --dry-run`, then `apply`. `apply` adds
`.ai/` to `.git/info/exclude` when git does not ignore it and says so — relay that line;
a moved working file left unignored is one `git add -A` from a commit, in a public repo
from publication (mining pass 3, SOUL-234). A tracked file it moves is untracked too
(`git rm --cached`, the file kept), since `.ai/` is safe to delete: relay its line, and
the old path's staged deletion goes in the owner's next commit. A file that
project content links to is usually project content — put it to the owner on its own
first, since project content must never link into `.ai/`. Any "project content now
links into .ai/" line `apply` still prints is an open gap — report it: drop the link
or promote the file, the owner's call. Its "still names the old path: <file>:<line>"
lines are plain-text mentions (a backticked path, a code comment) that `apply` never
rewrites: relay them; hits in `witness.md` are history, expected and left alone.
*Leave them* runs `decline <project>`, which remembers the list in `.soul/layout.json`.

**`line-endings`** — the problem: a Windows git or Sourcetree with
`core.autocrlf=true` checks files out with Windows line endings; WSL git sees every
one as modified, `git add -A` commits them, and tools that write Unix endings leave
files with both. The fix is part of the default setup whenever the repo lacks the
rule file, and the plan's line says how many files it would change (above 0, step 3
lists them first). When it is in the setup (`line-endings yes`), run `python3 <root>/tools/eol.py fix <repo>` for each repo the
tool's detail names (`Needs it: project`, `vault` or `both`), show its output and
commit in that repo with the line it suggests (in the vault, commit its `index.md`
change first — `vault.py sync` never commits it; these commits are plain git, outside
sync's lock, so make them while no other session is writing in the vault). With no vault the detail has no `Needs it:` line: fix the project. It refuses (exit 2, nothing changed) on staged work,
real edits it would sweep in, an untracked or edited `.gitattributes`, or files
hidden by assume-unchanged or skip-worktree: say why and leave it. Stopped partway
(exit 2 after changing something): relay its list and undo lines word for word.
Exit 1: the re-check is still not ok — show it, do not commit; the owner fixes what
it names or undoes with `git restore --staged .`.
*Why:* the owner (2026-10-26): "i have seen this on every soul project we have
worked on (and non soul). the ai typically identifies it eventually that it is just
eol issues after it checks and then fixes it. so i am trying to preempt it."
(SOUL-219: about 114 vault files and 2 project files rewritten by hand.)

**`mind`** (repair) — a `mind.md` that nothing imports does nothing (one adopting
project carried a 164-line Mind no file imported). Soul's rules copy imports it; never
write an import line for it yourself, into `CLAUDE.md` or anywhere. Run what the detail
names, as under `import`: `rules-copy.py write .` when the copy is missing or out of
date, or `rules-copy.py migrate .` when an older Soul's Mind line is still in an
instruction file (the same dry run first, and a tracked file put to the owner first).
Where `migrate` cannot run (`import: leave`, an edited or newer copy) or would keep the
line (other words on it), the item is a notice instead: relay it, write nothing.
When the `import` repair runs `migrate` too, one run does both. The copy imports the
Mind relative to itself (`@../../.soul/mind.md`); a fixed `@.soul/mind.md` written into
`.claude/CLAUDE.md` once pointed at `.claude/.soul/mind.md` and MODEL-TEST's Mind went
unloaded (SOUL-202).

## What not to do

- Do not ask a setup decision the tool did not list, reword one, or answer one for
  the owner. The follow-ups this skill names are not new decisions: the vault's
  folder, tags and private paths, the names themselves, the layout groups, and putting
  a tracked-file repair to the owner. The lead question (step 3) is the one this skill
  finds itself. Do not record or write anything before the owner
  chooses to go (step 3). Do not re-ask a recorded answer — `revisit` is the owner's way back.
- Do not write Soul's rules into the project any other way than `rules-copy.py`: not into
  `CLAUDE.md`, not a second copy elsewhere, and no edit to `.claude/rules/soul.md` (an
  edited copy stops updating). This bullet used to forbid any copy, because a copy went
  stale; the one session start refreshes does not (ADR 0002). The philosophy is never
  copied.
- Beyond the rules copy and the record, write project content only where
  an answer says to: step `layout`'s moves, `line-endings`' commit, `existing-store`'s pointer.
- Do not classify layout files yourself: move only what the scan flagged and the
  owner chose, and never delete one.
- Do not modify the Soul System repo from this command.

---

History and the reasons behind changes: [HISTORY.md](HISTORY.md).
