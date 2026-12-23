# /soul-init — history

**Source:** Built by the Artificer as the Soul System's bootstrap command (the
`@import` installer). Brought into the repo under [[SOUL-F029]]; the root derives
from the skill's own location since SOUL-A022. **Adopted:** 2026-05-19
(repo-canonical 2026-05-22). **Status:** active.
**Amended:** 2026-10-19 (mining pass 2, SOUL-202) — repo visibility before the
tracking question; an existing store outside root/`.soul/`; the Mind import relative
to the importing file (F068).
**Amended:** 2026-10-20 (v2.10.0, SOUL-I070) — the experimental secret guard:
private names, optional hand-commit hooks (own hooks directory, never overwriting,
failing open loudly), the history sweep, push-protection status.
**Amended:** 2026-10-22 (v3.4.0, SOUL-I079) — the vault: check, re-link, the third
record answer, the move.
**Amended:** 2026-10-26 (v3.5.0, SOUL-218/219) — line endings (`tools/eol.py`); the
outside-files dialog in the bottom line.
**Amended:** 2026-10-26 (v3.6.0, SOUL-I082, SOUL-A030) — rebuilt as status →
questions → carrying out over `tools/init-status.py`: fixed wording, answers remembered
in `.soul/init.md`, a `no` final until `revisit`; the register question dropped.
**Amended:** 2026-11-06 (v3.11.0, mining pass 3, SOUL-234) — `vault.py sync` and
`link --also`; wiring in `CLAUDE.local.md`; `triaged` history scans; the hand pre-push
chains to Git LFS and a merged hook keeps its other lines; `.ai/` ignored by `layout`.
**Amended:** 2026-11-12 (v3.12.0, SOUL-A032) — the `upkeep` answer: on unless the
owner says off, asked once.
**Amended:** 2026-11-13 (v3.13.0, SOUL-I092) — a plan first: one dialog with the whole
setup (use, modify, explain, not now), answers held until go; the public question
dropped; the vault as two steps with no labels, a new vault made here, tags in
Obsidian's form (SOUL-I090 weighed one written round and did not take it).
**Amended:** 2026-12-07 (v3.14.1) — one closing line when plugin updates are off:
how to turn on Claude Code auto-update (Codex refreshes Git marketplaces at start, so
nothing there). The Body asked for it: the owner turns updates on; a plugin cannot.
**Amended:** 2026-12-08 (v3.19.0, PL22) — a bare `revisit` keeps the `plan:` line (it
is /soul-handoff's plan.md setting, not a question here, and forgetting it re-armed the
handoff's offer unseen); `revisit plan` forgets it.
**Amended:** 2026-12-08 (v3.20.0, SITE-WATCH's notes) — step 1: `status` can take
minutes on a large repo on a Windows drive, so run it once and reuse the output until a
step changes something; `layout`: `apply` untracks a tracked file it moves into `.ai/`
(the file kept; the old path's deletion staged for the owner's next commit).
**Amended:** 2026-12-08 (v3.21.0, SOUL-I107) — in a repo inside another Soul project (the
first parent folder whose `.soul` holds a record), ask once whether that project keeps
this repo's plan and cursor; recorded as `lead: <path>` or `lead: off`.
**Amended:** 2026-12-14 (for 4.0.0, ADR 0002) — the rules are a copy at
`.claude/rules/soul.md`, kept current at session start; no rules line goes into
`CLAUDE.md` any more, the question about it is gone, and `rules-copy.py migrate`
replaces a line an older run wrote (only Soul's own; a project's own
`operations/CLAUDE.md` import stays). Reverses "do not vendor a copy into the project".
**Amended:** 2026-12-14 (docs/release-decision.md, blocker 2) — step 5 adds a capture the
owner typed before the project was set up, which `/soul-capture` no longer saves by itself.
**Amended:** 2026-12-14 (docs/release-decision.md, blocker 8) — the report of a first setup says
in one line what the secret guard does; the guard is no longer called experimental.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 9) — the saved answers move from
`.soul/init.md` to `.soul/settings.md` (a repair, `init-status.py rename-settings`): the old name read
like setup instructions. Every Soul tool reads the old name where only that is there, and only
this skill renames it.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 8) — `/soul-init revisit guard`
turns the secret guard off in one project (`guard: off`, the owner's ruling). The setup never asks;
the report of a first setup names the command, and a bare `revisit` keeps the answer.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 2) — a project that only keeps
notes (`mode: notes`) gets a first setup that keeps its record: nothing is repaired before the owner's
go, then `init-status.py end-notes` takes the line out.
**Amended:** 2026-12-14 (for 4.0.0) — says when a Stage block has the rules from before 4.0.0, as an offer.
**Amended:** 2026-12-15 (for 4.0.0, the owner's ruling Q49) — a root `witness.md` alone no longer turns the
hooks on; the rules copy does.
**Amended:** 2026-12-16 (v4.1.0) — in a project already set up, every run first prints `settings`, a table the
tool words: each setting, its value now, its choices and the default. The owner ran `/soul-init` in several
set-up projects, saw only the unanswered setting, and picked *Modify setup* twice to see the rest: "it never
showed me all the options and so I was left with like not knowing what the default options were ... I need this
consistent." *Modify setup* now names what it opens. No table on a new project (the plan has every line) or
after `revisit <setting>` (its question has the choices).
**Amended:** 2026-12-18 (4.3.0, the owner's Q87-Q90) — a prompt hook shows every setting when the
owner types `/soul-init` (or asks about Soul's settings in plain words), before the session
answers: a session given the table went straight to the setup question without it (a website
project, 2026-12-17, Opus 5.5). The owner: "no scenarios in which the settings ... are not shown".
Claude Code shows a hook's message as plain text, so the hook's list is plain lines; the Markdown
table is look A (Q88): an emoji per setting, the other choices, ⭐ the default, ⚠️ what needs a look.
The hook skips the line-endings check (19.5 s of a 21 s status on a large repo on /mnt/d): 1.8 s.
Tested in an interactive session (Claude Code 2.1.352, Opus 5.5): the list showed before the dialog.
**Amended:** 2026-12-23 (PL57, the owner's Q142-Q144: "Yes") — every setting on one screen. Run live in Claude Code
and Codex with a picture of each step: the setup plan sat in a question's side box, which Claude Code took away
in 2.1.339, so the question was refused once and one of two runs never showed the plan it spoke
of; "line endings" was recommended but came unticked; good defaults had a warning sign; Codex needed seven
replies, and its list left out that the check of the AI's commits is off there. The owner: "We need to have all the options
visible. People need to know what's on and off and what the different options are when they turn on. And this can be
particularly important if we ever get more features". Now `tools/setup_list.py` holds every setting once; Claude Code draws it as a
panel (`hooks/panel.tsx`), Codex, the phone and older versions as a numbered list answered in one reply. Code writes
the plain answers; the skill carries out the rest from `go key=value …`. Gone: the plan, *Use default setup /
Modify setup / Explain a line*, the settings table with ⭐ and ⚠️ (look A, Q88), and the shell loop for the lead question, which
the tool now asks. The step at which Soul saves again can be set (`upkeep-step`, Q112). The reasons above that
speak of the plan are history; the rule they stand for is kept: nothing is written before the owner saves, and
no choice is made for them where only they can know.
