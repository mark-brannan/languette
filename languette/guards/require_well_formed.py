"""require-well-formed: a Bash command the parser refuses is denied, whole, before
anything in it runs.

The parser is languette/ladder.py, read top down: shfmt, `bash -n`, then the awk lexer,
which refuses only a quote that never closes. A command that does not parse is most likely
a slip, and cheap to fix, so it is denied also where bash would run it: what bash makes of
it is seldom what was meant. The deny names the rung that refused and what it found, with
the position when there is one, since an agent told only "syntax error" guesses at the fix.

A parser that ran out of time says nothing about the command, so that passes. A command
over the size or nesting limit (scan.TooBig) is denied, with a note on how to split it; one
holding more nested shell strings than the guards read (scan.TooMany) passes with a note.
Decisions: docs/decisions.md, "Not sure means pass".

The other guards skip a command denied or noted here (run.py), and judge one whose parser
ran out of time on the awk rung.
"""

from languette import scan
from languette.messages import say
from languette.verdict import context, deny

NAME = "require-well-formed"


def check(doc):
    """The verdict for the Bash command, or None. The ladder runs once per call, in the document."""
    if isinstance(doc.refusal, scan.TooMany):
        return context(say("not_read", err=doc.refusal))
    if isinstance(doc.refusal, scan.TooBig):
        return deny(say("too_deep", err=doc.refusal))
    e = doc.malformed
    return deny(say("unparsed", rung=e.rung, err=e)) if e is not None else None
