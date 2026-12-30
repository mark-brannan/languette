"""The parser ladder in languette/ladder.py: which rung reads, and what a
refusal, a crash or an old shfmt does. The scenarios in features/ already run
on both rungs (conftest.py); these are the edges between them."""

import json
import os
import re

import pytest

from harness import stand_in
from languette import doctor, ladder, run, scan
from paths import ROOT

REAL = scan.shfmt()
needs_shfmt = pytest.mark.skipif(not REAL and not os.environ.get("CI"), reason="no shfmt new enough on PATH")


@pytest.fixture(autouse=True)
def fresh():
    def clear():                               # a test may have patched one out
        for f in (scan.shfmt, ladder._shfmt_tree, ladder._bash_n, ladder._ts_parser, ladder._tree_sitter, ladder._bashlex_mod,
                  ladder._bashlex):
            getattr(f, "cache_clear", lambda: None)()
    clear()
    yield
    clear()


def fake_shfmt(tmp_path, monkeypatch, body):
    """A shfmt on PATH that is a shell script, ahead of any real one."""
    f = tmp_path / "shfmt"
    f.write_text("#!/bin/sh\n" + body)
    f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")


def payload(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": os.environ["HOME"]})


def verdict(command, guard="guard-recursive-delete"):
    out = run.respond(payload(command), {"HOME": os.environ["HOME"]}, only=guard)
    return json.loads(out)["hookSpecificOutput"] if out else None


@needs_shfmt
def test_a_command_shfmt_refuses_is_denied_not_read_by_awk():
    v = verdict("echo 'unclosed", guard="require-well-formed")
    assert v["permissionDecision"] == "deny"
    assert "shfmt: 1:6" in v["permissionDecisionReason"]


@needs_shfmt
def test_under_another_guards_name_require_well_formed_still_denies_an_unparseable_command():
    # The other guards skip a command the parser refuses, so a run naming one
    # of them judged nothing and passed it. require-well-formed judges in its place.
    v = verdict("rm -rf / 'unclosed", guard="guard-recursive-delete")
    assert v["permissionDecision"] == "deny"
    assert "shfmt: 1:10" in v["permissionDecisionReason"]


@needs_shfmt
def test_with_require_well_formed_off_the_other_guards_read_an_unparseable_command():
    command = "rm -rf / 'unclosed"
    env = {"HOME": os.environ["HOME"]}
    v = json.loads(run.respond(payload(command), {**env, "CLAUDE_PLUGIN_OPTION_REQUIRE_WELL_FORMED": "false"},
                               only="guard-recursive-delete"))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny"


def boom(*args, **kwargs):
    raise RuntimeError("boom")


OFF = {"CLAUDE_PLUGIN_OPTION_REQUIRE_WELL_FORMED": "false"}


@pytest.mark.parametrize("command", ["echo hi", "echo 'unclosed"])
@pytest.mark.parametrize("only", [None, "require-well-formed", "guard-recursive-delete"])
def test_a_parser_crash_is_a_deny_when_the_backup_cannot_tell_either(monkeypatch, only, command):
    stand_in(monkeypatch, "parse", boom)
    monkeypatch.setattr(ladder, "_run", boom)
    v = json.loads(run.respond(payload(command), {"HOME": os.environ["HOME"]}, only=only))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny"
    assert v["permissionDecisionReason"].startswith("require-well-formed: crashed (RuntimeError: boom)")


@pytest.mark.parametrize("command", ["echo hi", "echo 'unclosed"])
def test_the_syntax_checks_own_crash_is_a_deny_when_the_backup_cannot_tell(monkeypatch, command):
    monkeypatch.setattr(run.GUARD["require-well-formed"], "check", boom)
    stand_in(monkeypatch, "backup_parse", lambda text: None)
    v = json.loads(run.respond(payload(command), {"HOME": os.environ["HOME"]}))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and "RuntimeError: boom" in v["permissionDecisionReason"]


@pytest.mark.parametrize("only", [None, "require-well-formed", "guard-recursive-delete"])
def test_a_parser_crash_on_a_broken_command_is_the_backups_deny(monkeypatch, only):
    stand_in(monkeypatch, "parse", boom)
    v = json.loads(run.respond(payload("echo 'unclosed"), {"HOME": os.environ["HOME"]}, only=only))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny"
    assert "its backup says this command is broken" in v["permissionDecisionReason"]
    assert doctor.FALLBACK.search(v["permissionDecisionReason"])


def test_a_parser_crash_on_a_well_formed_command_is_a_note(monkeypatch):
    stand_in(monkeypatch, "parse", boom)
    v = json.loads(run.respond(payload("echo hi"), {"HOME": os.environ["HOME"]}))
    note = v["hookSpecificOutput"]["additionalContext"]
    assert "permissionDecision" not in v["hookSpecificOutput"] and v["systemMessage"] == note
    assert note.startswith("require-well-formed: crashed (RuntimeError: boom), but its backup")


def test_when_only_the_syntax_check_crashes_the_other_guards_still_judge(monkeypatch):
    monkeypatch.setattr(run.GUARD["require-well-formed"], "check", boom)
    v = json.loads(run.respond(payload("rm -rf /"), {"HOME": os.environ["HOME"]}))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and "guard-recursive-delete" in v["permissionDecisionReason"]


@pytest.mark.parametrize("command, broken", [("echo hi", False), ("echo 'unclosed", True), ("if true; then", True)])
@pytest.mark.parametrize("shfmt", [pytest.param(True, marks=needs_shfmt), False])
def test_the_backup_reads_the_exit_code_of_shfmt_or_else_bash(monkeypatch, command, broken, shfmt):
    real = ladder._run
    monkeypatch.setattr(ladder, "_run", lambda argv, *a, **kw: None if argv[0] == "shfmt" and not shfmt else real(argv, *a, **kw))
    assert bool(ladder.backup_parse(command)) is broken


def test_the_backup_cannot_tell_with_no_parser(monkeypatch):
    monkeypatch.setattr(ladder, "_run", lambda *a, **kw: None)
    assert ladder.backup_parse("echo hi") is None


def failing(shfmt, bash):
    """A _run where each program answers with its own: an exception to raise, or None for not installed."""
    def _run(argv, *a, **kw):
        said = {"shfmt": shfmt, "bash": bash}[argv[0]]
        if said:
            raise said
    return _run


SLOW, KILLED = ladder.RunFailed("bash took over 2 s"), ladder.RunFailed("shfmt was killed by signal 9")


@pytest.mark.parametrize("only", [None, "require-well-formed"])
@pytest.mark.parametrize("shfmt, bash, why", [
    (KILLED, SLOW, SLOW), (None, SLOW, SLOW), (KILLED, None, KILLED), (RuntimeError("bug"), SLOW, SLOW)],
    ids=["both", "bash alone", "shfmt alone", "shfmt crashed"])
def test_a_backup_that_times_out_or_is_killed_passes_with_its_own_note(monkeypatch, only, shfmt, bash, why):
    stand_in(monkeypatch, "parse", boom)
    monkeypatch.setattr(ladder, "_run", failing(shfmt, bash))
    v = json.loads(run.respond(payload("echo hi"), {"HOME": os.environ["HOME"]}, only=only))
    note = v["hookSpecificOutput"]["additionalContext"]
    assert "permissionDecision" not in v["hookSpecificOutput"] and v["systemMessage"] == note
    assert f"its backup did not finish ({why})" in note and "well formed" not in note


@pytest.mark.parametrize("shfmt, bash", [(None, None), (RuntimeError("bug"), RuntimeError("bug")), (None, RuntimeError("bug"))])
def test_a_backup_that_is_missing_or_crashes_still_denies(monkeypatch, shfmt, bash):
    stand_in(monkeypatch, "parse", boom)
    monkeypatch.setattr(ladder, "_run", failing(shfmt, bash))
    v = json.loads(run.respond(payload("echo hi"), {"HOME": os.environ["HOME"]}))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and "could not read this command either" in v["permissionDecisionReason"]


def test_bash_still_refuses_a_broken_command_when_shfmt_times_out(monkeypatch):
    real = ladder._run

    def _run(argv, *a, **kw):
        if argv[0] == "shfmt":
            raise KILLED
        return real(argv, *a, **kw)
    monkeypatch.setattr(ladder, "_run", _run)
    assert ladder.backup_parse("echo 'unclosed").startswith("bash: ") and ladder.backup_parse("echo hi") == ""


def test_the_other_guards_still_judge_when_the_backup_times_out(monkeypatch):
    monkeypatch.setattr(run.GUARD["require-well-formed"], "check", boom)
    stand_in(monkeypatch, "backup_parse", lambda text: SLOW)
    v = json.loads(run.respond(payload("rm -rf /"), {"HOME": os.environ["HOME"]}))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and "guard-recursive-delete" in v["permissionDecisionReason"]


def test_with_the_syntax_check_off_guards_that_crash_the_same_way_share_one_note(monkeypatch):
    stand_in(monkeypatch, "parse", boom)
    v = json.loads(run.respond(payload("echo hi"), {"HOME": os.environ["HOME"], **OFF}))
    note = v["hookSpecificOutput"]["additionalContext"]
    assert "permissionDecision" not in v["hookSpecificOutput"] and v["systemMessage"] == note
    assert note.count("crashed (RuntimeError: boom)") == 1
    assert "guard-recursive-delete" in note and "guard-git-work-loss" in note


@needs_shfmt
def test_another_guards_crash_never_lets_a_broken_command_by(monkeypatch):
    monkeypatch.setattr(run.GUARD["guard-secrets"], "check", boom)
    v = json.loads(run.respond(payload('git commit -m "the `|| echo 99` fallback"'), {"HOME": os.environ["HOME"]}))
    assert "are you sure? This command looks broken (shfmt: 1:" in v["hookSpecificOutput"]["permissionDecisionReason"]


def test_a_crashed_guard_never_hides_another_guards_deny(monkeypatch):
    monkeypatch.setattr(run.GUARD["guard-secrets"], "check", boom)
    env = {"HOME": os.environ["HOME"]}
    v = json.loads(run.respond(payload("rm -rf /"), env))["hookSpecificOutput"]
    assert v["permissionDecision"] == "deny" and "guard-recursive-delete" in v["permissionDecisionReason"]
    v = json.loads(run.respond(payload("echo hi"), env))["hookSpecificOutput"]
    assert "permissionDecision" not in v and v["additionalContext"].startswith("guard-secrets: crashed")


@needs_shfmt
def test_nested_text_shfmt_refuses_is_read_by_awk():
    # The quoted string may be Python, not shell: no deny for that.
    assert verdict('python3 -c "print(1)"') is None
    assert verdict('bash -c "rm -rf / (x"')["permissionDecision"] == "deny"   # awk still finds rm


@needs_shfmt
def test_shfmt_reads_quotes_the_awk_rung_splits():
    # The awk rung ends the string at the inner quote: ["w:echo", "q:$(printf ", ";", "w:)", "w:x"].
    s = scan.Scan('echo "$(printf ")")" x')
    assert (s.rung, s.tokens()) == ("shfmt", ["w:echo", 'q:$(printf ")")', "w:x"])


@pytest.mark.parametrize("version", ["v3.4.3", "3.5.1", "(devel)", ""])
def test_a_shfmt_too_old_or_unversioned_drops_to_awk(tmp_path, monkeypatch, version):
    fake_shfmt(tmp_path, monkeypatch, f'[ "$1" = --version ] && echo "{version}" && exit 0\nexit 1\n')
    assert scan.shfmt() is None
    assert scan.Scan("rm -rf x").rung == "awk"


def test_no_shfmt_drops_to_awk(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert scan.shfmt() is None
    assert scan.Scan("rm -rf x").rung == "awk"


@pytest.mark.parametrize("crash", ["echo 'panic: boom' >&2; exit 2", "echo not json",
                                   'echo \'{"Type": "Stmt"}\''])
def test_a_crashing_shfmt_drops_to_awk_and_denies_nothing(tmp_path, monkeypatch, crash):
    fake_shfmt(tmp_path, monkeypatch, f'[ "$1" = --version ] && echo v3.12.0 && exit 0\n{crash}\n')
    assert scan.shfmt()
    assert scan.Scan("rm -rf x").rung == "awk"
    assert verdict("ls") is None
    assert verdict("rm -rf ~")["permissionDecision"] == "deny"


@pytest.mark.parametrize("stall, why", [("exec sleep 5", "shfmt took over 0.2 s"),
                                         ("kill -9 $$", "shfmt was killed by signal 9")])
@pytest.mark.parametrize("probe", [False, True])
def test_a_shfmt_run_that_fails_passes_and_the_guards_read_on_awk(tmp_path, monkeypatch, stall, why, probe):
    stand_in(monkeypatch, "SHFMT_TIMEOUT", 0.2)
    body = f"{stall}\n" if probe else f'[ "$1" = --version ] && echo v3.12.0 && exit 0\n{stall}\n'
    fake_shfmt(tmp_path, monkeypatch, body)
    assert verdict("ls", guard=None) is None
    assert verdict("rm -rf ~", guard=None)["permissionDecision"] == "deny"
    with pytest.raises(scan.RunFailed) as e:   # a failed run is not cached as a pass
        scan.check("ls")
    assert why in str(e.value)


def test_a_shfmt_that_stalls_is_waited_for_once_per_call(tmp_path, monkeypatch):
    stand_in(monkeypatch, "SHFMT_TIMEOUT", 0.2)
    fake_shfmt(tmp_path, monkeypatch, '[ "$1" = --version ] && echo v3.12.0 && exit 0\n'
               f'echo x >> {tmp_path}/stalls; exec sleep 5\n')
    v = verdict("eval 'true x' 'true y'; rm -rf ~", guard=None)
    assert v["permissionDecision"] == "deny"
    assert (tmp_path / "stalls").read_text() == "x\n"


def test_a_command_over_a_limit_passes_with_require_well_formed_off():
    env = {"HOME": os.environ["HOME"], "CLAUDE_PLUGIN_OPTION_REQUIRE_WELL_FORMED": "false"}
    assert not run.respond(payload("true; " * 12000), env)


def test_a_bash_n_past_its_timeout_reads_nothing(tmp_path, monkeypatch):
    stand_in(monkeypatch, "RUNGS", ("bash -n", "awk"))
    stand_in(monkeypatch, "BASH_TIMEOUT", 0.2)
    f = tmp_path / "bash"
    f.write_text("#!/bin/sh\nexec sleep 5\n")
    f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(scan.Unparseable) as e:
        scan.check("ls")
    assert e.value.rung == "bash -n" and "bash took over 0.2 s" in str(e.value)


def test_without_shfmt_bash_n_refuses_and_its_tree_is_not_mapped(monkeypatch):
    stand_in(monkeypatch, "RUNGS", ("bash -n", "awk"))
    v = verdict('echo "unclosed', guard="require-well-formed")
    assert v["permissionDecision"] == "deny" and "(bash -n: " in v["permissionDecisionReason"]
    assert scan.parse("rm -rf x") == ("bash -n", True)
    calls = []
    monkeypatch.setattr(ladder, "_bash_n", lambda text: calls.append(text))
    assert scan.Scan("rm -rf x").rung == "awk" and not calls    # Scan never asks a rung it cannot map


def test_with_no_bash_the_awk_rung_reads(monkeypatch, tmp_path):
    stand_in(monkeypatch, "RUNGS", ("bash -n", "awk"))
    monkeypatch.setenv("PATH", str(tmp_path))
    assert scan.parse("rm -rf x") == ("awk", None)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("echo 'unclosed")
    assert e.value.rung == "awk"


@pytest.mark.parametrize("command", ["echo \"it's\" # don't", "cat <<'EOF'\ndon't\nEOF", "cat <<EOF\nit's $(date)\nEOF",
                                     "echo a\\'b", "printf '%s' \"a'b\"",
                                     "echo $'it\\'s'", "echo \\$'a' b",
                                     "echo $$'a\\'", "echo $$$'a\\'b'"])
def test_the_awk_rung_refuses_no_closed_quote(monkeypatch, command):
    stand_in(monkeypatch, "RUNGS", ("awk",))
    assert scan.parse(command) == ("awk", None)


class Node:
    """Enough of a tree-sitter node for _tree_sitter: kind is "ok", "ERROR" or "MISSING"."""
    def __init__(self, kind="ok", children=(), at=(0, 0), text=b"", type="program"):
        self.is_error, self.is_missing = kind == "ERROR", kind == "MISSING"
        self.children, self.start_point, self.text, self.type = list(children), at, text, type
        self.has_error = self.is_error or self.is_missing or any(c.has_error for c in self.children)


def fake_ts(monkeypatch, root):
    tree = type("Tree", (), {"root_node": root})()
    monkeypatch.setattr(ladder, "_ts_parser", lambda: type("P", (), {"parse": lambda self, b: tree})())


def refuse(monkeypatch, why="line 1: unexpected EOF"):
    """bash -n, faked to refuse, so the column is the only thing under test."""
    def bash_n(text):
        raise scan.Unparseable(why)
    monkeypatch.setattr(ladder, "_bash_n", bash_n)
    stand_in(monkeypatch, "RUNGS", ("bash -n", "awk"))


@pytest.mark.parametrize("root, at", [
    (Node(children=[Node(), Node("ERROR", at=(0, 4), text=b" 'unclosed")]), "1:6"),
    (Node(children=[Node("ERROR", at=(0, 0), text=b"case x in")]), "1:1"),
    (Node(children=[Node(children=[Node("MISSING", at=(1, 11), type=")")]), Node("ERROR")]), "2:12"),
])
def test_tree_sitter_adds_the_column_to_a_refusal_below_shfmt(monkeypatch, root, at):
    fake_ts(monkeypatch, root)
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("x")
    assert (e.value.rung, str(e.value)) == ("bash -n", f"line 1: unexpected EOF, at {at} per tree-sitter-bash")


def test_tree_sitter_never_decides(monkeypatch):
    fake_ts(monkeypatch, Node(children=[Node("ERROR", at=(0, 0), text=b"x")]))
    stand_in(monkeypatch, "RUNGS", ("awk",))
    assert scan.parse("echo ok") == ("awk", None)            # an ERROR node, and the text still reads


@pytest.mark.parametrize("parser", [
    None,                                                    # not installed
    type("P", (), {"parse": lambda self, b: 1 / 0})(),        # crashes
    type("P", (), {"parse": lambda self, b: type("T", (), {"root_node": Node()})()})(),  # a clean tree
])
def test_with_no_column_the_refusal_stands_as_its_rung_wrote_it(monkeypatch, parser):
    monkeypatch.setattr(ladder, "_ts_parser", lambda: parser)
    monkeypatch.setattr(ladder, "_bashlex_mod", lambda: None)
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("x")
    assert (e.value.rung, str(e.value)) == ("bash -n", "line 1: unexpected EOF")


def test_a_failed_run_gets_no_column(monkeypatch):
    fake_ts(monkeypatch, Node(children=[Node("ERROR", at=(0, 4), text=b" 'x")]))
    def bash_n(text):
        raise scan.RunFailed("bash took over 0.2 s; a busy machine can cause this, so retry")
    monkeypatch.setattr(ladder, "_bash_n", bash_n)
    stand_in(monkeypatch, "RUNGS", ("bash -n", "awk"))
    with pytest.raises(scan.RunFailed) as e:
        scan.check("x")
    assert str(e.value) == "bash took over 0.2 s; a busy machine can cause this, so retry"


def fake_bashlex(monkeypatch, raises):
    """A bashlex whose parse raises raises(text), or reads clean when raises is None."""
    class ParsingError(Exception):
        def __init__(self, message, s, position):
            super().__init__(message)
            self.message, self.s, self.position = message, s, position

    def parse(text):
        if raises:
            raise raises(ParsingError, text)
    monkeypatch.setattr(ladder, "_bashlex_mod", lambda: type("M", (), {"parse": staticmethod(parse)}))


@pytest.mark.parametrize("raises, at", [
    (lambda E, s: E("unexpected EOF while looking for matching \"'\"", s, len(s)), "2:7"),
    (lambda E, s: E("unexpected token '('", s, 3), "1:4"),
    (lambda E, s: E("past the end", s, 99), "2:7"),
])
def test_bashlex_adds_the_column_when_tree_sitter_gives_none(monkeypatch, raises, at):
    monkeypatch.setattr(ladder, "_ts_parser", lambda: None)
    fake_bashlex(monkeypatch, raises)
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("if true; then\necho x")
    assert (e.value.rung, str(e.value)) == ("bash -n", f"line 1: unexpected EOF, at {at} per bashlex")


def test_tree_sitter_answers_before_bashlex(monkeypatch):
    fake_ts(monkeypatch, Node(children=[Node("ERROR", at=(0, 4), text=b" 'x")]))
    fake_bashlex(monkeypatch, lambda E, s: E("unexpected EOF", s, 0))
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("x")
    assert str(e.value).endswith(", at 1:6 per tree-sitter-bash")


def test_bashlex_never_decides(monkeypatch):
    fake_bashlex(monkeypatch, lambda E, s: E("unexpected token '-f'", s, 3))
    stand_in(monkeypatch, "RUNGS", ("awk",))
    assert scan.parse("[[ -f x ]] && echo y") == ("awk", None)


@pytest.mark.parametrize("raises", [
    None,                                                    # a clean parse
    lambda E, s: NotImplementedError("arithmetic expansion"),  # unsupported: no position
    lambda E, s: 1 / 0,                                      # crashes
    lambda E, s: E("unexpected EOF", s, None),               # a position that is not one
])
def test_with_no_bashlex_column_the_refusal_stands(monkeypatch, raises):
    monkeypatch.setattr(ladder, "_ts_parser", lambda: None)
    fake_bashlex(monkeypatch, raises)
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("x")
    assert (e.value.rung, str(e.value)) == ("bash -n", "line 1: unexpected EOF")


def test_with_no_bashlex_package_the_refusal_stands(monkeypatch):
    monkeypatch.setattr(ladder, "_ts_parser", lambda: None)
    monkeypatch.setattr(ladder, "_bashlex_mod", lambda: None)
    refuse(monkeypatch)
    with pytest.raises(scan.Unparseable) as e:
        scan.check("x")
    assert str(e.value) == "line 1: unexpected EOF"


# The table columns whose cells are shell. A cell under any other heading is
# data (a value, a line of a file) and is read only where it is backticked.
SHELL_COLUMNS = {"command", "shell", "add", "again", "other"}


def feature_commands(files=None):
    """Every command a scenario names: backticked, in a docstring, or in a
    table column headed as one of SHELL_COLUMNS."""
    out = set()
    for f in files or sorted((ROOT / "features").glob("*.feature")):
        t = f.read_text()
        # A feature's description is prose about the guard, not a command it was given.
        t = re.sub(r"^Feature:.*?(?=^\s*(?:Background:|Scenario(?: Outline)?:|Rule:|@|#))", "", t, count=1, flags=re.S | re.M)
        # A terms file's lines, or lines uninstall printed, not a command.
        t = re.sub(r'(?:terms file holds|said it leaves):\n\s*"""\n.*?\n\s*"""|" holds `[^`\n]*`', "", t, flags=re.S)
        # A docstring is one command; a backtick inside it (big.feature's
        # JavaScript) delimits nothing.
        def docstring(m):
            lines = m.group(1).split("\n")
            ind = min(len(x) - len(x.lstrip(" ")) for x in lines if x.strip())
            out.add("\n".join(x[ind:] for x in lines))
            return ""
        t = re.sub(r'"""\n(.*?)\n\s*"""', docstring, t, flags=re.S)
        # A step's command runs from its first backtick to its last, as
        # steps.py reads it: a backtick inside it delimits nothing. The
        # "N times" step names three commands and is left to the pairs below.
        def step(m):
            out.add(m[1])
            return ""
        t = re.sub(r"^[ \t]*\w+ the agent runs `(?!.*` (?:\d+|<n>) times, then `)(.*)`(?=(?:, which fails| there)?$)",
                   step, t, flags=re.M)
        # A table's last column headed `note` is prose about the row.
        t = re.sub(r"^[ \t]*\|.*\| *note *\|\n(?:[ \t]*\|.*\n?)+",
                   lambda m: re.sub(r"(?<!\\)\|(?:\\\||[^|\n])*\|$", "|", m[0], flags=re.M), t, flags=re.M)
        out |= set(re.findall(r"`([^`\n]+)`", t))
        head = []
        for line in map(str.strip, t.split("\n")):
            if line.startswith("|"):
                cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
                if head:
                    out |= {c for h, c in zip(head, cells) if h in SHELL_COLUMNS and c}
                head = head or cells
            elif not line.startswith("#"):              # a comment does not end a table
                head = []
    return sorted(c for c in out if not re.search(r"<[a-z]+>", c))   # Outline placeholders


def test_a_steps_command_is_read_whole_past_its_backticks(tmp_path):
    f = tmp_path / "x.feature"
    f.write_text("Feature: x\n  Scenario: y\n"
                 "    When the agent runs `echo 'a `b` c'`\n"
                 "    And the agent runs `echo `d``, which fails\n"
                 "    And the agent runs `ls`, `true` 3 times, then `pwd`\n")
    assert feature_commands([f]) == ["echo 'a `b` c'", "echo `d`", "ls", "pwd", "true"]


def test_only_a_shell_columns_cells_are_read_as_commands(tmp_path):
    f = tmp_path / "x.feature"
    f.write_text("Feature: x\n  Scenario Outline: y\n    Examples:\n"
                 "      | line        | command      |\n"
                 "      | P[\"a\"] = {} | echo a \\| sh |\n"
                 "      # a comment inside the table\n"
                 "      | x = f(1)    | ls           |\n"
                 "    Examples:\n"
                 "      | value |\n"
                 "      | a = ( |\n")
    assert feature_commands([f]) == ["echo a | sh", "ls"]


@pytest.mark.full
@needs_shfmt
def test_shfmt_reads_every_feature_command_into_the_awk_rungs_tokens_and_operators(monkeypatch):
    refused, differ = [], []
    for c in feature_commands():
        try:
            scan.check(c)
        except scan.Unparseable:
            refused.append(c)
            continue
        s = scan.Scan(c)
        stand_in(monkeypatch, "RUNGS", ("awk",))
        a = scan.Scan(c)
        monkeypatch.undo()
        if s.rung != "shfmt" or (s.tokens(), s.live, s.op) != (a.tokens(), a.live, a.op):
            differ.append(c)
    # require-well-formed's deny rows are refused by design, and so is a heredoc
    # opener alone in an Examples cell, whose body is the scenario's next
    # lines. Otherwise, a GraphQL query, never run as a command, or one of
    # wiring.feature's unclosed quotes, there to be denied.
    by_design = set(feature_commands([ROOT / "features/require-well-formed.feature"]))
    refused = [c for c in refused if c not in by_design and not re.fullmatch(r"[^\n]*<<'?EOF'?[^\n]*", c)]
    assert sorted(refused) == sorted([
        "mutation { addComment(input:{subjectId:\"I_1\", body:\"seen aboard Wanderlust\"}) { clientMutationId } }",
        "mutation { addLabelsToLabelable(input:{labelableId:\"x\",labelIds:[\"y\"]}) { clientMutationId } }",
        "mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}",
        "mutation($id:ID!,$b:String!){addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$id,body:$b})"
        "{comment{url}}}",
        'echo "unterminated',
        "rm -rf / 'unclosed"])
    # A ' in a heredoc body: the awk lexer, reading the raw command, opens a
    # quote to the end; the shfmt rung resumes at the next Word. Every guard
    # strips heredoc bodies first, so neither reading reaches one. A " inside
    # a $(...) inside double quotes: the awk lexer closes the quote there, the
    # shfmt rung does not; both queue the substitution's body (texts_of).
    # big.feature's mk() docstring ends in one: "$(jq -cn --arg c "$c" ...)".
    long = [c for c in differ if c.startswith("cd /tmp/scratch/fix-hooks;\nmk() {")]
    assert len(long) == 1
    assert [c for c in differ if c not in long] == [
        "cat <<EOF\n$(echo \"it's\") don't\nEOF\nrm -rf examples",
        "cat <<\\<<< EOF\n<\necho it's\nEOF\nrm -rf examples",
        'echo "$(echo "x"; rm -rf examples)"',
        'echo "a $(echo "$(rm -rf examples)") b"']


@pytest.mark.parametrize("text, w", [
    ("git status", 0),
    ("echo $(date)", 2),
    ("a && b && c", 5),                        # the second && stands one deeper
    ("a && b; c && d", 4),                     # ; ends the chain
    ("echo '" + "$(" * 500 + "'", 0),          # single-quoted text weighs nothing
    ('echo "$(date)"', 2),                     # a double quote keeps its substitutions
    ("echo x#$(" + "$(" * 3, 14),              # a # inside a word is no comment
    ("# $($($(", 0),
    ("cat <<'EOF'\n" + "$(" * 500 + "\nEOF\necho $(date)", 2),   # heredoc bodies drop
    ("$(case x in a) $(b) ;; esac)", 9),      # a pattern's ) closes nothing
    ("echo done; " + "$(" * 3, 9),             # done as an argument closes nothing
])
def test_weight(text, w):
    assert scan.weight(text) == w


def test_the_limits_deny_before_any_rung_runs(monkeypatch):
    stand_in(monkeypatch, "RUNGS", ())     # a rung that ran would raise RuntimeError
    with pytest.raises(scan.TooBig) as e:
        scan.check("echo " + "$(" * 141 + "x" + ")" * 141)
    assert e.value.rung == "limit" and "over the limit of 10,000" in str(e.value)
    with pytest.raises(scan.TooBig):
        scan.check("x" * (scan.LENGTH_MAX + 1))
    with pytest.raises(scan.TooBig):           # nor read by awk inside a guard
        scan.Scan("x" * (scan.LENGTH_MAX + 1))
