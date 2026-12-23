# /soul-init, in detail

Read the part a step of [SKILL.md](SKILL.md) or an item's `detail` names. The words the owner sees are
in `tools/setup_list.py` and `tools/init-status.py`; nothing here is shown to them as it stands.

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

## How each answer is carried out

**`settings`** (repair) — the saved answers are in `.soul/init.md`, the file's name before
4.0.0. Run `python3 <root>/tools/init-status.py rename-settings .` and relay what it
prints. The same bytes move to `.soul/settings.md`; where git ignored the old name it is
told to ignore the new one first (`.git/info/exclude`), so a private file never shows up as
a new one. It commits nothing: a tracked file goes in the one commit, and one in a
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
  then commit the record files and `.gitignore` (the one commit in *Carry out*).
- *local*: ignore the whole directory, `.soul/`.
- *vault*: no `.gitignore` lines; the vault move (below) hides the link in
  `.git/info/exclude`, which never leaves this machine.

**Visibility** is read, never asked (v3.13.0). The tool takes GitHub's answer when the
repo has a GitHub remote, or a `public:` line an older run recorded. The question it
replaced wrote nothing and was not understood — the owner asked twice what it did
(SOUL-I092) — so its meaning now sits on the choice itself: *In git* says who can read
the notes.

Why the record question is asked, never assumed: a record outside git exists in one copy, on one
disk, with no history, and does not travel when the repo is cloned or used from a
second machine; two of six adopting projects had their record gitignored, one by
drift, in a plugin that gets submoduled (2026-08-20 retrospective). So the list never
picks a place by itself unless the repo is known to be private (then git): with the repo
public, or its visibility unknown, nothing is picked and nothing can be saved without
an answer. This reverses "repo visibility before the tracking
question" (mining pass 2, SOUL-202); what that rule guarded — a question that once
argued only for tracking (MODEL-TEST's note) — is kept by the wording of *In git*.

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

The move (*Private vault*) is two steps, asked before anything is carried out.
The move itself runs late in *Carry out* — after the stage entry and the names file are
written into the local record, so they move with it:
1. **Which vault** — `followups["vault-which"]` of the status, word for word. *Use {path}* is
   `vault_default.path`; *Somewhere else* asks for the folder. When the chosen
   folder holds no vault yet (no `vault.md`), make one: `python3 <root>/tools/vault.py
   init <folder>`, adding `--register` when this machine names no default vault
   (`vault_default.registered` is false). Relay each line it prints. If it says
   the folder was not made a git repo (it sits inside another repo, or git is
   missing), that vault cannot be synced: say so and ask this question again.
2. **Confirm** — run `vault.py link . --key <the repo's name> --vault <folder>
   --dry-run`, show its lines, then ask `followups["vault-confirm"]`, its text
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
   - *Cancel*: nothing moves; ask where the notes should live instead (`status . --json --ask record`).

   On *Move it*, *Carry out* runs the same command without `--dry-run`. The key — the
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
anything changes, and a failed compare rolls the move back. Ask again where the notes should
live (`--ask record`); a record must never be left neither tracked nor ignored
(the one commit in *Carry out* says why). **Exit 5:** the record moved and is linked, but an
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

**`lead`** — *Yes, kept there*: `init-status.py record . lead '<the option's value>'`; *No*: `record . lead
off`. Its entries still go into this repo's own record. *Why it is asked:* a session started inside an inner repo loaded its
own months-old cursor and Mind while the lead's record held the work (SENSOR-BED's
report, 2026-12-08; SOUL-I107).

**`names`** — on `none` where a list exists: say what is in it and ask before deleting it. On `listed`
(*Type them*): ask for the names, then write them, one per line (`Name => TOKEN` suggests
a replacement), to `.soul/private-names.txt`; it is gitignored with the rest of
`.soul/` or by its own line — add one if the record is tracked. Names that cut
across projects belong in `~/.claude/soul-private-names.txt`; say so. The secret
guard (`operations/secret-guard.md`, SOUL-I070) already checks
the AI's commits in Claude Code: credentials block, private names warn.

**`hand-hooks`** — on `no` where Soul's hooks are installed: take out only hooks that carry the marker line
and hold nothing but the template's lines, and name any other. On `yes`: commits and pushes made outside an AI session run only the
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

**`history-scan`** — on `yes`: `gitleaks git --redact --no-banner`, results to the owner,
then record `clean <sha12>` or `findings <sha12>` (HEAD's first 12 characters).
Record `triaged <sha12>` only after each hit was read and none is a real secret
(status shows "hits checked, none real"); a false match left as `findings` was later
read to the owner as possible leaked secrets (mining pass 3, SOUL-234). It is
offered once; picking *Run now* again runs it again. The secret guard checks
each new commit as it is made, so the one scan covers what came before the guard
(the owner chose this over re-offering after every commit, 2026-10-26, v3.6.1). Rewrite nothing: a found credential is
rotated first, and any rewrite is the owner's separate call (on a native Linux
filesystem, not a `/mnt` drive; a rewritten-away commit stays fetchable by SHA on
GitHub).

**`stage`** — *Not set* on a project that has a block: show the block, and take it out on a yes. *Prototype* or
*Pre-release*: write that preset's block with its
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

**`upkeep`**, **`upkeep-step`** — nothing to carry out but the answer. `upkeep`: `on` or `off`; the step is the
number in place of 200,000 below, never under 50,000 (Q112). *On*, which is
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

**`guard`** — *Check the AI's commits*, the secret guard. Nothing to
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
files with both. The fix is picked by default whenever the repo lacks the rule file.
On `line-endings=yes`, look at the item's `detail` first: when files are committed with
Windows endings, show `python3 <root>/tools/eol.py check .`'s list and ask before
converting them — some may need Windows line endings on purpose (`.eml`, `.ics`
fixtures), and the fix stores them LF. With none, go on. Run `python3 <root>/tools/eol.py fix <repo>` for each repo the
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

## Updates

Plugin updates are off when the marketplace Soul came from is not a local folder and has no `"autoUpdate":
true` — neither in `~/.claude/plugins/known_marketplaces.json` nor in its `extraKnownMarketplaces` entry in
a settings file. Say "turn on updates: `/plugin` → Marketplaces → <its name> → enable auto-update" (off by
default outside Anthropic's marketplaces; a plugin cannot set it). Under Codex say nothing: its CLI refreshes
Git marketplaces at start. Soul's owner asked for this line, 2026-12-07: the owner turns updates on, Soul
only says how.
