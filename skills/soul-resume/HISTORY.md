# /soul-resume — history

**Source:** Built by the Artificer as the twin of `/soul-handoff`
(docs/specs/2026-05-21-soul-handoff-design.md); the resume half of the context-limit
handoff (SOUL-I007). **Amended:** SOUL-A023 (2026-07-16) — resolve-and-report-misses,
from F061 (the unresolvable pointer is the one most in need of resolution).
**Amended:** 2026-10-19 (mining pass 2, SOUL-202) — step 0 gains the Mind-loaded
check; step 2 treats inherited gates/next steps as claims (F067) and lists what
landed after the cursor; step 3 puts the cursor's `UNCONFIRMED` ids to the Body
(F065). **Amended:** 2026-10-22 (v3.4.0, SOUL-I079) — step 0 gains the vault-link
check. **Amended:** 2026-11-05 (v3.9.0, SOUL-A031) — model-initiated captures are
appended accepted with an opt-out; the unconfirmed mark and the ratify step are
retired, so step 3 names the cursor's `NEW ENTRIES` in one line instead of asking
(SOUL-I085). **Amended:** 2026-11-05 (v3.10.0, SOUL-I086) — step 2 suggests
`/soul-debrief` once when an unattended run has results since the cursor.
**Adopted:** 2026-05-21. **Status:** active.
**Amended:** 2026-11-13 (v3.13.0) — `☀  ` starts the line naming the cursor's `NEW ENTRIES`.
**Amended:** 2026-12-07 (v3.15.0, SOUL-I098) — the cursor's `PLAN:` line is resolved like
any pointer; no plan block (the Body, Q19).
**Amended:** 2026-12-07 (v3.16.0, SOUL-I101) — a plan kept outside Soul is named as outside,
not run through plan-status, and a link is not fetched.
**Amended:** 2026-12-08 (v3.21.0, SOUL-I107) — a `lead:` line: read the lead repo's cursor
and plan (say which; its relative paths read from the lead's folder), and this repo's own
witness tail.
**Amended:** 2026-12-14 (for 4.0.0, ADR 0002) — the rules are a copy at `.claude/rules/soul.md`: the
wiring check says why it might not be loaded (`rules-copy.py status`), and the gate list
names it.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 9) — the saved answers file is
`.soul/settings.md`; `.soul/init.md`, its older name, is still read.
**Amended:** 2026-12-14 (for 4.0.0) — no wiring check in a project that only keeps notes (`mode: notes`).
**Amended:** 2026-12-15 (for 4.0.0, the owner's rulings Q49 and Q51) — "Gate armed?" is now "Project
recognised?", and a clean check says "rules loaded, project recognised", not "wiring ok": the check
reads files, so it cannot say a hook has run (found by an outside review). A root `witness.md`
alone no longer counts.
**Amended:** 2026-12-22 (4.4.0) — the start page (`tools/brief.py`) does the reading before the first message; the full earlier text is in `details.md`.
