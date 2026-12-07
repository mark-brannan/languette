"""languette's public parts, for a gate of your own (docs/design/public.md).

Experimental, with this promise: "you're allowed to import these things from
languette and reuse them. We might break you at some point, if we need to, but
we're hoping these things remain stable (fingers crossed)".

    from languette.public import Document, Scan, Unparseable, match_rule, load_rules, BadRules

The promise covers the names in __all__ and nothing else languette holds:

- Document(payload, env): a hook's call, read once and read-only. `payload` is
  the hook's JSON as a dict, `env` a mapping such as os.environ.
- Scan(text): a text's words. The promise covers `w`, `k`, `q`, `segments()`
  and `rung` only; its other fields are languette's own bookkeeping.
- Unparseable: what a parse refuses with, and what Document.refusal returns.
  Catching it catches its kin too: RunFailed, TooBig and TooMany.
- match_rule(doc, match): (how many times the command runs `match`, whether
  any text holds a loop word, a stop said or None). A match holds `cmd` and any
  of `args`, `flags`, `script`. match_rule also reads `at` and `except`.
- load_rules(cfg, key): the one check of a rule set, or BadRules naming the
  fault. match_rule ignores a key it does not know, so load before you match.
  It accepts `at` or `except` only where `match_keys=` names them, as in
  match_keys=("args", "cmd", "flags", "script", "except").

match_rule has no "can't tell": a word it cannot read, `eval "$X"`'s, counts
as no run. A gate built on it covers that case itself.
"""

from .command_rules import BadRules, load_rules, match_rule
from .document import Document
from .ladder import Unparseable
from .lexer import Scan

__all__ = ["Document", "Scan", "Unparseable", "match_rule", "load_rules", "BadRules"]
