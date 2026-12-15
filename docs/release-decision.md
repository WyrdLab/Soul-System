# Release decision: Anthropic's plugin directory

**Date:** 2026-12-11 · **Version reviewed:** 3.24.0 · **Decided by:** the owner, after a
read-only review of this repo and two rounds of questions. This settles idea I108
(whether to list Soul in the directory).

## The decision

**Ship after specific fixes.** Soul clears a reasonable release bar: the validator
passes, every hook stays silent outside Soul projects, lets the user's work through when
it fails, and cannot loop, and all test suites pass. A few problems would be much worse
to fix once strangers have installed it, so those come first (below). Nothing on the
list needs a long redesign, so there is no reason to wait for a larger milestone.

**Version number:** the first fix changes what `/soul-init` writes into a user's project,
so the release that carries these fixes should be **4.0.0**. (Recommended; the owner
confirms when the release is cut.)

## Blockers: fix before submitting

| # | Problem | Fix | Effort |
|---|---|---|---|
| 1 | The rules stop loading after the first update. A plugin listed from its own repo (260 of 316 listings in Anthropic's own marketplace, Soul's case) exists only in a folder named after its version; the directory's own install path is inferred to work the same way, untested. `/soul-init` points the project's `CLAUDE.md` at that folder. An update leaves the old folder marked orphaned and it is removed later, so the rules keep loading the old version for a while, then drop out with no warning. | `/soul-init` keeps a copy of the rules inside the project, in Claude Code's own rules folder (`.claude/rules/soul.md`), with no line in `CLAUDE.md`; the session-start hook refreshes the copy when the plugin is newer. The optional hand-commit git hooks, which name the same folder, are repointed the same way. Design: [ADR 0002](adr/0002-rules-copy.md) (2026-12-14; this replaced "points `CLAUDE.md` at the copy"). Users never re-run `/soul-init` after an update. This also removes the "load files from outside this project" prompt. The owner's existing projects re-run `/soul-init` once. | ~1 day |
| 2 | `/soul-capture` can create a `.soul/` record in a project that never ran `/soul-init`: the model may start it unasked, and it creates the record when none exists (`skills/soul-capture/SKILL.md`, "If neither exists"). | Capture only where a Soul record already exists; say so in the description and the first step. Changed by the owner on 2026-12-14 for a capture the owner types: it offers *Just keep notes* (the entry is saved in `.soul/`, ignored by git, and `mode: notes` keeps everything else of Soul off) or *Set up Soul*. A capture the AI starts in such a project still saves nothing. | 1–2 h |
| 3 | Native Windows does not work: every hook runs `python3`, which Windows usually lacks, and the secret guard uses calls Windows does not have (`signal.SIGHUP`, `os.getuid`, and `os.killpg` with `signal.SIGKILL` on a timeout). | **Built 2026-12-14:** every hook starts through `tools/py.sh`, which tries `python3`, `python` and `py -3` by running them (the Store placeholder fails that), sets UTF-8 mode, and with no Python says so once at session start in a Soul project. The guard's Windows faults are fixed, and a commit or push typed in PowerShell is sent to the Bash tool. Run on Windows 11 with Claude Code 2.1.270: setup, the guard naming a private name at each commit, and a session with no Python. Not offered there: the hand-commit hooks. A vault link is a junction on Windows, so it needs no Developer Mode; checked live on Windows 2026-12-15. As planned: hooks find Python under Windows' names; guard those calls; then one real session on native Windows. macOS stays "should work, not tested". | ~1 day |
| 4 | No icon. The directory sets the listing icon once, at the first submission, and it cannot be changed later. | **Done 2026-12-15:** the owner chose a lantern with a wire handle and a glowing flame (navy, brass, pale glass, orange flame), drawn as a vector (`docs/icon/icon.svg`) and exported as a 1024 px PNG with rounded corners, 48 KB, at `.claude-plugin/icon.png`. `plugin.json` names it in its `icon` field, which is what the directory reads (added 2026-12-15; the [manifest reference](https://code.claude.com/docs/en/plugins-reference) says so, and `claude plugin validate` does not report it missing). That the icon cannot be changed later was not found on the official pages read that day: check it in the portal. As planned: the owner picks or approves a square PNG, 512–2048 px, under 2 MB, at `.claude-plugin/icon.png`. | owner |
| 5 | A network host is not declared: the secret guard runs `gh repo view` (api.github.com) at commit and push. | Declare `api.github.com` under `network.hosts` in `plugin.json`. | 10 min |
| 6 | In projects whose record is tracked in their own git (no vault, not kept local-only), a Mind refresh commits into the user's own repo, onto whatever branch is checked out — it can turn up in their pull request. (With a vault it commits to the vault, which the user set up for that; no change there.) | Record tracked in the project's git: update the file, say "commit it with your work", do not commit. Upkeep stays on. | 1–2 h |
| 7 | What users read is written in this project's in-house language: skill and hook descriptions use "the Body" and internal IDs (e.g. A032, F044). | **Built 2026-12-15:** skill descriptions, the hooks description and the messages hooks and tools print carry no internal ids; the end-of-turn check and the upkeep reminder are reworded ("[Soul · before you finish]", "the handoff file"). "The Body" is retired outside the philosophy book and the history files (each HISTORY.md, SYSTEM-VERSION.md); this repo's CLAUDE.md keeps it out. Record ids stay inside the skills, where they cite the reason for a rule. As planned: plain words in descriptions, the hooks description and messages to the user. | ~½ day |
| 8 | The secret guard is labelled "experimental", is on by default in Soul projects, and changes how git finds its hooks for the whole session (`pre-commit install` and `git lfs install` fail then; this row first named husky, whose install command works, checked 2026-12-14). Nothing tells a new user. | Keep it on by default; drop "experimental"; `/soul-init` says in one line what it does and how to turn it off; the README says the same. Added 2026-12-14: `/soul-init revisit guard` turns it off in one project (`guard: off`), and it is never on in a project that only keeps notes (`mode: notes`). | 30 min |
| 9 | The names other people's projects will depend on are not written down as fixed. | **Built 2026-12-14:** [ADR 0003](adr/0003-fixed-names.md) and `tools/test_names.py`; `/soul-workflow` is not on the list until the owner decides whether it stays, after the 4.0.0 merge and before the listing (the owner, 2026-12-15). As planned: write down that the `/soul-*` command names and the `.soul/` file names (`witness.md`, `ideas.md`, `handoff.md`, `plan.md`, `mind.md`, `settings.md` (`init.md` until 4.0.0; still read), `upstream.md`, `private-names.txt`) are fixed from listing on; what is inside them keeps changing, and new commands can still be added. A test that fails if a name changes. | 30 min |
| 10 | The first-run path has never been run end to end on a clean setup. | **Run 2026-12-15** (Claude Code 2.1.347, Sonnet, headless): the branch added as a marketplace and installed into a fresh profile; a project without Soul stayed silent and its git untouched; `/soul-init` asked one question (where the record lives), wrote the plan and one commit; a new session named the 10 rules and rule 3 from the rules copy alone; a Mind loads through `.claude/rules/soul.md`, which imports it once session start or `/soul-distill`'s first Mind writes that file again. Not run: an interactive session (the question box), install from GitHub itself, and a profile with no settings above the project folder (the owner's ~/.claude/settings.json was read as project settings). Claude Code loads no project files from its own temp folder, so a test there reads as "rules not loaded". As planned: install from the marketplace into a clean Claude Code profile, open a non-Soul project (expect silence), then run `/soul-init` and a second session (expect the rules and the Mind to load). Covers plan items PL20 and PL37. | ~2 h |

## Cheap fixes: do before submitting if quick

All done or checked on 2026-12-15:
- README: Python 3.8+, platforms, what the hooks do, and that `~/.claude/soul-private-names.txt`
  stays after uninstall. Done earlier in 4.0.0.
- Every hook in `hooks/hooks.json` has a `timeout`, the completion check's included. Done.
- LICENSE and manifest give the same author name. Done.
- `tools/test_codex_project.py` works on a temporary copy; `tools/test_eol.py` passes (PL12). Done.
- `tools/init-status.py` and an `AGENTS.md`-only project: already fixed by blocker 2's rules
  copy. Such a project is offered the repair (write `.claude/rules/soul.md`, take the old line
  out), not reported wired. Checked on a test project.
- Plans and `.ai/` (PL14): `operations/contract-reasons.md` now says working plans go in
  `.ai/` and the accepted `plan.md` is a store; the other mentions were already right.
- The owner's folder paths: replaced in `hooks/test_scope.py`, two specs and
  `operations/contract-reasons.md`. History files keep theirs.
- Full-tree private-name scan (`.ai/tools/namescan_tree.py`, every tracked file and every
  branch commit message): no private name. Its six matches are false: one name is also the title of a
  2023 research paper Soul cites, and another sits inside an ordinary English word. Re-run it on the final tree.

- **Scope was a text match** (moved here from *After release* by the owner, 2026-12-15): a
  project with any file named `witness.md` at its root, or a `CLAUDE.md` that mentions that
  name, turned Soul's hooks on, the secret guard included, without a word. Now that name
  counts only beside a real sign of Soul (`hooks/test_scope.py`, case 5).
- **The finish check is called a reminder** in rule 4, the README, the user guide and the
  plugin descriptions; `/soul-resume` says "project recognised", not "gate armed".

## After release

- **Deep reviews of six skills** (each is touched by a blocker, but deserves a full
  read): soul-init, soul-capture, soul-distill, soul-handoff, soul-workflow, soul-move.
- **Move incident history out of the skill bodies** into each skill's `HISTORY.md`
  (context cost on every run). 1–2 days.
- **Claude Code and Codex in one repo:** the two installs can run different rule
  versions; the Codex block, if Claude imports `AGENTS.md`, gives Claude-wrong
  instructions; the completion check's 45-minute pause is shared between the two tools.
- **Check that `.soul/events.jsonl`** (it holds session ids, local only) is git-ignored
  in projects without a vault.
- **Test Cowork** (the directory reaches it; hooks load there, whether Soul's Python
  hooks run is unknown) and **macOS**.
- **Open ideas** (all research, experiments or later features):
  - Records and the Mind: I027, I034, I037, I065, I088, I093, I100, I104, I106
  - Commands and workflow: I001, I002, I004, I010, I014, I022, I023, I058, I072, I081,
    I087, I089, I090, I094, I105, I107, I110, I111
  - Measurement and experiments: I005, I011, I040, I041, I042, I045, I046, I073, I074,
    I075, I077, I083
  - Wording and presentation: I009, I021, I025, I028, I050, I051, I052, I054, I056, I057
  - Distribution and other tools: I003, I019, I039, I043, I047, I091, I095, I097, I099
    (format review: plain markdown stays, see below)
  - Other: I016 (first-run noise; confirm in blocker 10's run and close), I020, I048,
    I053, I059, I060
  - Parked: I036 (settled by blocker 1), I064, I068
- **Plan items:** PL05 (wayfinder trial, waits on a question to the testbed project), PL08–PL11, PL17–PL19, PL24, PL26,
  PL28–PL30, PL32–PL34, PL36, PL38. (PL12 and PL14 are cheap fixes above; PL20 and
  PL37 are covered by blocker 10.)

## Decided not to do

- **Re-run `/soul-init` after every update** (keep pointing at the install folder):
  rejected; it breaks silently when a user forgets.
- **Paste the rules in through a session-start hook:** does not fit; on 2026-10-22 hook
  output reached the session only as a ~2 KB preview, and the rules are 6 KB.
- **Secret guard off by default:** no. The owner uses it daily; it stays on, explained.
- **Upkeep off by default for new users:** no. It stays on; only the auto-commit into
  the user's own repo changes (blocker 6).
- **List native Windows as untested:** no. It is made to work and tested (blocker 3).
- **Switch to `AGENTS.md` as the main instruction file:** not now. The reading code
  already handles both files, so it can be added later without breaking anyone.
- **Change the record format to JSON** (idea I099): no. Plain markdown is fixed with the
  file names (blocker 9).
- **Ask GitHub Support to delete pull request #1's old commits:** no. They hold the
  repo's history to 2026-12-07, which was public anyway; the 2026-12-11 fresh start was a
  tidy-up, not a leak.

## Still unknown

- Whether a directory install lands in a version-named folder the way a marketplace
  install does (inferred; blocker 1's fix works either way).
- Whether the name `soul-system` is free in the whole directory (it is not in Anthropic's
  marketplace as cached on this machine).
- How a directory reviewer treats Python hooks: the docs say a hook that runs a
  non-shell script is held for a person to review.
