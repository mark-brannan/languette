"""The guard pipeline's promises (docs/design/guard-pipeline.md), checked on
every in-process scenario in features/ as it runs, so a new row is covered
with no step of its own. Each run.respond call the scenario makes is watched:

  parsed once   no text is scanned (scan.Scan) twice in a call, and the
                parser ladder reads the command (scan.parse, every rung)
                at most once;
  named denies  every deny a guard gives opens with that guard's name, once;
  pinned I/O    the Needs that start a program (git, pr-list, run) or reach
                a forge (forge-api), counted per scenario, match
                tests/io_counts.json, so one more git or network call per
                guard shows up there as a diff. The parser ladder's own runs
                are not counted: whether shfmt is there turns on the
                machine, and "parsed once" covers them.

After a change that means to add or drop such a call, regenerate the pins:

    LANGUETTE_PIN_IO=update python -m pytest --full -n 0 tests/test_features.py

(-n 0: the suite runs under pytest-xdist by default, and each worker would
write a partial file; --full: a push skips the shfmt engine on most rows. An
update refuses to run without both.)

A scenario's pin is the same on every engine (the key drops the engine), and
one with no such Need has no entry. The @hook engine runs languette in a
subprocess and is not watched here.
"""

import json
import os
from pathlib import Path

import pytest

from harness import GUARD_NAMES, stand_in
from languette import run, scan

PINS = Path(__file__).resolve().parent / "io_counts.json"
PIN_KINDS = ("git", "forge-api", "pr-list", "run")
_UPDATE = os.environ.get("LANGUETTE_PIN_IO") == "update"
_pinned = json.loads(PINS.read_text()) if PINS.exists() else {}
_seen = {}                                     # key -> {engine: counts}, under update
_collected = set()


def _key(item):
    """The scenario's node id without its engine, so every engine shares one pin."""
    cs = getattr(item, "callspec", None)
    engine = cs.params.get("engine") if cs else None
    if not cs or engine is None:
        return item.nodeid
    rest = [t for t in cs.id.split("-") if t != engine]
    base = item.nodeid[:item.nodeid.index("[")]
    return base + (f"[{'-'.join(rest)}]" if rest else "")


class _Counted:
    """The runner's world for one guard, counting the Needs that are pinned."""

    def __init__(self, world, io):
        self.world, self.io = world, io

    def answer(self, need):
        if need.kind in PIN_KINDS:
            self.io[need.kind] = self.io.get(need.kind, 0) + 1
        return self.world.answer(need)


@pytest.fixture(autouse=True)
def pipeline(engine, request, monkeypatch):
    if engine not in ("python", "shfmt"):
        yield
        return
    io = {}
    state = {"in": 0, "scans": None, "ladder": None, "replay": False}
    real_finding, real_respond, real_parse, real_scan = run._finding, run.respond, scan.parse, scan.Scan
    real_past, real_door = run._past_wants, run._past_door

    class Counted(real_scan):
        def __init__(self, text):
            if state["in"]:
                state["scans"][text] = state["scans"].get(text, 0) + 1
            super().__init__(text)

    def parse(text, words=False):
        if state["in"] and not words:
            state["ladder"].append(text)
        return real_parse(text, words)

    def finding(g, doc, world, acts):
        # A replay starts no program (run._Replay refuses those Needs): nothing to pin.
        got = real_finding(g, doc, world if state["replay"] else _Counted(world, io), acts)
        _named_once(g.NAME, got[0])
        return got

    def own_call(real):
        # A past call a replay judges again is a call of its own: parsed once too.
        def past(world, env):
            inner = real(world, env)

            def judged(*a):
                outer = state["scans"], state["ladder"]
                state.update(scans={}, ladder=[], replay=True)
                try:
                    return inner(*a)
                finally:
                    state["replay"] = False
                    _parsed_once(state)
                    state["scans"], state["ladder"] = outer
            return judged
        return past

    def respond(stdin_text, env, only=None):
        state.update(scans={}, ladder=[])
        state["in"] += 1
        try:
            out = real_respond(stdin_text, env, only)
        finally:
            state["in"] -= 1
        _parsed_once(state)
        return out

    stand_in(monkeypatch, "Scan", Counted)
    stand_in(monkeypatch, "parse", parse)
    monkeypatch.setattr(run, "_finding", finding)
    monkeypatch.setattr(run, "respond", respond)
    monkeypatch.setattr(run, "_past_wants", own_call(real_past))
    monkeypatch.setattr(run, "_past_door", own_call(real_door))
    yield
    rep = getattr(request.node, "_pipeline_call", None)
    if rep is None or not rep.passed:
        return
    got = {k: io[k] for k in PIN_KINDS if io.get(k)}
    key = _key(request.node)
    if _UPDATE:
        _seen.setdefault(key, {})[engine] = got
        return
    want = _pinned.get(key, {})
    want = want.get(engine, {}) if set(want) & {"python", "shfmt"} else want
    assert got == want, (f"{key}: programs and forge calls {got}, pinned {want} in {PINS.name}. One more git or "
                         "network call per guard shows here; if it is meant, LANGUETTE_PIN_IO=update pytest "
                         "--full -n 0 tests/test_features.py")


def _named_once(guard, finding):
    if (finding or {}).get("permissionDecision") != "deny":
        return
    why = finding["permissionDecisionReason"]
    rest = why[len(guard) + 2:]
    assert why.startswith(f"{guard}: ") and not rest.startswith(tuple(f"{g}:" for g in GUARD_NAMES)), (
        f"a deny opens with its guard's name, once; {guard}'s opens {why[:80]!r}")


def _parsed_once(state):
    twice = {t: n for t, n in state["scans"].items() if n > 1}
    assert not twice, f"scanned more than once in one call: {twice}"
    assert len(state["ladder"]) <= 1, f"the parser ladder ran {len(state['ladder'])} times in one call"


def refuse_partial_update(config):
    """Called from conftest.pytest_configure: an update needs every scenario on
    every engine in one process."""
    if _UPDATE and (os.environ.get("PYTEST_XDIST_WORKER") or getattr(config.option, "numprocesses", 0)):
        raise pytest.UsageError("LANGUETTE_PIN_IO=update rewrites tests/io_counts.json from one whole run; "
                                "under pytest-xdist each worker would write a partial file. Run with -n 0.")
    if _UPDATE and not config.getoption("full"):
        raise pytest.UsageError("LANGUETTE_PIN_IO=update rewrites tests/io_counts.json from one whole run; "
                                "without --full the shfmt engine skips most rows. Run with --full -n 0.")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    rep = (yield).get_result()
    if rep.when == "call":
        item._pipeline_call = rep


def pytest_collection_modifyitems(items):
    _collected.update(_key(i) for i in items)


def pytest_sessionfinish(session):
    if not _UPDATE or not _seen:
        return
    files = {k.split("::")[0] for k in _seen}
    pins = {k: v for k, v in _pinned.items() if k.split("::")[0] not in files or k in _collected}
    for k, v in _seen.items():
        # Engines that disagree are pinned one by one, so the split shows in the file.
        c = next(iter(v.values())) if len({json.dumps(c, sort_keys=True) for c in v.values()}) == 1 else v
        if c:
            pins[k] = c
        else:
            pins.pop(k, None)
    # One scenario per line, so a changed count is a one-line diff.
    PINS.write_text("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(pins.items())) + "\n}\n")


__all__ = ["pipeline", "refuse_partial_update", "pytest_runtest_makereport", "pytest_collection_modifyitems", "pytest_sessionfinish"]
