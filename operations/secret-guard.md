# The Secret Guard

git itself checks every commit and push the AI makes in a Soul project. Credentials
**block**; private names **warn**. Code: `hooks/secret-guard.py`; fence:
`hooks/test_secret_guard.py`; design: `docs/specs/2026-10-20-secret-guard.md` (SOUL-I070).

**On by default** in every Soul project under Claude Code (the owner's call, 2026-12-11,
`docs/release-decision.md`); under Codex it is an opt-in. It changes how git finds its
hooks for the whole session, so `pre-commit install` and `git lfs install` fail during a
session: run them in a terminal outside it. Read "Not covered" before relying on it.

The leaks in this system's own history came through text the AI wrote, not code: real
project names in record entries and in a commit subject (SOUL-169, SOUL-175, SOUL-178),
and a work email in commit author metadata (SOUL-151). The by-hand pre-push name scan
(mind item 6c) missed twice. Secret scanning itself is a solved problem, so the guard
wires in `gitleaks` and owns only what scanners miss: AI-written commit text and the
owner's private-name lists.

**Install gitleaks 8.19.0 or later** — the guard calls the `gitleaks git` subcommand,
added in v8.19.0 (2024-09-14; it replaced `detect`/`protect`). Tested with 8.30.1. Any
of (gitleaks README): a release binary from github.com/gitleaks/gitleaks/releases placed
on `PATH` (for example `~/.local/bin/gitleaks`), `brew install gitleaks`, or a source
build (`make build`). The Docker image does not serve: the hook needs a `gitleaks` on
`PATH`. Without it the credential check does not run and every commit says so.

**Needs git 2.31 or later** (environment config, `GIT_CONFIG_COUNT`, arrived in 2.31;
the wrappers also use `git config --show-scope`, 2.26).

## How it runs

git looks for its hooks in `core.hooksPath` when that is set. The guard sets it, for
every git the session runs, through git's environment config (`GIT_CONFIG_COUNT`,
`GIT_CONFIG_KEY_n`, `GIT_CONFIG_VALUE_n`).

### Claude Code

A `SessionStart` hook (`hooks/hooks.json`), when the session starts in a Soul project or
in a subfolder of a Soul repo:

1. writes the hook wrappers (below) into a read-only folder;
2. appends a few lines of shell to `$CLAUDE_ENV_FILE`, which Claude Code runs before each
   Bash command. The lines add one entry at the next free `GIT_CONFIG_COUNT` index (a
   count already set is respected; leading zeros are stripped; a count that is not a
   number is left alone and that command prints "NOT armed for this command"), add
   nothing when they run again, and arm only while the folder exists. They also export
   `SOUL_GUARD_SESSION` and `SOUL_GUARD_CWD` (the session's folder, used for scope);
3. **checks the result**: it runs the env file in a subshell and asks git for
   `core.hooksPath`. If git is older than 2.31, there is no env file, or git does not
   answer with the folder, it says "Soul secret guard NOT armed — <reason>".

`PreToolUse` on Bash re-checks the folder before every command (a couple of dozen small
reads). If a wrapper was changed or the folder is gone, it reinstalls it and says so in
one line; a plugin updated in place under an open session shows the same line, which names
an update as a possible cause. At session start wrappers from an older version are
refreshed without a message. It also gives two warn-only notices, and refuses a push of
every ref (below).

### Codex — opt-in

Codex has no env file, and a command rewrite is not used (it was built and dropped: Codex
judges a rewritten command as one script, so the owner's own command rules — such as a
forbidden `git push --force` — stop matching, and on Windows a POSIX prefix breaks every
command). To arm the guard under Codex, the owner adds this to `~/.codex/config.toml`,
with the folder Codex's SessionStart context prints (`$PLUGIN_DATA/soul-guard-hooks-<id>`):

```toml
[shell_environment_policy]
set = { GIT_CONFIG_COUNT = "1", GIT_CONFIG_KEY_0 = "core.hooksPath", GIT_CONFIG_VALUE_0 = "<folder>" }
```

Codex's config docs ("Shell environment policy") say `set` is applied after the automatic
`KEY`/`SECRET`/`TOKEN` exclusions and after custom exclusions, so `GIT_CONFIG_KEY_0`
survives; an include-pattern allowlist (`filters` with `"include"`, or `include_only`)
can still remove it — add the three names there if you use one. Same order in the source
(codex-rs `protocol/src/shell_environment.rs`, read 2026-10-20). Wrong if Codex changes
that order. If the shell Codex starts already has `GIT_CONFIG_COUNT` set, this replaces
it. It applies to every Codex session, Soul project or not; outside Soul repos the
wrappers only run the repo's own hooks. Untested inside a live Codex session; the fence
checks that these three variables arm git. Without the opt-in, Codex's SessionStart
context says "NOT armed under Codex" and prints the snippet. Codex's `PreToolUse` gives
the same notices as Claude Code's and never rewrites or allows a command. It blocks one
thing, as Claude Code's does: a push of every ref (below), passed to Codex as
`permissionDecision: deny`. That form is in the hook output schema inside codex-cli
0.163.0 (read 2026-11-12); it has not been run in a live Codex session.

**The opt-in is unconditional.** git, under Codex, then looks for hooks only in that
folder, in every repo. If the folder is gone (plugin data wiped, or the plugin
uninstalled with the config left behind), git under Codex runs **no hooks at all** —
not the guard, and not any repo's own hooks (git-lfs included). After a plugin update
the folder name changes (it is per plugin copy, below): the old folder keeps working
until the old plugin copy is deleted, then each guarded hook says "plugin path missing";
SessionStart says "NOT armed under Codex" with the new folder to put in the config.
**To undo the opt-in**, remove the three entries (`GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0`,
`GIT_CONFIG_VALUE_0`) from `set` in `~/.codex/config.toml` — do this before uninstalling
the plugin.

### The wrappers

One folder per plugin copy: `$CLAUDE_PLUGIN_DATA/soul-guard-hooks-<id>`, where `<id>` is
a short hash of the plugin copy's own folder (Codex: `$PLUGIN_DATA/…`; neither set:
`~/.claude/…`), with a `plugin-root` file naming that copy. Per copy because two copies —
a plugin update while another session stays open — sharing one folder rewrote each
other's pointer on every command (fourth review); separate folders cannot. **Read-only** after install, so a hook installer run inside a session
fails loudly instead of overwriting a wrapper. Each wrapper is marked as the plugin's
(line 2); install replaces or removes only marked files.

Once `core.hooksPath` is set git runs hooks only from there, so each standard hook name
that git runs on this side of a commit or push has a wrapper — five adopting projects
carry git-lfs `pre-push` and `post-*` hooks. Each wrapper:

1. For `pre-commit`, `pre-applypatch`, `commit-msg` and `pre-push` only: runs
   `secret-guard.py --git-hook <name>`. A credential stops git (exit 1) **before** the
   repo's own hook runs. If the plugin folder or `python3` is gone it prints "Soul secret
   check NOT running — plugin path missing; re-run /soul-init or restart the session" and
   carries on.
2. Then **always** runs the repo's own hook with the same arguments and input (`pre-push`
   gets git's ref lines on stdin), and git sees that hook's exit status. "The repo's own
   hook" is the last `core.hooksPath` set in the repo, global or system config — not the
   one the guard set — or else `<git-common-dir>/hooks`. A marked wrapper found there is
   never run (a copied wrapper would call itself).
3. **No hook of the repo's own** for `pre-push`, `post-checkout`, `post-commit` or
   `post-merge`, `git-lfs` installed, and `.gitattributes` naming `filter=lfs`: it runs
   `git lfs <hook>` with the same arguments and input, as LFS's own hook would. Inside a
   session LFS cannot write its hooks (the folder is read-only), and a push then skipped
   the upload: reproduced, the push passed and the remote got no LFS object (mining
   pass 3, SOUL-234). **Limit:** only the root `.gitattributes` is read; LFS rules kept
   only in a nested `.gitattributes` or in `.git/info/attributes` are not seen, and
   the upload is then skipped as before. A blocked credential stops the push before
   this step.

**No wrapper, on purpose** — so a repo's own hook of these names does **not run inside AI
sessions**:

- `reference-transaction` and `post-index-change`: they fire on every ref and index
  update. With a wrapper per call, on /mnt/d a 30-commit rebase went from 11.6 s to
  30.4 s and fetching 200 tags from 4.9 s to 16.3 s (third review's measurement).
- `push-to-checkout`: its existence replaces git's own `updateInstead` worktree update.
  It costs nothing to omit: on a push to a local repository git clears
  `GIT_CONFIG_COUNT` before the receiving side runs (checked on git 2.43), so the
  receiving repo never uses this folder.

**Hook installers inside a session.** `git lfs install|update|track`, `pre-commit
install`, `lefthook install`, `husky`, or `git config … core.hooksPath` get the notice
"run hook installers outside an AI session — inside it, git's hooks path points at the
Soul guard". An installer that writes into git's hooks path hits the read-only folder and
fails; `pre-commit install` refuses on its own when `core.hooksPath` is set. Run them in
a terminal outside the session.

**Cost**, measured on /mnt/d (WSL drvfs, where the adopting projects live; 2026-10-20,
gitleaks 8.30.1, gh answering instantly; commit rows are the median of 7 runs, rebase and
fetch single runs; "session" = the env file sourced):

| Operation | Repo | Without | Session |
|---|---|---|---|
| add + commit one file | Soul repo | 0.36 s | 1.72 s |
| add + commit one file | non-Soul repo | 0.35 s | 0.92 s |
| rebase 30 commits | Soul repo | 12.05 s | 16.38 s |
| fetch 200 tags | Soul repo | 5.46 s | 5.86 s |
| git status | either | 0.11–0.12 s | 0.12 s |

A non-Soul commit still pays for Python starting twice (pre-commit, commit-msg) to check
scope. **Every Bash command** also pays for the `PreToolUse` hook, wherever the plugin is
installed (it starts Python, checks scope and, in Soul projects, the wrapper folder): the
fourth review measured 0.19–0.20 s per command on /mnt/d and 0.155 s on ext4, once, on
this machine.

### What this covers

Anything that ends in git running a hook in the session's environment: any shell form
(subshells, `cd` inside `$( )`, `pushd`, comments, line continuations, heredoc messages),
git aliases, `GIT_DIR`/`GIT_WORK_TREE`, files made by the same command, `commit -a` and
pathspecs (git hands the hook the index it will commit), `git am`, scripts and tools that
call git (`bash release.sh`; `gh repo create --push` should be covered too, because it
runs `git push`, but no test has run it). The fence drives real git through each of the
forms that broke the earlier command-parsing build.

**Scope:** a repository is checked when its top folder is a Soul project (the completion
gate's scope test), or when the session's own folder lies inside it and is one.
Elsewhere the wrappers only run the repo's own hooks. A linked git worktree with no sign of
Soul of its own goes by its main checkout. A project that only keeps notes (`mode: notes`
in `.soul/settings.md`, `/soul-capture`'s *Just keep notes*) is not a Soul project here: no
session is armed there, no commit is checked, and nothing is said. When that line turns up
in a project that did use Soul (a pull, a hand edit, the AI), it is said: at each commit
and push of a session already armed there ("Soul secret guard: off for this repo (mode:
notes in its Soul settings), not checked"), and at session start while Soul's rules file is
still there.

## What it checks

| Hook | What | Source | Repos | On a hit |
|---|---|---|---|---|
| pre-commit, pre-applypatch | Credentials in the staged changes | `gitleaks git --pre-commit --staged` | all Soul | **block** |
| pre-commit, pre-applypatch | Private names in added lines and staged paths (new empty files and renames too; deletions skipped); author/committer email | the name lists | public only | warn |
| pre-commit, pre-applypatch | A name-list file staged (not when it is being deleted) | path match | all Soul | warn |
| commit-msg | Credentials in the message (the text git will keep) | `gitleaks stdin` | all Soul | **block** |
| commit-msg | Private names in the message — `#` lines too when git keeps them (`-m`/`-F` without an editor, or `commit.cleanup` whitespace/verbatim/scissors) | the name lists | public only | warn |
| pre-push | Credentials in the commits being sent: their changes | `gitleaks git --log-opts=…` | all Soul | **block** |
| pre-push | Credentials in those commits' messages and in the messages of annotated tags being pushed | `gitleaks stdin` | all Soul | **block** |
| pre-push | Private names in those commits' diffs, paths and messages; author/committer emails | the name lists | public only | warn |

**What other commit commands get checked** (git 2.43, checked by hand 2026-10-20):

- **Merge:** git runs `commit-msg`, so the merge commit's **message** is checked when it
  is made; its contents are checked at push. `pre-merge-commit` is deliberately not
  guarded: a merge (a `git pull`) brings in commits that may already be public, and
  blocking it for a remote's existing credential would break ordinary git.
- **Cherry-pick, revert, rebase:** git runs no commit hooks for them — also with
  `cherry-pick -e` and `revert -e` — so contents and messages are checked at push. The
  exception: a `rebase -i` *reword* runs `pre-commit` and `commit-msg`. (Sixth review,
  git 2.43.) Messages are checked at push either way.
- **`git am`:** the contents are checked at `pre-applypatch`; the commit messages only at
  push (git runs `applypatch-msg` there, not `commit-msg`, and the guard does not use it).

**Which commits a push sends:** for each ref line git gives the hook, the local commit
minus the remote's old tip (when this repo has it — one `git cat-file --batch-check` for
all lines); for a new branch, or an old tip this repo lacks, minus everything already on
that remote's tracking branches — but only when they describe the push target. They come
from the remote's **first** `url` (git fetches from it), while a push goes to every
`pushurl` or, with none, to every `url`. So, by name, a remote counts only with exactly one
`url` and no `pushurl` other than it; by URL, only when the URL equals a remote's first
`url` as `git remote get-url` reports it. Everything else is a **first push** (below).
Erring toward checking, as the owner decided for first pushes.
Deletions send nothing. The ranges are combined into one scan; excluding commits already
on the target remote removes nothing that is being sent. No path ever goes into the
scan's range options, so a space in a URL cannot break it. Annotated tags are followed
through tags that point at tags (up to 10 deep; deeper, or an unreadable tag object,
says NOT checked), and every tag message on the way is scanned. A ref that names a
**blob or tree** — an annotated or lightweight tag to one, the end of a tag chain, or a
raw object id pushed to a ref — is **not scanned**; the push says so in one line:
"NOT checked — <ref> points at a <blob|tree>; only commits and tag messages are scanned
on push. Do not push it until its content has been checked." (A raw id is labelled
`object <id> -> <ref>`; control characters in a name are shown as escapes.) The messages
of the annotated tags on the way are still scanned and block on a credential.
**Visibility** is judged for the URL git actually pushes to.

**First push to a new remote** — a backup mirror, `gh repo create --push`, a remote with
no tracking branches yet, a remote whose `pushurl` points elsewhere (or has two), a
remote with several `url` lines (the extra ones are push-only mirrors), or a URL that is
no remote's first `url`: nothing is known to be there, so **all history is checked** — even commits already on another remote such as a private origin — and an old
credential —
even one rotated long ago — blocks the push. That is the owner's choice (2026-10-20): the
block message says it was a first push, and the owner clears a rotated credential by
approving its fingerprint in `.gitleaksignore`.

**Public** means `gh repo view <owner/repo> --json visibility` says PUBLIC for the
remote's GitHub URL. Cached per repo and URL for the session, in a per-user folder under
the temp directory that must be owned by you and closed to others (otherwise there is no
cache and `gh` is asked each time). No `gh`, a non-GitHub URL, any `gh` error, or `gh`
not answering within 5 s counts as possibly public, so the name checks run.

**Time:** about 60 s per hook run (`SOUL_GUARD_BUDGET` overrides). A slow child is killed
with its whole process group, also on Ctrl-C or SIGTERM. On time-out the guard keeps
what it already found — a credential already found still blocks — and says what was not
fully checked.

## The name lists

- `~/.claude/soul-private-names.txt` — user level, outside every repo: clients,
  employers, work email. Created with a header comment the first time the guard runs
  without it, and the guard says so in one line.
- `.soul/private-names.txt` — optional, per project, gitignored by `/soul-init`.
- In the Soul System repo only (`operations/CLAUDE.md`, `SYSTEM-VERSION.md` and
  `.claude-plugin/plugin.json` named `soul-system`, all at the repo root — public,
  tracked files, never the record, which is private under `.soul/`): column 2 of
  `registry/NAME-MAP.md`, backticked identifiers. Every clone and linked worktree
  counts as the source repo too. A linked worktree reads the main worktree's map; a
  copy without one (a clone) says "NAME-MAP names are NOT checked". After a `→`, an
  identifier shaped like a codename (upper case with a hyphen, such as `PLANT-BOP`
  or `REF-07`) is the replacement side and is skipped; any other identifier there
  still counts as a name. Rows holding identifiers that do not parse as
  `| REF-nn | … |` are counted and
  reported. Hits show the REF id only, and the guard never prints a NAME-MAP name
  anywhere: any printed word containing one (a file path segment, a gitleaks File field,
  the repo folder's name) becomes `[REF-nn]`.

Format: one entry per line. A line starting with `#` is a comment; a `#` later in a line
belongs to the entry, so `C# Guild` stays whole. Blank lines are ignored. Matching is
literal, case-insensitive and **whole-word for every entry**: letters and digits make up
words, and anything else — space, hyphen, dot, slash, underscore — separates them. So
`Acme` matches `docs/acme-notes.md` but not `acmeist`. (Substring matching warned on
ordinary prose: one NAME-MAP identifier sits inside a common English word in this repo's
own tracked files.) An optional `=>` names the replacement the warning suggests. A line
starting `!` is an **allowed phrase**: it is masked (case-insensitively, from every list)
before names are matched, so an intentionally public phrase that contains a listed name —
a published citation, say — does not warn, while a bare use of the name elsewhere still
does:

```
# clients
Example Client Ltd => CLIENT-A
dev@employer.example
!Example Client Ltd v. State (2019)
```

A warning shows the matched entry, where it occurred (file, commit message, author email,
or which outgoing commit) and the suggested replacement — never the surrounding line.
Names never block: SOUL-175 recorded the owner choosing review over a mechanical
forbidden-strings guard, and that ruling stands.

## Overrides

- **A credential false positive is cleared only by the owner** approving its fingerprint
  as a line in `.gitleaksignore` at the repo root (gitleaks' own file, committed, so it
  shows in review). The block message prints each fingerprint. The AI never adds an entry
  on its own, and never bypasses the hook (contract rule 8). Inline `gitleaks:allow`
  comments are ignored, so editing the file being committed cannot clear a finding.
  A credential in a **message** gets a fingerprint of the form
  `message:<rule>:<16 hex>` (a hash of every line of the finding, first to last — it names
  the finding without the value; the same finding gives the same id at commit and at
  push). Rewording the message
  (`git commit --amend`, or a rebase) is usually better than approving it.
- While `.gitleaksignore` or `.gitleaks.toml` on disk differs byte-for-byte from HEAD's
  copy — untracked, ignored, skip-worktree, modified or staged — every check says so: its
  entries already apply but are not in review yet. `$GITLEAKS_CONFIG` or
  `$GITLEAKS_CONFIG_TOML` being set is reported the same way.
- A real credential: remove it from the change, rotate it, and keep it out of history.
  History surgery follows mind items 6(b) and 6(d).

## Failure modes

A credential may get through only visibly. Each of these lets git continue and says so
in one line:

- **gitleaks not installed:** "credential scan NOT running — gitleaks not installed" on
  every commit and push, plus one `soul.secret_guard.unavailable` event in
  `.soul/events.jsonl` per repo per session (per day for commits made outside a session),
  so the record shows it without one line per commit.
- **gitleaks error:** "credential scan … FAILED — NOT checked". gitleaks exits 0 when its
  own git call fails (a bad range, a corrupt index), so the guard reads its error output
  (never printing it) rather than trusting the exit code.
- **A push range it cannot resolve:** "could not resolve the outgoing commits … NOT
  checked".
- **Out of time:** "timed out — this git … was NOT fully checked"; findings so far stand.
- **Plugin folder or python3 gone:** the wrapper's "Soul secret check NOT running" line;
  the repo's own hook still runs.
- **Wrapper folder changed or missing:** reinstalled before the next Bash command, with a
  one-line notice (Claude Code; Codex's PreToolUse does the same).
- **Any guard error:** "skipped — NOT checked" (a credential already found still blocks).
- **The session could not be armed** (git older than 2.31, no `$CLAUDE_ENV_FILE`, git not
  answering with the folder after the env file runs): "Soul secret guard NOT armed —
  <reason>" at session start.

**Bypass notice.** A command that stops git running hooks or removes the setting —
`--no-verify` (git accepts it from `--no-veri`; the notice matches down to `--no-v`),
`git commit -n`, `-c core.hooksPath` on the command line, `GIT_CONFIG_COUNT` /
`GIT_CONFIG_PARAMETERS` / `GIT_CONFIG_KEY_` in the command, `unset GIT_CONFIG…`,
`env -i`, setting or unsetting any `SOUL_GUARD_*` variable (`SOUL_GUARD_BUDGET=0` makes
every check time out) — gets "Soul secret guard: this command bypasses git hooks — NOT checked" from
`PreToolUse` (both hosts). It is a warning on the command text; it cannot block, and it
can fire on a message that merely mentions such a flag.

**A push of every ref is refused.** `git push` (or `git.exe push`) with `--all`,
`--branches` (git's other name for `--all`), `--tags` or `--mirror` is refused by
`PreToolUse` (both hosts) in a Soul project. git also takes any unique start of an
option, so `--al`, `--b`, `--ta` and `--m` (and longer starts) are refused too; `--a` and
`--t` are not, because git itself rejects them as ambiguous (checked by real pushes to a
temp repo, git 2.53, 2026-11-12). The message names the by-name forms:
`git push origin <branch>`, and for a tag `git push origin refs/tags/vX.Y.Z`. git hands
the `pre-push` hook only the refs, never the flag, so git's own check cannot tell such a
push apart. A ref pushed by mistake to a public remote cannot be taken back (mind item
6(d)), and this repo's own `git push --tags` made a private tag public (SOUL-208). The
owner chose to block, not warn (2026-11-12). `--follow-tags`, `--no-tags`, `--atomic`,
`--thin` and `git fetch --tags` are not refused.

It reads the command text. The bypass notice can afford a false hit, since it only
warns; a false hit here blocks the command. So only git at a command position counts —
`git`, `git.exe` or a path ending in `/git` (`/usr/bin/git`):

- where: the start of the command, or after `;`, `&&`, `||`, `|`, `&`, `(`, `$(` or a
  newline;
- after any of: `VAR=value`; the shell words `then`, `do`, `else`, `if`, `elif`,
  `while`, `until`, `{`, `!`; and the wrappers `time`, `env`, `nice` (`-n N`),
  `nohup`, `timeout N`, `command`, `exec`, `sudo`, `xargs`, given without options;
- with any global options before `push`, quoted values included
  (`git -C "$repo" push`, `git.exe -C 'D:\x' push`, `git -c k='a b' push`,
  `git --git-dir p push`). A backslash-newline counts as a space.

Inside quotes, `;`, `&`, `|`, `(`, `)`, newlines and backticks are text, so a quoted
or Markdown-style mention passes: ``grep '`git push --tags`' file``,
`git commit -m "refuse every-ref pushes (git push --all, --tags)"`, a `gh pr create
--body` text. Still refused, though only text: a heredoc body line that starts with
`git push --tags`, and a trailing comment such as `git push origin main # not --tags`.
The message gives the way out: write the text to a file with the editor or Write tool
(not a shell heredoc) and use `git commit -F <file>`, or reword it.

## Turning it off in one project

The guard is on in every Soul project. `/soul-init revisit guard` asks about it, and *No*
writes `guard: off` in that project's `.soul/settings.md` (`.soul/init.md` in a project not
yet renamed). It turns off the guard and nothing else (the owner's ruling, 2026-12-14).

- **A session that starts in that project** is not armed. git's hooks path stays the
  repo's own, so `pre-commit install` and `git lfs install` work; there are no notices and
  no refusal of a push of every ref. One line says so at the start: "Soul secret guard: off
  in this project (guard: off in .soul/settings.md)." That session is unarmed
  **everywhere**: a commit it makes in another Soul project is not checked either, and
  nothing says so there. Start a session in the other project to have it checked.
- **A session that started elsewhere** and commits or pushes in that repo: the wrapper
  skips the check, prints "Soul secret guard: off for this repo (guard: off in
  .soul/settings.md), not checked", and runs the repo's own hook as always.
- **Switched during a session:** every commit and push reads the answer again. Turned off,
  the next commit prints that line, but git's hooks path stays the guard's until the
  session ends. The notices and the refusal stop at once, in other projects too when the
  answer changed in the one the session started in; commits and pushes there are still
  checked. Turned on again in a session that started with it off, it checks from the
  next session.
- **The hand-commit hooks** go by the same answer and print the same line.
- **Which file counts:** the one at the repo's top folder when that is a Soul project; else
  the one of the Soul project the session started in, when that is a subfolder of the
  repo. A linked worktree with no `guard:` line of its own goes by its main checkout's. A
  `.soul` that links to a vault is followed. The vault repo itself is not a project: no
  answer in it turns the guard off there.
- **Only an exact `off` counts.** A typo, another word, or a file that cannot be read
  leaves the guard on, and `/soul-init` says when a recorded value is not understood.
- **Codex:** the session start says the "off in this project" line instead of how to arm
  the guard. With the opt-in in its config, commits and pushes there print the "off for
  this repo" line.

## Not covered

- **A project with `guard: off`** (above). The AI could write that line itself, and a
  cloned repo can bring it along when its `.soul/` is committed. Nothing prevents either:
  the line at session start, and at every commit and push from a session that started with
  the guard on, is what makes it visible. If you see it and did not choose it, run `/soul-init revisit guard`.
- The session that runs the first `/soul-init`. The guard is armed at session start, and
  that came before the project used Soul: its commits are not checked, and nothing says
  so. The next session is covered.
- Commits and pushes after any of the bypasses above: a bypass is **visible, not
  prevented** (the notice is a warning on the command text; any mention of
  `SOUL_GUARD_` in a command draws it). The wrapper itself ignores a `SOUL_GUARD_ACTIVE`
  value set from outside: it clears it, runs the check, and sets it again — to
  `hook:folder:its own process ID` — only after the check passed. It then execs the
  repo's own hook, so a `/soul-init` hand hook skips a second run only when that ID is
  its guard's direct parent. A forged value made with `exec git` does not match (git
  then has the shell's ID, but git is the hook's parent, not the guard's) — but a forged
  value CAN match if someone guesses the hook's process ID: the sixth review did, in 1–2
  of 5 tries, on a hand commit with no session. The bypass notice is the backstop. The check uses only the parent process ID (no `/proc`); tested on Linux. On
  macOS it should behave the same. Under Git for Windows the shell's `$$` is an MSYS
  process ID that Python may not see, so a hand hook could run the check twice inside
  sessions — slower, not a hole. Both are **reasoned, not run**.
- A re-push of a commit the owner deleted on the remote, while this repo still has a
  stale remote-tracking ref holding it: the push range excludes it as "already on the
  remote". Remedy: `git fetch --prune` before pushing.
- Submodules and nested repositories inside a Soul repo: a commit inside one is checked
  only if that repository is itself in scope.
- A commit made with an editor and `--cleanup=verbatim` on the command line: git keeps
  `#` lines, but the hook cannot see the flag and strips them before the name and
  credential checks (`commit.cleanup=verbatim` in config is seen). The push check reads
  the full message, so a credential there is still caught at push.
- Codex after the opt-in's folder is gone: no hooks at all run (see the Codex section).
- **Blob and tree content pushed under a ref** (a tag to a blob or tree, a raw object id):
  said as NOT checked, never scanned. Pushing one takes deliberate plumbing
  (`git hash-object -w`, then `git tag`). Two scanners were built and dropped (owner's
  call, 2026-10-20): a printed by-hand command kept growing traps — subfolder scope, the
  tree's own attributes, a config carried in the tree, allow comments, path-only rules —
  and an in-process scan missed path-only rules (a `cert.p12` passed), could let one
  finding span two files and name the wrong one, and ran out of time and memory on many
  paths to one blob.
- **Built-up names evade the bypass notice** — it matches command text, so
  `v=SOUL_GUARD; export ${v}_BUDGET=0`, `v=GIT_CONFIG; unset ${v}_COUNT; git commit` or
  `k=core.hooks; git -c ${k}Path=/x commit` draw no notice. Only the budget case stays
  visible in the output ("skipped (GuardTimeout) — this git … was NOT checked", checked
  2026-10-20); the other two committed a key **silently** in the seventh review. For
  public repos, GitHub push protection (below) is the backstop; for private repos there
  is none beyond review.
- Sessions that started before the plugin was installed or updated: restart them.
- Codex, unless the owner opted in (above).
- git run by something other than the Bash tool (an MCP server, an IDE, an editor's git
  panel): they do not get the env file.
- Windows-side `git.exe` started from WSL: Linux environment variables reach Windows
  programs only through `WSLENV`, which the guard does not set.
- **`/soul-init`'s hand hooks under Windows git.** A WSL project pushed with Windows git
  (`git.exe`, Git for Windows) runs the hand `pre-push` in Git for Windows' shell, which
  cannot run the WSL guard. The hook then says "Windows git cannot run the WSL guard —
  this git pre-push is NOT checked" (a hand commit made with Windows git says the same
  for its hook). Before, it told the owner to re-run `/soul-init`, which repairs
  nothing: from WSL the hook's path is fine (MODEL-LIB, 2026-11-10; on that machine
  networked git goes through Windows git, so every push there was unchecked). A bridge
  through `wsl.exe` is untried: whether the working folder, git's input and gitleaks
  come through intact is unknown. It waits for a reproduction on such a machine.
- **Pushes of every ref the refusal does not see:**
  - a push run outside an AI session (a terminal, a script, an IDE);
  - a push inside another shell's text (`bash -c 'git push --tags'`), inside backticks
    (`` x=`git push --tags` ``), or inside a double-quoted `"$(…)"`;
  - a wrapper given options: `sudo -u x git …`, `env -i git …`, `timeout -k 5 60 git …`;
  - a refspec glob such as `git push origin 'refs/*:refs/*'` or `'refs/tags/*'`, which
    sends as much as `--mirror` or `--tags`;
  - a remote configured with `mirror = true` or a `remote.<name>.push` refspec: a plain
    `git push backup` then sends them;
  - a git alias, or a built-up command (`cmd=git; $cmd push --tags`).
- git run in Claude Code's PowerShell tool: PowerShell never runs the env file, so git there
  has no Soul hooks. The guard refuses a `git commit`, `push` or `am` typed there, when the
  folder it runs in or the session's start folder is a Soul project, and names the Bash tool
  instead. A git alias, or a script that runs git, still gets past it.
- Commits you make yourself on Windows without WSL: `/soul-init` does not offer the
  hand-commit hooks there. The guard itself works there inside AI sessions, with Git for
  Windows and a real Python (run 2026-12-14 on Windows 11, Claude Code 2.1.270: it armed and
  named a private name at each commit; the credential check was not run there, because
  gitleaks was not installed).
- A repo's own `reference-transaction` and `post-index-change` hooks, inside AI sessions.
- **Unknown:** whether subagents' Bash commands get `$CLAUDE_ENV_FILE` (the hooks docs do
  not say); the opt-in under Codex on Windows (git for Windows would get a hooks path to
  shell scripts — untested).
- Commits made outside an AI session, unless `/soul-init`'s optional hand-commit hooks are
  installed (they run the same checks from the repo's own hooks folder and stay quiet when
  a session's wrapper has already run them).

## The backstop: GitHub push protection

GitHub secret scanning and push protection are free on public repositories. Repository
push protection is on by default for personal public repos created since 2024-03-11, and
user-level push protection is on by default for pushes to public repos (GitHub changelog,
as recorded in the design spec's Anchors). Wrong if GitHub changes those defaults —
re-check before relying on them. Push protection sees only what reaches GitHub and knows
nothing of private names; the guard is the earlier, local layer.
