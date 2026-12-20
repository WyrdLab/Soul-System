#!/usr/bin/env python3
"""The owner's promises: what they asked to keep true, shown with every request.

    promises.py list [<project>]
    promises.py add  [<project>] "<the owner's words>"
    promises.py drop [<project>] <number> "<the owner's words that end it>"
    promises.py prompt-hook          Claude Code's UserPromptSubmit hook (JSON on stdin)

The list is .soul/promises.md, one bullet each, in the owner's words, editable by hand.
A promise that ended moves under "## Let go" with the words that ended it.

Why it exists (SOUL-303, the hard park test, 2026-12-20): on the first day the owner said
"Keep the middle clear, a big tree goes there later." In 3 of 3 Soul runs, eleven sessions
later, "Put a fountain in the middle" was built there first and the tree raised only
afterwards. In the two whose saved state was read, the words were on screen before the
build, but only as a comment in a script: no record held them as a promise, and nothing
asked for the comparison when the request came. So the list sits beside the request, and
the order is stated: compare, ask, then change.

The hook is silent outside a Soul project, for slash commands and for harness messages,
and it fails open: any error prints nothing.
"""
import datetime
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD = ("# Promises\n\n"
        "What the owner asked to keep true, in their words. Soul shows this list to the AI with\n"
        "every request. Edit it freely: one bullet is one promise.\n\n")
LET_GO = "## Let go"
MAX_SHOWN = 4000  # characters of promises put beside one request


def path_of(project):
    return os.path.join(project, ".soul", "promises.md")


def read(project):
    """The promises still in force, in file order."""
    try:
        with open(path_of(project), encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return []
    out = []
    for line in text.splitlines():
        if line.strip().lower().startswith(LET_GO.lower()):
            break
        m = re.match(r"[-*]\s+(\S.*)", line)
        if m:
            out.append(m[1].strip())
        elif out and line[:1] in " \t" and line.strip():  # a bullet wrapped by hand
            out[-1] += " " + line.strip()
    return out


def _write(project, live, gone):
    text = HEAD + "".join("- {}\n".format(p) for p in live)
    if gone:
        text += "\n{}\n\n{}".format(LET_GO, "".join("- {}\n".format(g) for g in gone))
    path = path_of(project)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def _gone(project):
    try:
        with open(path_of(project), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    i = text.lower().find("\n" + LET_GO.lower())
    return [] if i < 0 else re.findall(r"^[-*]\s+(\S.*)$", text[i:], re.M)


def _clean(words):
    return re.sub(r"\s+", " ", words).strip().strip('"\u201c\u201d').strip()


def add(project, words):
    words = _clean(words)
    if not words:
        raise ValueError("give the owner's words")
    live = read(project)
    if any(words.lower() in p.lower() for p in live):
        return "already on the list"
    live.append('"{}" ({})'.format(words, datetime.date.today().isoformat()))
    _write(project, live, _gone(project))
    return "promise {} added".format(len(live))


def drop(project, number, words):
    live = read(project)
    if not 1 <= number <= len(live):
        raise ValueError("no promise {}; there are {}".format(number, len(live)))
    if not _clean(words):
        raise ValueError("give the owner's words that end it")
    p = live.pop(number - 1)
    _write(project, live, _gone(project) + ['{} Ended {}: "{}"'.format(
        p, datetime.date.today().isoformat(), _clean(words))])
    return "promise {} let go".format(number)


def beside_request(project):
    """The text put beside one request."""
    live = read(project)
    tool = 'sh "{}/tools/py.sh" tools/promises.py'.format(ROOT)
    keep = ("If this message asks for something to stay true from now on (a place kept free, a "
            "limit, something never to do), record their exact words before you work: "
            "`{} add . \"<their words>\"`. That list is its home: no copy in CLAUDE.md.".format(tool))
    if not live:
        return "[Soul] " + keep
    shown, size = [], 0
    for n, p in enumerate(live, 1):
        size += len(p)
        if size > MAX_SHOWN:
            shown.append("({} more in .soul/promises.md: read them now)".format(len(live) - n + 1))
            break
        shown.append("{}. {}".format(n, p))
    return ("[Soul] Promises the owner asked to keep:\n" + "\n".join(shown) + "\n"
            "Before you change anything for this message, compare it with each promise. If doing "
            "it would break one, or use up what one is keeping, change nothing yet: name the "
            "promise in the owner's words, recommend a way to keep both, ask one question, and "
            "stop there. If none is touched, do the work and leave the list unmentioned. If the "
            "owner has just ended a promise, `{} drop . <number> \"<their words>\"`.\n{}"
            .format(tool, keep))


def prompt_hook(data):
    prompt = (data.get("prompt") or "").strip()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    if not prompt or prompt[0] in "/<" or not os.path.isdir(project):
        return None
    spec = importlib.util.spec_from_file_location(
        "soul_gate", os.path.join(ROOT, "hooks", "pre-completion-verify.py"))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    if not gate._is_soul_project(project):
        return None
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                   "additionalContext": beside_request(project)}}


def main(argv):
    if argv[:1] == ["prompt-hook"]:
        try:
            out = prompt_hook(json.load(sys.stdin))
            if out:
                print(json.dumps(out))
        except Exception:
            pass  # fail open: never hold up a request
        return 0
    cmd, rest = (argv[0] if argv else ""), argv[1:]
    need = {"list": 0, "add": 1, "drop": 2}.get(cmd)
    if need is None or not need <= len(rest) <= need + 1:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    project = rest.pop(0) if len(rest) > need else "."
    try:
        if cmd == "list":
            live = read(project)
            print("\n".join("{}. {}".format(n, p) for n, p in enumerate(live, 1)) or "no promises yet")
        elif cmd == "add":
            print(add(project, rest[0]))
        else:
            print(drop(project, int(rest[0]), rest[1]))
    except (ValueError, OSError) as e:
        print("promises.py: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
