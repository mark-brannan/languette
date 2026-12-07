"""The reuse check (docs/decisions.md, "New guards", 2026-10-13): a guard is
written against the shared layer, Document for the call, scan for the words,
paths for path words, verdict for the answer, messages for the sentences. A
primitive two guards would share lands there first. This test reads the
guards as modules and source and fails on the slip that rule names: a constant
a guard keeps that the shared layer already holds, one that two guards keep,
a call field read from the payload that Document already read, a sentence
said outside messages.

The KNOWN tables hold today's copies as ceilings, as tests/test_purity.py
holds its known escapes: a copy beyond them fails the run, and one that goes
passes, so a refactor elsewhere never turns this test red. An entry is pruned
by whoever notices it is stale.
"""

import ast
import importlib
import re
from collections import Counter
from pathlib import Path

from hamcrest import assert_that, empty, equal_to
from paths import ROOT

from languette import world

GUARDS = {f.stem: importlib.import_module(f"languette.guards.{f.stem}")
          for f in sorted((ROOT / "languette" / "guards").glob("*.py")) if f.stem != "__init__"}


def _imports(path):
    """The top-level languette modules a source file imports, by name."""
    out = set()
    for n in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module:
            out.add(n.module.split(".")[0])
        elif isinstance(n, ast.ImportFrom) and (n.module == "languette" or n.level == 1):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and (n.module or "").startswith("languette."):
            out.add(n.module.split(".")[1])
    return {m for m in out if (ROOT / "languette" / f"{m}.py").is_file()}


def _modules(names):
    return {m: importlib.import_module(f"languette.{m}") for m in sorted(names)}


# The shared layer: Document for the call, scan for the words, paths for path words, verdict for
# the answer, and the readers two guards' walks share (secrets, refs); with every module scan
# re-exports from, read from scan.py itself, so a part split out of scan is read too.
SHARED = _modules({"document", "scan", "paths", "verdict", "secrets", "refs"}
                  | _imports(ROOT / "languette" / "scan.py"))
# The walks that left languette/guards/ with their guards: every module primitives imports, since
# a rule set reaches a walk only through primitives' TESTS and HANDLERS, but the shared layer and
# messages. Read by the same checks, since moving a file is not removing a copy, and found from
# primitives' imports, so a new walk is read the day it is wired.
WALKS = _modules(_imports(ROOT / "languette" / "primitives.py") - set(SHARED) - {"messages"})

# The fields of the call Document reads once; a guard reads them from the Document.
DOCUMENT_FIELDS = {"tool_name", "tool_input", "hook_event_name", "permission_mode"}
# What a guard answers with; its text comes from messages.say.
ANSWERS = {"Refuse", "deny", "ask", "context"}

# A constant two or more guards keep: the names, as one set each; a found set
# must fall inside one of these.
KNOWN_TWICE = set()
# Reads of a DOCUMENT_FIELDS key from the payload, at most, per guard.
KNOWN_PAYLOAD_READS = {}
# Answers whose text is anything but a messages.say call, at most, per guard.
KNOWN_INLINE_TEXT = {}
# What a guard may ask of World that languette did not write: git, GitHub, the filesystem, the clock.
# Read from Claude Code's own transcripts: approvals, the user's yeses and who spent them; door,
# guard-github-issues' human turn and the writes since; history, the session's past calls.
FACT_KINDS = {"git", "forge-api", "pr-list", "which", "read", "path", "physical", "clock", "run", "hostname",
              "approvals", "door", "history", "gitfile", "scratchpad"}
# The facts a verdict reads back from something languette wrote on an earlier call (read-after-write),
# as the README's "What languette writes" lists them: none. The list only shrinks: a new fact kind
# is a read-after-write until it is shown to be one of FACT_KINDS.
KNOWN_READ_AFTER_WRITE = {}
# The parts languette offers for import, under the promise in languette/public.py.
PUBLIC = {"Document", "Scan", "Unparseable", "match_rule", "load_rules", "BadRules"}

# The acts and spends World makes after a verdict, at most. door: guard-github-issues' claim, made
# with O_EXCL so one of two racing writes wins, and never read.
KNOWN_WRITES = {"terms-init", "approvals", "door"}


def _imported(tree):
    """The names a module binds by import: an import is a use of the shared thing, never a copy."""
    return {a.asname or a.name.split(".")[0] for n in ast.walk(tree)
            if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}


def _constants(mod, skip=()):
    """The module's string sets, string sequences and compiled patterns, by name, as comparable values."""
    out = {}
    for k, v in vars(mod).items():
        if k.startswith("__") or k in skip:
            continue
        if isinstance(v, (frozenset, set)) and v and all(isinstance(x, str) for x in v):
            out[k] = ("set", frozenset(v))
        elif isinstance(v, re.Pattern):
            out[k] = ("re", v.pattern, v.flags)
        elif isinstance(v, (tuple, list)) and v and all(isinstance(x, str) for x in v):
            out[k] = ("seq", tuple(v))
    return out


def _guard_constants():
    """guard.NAME -> value, for the constants a guard makes itself (re.compile caches equal
    patterns, so identity cannot tell a copy from an import; the source can)."""
    return {f"{g}.{k}": v for g, mod in {**GUARDS, **WALKS}.items()
            for k, v in _constants(mod, skip=_imported(_source(g))).items()}


def _source(g):
    return ast.parse(Path({**GUARDS, **WALKS}[g].__file__).read_text())


def _key(n):
    """The string key a subscript or .get() reads, or None."""
    if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant):
        return n.slice.value
    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
            and n.args and isinstance(n.args[0], ast.Constant)):
        return n.args[0].value
    return None


def _answer_text(n):
    """The text node a Refuse/deny/ask/context call is given, first positional or first keyword, or None."""
    if not isinstance(n, ast.Call):
        return None
    name = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else None
    if name not in ANSWERS:
        return None
    return n.args[0] if n.args else next((k.value for k in n.keywords), None)


def _over(found, ceilings):
    """The guards past their ceiling, with what was found."""
    return {g: n for g, n in found.items() if n > ceilings.get(g, 0)}


def _said(n):
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "say"


def test_no_guard_keeps_a_constant_the_shared_layer_holds():
    shared = {v: f"{m}.{k}" for m, mod in SHARED.items() for k, v in _constants(mod).items()}
    found = {name: shared[v] for name, v in _guard_constants().items() if v in shared}
    assert_that(found, equal_to({}))


def test_no_two_guards_keep_the_same_constant():
    by_value = {}
    for name, v in _guard_constants().items():
        by_value.setdefault(v, set()).add(name)
    found = [names for names in by_value.values() if len(names) > 1]
    assert_that(sorted(sorted(n) for n in found if not any(n <= k for k in KNOWN_TWICE)), empty())


def test_every_guard_has_its_feature():
    missing = [mod.NAME for mod in GUARDS.values() if not (ROOT / "features" / f"{mod.NAME}.feature").is_file()]
    assert_that(missing, empty())


def test_every_rule_set_loads_and_has_its_feature():
    """A guard that is a rule set alone (languette/rules/) loads, so the deny a rule set that
    does not load gives never greets an install, and has its feature as a guard module does."""
    from languette import engine
    rule_sets = [importlib.import_module(f"languette.rules.{f.stem}").RULE_SET
                 for f in sorted((ROOT / "languette" / "rules").glob("*.py")) if f.stem != "__init__"]
    for rs in rule_sets:
        engine.load(rs)
    missing = [rs["guard"] for rs in rule_sets if not (ROOT / "features" / f"{rs['guard']}.feature").is_file()]
    assert_that(missing, empty())


def test_a_guard_reads_the_call_through_the_document():
    found = Counter()
    for g in {**GUARDS, **WALKS}:
        found[g] += sum(_key(n) in DOCUMENT_FIELDS for n in ast.walk(_source(g)))
    assert_that(_over(found, KNOWN_PAYLOAD_READS), equal_to({}))


def test_a_guard_says_its_text_through_messages():
    found = Counter()
    for g in {**GUARDS, **WALKS}:
        for t in map(_answer_text, ast.walk(_source(g))):
            if t is not None and not _said(t):
                found[g] += 1
    assert_that(_over(found, KNOWN_INLINE_TEXT), equal_to({}))


def test_a_verdict_reads_back_only_what_is_known_to_be_written_first():
    """The README's "What languette writes": a guard's new read of its own earlier write is a new
    entry there and here, with its reason, never a quiet addition."""
    found = set(world.KINDS) - FACT_KINDS
    assert_that(sorted(found - set(KNOWN_READ_AFTER_WRITE)), empty())
    assert_that(sorted((set(world.ACTS) | set(world.SPENDS)) - KNOWN_WRITES), empty())


def test_the_public_import_offers_exactly_its_promised_names():
    """docs/design/public.md: a name joins or leaves the promise here, on purpose, never by an
    import that happens to land in languette/public.py."""
    from languette import public
    assert_that(sorted(public.__all__), equal_to(sorted(PUBLIC)))
    assert_that(sorted(n for n in vars(public) if not n.startswith("_")), equal_to(sorted(PUBLIC)))


def test_the_readme_lists_each_file_a_verdict_reads_back():
    readme = (ROOT / "README.md").read_text()
    assert_that([f for f in KNOWN_READ_AFTER_WRITE.values() if f not in readme], empty())
