"""require-well-formed: a Bash command that bash itself refuses is denied, whole, before
anything in it runs.

The parser is languette/ladder.py, read top down: shfmt, `bash -n`, then the awk lexer.
A refusal denies only when `bash -n` refuses the command too, or, with no bash to ask, when
the awk lexer finds a quote that never closes: a parser
that ran out of time, one stricter than bash, and a command over the size, nesting or
nested-string limit (scan.TooBig, scan.TooMany) pass, since none of those shows the
command is broken. The deny names the rung that refused and what it found, with the
position when there is one, since an agent told only "syntax error" guesses at the fix.

The other guards skip a command denied here (run.py), and judge one that passes on the
awk rung; one over a limit no guard reads.
"""

from languette.messages import say
from languette.verdict import deny

NAME = "require-well-formed"


def check(doc):
    """The deny for the Bash command, or None. The ladder runs once per call, in the document."""
    e = doc.malformed
    return deny(say("unparsed", rung=e.rung, err=e)) if e is not None else None
