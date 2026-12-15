# /soul-help — history

**Source:** Built by the Artificer for SOUL-I015 as a command roster; reframed at the Cut
(→1.0, 2026-06-08) into a Soul-System intro / onboarding entry point. Generates the command
list from the live directory so it cannot drift. **Status:** active.
**Amended:** 2026-12-14 (for 4.0.0, ADR 0002) — says where the rules sit in a project.
**Amended:** 2026-12-14 (for 4.0.0, docs/release-decision.md, blocker 9) — the saved answers file is
`.soul/settings.md`; `.soul/init.md`, its older name, is still read.
**Rewritten:** 2026-12-14 (the owner's skill review, Q27-Q28) — a welcome page for new users.
Run in an empty project, the old one listed 8 of the 15 commands: it read the list from the
plugin's own folder, and Claude Code refused that read. It also named `findings/` and
`amendments/`, which projects do not have, and one run made up a command name. The list is
now written in the skill, grouped by when you need it, and `tools/test_help.py` fails when a
command is missing. The first line depends on whether Soul is set up in the project. Links go
to the public repository, because a user cannot easily open the plugin's folder.
**Amended:** 2026-12-15 (for 4.0.0, the owner's ruling Q49) — a `witness.md` in the project's main folder is
no longer taken as a sign that Soul is set up; the hooks do not take it either.
