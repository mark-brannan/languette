"""A guard never runs vcsh: its verbs (init, clone, delete, ...) change the system, and the
repository word is the agent's. Where a guard needs git's answer about a vcsh repository it
runs plain git against the repository's git dir, and for a word that is a verb or a path it
runs nothing."""

import re

import pytest

from harness import answered
from languette import scan
from languette.document import Document
from languette.run import GUARD

guard_bypass_ruleset = GUARD["guard-bypass-ruleset"]

ENV = {"HOME": "/home/u", "XDG_CONFIG_HOME": "/home/u/.config"}


def needs(guard, command, env=ENV):
    """Every Need the guard yields for the command, each answered as a machine with no
    repository, no network and an engine that finds nothing would."""
    doc = Document({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/home/u"}, env)
    return answered(guard.check(doc), lambda need: {"which": "/usr/bin/" + need.args[0], "path": True,
                                                    "run": (0, "", "")}.get(need.kind))[0]


def programs(seen):
    """The program each Need that runs one names."""
    return [n.args[0] if n.kind in ("git", "which") else n.args[2] for n in seen if n.kind in ("git", "run", "which")]


@pytest.mark.parametrize("command", [
    "vcsh init push origin main",
    "vcsh clone push origin main",
    "vcsh delete push origin main",
    "vcsh run push origin main",
    "vcsh pull origin main",
    "vcsh dots/x push origin main",
    "vcsh ../dots push origin main",
    "vcsh .dots push origin main",
    "vcsh push",
])
def test_ruleset_runs_nothing_for_a_vcsh_word_that_is_not_a_repository(command):
    seen = needs(guard_bypass_ruleset, command)
    assert [n for n in seen if n.kind == "git"] == []


@pytest.mark.parametrize("command", ["vcsh dots push origin main", "vcsh run dots git push origin main"])
def test_ruleset_asks_git_about_the_repositorys_own_git_dir_never_vcsh(command):
    seen = needs(guard_bypass_ruleset, command)
    gits = [n for n in seen if n.kind == "git"]
    assert gits and all(n.args[0] == "git" for n in gits)
    assert all(n.args[2:4] == ("--git-dir=/home/u/.config/vcsh/repo.d/dots.git", "--work-tree=/home/u") for n in gits)
    assert "vcsh" not in programs(seen)


def test_the_git_dir_follows_xdg_config_home_and_a_relative_one_is_refused():
    seen = needs(guard_bypass_ruleset, "vcsh dots push origin main", {"HOME": "/h", "XDG_CONFIG_HOME": "/x"})
    assert {n.args[2] for n in seen if n.kind == "git"} == {"--git-dir=/x/vcsh/repo.d/dots.git"}
    seen = needs(guard_bypass_ruleset, "vcsh dots push origin main", {"HOME": "/h", "XDG_CONFIG_HOME": "x"})
    assert [n for n in seen if n.kind == "git"] == []


@pytest.mark.parametrize("command", ["config push origin main", "dotfiles push origin HEAD:main"])
def test_ruleset_never_runs_a_git_aliass_name(command):
    """The bare-repo alias (`alias config='git --git-dir=... --work-tree=$HOME'`) lives in the
    user's shell: run from a hook, the word is whatever program the path holds, or none."""
    seen = needs(guard_bypass_ruleset, command)
    assert [n for n in seen if n.kind == "git"] == []
    assert not {"config", "dotfiles"} & set(programs(seen))


@pytest.mark.parametrize("command", ["sudo dotfiles sync", "nohup dotfiles sync", "sh -c 'sudo dotfiles sync'"])
def test_a_program_named_as_a_git_alias_is_still_found_by_its_own_pattern(command):
    """The limits on where an alias counts are git's alone: a command rule's `dotfiles` is a program."""
    text, nested = scan.texts_of_command(command)[-1]
    s = scan.Scan(text)
    (a, b), = s.segments()
    assert scan.cmd_index(s, a, b, re.compile(r"(?:^|/)dotfiles\Z"), nested) == 1
    assert scan.cmd_index(s, a, b, scan.GIT, nested) is None


def test_prose_that_opens_with_a_git_aliass_name_is_no_push():
    assert needs(guard_bypass_ruleset, 'curl -d "config push enabled" https://example.com') == []
