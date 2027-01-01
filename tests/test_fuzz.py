"""Mangled commands never crash the syntax check: it refuses them or lets them by. Commands
from features/ are cut, repeated and spliced with shell fragments, by a fixed seed, so a
failure repeats. A push reads a few; --full reads many, with a seed of the day."""

import datetime
import json
import os
import random
import re

import pytest

from languette import ladder, run
from languette.document import Document
from languette.guards import require_well_formed
from paths import ROOT

SEEDS = sorted({c for f in (ROOT / "features").glob("*.feature") for c in re.findall(r"runs `([^`]+)`", f.read_text())})
FRAGMENTS = ["$(", "`", "${x:-", "}", "))", "((", "<<'E'\n", "<<E\n", "\nE\n", "<<<", "'", '"', "\\", "\n", "|", "&&", ";",
             "if ", "fi", "case x in", "esac", "[[", "]]", "{ ", "<(", "\0", "\ud800", "\u00e9", "\r", "$'", "#", "*", "=(",
             "coproc ", "bash -c '", 'eval "', "2>&1", "\x1b", "@(", "time "]


def mangled(rng):
    text = rng.choice(SEEDS)
    for _ in range(rng.randint(1, 4)):
        i = rng.randint(0, len(text))
        j = min(len(text), i + rng.randint(1, 30))
        text = rng.choice([
            text[:i] + "".join(rng.choices(FRAGMENTS, k=rng.randint(1, 6))) + text[i:],
            text[:i] + text[j:],
            text[:i] + text[i:j] * rng.randint(2, 20) + text[j:],
            text[:i] + rng.choice(SEEDS)[:200] + text[j:]])
    return text


def sweep(seed, count):
    assert len(SEEDS) > 100
    rng = random.Random(seed)
    for n in range(count):
        command = mangled(rng)
        doc = Document({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/tmp"}, {"HOME": "/tmp"})
        try:
            require_well_formed.check(doc)
        except Exception as e:
            raise AssertionError(f"seed {seed}, command {n} crashed the syntax check: {command!r}") from e


@pytest.fixture(params=["shfmt", "no shfmt"])
def rung(request, monkeypatch):
    for f in (ladder.shfmt, ladder._shfmt_tree, ladder._bash_n, ladder._tree_sitter, ladder._bashlex):
        f.cache_clear()                        # the other leg's answers would otherwise stand in for this one's
    if request.param == "no shfmt":
        monkeypatch.setattr(ladder, "shfmt", lambda: None)
    elif not ladder.shfmt() and not os.environ.get("CI"):
        pytest.skip("no shfmt new enough on PATH")


def test_mangled_commands_never_crash_the_syntax_check(rung):
    sweep(507, 150)


@pytest.mark.parametrize("command", [
    "[[ " + "! " * 1000 + "a ]]; rm -rf /",
    "echo $((" + "- " * 1000 + "1)); rm -rf /",
    "echo $((" + "+".join(["1"] * 1000) + ")); rm -rf /"], ids=["not", "minus", "sum"])
def test_a_deeply_nested_command_is_still_read_by_the_other_guards(rung, command):
    """Python 3.11 and older cannot load shfmt's tree this deep: the next rung reads the text."""
    sent = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/tmp"})
    v = json.loads(run.respond(sent, {"HOME": "/tmp"}))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and v["permissionDecisionReason"].startswith("guard-recursive-delete")


@pytest.mark.full
def test_many_mangled_commands_never_crash_the_syntax_check(rung):
    sweep(datetime.date.today().toordinal(), 2000)
