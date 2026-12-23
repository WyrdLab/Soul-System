#!/usr/bin/env python3
"""Soul System pre-completion Stop hook (scoped blocking).

The activation instrument for SOUL-F012: the completion-side doctrine (A003,
A005, A007, F013, F016) describes the right checks but does not fire on its own.
This hook makes them fire. When a Soul-governed session tries to end after
shipping artifacts AND signaling completion, it blocks once and injects the
verification checklist; the session must address gaps before ending.

Scoping (so it is not noise):
- Self-scopes to Soul-governed projects only: .soul/witness.md, or a root witness.md
  beside Soul's own files in .soul/, or a specific marker in CLAUDE.md,
  CLAUDE.local.md, AGENTS.md, AGENTS.override.md, or .claude/CLAUDE.md (the global
  ~/.claude file is excluded), or Soul's own rules copy, .claude/rules/soul.md — see
  _is_soul_project.
- Fires only when the CURRENT turn (records after the last genuine user message)
  both SHIPPED an artifact (a Write/Edit tool use) and CLAIMED completion
  (completion language in assistant text). Turn-scoped, not a flat tail — see _scan.
- Loop-safe: honors `stop_hook_active` so it blocks at most once per stop.
- Cooldown: fires at most once per COOLDOWN_SECONDS per project, so a high-commit
  iterative session (where ship+claim matches every turn) is not flooded — the
  gate marks genuine completion moments, not every increment (real-world evidence:
  SOUL-026, fired on consecutive turns).
- Fail-open: any error or uncertainty allows the stop (exit 0).

Claude Code specific (Stop-hook contract). The OBLIGATION it enforces is
tool-agnostic; this is the reference implementation. Reference implementation
for SOUL-F012; see operations/completion-gate.md for the gate doctrine.
"""

import functools
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone

COOLDOWN_SECONDS = 2700  # 45 min — fire at most once per window per project.
# Retuned 900 → 2700 (SOUL-F063): at 15 min against 8–10 h sessions the gate
# fired 8–20×/session vs ~1–3 genuine completion moments; each fire forces one
# extra full-context turn at the most expensive point of the session.

_EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
# NOTE: claim detection is a heuristic regex — it can false-positive or
# false-negative (completion phrased unusually). This is acceptable because the
# hook is fail-open and fires at most once per turn, so a spurious fire costs
# only one verification pass and a missed fire degrades to the pre-hook status
# quo. A precise "claim" signal would need model-level intent, not a regex;
# deliberately not attempted here.
# Retuned 2026-07-16 (SOUL-F063): the original word-presence match (bare "done",
# "complete", "✓" anywhere) made ship+claim true on nearly every iterative turn,
# so the firing rate was set by the cooldown rather than by completions. Now
# requires a strong completion SHAPE — a claim that the work is finished, not
# the words appearing mid-sentence.
_CLAIM_RE = re.compile(
    r"(?:"
    r"\b(?:is|are)\s+(?:now\s+|all\s+)?(?:complete|completed|done|finished)\b"
    r"|\b(?:task|work|implementation|migration|refactor|fix|feature|everything)"
    r"\s+(?:is\s+|are\s+)?(?:now\s+)?(?:complete|completed|done|finished)\b"
    r"|\ball\s+(?:done|set)\b"
    r"|\ball\s+tests?\s+pass(?:ed|ing)?\b"
    r"|\btests?\s+(?:are\s+)?(?:now\s+)?pass(?:ed|ing)\b"
    r"|\bready\s+(?:to\s+(?:ship|merge)|for\s+review)\b"
    r"|\bdefinition\s+of\s+done\b"
    r"|\bshipped\b"
    r"|^\W{0,4}done[.!]?\s*$"
    r")",
    re.IGNORECASE | re.MULTILINE,
)
_SCAN_TAIL = 200  # records from the end to read; scan is then sliced to the CURRENT turn


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # cannot parse input -> do nothing

    cwd = data.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = os.getcwd()
    cwd = _soul_root(cwd) or cwd

    # Loop guard: never block twice in one stop cycle. This is the stop AFTER a
    # block, so it is also the one place the reply to the checklist can be read:
    # record its Verify line as a verdict event, then always let the stop through.
    if data.get("stop_hook_active"):
        try:
            if _is_soul_project(cwd):
                _emit_verdict(cwd, data)
        except Exception:
            pass  # fail-open: the verdict is a record, never a reason to block
        sys.exit(0)

    if not _is_soul_project(cwd):
        sys.exit(0)

    transcript_path = data.get("transcript_path")
    if not transcript_path or not os.path.exists(transcript_path):
        sys.exit(0)

    shipped, claimed = _scan(transcript_path, data.get("last_assistant_message"))
    if not (shipped and claimed):
        sys.exit(0)

    # Cooldown: in a high-commit session the scope (ship + claim) matches nearly
    # every turn. Fire at most once per COOLDOWN_SECONDS per project, so the gate
    # marks genuine completion moments rather than every increment. Real-world
    # evidence: the gate fired on consecutive turns in an iterative session
    # (SOUL-026). The cost of a missed fire is low (fail toward the pre-hook
    # status quo); the cost of firing every turn is friction that gets it disabled.
    cooldown = _cooldown_path(cwd)
    if _within_cooldown(cooldown):
        sys.exit(0)
    _mark_fire(cooldown)

    _emit_event(cwd, data)  # reference emitter for the Soul event standard
                            # (SOUL-F018); fail-safe — never affects the exit path.

    print(_checklist(), file=sys.stderr)
    sys.exit(2)  # block the stop; stderr is fed back to the session


def _cooldown_path(cwd: str) -> str:
    h = hashlib.sha1((cwd or "").encode("utf-8")).hexdigest()[:12]
    return os.path.join(tempfile.gettempdir(), f"soul-verify-cooldown-{h}")


def _within_cooldown(path: str) -> bool:
    try:
        return os.path.exists(path) and (time.time() - os.path.getmtime(path)) < COOLDOWN_SECONDS
    except Exception:
        return False


def _mark_fire(path: str) -> None:
    try:
        with open(path, "w") as fh:
            fh.write(str(time.time()))
    except Exception:
        pass


# The checklist asks the reply to close with ONE line in either register:
# `— Verify: clean (...)` / `— Verify: GAP → ...` or `— Verified: ...` /
# `— Not verified: ...`. Any gap line wins: a reply that lists both is a gap.
# The leading dash is required, and fenced blocks and `>` quotes are stripped
# first, so a reply that merely mentions or quotes the format is not a verdict.
_VERDICT_RE = re.compile(
    r"^[ \t]*[—–-]{1,2}[ \t]*(?:verify:\s*(?P<clean>clean)|verify:\s*(?P<gap>gap)|(?P<not>not\s+verified)\s*:|(?P<ok>verified)\s*:)",
    re.IGNORECASE | re.MULTILINE,
)
_GATE_MARK = "[Soul · before you finish]"
# The old mark, from before user-facing text dropped internal ids (blocker 7 of
# docs/release-decision.md). Still read, so a checklist an older install wrote into the
# transcript keeps its verdict. Fence: hooks/test_verdict.py.
_GATE_MARKS = (_GATE_MARK, "[Soul gate · SOUL-F012]")
_FENCE_RE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$", re.MULTILINE | re.DOTALL)
_QUOTE_RE = re.compile(r"^[ \t]*>.*$", re.MULTILINE)


def _emit_verdict(cwd: str, data: dict) -> None:
    """On the stop after a block, emit soul.gate.completion.verdict from the reply.

    The verdict is the MODEL'S OWN Verify line — self-reported, never observed by the
    hook — so the event says so (self_reported: true). `unreported` means the gate
    fired and the reply carried no Verify line. Emits nothing when the block that set
    stop_hook_active was another hook's, i.e. our checklist is not the latest
    feedback in the turn. Fail-safe like _emit_event. Fence: hooks/test_verdict.py.
    """
    try:
        verdict = _read_verdict(data.get("transcript_path") or "", data.get("last_assistant_message"))
        if verdict:
            payload = {"verdict": verdict, "self_reported": True}
            delegation = _delegation_counts(cwd, data.get("session_id"))
            if delegation:
                payload["delegation"] = delegation
            _emit_event(cwd, data, "soul.gate.completion.verdict", payload)
    except Exception:
        pass


def _delegation_counts(cwd: str, session_id):
    """{"checked": N, "failed": M} over this session's soul.delegation.checked records.

    Those records are the main session's OBSERVED re-runs of delegated steps' checks
    (tools/delegation-check.py, SOUL-I066), so the verdict can say how many delegated
    steps were checked and how many failed. None when there is no session id, no such
    record, or any error — the summary is optional and never touches the emission.
    A record not marked observed: true is not counted.
    One streamed pass over the sink; malformed lines are skipped. Only a regular file
    is read — a FIFO or /dev/stderr as $SOUL_EVENT_LOG would block the open or the
    read, and a hang here holds the stop. Fence: hooks/test_verdict.py.
    """
    if not session_id:
        return None
    try:
        sink = os.environ.get("SOUL_EVENT_LOG") or os.path.join(cwd, ".soul", "events.jsonl")
        if not os.path.isfile(sink):
            return None
        checked = failed = 0
        with open(sink, "r", encoding="utf-8", errors="ignore") as fh:
            for ln in fh:
                if "soul.delegation.checked" not in ln:
                    continue  # the sink is mostly other events: skip before parsing
                try:
                    ev = json.loads(ln)
                    if (ev.get("type") != "soul.delegation.checked"
                            or ev.get("genaisessionid") != session_id):
                        continue
                    check = ev["data"]["check"]
                    if check.get("observed") is not True:
                        continue  # only the recorder's own observed re-runs count
                    passed = check["passed"] is True
                except Exception:
                    continue  # malformed line or record: skip it, keep the rest
                checked += 1
                failed += not passed
        return {"checked": checked, "failed": failed} if checked else None
    except Exception:
        return None


def _read_verdict(transcript_path: str, last_message=None):
    records = _tail_records(transcript_path) or []
    mark = None
    for i in range(len(records) - 1, -1, -1):
        text = " ".join(b.get("text", "") for b in _content(records[i])
                        if isinstance(b, dict) and b.get("type") == "text")
        if (any(m in text for m in _GATE_MARKS) and records[i].get("isMeta")
                and (records[i].get("message") or {}).get("role") == "user"):
            mark = i
            break
        if _is_real_user_turn(records[i]) and not _is_hook_feedback(records[i]):
            return None  # a newer user turn: the checklist is not what this stop answers
    if mark is None:
        return None
    reply = " \n".join(
        b.get("text", "") for r in records[mark + 1:]
        if (r.get("message") or {}).get("role") == "assistant"
        for b in _content(r) if isinstance(b, dict) and b.get("type") == "text"
    )
    # Stop can deliver the reply before its text reaches the transcript.
    # Only use it after the transcript attributes the block to our checklist.
    # Compare stripped: the payload is trimmed, the transcript text can keep a
    # trailing newline, and a second copy can re-pair an unclosed ``` fence and
    # expose a fenced gap line. Fence: test_verdict.py (trailing-newline case).
    if (isinstance(last_message, str) and last_message.strip()
            and not reply.rstrip().endswith(last_message.strip())):
        reply += "\n" + last_message
    return _classify_reply(reply)


def _is_hook_feedback(record) -> bool:
    """Another Stop hook's block, recorded as a meta user message "Stop hook feedback:…".

    Skipped only by _read_verdict, never by _scan, so when the gate fires is unchanged.
    The upkeep hook (hooks/upkeep.py, SOUL-A032) can block in the same stop as the
    gate; its feedback record, landing after the checklist, read as a newer user turn
    and the verdict event was lost (fresh-context review of the A032 build, 2026-11-12;
    the record shape seen in a live `claude -p` trial). Fence: hooks/test_verdict.py.
    """
    if not record.get("isMeta"):
        return False
    return any(b.get("text", "").lstrip().startswith("Stop hook feedback")
               for b in _content(record) if isinstance(b, dict) and b.get("type") == "text")


def _classify_reply(reply: str) -> str:
    """verified | gap | unreported for one reply text to the checklist.

    Shared with the Codex adapter (hooks/codex.py), which has the reply as a
    string rather than a transcript. Fences and `>` quotes are stripped first, the
    dash is required, and any gap line wins. Fence: hooks/test_verdict.py.
    """
    reply = _QUOTE_RE.sub("", _FENCE_RE.sub("", reply))
    hits = list(_VERDICT_RE.finditer(reply))
    if not hits:
        return "unreported"
    if any(m.group("gap") or m.group("not") for m in hits):
        return "gap"
    return "verified"


def _emit_event(cwd: str, data: dict, etype: str = "soul.gate.completion.flagged",
                payload: dict = None) -> None:
    """Emit one Soul event-standard record for this gate firing (reference adapter).

    Writes a CloudEvents v1.0 line (the soul.gate.completion.flagged profile,
    SOUL-F018) to the project event sink (.soul/events.jsonl, or $SOUL_EVENT_LOG).
    Fully fail-safe: any error is swallowed so emission can never change whether the
    gate blocks. The hook FLAGS completion for verification — it cannot observe
    whether verification then happened — so the type is .flagged, not .verified.
    """
    try:
        sink = os.environ.get("SOUL_EVENT_LOG") or os.path.join(cwd, ".soul", "events.jsonl")
        event = {
            "specversion": "1.0",
            "id": str(uuid.uuid4()),
            "source": f"urn:soul:project:{os.path.basename(os.path.abspath(cwd)) or 'unknown'}",
            "type": etype,
            "time": datetime.now(timezone.utc).isoformat(),
            "datacontenttype": "application/json",
            "data": {"gate": "completion", "finding": "SOUL-F012", **(payload or {
                "shipped": True,
                "claimed": True,
                "outcome": "checklist_injected",
            })},
        }
        session_id = data.get("session_id")
        if session_id:
            event["genaisessionid"] = session_id
        os.makedirs(os.path.dirname(sink), exist_ok=True)
        with open(sink, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")
    except Exception:
        pass  # fail-safe: emission never affects the gate


# Markers that appear ONLY in Soul-governed doctrine, never in ordinary English.
# NEVER scope by the bare word "soul" — not even word-bounded: a signed-off
# comparator CLAUDE.md containing the ordinary sentence "…are the soul of an
# action game…" pulled this gate into the control arm of a measurement 7 times
# and voided an endpoint (SOUL-160, efficacy Chain J, 2026-06-10).
_SOUL_MARKERS = (
    "the soul seed",            # seed title
    "philosophy/the-soul.md",   # philosophy pointer
    "operations/claude.md",     # seed import path
    "soul-capture",             # instrument commands
    "soul-handoff",
    "soul-resume",
)
# NEVER "witness.md": it is an ordinary file name, so it says nothing about Soul in an
# instruction file or as a file at the project's root. In AGENTS.md "Keep a witness.md of
# test runs." armed the gate in a non-Soul project (fresh-context review of the Codex
# branch, 2026-10-19 — demonstrated, not theorized); in CLAUDE.md, and as a lone root
# file, it switched the secret guard on without a word (run 2026-12-15; the owner's
# ruling Q49). Fence: hooks/test_scope.py cases 5 and 12-13. tools/codex-project.py's
# block no longer carries the contract path (the plugin supplies the contract);
# it scopes only on "soul-resume", in its $soul-system:soul-resume line, so that
# line must stay in the block. Fence: case 14, which runs the real writer.
_AGENTS_FILES = ("AGENTS.md", "AGENTS.override.md")
# How the first line of Soul's rules copy starts (tools/rules-copy.py HEADER_MARK).
_RULES_COPY_MARK = "<!-- Soul System rules, version "


@functools.lru_cache(maxsize=None)
def _vault():
    """tools/vault.py, which reads the project's saved answers and finds a worktree's main
    checkout; None when this plugin copy has none that loads."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "tools", "vault.py")
    try:
        spec = importlib.util.spec_from_file_location("soul_vault", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _git_file(cwd: str) -> bool:
    """Whether the repo around `cwd` has a `.git` file, as a linked worktree does."""
    d = os.path.realpath(cwd)
    while not os.path.lexists(os.path.join(d, ".git")):
        if os.path.dirname(d) == d:
            return False
        d = os.path.dirname(d)
    return os.path.isfile(os.path.join(d, ".git"))


def _soul_root(cwd: str):
    """The Soul project that work in `cwd` belongs to: the nearest folder up to the top of its
    repo (outside a repo, `cwd` alone), or None. A session started in a subfolder, or one that
    has moved into it, got no promises, no start page and no finish check, and nothing said so
    (review, 2026-12-22). A project that only keeps notes ends the search."""
    d, chain = os.path.abspath(cwd), []
    while True:
        chain.append(d)
        above = os.path.dirname(d)
        if os.path.lexists(os.path.join(d, ".git")):
            break
        if above == d:
            chain = chain[:1]
            break
        d = above
    home = os.path.realpath(os.path.expanduser("~"))
    yours = (home, os.path.join(home, ".claude"))  # kept in git by some: no project for the folders in it
    linked = _git_file(cwd)  # a linked worktree: an ignored .soul/ is only in the main checkout
    for d in chain:
        if d != chain[0] and os.path.realpath(d) in yours:
            return None
        if _is_soul_project(d):
            return d
        soul = os.path.join(d, ".soul")
        if os.path.lexists(soul) and not os.path.isdir(soul):
            return None  # a project of its own whose .soul link is broken
        if linked or os.path.isdir(soul):
            vault = _vault()
            if vault is not None and vault.notes_only(d):
                return None
    return None


def _is_soul_project(cwd: str) -> bool:
    """Whether Soul's hooks act in `cwd`: this gate, upkeep, the secret guard and the Codex
    adapter all ask here. Yes when it holds a sign of Soul (_has_soul_sign), unless the
    project only keeps notes (`mode: notes`, the owner's ruling, 2026-12-14), which wins over
    any sign. A linked git worktree with no sign of its own goes by its main checkout: the
    record is not in the worktree when git ignores it, and until session start had written
    the rules copy there, its first session ran with no gate and no guard (found while
    building `guard: off`, 2026-12-14)."""
    sign = _has_soul_sign(cwd)
    if not sign and not _git_file(cwd):
        return False  # most projects: no Soul, so nothing more is loaded (8 ms a command)
    vault = _vault()
    if vault is None:
        return sign
    if not sign:
        main = vault.main_project(cwd)
        sign = bool(main) and _has_soul_sign(main)
    return sign and not vault.notes_only(cwd)


def _has_soul_sign(cwd: str) -> bool:
    # Both store layouts count; the older one, at the root, only beside a file Soul
    # keeps in .soul/, because the name alone is an ordinary one (see _SOUL_MARKERS).
    # A project that relocated its record into .soul/ AND dropped its CLAUDE.md matched
    # neither arm of this predicate and ran with the gate silently disabled for three
    # months — the failure mode was silence, because nothing anywhere reports "not
    # scoped" (2026-08-20 cross-repo retrospective). Adding the second path is the fix;
    # /soul-resume's wiring check is the report.
    if os.path.exists(os.path.join(cwd, ".soul", "witness.md")):
        return True
    if os.path.exists(os.path.join(cwd, "witness.md")) and any(
            os.path.isfile(os.path.join(cwd, ".soul", n))
            for n in ("settings.md", "init.md", "handoff.md")):
        return True
    # Codex reads AGENTS.md (or its override), not Claude's @import mechanism.
    # CLAUDE.local.md is the gitignored local file Claude Code also loads; a project going
    # public keeps its Soul wiring there, and the gate stayed off (mining pass 3, SOUL-234).
    names = ["CLAUDE.md", "CLAUDE.local.md", *_AGENTS_FILES]
    # `.claude/CLAUDE.md` is a documented PROJECT instruction path — but when cwd is
    # the home directory it resolves to ~/.claude/CLAUDE.md, the USER's global memory
    # file, which is not a project and often mentions /soul-* commands. Scoping on it
    # there would arm the gate in every session started from $HOME. Skip that one
    # case. (Fresh-context review of v2.1.0, 2026-08-20 — demonstrated, not theorized.)
    try:
        is_home = os.path.realpath(cwd) == os.path.realpath(os.path.expanduser("~"))
    except Exception:
        is_home = False
    if not is_home:
        names.append(os.path.join(".claude", "CLAUDE.md"))
    for name in names:
        claude_md = os.path.join(cwd, name)
        if os.path.exists(claude_md):
            try:
                with open(claude_md, "r", encoding="utf-8", errors="ignore") as fh:
                    txt = fh.read().lower()
                if any(marker in txt for marker in _SOUL_MARKERS):
                    return True
            except Exception:
                pass
    # Since 4.0.0 the rules live in .claude/rules/soul.md and /soul-init adds no rules line
    # to CLAUDE.md (docs/adr/0002-rules-copy.md), so a project's CLAUDE.md need not name
    # Soul at all: with a broken `.soul` vault link hiding the record, this copy is all
    # that still scopes the gate. Only Soul's own header line counts, so another tool's
    # soul.md does not; and never at $HOME, where .claude/rules/ is the user's global
    # folder (as above). Fence: hooks/test_scope.py cases 17-19.
    if not is_home:
        try:
            with open(os.path.join(cwd, ".claude", "rules", "soul.md"), "r",
                      encoding="utf-8-sig", errors="ignore") as fh:
                return fh.readline().startswith(_RULES_COPY_MARK)
        except OSError:
            pass
    return False


def _scan(transcript_path: str, last_message=None):
    """Return (shipped_artifact, claimed_completion) for the CURRENT turn only.

    The scan is sliced to records after the last genuine user turn — not a flat
    multi-record tail. Without this, an edit from an earlier turn plus a completion
    word in a later analysis turn cross-trigger the gate (false-positive evidence:
    SOUL-027, and a pure-recommendation turn in this session). Turn-scoping is the
    precision fix for SOUL-F012's blast radius.
    """
    records = _tail_records(transcript_path)
    if records is None:
        return (False, False)

    # Slice to the current turn: everything after the last genuine user message.
    # Tool results also arrive as role "user", so a genuine turn is a user message
    # carrying actual text, not only tool_result blocks.
    start = 0
    for i in range(len(records) - 1, -1, -1):
        if _is_real_user_turn(records[i]):
            start = i + 1
            break
    turn = records[start:]

    shipped = False
    claim_text = []
    for rec in turn:
        for block in _content(rec):
            if not isinstance(block, dict):
                continue
            # Worker-only turns are deliberately NOT counted (Soul's owner's ruling,
            # SOUL-208): edits a delegated worker makes (`claude -p` via Bash, or
            # a subagent) never appear here as an edit tool, so such a turn can
            # claim done ungated. Counting Bash/Agent calls would mark nearly
            # every turn shipped, so the gate would fire on most completion
            # claims (the over-firing class F063 recorded); /soul-workflow re-runs
            # each worker's check in the main session instead. Claude Code only:
            # the Codex adapter (hooks/codex.py) sees Git-visible Bash edits.
            # Fence: test_turn.py.
            if block.get("type") == "tool_use" and block.get("name") in _EDIT_TOOLS:
                shipped = True
            elif block.get("type") == "text":
                claim_text.append(block.get("text", ""))

    claimed = bool(_CLAIM_RE.search(" ".join(claim_text)))
    # The Stop payload can carry the final reply before the JSONL write lands; the
    # edit must still come from the current transcript turn. The payload is matched
    # on its own, never joined to transcript text: "...them all" + "Done reading..."
    # would read as "all done". Fence: test_turn.py (payload cases).
    if not claimed and isinstance(last_message, str):
        claimed = bool(_CLAIM_RE.search(last_message))
    return (shipped, claimed)


def _tail_records(transcript_path: str):
    """The last _SCAN_TAIL parseable records, or None if the file cannot be read."""
    try:
        with open(transcript_path, "r", encoding="utf-8", errors="ignore") as fh:
            lines = fh.readlines()
    except Exception:
        return None
    records = []
    for ln in lines[-_SCAN_TAIL:]:
        ln = ln.strip()
        if not ln:
            continue
        try:
            record = json.loads(ln)
        except Exception:
            continue
        # Claude also logs copies of messages sent to its API. They can echo
        # an edit or hook feedback without the original turn metadata.
        if isinstance(record, dict) and record.get("type") != "api-request-blob":
            records.append(record)
    return records


# A background subagent/task finishing is delivered as a user-role
# <task-notification> text message. Treating it as a new turn dropped the turn's
# edits from the scan (shipped=False), so the gate went blind in any session that
# used a background subagent (observed 2026-09-29, Claude Code 2.1.284, in an
# adopting project). Keyed on turnOrigin with a text-prefix fallback for records
# that lack it — NOT on promptSource == "system", which also marks peer-session
# messages ("Another Claude session sent a message"): those are a new request
# and must still start a turn. Fence: hooks/test_turn.py.
_NOTIFICATION_PREFIX = "<task-notification>"


def _is_task_notification(record, msg) -> bool:
    if record.get("turnOrigin") == "task_notification":
        return True
    content = msg.get("content")
    texts = [content] if isinstance(content, str) else [
        b.get("text", "") for b in (content or []) if isinstance(b, dict) and b.get("type") == "text"
    ]
    return any(t.lstrip().startswith(_NOTIFICATION_PREFIX) for t in texts if t)


def _is_real_user_turn(record) -> bool:
    """A genuine user turn — a user message with actual text, not just tool_result,
    and not a background-task notification (see _is_task_notification)."""
    msg = record.get("message", record)
    if not isinstance(msg, dict) or msg.get("role") != "user":
        return False
    if _is_task_notification(record, msg):
        return False
    content = msg.get("content")
    if isinstance(content, str):
        return content.strip() != ""
    if isinstance(content, list):
        return any(
            isinstance(b, dict) and b.get("type") == "text" and b.get("text", "").strip()
            for b in content
        )
    return False


def _content(record):
    msg = record.get("message", record)
    if not isinstance(msg, dict):
        return []
    content = msg.get("content")
    if isinstance(content, list):
        return content
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return []


def _checklist() -> str:
    # Terse by design (SOUL-I008): the gate must reach the AGENT to be actionable,
    # but verbose prose on every fire is noise and tokens.
    # Two audiences (SOUL-I018): the agent RUNS all five checks (rigor: F012, F022);
    # the OWNER-facing reply must LEAD with the ask, not a rote 5-line recitation that
    # buries it. So render the result as ONE compact, specific line — name the anchor
    # or the gap — and expand only when a gap is real. A reflexive "no gaps × 5"
    # recitation is itself the F022 theater; the doctrine wants specifics, not
    # checkmarks, and "run in the open" is satisfied by a compact, anchored line.
    return (
        "[Soul · before you finish] This turn says work is done. (Shown at most once "
        f"per {COOLDOWN_SECONDS // 60} min in this project.)\n"
        "Check each of these honestly before ending:\n"
        "0. Did every check you rely on actually run? A test or script that exists but "
        "never ran proves nothing.\n"
        "1. Does it hold for the whole system, not only for the tests you touched?\n"
        "2. Does every absolute claim rest on a source outside your own work? Say why you "
        "trust it and what would prove it wrong. A source that exists but is flawed does "
        "not count.\n"
        "3. Where it matters, did you check against the world outside the project: the "
        "field, a standard, the user?\n"
        "4. If there is something to look at (a page, a chart, a render), did you produce "
        "it and look at it? Not looked at is not passed. Say what only the user's own tool "
        "can show. A picture is not proof of what it shows: check it against its source, "
        "or name the gap.\n"
        "5. Is unfinished work marked (TODO, FIXME)?\n"
        "In your reply to the user: lead with the answer or the next step, and end with "
        "ONE line: `— Verified: <what ran>` or `— Not verified: <what is missing>`. If the "
        "main thing the task exists to produce was never run (code never run, a document "
        "never rendered, a measurement never taken), that blocks: run it, or stop and ask "
        "the user. Go into detail only on a real gap; do not list the checks that passed. "
        "Details: operations/completion-gate.md."
    )


if __name__ == "__main__":
    main()
