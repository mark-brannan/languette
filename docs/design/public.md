# The public import

What languette offers someone building a gate of their own, and what it
promises them. The decisions are in [decisions.md](../decisions.md), "The
public import".

## Purpose

A gate outside languette should not have to read private modules to reuse
the parse and the matcher. One module, `languette.public`, names the parts it
may import, and carries the promise beside them:

> you're allowed to import these things from languette and reuse them. We
> might break you at some point, if we need to, but we're hoping these things
> remain stable (fingers crossed)

It is experimental. The promise is an intention, not semver: a part may still
change or go.

## The parts

```python
from languette.public import Document, Scan, Unparseable, match_rule, load_rules, BadRules
```

| Part | What a gate gets |
|---|---|
| `Document` | a hook's call, read once and read-only, with the command's parse |
| `Scan` | a text's words: `w`, `k`, `q`, `segments()` and `rung`, and only those |
| `Unparseable` | what a parse refuses with; its kin (`RunFailed`, `TooBig`, `TooMany`) are caught with it |
| `match_rule` | how many times the command runs a rule's match, nested shell text included |
| `load_rules`, `BadRules` | the one check of a rule set, and the fault it names |

What stays out, for now: the decision layer (`verdict`, the engine, the
primitives), which is still moving; `Scan`'s other fields, which are
bookkeeping a guard reads; the word lists and text walks `Document` already
serves.

## How it is marked

PEP 8 treats a documented interface as public and every other as internal.
So the module's `__all__` and docstring are the whole promise. Nothing else
in the package is renamed or re-marked, and no other module is a door, though
`languette.scan` re-exports far more. A test in `tests/test_structure.py`
pins the list, so a name joins or leaves only on purpose.

## What a gate still owns

- `match_rule` has no "can't tell": a word it cannot read, as in
  `eval "$X"`, counts as no run. A gate on the matcher covers that case itself.
- `match_rule` ignores a key it does not know. `load_rules` is the check that
  catches the typo, so a gate loads its rules before it matches with them.

## Installing for import

The installer puts languette in its own environment, out of another
program's reach. A gate that imports it installs it where it runs:
`pip install languette`, Python 3.9 or later.

## License

The code is AGPL-3.0-or-later ([LICENSE](../../LICENSE)). What that asks of
a gate that imports languette is the importer's to read; this design takes
no position on it.
