"""require-well-formed: a Bash command that bash itself refuses is denied, whole, before
anything in it runs.

The parser is languette/ladder.py, read top down: shfmt, `bash -n`, then the awk lexer.
A refusal denies only when `bash -n` refuses the command too, or, with no bash to ask, when
the awk lexer finds a quote that never closes: a parser that ran out of time and one
stricter than bash pass, since neither shows the command is broken. A command over the
size or nesting limit (scan.TooBig) is denied, with a note on how to split it
(docs/decisions.md, "Not sure means pass"); one holding more nested shell strings than the
guards read (scan.TooMany) passes with a note, since no guard read it. A syntax deny names the rung that refused and what it found, with the position
when there is one, since an agent told only "syntax error" guesses at the fix.

The other guards skip a command denied or noted here (run.py), and judge any other on the
awk rung.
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
