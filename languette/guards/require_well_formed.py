"""require-well-formed: a Bash command the parser refuses is denied, whole, before
anything in it runs.

The parser is languette/ladder.py, read top down: shfmt, `bash -n`,
then the awk lexer, which refuses only a quote that never closes. The deny
names the rung that refused and what it found, with the position when the
rung gives one or a pip parser adds it, since an agent that is told only
"syntax error" guesses at the fix. A command no rung read passes, with a note:
one over the size or nesting limit (scan.TooBig), one holding more nested
shell strings than the guards read (scan.TooMany), and one whose parser timed
out or was killed (scan.RunFailed). Not sure means pass.

The other guards skip a command that was refused or not read (run.py), rather
than judge it on a weaker reading.
"""

from languette import scan
from languette.messages import say
from languette.verdict import context, deny

NAME = "require-well-formed"


def check(doc):
    """The deny for the Bash command, or None when it reads. The ladder runs
    once per call, in the document: a timeout or a kill need not repeat, and
    run.py drops the other guards on this same reading."""
    e = doc.refusal
    if isinstance(e, (scan.TooBig, scan.RunFailed)):
        return context(say("not_read", err=e))
    if e is not None:
        return deny(say("unparsed", rung=e.rung, err=e))
    return None
