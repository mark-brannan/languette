"""`languette check`: the guards' verdict on one shell command, asked for by a person or a CI
job. The command is judged as the hook judges a Bash call from the current directory, with the
installed plugin's options, else the environment's. It is never run. There is no session behind
it, so a guard that needs the user's yes finds none and denies, no approval is spent, and the
decision record is off: nothing is written. Standard library only.
"""

import contextlib
import io
import json
import os
import sys

from languette import host

CHECK_VERSION = "v0.1-alpha"
MARKS = {"deny": host.FAIL, "ask": host.WARN, "pass": host.OK}
NO_VERDICT = 2                                 # the exit code argparse gives a usage error too


def judge(command, cwd, env):
    """{"languette_check": CHECK_VERSION, "verdict": "deny", "ask" or "pass", "reason": why or
    None, "note": what the guards say beside the verdict, or None}. Raises SystemExit when the
    guards do not load."""
    with contextlib.redirect_stdout(io.StringIO()):    # run.py prints a hook's deny, then exits, when a guard will not import
        from languette import run
    # Asked by a person or a CI job, not made by an agent: it stays out of the decision record.
    env = {**env, **host.option_env({"record_decisions": False, "record_raw_commands": False})}
    out = run.respond(json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                  "tool_input": {"command": command}, "cwd": cwd,
                                  "session_id": "languette-check"}), env)
    said = json.loads(out)["hookSpecificOutput"] if out else {}
    decision = said.get("permissionDecision")
    return {"languette_check": CHECK_VERSION, "verdict": decision if decision in ("deny", "ask") else "pass",
            "reason": said.get("permissionDecisionReason"), "note": said.get("additionalContext")}


def main(command=None, as_json=False):
    """Print the verdict on `command`, stdin's text when None. 0 when the command would run,
    1 on a deny or an ask, NO_VERDICT when the guards could not judge it."""
    if command is None:
        command = sys.stdin.buffer.read().decode("utf-8", "replace")
    cwd = os.getcwd()
    try:
        doc = judge(command, cwd, host.guard_env(host.installed_options(cwd)))
    except SystemExit:
        print("languette check: the guards did not load; languette doctor says why", file=sys.stderr)
        return NO_VERDICT
    except Exception as e:  # noqa: BLE001 -- a crash while judging is no verdict, never a deny
        print(f"languette check: no verdict ({type(e).__name__}: {e})", file=sys.stderr)
        return NO_VERDICT
    if as_json:
        print(json.dumps(doc, indent=2))
    else:
        print("\n\n".join([f"{MARKS[doc['verdict']]} {doc['verdict']}", *filter(None, (doc["reason"], doc["note"]))]))
    return 0 if doc["verdict"] == "pass" else 1
