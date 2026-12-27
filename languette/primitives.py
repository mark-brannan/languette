"""The named tests a rule set's `{"test": name}` entry may use (docs/design/guard-rules.md,
"Primitives"): each a pure function of the Document that gives the fields of its
rule's message when the call is one it describes, else None. A test that needs facts
of the world (the physical path of a target) is a generator that yields them as Needs
and gives the verdict itself, deny or context, else None. A test one guard needs
lives here, named, until a second guard asks for it; the registry is closed, and
only a shipped rule set may name one. A stateful guard's handler, which a rule names
beside its match, is in HANDLERS.
"""

import functools
import inspect
import os
import re

from languette import (branch_deletions, comment_posts, hook_skips, infra_runs, issue_writes, labels, listed_runs,
                       opened_prs, paths, posts, pushes, secrets, thread_resolves, untrusted_reads,
                       work_losses, worktree_reaches)
from languette import scan as sw
from languette.cd_tracking import cwds
from languette.lexicon import RUNS_TEXT
from languette.messages import say
from languette.verdict import Refuse, deny, planned

_POWER = re.compile(r"(?:^|/)(?:shutdown|reboot|halt|poweroff)\Z")
_FORK = re.compile(r"([A-Za-z_:][A-Za-z0-9_:]*)\s*\(\s*\)\s*\{\s*\1\s*\|\s*\1\s*&")


def _power(s, a, b):
    g = sw.cmd_index(s, a, b, _POWER, True)
    if g is None:                              # `sh -c reboot`: a one-word script is not a nested text
        g = next((i for i in range(a + 1, b + 1) if s.k[i] == "w" and _POWER.search(s.w[i])
                  and re.fullmatch(r"-[A-Za-z]*c", s.w[i - 1])), None)
    return None if g is None else sw.basename(s.w[g])


def power_word(doc):
    """shutdown, reboot, halt or poweroff at command position, or as the one-word script of `sh -c`."""
    for t, _ in doc.texts():
        s = doc.scan(t)
        for a, b in s.segments():
            what = a <= b and _power(s, a, b)
            if what:
                return {"what": what}
    return None


def fork_bomb(doc):
    """The fork-bomb shape. It is raw text, so a commit message that quotes it must not trip it:
    only a text with a segment that is not led by a prose consumer is read."""
    for t, _ in doc.texts():
        s = doc.scan(t)
        segs = [(a, b) for a, b in s.segments() if a <= b]
        if any(sw.seg_cmd(s, a, b) is None or s.w[sw.seg_cmd(s, a, b)] not in sw.PROSE or s.shellseg
               for a, b in segs) and _FORK.search(t):
            return {}
    return None


_DL = re.compile(r"(?:^|/)(?:curl|wget|fetch)\Z")
_INTERP = re.compile(r"(?:^|/)(?:sh|bash|dash|zsh|ksh|ash|fish|python[0-9.]*|perl[0-9.]*|node|ruby)\Z")
_SHELLS = re.compile(r"(?:sh|bash|dash|zsh|ksh|ash|fish)\Z")
_FED = ("(", "`")

# family -> (letters that mean "the program is given", options that take a value)
_NODE_SCRIPT = ("-e", "--eval", "-p", "--print", "-pe", "-ep", "-c", "--check")
_VALUE_OPTS = {"sh": ("-o", "-O", "+o", "+O", "--rcfile", "--init-file"), "python": ("-W", "-X"),
               "perl": ("-I",), "ruby": ("-I", "-r"), "node": ("-r", "--require", "--import", "--loader")}


def _family(path):
    name = os.path.basename(path)
    return ("sh" if _SHELLS.fullmatch(name) else "python" if name.startswith("python") else
            "perl" if name.startswith("perl") else name)


def _program(s, g, b):
    """How the interpreter at g gets its program: (script_given, operands),
    where script_given means a -c, -e or -m the interpreter runs instead of
    stdin, and operands are the words that are neither options nor their values."""
    fam, given, ops = _family(s.w[g]), False, []
    i = g + 1
    while i <= b:
        x, at, i = s.w[i], i, i + 1
        if s.k[at] != "w":
            ops.append(x)
        elif x == "--":
            ops += s.w[i:b + 1]
            break
        elif x in _VALUE_OPTS.get(fam, ()):
            i += 1
        elif x == "-" or (len(x) > 1 and x[0] in "-+"):
            if fam == "node":
                given = given or x in _NODE_SCRIPT
            elif re.fullmatch(r"-[A-Za-z]+", x) and not (fam == "perl" and x[1] in "MmIiFd"):
                given = given or any(ch in x for ch in {"sh": "c", "python": "cm", "perl": "eE", "ruby": "e"}[fam])
        else:
            ops.append(x)
    return given, ops


def _reads_stdin(s, g, b):
    """The interpreter at g takes its program from stdin: no -c/-e/-m, and no
    script operand (a lone `-` is stdin)."""
    given, ops = _program(s, g, b)
    if _family(s.w[g]) == "sh":
        stdin_flag = any(re.fullmatch(r"-[A-Za-z]*s[A-Za-z]*", w) for w in s.w[g + 1:b + 1])
        return not given and (stdin_flag or not ops)
    return not given and (not ops or ops[0] == "-")


def _has_dl(s, a, b, nested):
    return sw.cmd_index(s, a, b, _DL, nested) is not None


def _text_downloads(doc, raw):
    """A quoted word's text runs a download inside a substitution."""
    if "$(" not in raw and "`" not in raw:
        return False
    s = doc.scan(raw)
    return any(a <= b and _has_dl(s, a, b, False) for a, b in s.segments())


_CLOSES = {"(": ")", "`": "`"}
_OPS = re.compile(r"\|\||&&|\|&?|.", re.DOTALL)


class _Stages:
    """What a download feeds, as the walk of a text crosses its separators: `stdin` is True when
    the stage at hand reads one, `carried` when its output holds one. One separator may pile up
    several operators (`;)|`), so each is taken in turn."""

    def __init__(self):
        self.stdin = self.carried = False
        self.held = []                         # per open ( or `: its kind, and the state it interrupts
        self.cases = 0                         # `case` words not yet ended by an esac
        self.start = True                      # the next word begins a stage, not midway in one

    def cross(self, sep, start=False):
        ended = False
        for op in _OPS.findall(sep):
            kind, stdin, carried, cases = self.held[-1] if self.held else ("", False, False, 0)
            closes = op == _CLOSES.get(kind)
            if op in ("|", "|&"):
                self.stdin, start = self.carried, True
            elif op == ")" and self.cases > cases:    # the end of a case pattern
                self.stdin = self.carried = False
                start = True
            elif closes or op in (")", "}"):
                # what is inside is part of the stage around it: `curl $(pwd) | sh`, `(curl u;) | sh`
                self.carried, ended, start = self.carried or ended, False, False
                if closes:
                    self.held.pop()
                    self.stdin, self.carried, self.cases = stdin, self.carried or carried, cases
            elif op in _FED:
                self.held.append((op, self.stdin, self.carried, self.cases))
                if not start:                  # a substitution, not the subshell of `curl u | (sh)`
                    self.stdin = self.carried = False
                ended, start = False, True
            elif op != "{" and not (op == "\n" and start):    # `|` and a newline is still a pipe
                ended = ended or self.carried
                self.stdin = self.carried = False
                start = True
        self.start = start

    def case_word(self, words):
        """The words of a segment from its command on. Midway in a stage `case` is an argument
        (`echo $(x) case`), unless the `in` after its word shows a pattern or a body came before."""
        if words[0] == "case" and (self.start or words[2:3] == ["in"]):
            self.cases += 1
        elif words[0] == "esac":
            self.cases = max(self.cases - 1, self.held[-1][3] if self.held else 0)


def _pipe_why(doc, s, nested):
    """The reason this scanned text is a pipe-to-shell, or None."""
    segs = {a: b for a, b in s.segments() if a <= b}
    at = _Stages()
    for a, b in sorted(segs.items()):
        at.cross(s.op[a - 1] if a > 0 else s.lead, start=a == 0)
        c = sw.seg_cmd(s, a, b)
        if c is not None:
            at.case_word(s.w[c:b + 1])
        g = sw.cmd_index(s, a, b, _INTERP, nested)
        fed = (b + 1 < len(s.w) and s.op[b + 1].startswith(_FED)
               and (b + 2 in segs and _has_dl(s, b + 2, segs[b + 2], nested)))
        if g is not None:
            name = sw.basename(s.w[g])
            if at.stdin and _reads_stdin(s, g, b):
                return say("pipe_into", name=name)
            given, ops = _program(s, g, b)
            if fed and (given or not ops):
                return say("pipe_substituted", name=name)
            if given and any(s.k[i] == "q" and _text_downloads(doc, s.q[i]) for i in range(g + 1, b + 1)):
                return say("pipe_substituted_c", name=name)
        if c is not None and s.w[c] == "eval":
            if fed or any(s.k[i] == "q" and _text_downloads(doc, s.q[i]) for i in range(c + 1, b + 1)):
                return say("pipe_eval")
        if c is not None and s.w[c] in ("source", ".") and fed and len(s.w[c + 1:b + 1]) == 0:
            return say("pipe_source", name=s.w[c])
        if _has_dl(s, a, b, nested):
            at.carried = True
    return None


def pipe_to_shell(doc):
    """A download that is run as it arrives: piped into an interpreter that reads stdin, handed
    over as a file (`sh <(curl u)`) or as text (`eval "$(curl u)"`)."""
    for text, nested in doc.texts():
        why = _pipe_why(doc, doc.scan(text), nested)
        if why:
            return {"why": why, "way_out": say("pipe_to_shell_way_out")}
    return None




# The tests that judge target paths (recursive-delete, permissions, disks): the walk of the command
# gathers the targets, paths.check_targets asks the world where each really is.
_FIND = re.compile(r"(?:^|/)find\Z")
_RM = re.compile(r"(?:^|/)rm\Z")
# A guessed git alias (`config rm -rf ~`) is no parent: the guess never lets an rm through.
_RM_PARENTS = re.compile(r"^(?:" + "|".join(sw.GIT_WRAPPERS.keys() - sw.GIT_ALIASES) + r"|svn|hg|jj|gsutil)\Z")
# Adding a name is a PR, not a judgment call in a session.
#   node_modules   npm/yarn/pnpm install output, most JS repos
#   dist           tsc/vite/webpack build output
#   coverage       test coverage reports (nyc/jest/vitest)
#   .pio           PlatformIO build cache
GENERATED_NAMES = ("node_modules", "dist", "coverage", ".pio")


class _TargetJudge:
    """The walk of a test that judges target paths: a target known to be out of bounds is refused
    on sight (blocked, raising Refuse), one that resolves is kept, as (path, what, raw), and one
    that does not is left out: not sure means pass."""
    resolve = staticmethod(paths.resolve_target)

    def __init__(self, cwd, home):
        self.cwd, self.home = cwd, home
        self.home_set, self.targets = False, []
        self.dirs = frozenset([cwd])           # where the segment in hand may run; None is unknown
        self.known = {}                        # the variables the command set to a path

    def blocked(self, raw, what, why):
        raise NotImplementedError

    def inspect(self, t, raw, what):
        """A further refusal of the resolved target `t`; none here."""

    def unsure(self, raw, what):
        """A target that does not resolve; a judge may still know enough of it to refuse."""

    def target(self, s, idx, what):
        raw = s.q[idx] if s.k[idx] == "q" else s.w[idx]
        self.name(self.filled(s, idx, raw), raw, what, self.bare(s, idx), s.live[idx])

    @staticmethod
    def bare(s, idx):
        """Scan.bare of the word at idx; an unquoted variable's value is read for a glob as well."""
        return s.bare[idx] + ("*?[" if s.live[idx] and not s.quoted[idx] else "")

    def filled(self, s, idx, raw):
        """`raw`, from the word at idx, with $HOME and what the command itself set filled in."""
        if not s.live[idx]:
            return raw
        names = {**({} if self.home_set or not self.home else {"HOME": self.home}), **self.known}
        return sw.VAR_REF.sub(lambda m: names.get(m.group(1) or m.group(2), m.group(0)), raw)

    def name(self, word, raw, what, bare="", live=False):
        """Judge the target `word`, shown as `raw`, from each directory it may be read in; one
        unknown directory leaves a relative target unresolved."""
        try:
            found = {self.resolve(word, bare, d or "/", self.home, d is None, live) for d in self.dirs}
        except paths.Unresolved:
            return self.unsure(raw, what)
        except paths.Barred as e:
            self.blocked(raw, what, str(e))
        for t in sorted(found):
            self.inspect(t, raw, what)
            self.targets.append((t, what, raw))

    def finds(self, s, g, b, what):
        """The start paths of the find at g, each a target; with none, find starts at `.`."""
        starts = paths.find_starts(s, g, b)
        for i in starts:
            self.target(s, i, what)
        if not starts:
            self.name(".", ".", what)

    runs = None                                # texts_of's `runs`: which segments run their quoted strings

    def scans(self, doc):
        """[(text, scan, nested)] of the command."""
        out = [(t, doc.scan(t), nested) for t, nested in doc.texts(runs=self.runs)]
        self.home_set = any(re.search(r"\bHOME=", t) for t, _, _ in out)
        self.cdpath = bool((doc.env or {}).get("CDPATH")) or any("CDPATH" in t for t, _, _ in out)
        return out

    def tracks(self, scans, in_shell):
        """Per text of `scans`, {a: the directories its segment a..b may run in} (cd_tracking.cwds),
        a cd taken to have worked: that one failed is not known, so it refuses nothing.
        A nested text starts where the segment that holds it runs; where that is not found, or a
        text between the two moves, it starts nowhere known once the command moves at all. Beside
        a builtin that runs text in the command's own shell, a cd in any text leaves all unknown."""
        def follow(s, starts):
            out = {}
            for start in starts:
                for a, dirs in cwds(s, start, None if self.home_set else self.home, self.cdpath, landed=True).items():
                    out[a] = out.get(a, frozenset()) | dirs
            return out

        moves = [paths.moves_directory([(s, nested)]) for _, s, nested in scans]
        here, lost = frozenset([self.cwd]), frozenset([None])
        if in_shell and any(m for m, (_, _, nested) in zip(moves, scans) if nested):
            return [{a: lost for a, _ in s.segments()} for _, s, _ in scans]
        tops = [(s, follow(s, here)) for _, s, nested in scans if not nested]
        moved = any(m for m, (_, _, nested) in zip(moves, scans) if not nested)
        out = []
        for t, s, nested in scans:
            if not nested:
                out.append(follow(s, here))
                continue
            starts = frozenset().union(*(self.wrapped(o, a, b, dirs[a]) for o, dirs in tops for a, b in o.segments()
                                         if a <= b and any(t.strip() in (o.q[i] or o.w[i]) for i in range(a, b + 1))))
            between = any(m and n and u != t and t.strip() in u for m, (u, _, n) in zip(moves, scans))
            out.append(follow(s, lost if between else starts or (lost if moved else here)))
        return out

    def wrapped(self, s, a, b, dirs):
        """`dirs`, or where a wrapper of segment a..b (`env -C dir`) runs its command instead."""
        found = paths.wrapper_dir(s, a, b)
        if found is None:
            return dirs
        if not found:
            return frozenset([None])
        at, raw = found
        word = self.filled(s, at, raw)
        try:
            return frozenset(paths.resolve(word, self.bare(s, at), h or "/", self.home, h is None, s.live[at]) for h in dirs)
        except paths.Unresolved:
            return frozenset([None])

    def run(self, doc):
        scans = self.scans(doc)
        in_shell = _runs_in_shell(scans)
        known = {} if in_shell else _known_paths(scans)
        for (_, s, nested), dirs in zip(scans, self.tracks(scans, in_shell)):
            self.known = {} if nested else known
            for a, b in s.segments():
                if a <= b:
                    self.dirs = self.wrapped(s, a, b, dirs[a])
                    self.segment(s, a, b, nested)


def _outside(targets, physical, allowed, home):
    """The first target not `allowed`, as (path, what, raw, None), or whose physical path is
    not, as (path, what, raw, physical path); None when every one is. One with a `..` is judged
    by its physical path alone, which is never `/` or $HOME itself."""
    for abs_, what, raw in targets:
        phys = physical(abs_) or "/"
        if ".." in abs_.split("/"):
            if phys in ("/", home, physical(home)) or not allowed(phys):
                return phys, what, raw, None
        elif not allowed(abs_):
            return abs_, what, raw, None
        elif phys != abs_ and not allowed(phys):
            return abs_, what, raw, phys
    return None


_SHELL_CMD = re.compile(r"(?:^|/)(?:" + "|".join(map(re.escape, sorted(sw.SHELL))) + r")\Z")
_BLOCK_ENDS = ("done", "fi", "esac")


def _runs_quoted(s, a, b):
    """Is segment a..b known to run its quoted string? It holds a word that runs text (a shell,
    `eval`, `python3`), wherever it stands (`then sh -c`, `find -exec sh -c`) and however its
    path is spelled; its output, or that of a group or loop before it closes, is piped into a
    shell (`{ ...; } | sudo sh`); or a shell reads the substitution it is in (`bash <(...)`)."""
    if any(s.k[i] == "w" and (sw.basename(s.w[i]) in RUNS_TEXT or _INTERP.search(s.w[i])) for i in range(a, b + 1)):
        return True
    return any(sw.cmd_index(s, x, y, _SHELL_CMD, True) is not None for x, y in s.segments()
               if (x > b and _piped_from(s, b, x)) or (y + 2 == a and s.op[a - 1].startswith(_FED)))


def _piped_from(s, b, x):
    """Does the pipeline into the segment at x begin with the segment ending at b, or with a group or loop?"""
    before = {y + 1: v for v, y in s.segments()}   # separator -> where the segment it ends starts
    p = x - 1
    while p in s.pipes:
        if p == b + 1 or s.op[p].strip(";\n ").startswith((")", "}")) or s.w[p - 1] in _BLOCK_ENDS:
            return True
        p = before.get(p, 0) - 1
    return False


class _RmJudge(_TargetJudge):
    """Every recursive target in the command; `what` is the trigger, rm or find."""
    runs = staticmethod(_runs_quoted)

    def blocked(self, raw, what, why):
        label = f"find {raw} -delete" if what == "find" else f"rm -r {raw}"
        raise Refuse(say("recursive_delete", label=label, why=why))

    def segment(self, s, a, b, nested):
        g = sw.cmd_index(s, a, b, _FIND, nested)
        if g is not None and "-delete" in s.w[g + 1:b + 1]:
            self.finds(s, g, b, "find")
        g = sw.cmd_index(s, a, b, _RM, nested, _RM_PARENTS)
        if g is None:
            return
        recursive, dashdash, tgt = False, False, []
        for i in range(g + 1, b + 1):
            x = s.w[i]
            if not dashdash and x == "--":
                dashdash = True
                continue
            # GNU getopt_long takes any unambiguous prefix: --rec, --r are --recursive.
            if not dashdash and s.k[i] == "w" and x.startswith("--"):
                if len(x) >= 3 and "--recursive".startswith(x):
                    recursive = True
                continue
            if not dashdash and s.k[i] == "w" and len(x) >= 2 and x.startswith("-"):
                if re.fullmatch(r"-[A-Za-z0-9]*[rR][A-Za-z0-9]*", x):
                    recursive = True
                continue
            tgt.append(i)
        if not recursive:
            return
        for i in tgt:                          # none is visible behind xargs or find -exec
            self.target(s, i, "rm")


def _rm_malformed(guard, err):
    return say("rm_malformed", guard=guard, err=err)


def _rm_verdict(targets, home, bases, physical, extra_roots=(), extra_names=()):
    names = GENERATED_NAMES + tuple(extra_names)
    roots = paths.own_roots(home, bases, physical, extra_roots)

    def is_generated(p):
        if p.startswith(home + "/"):
            p = p[len(home) + 1:]
        for depth, seg in enumerate((s for s in p.split("/") if s), 1):
            if seg in names:
                return depth != 1
        return False

    hit = _outside(targets, physical, lambda p: paths.under(p, roots) or is_generated(p), home)
    if hit is None:
        return None
    abs_, kind, raw, phys = hit
    what = f"find {raw} -delete" if kind == "find" else f"rm -r {raw}"
    if phys is None:
        return deny(say("rd_not_allowed", what=what, raw=raw, abs_=abs_, names=", ".join(GENERATED_NAMES)))
    return deny(say("rd_symlink_out", what=what, abs_=abs_, phys=phys))


def recursive_delete(doc):
    """A recursive `rm` or `find ... -delete` whose every target, resolved against the cwd and
    then the filesystem, is not the agent's to remove: the scratchpad, an agent worktree, /tmp
    or a generated directory (GENERATED_NAMES) that is not a direct child of $HOME or of /. A
    target that does not resolve to one path passes."""
    return (yield from paths.check_targets(doc, "guard-recursive-delete", _RmJudge, "LANGUETTE_RM_ALLOW",
                                           functools.partial(paths.parse_allow, bare_names=True), _rm_malformed,
                                           _rm_verdict))


_PERM = re.compile(r"(?:^|/)(chown|chgrp|chmod)\Z")
_EXEC = ("-exec", "-execdir", "-ok", "-okdir")
_WRAPPERS = re.compile(r"(?:sudo|doas|env|nice|nohup|timeout|command|exec|time|ionice|stdbuf|sh|bash|dash|zsh|ksh)\Z")
_PERM_IN_TEXT = re.compile(r"(?:^|[^A-Za-z0-9_./-])(chmod|chown|chgrp)(?![A-Za-z0-9_-])")
_CHMOD_FLAGS = re.compile(r"-[Rcfv]+\Z")
_WORLD = re.compile(r"(?:0*777|(?:a|ugo)[+=]rwx)\Z")
_PERM_WAY_OUT = say("perm_way_out")


def _perm_allow(value, home, home_p, physical):
    """LANGUETTE_PERM_ALLOW -> (extra_roots, error or None): absolute paths only."""
    roots, _, err = paths.parse_allow(value, home, home_p, physical)
    return roots, err


def _exec_perm(s, g, b):
    """The chmod, chown or chgrp that a find at g runs with -exec, even behind a
    wrapper (`-exec sudo chmod`, `-exec sh -c 'chmod ..'`), else None. Once the
    command after -exec is a wrapper, the rest of the clause is searched."""
    for i in range(g + 1, b):
        if s.k[i] != "w" or s.w[i] not in _EXEC:
            continue
        m = _PERM.search(s.w[i + 1]) if s.k[i + 1] == "w" else None
        if m:
            return m.group(1)
        if s.k[i + 1] != "w" or not _WRAPPERS.fullmatch(sw.basename(s.w[i + 1])):
            continue
        for j in range(i + 1, b + 1):
            m = _PERM.search(s.w[j]) if s.k[j] == "w" else _PERM_IN_TEXT.search(s.q[j])
            if m:
                return m.group(1)
    return None


class _PermJudge(_TargetJudge):
    """Every judged target in the command; `what` is the change, chmod -R and the rest."""

    def blocked(self, raw, what, why):
        raise Refuse(say("perm_blocked", target=f"{what} {raw}", why=why,
                         way_out=_PERM_WAY_OUT))

    def inspect(self, t, raw, what):
        if ".git" in paths.lexical(t).split("/"):
            self.blocked(raw, what, "it is inside a .git directory, the repository's own store")

    def perm(self, s, g, b, sweep):
        """chown, chgrp or chmod at g. `sweep`: a find -exec runs it over a tree."""
        name = _PERM.search(s.w[g]).group(1)
        recursive = ref = dashdash = False
        ops = []
        i = g + 1
        while i <= b:
            x, at, i = s.w[i], i, i + 1
            if s.k[at] != "w":
                ops.append(at)
            elif not dashdash and x == "--":
                dashdash = True
            elif not dashdash and x.startswith("--"):
                # GNU getopt_long takes any unambiguous prefix: --rec is --recursive.
                if len(x) >= 3 and "--recursive".startswith(x):
                    recursive = True
                elif x == "--reference":
                    ref, i = True, i + 1
                elif x.startswith("--reference="):
                    ref = True
            elif not dashdash and len(x) > 1 and x[0] == "-":
                if re.fullmatch(r"-[A-Za-z0-9]*R[A-Za-z0-9]*", x):
                    recursive = True
                # chmod's mode may begin with a dash (-x, -w): it is the first operand, not an option.
                if name == "chmod" and not ref and not ops and not _CHMOD_FLAGS.fullmatch(x):
                    ops.append(at)
            else:
                ops.append(at)
        mode = None
        if not ref and ops:
            mode = s.w[ops.pop(0)]
        world = name == "chmod" and mode is not None and bool(_WORLD.fullmatch(mode))
        if not (recursive or world or sweep):
            return
        what = f"{name} -R" if recursive else f"{name} {mode}" if world else f"find -exec {name}"
        for i in ops:                          # none is visible behind xargs
            self.target(s, i, what)

    def segment(self, s, a, b, nested):
        g, sweep = sw.cmd_index(s, a, b, _FIND, nested), False
        if g is not None:
            name = _exec_perm(s, g, b)
            if name is not None:
                sweep, what = True, "find -exec " + name
                self.finds(s, g, b, what)
        g = sw.cmd_index(s, a, b, _PERM, nested)
        if g is not None:
            self.perm(s, g, b, sweep)


def _perm_malformed(guard, err):
    return say("perm_malformed", guard=guard, err=err)


def _perm_verdict(targets, home, bases, physical, extra_roots=()):
    roots = paths.own_roots(home, bases, physical, extra_roots)
    hit = _outside(targets, physical, lambda p: paths.under(p, roots), home)
    if hit is None:
        return None
    abs_, what, raw, phys = hit
    if phys is None:
        return deny(say("perm_not_allowed", what=what, raw=raw, abs_=abs_, way_out=_PERM_WAY_OUT))
    return deny(say("symlink_out", what=what, raw=raw, abs_=abs_, phys=phys, way_out=_PERM_WAY_OUT))


def permissions(doc):
    """A recursive chown, chgrp or chmod (-R, --recursive, a short cluster holding R), `chmod 777`,
    and `find ... -exec chown|chgrp|chmod`, whose every target, resolved against the cwd and then
    the filesystem, is not the agent's own: under the scratchpad, an agent worktree or /tmp, or an
    absolute path named in LANGUETTE_PERM_ALLOW. Never `/`, $HOME itself, or anything inside a .git."""
    return (yield from paths.check_targets(doc, "guard-permissions", _PermJudge, "LANGUETTE_PERM_ALLOW",
                                           _perm_allow, _perm_malformed, _perm_verdict))


_SECRETS_WAY_OUT = say("secrets_way_out")


def pasted_secret(doc):
    """A credential written into the command: a known token shape is denied, heredoc bodies and
    nested shell text read too. A value only its context names as one (`DB_PASSWORD=...`,
    `--password ...`, a URL with a password) may be a name or made up, so it passes. The project may add shapes
    (secrets.CONFIG); a list that does not load denies every command."""
    try:
        extra = yield from secrets.project_rules(doc.payload, doc.env)
    except Refuse as e:
        return deny(say("secrets_config", config=secrets.CONFIG, err=e))
    desc = {r.id: r.description for r in tuple(secrets.secret_rules.RULES) + tuple(extra)}
    shapes = [f"`{secrets.shown(s, f)}` ({desc[f.rule]})" for s in secrets.doc_scans(doc)
              for f in secrets.findings(s, extra) if f.how == "shape"]
    if shapes:
        return deny(say("secrets_shape", found=", ".join(shapes), way_out=_SECRETS_WAY_OUT))
    return None


def bypass_label(doc):
    """A label the bypass_labels option names, applied by gh's flags, gh api or an MCP tool's
    fields; or a label the walk cannot read. Nothing is guarded while the option is empty."""
    return (yield from planned(doc, labels.parse, labels.plan, labels.judge))


def private_terms(doc):
    """The text of a post bound for a public GitHub repo, read against the redacted and the
    blocked terms: a hit on a blocked term denies the post, a redacted one is replaced in the
    posted text alone and the call allowed (languette/posts.py)."""
    return (yield from posts.check(doc))


def command(doc):
    """Any command with a word in it, for a rule whose handler reads what to look for
    (ask-first's list is the repo's, read in gather)."""
    return {} if doc.text and doc.text.strip() else None


_DD = re.compile(r"(?:^|/)dd\Z")
_MKFS = re.compile(r"(?:^|/)(?:mkfs(?:\.[A-Za-z0-9]+)?|mke2fs|mkswap|mkdosfs)\Z")
_WIPE = re.compile(r"(?:^|/)(?:wipefs|shred)\Z")
_TEE = re.compile(r"(?:^|/)tee\Z")
_DISK_DEVICE = re.compile(r"/dev/(?:sd|hd|vd|xvd|nvme|disk|rdisk|mmcblk|mtdblock|loop|md|dm-|mapper/|sr|mem|kmem|port|ram|nbd|zram)")
_DISK_DEV_OK = ("/dev/null", "/dev/zero", "/dev/full", "/dev/stdout", "/dev/stderr", "/dev/tty")
_DISK_VALUE_OPTS = {
    "mkfs": ("-t", "-L", "-U", "-b", "-i", "-I", "-N", "-m", "-E", "-O", "-d", "-r", "-T", "-C", "-g", "-G", "--type"),
    "wipe": ("-t", "-o", "-n", "-s", "--types", "--offset", "--iterations", "--size", "--random-source"),
}
_DISK_CD_FLAGS = ("-P", "-L", "-e", "-@", "--")
# The builtins that run text in the command's own shell, or reach one that does (`builtin eval`,
# `command source`); `.` only in command position, where it is not a path.
_IN_SHELL = frozenset("eval source trap builtin command mapfile readarray bind complete compgen fc".split())
_DOT = re.compile(r"\A\.\Z")

_DISKS_GUARD = "guard-disks"
_DISKS_WAY_OUT = say("disks_way_out")


def redirect_targets(text):
    """(where the operator stands, the word) of each unquoted `>`, `>>`, `&>` or `>|` in `text`,
    quotes removed; a dup like 2>&1 has none. Heredoc bodies are not in `text`."""
    out, i, L = [], 0, len(text)
    while i < L:
        c = text[i]
        if c == "\\":
            i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            i = L if j < 0 else j + 1
        elif c == '"':
            i += 1
            while i < L and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            i += 1
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;|&()"):
            j = text.find("\n", i)
            i = L if j < 0 else j
        elif c == ">":
            at = i
            i += 1
            while i < L and text[i] in ">|":
                i += 1
            if i < L and text[i] == "&":
                i += 1
                if i < L and text[i] in "0123456789-":
                    continue
            while i < L and text[i] in " \t":
                i += 1
            word = ""
            while i < L and text[i] not in " \t\n;|&()<>":
                d = text[i]
                if d == "\\":
                    word += text[i + 1:i + 2]
                    i += 2
                elif d in "'\"":
                    j = text.find(d, i + 1)
                    j = L if j < 0 else j
                    word += text[i + 1:j]
                    i = j + 1
                else:
                    word += d
                    i += 1
            if word:
                out.append((at, word))
        else:
            i += 1
    return out


_SET_ONLY = re.compile(r"[-+][A-Za-z]+|pipefail|errexit|nounset|xtrace")


def _runs_in_shell(scans):
    """True when the command holds a builtin that runs text in its own shell (_IN_SHELL)."""
    return any(not nested and (any(k == "w" and w in _IN_SHELL for k, w in zip(s.k, s.w)) or
                               any(a <= b and sw.cmd_index(s, a, b, _DOT, True) is not None for a, b in s.segments()))
               for _, s, nested in scans)


def _known_paths(scans):
    """{name: absolute path} of each variable the command's own text sets, in its leading run of
    bare assignments (and `set -eu`-style lines), to a literal absolute path or one built from
    such a variable: it holds that value at every later step of that text. A run ends at the
    first other command, or at a pipe, `&` or parenthesis, whose assignments would not reach
    what follows. A name that shows anywhere else in the command but as a plain `$name` or
    `${name}` read (set again, read into, `name[0]=`, `declare -n x=name`) is dropped."""
    s = next(s for _, s, nested in scans if not nested)
    out = {}
    for a, b in s.segments():
        if a > b:
            continue
        ops = (s.op[a - 1] if a > 0 else "") + " " + (s.op[b + 1] if b + 1 < len(s.w) else "")
        if re.search(r"[()]|(?<!\|)\|(?!\|)|(?<![&>])&(?!&)", ops):
            break
        if s.w[a] == "set" and s.k[a] == "w" and all(s.k[i] == "w" and _SET_ONLY.fullmatch(s.w[i])
                                                       for i in range(a + 1, b + 1)):
            continue
        if not all(s.k[i] == "w" and sw._ASSIGN.match(s.w[i]) for i in range(a, b + 1)):
            break
        for i in range(a, b + 1):
            name, v = s.w[i].split("=", 1)
            literal_dollar = "$" in v and not s.live[i]
            v = sw.VAR_REF.sub(lambda m: out.get(m.group(1) or m.group(2), m.group(0)), v)
            if v.startswith("/") and not literal_dollar and not re.search(r"[$`]", v):
                out[name] = v
            else:
                out.pop(name, None)
    for name in list(out):
        n = re.escape(name)
        token = re.compile(r"(?<![A-Za-z0-9_])" + n + r"(?![A-Za-z0-9_])")
        read = re.compile(r"\$(?:" + n + r"(?![A-Za-z0-9_{])|\{" + n + r"\})")
        if sum(len(token.findall(t)) - len(read.findall(t)) for t, _, _ in scans) != 1:
            del out[name]
    return out


class _DiskJudge(_TargetJudge):
    resolve = staticmethod(paths.resolve)
    dev = ()                                   # the directories under /dev a cd is known to reach

    def refuse(self, what, why):
        raise Refuse(say("judged", guard=_DISKS_GUARD, why=say("disks_refused", what=what, why=why, way_out=_DISKS_WAY_OUT)))

    def blocked(self, raw, what, why):
        self.refuse(f"{what} {raw}", why)

    def expand(self, word):
        """`word` with each variable the command set to a known path (_known_paths) put in."""
        return sw.VAR_REF.sub(lambda m: self.known.get(m.group(1) or m.group(2), m.group(0)), word)

    def lands_in_dev(self, s, a, b):
        """The directory under /dev a cd in a..b is known to land in, or None. One the hook cannot
        follow, `env -C` and `sudo -D` among them, is None: not sure means pass."""
        g = sw.cmd_index(s, a, b, sw.CD, True)
        if g is None:
            return None
        ops = [i for i in range(g + 1, b + 1) if not (s.k[i] == "w" and s.w[i] in _DISK_CD_FLAGS)]
        if not ops or s.k[ops[0]] == "q":
            return None
        x = self.expand(s.w[ops[0]])
        if re.search(r"[$`*?\[{}]|\A~", x):
            return None
        p = paths.lexical(x if x.startswith("/") else self.cwd + "/" + x)
        return p if p == "/dev" or p.startswith("/dev/") else None

    def places(self, raw):
        """Where the written path `raw` may land as the filesystem would see it, `..`, `.` and
        `//` applied: itself, or from each directory the segment may run in; where one of
        those is unknown, from each directory in /dev a cd reaches as well."""
        raw = self.expand(raw)
        froms = dict.fromkeys([*sorted(self.dirs - {None}), *(self.dev if None in self.dirs else ())])
        return [paths.lexical(p) for p in ([raw] if raw.startswith("/") else [f"{d}/{raw}" for d in froms])]

    def is_device(self, raw):
        """The path is a disk device; `/dev/sd$x` is one whatever $x holds."""
        return any(_DISK_DEVICE.match(p) for p in self.places(raw))

    def unsure(self, raw, what):
        if self.is_device(raw):
            self.refuse(f"{what} {raw}", "it writes onto a disk device")

    def operands(self, s, g, b, opts, numeric=False):
        out, dashdash, i = [], False, g + 1
        while i <= b:
            x, at, i = s.w[i], i, i + 1
            if s.k[at] != "w":
                out.append(at)
            elif not dashdash and x == "--":
                dashdash = True
            elif not dashdash and len(x) > 1 and x[0] == "-":
                if x in opts:
                    i += 1
            elif not (numeric and re.fullmatch(r"[0-9]+[A-Za-z]?", x)):
                out.append(at)
        return out

    def segment(self, s, a, b, nested):
        g = sw.cmd_index(s, a, b, _DD, nested)
        if g is not None:
            for i in range(g + 1, b + 1):
                x = s.w[i]
                if s.k[i] != "w" or not x.startswith("of="):
                    continue
                if re.search(r"[*?\[{}$`]", self.expand(x[3:])):
                    self.unsure(x[3:], "dd")
                    continue
                for p in self.places(x[3:]):
                    if (p == "/dev" or p.startswith("/dev/")) and p not in _DISK_DEV_OK and not p.startswith("/dev/fd/"):
                        self.refuse(f"dd {x}", f"{p} is a device node, and dd overwrites whatever is on it")
        g = sw.cmd_index(s, a, b, _MKFS, nested)
        if g is not None:
            what = sw.basename(s.w[g])
            for i in self.operands(s, g, b, _DISK_VALUE_OPTS["mkfs"], numeric=True):
                self.target(s, i, what)
        g = sw.cmd_index(s, a, b, _WIPE, nested)
        if g is not None:
            what = sw.basename(s.w[g])
            for i in self.operands(s, g, b, _DISK_VALUE_OPTS["wipe"]):
                self.target(s, i, what)
        g = sw.cmd_index(s, a, b, _TEE, nested)
        if g is not None:
            for i in range(g + 1, b + 1):
                if s.k[i] == "w" and self.is_device(s.w[i]):
                    self.refuse(f"tee {s.w[i]}", "it writes onto a disk device")

    def run(self, doc):
        """A cd in a nested text (`sh -c '...'`, a quoted argument a program may run) moves only
        that text's shell, so it leaves the command's own relative targets alone; a cd in the
        command's own text reaches every nested text it starts. Only a builtin runs text in the
        command's own shell (_IN_SHELL: `eval`, `source`, `.`, `trap`, and `builtin` or `command`
        in front of one), so beside one every cd counts for the whole command.
        A variable the command sets to a path before anything else runs is read in its own text
        (_known_paths); a nested text's shell may not see it, so there it stays unresolved, and
        beside one of those builtins, which may set it again unseen, no variable is followed."""
        scans = self.scans(doc)
        in_shell = _runs_in_shell(scans)
        known, moved = ({} if in_shell else _known_paths(scans)), []
        for _, s, nested in scans:
            self.known = {} if nested else known
            moved.append([d for a, b in s.segments() if a <= b for d in [self.lands_in_dev(s, a, b)] if d])
        for (t, s, nested), dirs in zip(scans, self.tracks(scans, in_shell)):
            self.known = {} if nested else known
            self.dev = [d for ds, (_, _, n) in zip(moved, scans) if nested or in_shell or not n for d in ds]
            segs = list(s.segments())
            for at, target in redirect_targets(t):
                self.dirs = frozenset([self.cwd, None])
                if self.is_device(target) and self.dev:
                    # The scan keeps no redirect: the text cut there, with a word put in, ends in its segment.
                    n = len(list(doc.scan(t[:at] + " x").segments())) - 1
                    self.dirs = dirs[segs[n][0]] if 0 <= n < len(segs) else self.dirs
                if self.is_device(target):
                    self.refuse(f"> {target}", "it writes onto a disk device")
            for a, b in s.segments():
                if a <= b:
                    self.dirs = self.wrapped(s, a, b, dirs[a])
                    self.segment(s, a, b, nested)


def _disks_verdict(targets, home, bases, physical):
    roots = paths.own_roots(home, bases, physical)
    hit = _outside(targets, physical, lambda p: paths.under(p, roots), home)
    if hit is None:
        return None
    abs_, what, raw, phys = hit
    if phys is None:
        kind = "a device node" if abs_.startswith("/dev/") else "outside the scratchpad, /tmp and agent worktrees"
        why = say("disks_blocked", what=what, raw=raw, abs_=abs_, kind=kind, way_out=_DISKS_WAY_OUT)
    else:
        why = say("symlink_out", what=what, raw=raw, abs_=abs_, phys=phys, way_out=_DISKS_WAY_OUT)
    return deny(say("judged", guard=_DISKS_GUARD, why=why))


def disks(doc):
    """A command that overwrites a disk: `dd` with of= under /dev, mkfs*, wipefs and shred on anything
    but the agent's own area, and a redirection or tee onto a disk device. A target this test cannot
    resolve passes, unless what it can read of it already names a disk device."""
    return (yield from paths.check_targets(doc, _DISKS_GUARD, _DiskJudge, None, None, None, _disks_verdict))


TESTS = {"power-word": power_word, "fork-bomb": fork_bomb, "pipe-to-shell": pipe_to_shell,
         "recursive-delete": recursive_delete, "permissions": permissions, "secrets": pasted_secret,
         "bypass-labels": bypass_label, "private-terms": private_terms,
         "skips-hooks": hook_skips.skips, "branch-deletions": branch_deletions.deleted,
         "infra-runs": infra_runs.runs, "command": command, "disks": disks,
         "ruleset-pushes": pushes.pushed,
         "send-elsewhere": untrusted_reads.sent,
         "issue-writes": issue_writes.written, "pr-opens": opened_prs.opened,
         "work-losses": work_losses.losses, "worktree-reaches": worktree_reaches.reaches,
         "thread-resolves": thread_resolves.resolves, "comment-posts": comment_posts.posted}

# The handlers a rule's `handler` may name: a stateful guard's code, which gathers the facts
# its rule needs and judges them. handler(doc, guard, found) is a generator, given the call,
# the guard's name for its sentences and the fields the rule's match found (none, for an event
# a rule set's `on` names); it yields Needs and Acts and gives a verdict, or None.
HANDLERS = {"hooks-approval": hook_skips.approval, "open-prs": branch_deletions.open_prs,
            "infra-approval": infra_runs.approval, "listed-approval": listed_runs.approval,
            "branch-rules": pushes.branch_rules,
            "send-door": untrusted_reads.door,
            "issue-door": issue_writes.door, "issue-timelines": opened_prs.timelines,
            "terms-init": posts.terms_init, "tree-state": work_losses.tree_state,
            "own-places": worktree_reaches.own_places, "thread-replies": thread_resolves.replies,
            "signatures": comment_posts.signatures}


def judges(name):
    """Whether the test gives a verdict of its own, having asked the world: a generator."""
    return inspect.isgeneratorfunction(TESTS.get(name))
