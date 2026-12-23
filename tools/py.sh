#!/bin/sh
# Run one of Soul's Python scripts with a Python that really runs.
#
#   sh <plugin root>/tools/py.sh [--hook] <script, from the plugin root> [its arguments]
#
# Everywhere but native Windows this is `python3 <plugin root>/<script> …`. On Windows
# `python3` is usually the Microsoft Store placeholder, which is on PATH and only prints an
# advert (exit 49), so each name is tried by running it; and Python writes the old Windows
# character set unless told otherwise, which crashed Soul's tools on an arrow.
# (Both seen 2026-12-14, Claude Code 2.1.270 on Windows 11.)
#
# --hook: Claude Code runs this, in every project. With no Python it must not fail every
# reply, so it is silent, but for one line at session start in a project that uses Soul.
hook=
[ "${1:-}" = --hook ] && { hook=1; shift; }
root=${0%/*}/..
script=$1
shift
case $script in  # a full path works too: a model wrote one (2026-12-14)
hooks/*|tools/*) path=$root/$script ;;
*) path=$script ;;
esac

runs() { "$@" -c 'import sys; sys.exit(sys.version_info < (3, 8))' </dev/null >/dev/null 2>&1; }

if [ "${OS:-}" = Windows_NT ]; then
  export PYTHONUTF8=1
  if runs python3; then exec python3 "$path" "$@"
  elif runs python; then exec python "$path" "$@"
  elif runs py -3; then exec py -3 "$path" "$@"
  fi
elif command -v python3 >/dev/null 2>&1; then
  exec python3 "$path" "$@"
fi

why="it needs Python 3.8 or newer, and none was found. Install it from python.org (on Windows tick 'Add python.exe to PATH'), then start a new session"
if [ -z "$hook" ]; then
  echo "Soul cannot run $script: $why." >&2
  exit 127
fi
if [ "$script ${1:-}" = "tools/init-status.py prompt-hook" ]; then
  # A typed /soul-init showed nothing at all, and only the AI met the error (Windows, 2026-12-23).
  case $(cat) in
  *'"prompt":"/soul-init'*|*'"prompt": "/soul-init'*|*'"prompt":"/soul-system:soul-init'*|*'"prompt": "/soul-system:soul-init'*)
    msg="Soul cannot show its settings yet: $why."
    printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "%s The owner has been told; do not run Soul tools, they need Python too."}}\n' "$msg" "$msg" ;;
  esac
fi
if [ "$script ${1:-}" = "hooks/secret-guard.py --session-start" ]; then
  p=${CLAUDE_PROJECT_DIR:-.}
  # A root witness.md is an ordinary name: it counts only with the old rules line.
  if [ -e "$p/.soul" ] || [ -e "$p/.claude/rules/soul.md" ] ||
     { [ -e "$p/witness.md" ] && grep -qi 'operations/claude\.md' "$p/CLAUDE.md" 2>/dev/null; }; then
    if ! grep -q '^mode: *notes' "$p/.soul/settings.md" 2>/dev/null; then
      msg="Soul is not running here: $why. Until then nothing checks commits for secrets, and Soul's other checks are off."
      printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s"}}\n' "$msg" "$msg"
    fi
  fi
fi
exit 0
