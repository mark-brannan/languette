"""Mangled commands never crash the syntax check: it refuses them or lets them by. Commands
from features/ are cut, repeated and spliced with shell fragments, by a fixed seed, so a
failure repeats. A push reads a few; --full reads many, with a seed of the day."""

import datetime
import os
import random
import re

import pytest

from languette import ladder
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
    if request.param == "no shfmt":
        monkeypatch.setattr(ladder, "shfmt", lambda: None)
    elif not ladder.shfmt() and not os.environ.get("CI"):
        pytest.skip("no shfmt new enough on PATH")


def test_mangled_commands_never_crash_the_syntax_check(rung):
    sweep(507, 150)


@pytest.mark.full
def test_many_mangled_commands_never_crash_the_syntax_check(rung):
    sweep(datetime.date.today().toordinal(), 2000)
