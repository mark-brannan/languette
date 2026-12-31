"""The decision record (#82): one JSON line per hook call, built after the
verdict, never read by it. Pure: World.keep writes it.

Off unless record_decisions is on. The command and each guard's reason are
kept whole except for what secrets.findings names as a secret (a known token
shape, a value a credential's name, option or URL gives away, or, in its
mask-only tier, a mysql -p password or a long random-looking run), which mask()
replaces. When a secret cannot be masked cleanly the text is null.
record_raw_commands masks nothing. `v`
names the format, so a reader can refuse one it does not know.

A line says where and how the call was judged, so a Bash command's verdict can be
judged again from it: `cwd`, the payload's directory; `version`, the languette that
judged, with the commit a plugin install is at (0.0.37+813fb5cbd1d2); `mode`, the
permission mode; `ms`, the milliseconds from the payload read to the verdict, Python's
own start left out. One the call or the install does not give is null. `findings`
holds only the guards that decided (deciding), so a silent call's is empty. The
options set, and what the disk held at the time, are not in it, and a deny for a secret
needs record_raw_commands to be judged again, since the mask took the secret out.

    {"v": 2, "t": "2026-10-07T23:09:07Z", "session": "a78b...", "call": "toolu_...",
     "event": "PreToolUse", "tool": "Bash", "run": null, "cwd": "/home/me/app",
     "version": "0.0.37+813fb5cbd1d2", "mode": "default", "ms": 41, "rung": "shfmt",
     "command": {"text": "GH_TOKEN=<secret> rm -rf ~", "masked": 1, "programs": ["rm"]},
     "findings": [{"guard": "guard-recursive-delete", "decision": "deny", "reason": "..."}],
     "verdict": "deny"}

Standard library only.
"""

import time

from languette import scan, secrets
from languette.secrets import MASK, MIN_MASKED, mask  # noqa: F401 -- the record's masking lives with the detector
from languette.verdict import ASKS, SPEND, denies_asks

VERSION = 2
ON = "CLAUDE_PLUGIN_OPTION_RECORD_DECISIONS"
RAW = "CLAUDE_PLUGIN_OPTION_RECORD_RAW_COMMANDS"


def _mask_prose(text, extra=()):
    """A guard's reason, masked: read as lines of data, not as shell."""
    s = secrets.Text(text)
    return "\n".join(secrets.redact(s, secrets.findings(s, extra, mask_only=True), MASK))


def wanted(env):
    return env.get(ON) == "true"


def _decision(r):
    """What one guard's result asks for: its permissionDecision, "context" for a note, or "none"."""
    r = r or {}
    return r.get("permissionDecision") or ("context" if r.get("additionalContext") else "none")


def deciding(findings, verdict, asks_denied=False):
    """The findings the verdict came from: those that ask for it. A deny no guard asked for
    came from the asks where they are denied (verdict.denies_asks), or else from what could
    not be spent (run._spend), whatever another guard asked. A silent call has none."""
    for kind in ("deny", "ask") if verdict == "deny" and asks_denied else (verdict,):
        found = [f for f in findings if _decision(f[1]) == kind]
        if found:
            return found
    return [f for f in findings if (f[1] or {}).get(SPEND)] if verdict == "deny" else []


def _finding(guard, r, crashed, raw, extra=()):
    """One guard's finding: what it decided, and its words when raw."""
    r = r or {}
    f = {"guard": guard, "decision": _decision(r)}
    if crashed:
        f["crashed"] = True
    why = r.get("permissionDecisionReason") or r.get("additionalContext")
    if why:
        if raw:
            f["reason"] = why
        elif extra is not None:
            try:
                f["reason"] = _mask_prose(why, extra)
            except Exception:  # noqa: BLE001 -- a reason that cannot be masked is left out, not the call
                pass
    return f


# Shell words that lead a segment without being a program; past them is the program.
KEYWORDS = frozenset("if then else elif fi while until do done !".split())
# Words whose segment runs nothing: the rest of it is a name and a list (`for f in *.py`).
HEADERS = frozenset("for select case esac".split())


def programs(doc):
    """The program each top-level segment of the Document's command runs, as its
    basename: the first word after assignments and shell keywords. Heredoc
    bodies are data, not segments."""
    s = doc.scan(doc.stripped())
    out = []
    for a, b in s.segments():
        c = scan.seg_cmd(s, a, b) if a <= b else None
        while c is not None and c <= b and s.k[c] == "w" and s.w[c] in KEYWORDS:
            c += 1
        if c is None or c > b or s.k[c] != "w" or s.w[c] in HEADERS:
            continue
        out.append(scan.basename(s.w[c]) or s.w[c])
    return out


def build(doc, only, findings, verdict, clock=time.time, extra=(), version=None, ms=None):
    """The record of one hook call, read from the run's Document, whose one
    parse gives the rung. findings: [(guard name, its result, crashed)].
    extra: the project's secret rules, gathered by the caller (run.py); None
    when they could not be, and then no command text or reason is written.
    version, ms: the languette that judged and how long it took, from the caller."""
    raw = doc.env.get(RAW) == "true"
    ti, command = doc.tool_input, doc.command
    rec = {"v": VERSION, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(clock())),
           "session": doc.payload.get("session_id"), "call": doc.payload.get("tool_use_id"),
           "event": doc.event, "tool": doc.tool, "run": only,
           "cwd": doc.payload.get("cwd"), "version": version, "mode": doc.mode, "ms": ms}
    if command is not None:
        try:
            rec["rung"], refusal = doc.reading()
        except Exception:  # noqa: BLE001 -- a record never fails the call
            rec["rung"], refusal = None, None
        refused = refusal is not None
        if refused:
            rec["refused"] = True
        if raw:
            rec["command"] = {"raw": command}
        else:
            try:
                progs = [] if refused else programs(doc)
            except Exception:  # noqa: BLE001
                progs = None
            try:
                text, n = (None, None) if extra is None else mask(command, extra)
            except Exception:  # noqa: BLE001 -- a command that cannot be masked is left out
                text, n = None, None
            rec["command"] = {"text": text, "masked": n, "programs": progs}
    elif raw and ti is not None:
        rec["input"] = ti
    decided = deciding(findings, verdict, denies_asks(doc.mode, doc.env.get(ASKS)))
    rec["findings"] = [_finding(g, r, crashed, raw, extra) for g, r, crashed in decided]
    rec["verdict"] = verdict
    return rec
