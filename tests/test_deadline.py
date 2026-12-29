"""World's one deadline for a run: each program-backed fact's timeout is cut to what is left,
and a fact asked after it fails as a timed-out fact does (languette#60 step 3)."""

import json
import os
import subprocess
import time

import pytest

from harness import hooks_json
from languette import ladder, run, world
from languette.messages import say
from languette.verdict import Need, ask, context, deny
from languette.world import World


class Ran:
    """subprocess.run stand-in: records each timeout it was given, answers `git`-like success."""

    def __init__(self):
        self.timeouts = []

    def __call__(self, argv, **kw):
        self.timeouts.append(kw["timeout"])
        return subprocess.CompletedProcess(argv, 0, stdout=b"ok" if not kw.get("text") else "ok\n", stderr=b"" if not kw.get("text") else "")


@pytest.fixture
def ran(monkeypatch):
    r = Ran()
    monkeypatch.setattr(world.subprocess, "run", r)
    return r


def test_a_fact_keeps_its_own_timeout_while_the_run_has_time(ran):
    w = World({}, {})
    assert w.answer(Need("pr-list", "/", "gh", "pr", "list")) == "ok"
    assert ran.timeouts == [world.PR_LIST_TIMEOUT]


def test_a_fact_is_cut_to_what_the_deadline_leaves(ran):
    w = World({}, {})
    w._deadline = time.monotonic() + 3
    assert w.answer(Need("pr-list", "/", "gh", "pr", "list")) == "ok"
    assert 0 < ran.timeouts[0] <= 3


def test_the_run_deadline_is_under_the_shortest_known_host_limit():
    assert world.RUN_DEADLINE < 60


def test_every_hook_has_a_timeout_a_slow_run_still_answers_inside():
    # Past it Claude Code lets the call through and says nothing; its default is 600 s. A run
    # reads the command before its deadline starts: shfmt's version, its parse, bash -n's.
    longest = world.RUN_DEADLINE + 2 * ladder.SHFMT_TIMEOUT + ladder.BASH_TIMEOUT
    timeouts = [h.get("timeout") for entries in hooks_json().values() for e in entries for h in e["hooks"]]
    assert all(t is not None and longest < t <= 60 for t in timeouts), timeouts


def test_facts_after_the_deadline_fail_as_timed_out_facts_do(ran):
    w = World({}, {})
    w._deadline = time.monotonic() - 1
    assert w.answer(Need("pr-list", "/", "gh", "pr", "list")) is None
    assert w.answer(Need("git", "git", "/", "status")) is None
    assert w._forge_api("github", "github.com", "repos/o/r") == (None, None)
    assert ran.timeouts == []                  # no program was started


def test_the_run_fact_raises_after_the_deadline_as_a_timeout_does(ran):
    w = World({}, {})
    w._deadline = time.monotonic() - 1
    with pytest.raises(subprocess.TimeoutExpired):
        w.answer(Need("run", "/", 5, "git", "status"))
    assert ran.timeouts == []


def test_the_run_fact_is_cut_to_what_is_left(ran):
    w = World({}, {})
    w._deadline = time.monotonic() + 2
    w.answer(Need("run", "/", 5, "git", "status"))
    assert 0 < ran.timeouts[0] <= 2


def test_reads_of_the_disk_are_not_cut_by_the_deadline(tmp_path):
    p = tmp_path / "f"
    p.write_text("one\n")
    w = World({}, {})
    w._deadline = time.monotonic() - 1
    assert w.answer(Need("read", str(p), None, False)) == "one\n"


# --- the warning: a call that goes on though a lookup timed out tells the agent and the user ---

class Guard:
    """A guard that asks git one thing and then returns `finding`."""

    def __init__(self, name, finding=None, asks=True):
        self.NAME, self.finding, self.asks = name, finding, asks

    def check(self, doc):
        if self.asks:
            yield Need("git", "git", "/", "status")
        return self.finding


def answered(monkeypatch, *guards, slow=True):
    def program(argv, **kw):
        if slow:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")
    monkeypatch.setattr(world.subprocess, "run", program)
    monkeypatch.setattr(run, "wired", lambda event, tool: list(guards))
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "cwd": "/", "tool_input": {"file_path": "/x"}}
    out = run.respond(json.dumps(payload), {})
    return json.loads(out) if out else None


def test_a_call_let_through_unchecked_warns_the_agent_and_the_user(monkeypatch):
    out = answered(monkeypatch, Guard("guard-a"), Guard("guard-b", asks=False))
    said = say("lookup_timed_out", guards="guard-a")
    assert out == {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": said}, "systemMessage": said}


def test_past_the_deadline_the_real_worktree_guard_warns(monkeypatch, tmp_path):
    monkeypatch.setattr(world, "RUN_DEADLINE", -1)
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "cwd": str(tmp_path),
               "tool_input": {"file_path": str(tmp_path / "f")}}
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path)}
    out = json.loads(run.respond(json.dumps(payload), env, only="guard-worktrees"))
    assert "permissionDecision" not in out["hookSpecificOutput"]
    assert out["systemMessage"] == say("lookup_timed_out", guards="guard-worktrees")


def test_no_warning_when_the_lookups_answer(monkeypatch):
    assert answered(monkeypatch, Guard("guard-a"), slow=False) is None


def test_a_deny_carries_no_warning(monkeypatch):
    out = answered(monkeypatch, Guard("guard-a"), Guard("guard-b", deny("no")))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "systemMessage" not in out


def test_an_ask_carries_the_warning_and_stays_an_ask(monkeypatch):
    out = answered(monkeypatch, Guard("guard-a"), Guard("guard-b", ask("sure?")))
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert out["systemMessage"] == say("lookup_timed_out", guards="guard-a")


def test_a_note_is_kept_beside_the_warning(monkeypatch):
    out = answered(monkeypatch, Guard("guard-a", context("a note")))
    assert out["hookSpecificOutput"]["additionalContext"] == "a note\n\n" + out["systemMessage"]
