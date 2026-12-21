# Codex host integration (experimental)

Read this file when running a Soul skill in Codex. Resolve the plugin root from
the loaded skill's path, two levels above its directory, resolving symlinks.
Keep the shared skill's substantive workflow and owner approval requirements.
The host-specific replacements below take precedence over Claude mechanics in
that workflow; they do not change the contract's obligations.

## Shared replacements

- Invoke skills as `$soul-system:soul-init`, `$soul-system:soul-capture witness`, etc. References to
  `/soul-*` in shared prose name those same skills. A loaded skill's directory is
  in the installed plugin; project records always belong to the working project.
- Read files with the available filesystem tools. **Ask in plain conversation
  text, one question at a time, then END YOUR TURN and wait for the reply.** Never
  choose an option yourself — not the recommended one, not a default — and never
  continue past a question in the same turn. In the first live run (2026-10-19)
  Codex listed the options and carried on, picking the recommended answers itself,
  including the git-tracking choice that `/soul-init` says cannot be defaulted.
  `AskUserQuestion` is a Claude tool name, not a requirement to call it in Codex.
- For **local Stage policy**, read the files Claude reads, in its order: root
  `CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md`, then a
  non-empty root `AGENTS.override.md`. The first **Stage:** line found is the
  stage (`init-status.py --codex` reads it so); a Stage kept in the gitignored
  `CLAUDE.local.md` is never asked again into a tracked file. A new stage goes in
  the **project policy file**: existing project `CLAUDE.md` if present, which keeps
  one policy when Claude and Codex share a project; otherwise root
  `AGENTS.override.md` if non-empty, else root `AGENTS.md`. Never
  replace `operations/CLAUDE.md`: that remains the canonical shared contract.
- A non-empty root `AGENTS.override.md` takes precedence over root `AGENTS.md` in Codex.
  Report conflicting policy declarations in these files rather than silently
  selecting a different stage. Obtain the owner's resolution before editing.
- Codex does not expand Claude `@` imports. Read the contract and Mind explicitly.
  Keep the existing root or `.soul/` record layout; resolve duplicate stores before
  writing. The managed startup instructions discover an existing Mind in either
  layout, so distillation requires no new Claude import in any project: for Claude
  Code, Soul's rules file `.claude/rules/soul.md` imports the Mind, and Soul writes no
  Mind line into `CLAUDE.md` or `AGENTS.md`.
  When retiring a Mind, retain the conditional startup instruction; remove only
  an obsolete explicit reference to the retired file. Leave an old Claude Mind
  import line in `CLAUDE.md` alone while its Mind exists: Claude's `/soul-init`
  moves it into the rules file.
- Existing `disable-model-invocation: true` skills have matching
  `agents/openai.yaml` policies. An explicit workflow handoff, such as init
  offering stage selection, can read the procedure; it is not authorization to
  choose or write a stage for the owner.
- Keep the approval boundaries: a finding and a distillation's major changes wait
  for the owner; a distillation's minor changes and an idea/witness capture are
  applied with an opt-out (`soul-distill`, `soul-capture`).
  Installation is not consent to create project records or change project
  policy. Session hooks do not perform those workflow writes.

## soul-init: Codex procedure

1. Verify and read `<plugin-root>/operations/CLAUDE.md`. Use the session's
   working directory as the adopting project. In the Soul System source repository,
   use its existing `AGENTS.md` and skip the wiring helper. If onboarding starts
   without a confirmed project directory, ask the owner to open the intended
   project and invoke `$soul-system:soul-init` there before making any changes.
2. Read the active project instruction and policy files. Run
   `python3 <plugin-root>/tools/codex-project.py show --project <project-root>`.
   It previews the portable managed block without writing. Show the preview if
   there is a change, including when replacing an old machine-specific path.
   Obtain the owner's consent and hold it until the shared setup plan is approved.
   When the block is already current, skip the wiring question and write.
3. Follow shared steps 0–6. Add `--codex` to every `init-status.py status`,
   `explain`, and `revisit` call. This leaves Claude's rules copy (which also
   imports the Mind) out of the Codex plan and keeps Claude's saved `import` answer on revisit.
   Honor stop items and resolve duplicate records before writing. Show each
   preliminary round in order. When `plan` is present, send its complete
   `plan.prompt` field verbatim as one message, then end your turn. It includes
   the settings table (in a project already set up; do not print `settings` apart then),
   the plan, any record question, and the final decision including **Not now**.
   Treat a record choice alone as an answer about storage. Wait for explicit
   **Use default setup** or **Use this setup** before applying the plan.
   Keep the existing record layout
   and shared answers in `.soul/settings.md`. Write Stage to the project policy file.
4. Once the owner approves setup and any required vault choices are resolved, run
   `python3 <plugin-root>/tools/codex-project.py wire --project <project-root>`
   if they approved that change. With no setup plan or pending question, the
   owner's approval of the wiring preview is sufficient. If instruction files
   change while waiting, run the preview again and get approval for any new
   target or block. If the owner declines setup, leave the pending changes
   unapplied. The helper updates only the managed block, preserves surrounding
   text, and stores no local contract path.
5. Run the helper's `status --project <project-root>` command. Check for
   `wiring: portable` and read an existing Mind explicitly. The reported contract
   path is diagnostic and comes from the installed plugin. Check the host's
   instruction size budget across the full chain. Restart to exercise startup
   delivery. Project wiring and access to the contract do not establish hook trust.
6. Review hooks in Codex using `/hooks` in the CLI or **Settings > Hooks** in
   desktop. Changed bundled scripts may require a new review after an upgrade.
   Without a demonstrated gate, use manual verification. Init does not configure
   hook trust or enable the Git secret guard.

## soul-resume: Codex wiring check

Run this check first, then follow the shared skill (it starts from `tools/brief.py`):

1. From context alone, perform the shared contract sentinel (rule count and rule
   3); do not read this report or the contract to manufacture a passing sentinel.
   If unknown, say startup loading is unconfirmed, then explicitly read the
   installed contract to repair this session. State that repair happened.
2. Run `python3 <plugin-root>/tools/codex-project.py status --project <project-root>`.
   If wiring is missing or legacy, offer `$soul-system:soul-init` to install the
   portable block with consent. Resume can read the contract from its own plugin
   root even when a legacy path is stale. In the Soul System source repository,
   verify the explicit pointers in its hand-authored `AGENTS.md`.
3. Locate the shared stores. Report ambiguity or missing records.
4. Separate **scoped**, **startup observed**, and **Stop demonstrated**. A
   `.soul/witness.md` or a Soul marker proves scope only (a root `witness.md` alone proves
   nothing: an ordinary file can have that name). This session's `Soul Codex SessionStart hook
   ran` context proves startup delivery. Only a live exercise after an edit and
   completion claim demonstrates Stop. An old event log is not proof; absent
   evidence means unknown/manual, not armed. Check enabled/trusted state in the
   host when available; do not fabricate that state from project files.

Report actual gaps concisely, then read the cursor and its pointers. Preserve the
shared rule that an inherited pointer is a claim to verify.

## Other host-sensitive workflows

- **soul-stage / soul-next:** use the project policy file for Stage, Phase,
  and placement. In an `AGENTS.md` policy file insert a new stage after the
  managed block or Register line; preserve the managed block itself. A stage is
  shared project policy, not a separate Codex-only stage.
- **soul-distill:** read the actual store layout rather than assuming root files;
  follow the shared curation procedure. Startup reads an existing Mind without
  an import. In a dual-tool project, Claude Code loads the Mind through
  `.claude/rules/soul.md`, or an old `CLAUDE.md` line until `/soul-init` moves it.
- **soul-prompt:** resolve the contract from the loaded skill's plugin root. Use a fresh agent
  with no inherited conversation if the host supports it, passing only the brief
  and file paths. If no such facility exists, report that context isolation is
  unavailable and leave a brief for a fresh session; do not imitate isolation by
  rewriting in the current conversation. A fork with inherited history fails this
  requirement.
- **soul-workflow:** `tools/dispatch.py` starts each worker as its own process (`claude -p`,
  `codex exec`); a `claude` row needs network access, so expect to approve a sandbox escalation (unverified).
  A Codex session started outside Claude Code has no `CLAUDE_CODE_SESSION_ID` (one
  started from a Claude shell inherits it), so its records carry no session id —
  view them with `delegation-check.py list` without `--session`. The verdict event's
  `delegation` counts are Claude-only for now: `hooks/codex.py` does not add them.
- **soul-move:** the memory step is Claude-only — it moves Claude Code's
  per-project memory folder. Whether Codex keeps per-project memory is not known
  (on the 2026-10 machine it has a memory database under `~/.codex`, not opened);
  skip the step and say so. `AGENTS.md` / `.codex/` count as project instructions
  in the wiring check and the dependency list.
- **soul-init (vault):** on WSL the `.soul` link is a Windows junction so that
  Windows-side tools can follow it, and on Windows without WSL it is a junction
  too; Codex itself was not tested through one,
  and `hooks/codex.py` adds no vault line at session start — run
  `tools/vault.py check .` by hand there (unverified, ADR 0001).
- **soul-discuss:** the source scan needs web search; where the host has none,
  say the scan is unrun and list what to look up, rather than citing from memory
  as if searched.
- **soul-debrief:** the page is one HTML file in the project's record, so it needs no
  publishing. If the owner asks for a separate checker and no fresh-context reviewer is
  available, say the check is unrun (untested under Codex).
- **soul-help:** describe Codex invocation and actual hook readiness; do not repeat
  the Claude guide's automatic-gate claim when hooks are untrusted or unexercised.
- **soul-handoff:** its step 1 list comes from a `!` command that Claude Code runs as the skill
  loads; Codex shows the command instead, so run `save.py --check .` yourself first, as the skill
  says. Preserve the shared cursor and provenance. When running in the
  Soul System source repo, route system lessons to its existing witness/ideas
  stores, not to an `upstream.md` aimed back at itself (known SOUL-187 gap).
- **Start page and promises:** the Codex adapter gives the start page (`tools/brief.py`) and the
  owner's promises (`.soul/promises.md`) once, at session start, and the promises again after
  a compaction. Claude Code also puts the promises beside every request; Codex does not, so
  re-read the list before a change that moves, removes or replaces something.
- **Upkeep:** the Codex adapter reports held Mind changes at startup. On a
  compacted session it reminds the model to re-read an existing `.soul/handoff.md`
  unless the project opted out with `upkeep: off`. That is one shared line in
  `.soul/settings.md`: it also runs Claude's upkeep Stop hook, the held-Mind note,
  `soul-distill`'s self-runs and `soul-handoff`, so `init-status.py --codex` asks
  Claude's upkeep question and only adds the compaction re-read to its choices.
  Claude's transcript-based
  Stop checks for a stale cursor, background work, cursor length, and Mind
  upkeep remain Claude-only. Use `$soul-system:soul-handoff` unasked after a summary, after a long
  stretch of work, before a long run you will not watch, and at the end of work. A helper agent is
  not handed the promises either: put the ones that bear on its task into its brief.

## Detector boundaries

Codex uses `hooks/codex.json`; Claude continues using `hooks/hooks.json`. Both call
the same scope predicate (whose `AGENTS.md`/`AGENTS.override.md` arm accepts only
wired-Soul markers, never a bare `witness.md` mention), completion-language
pattern, checklist, event emitter, reply classifier, and project cooldown. They
read different inputs: Claude scans the current turn's transcript, while Codex
matches the claim and the Verify reply against the Stop payload's
`last_assistant_message` only (observed in one live `codex exec` run, 2026-10-19), so a
claim or Verify line in an earlier message of the turn is missed. Codex emits the
verdict event only after its own block, once per turn, and none when the Stop
payload carries no reply. Codex tracks direct edit-tool events per session/turn and
fingerprints Git-visible content around Bash calls. Read-only shell commands do
not count merely because they ran, and editing an already dirty file still counts.

The shell detector requires the session directory to be the Git root. It excludes
ignored files, writes outside that directory, submodule content, and projects
without Git. It abandons shell fingerprints over 64 MiB of dirty/untracked content
or when Git cannot finish within its timeout. Concurrent external edits can be
attributed to the running Bash call. Direct edit invocations count conservatively,
including unsuccessful attempts. Tool paths without lifecycle hooks are not
covered. Missing event IDs or runtime failures fail open with a diagnostic.

The gate remains a reminder, not a security boundary or proof of verification.
Apply the completion discipline manually wherever automatic detection is absent.

## Sources and status

The original live CLI preview used `codex-cli 0.163.0`. Local marketplace
installation and discovery of the portable wiring package were checked on
`codex-cli 0.174.0`. See the official
[plugin packaging](https://developers.openai.com/plugins/build/plugins),
[hooks](https://learn.chatgpt.com/docs/hooks), and
[AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) guidance.
Treat client availability and trust behavior as version-dependent; see
`docs/specs/codex-plugin-investigation.md` for execution evidence and remaining gaps.
