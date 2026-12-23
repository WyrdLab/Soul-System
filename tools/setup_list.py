"""Every Soul setting, once: the table all of these are drawn from.

    the panel in Claude Code            hooks/panel.tsx, through `init-status.py list --json`
    the text list (Codex, the phone)    init-status.py's prompt hook and `list`
    the explanations and the page       `init-status.py explain`, docs/setup-choices.md

A new setting or an always-on feature is one entry here. tools/test_setup_list.py fails when a
hook runs, or a saved answer exists, that no entry names.

The owner, 2026-12-22: "We need to have all the options visible. People need to know what's on and
off and what the different options are when they turn on. And this can be particularly important if
we ever get more features". Before 4.5 the options were spread over up to seven steps.

This file holds words and rules only; what a project has now is init-status.py's to find out.
A "view" is what it hands over: see render().
"""
import re

GROUPS = (("notes", "NOTES"), ("safety", "SAFETY"), ("project", "PROJECT"))

# key: the word in .soul/settings.md, which never changes. old: the names up to 4.4, still taken by
# `revisit` and `record`. choices: (value, label, what it does), in the order of their letters.
# default None: never chosen for the owner. codex: what is different there.
SETTINGS = (
    {"key": "record", "group": "notes", "name": "Where the notes live", "old": ("record",),
     "what": "Soul keeps this project's decisions and ideas in a few files.",
     "choices": (
         ("git", "In git", "Saved with the code. Anyone who can read the repo can read them."),
         ("vault", "Private vault", "A private repo of yours for the notes of all your projects. "
                                    "The project keeps only a link."),
         ("local", "This computer", "In this folder, never published. One copy, no backup.")),
     "default": None,
     "more": "Soul never picks this for you, unless GitHub says the repo is private: then In git is "
             "picked and you can change it. A private vault adds two questions: which vault, then a "
             "yes to the move."},
    {"key": "upkeep", "group": "notes", "name": "Save by itself", "old": ("upkeep",),
     "what": "Soul saves where you stopped, so the next session can go on from there.",
     "choices": (
         ("on", "On", "In long sessions Soul saves where you stopped, and tells you in one line."),
         ("off", "Off", "Nothing is saved until you type /soul-handoff.")),
     "default": "on",
     "more": "On also makes small updates to the project notes. A no undoes either one.",
     "codex": "Codex has no reminder in the middle of a session: there it is a rule the AI follows."},
    {"key": "upkeep-step", "group": "notes", "name": "Save after", "old": (),
     "what": "How much new conversation comes before Soul saves again.",
     "choices": (
         ("100000", "100,000 tokens", "More often: less is lost if a session ends badly."),
         ("200000", "200,000", "The usual: once in a long stretch of work."),
         ("400000", "400,000", "Rarely: fewer interruptions, more to lose.")),
     "default": "200000",
     "more": "Any number from 50000 up works as an `upkeep-step:` line in .soul/settings.md. A long "
             "conversation cut down to a summary also counts.",
     "codex": "Not used in Codex."},
    {"key": "plan", "group": "notes", "name": "Plan file", "old": ("plan",),
     "what": "A plan.md that holds the work that goes on over several sessions.",
     "choices": (
         ("ask", "Offer one", "When work goes on into a next session, Soul asks once whether to start one."),
         ("off", "Off", "Soul does not offer one.")),
     "default": "ask",
     "more": "A plan kept somewhere else is named by its path or link; Soul then points to it and "
             "never edits it."},
    {"key": "guard", "group": "safety", "name": "Check the AI's commits", "old": ("secret guard", "guard"),
     "what": "Looks for passwords, keys and private names in what the AI commits and pushes.",
     "choices": (
         ("on", "On", "A password or key in a commit stops it."),
         ("off", "Off", "The AI's commits are not checked in this project.")),
     "default": "on",
     "more": "In a public repo a private name gives a warning. It works from the next session on. "
             "`pre-commit install` and `git lfs install` fail inside a session while it is on; run "
             "them in your own terminal. Needs gitleaks for passwords and keys.",
     "codex": "Off in Codex until you add two lines to Codex's own settings file, "
              "~/.codex/config.toml. Ask Codex for \"the lines that turn on Soul's commit check\"."},
    {"key": "hand-hooks", "group": "safety", "name": "Check your own commits",
     "old": ("hand-commit hooks", "hand hooks"),
     "what": "The same check when you commit yourself, outside an AI session.",
     "choices": (
         ("yes", "On", "The same check when you commit by hand. Adds three small scripts to .git/hooks."),
         ("no", "Off", "Commits you make yourself are not checked.")),
     "default": "no",
     "more": "The scripts are never committed. A script another tool already put there is left alone."},
    {"key": "history-scan", "group": "safety", "name": "Check old commits once",
     "old": ("history scan",),
     "what": "Looks through past commits for passwords and keys.",
     "choices": (
         ("yes", "Run now", "Looks through past commits for passwords. Changes nothing."),
         ("declined", "No", "Past commits are not looked at.")),
     "default": "declined",
     "more": "Needs gitleaks."},
    {"key": "names", "group": "safety", "name": "Private names", "old": ("private names", "names"),
     "what": "Names that must never be committed: clients, employers, people.",
     "choices": (
         ("none", "None", "No names beyond the list you keep for all your projects, if you have one."),
         ("listed", "Type them", "You get a warning when a commit holds one of them.")),
     "default": "none",
     "more": "They are kept in .soul/private-names.txt, which this repo never commits. Names for every "
             "project go in ~/.claude/soul-private-names.txt, which is always read."},
    {"key": "stage", "group": "project", "name": "How settled it is", "old": ("stage",),
     "what": "How careful the AI is about breaking things.",
     "choices": (
         ("not-now", "Not set", "Treated as released: the AI is careful about breaking things."),
         ("prototype", "Prototype", "Finding out what to build. Fast, few tests, free to break."),
         ("pre-release", "Pre-release", "Building the real thing. Still free to rename and reorganise."),
         ("released", "Released", "People rely on it. Changes are careful and announced.")),
     "default": "not-now",
     "more": "Any choice but Not set writes a short rules block into CLAUDE.md. /soul-stage changes "
             "what the block says.",
     "codex": "Without a CLAUDE.md the block goes into AGENTS.md."},
    {"key": "line-endings", "group": "project", "name": "Same line endings", "old": ("line endings",),
     "what": "Windows and Linux tools end lines differently, so files can show as changed when they are not.",
     "choices": (
         ("yes", "On", "Stops files showing as changed when only Windows and Linux line endings differ."),
         ("no", "Off", "Files stay as they are.")),
     "default": "yes",
     "more": "On adds a .gitattributes file and stores text files with Unix line endings, as one commit."},
)

# What Soul does with no switch (the owner's yes to Q144, 2026-12-23: "always on", no switch until
# someone needs one). `codex` None: the same there.
ALWAYS = (
    {"key": "start-page", "name": "Start page", "what": "a new session knows where you stopped", "codex": None},
    {"key": "promises", "name": "Promises", "what": "what you asked to keep true is checked before each change",
     "codex": "what you asked to keep true is given to the AI at the start of a session"},
    {"key": "done-check", "name": "\"Done\" check", "what": "the AI checks its work when it says it is done",
     "codex": "the AI checks its work when it says it is done, once you trust Soul's hooks (/hooks)"},
    {"key": "rules", "name": "Soul's rules", "what": "kept up to date in .claude/rules/soul.md",
     "codex": "given at the start of each session; a short block in AGENTS.md points to them"},
)

# Which entry says so, for every program the hooks start. `settings` is this list itself.
COVERS = {
    "hooks/secret-guard.py --session-start": "guard", "hooks/secret-guard.py": "guard",
    "tools/vault.py session-start": "record", "tools/rules-copy.py session-start": "rules",
    "hooks/upkeep.py --start": "upkeep", "hooks/upkeep.py": "upkeep",
    "tools/brief.py session-start": "start-page", "hooks/pre-completion-verify.py": "done-check",
    "tools/promises.py agent-hook": "promises", "tools/promises.py prompt-hook": "promises",
    "tools/init-status.py prompt-hook": "settings", "./panel.tsx": "settings",
}
# Saved answers that are no setting of their own, and why. All others are in SETTINGS.
NOT_LISTED = {
    "mode": "a project that only keeps notes; said at the top of the list",
    "settings": "a repair: the answers file's old name", "import": "Soul's rules, in ALWAYS",
    "mind": "a repair: how the project notes are loaded",
    "vault-link": "a question of its own: nothing can be set before it",
    "sidecar": "a question asked after the save, only where it fits",
    "existing-store": "a question asked after the save, only where it fits",
    "layout": "a question asked after the save, only where it fits",
    "public": "a fact, said beside the first setting", "lead": "a fact, said under the list",
}


class Refuse(Exception):
    pass


def get(key):
    return next((s for s in SETTINGS if s["key"] == key), None)


def _plain(words):
    return re.sub(r"[^a-z0-9]+", " ", words.lower().replace("'", "")).strip()


NAMES = {}
for _s in SETTINGS:
    for _n in (_s["key"], _s["name"], *_s["old"]):
        NAMES[_plain(_n)] = _s["key"]


def resolve(words):
    """The keys a person named, in any of their names: ["secret", "guard", "stage"] is
    ["guard", "stage"]. A word that is none of them stays as it is."""
    out, i = [], 0
    while i < len(words):
        for n in range(min(len(words) - i, 5), 0, -1):
            hit = NAMES.get(_plain(" ".join(words[i:i + n])))
            if hit:
                out.append(hit)
                i += n
                break
        else:
            out.append(words[i])
            i += 1
    return out


def number(key):
    return [s["key"] for s in SETTINGS].index(key) + 1


# ---------------------------------------------------------------- the text list

ASKS_REPLY = ("Reply ok to save this, or name what to change: 6a 9b. \"? 9\" explains a line. "
              "Reply no to leave everything as it is.")
YOUR_CHOICE = "\U0001F449 your choice"
PICKED = "\u2705"


def render(view, *, md=False):
    """The list as text. Plain for a hook's message, which both apps show as it is; Markdown when
    the AI prints it.

    view: {"title", "blocked": why nothing can be set, or "", "top": [lines], "rows": [row],
           "always": [(name, what)], "also": [lines], "look": [lines]}
    row:  {"n", "key", "group", "name", "choices": [{"value", "letter", "label", "help"}],
           "shown": the index picked now, or None, "note": "", "fixed": why it cannot be set, or ""}
    """
    b = (lambda s: "**" + s + "**") if md else (lambda s: s)
    head = "{} \u00b7 {}".format(b("Soul settings"), view["title"])
    if view["blocked"]:
        return head + "\n\n" + view["blocked"]
    out = [head + " \u00b7 nothing is written until you say so"] + view["top"]
    for group, title in GROUPS:
        out += ["", b(title)]
        for r in (r for r in view["rows"] if r["group"] == group):
            lead = ("- " if md else "") + b("{} {}:".format(r["n"], r["name"]))
            if r["fixed"]:
                out.append("{} {}".format(lead, r["fixed"]))
                continue
            picks = " \u00b7 ".join(
                PICKED + " " + b(c["letter"] + " " + c["label"]) if i == r["shown"] else
                c["letter"] + " " + c["label"] for i, c in enumerate(r["choices"]))
            out.append("{} {}{}".format(lead, picks, "" if r["shown"] is not None or r["note"]
                                        else "  " + YOUR_CHOICE))
            says = " ".join(([r["choices"][r["shown"]]["help"]] if r["shown"] is not None else [])
                            + ([r["note"]] if r["note"] else []))
            for line in [says] if says else ["{} {}: {}".format(c["letter"], c["label"], c["help"])
                                             for c in r["choices"]]:  # nothing picked: say each
                out.append(("  - " if md and not says else "  " if md else "   ") + line)
    out += ["", b("ALWAYS ON")]
    out += ["{}{}: {}".format("- " if md else "\u2713 ", name, what) for name, what in view["always"]]
    for lines in (view["also"], ["\u26a0\ufe0f " + x for x in view["look"]]):
        if lines:
            out += [""] + (["- " + x for x in lines] if md else lines)
    out += ["", ASKS_REPLY]
    return "\n".join(out)


# ---------------------------------------------------------------- the reply

_OK = {"ok", "okay", "yes", "save", "save it", "go", "yes save", "ok save", "looks good", "yes please"}
_NO = {"no", "cancel", "not now", "nothing", "no thanks", "leave it", "stop"}
_PICK = re.compile(r"(\d{1,2})\s*[.):=]?\s*([a-z])(?![a-z0-9])", re.I)
_EXPLAIN = re.compile(r"^(?:\?|explain|help)\s*((?:\d{1,2}[\s,]*)*)$|^((?:\d{1,2}[\s,]*)+)\?$", re.I)


def parse(text, view):
    """("save", {key: value}) | ("explain", [keys]) | ("no", None) for one short reply.

    Everything in it is understood, or Refuse says what was not and nothing is taken: a list half
    read would save something the person did not say."""
    said = " ".join(text.split()).strip(" .!`\"'")
    bare = re.sub(r"[^a-z ]", "", said.lower()).strip()
    # "?" and "," are no part of a word, but they are part of a reply
    if said and bare == said.lower().replace(",", "") and bare in _OK:
        return "save", {}
    if said and bare == said.lower().replace(",", "") and bare in _NO:
        return "no", None
    rows = {r["n"]: r for r in view["rows"]}
    m = _EXPLAIN.match(said)
    if m:
        ns = [int(n) for n in re.findall(r"\d+", m[1] or m[2] or "")]
        for n in ns:
            if n not in rows:
                raise Refuse("There is no line {}.".format(n))
        return "explain", [rows[n]["key"] for n in ns] or [r["key"] for r in view["rows"]]
    picks, left = {}, re.sub(r"^(?:ok|okay|yes|save)\b[,:]?", "", said, flags=re.I)
    for n, letter in _PICK.findall(left):
        r = rows.get(int(n))
        if not r:
            raise Refuse("There is no line {}.".format(n))
        if r["fixed"]:
            raise Refuse("{} {} cannot be changed here. {}".format(n, r["name"], r["fixed"]))
        c = next((c for c in r["choices"] if c["letter"] == letter.lower()), None)
        if not c:
            raise Refuse("{} {} has {}.".format(n, r["name"], " \u00b7 ".join(
                "{}{} {}".format(n, c["letter"], c["label"]) for c in r["choices"])))
        if picks.get(r["key"], c["value"]) != c["value"]:
            raise Refuse("Line {} is there twice, with two choices.".format(n))
        picks[r["key"]] = c["value"]
    left = re.sub(r"\band\b|[\s,;+&]", "", _PICK.sub(" ", left), flags=re.I)
    if left or not picks:
        raise Refuse("Not understood: \"{}\". Say ok, a number and a letter (6a 9b), \"? 9\", or no."
                     .format(said if not picks else left))
    return "save", picks


# ---------------------------------------------------------------- explanations

def explain(key, *, codex=False):
    """One setting in full, as Markdown."""
    s = get(key)
    out = ["**{} {}**: {}".format(number(key), s["name"], s["what"])]
    out += ["- **{} {}**{}: {}".format("abcd"[i], label, " (the default)" if value == s["default"] else "", what)
            for i, (value, label, what) in enumerate(s["choices"])]
    if codex and s.get("codex"):
        out.append("- In Codex: " + s["codex"])
    if s["more"]:
        out.append("- " + s["more"])
    return "\n".join(out)
