"""World's one deadline for a run: each program-backed fact's timeout is cut to what is left,
and a fact asked after it fails as a timed-out fact does (languette#60 step 3)."""

import subprocess
import time

import pytest

from languette import world
from languette.verdict import Need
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
