"""Checks on the repo's own files: the hooks.json Claude Code loads, the
plugin's options, the stdlib-only rule for languette/, the README table."""

import ast
import json
import os
import re
import sys
from pathlib import Path

import pytest
from hamcrest import assert_that, contains_string, empty, equal_to, is_, is_not

import readme_table
from harness import RUN_PY, answered, hooks_json, hooks_json_command
from languette import engine, run, scan
from languette import comment_posts, issue_writes, opened_prs, posts
from languette.world import World
from paths import ROOT

# Spelled out, not read from run.GUARDS, so a guard dropped from run.GUARDS fails the comparisons below.
GUARDS = {"guard-git-work-loss", "guard-recursive-delete", "guard-git-stacked-base", "ask-first", "guard-github-issues",
          "guard-private-terms", "guard-worktrees",
          "guard-bypass-labels", "require-well-formed", "guard-infra", "guard-bypass-hooks", "guard-bypass-ruleset",
          "guard-permissions", "guard-pipe-to-shell", "guard-disks",
          "guard-host-availability", "guard-protected-services", "guard-scheduled-jobs", "guard-cross-session-send",
          "guard-secrets", "guard-review-threads", "guard-signed-comments",
          "guard-duplicate-prs", "deny-always", "guard-sudo", "guard-databases"}
# Guards that are off unless the user turns them on: their option defaults to false.
OPT_IN = {"guard_worktrees", "guard_review_threads", "guard_signed_comments", "guard_sudo",
          "guard_cross_session_send", "guard_databases"}
# Options that are not a guard's on/off toggle: name -> type.
OTHER_OPTIONS = {"redacted_terms_file": "file", "blocked_terms_file": "file", "private_repos": "string", "bypass_labels": "string", "review_thread_logins": "string",
                 "review_thread_gh_wrappers": "string",
                 "protected_services": "string",
                 "signed_comments_opening": "string", "signed_comments_signature": "string", "signed_comments_mcp": "string", "asks": "string",
                 "record_decisions": "boolean", "record_raw_commands": "boolean"}
# Per-rule switches inside one guard: boolean, on by default.
RULE_OPTIONS = {f"guard_git_work_loss_{r}" for r in ("blanket_staging", "stash", "force_push", "discard", "branch_delete", "adopt")} | {
    "guard_worktrees_checkout_home", "guard_worktrees_foreign"}
# Guards that also judge file-editing tools and EnterWorktree, so they match more than Bash.
WIDE_MATCHER = {"guard-worktrees": "Bash|Edit|Write|MultiEdit|NotebookEdit|EnterWorktree"}


def hooks_shape(text):
    """One line per way `text` is not what Claude Code loads from a plugin's
    hooks/hooks.json: a top-level object whose `hooks` holds `PreToolUse`, an
    array of entries, each with a string `matcher` and a non-empty `hooks`
    array of objects with `type: "command"` and a string `command`. Without
    that type, or with `type: "prompt"`, the command is never run.
    `claude plugin validate --strict` accepts a garbage hooks.json, so this is
    the only thing that notices. A shape check only: what Claude Code does
    with the file is the headless smoke test's job, still run by hand."""
    try:
        hj = json.loads(text)
    except ValueError as e:
        return [f"not JSON ({e})"]
    kind = lambda v: type(v).__name__
    if not isinstance(hj, dict):
        return [f"top level is {kind(hj)}, want an object"]
    if not isinstance(hj.get("hooks"), dict):
        return ['"hooks" is not an object (a top-level "PreToolUse" is not where Claude Code looks)']
    pre = hj["hooks"].get("PreToolUse")
    if not isinstance(pre, list):
        return [f"hooks.PreToolUse is {kind(pre)}, want an array"]
    if not pre:
        return ["hooks.PreToolUse is empty"]
    bad = []
    for i, e in enumerate(pre):
        if not isinstance(e, dict):
            bad.append(f"PreToolUse[{i}] is {kind(e)}, want an object")
        elif not isinstance(e.get("matcher"), str):
            bad.append(f"PreToolUse[{i}].matcher is not a string")
        elif not isinstance(e.get("hooks"), list) or not e["hooks"]:
            bad.append(f"PreToolUse[{i}].hooks is not a non-empty array")
        else:
            for j, h in enumerate(e["hooks"]):
                where = f"PreToolUse[{i}].hooks[{j}]"
                if not isinstance(h, dict):
                    bad.append(f"{where} is {kind(h)}, want an object")
                elif h.get("type") != "command":
                    bad.append(f'{where}.type is {json.dumps(h.get("type"))}, want "command"')
                elif not isinstance(h.get("command"), str) or not h["command"]:
                    bad.append(f"{where}.command is not a non-empty string")
    return bad


def test_hooks_json_has_the_shape_claude_code_loads():
    assert_that(hooks_shape((ROOT / "hooks/hooks.json").read_text()), empty())


# What #8 found `claude plugin validate --strict` passing.
@pytest.mark.parametrize("wrong", [
    '{"PreToolUse": 5}',
    "[]",
    '{"hooks": {"PreToolUse": []}}',
    '{"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "x"}]}]}}',
    '{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": []}]}}',
    '{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"command": "x"}]}]}}',
    '{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "prompt", "command": "x"}]}]}}',
    '{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": ""}]}]}}',
    "not json",
])
def test_the_shape_check_rejects(wrong):
    assert_that(hooks_shape(wrong), is_not(empty()))


def _reaches(guard, tool):
    """Whether a PreToolUse call to `tool` reaches `guard`: a hooks.json matcher fires its
    command, that command starts run.py with only this guard on, and run.py wires the
    guard for that tool."""
    command = hooks_json_command("PreToolUse", tool)
    return command is not None and run.option_key(run.option(guard)) in _gate(command) \
        and guard in run.wired("PreToolUse", tool)


def _gate(command):
    """Option name -> its gate (run.gates' `=` or `!=`) for each guard whose being off lets
    `command` skip run.py."""
    skip = command[:command.index("; } || { if ")]
    found = re.findall(r'\[ "\$\{CLAUDE_PLUGIN_OPTION_(\w+)-\}" (= false|!= true) \]', skip.split(" && { ")[0])
    assert_that(skip.split(" && { ")[0],
                equal_to("{ " + " && ".join(f'[ "${{CLAUDE_PLUGIN_OPTION_{o}-}}" {t} ]' for o, t in found)))
    return {o.lower(): t.split()[0] for o, t in found}


def _tools(matcher):
    """The tools an entry is for: the names in its matcher, or every MCP tool a guard names and one none does."""
    if matcher != "mcp__.*":
        return matcher.split("|")
    return ["mcp__other__tool"] + sorted(f"mcp__github__{s}" for m in (issue_writes, posts, opened_prs, comment_posts)
                                         for s in _mcp_suffixes(m.TOOLS))


def test_hooks_json_wires_exactly_the_guards():
    # One command per entry, each running run.py with no --guard, for every event
    # run.py wires a guard on: a guard is reachable only through them.
    hj = hooks_json()
    assert_that(sorted(hj), equal_to(sorted({ev for ev, _, _ in run.GUARDS})))
    for entries in hj.values():
        for e in entries:
            [command] = [h["command"] for h in e["hooks"]]
            assert_that(command, contains_string(RUN_PY))
            assert_that("--guard" in command, is_(False))
    tools = [t for e in hj["PreToolUse"] for t in _tools(e["matcher"])]
    assert_that({g.NAME for t in tools for g in run.wired("PreToolUse", t) if _reaches(g, t)}, equal_to(GUARDS))
    assert_that({g.NAME for _, _, gs in run.GUARDS for g in gs}, equal_to(GUARDS))


def test_the_all_off_gate_names_every_guard_option():
    # Without python3 the command for Bash can read no option but these, and every
    # guard off is silence: a guard missing here fails closed even when all are off.
    assert_that(_gate(hooks_json_command("PreToolUse", "Bash")), equal_to(run.gates()))


@pytest.mark.parametrize("matcher", [e["matcher"] for e in hooks_json()["PreToolUse"] if e["matcher"] != "Bash"])
def test_a_hook_entry_skips_run_py_only_when_every_guard_that_reads_its_tools_is_off(matcher):
    # A guard run.py wires for the tool and the gate leaves out would be skipped while on.
    reads = {run.option_key(run.option(g)) for t in _tools(matcher) for g in run.wired("PreToolUse", t)}
    [command] = {hooks_json_command("PreToolUse", t) for t in _tools(matcher)}
    assert_that(_gate(command), equal_to({o: gate for o, gate in run.gates().items() if o in reads}))


def test_the_foreign_worktree_guard_matches_the_file_tools_and_enterworktree():
    for guard, want in WIDE_MATCHER.items():
        [g] = [g for _, _, gs in run.GUARDS for g in gs if g.NAME == guard]
        for tool in want.split("|"):
            assert_that(_reaches(g, tool), is_(True))
        for tool in ("Read", "Glob", "SendMessage"):
            assert_that(_reaches(g, tool), is_(False))


def test_every_guard_has_one_boolean_option_defaulting_to_true_unless_opt_in():
    uc = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["userConfig"]
    assert_that(sorted(uc), equal_to(sorted([g.replace("-", "_") for g in GUARDS] + list(OTHER_OPTIONS) + list(RULE_OPTIONS))))
    for key, opt in uc.items():
        if key in OTHER_OPTIONS:
            assert opt.get("type") == OTHER_OPTIONS[key] and opt.get("required") is False and opt.get("title") \
                and opt.get("description"), f"userConfig.{key}: want a titled, described, optional {OTHER_OPTIONS[key]}"
            continue
        want = key not in OPT_IN
        assert opt.get("type") == "boolean" and opt.get("default") is want and opt.get("title") \
            and opt.get("description"), f"userConfig.{key}: want a titled, described boolean defaulting to {str(want).lower()}"


def test_protected_services_starts_empty():
    uc = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["userConfig"]
    assert_that(scan.listed(uc["protected_services"]["default"]), equal_to([]))


def test_a_command_rules_cmd_picks_the_program_it_matches():
    from languette import scan
    from languette.document import Document

    def hit(cmd, command):
        doc = Document({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/"}, {})
        match = {"cmd": cmd, "verbs": scan.CTL_STOPS, "unit": {"units": ["nginx"]}}
        return scan.match_rule(doc, match, prose=scan.PROSE)[2]

    assert_that(hit("systemctl", "systemctl stop nginx"), equal_to("systemctl stop nginx"))
    assert_that(hit("systemctl", "foo stop nginx"), equal_to(None))
    assert_that(hit("foo", "foo stop nginx"), equal_to("foo stop nginx"))
    assert_that(hit("foo", "systemctl stop nginx"), equal_to(None))


# The parser ladder's pip parsers (docs/decisions.md, "Runtime dependencies"):
# optional, and imported only by ladder.py, which reads on without them.
LADDER = {"languette/ladder.py": {"tree_sitter", "tree_sitter_bash", "bashlex"}}


@pytest.mark.skipif(sys.version_info < (3, 10), reason="sys.stdlib_module_names is 3.10+; the newer legs run it")
def test_languette_imports_only_the_standard_library():
    bad = [f"{f.relative_to(ROOT)}: {n}" for f in (ROOT / "languette").rglob("*.py")
           for node in ast.walk(ast.parse(f.read_text()))
           for n in ([a.name for a in node.names] if isinstance(node, ast.Import) else
                     [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 else [])
           if n.split(".")[0] not in sys.stdlib_module_names | {"languette"}
           | LADDER.get(str(f.relative_to(ROOT)), set())]
    assert_that(bad, empty())


def _python_floor():
    """requires-python's floor as a tuple, read with a regex: tomllib is not on the floor itself."""
    m = re.search(r'^requires-python = ">=(\d+)\.(\d+)"$', (ROOT / "pyproject.toml").read_text(), re.M)
    return int(m[1]), int(m[2])


def test_run_gates_on_the_python_floor():
    """run.py names the floor before an import fails on an older python3: the gate and requires-python agree."""
    assert_that((ROOT / "languette" / "run.py").read_text(), contains_string(f"if sys.version_info < {_python_floor()}:"))


def test_languette_parses_as_the_python_floor():
    """requires-python's floor is Apple's python3 on macOS: newer syntax there is a deny on every call."""
    bad = []
    for f in (ROOT / "languette").rglob("*.py"):
        try:
            ast.parse(f.read_text(), feature_version=_python_floor())
        except SyntaxError as e:
            bad.append(f"{f.relative_to(ROOT)}:{e.lineno}: {e.msg}")
    assert_that(bad, empty())


def _generators(tree):
    return {f.name for f in tree.body if isinstance(f, ast.FunctionDef)
            and any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(f))}


def test_every_call_to_a_guard_generator_is_a_yield_from():
    # A call without it hands the caller a generator object, truthy, in place of the
    # answer, and nothing else fails: the ports' likeliest bug (#79).
    files = sorted((ROOT / "languette" / "guards").glob("*.py")) + [
        ROOT / "languette" / f"{m}.py" for m in ("hook_skips", "branch_deletions", "infra_runs", "listed_runs",
                                                 "database_runs", "run_approvals",
                                                 "pushes", "untrusted_reads", "issue_writes", "opened_prs",
                                                 "work_losses", "worktree_reaches", "thread_resolves",
                                                 "comment_posts")]
    trees = {f.stem: ast.parse(f.read_text()) for f in files}
    gens = {m: _generators(t) for m, t in trees.items()}
    bad = []
    for m, tree in trees.items():
        mine = set(gens[m])
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("languette.guards."):
                mine |= {a.asname or a.name for a in node.names if a.name in gens.get(node.module.rsplit(".", 1)[1], ())}
        wrapped = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.YieldFrom)}
        bad += [f"{m}.py:{n.lineno}: {n.func.id}(...)" for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in mine
                and id(n) not in wrapped]
    assert_that(bad, empty())


def test_the_readme_table_is_the_scenarios_table():
    # Regenerate with: python3 tests/readme_table.py
    assert_that(readme_table.in_readme(), equal_to(readme_table.table()))


def test_a_rule_set_names_under_on_every_state_event_run_wires_its_guard_to():
    # An event run.py wires a guard to and its on leaves out goes to the rules, which record nothing.
    for g in {g for _, _, gs in run.GUARDS for g in gs if isinstance(g, engine.Guard)}:
        events = {ev for ev, _, gs in run.GUARDS for x in gs if x is g and ev in engine.STATE_EVENTS}
        assert_that((g.NAME, events), equal_to((g.NAME, set(g.RULE_SET.get("on", {})))))


def test_hooks_json_hooks_exactly_the_events_run_wires_a_guard_to():
    # An event hooked with no guard behind it is a process per call for nothing; one run wires
    # and hooks.json leaves out never reaches its guard. No guard keeps state on a call's result.
    assert_that(sorted(hooks_json()), equal_to(sorted({ev for ev, _, _ in run.GUARDS})))
    assert_that(sorted(hooks_json()), equal_to(["PreToolUse", "SessionStart"]))


def test_the_readme_lists_every_guard_run_wires():
    section = (ROOT / "README.md").read_text().split("\n## The guards\n", 1)[1].split("\n## ", 1)[0]
    bullets = re.findall(r"^- \[?`([\w-]+)`(.*)$", section, re.M)
    wired = {name for name, rest in bullets if "(planned)" not in rest}
    assert_that(sorted(wired), equal_to(sorted({g.NAME for _, _, gs in run.GUARDS for g in gs})))


def _mcp_suffixes(tools):
    """The MCP tool-name tails in a guard's TOOLS pattern, `mcp__.*__(?:a|b)`."""
    [alts] = re.findall(r"mcp__\.\*__\(\?:([\w|]+)\)", tools.pattern)
    return set(alts.split("|"))


def _mcp_tools_the_guard_handles():
    # From the guard's own TOOLS, so a tool added there must be matched here.
    suffixes = _mcp_suffixes(issue_writes.TOOLS)
    assert suffixes >= {"create_issue", "transfer_issue", "delete_issue", "issue_write"}
    return sorted(f"{prefix}{s}" for s in suffixes for prefix in ("mcp__github__", "mcp__plugin_github_github__"))


@pytest.mark.parametrize("tool", ["Bash"] + _mcp_tools_the_guard_handles())
def test_the_guard_github_issues_matcher_covers_the_tool(tool):
    assert_that(_reaches(run.GUARD["guard-github-issues"], tool), is_(True))


@pytest.mark.parametrize("tool", ["Read", "mcp__github__get_issue", "mcp__github__add_issue_comment"])
def test_the_guard_github_issues_matcher_leaves_other_tools_alone(tool):
    assert_that(_reaches(run.GUARD["guard-github-issues"], tool), is_(False))


def _mcp_tools_the_guard_private_terms_handles():
    # From the guard's own TOOLS, so a tool added there must be matched here.
    suffixes = _mcp_suffixes(posts.TOOLS)
    assert suffixes >= {"create_issue", "add_issue_comment", "create_pull_request", "pull_request_review_write",
                         "create_inline_comment"}
    return sorted(f"{prefix}{s}" for s in suffixes for prefix in ("mcp__github__", "mcp__plugin_github_github__"))


@pytest.mark.parametrize("tool", ["Bash"] + _mcp_tools_the_guard_private_terms_handles())
def test_the_guard_private_terms_matcher_covers_the_tool(tool):
    assert_that(_reaches(run.GUARD["guard-private-terms"], tool), is_(True))


@pytest.mark.parametrize("tool", ["Read", "mcp__github__get_issue", "mcp__github__list_pull_requests"])
def test_the_guard_private_terms_matcher_leaves_other_tools_alone(tool):
    assert_that(_reaches(run.GUARD["guard-private-terms"], tool), is_(False))


# Any MCP tool may carry a labels field; the guard itself tells writes from reads.
@pytest.mark.parametrize("tool", ["Bash", "mcp__github__update_issue", "mcp__plugin_github_github__issue_write",
                                  "mcp__gitea__edit_issue"])
def test_the_guard_bypass_labels_matcher_covers_the_tool(tool):
    assert_that(_reaches(run.GUARD["guard-bypass-labels"], tool), is_(True))


@pytest.mark.parametrize("tool", ["Read", "Write", "Edit"])
def test_the_guard_bypass_labels_matcher_leaves_other_tools_alone(tool):
    assert_that(_reaches(run.GUARD["guard-bypass-labels"], tool), is_(False))


@pytest.mark.parametrize("tool", ["Bash"] + sorted(f"{prefix}{s}" for s in _mcp_suffixes(opened_prs.TOOLS)
                                                   for prefix in ("mcp__github__", "mcp__plugin_github_github__")))
def test_the_guard_duplicate_pr_matcher_covers_the_tool(tool):
    assert_that(_reaches(run.GUARD["guard-duplicate-prs"], tool), is_(True))


@pytest.mark.parametrize("tool", ["Read", "mcp__github__update_pull_request", "mcp__github__list_pull_requests"])
def test_the_guard_duplicate_pr_matcher_leaves_other_tools_alone(tool):
    assert_that(_reaches(run.GUARD["guard-duplicate-prs"], tool), is_(False))


def _mcp_tools_the_guard_signed_comments_handles():
    # From the guard's own TOOLS, so a tool added there must be matched here.
    suffixes = _mcp_suffixes(comment_posts.TOOLS)
    assert suffixes >= {"add_issue_comment", "add_reply_to_pull_request_comment", "add_comment_to_pending_review",
                        "pull_request_review_write", "update_issue_comment"}
    return sorted(f"{prefix}{s}" for s in suffixes for prefix in ("mcp__github__", "mcp__plugin_github_github__"))


@pytest.mark.parametrize("tool", ["Bash"] + _mcp_tools_the_guard_signed_comments_handles())
def test_the_guard_signed_comments_matcher_covers_the_tool(tool):
    assert_that(_reaches(run.GUARD["guard-signed-comments"], tool), is_(True))


@pytest.mark.parametrize("tool", ["Read", "mcp__github__get_issue", "mcp__github__create_issue"])
def test_the_guard_signed_comments_matcher_leaves_other_tools_alone(tool):
    assert_that(_reaches(run.GUARD["guard-signed-comments"], tool), is_(False))


def _gathered(gen):
    """A guard's gather generator driven against the real disk, world answering its Needs."""
    return answered(gen, World(dict(os.environ), {}).answer)[1]


@pytest.mark.parametrize("rule_file", sorted((ROOT / "languette" / "rules").glob("*.json")), ids=lambda p: p.name)
def test_every_shipped_rule_file_loads_and_is_packaged(rule_file):
    # docs/design/guard-rules.md, "Rule sets that do not load": the deny a bad file
    # gives never greets an install.
    guard = next(g for _, _, gs in run.GUARDS for g in gs if g.NAME == rule_file.stem)
    assert_that(Path(guard.RULE_FILE), equal_to(rule_file))
    _gathered(guard.file_rules({r["id"] for r in engine.load(guard.RULE_SET)}))
    assert_that(_packaged(rule_file), is_(True))


def _packaged(path):
    """`path`, a file under languette/, is in the wheel's package data."""
    import fnmatch
    tomllib = pytest.importorskip("tomllib")
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["package-data"]["languette"]
    rel = path.relative_to(ROOT / "languette").as_posix()
    return any(fnmatch.fnmatch(rel, g) for g in data)


def test_the_doctor_times_terms_over_a_file_the_wheel_ships():
    """docs/design/doctor.md promises the timing of each accepted re: line, so the sample
    it is timed over goes wherever the package does, not only into a checkout."""
    from languette import doctor
    assert_that(doctor.SAMPLE.is_file() and _packaged(doctor.SAMPLE), is_(True))


def test_the_terms_defaults_are_read_from_a_zipped_package(tmp_path):
    """publish.yml ships the package as languette.pyz, where a data file has no path to open."""
    import subprocess
    import zipfile
    pyz = tmp_path / "languette.pyz"
    with zipfile.ZipFile(pyz, "w") as z:
        for f in (ROOT / "languette").rglob("*"):
            if f.is_file() and f.suffix != ".pyc":
                z.write(f, f.relative_to(ROOT).as_posix())
        z.writestr("__main__.py", "import sys\nfrom languette.__main__ import main\nsys.exit(main())\n")
    done = subprocess.run([sys.executable, str(pyz), "doctor", "--init-redacted-terms"], cwd=tmp_path,
                          env={"HOME": str(tmp_path), "PATH": os.environ["PATH"]}, capture_output=True, text=True)
    assert_that((done.returncode, done.stderr), equal_to((0, "")))
    from languette import terms
    written = (tmp_path / ".config" / "languette" / "redacted-terms.tsv").read_text(encoding="utf-8")
    assert_that(written, equal_to(terms.initial(terms.defaults(terms.shipped_text()))))


def test_the_devcontainer_feature_installs_this_release():
    # Every packaging rung pins to a release (docs/design/install.md); release-please bumps all three.
    version = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)[1]
    feature = ROOT / "devcontainer/src/languette"
    assert_that(json.loads((feature / "devcontainer-feature.json").read_text())["version"], equal_to(version))
    assert_that((feature / "install.sh").read_text(), contains_string(f"version={version} # x-release-please-version"))
    extra = json.loads((ROOT / "release-please-config.json").read_text())["packages"]["."]["extra-files"]
    assert_that(sorted(e if isinstance(e, str) else e["path"] for e in extra),
                equal_to(["devcontainer/src/languette/devcontainer-feature.json", "devcontainer/src/languette/install.sh"]))
